"""把某一讲的裁片拼成一张核对页（带题号与宽高标注）。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "web" / "assets" / "scan"
WORK = ROOT / "work" / "scan"


def natural_key(p: Path):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.stem)]


def build(lec: int, width: int = 1180) -> Path:
    folder = SRC / f"lec{lec}"
    files = sorted(folder.glob("*.jpg"), key=natural_key)
    if not files:
        raise SystemExit(f"lec{lec} 没有图片")
    try:
        font = ImageFont.truetype("arial.ttf", 20)
    except OSError:
        font = ImageFont.load_default()

    rows = []
    for f in files:
        im = Image.open(f)
        r = width / im.width
        rows.append((f.stem.replace(f"lec{lec}_", ""), im.resize((width, int(im.height * r)), Image.LANCZOS)))

    pad, label_h = 16, 26
    H = sum(i.height + label_h + pad for _, i in rows) + 10
    canvas = Image.new("RGB", (width + 30, H), "white")
    d = ImageDraw.Draw(canvas)
    y = 10
    for name, im in rows:
        d.text((6, y), f"{name}", fill=(20, 70, 170), font=font)
        d.text((width - 130, y), f"{im.width}x{im.height}", fill=(150, 150, 160), font=font)
        y += label_h
        canvas.paste(im, (18, y))
        d.rectangle([17, y - 1, 18 + width, y + im.height], outline=(226, 228, 234))
        y += im.height + pad
    out = WORK / f"montage_lec{lec}.jpg"
    canvas.save(out, quality=84)
    print(f"lec{lec}: {len(files)} 题 -> {out} {canvas.size}")
    return out


if __name__ == "__main__":
    for a in sys.argv[1:]:
        build(int(a))