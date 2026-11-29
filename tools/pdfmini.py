"""零依赖 PDF 解析器：只用标准库，离线可用。

为什么自己写
------------
沙箱禁止 COM / 脚本宿主 / Chromium 子进程，PyPI 也不可达，
所以没有 PyMuPDF、pdfplumber、pdftotext 可用。这里直接按 PDF 规范实现：

- 对象解析（含 Object Stream 压缩对象、交叉引用容错）
- Filter：FlateDecode（含 PNG/TIFF 预测器）、ASCIIHex、ASCII85、RunLength
- 字体：Type0/Identity-H、简单字体的 ToUnicode CMap 与 Differences 编码
- 文本矩阵 TM/CTM、TJ 数组字距修正、字符宽度表
- 按 Y 轴聚行、按 X 轴排序，输出带包围盒的行，喂给 segment.py

不支持：渲染成图片（那需要字体栅格化）。扫描件改用 extract_images()
把内嵌 JPEG 抠出来，交视觉复核。
"""
from __future__ import annotations

import base64
import re
import zlib
from dataclasses import dataclass
from pathlib import Path

from pdfio import Line, Page

# ---------------------------------------------------------------- PDF 对象


class Ref:
    __slots__ = ("num", "gen")

    def __init__(self, num: int, gen: int = 0):
        self.num = num
        self.gen = gen

    def __repr__(self) -> str:
        return f"Ref({self.num})"


class Stream:
    __slots__ = ("dict", "raw")

    def __init__(self, d: dict, raw: bytes):
        self.dict = d
        self.raw = raw

    def get(self, k, default=None):
        return self.dict.get(k, default)


class Name(str):
    """区分 PDF 名字对象与普通字符串。"""


# ---------------------------------------------------------------- 词法分析

_WS = b"\x00\t\n\x0c\r "
_DELIM = b"()<>[]{}/%"
_NUM_RE = re.compile(rb"[+-]?(?:\d+\.?\d*|\.\d+)")


class Lexer:
    def __init__(self, data: bytes, pos: int = 0):
        self.d = data
        self.i = pos
        self.n = len(data)
        self._buf: list[tuple] = []

    def push(self, tok) -> None:
        self._buf.append(tok)

    def skip_ws(self) -> None:
        d, n = self.d, self.n
        i = self.i
        while i < n:
            c = d[i]
            if c in _WS:
                i += 1
            elif c == 0x25:  # %
                while i < n and d[i] not in b"\r\n":
                    i += 1
            else:
                break
        self.i = i

    def _name(self) -> str:
        i = self.i + 1
        d, n = self.d, self.n
        out = bytearray()
        while i < n and d[i] not in _WS and d[i] not in _DELIM:
            if d[i] == 0x23 and i + 2 < n:      # #XX
                try:
                    out.append(int(d[i + 1:i + 3], 16))
                    i += 3
                    continue
                except ValueError:
                    pass
            out.append(d[i])
            i += 1
        self.i = i
        return out.decode("latin-1")

    def _string(self) -> bytes:
        d, n = self.d, self.n
        i = self.i + 1
        depth = 1
        out = bytearray()
        while i < n:
            c = d[i]
            if c == 0x5C:                       # 反斜杠转义
                i += 1
                if i >= n:
                    break
                e = d[i]
                mp = {0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12,
                      0x28: 40, 0x29: 41, 0x5C: 92}
                if e in mp:
                    out.append(mp[e])
                    i += 1
                elif 0x30 <= e <= 0x37:         # 八进制
                    j = i
                    num = 0
                    while j < n and j < i + 3 and 0x30 <= d[j] <= 0x37:
                        num = num * 8 + (d[j] - 0x30)
                        j += 1
                    out.append(num & 0xFF)
                    i = j
                elif e in (10, 13):             # 续行
                    i += 1
                    if e == 13 and i < n and d[i] == 10:
                        i += 1
                else:
                    out.append(e)
                    i += 1
                continue
            if c == 0x28:
                depth += 1
            elif c == 0x29:
                depth -= 1
                if depth == 0:
                    i += 1
                    break
            out.append(c)
            i += 1
        self.i = i
        return bytes(out)

    def _hex(self) -> bytes:
        d, n = self.d, self.n
        i = self.i + 1
        out = bytearray()
        while i < n and d[i] != 0x3E:
            c = d[i]
            if c in _WS:
                i += 1
                continue
            if c in b"0123456789abcdefABCDEF":
                out.append(c)
            i += 1
        self.i = i + 1
        txt = bytes(out)
        if len(txt) % 2:
            txt += b"0"
        try:
            return binascii_unhex(txt)
        except ValueError:
            return b""

    def _number(self):
        m = _NUM_RE.match(self.d, self.i)
        if not m:
            self.i += 1
            return 0
        s = m.group(0)
        self.i = m.end()
        if b"." in s:
            return float(s)
        return int(s)

    def next_token(self):
        if self._buf:
            return self._buf.pop()
        self.skip_ws()
        if self.i >= self.n:
            return None
        d = self.d
        c = d[self.i]
        if c == 0x2F:
            return ("name", self._name())
        if c == 0x28:
            return ("str", self._string())
        if c == 0x3C:
            if self.i + 1 < self.n and d[self.i + 1] == 0x3C:
                self.i += 2
                return ("<<", None)
            return ("str", self._hex())
        if c == 0x3E:
            if self.i + 1 < self.n and d[self.i + 1] == 0x3E:
                self.i += 2
                return (">>", None)
            self.i += 1
            return ("junk", None)
        if c == 0x5B:
            self.i += 1
            return ("[", None)
        if c == 0x5D:
            self.i += 1
            return ("]", None)
        if c in b"0123456789+-.":
            return ("num", self._number())
        start = self.i
        i = self.i
        while i < self.n and d[i] not in _WS and d[i] not in _DELIM:
            i += 1
        if i == start:
            i = start + 1
        self.i = i
        word = d[start:i].decode("latin-1")
        if word == "true":
            return ("bool", True)
        if word == "false":
            return ("bool", False)
        if word == "null":
            return ("null", None)
        return ("op", word)


