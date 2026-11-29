"""把题库与知识库数据打包成前端可直接加载的 data.js。

用 .js 而不是 .json，是为了双击 file:// 打开也能用（fetch 会被 CORS 拦）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from knowledge import CHAPTERS, ENTRIES  # noqa: E402
from qdata import QUESTIONS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"

# 知识点 → 章节
TOPIC_CHAPTER: dict[str, str] = {}
for entry in ENTRIES:
    TOPIC_CHAPTER[entry["name"]] = entry["chapter"]


def build() -> dict:
    questions = []
    for no, stem, answer, topics, note in QUESTIONS:
        chapters = sorted({TOPIC_CHAPTER.get(t, "其他") for t in topics})
        questions.append({
            "id": f"j{no}",
            "no": no,
            "type": "judge",
            "stem": stem,
            "answer": answer,
            "answerText": "√ 正确" if answer else "× 错误",
            "topics": topics,
            "chapters": chapters,
            "note": note,
        })

    topic_index: dict[str, list[str]] = {e["name"]: [] for e in ENTRIES}
    for q in questions:
        for t in q["topics"]:
            topic_index.setdefault(t, []).append(q["id"])

    knowledge = []
    for entry in ENTRIES:
        item = dict(entry)
        item["id"] = entry["name"]
        item["questionIds"] = topic_index.get(entry["name"], [])
        item["questionCount"] = len(item["questionIds"])
        knowledge.append(item)

    return {
        "meta": {
            "title": "线性代数判断题题库",
            "subtitle": "期末复习 · 92 道判断题 + 31 个知识词条",
            "source": "《期末复习判断题》及其手写解答版",
            "count": len(questions),
        },
        "chapters": CHAPTERS,
        "questions": questions,
        "knowledge": knowledge,
    }


def main() -> int:
    data = build()
    WEB.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    out = WEB / "data.js"
    out.write_text(f"window.QB = {payload};\n", encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    print(f"题目 {len(data['questions'])} 道，词条 {len(data['knowledge'])} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())