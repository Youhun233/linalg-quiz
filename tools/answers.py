"""答案解析与配对：把卷末答案挂回每道题。

支持的答案排版
--------------
1. 逐条：       1.√  2.×  3.√
2. 密排：       1．√ 2．× 3．×
3. 区间：       1-5 ×√×√×   或   1~5：×××√√
4. 选择题：     1.A  2.B  3.CD
5. 长答案：     1. 因为 ... 所以 ...
6. 带小标题：   一、判断题  1.√ ...

配对策略：先按题号精确匹配；若答案编号与题目编号对不上（常见于分卷编号），
退化为按顺序对齐，并把结果标为 position_aligned 供人工确认。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

from pdfio import Line, Page
from segment import normalize

# ---------------------------------------------------------------- 判断题符号

TRUE_TOKENS = {"√", "✓", "✔", "T", "t", "对", "正确", "是", "Y", "y"}
FALSE_TOKENS = {"×", "✗", "✘", "x", "X", "F", "f", "错", "错误", "否", "N", "n"}


def norm_judge(raw: str) -> str:
    """判断题答案归一化为 '对' / '错' / 原样。"""
    s = raw.strip().strip("。.，,")
    if s in TRUE_TOKENS:
        return "对"
    if s in FALSE_TOKENS:
        return "错"
    if s.startswith("对") or s.startswith("正确"):
        return "对"
    if s.startswith("错") or s.startswith("错误"):
        return "错"
    return raw.strip()


# ---------------------------------------------------------------- 结构

@dataclass
class AnswerItem:
    no: int
    raw: str = ""
    section: str = ""
    page: int = 0
    flags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "no": self.no,
            "raw": self.raw,
            "section": self.section,
            "page": self.page,
            "flags": self.flags,
        }


_ANSWER_HEAD_RE = re.compile(
    r"^\s*(参考答案|标准答案|答\s*案|答案与解析|答案及解析|判断题答案)\s*[:：]?\s*$"
)
_SECTION_HEAD_RE = re.compile(r"^[（(]?\s*[一二三四五六七八九十\d]{1,3}\s*[）)、.．]\s*(.+?)\s*$")

_NUM_LINE_RE = re.compile(r"^\s*(\d{1,3})\s*[.．、:：)）]\s*(.*)$")
# 密排答案：一行里塞多道题的答案，每题答案只有一个字符（判断/选择）
_DENSE_RE = re.compile(
    r"(\d{1,3})\s*[.．、:：)）]\s*([√×✓✗✔✘A-Ha-h])(?=\s|$|\d|[,，;；])"
)


def _dense_pairs(text: str) -> list[tuple[int, str]] | None:
    ms = list(_DENSE_RE.finditer(text))
    if len(ms) < 2:
        return None
    return [(int(m.group(1)), m.group(2)) for m in ms]
_RANGE_RE = re.compile(
    r"(\d{1,3})\s*[-—~～至]\s*(\d{1,3})\s*[:：]?\s*([√×✓✗对错A-Ha-h]{2,})"
)


def _split_range(line: str) -> list[tuple[int, str]] | None:
    """解析 '1-5 ×√×√×' 这种区间式答案。"""
    m = _RANGE_RE.search(line)
    if not m:
        return None
    a, b = int(m.group(1)), int(m.group(2))
    payload = m.group(3)
    if b - a + 1 != len(payload):
        return None
    return [(a + i, ch) for i, ch in enumerate(payload)]


def parse_answers(pages: Iterable[Page]) -> list[AnswerItem]:
    """从答案页文字里抽取 (题号, 答案)。"""
    items: list[AnswerItem] = []
    seen_heading = False
    section = ""

    for page in pages:
        for line in page.lines:
            text = normalize(line.text)
            if not text:
                continue

            if _ANSWER_HEAD_RE.match(text):
                seen_heading = True
                continue

            sec = _SECTION_HEAD_RE.match(text)
            if sec and re.search(r"题", sec.group(1)) and len(text) < 40:
                section = sec.group(1).strip()
                continue

            ranged = _split_range(text)
            if ranged:
                for no, val in ranged:
                    items.append(AnswerItem(no=no, raw=val, section=section, page=page.no))
                continue

            dense = _dense_pairs(text)
            if dense:
                for no, val in dense:
                    items.append(AnswerItem(no=no, raw=val, section=section, page=page.no))
                continue

            m = _NUM_LINE_RE.match(text)
            if m:
                no = int(m.group(1))
                body = m.group(2).strip()
                items.append(AnswerItem(no=no, raw=body, section=section, page=page.no))
                continue

            # 续行：接在最后一个答案后面
            if items:
                items[-1].raw = (items[-1].raw + " " + text).strip()

    # 合并重复题号
    merged: dict[int, AnswerItem] = {}
    for it in items:
        if it.no in merged:
            prev = merged[it.no]
            prev.raw = (prev.raw + " " + it.raw).strip()
            prev.flags.append("duplicate_no")
        else:
            merged[it.no] = it

    out = [merged[k] for k in sorted(merged)]
    for it in out:
        if not it.raw:
            it.flags.append("empty_answer")
        if len(it.raw) > 300:
            it.flags.append("long_answer")
    if not seen_heading and out:
        out[0].flags.append("no_heading_found")
    return out


# ---------------------------------------------------------------- 配对

def match_answers(questions: list[dict], answers: list[AnswerItem]) -> dict:
    """把答案挂到题目上。

    返回 {matched: {...}, report: {...}}；题目 dict 会被原地写入 answer 字段。
    """
    by_no = {a.no: a for a in answers}
    q_nos = [q["no"] for q in questions]
    unique_q = set(q_nos)
    dup = len(unique_q) != len(q_nos)      # 分区各自从 1 编号，题号会重复

    exact = sum(1 for n in unique_q if n in by_no)
    extra = sorted(set(by_no) - unique_q)
    missing = sorted(unique_q - set(by_no))

    mode = "exact"
    applied: dict[int, AnswerItem] = {}
    use_position = False

    if dup:
        # 题号重复说明各分区独立编号，只能按出现顺序对齐
        ordered = [by_no[k] for k in sorted(by_no)]
        if len(ordered) == len(questions):
            use_position = True
            mode = "position_aligned"
        else:
            mode = "partial"
    elif exact < len(unique_q) * 0.9:
        ordered = [by_no[k] for k in sorted(by_no)]
        if len(ordered) >= len(questions) * 0.8:
            use_position = True
            mode = "position_aligned"
        else:
            mode = "partial"

    if use_position:
        ordered = [by_no[k] for k in sorted(by_no)]
        for idx, a in zip(range(len(questions)), ordered):
            applied[idx] = a
    else:
        for idx, q in enumerate(questions):
            if q["no"] in by_no:
                applied[idx] = by_no[q["no"]]

    for idx, q in enumerate(questions):
        a = applied.get(idx)
        if a is None:
            q["answer"] = ""
            q["flags"] = list(dict.fromkeys(q.get("flags", []) + ["answer_missing"]))
            continue
        q["answer"] = a.raw
        q["answer_page"] = a.page
        if q.get("type") == "judge":
            q["answer_norm"] = norm_judge(a.raw)
            if q["answer_norm"] not in ("对", "错"):
                q["answer_norm"] = ""
                q["flags"] = list(dict.fromkeys(q.get("flags", []) + ["judge_unparsed"]))
        if len(a.raw) > 40:
            q["analysis"] = a.raw
        if mode == "position_aligned":
            q["flags"] = list(dict.fromkeys(q.get("flags", []) + ["position_aligned"]))

    report = {
        "mode": mode,
        "questions": len(questions),
        "answers": len(answers),
        "matched": len(applied),
        "missing": missing[:50],
        "missing_count": len(missing),
        "extra": extra[:50],
        "extra_count": len(extra),
        "matched_ratio": round(len(applied) / max(1, len(questions)), 4),
    }
    return {"applied": applied, "report": report}


def check_judge_answer_shape(questions: list[dict]) -> list[dict]:
    """检查判断题答案是否符合 对/错，返回可疑清单。"""
    bad: list[dict] = []
    for q in questions:
        if q.get("type") != "judge":
            continue
        norm = q.get("answer_norm", "")
        if norm not in ("对", "错"):
            bad.append({
                "no": q["no"],
                "answer": q.get("answer", ""),
                "stem": q.get("stem", "")[:40],
            })
    return bad