def binascii_unhex(txt: bytes) -> bytes:
    return bytes.fromhex(txt.decode("ascii"))


def parse_object(lx: Lexer):
    """解析一个 PDF 对象；数字后面跟 R 则成引用。"""
    tok = lx.next_token()
    if tok is None:
        return None
    kind, val = tok
    if kind == "<<":
        d: dict = {}
        while True:
            t = lx.next_token()
            if t is None or t[0] == ">>":
                break
            if t[0] != "name":
                continue
            key = t[1]
            nxt = lx.next_token()
            if nxt is None:
                break
            if nxt[0] == ">>":
                d[key] = None
                break
            lx.push(nxt)
            d[key] = parse_object(lx)
        return d
    if kind == "[":
        arr = []
        while True:
            t = lx.next_token()
            if t is None or t[0] == "]":
                break
            lx.push(t)
            arr.append(parse_object(lx))
        return arr
    if kind == "num":
        if isinstance(val, int):
            t = lx.next_token()
            if t is not None and t[0] == "num" and isinstance(t[1], int):
                t2 = lx.next_token()
                if t2 is not None and t2[0] == "op" and t2[1] == "R":
                    return Ref(val, t[1])
                if t2 is not None:
                    lx.push(t2)
                lx.push(t)
                return val
            if t is not None:
                lx.push(t)
        return val
    if kind == "name":
        return Name(val)
    if kind == "str":
        return val
    if kind in ("bool", "null"):
        return val
    if kind == "op":
        return ("op", val)
    return None


# ---------------------------------------------------------------- 文档加载

_OBJ_RE = re.compile(rb"(?<![0-9])(\d+)\s+(\d+)\s+obj\b")


