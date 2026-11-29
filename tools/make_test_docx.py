"""生成用于自测的模拟题库 DOCX（中文、电子排版），验证解析链路。"""
from __future__ import annotations

import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"


def add_para(doc, text: str, size: int = 11, bold: bool = False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.bold = bold
    return p


def build_questions() -> Document:
    doc = Document()
    add_para(doc, "线性代数习题集（判断题与选择题）", 16, True)
    add_para(doc, "一、判断题（每小题 1 分，共 10 分。正确打√，错误打×）", 12, True)

    judges = [
        "若 A 为 n 阶方阵，则 |kA| = k|A|。",
        "设 A、B 均为 n 阶方阵，则 (AB)^T = A^T B^T。",
        "若向量组 α1, α2, …, αs 线性无关，则其中任意部分组也线性无关。",
        "若 A 可逆，则 A 的特征值均不为零。",
        "秩为 r 的矩阵中，任意 r 阶子式都不为零。",
        "两个同阶矩阵相似的充分必要条件是它们有相同的特征多项式。",
        "若 A^2 = A，则 A 一定可对角化。",
        "设 A 为 m×n 矩阵，则 r(A) = r(A^T A)。",
        "n 元齐次线性方程组 Ax = 0 有非零解的充要条件是 r(A) < n。",
        "实对称矩阵的不同特征值对应的特征向量必正交。",
    ]
    for i, s in enumerate(judges, 1):
        add_para(doc, f"{i}. {s}")

    doc.add_page_break()
    add_para(doc, "二、单项选择题（每小题 2 分，共 8 分）", 12, True)
    choices = [
        ("设 A 为 3 阶方阵，|A| = 2，则 |2A| =（　）。",
         ["A. 4", "B. 8", "C. 16", "D. 32"]),
        ("设 A、B 为同阶可逆矩阵，则下列结论正确的是（　）。",
         ["A. (A+B)^(-1) = A^(-1) + B^(-1)", "B. (AB)^(-1) = B^(-1)A^(-1)",
          "C. (AB)^T = A^T B^T", "D. |A+B| = |A| + |B|"]),
    ]
    n = 1
    for stem, opts in choices:
        add_para(doc, f"{n}. {stem}")
        for o in opts:
            add_para(doc, "    " + o)
        n += 1
    return doc


def build_answers() -> Document:
    doc = Document()
    add_para(doc, "参考答案", 16, True)
    add_para(doc, "一、判断题", 12, True)
    add_para(doc, "1.×  2.×  3.√  4.√  5.×  6.×  7.√  8.×  9.√  10.√")
    add_para(doc, "二、单项选择题", 12, True)
    add_para(doc, "1.B  2.B")
    return doc


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    build_questions().save(WORK / "test_questions.docx")
    build_answers().save(WORK / "test_answers.docx")
    print("written", WORK / "test_questions.docx")
    print("written", WORK / "test_answers.docx")