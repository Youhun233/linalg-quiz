"""题库切分器：把散落的文字行还原成一道一道的题。

处理的问题
----------
1. 题型分区标题：一、判断题（每小题 1 分，共 10 分）
2. 题号格式杂：1. / 1、/ 1．/ 1) / （1）
3. 选项分行或挤在同一行：A. xx  B. xx  C. xx  D. xx
4. 跨行续行、跨页断题
5. 小题号 (1)(2)(3) 不当成新题
6. 公式碎片、√ × 判断题符号

输出带题目区域包围盒，便于后续裁剪成图做人工复核。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

from pdfio import Line, Page

# ---------------------------------------------------------------- 归一化

_FW = {ord("０") + i: ord("0") + i for i in range(10)}
_FW.update({ord("Ａ") + i: ord("A") + i for i in range(26)})
_FW.update({ord("ａ") + i: ord("a") + i for i in range(26)})
_FW.update({
    ord("（"): "(", ord("）"): ")", ord("，"): ",", ord("："): ":",
    ord("；"): ";", ord("！"): "!", ord("？"): "?", ord("　"): " ",
})


def normalize(text: str) -> str:
    """全角转半角，压缩空白；保留 √ × 等符号不动。"""
    t = text.translate(_FW)
    t = t.replace("\u00a0", " ").replace("\u3000", " ")
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


# ---------------------------------------------------------------- 题型识别

TYPE_KEYWORDS: list[tuple[str, list[str]]] = [
    ("judge", ["判断"]),
    ("multi_choice", ["多选", "多项选择"]),
    ("single_choice", ["单选", "选择"]),
    ("fill_blank", ["填空"]),
    ("proof", ["证明"]),
    ("calculation", ["计算", "解答", "求解"]),
    ("essay", ["简答", "综合", "论述", "应用"]),
]

TYPE_LABEL = {
    "judge": "判断题",
    "single_choice": "单项选择题",
    "multi_choice": "多项选择题",
    "fill_blank": "填空题",
    "calculation": "计算题",
    "proof": "证明题",
    "essay": "综合题",
    "unknown": "其他",
}


def infer_type(name: str) -> str:
    for t, kws in TYPE_KEYWORDS:
        if any(k in name for k in kws):
            return t
    return "unknown"


_CN_NUM = "一二三四五六七八九十"


_SECTION_RE = re.compile(
    rf"^[（(]?\s*([{_CN_NUM}]+|\d{{1,2}})\s*[）)、.．]\s*(.+?)\s*$"
)


def match_section(line: str) -> tuple[str, str] | None:
    """识别题型分区标题，返回 (section 名, 题型)。"""
    s = normalize(line)
    if len(s) > 60:                     # 标题不会太长
        return None
    m = _SECTION_RE.match(s)
    if not m:
        return None
    name = m.group(2)
    # 去掉分值说明
    # 标题行不会以句号/逗号收尾，也不会太长
    if re.search(r"[。．.，,；;：:!！?？…]$", name):
        return None
    clean = re.sub(r"[（(][^（()）]*分[^（()）]*[)）]", "", name).strip()
    clean = re.sub(r"\s{2,}", " ", clean)
    if not clean or len(clean) > 24:
        return None
    qtype = infer_type(clean)
    # 必须是可识别的题型名，否则「1. 第一题。」这类题号行会被误当分区
    if qtype == "unknown":
        return None
    # 分区标题通常以「题」结尾；带「（每小题 x 分）」的也算强证据。
    # 这条能挡住「1. 计算行列式」被误判成「计算题」分区。
    has_score = re.search(r"[（(][^（()）]*分[^（()）]*[)）]", name) is not None
    if not (clean.endswith("题") or has_score):
        return None
    return clean, qtype


# ---------------------------------------------------------------- 题号识别

_Q_START_RE = re.compile(
    r"^(\d{1,3})\s*(?:[.．、,，:：]\)?|\))\s*(.*)$"
)
_Q_START_PAREN_RE = re.compile(r"^[（(]\s*(\d{1,3})\s*[）)]\s*(.*)$")
_OPTION_RE = re.compile(r"^[（(]?\s*([A-H])\s*[）)、.．:：]\s*(.*)$")
_INLINE_OPT_RE = re.compile(r"(?<!\S)([A-H])\s*[.．、)）]\s*")


def match_question_start(line: str) -> tuple[int, str] | None:
    """识别新题的起始行，返回 (题号, 题号后的文字)。"""
    s = normalize(line)
    m = _Q_START_RE.match(s)
    if m:
        num = int(m.group(1))
        rest = m.group(2).strip()
        # 排除 "3.14"、"1)" 之类的噪声：题号过大或后面紧跟数字
        if num <= 300 and not re.match(r"^\d", rest):
            if rest or num:
                return num, rest
    m = _Q_START_PAREN_RE.match(s)
    if m:
        num = int(m.group(1))
        rest = m.group(2).strip()
        if num <= 300 and not re.match(r"^\d", rest):
            return num, rest
    return None


def match_option(line: str) -> tuple[str, str] | None:
    s = normalize(line)
    m = _OPTION_RE.match(s)
    if not m:
        return None
    key, rest = m.group(1), m.group(2).strip()
    # 排除 "A" 后面直接接中文、构成正文的情况：要求有分隔符已由正则保证
    return key, rest


def find_option_run(text: str) -> tuple[str, list[tuple[str, str]]] | None:
    """在一段文字里找连续的 A/B/C/D 选项块。

    返回 (选项前的题干文字, [(键, 内容)])；找不到返回 None。
    """
    s = normalize(text)
    marks = list(_INLINE_OPT_RE.finditer(s))
    if len(marks) < 2:
        return None

    best: list[re.Match] = []
    for i, m in enumerate(marks):
        if m.group(1) != "A":
            continue
        run: list[re.Match] = []
        for m2 in marks[i:]:
            expect = chr(ord("A") + len(run))
            if m2.group(1) == expect:
                run.append(m2)
            else:
                break
        if len(run) > len(best):
            best = run
    if len(best) < 2:
        return None

    prefix = s[:best[0].start()].strip()
    opts: list[tuple[str, str]] = []
    for j, m in enumerate(best):
        end = best[j + 1].start() if j + 1 < len(best) else len(s)
        body = s[m.end():end].strip()
        if not body:            # 「A、B、C 三矩阵」这种会被拦下
            return None
        opts.append((m.group(1), body))

    # 选项内容通常短；过长说明是正文里恰好出现了 A. B.
    if sum(len(o[1]) for o in opts) > 240:
        return None
    return prefix, opts


def split_inline_options(text: str) -> list[tuple[str, str]] | None:
    """整行都是选项时（行首就是 A.），返回选项列表。"""
    got = find_option_run(text)
    if got is None:
        return None
    prefix, opts = got
    if len(prefix) > 2:         # 行首还有别的内容，说明不是纯选项行
        return None
    return opts


# ---------------------------------------------------------------- 数据结构

@dataclass
class Option:
    key: str
    text: str

    def to_dict(self) -> dict:
        return {"key": self.key, "text": self.text}


@dataclass
class Question:
    no: int
    section: str
    type: str
    stem: str = ""
    options: list[Option] = field(default_factory=list)
    pages: list[int] = field(default_factory=list)
    bbox: list[float] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    raw: str = ""

    def to_dict(self) -> dict:
        return {
            "no": self.no,
            "section": self.section,
            "type": self.type,
            "stem": self.stem,
            "options": [o.to_dict() for o in self.options],
            "pages": self.pages,
            "bbox": self.bbox,
            "flags": self.flags,
        }


# ---------------------------------------------------------------- 断行拼接

_CJK = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")
_HYPHEN_END = re.compile(r"[A-Za-z]-$")
# 行尾这些符号说明句子没完
_CONT_END = set("，,、；;：:（(【[《<+-×÷=<>≤≥")


def join_lines(prev: str, nxt: str) -> str:
    """把两行按中文/英文习惯拼起来。"""
    if not prev:
        return nxt
    if not nxt:
        return prev
    left = prev[-1]
    right = nxt[0]
    if _HYPHEN_END.search(prev) and right.isalpha():
        return prev[:-1] + nxt
    if _CJK.match(left) or _CJK.match(right):
        return prev + nxt
    if left in _CONT_END:
        return prev + nxt
    return prev + " " + nxt


# ---------------------------------------------------------------- 主切分逻辑

_MATH_CHARS = set("√×±∞∑∏∫∂∇αβγδεζηθικλμνξπρστυφχψωΓΔΘΛΞΠΣΦΨΩ≤≥≠≈≡∈∉⊂⊃∪∩∅→⇒⇔∴∵⊥∥⟨⟩")


def segment(pages: Iterable[Page]) -> tuple[list[dict], list[Question]]:
    """把页面行切成题目。返回 (分区列表, 题目列表)。"""
    sections: list[dict] = []
    questions: list[Question] = []

    cur_section = "未分区"
    cur_type = "unknown"
    cur: Question | None = None
    last_no = 0
    pending_opt: Option | None = None
    in_options = False
    in_sub = False          # 当前题已进入 (1)(2) 小题区

    def close_question() -> None:
        nonlocal cur, pending_opt
        if cur is None:
            return
        if pending_opt is not None:
            cur.options.append(pending_opt)
            pending_opt = None
        cur.stem = cur.stem.strip()
        cur.raw = cur.raw.strip()
        _finalize(cur)
        questions.append(cur)
        cur = None

    def start_question(no: int, rest: str, line: Line) -> None:
        nonlocal cur, last_no, in_options, in_sub
        close_question()
        cur = Question(
            no=no,
            section=cur_section,
            type=cur_type,
            pages=[line.page],
            bbox=list(line.bbox),
        )
        last_no = no
        in_options = False
        in_sub = False
        if getattr(line, "grid", False):
            cur.flags.append("layout_grid")
        stem = rest
        # 选项和题干挤在同一行：拆出 A/B/C/D
        if cur_type in ("single_choice", "multi_choice") and rest:
            got = find_option_run(rest)
            if got is not None:
                stem, opts = got
                cur.options = [Option(k, v) for k, v in opts]
                in_options = True
        cur.stem = stem
        cur.raw = rest

    for page in pages:
        for line in page.lines:
            text = normalize(line.text)
            if not text:
                continue

            sec = match_section(text)
            if sec is not None:
                close_question()
                cur_section, cur_type = sec
                sections.append({"name": sec[0], "type": sec[1]})
                continue

            qs = match_question_start(text)
            if qs is not None:
                no, rest = qs
                paren = re.match(r"^[（(]", text) is not None
                # （1）（2）这类：已进入小题区，或编号回退，都算小题
                is_sub = paren and cur is not None and (in_sub or no <= last_no)
                if is_sub:
                    in_sub = True
                    cur.stem = join_lines(cur.stem, text)
                    cur.raw = join_lines(cur.raw, text)
                    _grow(cur, line)
                    continue
                start_question(no, rest, line)
                continue

            if cur is None:
                # 还没有题目，可能是说明文字，先忽略但记录
                continue

            # 选项
            if in_options or cur.type in ("single_choice", "multi_choice"):
                inline = split_inline_options(text)
                if inline:
                    if pending_opt is not None:
                        cur.options.append(pending_opt)
                        pending_opt = None
                    for k, v in inline:
                        cur.options.append(Option(k, v))
                    in_options = True
                    cur.raw = join_lines(cur.raw, text)
                    _grow(cur, line)
                    continue

                opt = match_option(text)
                if opt is not None:
                    if pending_opt is not None:
                        cur.options.append(pending_opt)
                    pending_opt = Option(opt[0], opt[1])
                    in_options = True
                    cur.raw = join_lines(cur.raw, text)
                    _grow(cur, line)
                    continue

            if pending_opt is not None:
                pending_opt.text = join_lines(pending_opt.text, text)
            elif in_options:
                # 选项后又出现正文（如"解析"），回到题干
                cur.stem = join_lines(cur.stem, text)
            else:
                cur.stem = join_lines(cur.stem, text)
            cur.raw = join_lines(cur.raw, text)
            _grow(cur, line)

    close_question()
    return sections, questions


def _grow(q: Question, line: Line) -> None:
    if line.page not in q.pages:
        q.pages.append(line.page)
    if getattr(line, "grid", False) and "layout_grid" not in q.flags:
        # 行内残留大段空白：多半是矩阵/行列式，抽取后需要人工转 LaTeX
        q.flags.append("layout_grid")
    if not q.bbox:
        q.bbox = list(line.bbox)
    else:
        q.bbox = [
            min(q.bbox[0], line.bbox[0]),
            min(q.bbox[1], line.bbox[1]),
            max(q.bbox[2], line.bbox[2]),
            max(q.bbox[3], line.bbox[3]),
        ]


def _finalize(q: Question) -> None:
    """打质量标记，供人工复核排队。"""
    s = q.stem
    if len(s) < 4:
        q.flags.append("stem_too_short")
    if q.type in ("single_choice", "multi_choice") and len(q.options) < 2:
        q.flags.append("options_missing")
    if q.type == "single_choice" and len(q.options) != 4:
        q.flags.append(f"options_count_{len(q.options)}")
    if sum(1 for ch in s if ch in _MATH_CHARS) >= 2:
        q.flags.append("math_symbols")
    if re.search(r"[_＿]{2,}|\{\s*\}", s):
        q.flags.append("blank_marker")
    if re.search(r"[A-Za-z]\s*[-−]\s*[A-Za-z]", s) is None and re.search(r"[A-Za-z]{3,}", s) and q.type == "judge":
        pass
    # 明显的乱码：连续奇怪字符
    if re.search(r"[\ufffd]{1,}", s):
        q.flags.append("garbled")
    words = re.findall(r"[A-Za-z]+", s)
    if words and sum(len(w) for w in words) > len(s) * 0.6:
        q.flags.append("latin_heavy")


def section_summary(sections: list[dict], questions: list[Question]) -> dict:
    """统计每个分区的题目数，便于核对是否切漏。"""
    out: dict[str, dict] = {}
    for q in questions:
        item = out.setdefault(q.section, {"type": q.type, "count": 0, "nums": []})
        item["count"] += 1
        item["nums"].append(q.no)
    for name, info in out.items():
        nums = sorted(info["nums"])
        info["nums"] = nums
        gaps: list[str] = []
        for a, b in zip(nums, nums[1:]):
            if b != a + 1:
                gaps.append(f"{a}→{b}")
        info["gaps"] = gaps
        del info["nums"]
    return out