class PDFDoc:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.objects: dict[int, object] = {}
        self._parse_all()

    # -- 对象表 -------------------------------------------------------
    def _parse_all(self) -> None:
        data = self.data
        for m in _OBJ_RE.finditer(data):
            num = int(m.group(1))
            if num in self.objects:
                continue
            try:
                obj = self._parse_at(m.end())
            except Exception:
                continue
            self.objects[num] = obj
        self._expand_objstm()

    def _parse_at(self, pos: int):
        lx = Lexer(self.data, pos)
        obj = parse_object(lx)
        lx.skip_ws()
        if isinstance(obj, dict) and self.data[lx.i:lx.i + 6] == b"stream":
            i = lx.i + 6
            if self.data[i:i + 2] == b"\r\n":
                i += 2
            elif self.data[i:i + 1] in (b"\n", b"\r"):
                i += 1
            raw = self._read_stream(obj, i)
            return Stream(obj, raw)
        return obj

    def _read_stream(self, d: dict, start: int) -> bytes:
        length = d.get("Length")
        if isinstance(length, Ref):
            length = self.resolve(length)
        if isinstance(length, int) and 0 < length <= len(self.data) - start:
            tail = self.data[start + length:start + length + 20]
            if b"endstream" in tail:
                return self.data[start:start + length]
        end = self.data.find(b"endstream", start)
        if end < 0:
            end = len(self.data)
        raw = self.data[start:end]
        return raw.rstrip(b"\r\n")

    def _expand_objstm(self) -> None:
        """解压对象流里的间接对象。"""
        for num, obj in list(self.objects.items()):
            if not isinstance(obj, Stream):
                continue
            if obj.get("Type") != "ObjStm":
                continue
            try:
                data = decode_stream(self, obj)
                n = int(self.resolve(obj.get("N", 0)) or 0)
                first = int(self.resolve(obj.get("First", 0)) or 0)
            except Exception:
                continue
            lx = Lexer(data, 0)
            pairs = []
            for _ in range(n):
                a = lx.next_token()
                b = lx.next_token()
                if a is None or b is None:
                    break
                pairs.append((int(a[1]), int(b[1])))
            for objnum, off in pairs:
                if objnum in self.objects:
                    continue
                try:
                    sub = Lexer(data, first + off)
                    self.objects[objnum] = parse_object(sub)
                except Exception:
                    continue

    # -- 访问 ---------------------------------------------------------
    def resolve(self, obj):
        seen = 0
        while isinstance(obj, Ref) and seen < 32:
            obj = self.objects.get(obj.num)
            seen += 1
        return obj

    def get(self, d, key, default=None):
        if isinstance(d, Stream):
            d = d.dict
        if not isinstance(d, dict):
            return default
        v = d.get(key, default)
        return self.resolve(v)

    # -- 页面树 -------------------------------------------------------
    def pages(self) -> list[dict]:
        root = None
        for obj in self.objects.values():
            if isinstance(obj, dict) and obj.get("Type") == "Catalog":
                root = obj
                break
        if root is None:
            # 退化：直接从带 /Type /Page 的对象里按出现顺序取
            return [o for o in self.objects.values()
                    if isinstance(o, dict) and o.get("Type") == "Page"]
        top = self.get(root, "Pages")
        out: list[dict] = []
        self._walk(top, {}, out, 0)
        return out

    def _walk(self, node, inherited: dict, out: list, depth: int) -> None:
        if depth > 64 or node is None:
            return
        node = self.resolve(node)
        if not isinstance(node, dict):
            return
        resources = self.resolve(node.get("Resources", inherited.get("Resources")))
        mediabox = self.resolve(node.get("MediaBox", inherited.get("MediaBox")))
        base = {"Resources": resources, "MediaBox": mediabox}
        kids = self.get(node, "Kids")
        if node.get("Type") == "Pages" or isinstance(kids, list):
            for kid in kids or []:
                self._walk(kid, base, out, depth + 1)
        else:
            node = dict(node)
            node.setdefault("Resources", resources)
            node.setdefault("MediaBox", mediabox)
            out.append(node)

    def page_content(self, page: dict) -> bytes:
        contents = self.get(page, "Contents")
        if contents is None:
            return b""
        if isinstance(contents, Stream):
            return decode_stream(self, contents)
        if isinstance(contents, list):
            chunks = []
            for c in contents:
                c = self.resolve(c)
                if isinstance(c, Stream):
                    chunks.append(decode_stream(self, c))
            return b"\n".join(chunks)
        return b""


# ---------------------------------------------------------------- 流解码

