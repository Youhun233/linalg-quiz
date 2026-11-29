"""在答案页上定位每道题解答的起始行。

答案版式：每个解答以「题号 答案 解…」开头，题号贴在左侧页边距，
且题号是个很短的字块（如 `3.8`），后面紧跟一段空白再是正文。
正文行要么以汉字起头（连成长块），要么缩进。

所以用三个特征就能挑出候选行：
    1. 最左墨迹贴近页边距
    2. 首个墨块很窄（题号）
    3. 首块之后有明显空白
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cropscan  # noqa: E402

PDF = (r"D:\张宇考研数学基础30讲-基础300题【线性代数分册】2024版 -- 张宇 -- 2023 "
       r"-- 北京理工大学出版社 -- bfb756880c9d977e7b82936d3d9dd968 -- Anna’s Archive.pdf")


def first_token(img, top: int, bottom: int) -> tuple[int, int, int]:
    band = img.crop((0, top, img.width, bottom)).convert("L")
    arr = np.asarray(band, dtype=np.uint8)
    cols = (arr < 190).sum(axis=0) > 0
    n = len(cols)
    i = 0
    while i < n and not cols[i]:
        i += 1
    start = i
    j = i
    while j < n and cols[j]:
        j += 1
    width = j - i
    k = j
    while k < n and not cols[k]:
        k += 1
    return start, width, k - j


def detect(page_no: int, *, indent_lo=0.115, indent_hi=0.215,
           max_token=0.05):
    """判定解答起始行。

    版式规律：正文段落顶格（左边距约 0.09W），而每道题的解答
    「题号 答案 解…」整体右移约一个字，落在 0.12–0.21W 之间；
    且行首的题号字块很窄。
    """
    img = cropscan.page_image(PDF, page_no)
    prof = cropscan.ink_rows(img)
    scale = img.height / len(prof)
    blocks, _ = cropscan.find_blocks(prof)
    W = img.width
    hits = []
    for idx, b in enumerate(blocks):
        top = int(b.top * scale)
        bot = int(b.bottom * scale)
        if bot - top < 8:
            continue
        start, width, gap = first_token(img, top, bot)
        if indent_lo * W <= start <= indent_hi * W and 0 < width <= max_token * W:
            hits.append({"block": idx + 1, "y": top, "start": start,
                         "w": width, "gap": gap})
    return img, blocks, hits


if __name__ == "__main__":
    pages = [int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 else list(range(17, 43))
    total = 0
    for p in pages:
        img, blocks, hits = detect(p)
        total += len(hits)
        print(f"p{p}: 块 {len(blocks):>3}  候选解答起点 {len(hits)}")
    print("合计候选", total)