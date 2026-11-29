"""按题裁切答案解析（第 1–3 讲已人工核对块号）。

MANIFEST: 题号 -> (答案页, 起始块号)
裁切区间 = 本题起始块 → 下一题起始块；跨页则拼接（页眉块自动跳过）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cropscan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PDF = (r"D:\张宇考研数学基础30讲-基础300题【线性代数分册】2024版 -- 张宇 -- 2023 "
       r"-- 北京理工大学出版社 -- bfb756880c9d977e7b82936d3d9dd968 -- Anna’s Archive.pdf")
OUT = ROOT / "web" / "assets" / "scan" / "answers_q"

# 题号: (页, 起始块)  —— 逐页对照块图人工确认
MANIFEST: dict[str, tuple[int, int]] = {
    # 第1讲
    "1.1": (17, 3), "1.2": (17, 7), "1.3": (17, 8), "1.4": (17, 12), "1.5": (17, 15),
    "1.6": (18, 8), "1.7": (18, 15), "1.8": (18, 20),
    "1.9": (19, 3), "1.10": (19, 9),
    # 第2讲
    "2.1": (20, 3), "2.2": (20, 7), "2.3": (20, 9), "2.4": (20, 11), "2.5": (20, 16),
    "2.6": (21, 2), "2.7": (21, 4), "2.8": (21, 9), "2.9": (21, 14), "2.10": (21, 22),
    "2.11": (22, 6), "2.12": (22, 11), "2.13": (22, 16), "2.14": (22, 18),
    "2.15": (23, 4),
    # 第3讲
    "3.1": (24, 3), "3.2": (24, 11), "3.3": (24, 20), "3.4": (24, 31),
    "3.5": (25, 3), "3.6": (25, 10), "3.7": (25, 17), "3.8": (25, 20),
    "3.9": (26, 20), "3.10": (26, 31),
    "3.11": (27, 3), "3.12": (27, 10), "3.13": (27, 17),
    "3.14": (28, 4),
}

_cache: dict[int, dict] = {}


def page_blocks(page_no: int) -> dict:
    if page_no in _cache:
        return _cache[page_no]
    img = cropscan.page_image(PDF, page_no)
    prof = cropscan.ink_rows(img)
    scale = img.height / len(prof)
    blocks, _ = cropscan.find_blocks(prof)
    data = {"img": img, "blocks": blocks, "scale": scale, "h": img.height}
    _cache[page_no] = data
    return data


def block_bbox(page_no: int, idx: int) -> tuple[int, int]:
    d = page_blocks(page_no)
    b = d["blocks"][idx - 1]
    return int(b.top * d["scale"]), int(b.bottom * d["scale"])


def crop_between(page_no: int, start_block: int, end_top: int | None) -> Image.Image:
    """从 start_block 顶部裁到 end_top（None 表示到页底）。

    跨页拼接时，续页顶部会带「张宇考研数学基础30讲」页眉，
    页底会带页码，这里按页面高度比例裁掉。
    """
    d = page_blocks(page_no)
    top, _ = block_bbox(page_no, start_block)
    bottom = end_top if end_top is not None else d["h"]

    h = d["h"]
    top_cut = 0
    if start_block == 1 and end_top is not None and top < h * 0.12:
        top_cut = int(h * 0.055)          # 续页页眉
    bottom_cut = 0
    if end_top is None or end_top > h * 0.9:
        bottom_cut = int(h * 0.035)       # 页脚页码
    top_px = max(0, top - 8) + top_cut
    bot_px = min(h, bottom + 6) - bottom_cut
    if bot_px <= top_px + 10:
        bot_px = min(h, top_px + 10)
    return d["img"].crop((0, top_px, d["img"].width, bot_px))


def build(pairs: list[tuple[str, int, int]]) -> None:
    """pairs: [(题号, 页, 起始块)] 按顺序，相邻两项决定区间。"""
    OUT.mkdir(parents=True, exist_ok=True)
    made = []
    for i, (no, pno, blk) in enumerate(pairs):
        if i + 1 < len(pairs):
            nxt_no, nxt_p, nxt_blk = pairs[i + 1]
        else:
            nxt_no, nxt_p, nxt_blk = None, None, None

        parts = []
        if nxt_p == pno and nxt_blk is not None:
            end_top, _ = block_bbox(pno, nxt_blk)
            parts.append(crop_between(pno, blk, end_top))
        else:
            parts.append(crop_between(pno, blk, None))       # 本页剩余
            p = pno + 1
            while nxt_p is not None and p < nxt_p:
                d = page_blocks(p)
                parts.append(d["img"].crop((0, 0, d["img"].width, d["h"])))
                p += 1
            if nxt_p is not None:
                end_top, _ = block_bbox(nxt_p, nxt_blk)
                parts.append(crop_between(nxt_p, 1, end_top))

        imgs = [cropscan.enhance(x, target_width=2000) for x in parts]
        gap = 16
        W = max(x.width for x in imgs)
        H = sum(x.height for x in imgs) + gap * (len(imgs) - 1)
        canvas = Image.new("L", (W, H), 255)
        d2 = ImageDraw.Draw(canvas)
        y = 0
        for k, im in enumerate(imgs):
            canvas.paste(im, (0, y))
            y += im.height
            if k < len(imgs) - 1:
                for x in range(0, W, 18):
                    d2.line([(x, y + gap // 2), (x + 9, y + gap // 2)], fill=175, width=2)
                y += gap
        path = OUT / f"ans_{no}.jpg"
        canvas.save(path, quality=88, optimize=True, progressive=True)
        made.append({"no": no, "img": str(path.relative_to(ROOT / "web")).replace("\\", "/"),
                     "w": canvas.width, "h": canvas.height, "page": pno,
                     "pages": len(imgs)})
        print(f"  {no:>5}  {canvas.width}x{canvas.height}  {path.stat().st_size // 1024:>3} KB"
              f"  页数 {len(imgs)}")

    meta = ROOT / "work" / "scan" / "answers_q.json"
    meta.write_text(json.dumps(made, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum((ROOT / "web" / m["img"]).stat().st_size for m in made)
    print(f"\n共 {len(made)} 题，合计 {total // 1024} KB -> {meta}")


if __name__ == "__main__":
    pairs = sorted(MANIFEST.items(), key=lambda kv: (kv[1][0], kv[1][1]))
    ordered = [(no, p, b) for no, (p, b) in pairs]
    build(ordered)