def _png_predictor(data: bytes, columns: int, colors: int, bpc: int) -> bytes:
    bpp = max(1, (colors * bpc + 7) // 8)
    rowlen = (columns * colors * bpc + 7) // 8
    out = bytearray()
    prev = bytearray(rowlen)
    i = 0
    while i < len(data):
        ft = data[i]
        i += 1
        row = bytearray(data[i:i + rowlen])
        i += rowlen
        if len(row) < rowlen:
            row += bytes(rowlen - len(row))
        if ft == 1:
            for j in range(bpp, rowlen):
                row[j] = (row[j] + row[j - bpp]) & 0xFF
        elif ft == 2:
            for j in range(rowlen):
                row[j] = (row[j] + prev[j]) & 0xFF
        elif ft == 3:
            for j in range(rowlen):
                left = row[j - bpp] if j >= bpp else 0
                row[j] = (row[j] + ((left + prev[j]) >> 1)) & 0xFF
        elif ft == 4:
            for j in range(rowlen):
                a = row[j - bpp] if j >= bpp else 0
                b = prev[j]
                c = prev[j - bpp] if j >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[j] = (row[j] + pr) & 0xFF
        out += row
        prev = row
    return bytes(out)


def _ascii85(data: bytes) -> bytes:
    data = re.sub(rb"\s", b"", data)
    if data.startswith(b"<~"):
        data = data[2:]
    if data.endswith(b"~>"):
        data = data[:-2]
    return base64.a85decode(data)


def _packbits(data: bytes) -> bytes:
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        h = data[i]
        i += 1
        if h < 128:
            out += data[i:i + h + 1]
            i += h + 1
        elif h > 128:
            if i < n:
                out += bytes([data[i]]) * (257 - h)
                i += 1
        else:
            break
    return bytes(out)


IMAGE_FILTERS = {"DCTDecode", "JPXDecode", "CCITTFaxDecode", "JBIG2Decode"}


def decode_stream(doc: PDFDoc, stream: Stream) -> bytes:
    raw = stream.raw
    filt = doc.resolve(stream.get("Filter"))
    parms = doc.resolve(stream.get("DecodeParms"))
    if filt is None:
        return raw
    filters = filt if isinstance(filt, list) else [filt]
    plist = parms if isinstance(parms, list) else [parms] * len(filters)
    data = raw
    for f, p in zip(filters, plist):
        f = str(doc.resolve(f))
        p = doc.resolve(p) or {}
        if f in ("FlateDecode", "Fl"):
            try:
                data = zlib.decompress(data)
            except zlib.error:
                try:
                    data = zlib.decompress(data, -15)
                except zlib.error:
                    return b""
            pred = int(doc.resolve(p.get("Predictor", 1)) or 1)
            if pred >= 10:
                data = _png_predictor(
                    data,
                    int(doc.resolve(p.get("Columns", 1)) or 1),
                    int(doc.resolve(p.get("Colors", 1)) or 1),
                    int(doc.resolve(p.get("BitsPerComponent", 8)) or 8),
                )
        elif f in ("ASCIIHexDecode", "AHx"):
            txt = re.sub(rb"\s", b"", data).rstrip(b">")
            if len(txt) % 2:
                txt += b"0"
            data = binascii_unhex(txt)
        elif f in ("ASCII85Decode", "A85"):
            data = _ascii85(data)
        elif f in ("RunLengthDecode", "RL"):
            data = _packbits(data)
        elif f in IMAGE_FILTERS:
            return data
        else:
            return data
    return data


# ---------------------------------------------------------------- 字体

_GLYPH_NAMES = {
    "space": " ", "period": ".", "comma": ",", "hyphen": "-", "minus": "-",
    "plus": "+", "equal": "=", "slash": "/", "colon": ":", "semicolon": ";",
    "parenleft": "(", "parenright": ")", "bracketleft": "[", "bracketright": "]",
    "quotesingle": "'", "quotedbl": '"', "question": "?", "exclam": "!",
    "percent": "%", "ampersand": "&", "asterisk": "*", "at": "@",
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ",
    "epsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π",
    "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ", "chi": "χ",
    "psi": "ψ", "omega": "ω",
}


def _diff_to_unicode(code: int, name: str) -> str:
    if name in _GLYPH_NAMES:
        return _GLYPH_NAMES[name]
    m = re.fullmatch(r"uni([0-9A-Fa-f]{4})", name)
    if m:
        return chr(int(m.group(1), 16))
    m = re.fullmatch(r"u([0-9A-Fa-f]{4,6})", name)
    if m:
        return chr(int(m.group(1), 16))
    if len(name) == 1:
        return name
    return ""


def parse_tounicode(data: bytes) -> dict[int, str]:
    """解析 ToUnicode CMap，返回 码 → 文本。"""
    table: dict[int, str] = {}

    def to_text(b: bytes) -> str:
        if not b:
            return ""
        if len(b) % 2:
            b = b"0" + b
        try:
            s = b.decode("utf-16-be", errors="ignore")
        except Exception:
            return ""
        return s

    for m in re.finditer(rb"beginbfchar(.*?)endbfchar", data, re.S):
        body = m.group(1)
        for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>", body):
            try:
                table[int(src, 16)] = to_text(bytes.fromhex(dst.decode()))
            except ValueError:
                continue

    for m in re.finditer(rb"beginbfrange(.*?)endbfrange", data, re.S):
        body = m.group(1)
        for lo, hi, rest in re.findall(
            rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f]*>|\[[^\]]*\])", body
        ):
            try:
                a, b = int(lo, 16), int(hi, 16)
            except ValueError:
                continue
            if b - a > 65535 or b < a:
                continue
            if rest.startswith(b"["):
                items = re.findall(rb"<([0-9A-Fa-f]*)>", rest)
                for i, item in enumerate(items):
                    table[a + i] = to_text(bytes.fromhex(item.decode()) if item else b"")
            else:
                hexs = rest.strip(b"<>")
                base = bytes.fromhex(hexs.decode()) if hexs else b""
                if not base:
                    continue
                prefix = base[:-2]
                start = int.from_bytes(base[-2:], "big")
                for i in range(b - a + 1):
                    val = (start + i) & 0xFFFF
                    table[a + i] = to_text(prefix + val.to_bytes(2, "big"))
    return table


