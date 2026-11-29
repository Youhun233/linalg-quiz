"""生成 Word 校对稿：92 道题 + 答案 + 知识词条，供人工逐行核对。

排版要点
--------
- ^{} / _{} 转成 Word 的上标/下标，而不是留成记号
- {M:...} 矩阵按行列出，括号用方括号
- 每题留一列「核对」空白，方便直接写意见
- 矩阵类题目附一段原样截图，便于对照
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, str(Path(__file__).resolve().parent))

from knowledge import CHAPTERS, ENTRIES  # noqa: E402
from qdata import QUESTIONS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "校对稿_判断题.docx"

# 需要附原图对照的矩阵题
MATRIX_QS = {8, 9, 10, 11, 12, 13, 17, 18, 22, 44, 78, 84}
# 原卷未画勾叉、按推导判定的题
INFERRED_QS = {28, 58, 59, 70, 78}


def set_east_asia(run, font: str = "宋体") -> None:
    run.font.name = font
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), font)


def block_end(text: str, i: int) -> int:
    """给定 '{' 的下标，返回与之配对的 '}' 下标。"""
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return j
    return len(text) - 1


def add_rich(par, text: str, size: float = 10.5, bold: bool = False) -> None:
    """把带 ^{} _{} {M:} 记号的文本写进段落。"""
    i = 0
    buf: list[str] = []

    def flush():
        if buf:
            r = par.add_run("".join(buf))
            r.font.size = Pt(size)
            r.bold = bold
            set_east_asia(r)
            buf.clear()

    while i < len(text):
        if text.startswith("{M:", i):
            j = block_end(text, i)
            inner = text[i + 3:j]
            flush()
            r = par.add_run("[")
            r.font.size = Pt(size)
            set_east_asia(r)
            for ri, row in enumerate(inner.split("|")):
                if ri:
                    mid = par.add_run(" ; ")
                    mid.font.size = Pt(size)
                    set_east_asia(mid)
                for ci, cell in enumerate(row.split(",")):
                    if ci:
                        sp = par.add_run("  ")
                        sp.font.size = Pt(size)
                        set_east_asia(sp)
                    add_rich(par, cell.strip(), size, bold)
            r = par.add_run("]")
            r.font.size = Pt(size)
            set_east_asia(r)
            i = j + 1
        elif text[i] in "^_" and i + 1 < len(text) and text[i + 1] == "{":
            j = block_end(text, i + 1)
            flush()
            r = par.add_run(text[i + 2:j])
            r.font.size = Pt(size)
            r.font.superscript = text[i] == "^"
            r.font.subscript = text[i] == "_"
            set_east_asia(r)
            i = j + 1
        else:
            buf.append(text[i])
            i += 1
    flush()


def style_table(table, widths: list[float]) -> None:
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for row in table.rows:
        for idx, w in enumerate(widths):
            row.cells[idx].width = Cm(w)
    # 表头重复
    tr = table.rows[0]._tr
    trPr = tr.get_or_add_trPr()
    tblHeader = trPr.makeelement(qn("w:tblHeader"), {})
    trPr.append(tblHeader)


def shade(cell, color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = tcPr.makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:color"): "auto", qn("w:fill"): color})
    tcPr.append(shd)


def cell_par(cell):
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    return p


def build_matrix_images(doc: Document) -> None:
    """矩阵题附原样截图，便于对照。"""
    try:
        from PIL import Image
        from pageimage import render_page
        from pdfmini import PDFDoc, extract_page_text, shows_to_lines
    except Exception as exc:  # pragma: no cover
        doc.add_paragraph(f"（未能生成矩阵对照图：{exc}）")
        return

    src = r"D:\期末复习判断题答案.pdf"
    if not Path(src).exists():
        doc.add_paragraph("（源 PDF 不可用，跳过矩阵对照图）")
        return

    need_pages = {8: 2, 9: 2, 10: 2, 11: 2, 12: 2, 13: 3, 17: 3, 18: 3,
                  22: 4, 44: 7, 78: 13, 84: 14}

    doc2 = PDFDoc(src)
    cache: dict[int, Path] = {}
    img_dir = ROOT / "work" / "docx_img"
    img_dir.mkdir(parents=True, exist_ok=True)

    for no in sorted(need_pages):
        page_no = need_pages[no]
        if page_no not in cache:
            cache[page_no] = render_page(src, page_no, img_dir / f"clean_p{page_no:02d}.png",
                                         scale=2.6, ink=False)
        png = cache[page_no]
        page = doc2.pages()[page_no - 1]
        shows, _ = extract_page_text(doc2, page)
        lines = shows_to_lines(shows, page_no)
        base = {}
        order = []
        for ln in lines:
            m = re.match(r"^\s*(\d{1,3})\s*\.", ln.text)
            if m:
                b = ln.bbox[3] - (ln.bbox[3] - ln.bbox[1]) * 0.25
                base[int(m.group(1))] = b
                order.append(int(m.group(1)))
        order.sort(key=lambda n: -base[n])
        if no not in base:
            continue
        b = base[no]
        idx = order.index(no)
        next_b = base[order[idx + 1]] if idx + 1 < len(order) else b - 60
        top = int((842 - (b + 24)) * 2.6)
        bot = int((842 - (next_b - 8)) * 2.6)
        img = Image.open(png).crop((0, max(0, top), int(595 * 2.6), bot))
        out = img_dir / f"q{no:02d}.png"
        img.save(out)

        doc.add_heading(f"第 {no} 题", level=3)
        doc.add_picture(str(out), width=Cm(16.5))


def main() -> int:
    doc = Document()

    # 页面与基础样式
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(10.5)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    # 标题
    t = doc.add_heading("", level=0)
    run = t.add_run("线性代数判断题 · 转录校对稿")
    run.font.size = Pt(20)
    set_east_asia(run, "黑体")

    p = doc.add_paragraph()
    r = p.add_run("源文件：《期末复习判断题》（5 页）、《期末复习判断题答案》（15 页，手写解答版）\n"
                  "共 92 题，其中命题正确 48 道、错误 44 道；配套知识词条 31 个。")
    r.font.size = Pt(10)
    set_east_asia(r)

    doc.add_paragraph()
    p = doc.add_paragraph()
    r = p.add_run("怎么核对：")
    r.bold = True
    set_east_asia(r)
    tips = [
        "逐行看「题干」与你的原卷是否一致，重点看公式、上下标、数字；",
        "「答案」一栏：√ 表示命题正确，× 表示命题错误；",
        "最后一列「核对」留空，发现问题的题号旁直接写意见（如「应为…」）；",
        "文末另附 12 道矩阵题的原样截图，可与我的转录对照。",
    ]
    for tip in tips:
        par = doc.add_paragraph(tip, style="List Bullet")
        for run in par.runs:
            run.font.size = Pt(10)
            set_east_asia(run)

    doc.add_paragraph()
    need = doc.add_paragraph()
    r = need.add_run("需要重点看的 6 处：")
    r.bold = True
    set_east_asia(r)
    notes = [
        "第 1 题：原卷写作「行列试」，我按正确术语「行列式」录入，请确认；",
        "第 28、58、59、70 题：原卷老师未画勾叉，我按他的推导过程判定，请复核；",
        "第 78 题：矩阵含分数，按版面还原为 [1, −1/2, 1/3 ; −1/2, 1, 1/2 ; 1/3, 1/2, −1]，请务必对照原卷。",
    ]
    for n in notes:
        par = doc.add_paragraph(n, style="List Number")
        for run in par.runs:
            run.font.size = Pt(10)
            set_east_asia(run)

    # ---------------- 题目表 ----------------
    doc.add_page_break()
    h = doc.add_heading("一、题目与答案", level=1)
    for run in h.runs:
        set_east_asia(run, "黑体")

    table = doc.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    widths = [1.3, 10.9, 1.8, 2.3]
    hdr = table.rows[0].cells
    for i, title in enumerate(["题号", "题干", "答案", "核对"]):
        p = cell_par(hdr[i])
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(title)
        r.bold = True
        r.font.size = Pt(10)
        set_east_asia(r, "黑体")
        shade(hdr[i], "E8EFFD")

    for idx, (no, stem, answer, topics, note) in enumerate(QUESTIONS):
        row = table.add_row().cells
        p = cell_par(row[0])
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(no))
        r.font.size = Pt(10)
        set_east_asia(r)

        p = cell_par(row[1])
        add_rich(p, stem, 10)
        if note:
            p2 = row[1].add_paragraph()
            p2.paragraph_format.space_before = Pt(0)
            add_rich(p2, "注：" + note, 8.5)
            for run in p2.runs:
                run.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)

        p = cell_par(row[2])
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run("√ 对" if answer else "× 错")
        r.font.size = Pt(10)
        r.bold = True
        r.font.color.rgb = RGBColor(0x17, 0x86, 0x4B) if answer else RGBColor(0xC6, 0x2F, 0x39)
        set_east_asia(r)

        p = cell_par(row[3])
        r = p.add_run("")
        r.font.size = Pt(10)

        if idx % 2 == 1:
            for c in row:
                shade(c, "F7F9FC")

    style_table(table, widths)

    # ---------------- 矩阵题对照 ----------------
    doc.add_page_break()
    h = doc.add_heading("二、矩阵题原样对照", level=1)
    for run in h.runs:
        set_east_asia(run, "黑体")
    p = doc.add_paragraph()
    r = p.add_run("下列图片是按 PDF 文字层坐标重建的页面区域（不含手写笔迹），"
                  "可与上表对应题号逐字比对。若与纸面原卷不符，请以原卷为准并在核对栏注明。")
    r.font.size = Pt(9.5)
    set_east_asia(r)

    build_matrix_images(doc)

    # ---------------- 知识词条 ----------------
    doc.add_page_break()
    h = doc.add_heading("三、知识词条清单", level=1)
    for run in h.runs:
        set_east_asia(run, "黑体")
    p = doc.add_paragraph()
    r = p.add_run(f"共 {len(ENTRIES)} 条，覆盖题库中出现的全部 {len({t for _, _, _, ts, _ in QUESTIONS for t in ts})} 个知识点。")
    r.font.size = Pt(9.5)
    set_east_asia(r)

    t2 = doc.add_table(rows=1, cols=4)
    t2.style = "Table Grid"
    widths2 = [3.0, 2.2, 1.4, 10.0]
    hdr = t2.rows[0].cells
    for i, title in enumerate(["词条", "所属章节", "关联题", "一句话定义"]):
        p = cell_par(hdr[i])
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(title)
        r.bold = True
        r.font.size = Pt(9.5)
        set_east_asia(r, "黑体")
        shade(hdr[i], "E8EFFD")

    counts = {}
    for _, _, _, topics, _ in QUESTIONS:
        for t in topics:
            counts[t] = counts.get(t, 0) + 1

    for idx, e in enumerate(ENTRIES):
        cells = t2.add_row().cells
        r = cell_par(cells[0]).add_run(e["name"])
        r.font.size = Pt(9.5)
        r.bold = True
        set_east_asia(r)
        r = cell_par(cells[1]).add_run(e["chapter"])
        r.font.size = Pt(9.5)
        set_east_asia(r)
        p = cell_par(cells[2])
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(counts.get(e["name"], 0)))
        r.font.size = Pt(9.5)
        set_east_asia(r)
        p = cell_par(cells[3])
        add_rich(p, e["oneliner"], 9.5)
        if idx % 2 == 1:
            for c in cells:
                shade(c, "F7F9FC")
    style_table(t2, widths2)

    doc.save(OUT)
    print("wrote", OUT, OUT.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())