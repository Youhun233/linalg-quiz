"""从模板生成一个新课程站点。

用法：
    python tools/new_site.py --out ../数据结构题库 --title "数据结构期末复习" \
        --sources "judge=判断题,scan=习题册"

会把 template/ 复制到 --out，并替换 config.js 里的标题与来源名。
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TPL = ROOT / "template"


def main() -> None:
    ap = argparse.ArgumentParser(description="从模板生成新课程站点")
    ap.add_argument("--out", required=True, help="输出目录")
    ap.add_argument("--title", default="我的复习驿站", help="站点标题")
    ap.add_argument("--subtitle", default="期末复习", help="副标题")
    ap.add_argument(
        "--sources",
        default="judge=判断题,scan=习题册",
        help="来源列表，形如 judge=判断题,scan=习题册",
    )
    args = ap.parse_args()

    out = Path(args.out).expanduser().resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"目录已存在且非空：{out}")
    shutil.copytree(TPL, out)

    cfg = out / "config.js"
    text = cfg.read_text(encoding="utf-8")

    pairs = []
    for item in args.sources.split(","):
        if "=" not in item:
            continue
        key, label = item.split("=", 1)
        pairs.append((key.strip(), label.strip()))
    if not pairs:
        pairs = [("judge", "判断题"), ("scan", "习题册")]

    sources_js = ",\n    ".join(
        "{ key: '%s', label: '%s' }" % (k, v) for k, v in pairs
    )
    text = text.replace(
        "sources: [\n    { key: 'judge', label: '判断题' },\n    { key: 'scan', label: '习题册' },\n  ],",
        "sources: [\n    %s,\n  ]," % sources_js,
    )
    text = text.replace("title: '我的复习驿站'", "title: '%s'" % args.title)
    text = text.replace("subtitle: '期末复习'", "subtitle: '%s'" % args.subtitle)
    cfg.write_text(text, encoding="utf-8")

    print(f"已生成：{out}")
    print("下一步：")
    print(f"  1. 编辑 {out / 'config.js'} 确认标题")
    print(f"  2. 编辑 {out / 'data.js'} 与 {out / 'scan_data.js'} 换题目")
    print(f"  3. 打开 {out / 'index.html'} 预览（或 python -m http.server）")


if __name__ == "__main__":
    main()