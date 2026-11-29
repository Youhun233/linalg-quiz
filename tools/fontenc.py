"""字形名 → Unicode 映射。

Type1 字体程序里通常带明文 `/Encoding` 数组：
    dup 106 /bar put
    dup 20 /lessequal put
拿到字形名后，需要再查一张表才能还原成字符。TeX 数学字体
（CMR/CMMI/CMSY/CMEX）用的名字以 Adobe Glyph List 为基础，
另有不少 TeX 专有名字，这里一并收录。
"""
from __future__ import annotations

GLYPH_TO_UNICODE: dict[str, str] = {
    # ---- 标点与基本符号
    "space": " ", "exclam": "!", "quotedbl": '"', "numbersign": "#",
    "dollar": "$", "percent": "%", "ampersand": "&", "quotesingle": "'",
    "parenleft": "(", "parenright": ")", "asterisk": "*", "plus": "+",
    "comma": ",", "hyphen": "-", "period": ".", "slash": "/",
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "colon": ":", "semicolon": ";", "less": "<", "equal": "=",
    "greater": ">", "question": "?", "at": "@", "bracketleft": "[",
    "backslash": "\\", "bracketright": "]", "asciicircum": "^",
    "underscore": "_", "grave": "`", "braceleft": "{", "bar": "|",
    "braceright": "}", "asciitilde": "~",

    # ---- 数学运算符
    "minus": "−", "plusminus": "±", "multiply": "×", "divide": "÷",
    "periodcentered": "·", "negationslash": "≠", "notequal": "≠",
    "lessequal": "≤", "greaterequal": "≥", "equivalence": "≡",
    "congruent": "≅", "similar": "∼", "approxequal": "≈",
    "proportional": "∝", "infinity": "∞", "partialdiff": "∂",
    "nabla": "∇", "summation": "∑", "product": "∏", "integral": "∫",
    "radical": "√", "element": "∈", "notelement": "∉",
    "universal": "∀", "existential": "∃", "emptyset": "∅",
    "intersection": "∩", "union": "∪", "subset": "⊂", "superset": "⊃",
    "propersubset": "⊂", "propersuperset": "⊃",
    "reflexsubset": "⊆", "reflexsuperset": "⊇",
    "lessequal": "≤", "greaterorequal": "≥",
    "arrowright": "→", "arrowleft": "←", "arrowup": "↑",
    "arrowdown": "↓", "arrowboth": "↔", "arrowdblright": "⇒",
    "arrowdblleft": "⇐", "arrowdblboth": "⇔", "mapstochar": "↦",
    "perpendicular": "⊥", "parallel": "∥", "angle": "∠",
    "therefore": "∴", "because": "∵", "dotmath": "⋅",
    "asteriskmath": "∗", "circleplus": "⊕", "circlemultiply": "⊗",
    "logicaland": "∧", "logicalor": "∨", "logicalnot": "¬",
    "prime": "′", "second": "″", "degrees": "°",
    "ellipsis": "…", "periodcentered": "·", "bullet": "•",
    "dagger": "†", "daggerdbl": "‡", "section": "§", "paragraph": "¶",

    # ---- 希腊字母（小写）
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ",
    "epsilon": "ε", "epsilon1": "ϵ", "zeta": "ζ", "eta": "η",
    "theta": "θ", "theta1": "ϑ", "iota": "ι", "kappa": "κ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "omicron": "ο",
    "pi": "π", "pi1": "ϖ", "rho": "ρ", "rho1": "ϱ", "sigma": "σ",
    "sigma1": "ς", "tau": "τ", "upsilon": "υ", "phi": "φ",
    "phi1": "ϕ", "chi": "χ", "psi": "ψ", "omega": "ω",

    # ---- 希腊字母（大写）
    "Alpha": "Α", "Beta": "Β", "Gamma": "Γ", "Delta": "Δ",
    "Epsilon": "Ε", "Zeta": "Ζ", "Eta": "Η", "Theta": "Θ",
    "Iota": "Ι", "Kappa": "Κ", "Lambda": "Λ", "Mu": "Μ",
    "Nu": "Ν", "Xi": "Ξ", "Omicron": "Ο", "Pi": "Π",
    "Rho": "Ρ", "Sigma": "Σ", "Tau": "Τ", "Upsilon": "Υ",
    "Phi": "Φ", "Chi": "Χ", "Psi": "Ψ", "Omega": "Ω",

    # ---- 重音与连字
    "germandbls": "ß", "ae": "æ", "oe": "œ", "oslash": "ø",
    "AE": "Æ", "OE": "Œ", "Oslash": "Ø", "dotlessi": "ı",
    "dotlessj": "ȷ", "ff": "ff", "fi": "fi", "fl": "fl", "ffi": "ffi",
    "ffl": "ffl", "gravecomb": "̀", "acutecomb": "́",
    "tildecomb": "̃", "dieresiscomb": "̈", "caroncomb": "̌",
    "brevecomb": "̆", "macroncomb": "̄", "ringcomb": "̊",
    "cedillacomb": "̧",

    # ---- 括号片段（CMEX 大符号）
    "parenleftbig": "(", "parenrightbig": ")",
    "parenleftBig": "(", "parenrightBig": ")",
    "bracketleftbig": "[", "bracketrightbig": "]",
    "bracketleftBig": "[", "bracketrightBig": "]",
    "braceleftbig": "{", "bracerightbig": "}",
    "braceleftBig": "{", "bracerightBig": "}",
    "parenleftbigg": "(", "parenrightbigg": ")",
    "parenleftBigg": "(", "parenrightBigg": ")",
    "bracketleftbigg": "[", "bracketrightbigg": "]",
    "bracketleftBigg": "[", "bracketrightBigg": "]",
    "braceleftbigg": "{", "bracerightbigg": "}",
    "braceleftBigg": "{", "bracerightBigg": "}",
    "parenleftex": "(", "parenrightex": ")",
    "bracketleftex": "[", "bracketrightex": "]",
    "braceleftex": "{", "bracerightex": "}",
    "parenlefttp": "(", "parenrighttp": ")",
    "parenleftbt": "(", "parenrightbt": ")",
    "bracketlefttp": "[", "bracketrighttp": "]",
    "bracketleftbt": "[", "bracketrightbt": "]",
    "bracelefttp": "{", "bracerighttp": "}",
    "braceleftbt": "{", "bracerightbt": "}",
    "braceleftmid": "{", "bracerightmid": "}",
}

_NAME_PREFIXES = ("uni", "u")


def name_to_char(name: str) -> str:
    """字形名转字符；认不出返回空串。"""
    if not name:
        return ""
    if name in GLYPH_TO_UNICODE:
        return GLYPH_TO_UNICODE[name]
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
    if len(name) == 1:
        return name
    return ""


def parse_type1_encoding(data: bytes) -> dict[int, str]:
    """从 Type1 字体程序的明文段解析 /Encoding 数组。

    dvipdfmx 生成的字体常把用到的字形全列出来：
        dup 106 /bar put
    返回 代码 → 字符。
    """
    import re

    end = data.find(b"eexec")
    clear = data[:end] if end > 0 else data[:20000]
    out: dict[int, str] = {}
    for m in re.finditer(rb"dup\s+(\d+)\s*/([A-Za-z0-9_.]+)\s+put", clear):
        code = int(m.group(1))
        name = m.group(2).decode("latin-1")
        ch = name_to_char(name)
        if ch:
            out[code] = ch
    return out