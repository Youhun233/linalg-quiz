"""生成「逐块对照页」：把每一行块单独裁出来，编号后竖排。

相比在整页上标数字，这种图能直接看清「第 N 块是哪一行文字」，
用来确定题目的起止块号，不会再错位。
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cropscan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work" / "scan"
PDF = (r"D:\张宇考研数学基础30讲-基础300题【线性代数分册】2024版 -- 张宇 -- 2023 "
       r"-- 北京理工大学出版社 -- bfb756880c9d977e7b82936d3d9dd968 -- Anna’s Archive.pdf")


def build(page_no: int, width: int = 900) -> Path:
    img = cropscan.page_image(PDF, page_no)
    prof = cropscan.ink_rows(img)
    scale = img.height / len(prof)
    blocks, _ = cropscan.find_blocks(prof)

    try:
        font = ImageFont.truetype("arialbd.ttf", 22)
    except OSError:
        font = ImageFont.load_default()

    rows = []
    for i, b in enumerate(blocks):
        top = max(0, int(b.top * scale) - 4)
        bot = min(img.height, int(b.bottom * scale) + 4)
        crop = img.crop((0, top, img.width, bot)).convert("L")
        r = width / crop.width
        rows.append((i + 1, crop.resize((width, max(1, int(crop.height * r))), Image.LANCZOS)))

    label_w, pad = 62, 10
    H = sum(im.height + pad for _, im in rows) + 20
    canvas = Image.new("RGB", (width + label_w + 10, H), "white")
    d = ImageDraw.Draw(canvas)
    y = 10
    for idx, im in rows:
        d.rectangle([0, y - 2, label_w - 6, y + im.height + 2], fill=(226, 234, 248))
        d.text((8, y + 2), str(idx), fill=(20, 50, 120), font=font)
        canvas.paste(im, (label_w, y))
        y += im.height + pad
    out = WORK / f"sheet_p{page_no:02d}.jpg"
    canvas.save(out, quality=88)
    print(f"p{page_no}: {len(blocks)} 块 -> {out} {canvas.size}")
    return out


if __name__ == "__main__":
    for a in sys.argv[1:]:
        build(int(a))