class Font:
    def __init__(self, doc: PDFDoc, fdict: dict, name: str = ""):
        self.name = name
        self.subtype = str(doc.resolve(fdict.get("Subtype", "")))
        self.is_cid = self.subtype == "Type0"
        self.code_len = 2 if self.is_cid else 1
        self.tounicode: dict[int, str] = {}
        self.widths: dict[int, float] = {}
        self.dw = 1000.0
        self.differences: dict[int, str] = {}

        tu = doc.resolve(fdict.get("ToUnicode"))
        if isinstance(tu, Stream):
            try:
                self.tounicode = parse_tounicode(decode_stream(doc, tu))
            except Exception:
                self.tounicode = {}

        # 没有 ToUnicode 时，从字体程序自己身上找回编码：
        # Type1 → 明文 /Encoding 数组；TrueType 子集 → 字形指纹比对
        self.enc_fallback: dict[int, str] = {}
        if not self.tounicode:
            self._load_fallback(doc, fdict)

        if self.is_cid:
            desc = doc.resolve(fdict.get("DescendantFonts"))
            if isinstance(desc, list) and desc:
                d0 = doc.resolve(desc[0]) or {}
                self.dw = float(doc.resolve(d0.get("DW", 1000)) or 1000)
                w = doc.resolve(d0.get("W"))
                self._parse_cid_widths(doc, w)
            enc = doc.resolve(fdict.get("Encoding"))
            if isinstance(enc, str) and "UCS2" in enc:
                self.code_len = 2
        else:
            self._parse_simple_widths(doc, fdict)
            enc = doc.resolve(fdict.get("Encoding"))
            if isinstance(enc, dict):
                diffs = doc.resolve(enc.get("Differences"))
                if isinstance(diffs, list):
                    code = 0
                    for item in diffs:
                        item = doc.resolve(item)
                        if isinstance(item, int):
                            code = item
                        elif isinstance(item, str):
                            self.differences[code] = item
                            code += 1

    def _load_fallback(self, doc: PDFDoc, fdict: dict) -> None:
        """没有 ToUnicode 时，从字体程序反推 代码 → 字符。"""
        desc = doc.resolve(fdict.get("FontDescriptor"))
        if not isinstance(desc, dict):
            return
        base = str(doc.resolve(fdict.get("BaseFont")) or "")

        ff2 = doc.resolve(desc.get("FontFile2"))
        if isinstance(ff2, Stream):
            try:
                import glyphmatch
                data = decode_stream(doc, ff2)
                self.enc_fallback = glyphmatch.decode_subset_font(data, base)
            except Exception:
                self.enc_fallback = {}
            return

        ff1 = doc.resolve(desc.get("FontFile"))
        if isinstance(ff1, Stream):
            try:
                from fontenc import parse_type1_encoding
                self.enc_fallback = parse_type1_encoding(decode_stream(doc, ff1))
            except Exception:
                self.enc_fallback = {}

    def _parse_cid_widths(self, doc: PDFDoc, w) -> None:
        if not isinstance(w, list):
            return
        i = 0
        while i < len(w):
            first = doc.resolve(w[i])
            if i + 1 >= len(w):
                break
            second = doc.resolve(w[i + 1])
            if isinstance(second, list):
                for j, wv in enumerate(second):
                    self.widths[int(first) + j] = float(doc.resolve(wv) or 0)
                i += 2
            else:
                if i + 2 >= len(w):
                    break
                width = float(doc.resolve(w[i + 2]) or 0)
                for c in range(int(first), int(second) + 1):
                    self.widths[c] = width
                i += 3

    def _parse_simple_widths(self, doc: PDFDoc, fdict: dict) -> None:
        first = doc.resolve(fdict.get("FirstChar"))
        widths = doc.resolve(fdict.get("Widths"))
        if isinstance(first, int) and isinstance(widths, list):
            for i, wv in enumerate(widths):
                try:
                    self.widths[first + i] = float(doc.resolve(wv) or 0)
                except (TypeError, ValueError):
                    continue

    def decode(self, s: bytes) -> str:
        """把字节串按本字体解码成 unicode 文本。"""
        if self.code_len == 2:
            codes = [int.from_bytes(s[i:i + 2], "big") for i in range(0, len(s) - 1, 2)]
            return "".join(self.tounicode.get(c, "") for c in codes)
        out = []
        for c in s:
            if c in self.tounicode:
                out.append(self.tounicode[c])
            elif c in self.enc_fallback:
                out.append(self.enc_fallback[c])
            elif c in self.differences:
                out.append(_diff_to_unicode(c, self.differences[c]))
            elif 32 <= c < 127:
                out.append(chr(c))
            else:
                out.append("")
        return "".join(out)

    def width(self, s: bytes) -> float:
        """文本宽度（千分之一 em 单位）。"""
        if self.code_len == 2:
            codes = [int.from_bytes(s[i:i + 2], "big") for i in range(0, len(s) - 1, 2)]
            total = 0.0
            for c in codes:
                total += self.widths.get(c, self.dw)
            return total
        return sum(self.widths.get(c, 500.0) for c in s)


