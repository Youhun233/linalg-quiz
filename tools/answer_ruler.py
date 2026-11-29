"""答案页「带标尺的条带图」：让人（模型）直接读出每道题解答的起始高度。

在每页左侧 34% 区域画标尺（每 1% 一格细线、每 5% 一条粗线并标数字），
于是可以目测「1.2 的解答从 42% 高度开始」这种信息，
再交由脚本吸附到最近的空白行，避免逐块数编号出错。
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cropscan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PDF = (r"D:\张宇考研数学基础30讲-基础300题【线性代数分册】2024版 -- 张宇 -- 2023 "
       r"-- 北京理工大学出版社 -- bfb756880c9d977e7b82936d3d9dd968 -- Anna’s Archive.pdf")
OUT = ROOT / "work" / "ruler"


def make(page_no: int, width: int = 760, keep: float = 0.34) -> Image.Image:
    img = cropscan.page_image(PDF, page_no)
    W, H = img.size
    crop = img.crop((0, 0, int(W * keep), H)).convert("L")
    r = width / crop.width
    body = crop.resize((width, int(crop.height * r)), Image.LANCZOS)

    ruler_w = 56
    canvas = Image.new("RGB", (ruler_w + body.width, body.height), "white")
    canvas.paste(body.convert("RGB"), (ruler_w, 0))
    d = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arial.ttf", 15)
        hfont = ImageFont.truetype("arialbd.ttf", 19)
    except OSError:
        font = hfont = ImageFont.load_default()

    h = body.height
    for pct in range(0, 101):
        y = int(h * pct / 100)
        if y >= h:
            y = h - 1
        if pct % 5 == 0:
            d.line([(6, y), (ruler_w - 2, y)], fill=(210, 60, 60), width=2)
            d.text((2, max(0, y - 8)), str(pct), fill=(170, 20, 20), font=font)
        else:
            d.line([(ruler_w - 8, y), (ruler_w - 2, y)], fill=(200, 200, 200), width=1)
    d.text((2, 2), f"p{page_no}", fill=(20, 60, 160), font=hfont)
    return canvas


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pages = [int(x) for x in sys.argv[1].split(",")]
    panels = [make(p) for p in pages]
    W = sum(p.width for p in panels) + 14 * (len(panels) - 1)
    H = max(p.height for p in panels)
    canvas = Image.new("RGB", (W, H), "white")
    x = 0
    for p in panels:
        canvas.paste(p, (x, 0))
        x += p.width + 14
    out = OUT / f"ruler_{pages[0]:02d}.jpg"
    canvas.save(out, quality=90)
    print(f"{pages} -> {out} {canvas.size}")


if __name__ == "__main__":
    groups = [[17, 18], [19, 20], [21, 22], [23, 24], [25, 26],
              [27, 28], [29, 30], [31, 32], [33, 34], [35, 36],
              [37, 38], [39, 40], [41, 42]]
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    OUT.mkdir(parents=True, exist_ok=True)
    for g in groups:
        if which == "all" or which == str(g[0]):
            main_pages = g
            panels = [make(p) for p in main_pages]
            W = sum(p.width for p in panels) + 14 * (len(panels) - 1)
            H = max(p.height for p in panels)
            canvas = Image.new("RGB", (W, H), "white")
            x = 0
            for p in panels:
                canvas.paste(p, (x, 0))
                x += p.width + 14
            out = OUT / f"ruler_{main_pages[0]:02d}.jpg"
            canvas.save(out, quality=90)
            print(f"{main_pages} -> {out} {canvas.size}")