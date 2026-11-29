"""把裁切结果打包成前端数据 web/scan_data.js。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "work" / "scan" / "scan_manifest.json"
QUESTIONS = ROOT / "work" / "scan" / "scan_questions.json"
ANSWERS = ROOT / "work" / "scan" / "answers_index.json"
OUT = ROOT / "web" / "scan_data.js"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scan_answers import CHOICE, SHORT  # noqa: E402
from scan_solutions import SOLUTIONS  # noqa: E402


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))

    per_lec: dict[int, int] = {}
    for q in questions:
        per_lec[q["lec"]] = per_lec.get(q["lec"], 0) + 1

    lectures = []
    for lec in manifest["lectures"]:
        lectures.append({
            "id": lec["id"],
            "name": lec["name"],
            "pages": lec["pages"],
            "chapter": lec.get("chapter", ""),
            "count": per_lec.get(lec["id"], 0),
        })

    # 按讲次、题号排序
    def key(q):
        return (q["lec"], [int(x) for x in q["no"].split(".")])

    questions.sort(key=key)

    # 挂上答案信息
    for q in questions:
        no = q["no"]
        if no in CHOICE:
            q["answer"] = {"kind": "choice", "letter": CHOICE[no]}
        else:
            q["answer"] = {"kind": "open", "short": SHORT.get(no, "")}

    answers_index = json.loads(ANSWERS.read_text(encoding="utf-8")) if ANSWERS.exists() else []
    answers_by_lec = {a["lec"]: a["pages"] for a in answers_index}

    # 按题裁好的解析（有就用单题图，没有再退回整讲页）
    per_q_path = ROOT / "work" / "scan" / "answers_q.json"
    per_q: dict[str, dict] = {}
    if per_q_path.exists():
        for item in json.loads(per_q_path.read_text(encoding="utf-8")):
            per_q[item["no"]] = item

    for q in questions:
        hit = per_q.get(q["no"])
        if hit:
            q["answerImg"] = hit["img"]
            q["answerW"] = hit["w"]
            q["answerH"] = hit["h"]
        if q["no"] in SOLUTIONS:
            q["solution"] = SOLUTIONS[q["no"]]

    data = {
        "meta": {
            "title": "张宇《基础300题·线性代数分册》",
            "subtitle": f"{len(lectures)} 讲 · {len(questions)} 题 · 题干为原书高清裁片",
            "source": "2024 版 · 北京理工大学出版社",
            "note": "题干为扫描原图裁切，未经文字转录，内容与原书一致。",
            "choiceCount": sum(1 for q in questions if q["answer"]["kind"] == "choice"),
        },
        "lectures": lectures,
        "answers": answers_by_lec,
        "questions": questions,
    }

    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    OUT.write_text(
        "/* 张宇习题图片题库：由 tools/build_scan_js.py 生成，勿手改。 */\n"
        f"window.SCAN = {payload};\n",
        encoding="utf-8",
    )
    total_bytes = sum((ROOT / "web" / q["img"]).stat().st_size for q in questions)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
    print(f"讲次 {len(lectures)}，题目 {len(questions)}，图片 {total_bytes // 1024} KB")
    for lec in lectures:
        print(f"  {lec['name']}: {lec['count']} 题 ({lec['pages']})")


if __name__ == "__main__":
    main()