# ---------------------------------------------------------------- 内容流

def iter_content_ops(data: bytes):
    """产出 (operator, operands) 序列。"""
    lx = Lexer(data, 0)
    operands: list = []
    while True:
        tok = lx.next_token()
        if tok is None:
            break
        kind, val = tok
        if kind == "op":
            if val == "[" or val == "<<":
                lx.push(tok)
                operands.append(parse_object(lx))
                continue
            if val in ("]", ">>"):
                continue
            if val == "BI":                      # 内联图像：跳到 EI
                end = data.find(b"EI", lx.i)
                lx.i = len(data) if end < 0 else end + 2
                operands = []
                continue
            yield val, operands
            operands = []
        elif kind == "num":
            operands.append(val)
        elif kind == "str":
            operands.append(val)
        elif kind == "name":
            operands.append(Name(val))
        elif kind == "bool":
            operands.append(val)
        else:
            lx.push(tok)
            operands.append(parse_object(lx))
    return


def mat_mul(m1: list[float], m2: list[float]) -> list[float]:
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return [
        a1 * a2 + b1 * c2,
        a1 * b2 + b1 * d2,
        c1 * a2 + d1 * c2,
        c1 * b2 + d1 * d2,
        e1 * a2 + f1 * c2 + e2,
        e1 * b2 + f1 * d2 + f2,
    ]


def apply_mat(m: list[float], x: float, y: float) -> tuple[float, float]:
    a, b, c, d, e, f = m
    return a * x + c * y + e, b * x + d * y + f


class Show:
    """一次文本绘制（对应一个 Tj/TJ）。

    width 只算字形本身的宽度；adv 含 TJ 数组里的字距调整。
    排版定位要用 width，否则行尾坐标会被字距拉开而虚高。
    """
    __slots__ = ("x", "y", "text", "size", "font", "adv", "width")

    def __init__(self, x, y, text, size, font, adv, width=None):
        self.x, self.y, self.text, self.size, self.font, self.adv = x, y, text, size, font, adv
        self.width = adv if width is None else width


