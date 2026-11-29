"""把 PDF 页面重建成图片：按坐标重绘文字 + 叠加手写笔迹。

用处
----
沙箱里没有真正的 PDF 渲染器（无 PyMuPDF / 无 Chromium），但我们已经拿到了
每个文字片段的精确坐标和手写笔画坐标。用 Pillow 按原位重绘，就能得到一张
"近似截图"：矩阵的行列排布、上标位置、红笔勾画都保留着，
足够用来核对版式和判读答案。
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pdfmini import PDFDoc, extract_page_text  # noqa: E402

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simsun.ttc",
]
_font_cache: dict[int, ImageFont.FreeTypeFont] = {}


def get_font(px: int) -> ImageFont.FreeTypeFont:
    px = max(6, int(px))
    if px in _font_cache:
        return _font_cache[px]
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                f = ImageFont.truetype(path, px)
                _font_cache[px] = f
                return f
            except OSError:
                continue
    f = ImageFont.load_default()
    _font_cache[px] = f       # type: ignore[assignment]
    return f                  # type: ignore[return-value]


def page_ink(doc: PDFDoc, page: dict) -> list[list[tuple[float, float]]]:
    out = []
    for a in (doc.get(page, "Annots") or []):
        obj = doc.resolve(a)
        if not isinstance(obj, dict) or obj.get("Subtype") != "Ink":
            continue
        for raw in (doc.resolve(obj.get("InkList")) or []):
            pts = list(zip(raw[0::2], raw[1::2]))
            if len(pts) >= 2:
                out.append(pts)
    return out


def _draw_text(draw: ImageDraw.ImageDraw, xy, text: str, font, fill) -> None:
    """SimHei 缺 U+2212 等字形，绘制前替换成视觉等价的字符。"""
    fixed = (text.replace("\u2212", "\u2013")      # − → –
                 .replace("\u2217", "*")
                 .replace("\u22c5", "\u00b7"))
    try:
        draw.text(xy, fixed, fill=fill, font=font, anchor="ls")
    except Exception:
        pass


def render_page(pdf_path: str | Path, page_no: int, out: str | Path,
                scale: float = 2.4, ink: bool = True) -> Path:
    doc = PDFDoc(pdf_path)
    page = doc.pages()[page_no - 1]
    mb = doc.get(page, "MediaBox") or [0, 0, 595, 842]
    try:
        x0, y0, x1, y1 = (float(doc.resolve(v)) for v in mb)
    except (TypeError, ValueError):
        x0, y0, x1, y1 = 0.0, 0.0, 595.0, 842.0
    w, h = x1 - x0, y1 - y0

    img = Image.new("RGB", (int(w * scale), int(h * scale)), "white")
    draw = ImageDraw.Draw(img)

    shows, _ = extract_page_text(doc, page)
    for s in shows:
        px = (s.x - x0) * scale
        py = (y1 - s.y) * scale          # PDF 的 y 向上，图片 y 向下
        if not s.text.strip():
            continue
        try:
            _draw_text(draw, (px, py), s.text, get_font(s.size * scale), (20, 20, 20))
        except Exception:
            continue

    if ink:
        for st in page_ink(doc, page):
            pts = [((x - x0) * scale, (y1 - y) * scale) for x, y in st]
            if len(pts) >= 2:
                try:
                    draw.line(pts, fill=(205, 30, 30), width=2, joint="curve")
                except ValueError:
                    continue

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


if __name__ == "__main__":
    src = sys.argv[1]
    pages = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else [1]
    outdir = Path(__file__).resolve().parents[1] / "work" / "pages"
    outdir.mkdir(parents=True, exist_ok=True)
    for p in pages:
        path = render_page(src, p, outdir / f"p{p:03d}.png")
        print("wrote", path)