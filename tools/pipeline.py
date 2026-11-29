"""题库构建流水线：PDF → 结构化题库 JSON + 复核报告。

用法
----
    python tools/pipeline.py probe a.pdf [b.pdf ...]
    python tools/pipeline.py build --questions q1.pdf q2.pdf \
                                   --answers a1.pdf a2.pdf \
                                   --out data/questions.json

产物
----
    data/questions.json     题库数据（网站直接读）
    work/review.md          复核报告：可疑题、缺答案、编号断裂、扫描页
    work/text/*.txt         原始抽取文本（便于肉眼比对）
    work/images/*           扫描件抠出的页面图（交视觉复核）
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pdfmini  # noqa: E402
from answers import match_answers, parse_answers, check_judge_answer_shape  # noqa: E402
from pdfio import page_text  # noqa: E402
from segment import TYPE_LABEL, segment  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def load_source(path: Path, work: Path, kind: str) -> tuple[dict, list]:
    """读取一个 PDF，返回 (体检结果, 页面行)。扫描件会抠图并报错。"""
    info = pdfmini.probe(path)
    pages = pdfmini.extract_pages(path)

    text_dir = work / "text"
    text_dir.mkdir(parents=True, exist_ok=True)
    (text_dir / f"{kind}_{path.stem}.txt").write_text(
        page_text(pages), encoding="utf-8"
    )

    if info["scanned"] or info["chars"] < 50:
        img_dir = work / "images" / f"{kind}_{path.stem}"
        found = pdfmini.extract_images(path, img_dir)
        info["images"] = len(found)
        info["image_dir"] = str(img_dir)
        info["needs_vision"] = True
    else:
        info["needs_vision"] = False
    return info, pages


def cmd_probe(args) -> int:
    for p in args.files:
        info = pdfmini.probe(Path(p))
        print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


def cmd_build(args) -> int:
    work = Path(args.work) if args.work else ROOT / "work"
    work.mkdir(parents=True, exist_ok=True)

    sources: list[dict] = []
    all_questions: list[dict] = []
    sections: list[dict] = []
    seen_sections: set[str] = set()

    for path in args.questions:
        p = Path(path)
        info, pages = load_source(p, work, "questions")
        sources.append({"role": "questions", "file": str(p), **{
            k: info[k] for k in ("pages", "chars", "scanned", "needs_vision")
        }})
        if info["needs_vision"]:
            print(f"[!] {p.name} 是扫描件，已抠图到 {info['image_dir']}，需视觉识别")
            continue

        secs, qs = segment(pages)
        for s in secs:
            key = s["name"]
            if key not in seen_sections:
                seen_sections.add(key)
                sections.append({"id": f"s{len(sections) + 1}", **s})
        for q in qs:
            d = q.to_dict()
            d["source"] = p.name
            d["id"] = f"q{len(all_questions) + 1}"
            all_questions.append(d)

    answers = []
    for path in args.answers:
        p = Path(path)
        info, pages = load_source(p, work, "answers")
        sources.append({"role": "answers", "file": str(p), **{
            k: info[k] for k in ("pages", "chars", "scanned", "needs_vision")
        }})
        if info["needs_vision"]:
            print(f"[!] {p.name} 是扫描件，已抠图到 {info['image_dir']}，需视觉识别")
            continue
        answers.extend(parse_answers(pages))

    match_report = {"mode": "skipped", "matched": 0}
    judge_bad: list[dict] = []
    if answers and all_questions:
        res = match_answers(all_questions, answers)
        match_report = res["report"]
        judge_bad = check_judge_answer_shape(all_questions)

    stats: dict[str, dict] = {}
    for q in all_questions:
        s = stats.setdefault(q["section"], {"type": q["type"], "count": 0,
                                           "answered": 0, "flagged": 0})
        s["count"] += 1
        if q.get("answer"):
            s["answered"] += 1
        if q.get("flags"):
            s["flagged"] += 1

    payload = {
        "meta": {
            "generated": datetime.now().isoformat(timespec="seconds"),
            "sources": sources,
            "match": match_report,
        },
        "sections": sections,
        "questions": all_questions,
    }

    out = Path(args.out) if args.out else ROOT / "data" / "questions.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    write_review(work / "review.md", payload, stats, judge_bad, match_report)
    print(f"题库已写入 {out}")
    print(f"题目 {len(all_questions)} 道，分区 {len(sections)} 个，"
          f"答案配对 {match_report.get('matched', 0)} 条（{match_report.get('mode')}）")
    print(f"复核报告 {work / 'review.md'}")
    return 0


def write_review(path: Path, payload: dict, stats: dict,
                 judge_bad: list[dict], match_report: dict) -> None:
    lines: list[str] = ["# 题库抽取复核报告", ""]
    lines.append(f"生成时间：{payload['meta']['generated']}")
    lines.append("")

    lines.append("## 一、来源文件")
    lines.append("")
    lines.append("| 角色 | 文件 | 页数 | 字符数 | 扫描件 |")
    lines.append("|---|---|---|---|---|")
    for s in payload["meta"]["sources"]:
        lines.append(f"| {s['role']} | {Path(s['file']).name} | {s['pages']} | "
                     f"{s['chars']} | {'是' if s['scanned'] else '否'} |")
    lines.append("")

    lines.append("## 二、分区统计")
    lines.append("")
    lines.append("| 分区 | 题型 | 题数 | 有答案 | 带标记 |")
    lines.append("|---|---|---|---|---|")
    for name, s in stats.items():
        lines.append(f"| {name} | {TYPE_LABEL.get(s['type'], s['type'])} | "
                     f"{s['count']} | {s['answered']} | {s['flagged']} |")
    lines.append("")

    lines.append("## 三、答案配对")
    lines.append("")
    lines.append(f"- 模式：`{match_report.get('mode')}`"
                 f"{'（题号对不上，按顺序对齐，需人工抽查）' if match_report.get('mode') == 'position_aligned' else ''}")
    lines.append(f"- 已配对：{match_report.get('matched', 0)} / "
                 f"{match_report.get('questions', 0)}")
    lines.append(f"- 缺失答案题号：{match_report.get('missing', [])[:30]}")
    lines.append(f"- 多余答案题号：{match_report.get('extra', [])[:30]}")
    lines.append("")

    flagged = [q for q in payload["questions"] if q.get("flags")]
    lines.append(f"## 四、可疑题目（{len(flagged)} 道）")
    lines.append("")
    lines.append("| 题号 | 分区 | 标记 | 题干预览 |")
    lines.append("|---|---|---|---|")
    for q in flagged[:200]:
        preview = q["stem"][:38].replace("|", "\\|")
        lines.append(f"| {q['no']} | {q['section']} | {', '.join(q['flags'])} | {preview} |")
    if len(flagged) > 200:
        lines.append(f"| … | | | 另有 {len(flagged) - 200} 道 |")
    lines.append("")

    if judge_bad:
        lines.append(f"## 五、判断题答案可疑（{len(judge_bad)} 道）")
        lines.append("")
        lines.append("| 题号 | 原答案 | 题干预览 |")
        lines.append("|---|---|---|")
        for item in judge_bad[:100]:
            lines.append(f"| {item['no']} | {item['answer']} | {item['stem']} |")
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="PDF 题库构建流水线")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("probe", help="体检 PDF")
    p1.add_argument("files", nargs="+")
    p1.set_defaults(func=cmd_probe)

    p2 = sub.add_parser("build", help="构建题库 JSON")
    p2.add_argument("--questions", nargs="+", default=[])
    p2.add_argument("--answers", nargs="+", default=[])
    p2.add_argument("--out")
    p2.add_argument("--work")
    p2.set_defaults(func=cmd_build)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())