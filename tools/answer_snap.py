"""按「读出来的高度百分比」裁切解析：吸附到最近的空白行再切。

不是像素猜测：位置是人（模型）看标尺图读出来的，
脚本只负责把它对齐到最近的一行空白，避免切到字。

MARKS: 题号 -> (答案页, 起始高度百分比)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cropscan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PDF = (r"D:\张宇考研数学基础30讲-基础300题【线性代数分册】2024版 -- 张宇 -- 2023 "
       r"-- 北京理工大学出版社 -- bfb756880c9d977e7b82936d3d9dd968 -- Anna’s Archive.pdf")
OUT = ROOT / "web" / "assets" / "scan" / "answers_q"

MARKS: dict[str, tuple[int, float]] = {
    # 第1讲（p17–p19）
    "1.1": (17, 25.5), "1.2": (17, 45.5), "1.3": (17, 55.5),
    "1.4": (17, 73.5), "1.5": (17, 90.5),
    "1.6": (18, 47.5), "1.7": (18, 60.0), "1.8": (18, 74.5),
    "1.9": (19, 15.5), "1.10": (19, 30.5),
    # 第2讲（p20–p23）
    "2.1": (20, 25.5), "2.2": (20, 35.5), "2.3": (20, 43.5),
    "2.4": (20, 50.5), "2.5": (20, 65.5),
    "2.6": (21, 8.0), "2.7": (21, 15.5), "2.8": (21, 28.0),
    "2.9": (21, 50.5), "2.10": (21, 89.5),
    "2.11": (22, 35.5), "2.12": (22, 63.5), "2.13": (22, 87.0), "2.14": (22, 93.5),
    "2.15": (23, 19.0),
    # 第3讲（p24–p28）
    "3.1": (24, 26.5), "3.2": (24, 42.0), "3.3": (24, 61.5), "3.4": (24, 86.5),
    "3.5": (25, 9.5), "3.6": (25, 40.0), "3.7": (25, 59.0), "3.8": (25, 70.5),
    "3.9": (26, 54.5), "3.10": (26, 79.5),
    "3.11": (27, 19.5), "3.12": (27, 61.5), "3.13": (27, 87.5),
    "3.14": (28, 18.5),
    # 第4讲（p29–p34）
    "4.1": (29, 25.0), "4.2": (29, 35.0), "4.3": (29, 56.0), "4.4": (29, 74.5),
    "4.5": (30, 17.0), "4.6": (30, 44.5),
    "4.7": (31, 24.0), "4.8": (31, 46.0), "4.9": (31, 54.0),
    "4.10": (31, 79.0), "4.11": (31, 86.5),
    "4.12": (32, 72.0),
    "4.13": (33, 7.5),
    # 第5讲（p35–p37）
    "5.1": (35, 24.0), "5.2": (35, 39.5), "5.3": (35, 45.5), "5.4": (35, 52.0),
    "5.5": (35, 65.0), "5.6": (35, 67.5), "5.7": (35, 88.5), "5.8": (35, 92.5),
    "5.9": (36, 21.0), "5.10": (36, 47.0), "5.11": (36, 64.0), "5.12": (36, 84.5),
    "5.13": (37, 52.5),
    # 第6讲（p38–p42）
    "6.1": (38, 25.0), "6.2": (38, 54.0), "6.3": (38, 58.5), "6.4": (38, 76.5),
    "6.5": (38, 87.5),
    "6.6": (39, 12.0), "6.7": (39, 47.0), "6.8": (39, 60.0), "6.9": (39, 88.0),
    "6.10": (40, 52.5), "6.11": (40, 91.0),
    "6.12": (41, 70.0), "6.13": (41, 90.0),
    "6.14": (42, 12.0), "6.15": (42, 39.0),
}

_cache: dict[int, dict] = {}


def page(page_no: int) -> dict:
    if page_no in _cache:
        return _cache[page_no]
    img = cropscan.page_image(PDF, page_no)
    prof = cropscan.ink_rows(img)
    scale = img.height / len(prof)
    blocks, _ = cropscan.find_blocks(prof)
    data = {"img": img, "h": img.height, "w": img.width,
            "prof": prof, "scale": scale, "blocks": blocks}
    _cache[page_no] = data
    return data


def text_start(page_no: int, until_px: int) -> int | None:
    """续页里第一条「正文行」的顶部（跳过页眉与章节横幅）。"""
    d = page(page_no)
    h, scale = d["h"], d["scale"]
    for b in d["blocks"]:
        top = b.top * scale
        height = (b.bottom - b.top) * scale
        if top < h * 0.06 or top > until_px:
            continue
        if height < 120:          # 横幅/装饰块很高，正文行不会
            return int(top)
    return None


def page_lines(page_no: int) -> list[tuple[int, int, int]]:
    """本页每个文字行的 (顶部像素, 行首 x, 首块宽度)，缓存。"""
    d = page(page_no)
    if "lines" in d:
        return d["lines"]
    from answer_detect import first_token
    out = []
    for b in d["blocks"]:
        t, bo = int(b.top * d["scale"]), int(b.bottom * d["scale"])
        if bo - t < 8:
            continue
        try:
            sx, wd, _ = first_token(d["img"], t, bo)
        except Exception:
            continue
        out.append((t, sx, wd))
    d["lines"] = out
    return out


def snap(page_no: int, pct: float, window_ratio: float = 0.03) -> int:
    """切在「题首行」上方。

    题号行相对正文是缩进的，所以在标记高度 ±3% 内找出比周围更靠右、
    且首块很窄的那一行，就是本题的「N.M …」行。
    """
    d = page(page_no)
    h, W = d["h"], d["w"]
    target = h * pct / 100.0

    lines = [ln for ln in page_lines(page_no) if abs(ln[0] - target) <= h * window_ratio]
    if lines:
        xs = sorted(ln[1] for ln in lines)
        median = xs[len(xs) // 2]
        cands = [ln for ln in lines if ln[1] > median + 0.012 * W and ln[2] < 0.05 * W]
        if cands:
            top = min(cands, key=lambda ln: abs(ln[0] - target))[0]
            return max(0, top - 10)

    # 退化：向上找最近的空白行
    prof, scale = d["prof"], d["scale"]
    r0 = int(target / scale)
    for delta in range(0, int(160 / scale) + 1):
        rr = r0 - delta
        if rr <= 0:
            break
        if prof[rr] <= 1:
            return int(rr * scale)
    return int(target)


def crop(page_no: int, top: int, bottom: int | None,
         trim_top: bool, trim_bottom: bool) -> Image.Image:
    d = page(page_no)
    h = d["h"]
    b = h if bottom is None else bottom
    t = max(0, top - 6)
    if trim_top:
        t += int(h * 0.045)
    if trim_bottom or bottom is None:
        b -= int(h * 0.03)
    if b <= t + 10:
        b = min(h, t + 10)
    return d["img"].crop((0, t, d["w"], b))


def build(pairs: list[tuple[str, int, float]]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    made = []
    for i, (no, pno, pct) in enumerate(pairs):
        nxt = pairs[i + 1] if i + 1 < len(pairs) else None
        top = snap(pno, pct)

        parts = []
        if nxt and nxt[1] == pno:
            parts.append(crop(pno, top, snap(pno, nxt[2]), False, False))
        else:
            parts.append(crop(pno, top, None, False, True))
            p = pno + 1
            while nxt and p < nxt[1]:
                d = page(p)
                parts.append(d["img"].crop((0, int(d["h"] * 0.05), d["w"], int(d["h"] * 0.97))))
                p += 1
            if nxt:
                # 续页只取到下一题起点，并跳过页眉/章节横幅
                end = snap(nxt[1], nxt[2])
                start = text_start(nxt[1], end)
                if start is not None and start < end - 10:
                    d = page(nxt[1])
                    parts.append(d["img"].crop((0, max(0, start - 6), d["w"], end)))

        imgs = [cropscan.enhance(x, target_width=1500) for x in parts]
        gap = 16
        W = max(x.width for x in imgs)
        H = sum(x.height for x in imgs) + gap * (len(imgs) - 1)
        canvas = Image.new("L", (W, H), 255)
        d2 = ImageDraw.Draw(canvas)
        y = 0
        for k, im in enumerate(imgs):
            canvas.paste(im, (0, y))
            y += im.height
            if k < len(imgs) - 1:
                for x in range(0, W, 18):
                    d2.line([(x, y + gap // 2), (x + 9, y + gap // 2)], fill=175, width=2)
                y += gap
        path = OUT / f"ans_{no}.jpg"
        canvas.save(path, quality=88, optimize=True, progressive=True)
        made.append({"no": no, "img": str(path.relative_to(ROOT / "web")).replace("\\", "/"),
                     "w": canvas.width, "h": canvas.height, "page": pno, "pages": len(imgs)})
        print(f"  {no:>5}  {canvas.width}x{canvas.height}  {path.stat().st_size // 1024:>3} KB  段 {len(imgs)}")

    meta = ROOT / "work" / "scan" / "answers_q.json"
    old = {}
    if meta.exists():
        for item in json.loads(meta.read_text(encoding="utf-8")):
            old[item["no"]] = item
    for m in made:
        old[m["no"]] = m
    meta.write_text(json.dumps(list(old.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n本次 {len(made)} 题 -> {meta}")


if __name__ == "__main__":
    pairs = sorted(MARKS.items(), key=lambda kv: (kv[1][0], kv[1][1]))
    build([(no, p, pct) for no, (p, pct) in pairs])