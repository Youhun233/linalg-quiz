"""实验：能否自动识别「题号」位置，从而自动切题。

思路
----
题号有很强的版式特征：
    [左页边距] 「1.1」 [固定间距] 题干文字……
    而续行是「则|B|=___」这种从边距直接开始的整句，
    选项行是「(A)」但整体缩进更深。

所以只看三件事就能区分：
    1. 左端墨迹的起始 x（题号贴边距）
    2. 首个小块的宽度（题号很窄，约 2–4 个字宽）
    3. 小块之后的空白宽度（题号后必有较大空隙）

这里不做 OCR，纯几何特征。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cropscan  # noqa: E402


def column_profile(img: Image.Image, top: int, bottom: int,
                   x0: int = 0, x1: int | None = None) -> np.ndarray:
    """指定纵向区间内的列墨迹数。"""
    region = img.crop((x0, top, x1 or img.width, bottom)).convert("L")
    arr = np.asarray(region, dtype=np.uint8)
    return (arr < 190).sum(axis=0)


def first_token(feat: np.ndarray, min_gap: int) -> tuple[int, int, int]:
    """返回 (起点, 首块结束, 首块后的空白宽度)。"""
    cols = feat > 0
    n = len(cols)
    i = 0
    while i < n and not cols[i]:
        i += 1
    start = i
    while i < n and cols[i]:
        i += 1
    first_end = i
    gap = 0
    while i < n and not cols[i]:
        gap += 1
        i += 1
    return start, first_end - start, gap


def features_for_page(pdf: str, page_no: int) -> list[dict]:
    img = cropscan.page_image(pdf, page_no)
    prof = cropscan.ink_rows(img)
    scale = img.height / len(prof)
    blocks, _ = cropscan.find_blocks(prof)

    rows = []
    for i, b in enumerate(blocks):
        top = int(b.top * scale)
        bottom = int(b.bottom * scale)
        # 只取该块的第一行（约 1.4 倍字高）
        band = img.crop((0, top, img.width, min(bottom, top + int(120 * scale / 4.9))))
        feat = column_profile(band, 0, band.height)
        start, width, gap = first_token(feat, int(img.width * 0.004))
        rows.append({
            "block": i + 1,
            "left": start,
            "token_w": width,
            "gap": gap,
            "left_rel": round(start / img.width, 4),
            "token_rel": round(width / img.width, 4),
            "gap_rel": round(gap / img.width, 4),
        })
    return rows


if __name__ == "__main__":
    src = sys.argv[1]
    page = int(sys.argv[2])
    known = {int(x) for x in sys.argv[3].split(",")} if len(sys.argv) > 3 else set()
    rows = features_for_page(src, page)
    print(f"{'块':>3} {'左边距':>7} {'首块宽':>7} {'空隙':>7}   判定")
    for r in rows:
        guess = ""
        if r["token_rel"] < 0.032 and r["gap_rel"] > 0.006 and r["left_rel"] < 0.05:
            guess = "题首?"
        mark = "  ← 已知题首" if r["block"] in known else ""
        print(f"{r['block']:>3} {r['left_rel']:>7.3f} {r['token_rel']:>7.3f} "
              f"{r['gap_rel']:>7.3f}   {guess}{mark}")