"""按题号裁出「题带」图片：一行题目 + 右侧答案笔迹。

用于人工核对自动判读的结果。坐标来自 PDF 文字层，不靠目测。
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pageimage import render_page  # noqa: E402
from pdfmini import PDFDoc, extract_page_text, shows_to_lines  # noqa: E402

SCALE = 2.4


def make_strips(pdf: str, page_no: int, numbers: set[int],
                out: Path, extra_lines: int = 0) -> Path:
    doc = PDFDoc(pdf)
    page = doc.pages()[page_no - 1]
    mb = doc.get(page, "MediaBox") or [0, 0, 595, 842]
    y_top = float(doc.resolve(mb[3]))
    width = float(doc.resolve(mb[2]))

    png = out.with_name(f"_page{page_no}.png")
    render_page(pdf, page_no, png, scale=SCALE)
    img = Image.open(png)

    shows, _ = extract_page_text(doc, page)
    lines = shows_to_lines(shows, page_no)
    strips: list[tuple[int, Image.Image]] = []
    for ln in lines:
        import re
        m = re.match(r"^\s*(\d{1,3})\s*\.", ln.text)
        if not m:
            continue
        no = int(m.group(1))
        if no not in numbers:
            continue
        baseline = ln.bbox[3] - (ln.bbox[3] - ln.bbox[1]) * 0.25
        top = int((y_top - (baseline + 24)) * SCALE)
        bot = int((y_top - (baseline - 14)) * SCALE)
        left = int(max(0, ln.bbox[0] - 6) * SCALE)
        right = int(min(width, ln.bbox[2] + 150) * SCALE)
        strips.append((no, img.crop((left, top, right, bot))))

    if not strips:
        raise SystemExit(f"page {page_no}: 没有匹配的题号 {numbers}")

    w = max(c.width for _, c in strips) + 12
    h = sum(c.height + 26 for _, c in strips) + 8
    canvas = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(canvas)
    y = 4
    for no, c in strips:
        draw.text((4, y + 2), f"Q{no}", fill=(0, 0, 200))
        canvas.paste(c, (8, y + 20))
        y += c.height + 26
    canvas.save(out)
    png.unlink(missing_ok=True)
    return out


if __name__ == "__main__":
    pdf = sys.argv[1]
    page_no = int(sys.argv[2])
    nums = {int(x) for x in sys.argv[3].split(",")}
    outdir = Path(__file__).resolve().parents[1] / "work" / "strips"
    outdir.mkdir(parents=True, exist_ok=True)
    path = make_strips(pdf, page_no, nums, outdir / f"p{page_no}_q{sys.argv[3].replace(',', '-')}.png")
    print("wrote", path)