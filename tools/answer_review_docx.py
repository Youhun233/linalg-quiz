"""生成解析裁切的校对稿：每题一行编号 + 对应答案图，供人工核对。"""
from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "work" / "scan" / "answers_q.json"
OUT = ROOT / "校对稿_解析裁切.docx"


def set_font(run, name="宋体", size=10):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), name)


def main() -> None:
    items = json.loads(DATA.read_text(encoding="utf-8"))
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(1.8)
    sec.top_margin = sec.bottom_margin = Cm(1.6)

    h = doc.add_heading("", level=0)
    r = h.add_run("解析裁切·校对稿")
    set_font(r, "黑体", 20)

    p = doc.add_paragraph()
    r = p.add_run(
        f"共 {len(items)} 题（第 1–3 讲）。每题下方是该题的解答裁片，"
        "请对照原书检查：开头是否正好是「题号 解答」，结尾是否完整、有没有混入下一题或页眉页码。"
        "发现问题请记下题号告诉我即可。")
    set_font(r, size=10.5)

    doc.add_paragraph()

    for it in items:
        head = doc.add_paragraph()
        head.paragraph_format.space_before = Pt(10)
        head.paragraph_format.space_after = Pt(4)
        r = head.add_run(f"第 {it['no']} 题")
        set_font(r, "黑体", 12)
        r.font.color.rgb = RGBColor(0x2F, 0x6F, 0xED)

        info = doc.add_paragraph()
        r = info.add_run(f"来源 p{it['page']}　拼接 {it['pages']} 段　尺寸 {it['w']}×{it['h']}")
        set_font(r, size=9)
        r.font.color.rgb = RGBColor(0x8A, 0x92, 0x9E)

        img = ROOT / "web" / it["img"]
        width = Cm(16.5)
        doc.add_picture(str(img), width=width)

    doc.save(OUT)
    print("wrote", OUT, f"{OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()