def extract_page_text(doc: PDFDoc, page: dict) -> tuple[list[Show], list[float]]:
    content = doc.page_content(page)
    resources = doc.get(page, "Resources") or {}
    fonts_raw = doc.get(resources, "Font") or {}
    fonts: dict[str, Font] = {}
    if isinstance(fonts_raw, dict):
        for name, fref in fonts_raw.items():
            fd = doc.resolve(fref)
            if isinstance(fd, dict):
                try:
                    fonts[name] = Font(doc, fd, name)
                except Exception:
                    continue

    mb = doc.get(page, "MediaBox") or [0, 0, 612, 792]
    try:
        mediabox = [float(doc.resolve(v)) for v in mb]
    except (TypeError, ValueError):
        mediabox = [0, 0, 612, 792]

    shows: list[Show] = []
    # 文本状态
    tm = [1.0, 0, 0, 1.0, 0, 0]
    tlm = tm[:]
    ctm = [1.0, 0, 0, 1.0, 0, 0]
    stack: list = []
    font: Font | None = None
    size = 12.0
    tc = tw = 0.0
    tz = 100.0
    tl = 0.0
    ts = 0.0

    for op, args in iter_content_ops(content):
        try:
            if op == "q":
                stack.append((ctm[:], font, size, tc, tw, tz, tl, ts))
            elif op == "Q":
                if stack:
                    ctm, font, size, tc, tw, tz, tl, ts = stack.pop()
            elif op == "cm" and len(args) >= 6:
                ctm = mat_mul([float(a) for a in args[:6]], ctm)
            elif op == "BT":
                tm = [1.0, 0, 0, 1.0, 0, 0]
                tlm = tm[:]
            elif op == "Tf" and len(args) >= 2:
                font = fonts.get(str(args[0]))
                size = float(args[1])
            elif op == "Tc" and args:
                tc = float(args[0])
            elif op == "Tw" and args:
                tw = float(args[0])
            elif op == "Tz" and args:
                tz = float(args[0])
            elif op == "TL" and args:
                tl = float(args[0])
            elif op == "Ts" and args:
                ts = float(args[0])
            elif op == "Tm" and len(args) >= 6:
                tm = [float(a) for a in args[:6]]
                tlm = tm[:]
            elif op in ("Td", "TD") and len(args) >= 2:
                tx, ty = float(args[0]), float(args[1])
                if op == "TD":
                    tl = -ty
                tlm = mat_mul([1, 0, 0, 1, tx, ty], tlm)
                tm = tlm[:]
            elif op == "T*":
                tlm = mat_mul([1, 0, 0, 1, 0, -tl], tlm)
                tm = tlm[:]
            elif op in ("Tj", "TJ", "'", '"'):
                if op == "'" or op == '"':
                    tlm = mat_mul([1, 0, 0, 1, 0, -tl], tlm)
                    tm = tlm[:]
                items = args[-1] if args else b""
                if isinstance(items, bytes):
                    parts = [items]
                elif isinstance(items, list):
                    parts = items
                else:
                    parts = []

                x0, y0 = apply_mat(mat_mul(tm, ctm), 0, 0)
                text_parts: list[str] = []
                adv = 0.0
                width = 0.0
                for part in parts:
                    if isinstance(part, (int, float)):
                        shift = -float(part) / 1000.0 * size * (tz / 100.0)
                        tm = mat_mul([1, 0, 0, 1, shift, 0], tm)
                        adv += shift
                        continue
                    if not isinstance(part, bytes):
                        continue
                    if font is not None:
                        txt = font.decode(part)
                        w = font.width(part) / 1000.0 * size
                    else:
                        try:
                            txt = part.decode("latin-1")
                        except Exception:
                            txt = ""
                        w = len(txt) * size * 0.5
                    nsp = txt.count(" ")
                    dx = (w + tc * len(txt) + tw * nsp) * (tz / 100.0)
                    tm = mat_mul([1, 0, 0, 1, dx, 0], tm)
                    adv += dx
                    width += dx
                    text_parts.append(txt)
                text = "".join(text_parts)
                if text.strip():
                    shows.append(Show(x0, y0, text, size,
                                      font.name if font else "", adv, width))
        except Exception:
            continue

    return shows, mediabox


# ---------------------------------------------------------------- 行装配

_CJK_RANGE = re.compile(r"[\u3000-\u9fff\uff00-\uffef]")


