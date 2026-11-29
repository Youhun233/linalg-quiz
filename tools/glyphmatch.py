"""用字形轮廓指纹找回子集字体里丢失的 Unicode。

问题
----
dvipdfmx 这类工具会把 SimHei 切成一个个只有几个字形的小子集，
并且把 cmap（Unicode→GID）剥掉，只留下 PDF 里用的代码 → GID 映射。
于是文本层能读出字节，却不知道对应哪个汉字。

办法
----
字形轮廓本身没变。拿系统里的原版字体（SimHei 等）为每个 GID 算一个
"轮廓点坐标指纹"，再对子集里的 GID 算同样的指纹，就能对上号，
再借原版字体的 cmap 反查出 Unicode。
"""
from __future__ import annotations

import hashlib
import json
import struct
import time
from pathlib import Path

from ttf import TrueTypeFont, _parse_glyph_points

WINDOWS_FONTS = Path("C:/Windows/Fonts")

# 参考字体：BaseFont 关键字 → 系统字体文件
REFERENCE_FONTS: dict[str, str] = {
    "simhei": "simhei.ttf",
    "simsun": "simsun.ttc",
    "nsimsun": "simsun.ttc",
    "kaiti": "simkai.ttf",
    "fangsong": "simfang.ttf",
    "yahei": "msyh.ttc",
    "microsoftyahei": "msyh.ttc",
    "simli": "simli.ttf",
    "simyou": "simyou.ttf",
}

_mem: dict[str, dict[str, str]] = {}


def font_cache_dir() -> Path:
    d = Path(__file__).resolve().parents[1] / "work" / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _ttc_offset(data: bytes) -> int:
    """TTC 集合取第一个字体的表目录偏移。"""
    if data[:4] == b"ttcf" and len(data) >= 16:
        return struct.unpack_from(">I", data, 12)[0]
    return 0


def resolve_reference(basefont: str) -> Path | None:
    low = basefont.lower().replace("+", "")
    for key, fname in REFERENCE_FONTS.items():
        if key in low:
            p = WINDOWS_FONTS / fname
            if p.exists():
                return p
    return None


def build_reference_index(font_path: Path) -> dict[str, str]:
    """为参考字体建立 指纹 → Unicode 索引（带磁盘缓存）。"""
    key = font_path.name
    if key in _mem:
        return _mem[key]

    cache = font_cache_dir() / f"glyphindex_{font_path.stem}.json"
    st = font_path.stat()
    stamp = f"{st.st_size}:{int(st.st_mtime)}"
    if cache.exists():
        try:
            payload = json.loads(cache.read_text(encoding="utf-8"))
            if payload.get("stamp") == stamp:
                _mem[key] = payload["index"]
                return _mem[key]
        except (ValueError, KeyError):
            pass

    data = font_path.read_bytes()
    font = TrueTypeFont(data, _ttc_offset(data))
    loca = font.locate()
    n = font.num_glyphs()

    # GID → Unicode：cmap 反查（同一 GID 可能对应多个码位，优先 CJK）
    gid_to_char: dict[int, str] = {}
    for code, gid in font.cmap_unicode_to_gid().items():
        if code >= 0xF000:          # 符号子表的伪码位
            continue
        prev = gid_to_char.get(gid)
        if prev is None or (not _is_cjk(prev) and _is_cjk(chr(code))):
            gid_to_char[gid] = chr(code)

    index: dict[str, str] = {}
    for gid in range(n):
        sig = font.glyph_signature(gid, loca)
        if not sig or sig.startswith("composite:"):
            continue
        ch = gid_to_char.get(gid)
        if ch and sig not in index:
            index[sig] = ch

    _mem[key] = index
    try:
        cache.write_text(
            json.dumps({"stamp": stamp, "index": index}, ensure_ascii=False),
            encoding="utf-8",
        )
    except OSError:
        pass
    return index


def _is_cjk(ch: str) -> bool:
    if not ch:
        return False
    o = ord(ch)
    return 0x3400 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF


def gid_to_unicode(subset: TrueTypeFont,
                   ref_index: dict[str, str]) -> dict[int, str]:
    """子集字体 GID → Unicode。"""
    loca = subset.locate()
    out: dict[int, str] = {}
    for gid in range(subset.num_glyphs()):
        sig = subset.glyph_signature(gid, loca)
        if not sig:
            continue
        ch = ref_index.get(sig)
        if ch:
            out[gid] = ch
    return out


def decode_subset_font(font_bytes: bytes, basefont: str) -> dict[int, str]:
    """子集字体 → {PDF 代码: 字符}。

    子集自带的 cmap 提供 代码→GID，指纹比对提供 GID→Unicode。
    """
    ref = resolve_reference(basefont)
    if ref is None:
        return {}
    try:
        index = build_reference_index(ref)
    except Exception:
        return {}
    if not index:
        return {}

    subset = TrueTypeFont(font_bytes)
    code_to_gid = subset.cmap_unicode_to_gid()
    if not code_to_gid:
        return {}
    gid_chars = gid_to_unicode(subset, index)

    out: dict[int, str] = {}
    for code, gid in code_to_gid.items():
        if code >= 0xF000:
            continue
        ch = gid_chars.get(gid)
        if ch:
            out[code] = ch
    return out


if __name__ == "__main__":
    p = WINDOWS_FONTS / "simhei.ttf"
    t0 = time.time()
    idx = build_reference_index(p)
    print(f"index {len(idx)} glyphs in {time.time() - t0:.1f}s")
    sample = list(idx.items())[:5]
    print(sample)