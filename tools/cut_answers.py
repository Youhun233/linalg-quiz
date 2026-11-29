"""把答案页按讲次裁切成图片，供网站「看解析」使用。

讲次分界（PDF 页号，依据答案页上出现的题号确认）：
    第1讲 1.1–1.10 → p17–p19
    第2讲 2.1–2.15 → p20–p23
    第3讲 3.1–3.14 → p24–p28
    第4讲 4.1–4.13 → p29–p34
    第5讲 5.1–5.13 → p35–p37
    第6讲 6.1–6.15 → p38–p42
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cropscan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PDF = (r"D:\张宇考研数学基础30讲-基础300题【线性代数分册】2024版 -- 张宇 -- 2023 "
       r"-- 北京理工大学出版社 -- bfb756880c9d977e7b82936d3d9dd968 -- Anna’s Archive.pdf")

OUT = ROOT / "web" / "assets" / "scan" / "answers"

RANGES = {
    1: (17, 19),
    2: (20, 23),
    3: (24, 28),
    4: (29, 34),
    5: (35, 37),
    6: (38, 42),
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    index: list[dict] = []
    total = 0
    for lec, (a, b) in RANGES.items():
        pages = []
        for pno in range(a, b + 1):
            img = cropscan.page_image(PDF, pno)
            page = cropscan.enhance(img, target_width=2000, sharpen=True)
            path = OUT / f"lec{lec}_p{pno}.jpg"
            page.save(path, quality=86, optimize=True, progressive=True)
            size = path.stat().st_size
            total += size
            pages.append({
                "page": pno,
                "img": str(path.relative_to(ROOT / "web")).replace("\\", "/"),
                "w": page.width,
                "h": page.height,
            })
            print(f"  lec{lec} p{pno}: {page.width}x{page.height} {size // 1024} KB")
        index.append({"lec": lec, "pages": pages})

    meta = ROOT / "work" / "scan" / "answers_index.json"
    meta.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n共 {sum(len(i['pages']) for i in index)} 页，合计 {total // 1024} KB")
    print("->", meta)


if __name__ == "__main__":
    main()