def shows_to_lines(shows: list[Show], page_no: int) -> list[Line]:
    """把文本片段拼成行：合并上下标、按 x 排序、智能补空格。

    实测版面：正文 12pt、行距约 26pt；上标 8pt 且比基线高约 4.3pt。
    因此行内合并容差取 0.5 倍字号即可吃进上下标，又不会串行。
    """
    if not shows:
        return []

    sizes = sorted(s.size for s in shows if s.size > 0)
    body = sizes[len(sizes) // 2] if sizes else 10.0
    tol = max(3.0, body * 0.5)

    ordered = sorted(shows, key=lambda s: (-s.y, s.x))
    rows: list[list[Show]] = []
    cur: list[Show] = []
    ref_y = 0.0
    ref_size = 0.0
    for s in ordered:
        if not cur:
            cur = [s]
            ref_y, ref_size = s.y, s.size
            continue
        if abs(s.y - ref_y) <= tol:
            cur.append(s)
            if s.size > ref_size + 0.01:      # 大字号重新定义基线
                ref_size, ref_y = s.size, s.y
        else:
            rows.append(cur)
            cur = [s]
            ref_y, ref_size = s.y, s.size
    if cur:
        rows.append(cur)

    out: list[Line] = []
    for row in rows:
        row.sort(key=lambda s: s.x)
        base = max(row, key=lambda s: s.size)
        base_size = base.size or body
        baseline = base.y

        parts: list[str] = []
        prev_end = None
        mode = "n"
        big_gaps = 0
        for s in row:
            kind = "n"
            if base_size and s.size < base_size * 0.92:
                if s.y > baseline + base_size * 0.12:
                    kind = "sup"
                elif s.y < baseline - base_size * 0.12:
                    kind = "sub"
            if prev_end is not None:
                gap = s.x - prev_end
                if gap > max(1.2, s.size * 0.22) and kind == mode:
                    parts.append(" ")
                if gap > s.size * 3:
                    big_gaps += 1
            if kind != mode:
                if mode in ("sup", "sub"):
                    parts.append("}")
                if kind == "sup":
                    parts.append("^{")
                elif kind == "sub":
                    parts.append("_{")
                mode = kind
            parts.append(s.text)
            prev_end = s.x + s.width
        if mode in ("sup", "sub"):
            parts.append("}")

        text = _cleanup_text("".join(parts).strip())
        if not text:
            continue
        x0 = min(s.x for s in row)
        x1 = max(s.x + s.width for s in row)
        y = baseline
        h = max(s.size for s in row)
        out.append(Line(
            text=text,
            bbox=(x0, y - h * 0.85, x1, y + h * 0.25),
            size=round(h, 2),
            bold=False,
            page=page_no,
            grid=big_gaps >= 2,
        ))
    return out


_SYM_FIXES = [
    ("≠=", "≠"), ("≤=", "≤"), ("≥=", "≥"), ("≈=", "≈"),
    ("≡=", "≡"), ("∈=", "∈"), ("⊂=", "⊂"),
]


def _cleanup_text(text: str) -> str:
    """修掉字体叠印造成的重复符号，例如「≠=」其实是「≠」。"""
    for bad, good in _SYM_FIXES:
        text = text.replace(bad, good)
    text = re.sub(r"\s{2,}", " ", text)
    return text


# ---------------------------------------------------------------- 对外接口

def extract_pages(path: str | Path) -> list[Page]:
    """提取全部页面的文本行。"""
    doc = PDFDoc(path)
    pages_out: list[Page] = []
    for idx, page in enumerate(doc.pages()):
        shows, mediabox = extract_page_text(doc, page)
        lines = shows_to_lines(shows, idx + 1)
        text_len = sum(len(ln.text) for ln in lines)
        pages_out.append(Page(
            no=idx + 1,
            width=float(mediabox[2] - mediabox[0]) if len(mediabox) >= 4 else 612.0,
            height=float(mediabox[3] - mediabox[1]) if len(mediabox) >= 4 else 792.0,
            lines=lines,
            has_text=text_len >= 20,
            char_count=text_len,
        ))
    return pages_out


def extract_images(path: str | Path, outdir: str | Path) -> list[dict]:
    """抠出内嵌图像（扫描件常用 DCTDecode JPEG）。"""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    doc = PDFDoc(path)
    found: list[dict] = []
    for idx, page in enumerate(doc.pages()):
        resources = doc.get(page, "Resources") or {}
        xobjs = doc.get(resources, "XObject") or {}
        if not isinstance(xobjs, dict):
            continue
        for name, ref in xobjs.items():
            obj = doc.resolve(ref)
            if not isinstance(obj, Stream):
                continue
            if obj.get("Subtype") != "Image":
                continue
            # 过滤掉徽标、装饰线这类小图；扫描页整页图会很大
            try:
                w = int(doc.resolve(obj.get("Width", 0)) or 0)
                h = int(doc.resolve(obj.get("Height", 0)) or 0)
            except (TypeError, ValueError):
                w = h = 0
            if w * h < 20000:
                continue
            raw = obj.raw
            filt = obj.get("Filter")
            filters = filt if isinstance(filt, list) else [filt]
            filters = [str(doc.resolve(f)) for f in filters]
            ext = "bin"
            if "DCTDecode" in filters:
                ext = "jpg"
            elif "JPXDecode" in filters:
                ext = "jp2"
            elif "FlateDecode" in filters:
                ext = "flate"
            out = outdir / f"p{idx + 1:03d}_{name}.{ext}"
            out.write_bytes(raw)
            found.append({
                "page": idx + 1, "name": name, "path": str(out),
                "filters": filters,
                "width": obj.get("Width"), "height": obj.get("Height"),
            })
    return found


def probe(path: str | Path) -> dict:
    """快速体检：页数、是否有字层、是否扫描件。"""
    doc = PDFDoc(path)
    pages = doc.pages()
    info = []
    for idx, page in enumerate(pages):
        shows, _ = extract_page_text(doc, page)
        chars = sum(len(s.text) for s in shows)
        info.append({"page": idx + 1, "chars": chars})
    total = sum(p["chars"] for p in info)
    empty = sum(1 for p in info if p["chars"] < 20)
    return {
        "file": str(path),
        "pages": len(pages),
        "chars": total,
        "empty_pages": empty,
        "scanned": empty >= max(1, int(len(pages) * 0.6)),
        "per_page": info,
    }


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) < 2:
        print("usage: pdfmini.py <file.pdf> [--images OUTDIR]")
        raise SystemExit(1)
    target = sys.argv[1]
    print(json.dumps(probe(target), ensure_ascii=False, indent=2))
    if "--images" in sys.argv:
        outdir = sys.argv[sys.argv.index("--images") + 1]
        for item in extract_images(target, outdir):
            print(item["page"], item["name"], item["filters"])