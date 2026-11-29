"""PDF 读取层：带版面信息的文本抽取、页面渲染、题目区域裁剪。

设计目标
--------
1. 电子排版 PDF：按"行 + 包围盒 + 字号"抽取，保留足够几何信息，
   以便后续识别上下标、双栏、页眉页脚。
2. 影印版 PDF：get_text() 拿不到字时自动判定为扫描件，转图形渲染 + OCR。
3. 供人工复核：能把任意题目区域裁成 PNG，交给视觉核对。

坐标使用 PDF 点（1/72 英寸），原点在页面左上角。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Iterable

def _fitz():
    """延迟导入 PyMuPDF：只有渲染/裁剪才需要，纯文本解析走 pdfmini。"""
    try:
        import fitz  # noqa: PLC0415
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "该操作需要 PyMuPDF（仅用于渲染与裁剪）。"
            "离线环境可用 pdfmini.render_* 替代。"
        ) from exc
    return fitz


# ---------------------------------------------------------------- 数据结构

@dataclass
class Line:
    """页面中的一行文字。"""
    text: str
    bbox: tuple[float, float, float, float]
    size: float = 0.0          # 主体字号，用于判断标题/正文
    bold: bool = False
    page: int = 0              # 1-based 页码
    col: int = 0               # 0=左栏/单栏，1=右栏
    grid: bool = False         # 行内有大段空白：疑似矩阵/表格栅格

    @property
    def y(self) -> float:
        return self.bbox[1]

    @property
    def x(self) -> float:
        return self.bbox[0]

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "bbox": list(self.bbox),
            "size": round(self.size, 2),
            "bold": self.bold,
            "page": self.page,
            "col": self.col,
        }


@dataclass
class Page:
    no: int                   # 1-based
    width: float
    height: float
    lines: list[Line] = field(default_factory=list)
    has_text: bool = True     # False 表示判定为扫描页
    char_count: int = 0


# ---------------------------------------------------------------- 文本抽取

_PAGE_NO_RE = re.compile(
    r"^[\s\-—–·]*("
    r"第\s*\d+\s*页(\s*[/／,，]?\s*共\s*\d+\s*页)?"
    r"|\d+\s*/\s*\d+"
    r"|[-—–]\s*\d+\s*[-—–]"
    r"|\d{1,3}"
    r")[\s\-—–·]*$"
)


def _span_text_and_style(spans: list[dict]) -> tuple[str, float, bool]:
    """合并一行内的 span，返回 (文本, 主字号, 是否加粗)。"""
    parts: list[str] = []
    sizes: list[float] = []
    bold = False
    for sp in spans:
        t = sp.get("text", "")
        if not t:
            continue
        parts.append(t)
        sizes.append(sp.get("size", 0.0))
        flags = sp.get("flags", 0)
        # PyMuPDF flags: bit 4 (16) = bold
        if flags & 16 or "Bold" in sp.get("font", "") or "Heiti" in sp.get("font", ""):
            bold = True
    text = "".join(parts).strip()
    main_size = max(sizes) if sizes else 0.0
    return text, main_size, bold


def _split_columns(lines: list[Line], width: float) -> list[Line]:
    """判断双栏并重排：左栏全部在上、右栏全部在下。"""
    if len(lines) < 8:
        return lines
    mid = width / 2.0
    spanning = [ln for ln in lines if ln.bbox[0] < mid - 20 and ln.bbox[2] > mid + 20]
    # 大量跨栏行说明是通栏排版
    if len(spanning) > max(3, len(lines) * 0.25):
        return sorted(lines, key=lambda ln: (ln.bbox[1], ln.bbox[0]))

    left = [ln for ln in lines if (ln.bbox[0] + ln.bbox[2]) / 2 < mid]
    right = [ln for ln in lines if (ln.bbox[0] + ln.bbox[2]) / 2 >= mid]
    for ln in left:
        ln.col = 0
    for ln in right:
        ln.col = 1
    # 两栏都够充实才认为是真双栏
    if len(left) >= 3 and len(right) >= 3:
        return sorted(left, key=lambda ln: (ln.bbox[1], ln.bbox[0])) + \
               sorted(right, key=lambda ln: (ln.bbox[1], ln.bbox[0]))
    return sorted(lines, key=lambda ln: (ln.bbox[1], ln.bbox[0]))


def read_pdf(path: str | Path, *, ocr_fallback: bool = True) -> list[Page]:
    """读取 PDF，返回带版面信息的页列表。"""
    doc = _fitz().open(str(path))
    pages: list[Page] = []
    for pno in range(doc.page_count):
        page = doc[pno]
        rect = page.rect
        raw = page.get_text("dict")
        lines: list[Line] = []
        chars = 0
        for block in raw.get("blocks", []):
            if block.get("type") != 0:      # 图片块跳过
                continue
            for ln in block.get("lines", []):
                text, size, bold = _span_text_and_style(ln.get("spans", []))
                if not text:
                    continue
                chars += len(text)
                lines.append(
                    Line(
                        text=text,
                        bbox=tuple(ln.get("bbox", (0, 0, 0, 0))),  # type: ignore[arg-type]
                        size=size,
                        bold=bold,
                        page=pno + 1,
                    )
                )
        has_text = chars >= 20      # 阈值：整页不足 20 字符视为无字层
        pages.append(
            Page(
                no=pno + 1,
                width=rect.width,
                height=rect.height,
                lines=lines,
                has_text=has_text,
                char_count=chars,
            )
        )
    doc.close()

    # 双栏重排 + 去页眉页脚
    for page in pages:
        page.lines = _split_columns(page.lines, page.width)
    _strip_headers_footers(pages)
    return pages


# ------------------------------------------------------- 页眉页脚与噪声清理

def _norm_for_repeat(text: str) -> str:
    """把页码等易变部分抹平，用于识别跨页重复的页眉。"""
    t = re.sub(r"\d+", "#", text)
    t = re.sub(r"\s+", "", t)
    return t


def _strip_headers_footers(pages: list[Page]) -> None:
    """删除在多数页面重复出现的页眉/页脚行，以及孤立页码。"""
    if len(pages) < 3:
        # 页数少时只清页码
        for page in pages:
            page.lines = [ln for ln in page.lines if not _PAGE_NO_RE.match(ln.text)]
        return

    top_repeat: dict[str, int] = {}
    bottom_repeat: dict[str, int] = {}
    for page in pages:
        if not page.lines:
            continue
        for ln in page.lines[:3]:
            top_repeat[_norm_for_repeat(ln.text)] = top_repeat.get(_norm_for_repeat(ln.text), 0) + 1
        for ln in page.lines[-3:]:
            bottom_repeat[_norm_for_repeat(ln.text)] = bottom_repeat.get(_norm_for_repeat(ln.text), 0) + 1

    threshold = max(3, int(len(pages) * 0.5))
    drop_top = {k for k, v in top_repeat.items() if v >= threshold and k}
    drop_bottom = {k for k, v in bottom_repeat.items() if v >= threshold and k}

    for page in pages:
        kept: list[Line] = []
        for idx, ln in enumerate(page.lines):
            key = _norm_for_repeat(ln.text)
            is_edge = idx < 3 or idx >= len(page.lines) - 3
            if is_edge and (key in drop_top or key in drop_bottom):
                continue
            if _PAGE_NO_RE.match(ln.text):
                continue
            kept.append(ln)
        page.lines = kept


# ---------------------------------------------------------------- 渲染/裁剪

def render_page(pdf_path: str | Path, page_no: int, dpi: int = 300) -> bytes:
    """把某页渲染成 PNG 字节（page_no 为 1-based）。"""
    doc = _fitz().open(str(pdf_path))
    try:
        page = doc[page_no - 1]
        pix = page.get_pixmap(dpi=dpi)
        return pix.tobytes("png")
    finally:
        doc.close()


def render_page_to_file(pdf_path: str | Path, page_no: int, out: str | Path,
                        dpi: int = 200) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(render_page(pdf_path, page_no, dpi))
    return out


def crop_region(pdf_path: str | Path, page_no: int,
                bbox: tuple[float, float, float, float],
                out: str | Path, dpi: int = 200, pad: float = 8.0) -> Path:
    """裁剪页面某个矩形区域并保存为 PNG（用于人工复核题目）。"""
    doc = _fitz().open(str(pdf_path))
    try:
        page = doc[page_no - 1]
        rect = _fitz().Rect(*bbox)
        rect = _fitz().Rect(
            max(0, rect.x0 - pad), max(0, rect.y0 - pad),
            min(page.rect.width, rect.x1 + pad), min(page.rect.height, rect.y1 + pad),
        )
        pix = page.get_pixmap(dpi=dpi, clip=rect)
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        pix.save(str(out))
        return out
    finally:
        doc.close()


def page_text(pages: Iterable[Page], *, keep_blank: bool = True) -> str:
    """把页列表还原成可阅读的纯文本，页间用空行分隔。"""
    chunks: list[str] = []
    for page in pages:
        body = "\n".join(ln.text for ln in page.lines)
        if body or keep_blank:
            chunks.append(f"--- 第 {page.no} 页 ---\n{body}")
    return "\n\n".join(chunks)


def is_scanned(pages: list[Page]) -> bool:
    """整体判断是否为影印版。"""
    if not pages:
        return False
    empty = sum(1 for p in pages if not p.has_text)
    return empty >= max(1, int(len(pages) * 0.6))