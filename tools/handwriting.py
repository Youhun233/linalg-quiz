"""从手写 Ink 注释里读出判断题答案（✓ / ✗）。

定位思路
--------
答案不是打字内容，而是老师在每题末尾 `()` 右侧手画的对勾或叉。
所以：先用文字层算出每题的基线 y 和文字末端 x，再到该处右侧找笔迹。

判读思路
--------
- 叉：两笔相交，或一笔里方向反复
- 勾：一笔，最低点偏左，右端明显抬高
拿不准的标 `？`，交给人工复核，绝不猜。
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pdfmini import PDFDoc, extract_page_text, shows_to_lines  # noqa: E402

Point = tuple[float, float]


@dataclass
class Mark:
    page: int
    no: int
    answer: str = ""          # 对 / 错 / ？
    confidence: float = 0.0
    bbox: tuple[float, float, float, float] = (0, 0, 0, 0)
    strokes: int = 0

    def to_dict(self) -> dict:
        return {
            "no": self.no, "page": self.page, "answer": self.answer,
            "confidence": round(self.confidence, 2), "strokes": self.strokes,
            "bbox": [round(v, 1) for v in self.bbox],
        }


def load_ink(doc: PDFDoc, page: dict) -> list[list[Point]]:
    out: list[list[Point]] = []
    for a in (doc.get(page, "Annots") or []):
        obj = doc.resolve(a)
        if not isinstance(obj, dict) or obj.get("Subtype") != "Ink":
            continue
        for raw in (doc.resolve(obj.get("InkList")) or []):
            pts = list(zip(raw[0::2], raw[1::2]))
            if len(pts) >= 2:
                out.append(pts)
    return out


def bbox_of(strokes: list[list[Point]]) -> tuple[float, float, float, float]:
    xs = [p[0] for st in strokes for p in st]
    ys = [p[1] for st in strokes for p in st]
    return (min(xs), min(ys), max(xs), max(ys))


def _crossing(strokes: list[list[Point]]) -> bool:
    def ccw(a, b, c):
        return (c[1] - a[1]) * (b[0] - a[0]) - (b[1] - a[1]) * (c[0] - a[0])

    def seg_cross(p1, p2, p3, p4) -> bool:
        d1, d2 = ccw(p3, p4, p1), ccw(p3, p4, p2)
        d3, d4 = ccw(p1, p2, p3), ccw(p1, p2, p4)
        return (d1 * d2 < 0) and (d3 * d4 < 0)

    segs = []
    for st in strokes:
        for a, b in zip(st, st[1:]):
            segs.append((a, b))
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            if seg_cross(*segs[i], *segs[j]):
                return True
    return False


def classify(strokes: list[list[Point]]) -> tuple[str, float]:
    """判勾/叉。"""
    strokes = [st for st in strokes if len(st) >= 2]
    if not strokes:
        return "？", 0.0

    bb = bbox_of(strokes)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    if w < 4 and h < 4:
        return "？", 0.1

    # 多笔相交 → 叉
    if len(strokes) >= 2 and _crossing(strokes):
        return "错", 0.9

    main = max(strokes, key=lambda st: max(p[0] for p in st) - min(p[0] for p in st))
    pts = [(p[0], p[1]) for p in main]
    if len(pts) < 4:
        return "？", 0.3
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    span_x = max(x1 - x0, 1e-6)
    span_y = max(y1 - y0, 1e-6)

    low_i = min(range(len(ys)), key=lambda i: ys[i])
    low_rel = (xs[low_i] - x0) / span_x
    end_y = ys[-1] if xs[-1] > xs[0] else ys[0]
    rise = (end_y - y0) / span_y

    reversals = 0
    last = 0
    for a, b in zip(xs, xs[1:]):
        d = b - a
        if abs(d) < 1e-6:
            continue
        s = 1 if d > 0 else -1
        if last and s != last:
            reversals += 1
        last = s

    # 勾：右端抬高、最低点偏左、横向基本单向
    if rise > 0.5 and low_rel <= 0.75 and reversals <= 1 and span_x > span_y * 0.6:
        return "对", 0.85
    if reversals >= 2:
        return "错", 0.8
    if rise < 0.25:
        return "错", 0.6
    return "？", 0.4


def extract_answers(pdf_path: str | Path) -> tuple[list[Mark], dict]:
    doc = PDFDoc(pdf_path)
    marks: list[Mark] = []
    stats = {"pages": 0, "questions": 0, "found": 0}

    for pno in range(len(doc.pages())):
        page = doc.pages()[pno]
        shows, _ = extract_page_text(doc, page)
        lines = shows_to_lines(shows, pno + 1)
        ink = load_ink(doc, page)
        stats["pages"] += 1

        for ln in lines:
            m = re.match(r"^\s*(\d{1,3})\s*\.", ln.text)
            if not m:
                continue
            stats["questions"] += 1
            baseline = ln.bbox[3] - (ln.bbox[3] - ln.bbox[1]) * 0.25
            end = ln.bbox[2]

            near: list[list[Point]] = []
            for st in ink:
                xs = [p[0] for p in st]
                ys = [p[1] for p in st]
                if not xs:
                    continue
                cx = sum(xs) / len(xs)
                cy = sum(ys) / len(ys)
                if end - 8 <= cx <= end + 130 and baseline - 14 <= cy <= baseline + 18:
                    # 过滤退化的点状/线状噪声
                    if (max(xs) - min(xs)) < 3 and (max(ys) - min(ys)) < 3:
                        continue
                    near.append(st)

            if not near:
                marks.append(Mark(page=pno + 1, no=int(m.group(1)), answer="？",
                                  confidence=0.0, strokes=0))
                continue

            ans, conf = classify(near)
            marks.append(Mark(page=pno + 1, no=int(m.group(1)), answer=ans,
                              confidence=conf, bbox=bbox_of(near), strokes=len(near)))
            stats["found"] += 1

    marks.sort(key=lambda m: m.no)
    return marks, stats


if __name__ == "__main__":
    from collections import Counter
    import json

    src = sys.argv[1] if len(sys.argv) > 1 else r"D:\期末复习判断题答案.pdf"
    marks, stats = extract_answers(src)
    print(json.dumps(stats, ensure_ascii=False))
    print(Counter(m.answer for m in marks))
    for m in marks:
        if m.answer != "对":
            print(f"  {m.no:3d} {m.answer} conf={m.confidence} strokes={m.strokes} "
                  f"bbox={[round(v) for v in m.bbox]}")