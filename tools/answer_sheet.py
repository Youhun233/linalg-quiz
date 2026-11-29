"""答案页的「逐块对照页」：把每页文本行块单独裁出、编号竖排。

只取左侧 52% 宽度（题号与解答开头都在这块），两页拼一张，
便于快速确定「每道题的解答从第几块开始」。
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
OUT = ROOT / "work" / "ans_sheet"


def sheet(pages: list[int], width: int = 1000, keep: float = 0.52) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype("arialbd.ttf", 20)
    except OSError:
        font = ImageFont.load_default()

    panels = []
    for pno in pages:
        img = cropscan.page_image(PDF, pno)
        prof = cropscan.ink_rows(img)
        scale = img.height / len(prof)
        blocks, _ = cropscan.find_blocks(prof)
        rows = []
        for i, b in enumerate(blocks):
            top = max(0, int(b.top * scale) - 3)
            bot = min(img.height, int(b.bottom * scale) + 3)
            if bot - top < 6:
                continue
            crop = img.crop((0, top, int(img.width * keep), bot)).convert("L")
            r = width / crop.width
            rows.append((i + 1, crop.resize((width, max(1, int(crop.height * r))), Image.LANCZOS)))
        head = 34
        H = head + sum(im.height + 8 for _, im in rows) + 10
        panel = Image.new("RGB", (width + 66, H), "white")
        d = ImageDraw.Draw(panel)
        d.text((6, 6), f"p{pno}", fill=(180, 30, 30), font=font)
        y = head
        for idx, im in rows:
            d.rectangle([0, y - 1, 60, y + im.height + 1], fill=(230, 238, 250))
            d.text((6, y), str(idx), fill=(20, 50, 120), font=font)
            panel.paste(im, (64, y))
            y += im.height + 8
        panels.append(panel)

    W = sum(p.width for p in panels) + 16 * (len(panels) - 1)
    H = max(p.height for p in panels)
    canvas = Image.new("RGB", (W, H), "white")
    x = 0
    for p in panels:
        canvas.paste(p, (x, 0))
        x += p.width + 16
    out = OUT / f"sheet_{pages[0]:02d}.jpg"
    canvas.save(out, quality=88)
    print(f"{pages} -> {out} {canvas.size}")
    return out


if __name__ == "__main__":
    groups = [
        [17, 18], [19, 20], [21, 22], [23, 24], [25, 26],
        [27, 28], [29, 30], [31, 32], [33, 34], [35, 36],
        [37, 38], [39, 40], [41, 42],
    ]
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for g in groups:
        if which == "all" or str(g[0]) == which:
            sheet(g)