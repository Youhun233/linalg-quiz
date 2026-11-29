"""生成解析裁切的预览页（web/preview_answers.html）。

把 80 题的解析裁片按讲排列，便于在手机上快速翻检：
开头是否落在「N.M」题号行、结尾有没有混入别的题。
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "work" / "scan" / "answers_q.json"
OUT = ROOT / "web" / "preview_answers.html"

HTML_HEAD = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>解析裁切预览</title>
<style>
  body { margin:0; background:#f6f7f9; font:15px/1.6 "Segoe UI","PingFang SC","Microsoft YaHei",sans-serif; color:#1b1f24; }
  header { position:sticky; top:0; background:#fff; border-bottom:1px solid #e3e7ec; padding:10px 16px; z-index:5; }
  header h1 { margin:0; font-size:16px; }
  header p { margin:4px 0 0; font-size:13px; color:#5b6572; }
  main { padding:12px; }
  .item { background:#fff; border:1px solid #e3e7ec; border-radius:12px; margin:0 0 14px; overflow:hidden; }
  .bar { display:flex; justify-content:space-between; align-items:center; padding:8px 12px; background:#f2f6ff; border-bottom:1px solid #e3e7ec; }
  .no { font-weight:700; color:#2f6fed; }
  .meta { font-size:12px; color:#8a929e; }
  .item img { display:block; width:100%; height:auto; background:#fff; }
  .item.bad { border-color:#e9b3b8; }
</style>
</head>
<body>
<header>
  <h1>解析裁切预览（80 题）</h1>
  <p>检查：开头是否正好是「N.M …」题号行；结尾是否完整、有没有混进相邻题目或页眉页码。发现问题记题号即可。</p>
</header>
<main>
"""

HTML_TAIL = """</main>
</body>
</html>
"""


def main() -> None:
    items = json.loads(DATA.read_text(encoding="utf-8"))

    def key(it):
        return [int(x) for x in it["no"].split(".")]

    items.sort(key=key)
    parts = [HTML_HEAD]
    for it in items:
        parts.append(
            f'<section class="item" id="q{it["no"]}">'
            f'<div class="bar"><span class="no">{it["no"]}</span>'
            f'<span class="meta">p{it["page"]} · {it["w"]}×{it["h"]} · 拼接 {it["pages"]} 段</span></div>'
            f'<img src="{it["img"]}" loading="lazy" alt="第 {it["no"]} 题解析">'
            f"</section>"
        )
    parts.append(HTML_TAIL)
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB), {len(items)} 题")


if __name__ == "__main__":
    main()