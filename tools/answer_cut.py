"""按题定位答案页上的解答区间，并裁成单题图片。

思路
----
答案版式：正文段落顶格，而每道题的解答「题号 答案 解…」整体右移若干字。
所以先统计本页的「正文左边距」（出现最多的行首位置），
再把比它右移 4%–10% 页宽、且行首字块很窄的行判为解答起点。

裁切区间 = 本题起点 → 下一题起点（跨页则整页接续后拼接）。
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cropscan  # noqa: E402
from answer_detect import first_token  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PDF = (r"D:\张宇考研数学基础30讲-基础300题【线性代数分册】2024版 -- 张宇 -- 2023 "
       r"-- 北京理工大学出版社 -- bfb756880c9d977e7b82936d3d9dd968 -- Anna’s Archive.pdf")

# 每页应有的解答起点数（按答案页上出现的题号人工核对过）
EXPECTED = {
    17: 5, 18: 3, 19: 2, 20: 5, 21: 5, 22: 4, 23: 1,
    24: 4, 25: 4, 26: 2, 27: 3, 28: 1,
    29: 4, 30: 2, 31: 4, 32: 2, 33: 1, 34: 0,
    35: 8, 36: 4, 37: 1,
    38: 5, 39: 4, 40: 2, 41: 2, 42: 2,
}

_cache: dict[int, dict] = {}


def analyze(page_no: int) -> dict:
    if page_no in _cache:
        return _cache[page_no]
    img = cropscan.page_image(PDF, page_no)
    prof = cropscan.ink_rows(img)
    scale = img.height / len(prof)
    blocks, _ = cropscan.find_blocks(prof)
    W = img.width

    rows = []
    for i, b in enumerate(blocks):
        top, bot = int(b.top * scale), int(b.bottom * scale)
        if bot - top < 8:
            continue
        start, width, gap = first_token(img, top, bot)
        rows.append({"i": i, "top": top, "bot": bot, "x": start, "w": width})

    # 正文左边距 = 出现最多的行首位置（按 0.4% 页宽分箱）
    bins = Counter(round(r["x"] / (W * 0.004)) for r in rows)
    body_bin = bins.most_common(1)[0][0] if bins else 0
    body_x = body_bin * W * 0.004

    starts = []
    for r in rows:
        off = (r["x"] - body_x) / W
        if 0.035 <= off <= 0.105 and r["w"] <= W * 0.05:
            starts.append(r)

    data = {"img": img, "blocks": blocks, "scale": scale, "rows": rows,
            "starts": starts, "body_x": body_x}
    _cache[page_no] = data
    return data


def main() -> None:
    pages = sorted(EXPECTED)
    total_hit = total_exp = 0
    for p in pages:
        d = analyze(p)
        got = len(d["starts"])
        exp = EXPECTED[p]
        total_hit += got
        total_exp += exp
        flag = "OK " if got == exp else "!! "
        print(f"{flag}p{p}: 检出 {got}，应为 {exp}")
    print(f"\n合计检出 {total_hit} / 应为 {total_exp}")


if __name__ == "__main__":
    main()