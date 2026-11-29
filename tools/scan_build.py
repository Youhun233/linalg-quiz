"""按 manifest 批量切题：预览 → 裁切 → 增强 → 跨页拼接 → 元数据。

manifest 结构（work/scan_manifest.json）
---------------------------------------
{
  "lectures": [{"id": 1, "name": "第1讲 行列式", "pages": "p4–p5"}],
  "questions": [
    {"no": "1.8", "lec": 1, "type": "计算", "tags": [...],
     "spans": [[4, 16, 17], [5, 2, 3]]}          // [页, 起始块, 结束块]
  ]
}

用法
----
    python tools/scan_build.py preview 4,5,6            # 生成编号预览图
    python tools/scan_build.py build                    # 按 manifest 裁切
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cropscan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work" / "scan"
OUT = ROOT / "web" / "assets" / "scan"
MANIFEST = WORK / "scan_manifest.json"

PDF = (r"D:\张宇考研数学基础30讲-基础300题【线性代数分册】2024版 -- 张宇 -- 2023 "
       r"-- 北京理工大学出版社 -- bfb756880c9d977e7b82936d3d9dd968 -- Anna’s Archive.pdf")

_cache: dict[int, tuple[Image.Image, list[cropscan.Block], float]] = {}


def load_page(pdf: str, page_no: int):
    if page_no in _cache:
        return _cache[page_no]
    img = cropscan.page_image(pdf, page_no)
    prof = cropscan.ink_rows(img)
    scale = img.height / len(prof)
    blocks, _ = cropscan.find_blocks(prof)
    _cache[page_no] = (img, blocks, scale)
    return _cache[page_no]


def cmd_preview(pdf: str, pages: list[int]) -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    for pno in pages:
        img, blocks, _ = load_page(pdf, pno)
        cropscan.block_preview(img, blocks, WORK / f"blocks_p{pno:02d}.jpg",
                               len(cropscan.ink_rows(img)))
        print(f"p{pno}: {len(blocks)} 块 -> blocks_p{pno:02d}.jpg")


def cmd_build(pdf: str) -> None:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    lec_names = {l["id"]: l["name"] for l in data["lectures"]}
    made = []
    for q in data["questions"]:
        lec = q["lec"]
        parts = []
        for page_no, a, b in q["spans"]:
            img, blocks, scale = load_page(pdf, page_no)
            pad = int(img.height * 0.006)
            top = max(0, int(blocks[a - 1].top * scale) - pad)
            bot = min(img.height, int(blocks[b - 1].bottom * scale) + pad)
            parts.append(img.crop((0, top, img.width, bot)))
        if len(parts) == 1:
            merged = cropscan.enhance(parts[0], target_width=1600)
        else:
            imgs = [cropscan.enhance(p, target_width=1600) for p in parts]
            gap = 22
            w = max(i.width for i in imgs)
            h = sum(i.height for i in imgs) + gap * (len(imgs) - 1)
            merged = Image.new("L", (w, h), 255)
            d = ImageDraw.Draw(merged)
            y = 0
            for i, im in enumerate(imgs):
                merged.paste(im, (0, y))
                y += im.height
                if i < len(imgs) - 1:
                    for x in range(0, w, 18):
                        d.line([(x, y + gap // 2), (x + 9, y + gap // 2)], fill=170, width=2)
                    y += gap

        folder = OUT / f"lec{lec}"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"lec{lec}_{q['no']}.jpg"
        merged.save(path, quality=90, optimize=True, progressive=True)
        made.append({
            "id": f"zy-{q['no']}", "lec": lec, "no": q["no"],
            "type": q.get("type", "计算"),
            "img": str(path.relative_to(ROOT / "web")).replace("\\", "/"),
            "w": merged.width, "h": merged.height,
            "page": q["spans"][0][0],
            "tags": q.get("tags", []),
            "spans": len(q["spans"]),
        })
        print(f"  {q['no']:>5}  {merged.width}x{merged.height}  "
              f"{path.stat().st_size // 1024:>3} KB  ({lec_names.get(lec, lec)})")

    meta_path = WORK / "scan_questions.json"
    meta_path.write_text(json.dumps(made, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum((OUT / f"lec{m['lec']}" / f"lec{m['lec']}_{m['no']}.jpg").stat().st_size
                for m in made)
    print(f"\n共 {len(made)} 题，图片合计 {total // 1024} KB -> {meta_path}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(1)
    cmd = sys.argv[1]
    pdf = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2].endswith(".pdf") else PDF
    if cmd == "preview":
        pages = [int(x) for x in sys.argv[-1].split(",")]
        cmd_preview(pdf, pages)
    elif cmd == "build":
        cmd_build(pdf)
    else:
        print(__doc__)