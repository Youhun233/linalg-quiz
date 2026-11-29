"""把每道判断题的答案笔迹渲染成联系表（contact sheet），供视觉判读。

答案不是打字内容，而是红色手写 ✓/✗（PDF Ink 注释）。
这里按题行基线切出右侧区域，用 Pillow 把笔画画出来，拼成带编号的网格图。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pdfmini import PDFDoc, extract_page_text, shows_to_lines  # noqa: E402

SCALE = 3.0
CELL_W, CELL_H = 190.0, 46.0        # PDF 点
PAD_LEFT = 6.0
COLS, ROWS = 4, 5


def load_page_ink(doc: PDFDoc, page: dict) -> list[list[tuple[float, float]]]:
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


def collect_items(pdf_path: str | Path) -> list[dict]:
    """每道题一条：题号、页码、基线、该题右侧的笔画。"""
    doc = PDFDoc(pdf_path)
    items: list[dict] = []
    for pno in range(len(doc.pages())):
        page = doc.pages()[pno]
        shows, _ = extract_page_text(doc, page)
        lines = shows_to_lines(shows, pno + 1)
        ink = load_page_ink(doc, page)
        for ln in lines:
            m = re.match(r"^\s*(\d{1,3})\s*\.", ln.text)
            if not m:
                continue
            baseline = ln.bbox[3] - (ln.bbox[3] - ln.bbox[1]) * 0.25
            y0, y1 = baseline - 14, baseline + 20
            x0 = ln.bbox[0] + 250      # 只取行尾之后的区域
            x1 = x0 + CELL_W
            strokes = []
            for st in ink:
                xs = [p[0] for p in st]
                ys = [p[1] for p in st]
                if max(xs) < x0 - 8 or min(xs) > x1:
                    continue
                if max(ys) < y0 or min(ys) > y1:
                    continue
                strokes.append(st)
            items.append({
                "no": int(m.group(1)), "page": pno + 1,
                "baseline": baseline, "x0": x0, "x1": x1,
                "y0": y0, "y1": y1, "strokes": strokes,
                "text": ln.text,
            })
    return items


def render_sheet(items: list[dict], out: Path) -> None:
    cw = int(CELL_W * SCALE)
    ch = int(CELL_H * SCALE)
    label_h = 18
    per_sheet = COLS * ROWS
    font = _load_font(14)
    for sheet_idx in range(0, len(items), per_sheet):
        chunk = items[sheet_idx:sheet_idx + per_sheet]
        img = Image.new("RGB", (COLS * cw, ROWS * (ch + label_h)), "white")
        draw = ImageDraw.Draw(img)
        for k, it in enumerate(chunk):
            col, row = k % COLS, k // COLS
            ox, oy = col * cw, row * (ch + label_h)
            draw.text((ox + 4, oy + 2), f"#{it['no']} p{it['page']}", fill="black", font=font)
            draw.rectangle([ox, oy + label_h, ox + cw - 1, oy + label_h + ch - 1],
                           outline=(220, 220, 220))
            base_y = oy + label_h + ch
            for st in it["strokes"]:
                pts = []
                for (x, y) in st:
                    px = ox + (x - it["x0"]) * SCALE
                    py = base_y - (y - it["y0"]) * SCALE
                    pts.append((px, py))
                if len(pts) >= 2:
                    draw.line(pts, fill=(200, 0, 0), width=3, joint="curve")
        out_path = out.with_name(f"{out.stem}_{sheet_idx // per_sheet + 1}{out.suffix}")
        img.save(out_path)
        print("wrote", out_path, len(chunk), "items")


def _load_font(size: int):
    for name in ("arial.ttf", "segoeui.ttf", "simhei.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else r"D:\期末复习判断题答案.pdf"
    outdir = Path(__file__).resolve().parents[1] / "work" / "marks"
    outdir.mkdir(parents=True, exist_ok=True)
    items = collect_items(src)
    print("items:", len(items))
    render_sheet(items, outdir / "sheet.png")