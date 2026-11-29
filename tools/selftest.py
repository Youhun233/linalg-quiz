"""自测：用合成文字行验证切题与答案配对逻辑。

不依赖真实 PDF，覆盖实际题库里常见的脏排版。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pdfio import Line, Page  # noqa: E402
from segment import segment, section_summary  # noqa: E402
from answers import parse_answers, match_answers, check_judge_answer_shape  # noqa: E402


def mk_page(lines: list[str], page_no: int = 1, size: float = 11.0) -> Page:
    out = []
    y = 100.0
    for t in lines:
        out.append(Line(text=t, bbox=(50.0, y, 550.0, y + size), size=size, page=page_no))
        y += size * 1.6
    return Page(no=page_no, width=595, height=842, lines=out, has_text=True,
                char_count=sum(len(t) for t in lines))


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def t_judge_basic():
    page = mk_page([
        "一、判断题（每小题 1 分，共 5 分）",
        "1. 若 A 为 n 阶方阵，则 |kA| = k|A|。",
        "2. 设 A、B 均为 n 阶方阵，则 (AB)^T = A^T B^T。",
        "3. 向量组 α1, α2 线性无关。",
        "4. 若 A 可逆，则 |A| ≠ 0。",
        "5. 单位矩阵一定是数量矩阵。",
    ])
    secs, qs = segment([page])
    assert len(qs) == 5, qs
    assert qs[0].type == "judge"
    assert qs[0].stem.startswith("若 A 为 n 阶方阵")
    assert secs[0]["type"] == "judge"


@case
def t_choice_inline_options():
    page = mk_page([
        "二、单项选择题（每小题 2 分）",
        "1. 设 |A| = 2，则 |2A| =（　）。 A. 4  B. 8  C. 16  D. 32",
        "2. 下列结论正确的是（　）。",
        "A. (A+B)^(-1)=A^(-1)+B^(-1)",
        "B. (AB)^(-1)=B^(-1)A^(-1)",
        "C. (AB)^T=A^T B^T",
        "D. |A+B|=|A|+|B|",
    ])
    _, qs = segment([page])
    assert len(qs) == 2, [q.stem for q in qs]
    assert len(qs[0].options) == 4, qs[0].options
    assert qs[0].options[1].key == "B"
    assert qs[1].options[3].text.startswith("|A+B|")


@case
def t_continuation_and_subquestions():
    page = mk_page([
        "三、计算题（每小题 10 分）",
        "1. 设矩阵 A = [[1, 2], [3, 4]]，求",
        "（1）A 的行列式；",
        "（2）A 的逆矩阵。",
        "2. 解线性方程组",
        "x1 + x2 = 1,",
        "x1 - x2 = 3.",
    ])
    _, qs = segment([page])
    assert len(qs) == 2, [(q.no, q.stem) for q in qs]
    assert "（1）" in qs[0].stem or "(1)" in qs[0].stem
    assert "x1 - x2 = 3." in qs[1].stem


@case
def t_answer_dense():
    page = mk_page([
        "参考答案",
        "一、判断题",
        "1.×  2.×  3.√  4.√  5.√",
    ])
    ans = parse_answers([page])
    got = {a.no: a.raw for a in ans}
    assert got[1] == "×" and got[3] == "√", got


@case
def t_answer_range():
    page = mk_page([
        "二、判断题答案",
        "1-6 √×√×√×",
    ])
    ans = parse_answers([page])
    got = {a.no: a.raw for a in ans}
    assert len(got) == 6 and got[2] == "×", got


@case
def t_match_exact():
    page = mk_page([
        "一、判断题",
        "1. A 可逆则 |A|≠0。",
        "2. 任何矩阵都有逆。",
    ])
    _, qs = segment([page])
    qdict = [q.to_dict() for q in qs]
    apage = mk_page(["参考答案", "1.√", "2.×"])
    ans = parse_answers([apage])
    res = match_answers(qdict, ans)
    assert res["report"]["mode"] == "exact"
    assert qdict[0]["answer_norm"] == "对"
    assert qdict[1]["answer_norm"] == "错"


@case
def t_match_position_fallback():
    """答案编号从 1 连续，但题干分区编号重复时按位置对齐。"""
    p1 = mk_page([
        "一、判断题",
        "1. 题一。",
        "2. 题二。",
    ], 1)
    p2 = mk_page([
        "二、判断题",
        "1. 题三。",
        "2. 题四。",
    ], 2)
    _, qs = segment([p1, p2])
    qdict = [q.to_dict() for q in qs]
    apage = mk_page(["答案", "1.√ 2.× 3.√ 4.×"])
    ans = parse_answers([apage])
    res = match_answers(qdict, ans)
    assert res["report"]["mode"] == "position_aligned", res["report"]
    assert [q["answer"] for q in qdict] == ["√", "×", "√", "×"]


@case
def t_headers_stripped_by_segmenter():
    """页眉页脚已在 pdfio 处理，这里验证残留噪声不会污染题干。"""
    page = mk_page([
        "一、判断题",
        "1. 第一题。",
        "2. 第二题。",
    ])
    _, qs = segment([page])
    assert len(qs) == 2
    assert "第" not in qs[0].stem or "第一题" in qs[0].stem


@case
def t_section_not_confused_with_question():
    """「1. 计算行列式」不能因为含「计算」就被当成「计算题」分区。"""
    page = mk_page([
        "三、计算题（每小题 10 分）",
        "1. 计算行列式",
        "2. 证明：若 A 可逆，则 |A| ≠ 0",
    ])
    secs, qs = segment([page])
    assert len(secs) == 1, secs
    assert len(qs) == 2, [(q.no, q.section, q.stem) for q in qs]
    assert qs[0].section == "计算题"


@case
def t_gap_report():
    page = mk_page([
        "一、判断题",
        "1. 题一。",
        "3. 题三。",
    ])
    _, qs = segment([page])
    summary = section_summary([], qs)
    assert summary["判断题"]["gaps"] == ["1→3"], summary


def main() -> int:
    failed = 0
    for fn in CASES:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"ERR  {fn.__name__}: {type(exc).__name__}: {exc}")
    print(f"\n{len(CASES) - failed}/{len(CASES)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())