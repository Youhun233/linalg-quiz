"""TrueType 字体解析：给"没有 ToUnicode 的子集字体"找回字形对应的 Unicode。

很多 LaTeX/dvipdfmx 生成的 PDF 只嵌 SimHei 子集，既无 ToUnicode 也无 Encoding，
文本层里的字节其实是字形索引。要还原中文，只能读字体本身的 cmap / post 表：

- cmap 表：Unicode → GlyphID。反过来查就是 GlyphID → Unicode。
- post 表 2.0：GlyphID → 字形名，CJK 子集里常是 uniXXXX，能直接还原。
"""
from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass


@dataclass
class TableRecord:
    tag: str
    offset: int
    length: int


class TrueTypeFont:
    def __init__(self, data: bytes, offset: int = 0):
        self.data = data
        self.base = offset          # TTC 集合里某个字体的表目录起点
        self.tables: dict[str, TableRecord] = {}
        self._loca_cache: list[int] | None = None
        self._parse_tables()

    def _u16(self, off: int) -> int:
        return struct.unpack_from(">H", self.data, off)[0]

    def _u32(self, off: int) -> int:
        return struct.unpack_from(">I", self.data, off)[0]

    def _parse_tables(self) -> None:
        if len(self.data) < self.base + 12:
            return
        num_tables = self._u16(self.base + 4)
        for i in range(num_tables):
            base = self.base + 12 + i * 16
            if base + 16 > len(self.data):
                break
            tag = self.data[base:base + 4].decode("latin-1")
            offset = self._u32(base + 8)
            length = self._u32(base + 12)
            if offset < len(self.data):
                self.tables[tag] = TableRecord(tag, offset, length)

    # -- cmap ---------------------------------------------------------
    def cmap_unicode_to_gid(self) -> dict[int, int]:
        """返回 Unicode → GlyphID（合并所有子表，取前向映射）。"""
        rec = self.tables.get("cmap")
        if rec is None:
            return {}
        d = self.data
        try:
            n = self._u16(rec.offset + 2)
        except struct.error:
            return {}
        out: dict[int, int] = {}
        for i in range(n):
            base = rec.offset + 4 + i * 8
            if base + 8 > len(d):
                break
            sub_offset = self._u32(base + 4)
            pos = rec.offset + sub_offset
            if pos + 2 > len(d):
                continue
            fmt = self._u16(pos)
            try:
                if fmt == 4:
                    out.update(self._cmap4(pos))
                elif fmt == 12:
                    out.update(self._cmap12(pos))
                elif fmt == 0:
                    for code in range(256):
                        gid = d[pos + 6 + code]
                        if gid:
                            out.setdefault(code, gid)
            except (struct.error, IndexError):
                continue
        return out

    def _cmap4(self, pos: int) -> dict[int, int]:
        d = self.data
        seg_x2 = self._u16(pos + 6)
        seg = seg_x2 // 2
        end_base = pos + 14
        start_base = end_base + seg_x2 + 2
        delta_base = start_base + seg_x2
        range_base = delta_base + seg_x2
        out: dict[int, int] = {}
        for i in range(seg):
            end = self._u16(end_base + i * 2)
            start = self._u16(start_base + i * 2)
            delta = self._u16(delta_base + i * 2)
            ro = self._u16(range_base + i * 2)
            if start == 0xFFFF:
                continue
            for code in range(start, min(end, 0xFFFE) + 1):
                if ro == 0:
                    gid = (code + delta) & 0xFFFF
                else:
                    addr = range_base + i * 2 + ro + (code - start) * 2
                    if addr + 2 > len(d):
                        continue
                    gid = self._u16(addr)
                    if gid:
                        gid = (gid + delta) & 0xFFFF
                if gid:
                    out[code] = gid
        return out

    def _cmap12(self, pos: int) -> dict[int, int]:
        d = self.data
        n_groups = self._u32(pos + 12)
        out: dict[int, int] = {}
        base = pos + 16
        for i in range(min(n_groups, 100000)):
            off = base + i * 12
            if off + 12 > len(d):
                break
            start = self._u32(off)
            end = self._u32(off + 4)
            gid0 = self._u32(off + 8)
            if end - start > 0x20000:
                continue
            for j, code in enumerate(range(start, end + 1)):
                out[code] = gid0 + j
        return out

    # -- glyf：字形轮廓指纹 -------------------------------------------
    def num_glyphs(self) -> int:
        rec = self.tables.get("maxp")
        if rec is None or rec.offset + 6 > len(self.data):
            return 0
        return self._u16(rec.offset + 4)

    def locate(self) -> list[int]:
        if self._loca_cache is not None:
            return self._loca_cache
        head = self.tables.get("head")
        loca = self.tables.get("loca")
        if head is None or loca is None:
            self._loca_cache = []
            return self._loca_cache
        fmt = struct.unpack_from(">h", self.data, head.offset + 50)[0]
        n = self.num_glyphs() + 1
        out: list[int] = []
        for i in range(n):
            if fmt == 0:
                off = loca.offset + i * 2
                if off + 2 > len(self.data):
                    break
                out.append(self._u16(off) * 2)
            else:
                off = loca.offset + i * 4
                if off + 4 > len(self.data):
                    break
                out.append(self._u32(off))
        self._loca_cache = out
        return out

    def glyph_signature(self, gid: int, loca: list[int] | None = None) -> str:
        """字形指纹：基于轮廓点坐标，忽略 hinting，便于跨子集匹配。"""
        loca = loca if loca is not None else self.locate()
        glyf = self.tables.get("glyf")
        if glyf is None or gid + 1 >= len(loca):
            return ""
        start, end = loca[gid], loca[gid + 1]
        if end <= start:
            return ""
        blob = self.data[glyf.offset + start:glyf.offset + end]
        points = _parse_glyph_points(blob)
        if points is None:
            return "composite:" + hashlib.sha1(blob).hexdigest()[:16]
        return hashlib.sha1(repr(points).encode()).hexdigest()[:16]


