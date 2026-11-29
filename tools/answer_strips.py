"""把答案页的「左侧条带」拼成核对表。

答案排版是「题号 答案 解 …」的形式（如 `1.6 (C) 解 因为…`、`1.8 20 解 方法一…`），
题号和答案都落在每段的行首（左侧边距）。因此只裁页面左侧 30% 宽度，
就能一次看到整页所有的「题号 + 答案」，比看整页省得多。

每张图并排 4 页，带页码标签。
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cropscan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work" / "answers"
PDF = (r"D:\张宇考研数学基础30讲-基础300题【线性代数分册】2024版 -- 张宇 -- 2023 "
       r"-- 北京理工大学出版社 -- bfb756880c9d977e7b82936d3d9dd968 -- Anna’s Archive.pdf")


def build(pages: list[int], out: Path, width_ratio: float = 0.32,
          strip_w: int = 460) -> Path:
    imgs = []
    for pno in pages:
        img = cropscan.page_image(PDF, pno)
        w, h = img.size
        crop = img.crop((0, 0, int(w * width_ratio), h)).convert("L")
        r = strip_w / crop.width
        imgs.append((pno, crop.resize((strip_w, int(crop.height * r)), Image.LANCZOS)))

    gap = 14
    W = sum(i.width for _, i in imgs) + gap * (len(imgs) - 1) + 8
    H = max(i.height for _, i in imgs) + 34
    canvas = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arialbd.ttf", 20)
    except OSError:
        font = ImageFont.load_default()
    x = 4
    for pno, im in imgs:
        d.text((x + 4, 4), f"p{pno}", fill=(20, 60, 160), font=font)
        canvas.paste(im, (x, 30))
        d.line([(x - 2, 28), (x - 2, H)], fill=(210, 210, 216), width=1)
        x += im.width + gap
    canvas.save(out, quality=88)
    print(f"{pages} -> {out} {canvas.size}")
    return out


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    start, end = int(sys.argv[1]), int(sys.argv[2])
    per = 4
    pages = list(range(start, end + 1))
    for i in range(0, len(pages), per):
        chunk = pages[i:i + per]
        build(chunk, WORK / f"ans_strip_{chunk[0]:02d}.jpg")