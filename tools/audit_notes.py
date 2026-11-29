"""对含矩阵/行列式的判断题做数值核算，找出「备注与事实不符」的条目。"""
from __future__ import annotations

import re
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from qdata import QUESTIONS  # noqa: E402

MAT = re.compile(r"\{M:([^}]+)\}")


def parse(inner: str):
    rows = []
    for line in inner.split("|"):
        cells = []
        for c in line.split(","):
            c = c.strip()
            try:
                cells.append(Fraction(c.replace("−", "-")))
            except Exception:
                return None          # 含字母/参数，跳过
        rows.append(cells)
    if len({len(r) for r in rows}) != 1:
        return None
    return rows


def det(m):
    n = len(m)
    if n == 1:
        return m[0][0]
    total = Fraction(0)
    for j in range(n):
        minor = [row[:j] + row[j + 1:] for row in m[1:]]
        total += (-1) ** j * m[0][j] * det(minor)
    return total


def main() -> None:
    for no, stem, ans, topics, note in QUESTIONS:
        mats = MAT.findall(stem)
        if not mats:
            continue
        parsed = [parse(x) for x in mats]
        parsed = [p for p in parsed if p]
        if not parsed:
            print(f"Q{no}: 含参数，跳过 -> {stem[:48]}")
            continue

        facts = []
        for p in parsed:
            if len(p) == len(p[0]):
                facts.append(f"det={det(p)}")
        if len(parsed) == 2:
            a, b = parsed
            t = [list(r) for r in zip(*a)]
            facts.append("两矩阵互为转置" if t == b else "两矩阵不互为转置")
        print(f"Q{no}: {' | '.join(facts)}   答案={ans}   备注={note or '—'}")


if __name__ == "__main__":
    main()