# -- post ---------------------------------------------------------
    def post_glyph_names(self) -> dict[int, str]:
        rec = self.tables.get("post")
        if rec is None:
            return {}
        d = self.data
        pos = rec.offset
        try:
            version = self._u32(pos)
        except struct.error:
            return {}
        if version != 0x00020000:
            return {}
        n = self._u16(pos + 32)
        idx_base = pos + 34
        if idx_base + n * 2 > len(d):
            return {}
        indices = [self._u16(idx_base + i * 2) for i in range(n)]
        names: list[str] = []
        p = idx_base + n * 2
        while p < len(d) and len(names) < 10000:
            length = d[p]
            p += 1
            if p + length > len(d):
                break
            names.append(d[p:p + length].decode("latin-1"))
            p += length
        out: dict[int, str] = {}
        for gid, idx in enumerate(indices):
            if idx >= 258 and idx - 258 < len(names):
                out[gid] = names[idx - 258]
        return out

    def glyph_to_unicode(self) -> dict[int, str]:
        """GlyphID → Unicode 字符。优先 cmap 反查，其次 post 字形名。"""
        out: dict[int, str] = {}
        forward = self.cmap_unicode_to_gid()
        for code, gid in forward.items():
            if gid not in out and code > 0:
                out[gid] = chr(code)
        names = self.post_glyph_names()
        for gid, name in names.items():
            if gid in out:
                continue
            ch = _name_to_char(name)
            if ch:
                out[gid] = ch
        return out


_AGL = {
    "space": " ", "period": ".", "comma": ",", "hyphen": "-", "minus": "−",
    "plus": "+", "equal": "=", "slash": "/", "colon": ":", "semicolon": ";",
    "parenleft": "(", "parenright": ")", "bracketleft": "[", "bracketright": "]",
    "braceleft": "{", "braceright": "}", "quotesingle": "'", "quotedbl": '"',
    "question": "?", "exclam": "!", "percent": "%", "ampersand": "&",
    "asterisk": "*", "at": "@", "numbersign": "#", "dollar": "$",
    "less": "<", "greater": ">", "asciitilde": "~", "underscore": "_",
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}


def _name_to_char(name: str) -> str:
    if name in _AGL:
        return _AGL[name]
    if len(name) == 1:
        return name
    low = name.lower()
    if low.startswith("uni") and len(low) >= 7:
        try:
            return chr(int(low[3:7], 16))
        except ValueError:
            return ""
    if low.startswith("u") and 5 <= len(low) <= 8:
        try:
            return chr(int(low[1:], 16))
        except ValueError:
            return ""
    return ""


def _parse_glyph_points(data: bytes) -> tuple[tuple[int, int], ...] | None:
    """解析简单字形轮廓点；复合字形返回 None。"""
    if len(data) < 10:
        return None
    n = struct.unpack_from(">h", data, 0)[0]
    if n < 0:
        return None
    if n == 0:
        return ()
    p = 10
    end_pts: list[int] = []
    for _ in range(n):
        if p + 2 > len(data):
            return None
        end_pts.append(struct.unpack_from(">H", data, p)[0])
        p += 2
    num_pts = end_pts[-1] + 1
    if p + 2 > len(data):
        return None
    instr_len = struct.unpack_from(">H", data, p)[0]
    p += 2 + instr_len
    flags: list[int] = []
    while len(flags) < num_pts:
        if p >= len(data):
            return None
        f = data[p]
        p += 1
        flags.append(f)
        if f & 8:
            if p >= len(data):
                return None
            rep = data[p]
            p += 1
            flags.extend([f] * rep)
    flags = flags[:num_pts]
    xs: list[int] = []
    x = 0
    for f in flags:
        if f & 2:
            if p >= len(data):
                return None
            dx = data[p]
            p += 1
            x += dx if (f & 16) else -dx
        elif not (f & 16):
            if p + 2 > len(data):
                return None
            x += struct.unpack_from(">h", data, p)[0]
            p += 2
        xs.append(x)
    ys: list[int] = []
    y = 0
    for f in flags:
        if f & 4:
            if p >= len(data):
                return None
            dy = data[p]
            p += 1
            y += dy if (f & 32) else -dy
        elif not (f & 32):
            if p + 2 > len(data):
                return None
            y += struct.unpack_from(">h", data, p)[0]
            p += 2
        ys.append(y)
    return tuple(zip(xs, ys))
