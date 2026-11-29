"""把扫描页按行投影切成一道一道题，直接输出原图裁片。

思路
----
数学题没法靠 OCR 保证零错，但图像不会错。所以不做文字转录，改为：

    扫描页 → 行投影找空白带 → 得到题目边界 → 原地裁图

只要切点落在两题之间的空白里，内容就与原文 100% 一致；切点是否合理，
用叠加了切线的预览图人工一眼就能确认。

坐标单位都是整页位图像素（约 500 DPI）。
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pdfmini import PDFDoc, Stream, decode_stream  # noqa: E402


# ------------------------------------------------------------------ 取图

def page_image(pdf_path: str | Path, page_no: int) -> Image.Image:
    """取出某页的内嵌扫描图（1-based 页号）。"""
    doc = PDFDoc(pdf_path)
    page = doc.pages()[page_no - 1]
    xobjs = doc.get(doc.get(page, "Resources") or {}, "XObject") or {}
    best = None
    for name, ref in (xobjs.items() if isinstance(xobjs, dict) else []):
        obj = doc.resolve(ref)
        if not isinstance(obj, Stream) or obj.get("Subtype") != "Image":
            continue
        w = int(doc.resolve(obj.get("Width")) or 0)
        h = int(doc.resolve(obj.get("Height")) or 0)
        if w * h < 100000:
            continue
        if best is None or w * h > best[0]:
            best = (w * h, obj, w, h)
    if best is None:
        raise RuntimeError(f"第 {page_no} 页没有扫描图")

    _, obj, w, h = best
    raw = decode_stream(doc, obj)
    filt = doc.resolve(obj.get("Filter"))
    filters = filt if isinstance(filt, list) else [filt]
    filters = [str(doc.resolve(f)) for f in filters]

    # 同一本书里混着三种存法：裸 RGB 位图 / JPEG / JPEG2000
    if raw[:2] == b"\xff\xd8" or "DCTDecode" in filters \
            or "JPXDecode" in filters or raw[:12].endswith(b"jP  \r\n\x87\n"):
        from io import BytesIO
        try:
            return Image.open(BytesIO(raw)).convert("RGB")
        except Exception as exc:  # JP2 需要 openjpeg 支持
            raise RuntimeError(f"第 {page_no} 页图像解码失败（{filters}）：{exc}") from exc

    cs = doc.resolve(obj.get("ColorSpace"))
    bpc = int(doc.resolve(obj.get("BitsPerComponent")) or 8)
    if isinstance(cs, list):                      # [/Indexed ...]
        cs = str(doc.resolve(cs[0]))
    cs = str(cs)
    ch = {"DeviceRGB": 3, "DeviceGray": 1, "DeviceCMYK": 4}.get(cs, 3)
    if bpc == 1:
        return Image.frombytes("1", (w, h), raw, "raw", "1;I").convert("L")
    mode = {1: "L", 3: "RGB", 4: "CMYK"}[ch]
    expected = w * h * ch
    if len(raw) < expected:
        raise RuntimeError(f"图像数据不足：{len(raw)} < {expected}")
    img = Image.frombytes(mode, (w, h), raw[:expected])
    if mode == "CMYK":
        img = img.convert("RGB")
    return img


# -------------------------------------------------------------- 版面分析

@dataclass
class Block:
    top: int
    bottom: int

    @property
    def height(self) -> int:
        return self.bottom - self.top


def ink_rows(img: Image.Image) -> np.ndarray:
    """每行墨迹像素数（先降采样，快且够用）。"""
    small = img.convert("L")
    if small.width > 1200:
        ratio = 1200 / small.width
        small = small.resize((1200, int(small.height * ratio)), Image.BILINEAR)
    arr = np.asarray(small, dtype=np.uint8)
    return (arr < 190).sum(axis=1)


def find_blocks(profile: np.ndarray, ink_thresh: int = 1,
                min_gap_ratio: float = 0.35) -> tuple[list[Block], list[tuple[int, int]]]:
    """找文本行块与行间空白。

    返回 (内容块列表, 空白带列表)，坐标都是降采样后的行号。
    """
    rows = profile > ink_thresh
    blocks: list[Block] = []
    gaps: list[tuple[int, int]] = []
    i = 0
    n = len(rows)
    while i < n:
        if rows[i]:
            j = i
            while j < n and rows[j]:
                j += 1
            blocks.append(Block(i, j))
            i = j
        else:
            j = i
            while j < n and not rows[j]:
                j += 1
            gaps.append((i, j))
            i = j
    return blocks, gaps


def merge_lines(blocks: list[Block], gaps: list[tuple[int, int]],
                gap_threshold: float) -> list[Block]:
    """把行合成题目块：间距小于阈值的行属于同一题。"""
    if not blocks:
        return []
    merged: list[Block] = [Block(blocks[0].top, blocks[0].bottom)]
    for prev_b, next_b in zip(blocks, blocks[1:]):
        gap = next_b.top - merged[-1].bottom
        if gap <= gap_threshold:
            merged[-1].bottom = next_b.bottom
        else:
            merged.append(Block(next_b.top, next_b.bottom))
    return merged


def suggest_gap_threshold(gaps: list[tuple[int, int]], blocks: list[Block]) -> float:
    """用行间距的分位数估计「题内行距」与「题间空白」的分界。"""
    if not gaps:
        return 0.0
    lens = sorted(b - a for a, b in gaps)
    # 去掉过小的（抗锯齿缝隙）
    lens = [x for x in lens if x >= 2]
    if not lens:
        return 0.0
    med = lens[len(lens) // 2]
    p75 = lens[int(len(lens) * 0.75)]
    return max(med * 1.8, p75 * 1.2, med + 6)


# -------------------------------------------------------------- 预览/裁剪

def draw_preview(img: Image.Image, cuts_px: list[int], out: Path,
                 downscale: int = 3) -> Path:
    small = img.copy()
    small.thumbnail((small.width // downscale, small.height // downscale), Image.LANCZOS)
    ratio = small.height / img.height
    draw = ImageDraw.Draw(small)
    for i, y in enumerate(cuts_px):
        yy = int(y * ratio)
        draw.line([(0, yy), (small.width, yy)], fill=(220, 30, 40), width=3)
        draw.text((6, max(0, yy - 16)), f"{i + 1}", fill=(220, 30, 40))
    out.parent.mkdir(parents=True, exist_ok=True)
    small.convert("RGB").save(out, quality=88)
    return out


def slice_blocks(img: Image.Image, blocks: list[Block], scale: float,
                 outdir: Path, prefix: str, pad: int = 12,
                 max_width: int = 1400) -> list[Path]:
    """按块裁图并导出（灰度 JPEG，控制体积）。"""
    outdir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for i, b in enumerate(blocks):
        top = max(0, int(b.top / scale) - pad)
        bot = min(img.height, int(b.bottom / scale) + pad)
        crop = img.crop((0, top, img.width, bot)).convert("L")
        if crop.width > max_width:
            ratio = max_width / crop.width
            crop = crop.resize((max_width, int(crop.height * ratio)), Image.LANCZOS)
        path = outdir / f"{prefix}_{i + 1:02d}.jpg"
        crop.save(path, quality=82, optimize=True)
        saved.append(path)
    return saved


# -------------------------------------------------------------- 图像增强

def enhance(img: Image.Image, target_width: int = 2200,
            sharpen: bool = True, white_clean: bool = True) -> Image.Image:
    """扫描件增强：提黑压白 → 锐化 → 按显示尺寸重采样。

    不要二值化：那会把笔画边缘的灰度抹掉，缩小后反而糊。
    正确顺序是「先归一化对比度、再锐化、最后 LANCZOS 缩小」，
    缩小本身会进一步聚拢笔画，看起来比原图更清晰。
    """
    from PIL import ImageFilter, ImageOps

    g = img.convert("L")
    # 两端各裁掉 0.4% 的极值，抗噪；之后线性拉伸到 0–255
    g = ImageOps.autocontrast(g, cutoff=0.4)
    if white_clean:
        # 极浅的灰点压成纯白、极深的压成纯黑，去掉扫描底灰
        lut = [0 if v < 26 else (255 if v > 243 else v) for v in range(256)]
        g = g.point(lut)
    if g.width > target_width:
        ratio = target_width / g.width
        g = g.resize((target_width, max(1, int(g.height * ratio))), Image.LANCZOS)
    if sharpen:
        g = g.filter(ImageFilter.UnsharpMask(radius=1.1, percent=115, threshold=2))
    return g


# -------------------------------------------------------------- 编号预览

def block_preview(img: Image.Image, blocks: list[Block], out: Path,
                  profile_height: int, downscale: int = 4) -> Path:
    """给每个行块编号，供人工点出「哪几块是题首」。

    blocks 的坐标是行投影空间（profile_height 行），需要先换算回整页像素。
    """
    from PIL import ImageFont

    small = img.copy()
    small.thumbnail((small.width // downscale, small.height // downscale), Image.LANCZOS)
    to_img = img.height / max(1, profile_height)
    to_small = small.height / img.height
    lab_w = 78
    canvas = Image.new("RGB", (small.width + lab_w, small.height), "white")
    canvas.paste(small.convert("RGB"), (lab_w, 0))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arialbd.ttf", 17)
    except OSError:
        font = ImageFont.load_default()

    for i, b in enumerate(blocks):
        y0 = int(b.top * to_img * to_small)
        y1 = int(b.bottom * to_img * to_small)
        draw.line([(lab_w - 6, y0), (canvas.width, y0)], fill=(232, 110, 110), width=2)
        draw.rectangle([0, max(0, y0 - 1), lab_w - 8, min(canvas.height, max(y1, y0 + 18))],
                       fill=(226, 234, 248), outline=(120, 150, 200))
        draw.text((10, y0 + 1), str(i + 1), fill=(20, 50, 120), font=font)
    canvas.save(out, quality=90)
    return out


def cut_questions(img: Image.Image, blocks: list[Block], starts: list[int],
                  outdir: Path, prefix: str, numbers: list[str] | None = None,
                  target_width: int = 2200, pad_ratio: float = 0.008,
                  quality: int = 88, final_end_block: int | None = None,
                  scale: float = 1.0) -> list[tuple[str, Path]]:
    """按「题首块」切片并增强导出。

    starts 是 1-based 的块号；每题的区间从该块顶部到下一个题首块顶部。
    final_end_block 指定最后一题收尾的块（避免把页脚页码切进去）。
    """
    outdir.mkdir(parents=True, exist_ok=True)
    # 块坐标在行投影空间，先换算成整页像素
    blocks = [Block(int(b.top * scale), int(b.bottom * scale)) for b in blocks]
    idx = sorted(s - 1 for s in starts)
    saved: list[tuple[str, Path]] = []
    pad = int(img.height * pad_ratio)
    for k, i in enumerate(idx):
        top = max(0, blocks[i].top - pad)
        if k + 1 < len(idx):
            bottom = blocks[idx[k + 1]].top - pad
        elif final_end_block is not None:
            bottom = blocks[final_end_block - 1].bottom + pad
        else:
            bottom = blocks[i].bottom + pad
        bottom = min(img.height, max(bottom, blocks[i].bottom + 2))
        crop = img.crop((0, top, img.width, bottom))
        crop = enhance(crop, target_width=target_width)
        label = numbers[k] if numbers and k < len(numbers) else f"{k + 1:02d}"
        path = outdir / f"{prefix}_{label}.jpg"
        crop.save(path, quality=quality, optimize=True, progressive=True)
        saved.append((label, path))
    return saved


# ------------------------------------------------------------------ 主流程

def analyze_page(pdf: str, page_no: int, workdir: Path,
                 gap_threshold: float | None = None) -> tuple[list[Block], float]:
    img = page_image(pdf, page_no)
    profile = ink_rows(img)
    scale = img.height / len(profile)
    blocks, gaps = find_blocks(profile)
    thr = gap_threshold if gap_threshold is not None else suggest_gap_threshold(gaps, blocks)
    merged = merge_lines(blocks, gaps, thr)
    cuts = [b.top for b in merged[1:]]
    cuts_px = [int(c * scale) for c in cuts]
    draw_preview(img, cuts_px, workdir / f"preview_p{page_no:02d}.jpg")
    return merged, thr


if __name__ == "__main__":
    src = sys.argv[1]
    page_no = int(sys.argv[2])
    work = Path(__file__).resolve().parents[1] / "work" / "scan"
    blocks, thr = analyze_page(src, page_no, work)
    print(f"第 {page_no} 页：{len(blocks)} 个块，题间间距阈值 {thr:.1f}px")
    for i, b in enumerate(blocks):
        print(f"  #{i + 1}: {b.top}-{b.bottom} (高 {b.height})")
    print("预览：", work / f"preview_p{page_no:02d}.jpg")