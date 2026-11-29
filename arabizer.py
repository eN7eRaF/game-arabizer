#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
معرّب الألعاب - Game Arabizer
أداة متعددة المنصات (ويندوز / ماك / لينكس) لتعريب نصوص الألعاب:
  * استخراج النصوص من ملفات المحركات المعروفة
  * ترجمة آلية (Google مجاناً، Claude، أو أي خدمة متوافقة مع OpenAI مثل Ollama / DeepSeek)
  * إصلاح ظهور العربية (ربط الحروف + الاتجاه من اليمين لليسار) للمحركات التي لا تدعمها
  * حماية المتغيرات والوسوم مثل {0} و %s و <color> و \\C[2] و [name]

لا يحتاج أي مكتبات خارجية — Python 3.8+ فقط.
تشغيل الواجهة:   python3 arabizer.py
سطر الأوامر:     python3 arabizer.py run <ملفات/مجلد> -o <مجلد_الإخراج> --provider google --engine unity
"""

import argparse
import csv
import io
import json
import os
import glob
import queue
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

APP_NAME = "معرّب الألعاب - Game Arabizer"
VERSION = "5.42.1"

# =====================================================================
# 1) تشكيل الحروف العربية (Reshaper)
# =====================================================================
# (isolated, final, initial, medial) — حرف بشكلين = يتصل من اليمين فقط
_FORMS = {
    "\u0621": ("\uFE80",),
    "\u0622": ("\uFE81", "\uFE82"), "\u0623": ("\uFE83", "\uFE84"),
    "\u0624": ("\uFE85", "\uFE86"), "\u0625": ("\uFE87", "\uFE88"),
    "\u0626": ("\uFE89", "\uFE8A", "\uFE8B", "\uFE8C"),
    "\u0627": ("\uFE8D", "\uFE8E"),
    "\u0628": ("\uFE8F", "\uFE90", "\uFE91", "\uFE92"),
    "\u0629": ("\uFE93", "\uFE94"),
    "\u062A": ("\uFE95", "\uFE96", "\uFE97", "\uFE98"),
    "\u062B": ("\uFE99", "\uFE9A", "\uFE9B", "\uFE9C"),
    "\u062C": ("\uFE9D", "\uFE9E", "\uFE9F", "\uFEA0"),
    "\u062D": ("\uFEA1", "\uFEA2", "\uFEA3", "\uFEA4"),
    "\u062E": ("\uFEA5", "\uFEA6", "\uFEA7", "\uFEA8"),
    "\u062F": ("\uFEA9", "\uFEAA"), "\u0630": ("\uFEAB", "\uFEAC"),
    "\u0631": ("\uFEAD", "\uFEAE"), "\u0632": ("\uFEAF", "\uFEB0"),
    "\u0633": ("\uFEB1", "\uFEB2", "\uFEB3", "\uFEB4"),
    "\u0634": ("\uFEB5", "\uFEB6", "\uFEB7", "\uFEB8"),
    "\u0635": ("\uFEB9", "\uFEBA", "\uFEBB", "\uFEBC"),
    "\u0636": ("\uFEBD", "\uFEBE", "\uFEBF", "\uFEC0"),
    "\u0637": ("\uFEC1", "\uFEC2", "\uFEC3", "\uFEC4"),
    "\u0638": ("\uFEC5", "\uFEC6", "\uFEC7", "\uFEC8"),
    "\u0639": ("\uFEC9", "\uFECA", "\uFECB", "\uFECC"),
    "\u063A": ("\uFECD", "\uFECE", "\uFECF", "\uFED0"),
    "\u0641": ("\uFED1", "\uFED2", "\uFED3", "\uFED4"),
    "\u0642": ("\uFED5", "\uFED6", "\uFED7", "\uFED8"),
    "\u0643": ("\uFED9", "\uFEDA", "\uFEDB", "\uFEDC"),
    "\u0644": ("\uFEDD", "\uFEDE", "\uFEDF", "\uFEE0"),
    "\u0645": ("\uFEE1", "\uFEE2", "\uFEE3", "\uFEE4"),
    "\u0646": ("\uFEE5", "\uFEE6", "\uFEE7", "\uFEE8"),
    "\u0647": ("\uFEE9", "\uFEEA", "\uFEEB", "\uFEEC"),
    "\u0648": ("\uFEED", "\uFEEE"),
    "\u0649": ("\uFEEF", "\uFEF0"),
    "\u064A": ("\uFEF1", "\uFEF2", "\uFEF3", "\uFEF4"),
    # فارسي / أردو
    "\u067E": ("\uFB56", "\uFB57", "\uFB58", "\uFB59"),
    "\u0686": ("\uFB7A", "\uFB7B", "\uFB7C", "\uFB7D"),
    "\u0698": ("\uFB8A", "\uFB8B"),
    "\u06A9": ("\uFB8E", "\uFB8F", "\uFB90", "\uFB91"),
    "\u06AF": ("\uFB92", "\uFB93", "\uFB94", "\uFB95"),
    "\u06CC": ("\uFBFC", "\uFBFD", "\uFBFE", "\uFBFF"),
}
_LAM_ALEF = {  # (isolated, final)
    "\u0622": ("\uFEF5", "\uFEF6"), "\u0623": ("\uFEF7", "\uFEF8"),
    "\u0625": ("\uFEF9", "\uFEFA"), "\u0627": ("\uFEFB", "\uFEFC"),
}
_TATWEEL = "\u0640"


def _is_harakah(c):
    o = ord(c)
    return 0x064B <= o <= 0x065F or o == 0x0670 or 0x06D6 <= o <= 0x06ED


def _joins_next(c):  # هل يتصل بالحرف الذي بعده
    return c == _TATWEEL or (c in _FORMS and len(_FORMS[c]) == 4)


def _joins_prev(c):  # هل يقبل الاتصال بالحرف الذي قبله
    return c == _TATWEEL or (c in _FORMS and len(_FORMS[c]) >= 2)


def reshape(s, strip_harakat=False):
    """يحوّل الحروف العربية إلى أشكالها المتصلة (Presentation Forms)."""
    out, n, i = [], len(s), 0
    while i < n:
        c = s[i]
        if _is_harakah(c):
            if not strip_harakat:
                out.append(c)
            i += 1
            continue
        if c not in _FORMS:
            out.append(c)
            i += 1
            continue
        j = i - 1
        while j >= 0 and _is_harakah(s[j]):
            j -= 1
        prev = s[j] if j >= 0 else None
        k = i + 1
        while k < n and _is_harakah(s[k]):
            k += 1
        nxt = s[k] if k < n else None
        connect_prev = prev is not None and _joins_next(prev)
        if c == "\u0644" and nxt in _LAM_ALEF:  # لا
            iso, fin = _LAM_ALEF[nxt]
            out.append(fin if connect_prev else iso)
            if not strip_harakat:
                out.extend(s[i + 1:k])
            i = k + 1
            continue
        f = _FORMS[c]
        jp = connect_prev and _joins_prev(c)
        jn = _joins_next(c) and nxt is not None and _joins_prev(nxt)
        if jp and jn:
            out.append(f[3])
        elif jp:
            out.append(f[1])
        elif jn:
            out.append(f[2])
        else:
            out.append(f[0])
        i += 1
    return "".join(out)


# =====================================================================
# 2) حماية الوسوم والمتغيرات
# =====================================================================
TOKEN_RE = re.compile(r"""(
    <<.*?>>                            # QSP: <<$var>>
  |
    \\[A-Za-z]{1,3}\[[^\]\n]*\]        # RPG Maker: \C[2] \N[1] \V[10] \FS[24]
  | \\[{}\\.|!><^$G]                   # RPG Maker: \. \| \! \{ \}
  | \\[nrt]                            # هروب حرفي \n
  | \\[A-Za-z]{2,8}(?![A-Za-z\[])       # رموز إضافات RPG Maker بلا أقواس: \dac \fb \fi
  | <[^<>\n]{1,120}>                   # وسوم HTML / TextMeshPro / Unity rich text
  | \{[^{}\n]{0,80}\}                  # {0} {name} {b} (Ren'Py, C#, Godot)
  | \[/?[A-Za-z_](?:[\w!:\#=\-]|\.(?=\w))*(?:\([^\[\]\n]*\)[\w.!:]*)?\]   # [var] [b] [p.name] [gender('he','she')]
  | [\[\]]                           # أقواس مفردة حول جمل الحوار: [النص] تبقى في مكانها
  | %(?:\d+\$)?[-+ 0\#]*\d*(?:\.\d+)?[sdifuxXeEgGcp@%]   # printf
  | \$\{?[A-Za-z_]\w*\}?               # $var ${var}
  | &[a-zA-Z]+;|&\#\d+;                # كيانات HTML
)""", re.X)

ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


def has_arabic(s):
    return bool(ARABIC_RE.search(s or ""))


def _qsp_subst_spans(text):
    """مقاطع <<...>> كاملة مع ما بداخلها من <<...>> متداخلة (TOKEN_RE وحده يقطعها عند أول >>)."""
    spans, i, n = [], 0, len(text or "")
    while True:
        a = text.find("<<", i)
        if a < 0:
            break
        depth, j = 0, a
        while j < n - 1:
            if text.startswith("<<", j):
                depth += 1
                j += 2
            elif text.startswith(">>", j):
                depth -= 1
                j += 2
                if depth == 0:
                    break
            else:
                j += 1
        if depth != 0:
            break
        spans.append((a, j))
        i = j
    return spans


# وسم HTML بخصائص مهما طال (روابط exec: في QSP، صور، ...): لا يُترجم شيء بداخله
_LONG_TAG_RE = re.compile(r"<[A-Za-z][\w-]*\s[^<>]*?=[^<>]*>")


def protect(text):
    toks = []

    def rep(m):
        toks.append(m.group(0))
        return "⟦%d⟧" % (len(toks) - 1)
    if "<<" in text:
        out, last = [], 0
        for a, b in _qsp_subst_spans(text):
            out.append(text[last:a])
            toks.append(text[a:b])
            out.append("⟦%d⟧" % (len(toks) - 1))
            last = b
        out.append(text[last:])
        text = "".join(out)
    if "=" in text and "<" in text:
        text = _LONG_TAG_RE.sub(rep, text)
    return TOKEN_RE.sub(rep, text), toks


def code_intact(src, tr):
    """هل بقيت أجزاء الكود في الترجمة كما هي؟ (<<...>> وروابط href) — وإلا فالترجمة قد تعطل اللعبة."""
    if not src or not tr or ("<<" not in src and "href=" not in src):
        return True
    for a, b in _qsp_subst_spans(src):
        if tr.count(src[a:b]) < src.count(src[a:b]):
            return False
    for h in re.findall(r"""href\s*=\s*("[^"]*"|'[^']*')""", src):
        if h not in tr:
            return False
    return True


def restore(text, toks):
    found = set()

    def rep(m):
        i = int(m.group(1))
        if i < len(toks):
            found.add(i)
            return toks[i]
        return m.group(0)
    out = text
    for _ in range(4):  # وسم محمي قد يحوي وسماً محمياً آخر (رابط فيه <<...>>)
        new = re.sub(r"⟦\s*(\d+)\s*⟧", rep, out)
        if new == out:
            break
        out = new
    if len(found) != len(toks):
        return None
    return out


# =====================================================================
# 3) الاتجاه (Bidi) — تحويل إلى الترتيب المرئي للمحركات التي لا تدعم RTL
# =====================================================================
_MIRROR = {"(": ")", ")": "(", "[": "]", "]": "[", "{": "}", "}": "{",
           "<": ">", ">": "<", "«": "»", "»": "«"}
_TAG_RE = re.compile(r"^(?:<(/?)([A-Za-z][\w-]*)|\{(/?)([A-Za-z]\w*)|\[(/?)([A-Za-z]\w*))")


def _char_class(c):
    o = ord(c)
    if 0x0660 <= o <= 0x0669 or 0x06F0 <= o <= 0x06F9 or c.isdigit():
        return "N"
    if (0x0590 <= o <= 0x08FF) or (0xFB1D <= o <= 0xFDFF) or (0xFE70 <= o <= 0xFEFF):
        return "R"
    if c.isalpha():
        return "L"
    return "O"  # محايد: مسافات وعلامات ترقيم


def _visual_line(line):
    if not has_arabic(line):
        return line
    # تقسيم إلى قطع: وسوم محمية + أحرف
    pieces = []  # (cls, text, is_token)
    pos = 0
    for m in TOKEN_RE.finditer(line):
        for ch in line[pos:m.start()]:
            pieces.append([_char_class(ch), ch, False])
        pieces.append(["L", m.group(0), True])
        pos = m.end()
    for ch in line[pos:]:
        pieces.append([_char_class(ch), ch, False])
    # الأرقام مع فواصلها (3.5 / 10:30)
    for i in range(1, len(pieces) - 1):
        if pieces[i][0] == "O" and pieces[i][1] in ".,:/" and pieces[i - 1][0] == "N" and pieces[i + 1][0] == "N":
            pieces[i][0] = "N"
    # التشكيل يتبع الحرف الذي قبله
    for i, p in enumerate(pieces):
        if not p[2] and _is_harakah(p[1]):
            p[0] = pieces[i - 1][0] if i > 0 else "R"
    # حلّ المحايدات: بين قطعتين LTR تصبح LTR، وإلا RTL
    n = len(pieces)
    i = 0
    while i < n:
        if pieces[i][0] == "O":
            j = i
            while j < n and pieces[j][0] == "O":
                j += 1
            left = pieces[i - 1][0] if i > 0 else "R"
            right = pieces[j][0] if j < n else "R"
            cls = "L" if left in "LN" and right in "LN" else "R"
            for k in range(i, j):
                pieces[k][0] = cls
            i = j
        else:
            i += 1
    # تجميع في كتل
    blocks = []
    for cls, txt, tok in pieces:
        kind = "R" if cls == "R" else "L"
        if blocks and blocks[-1][0] == kind:
            blocks[-1][1].append((txt, tok))
        else:
            blocks.append([kind, [(txt, tok)]])
    visual = []
    for kind, items in reversed(blocks):
        if kind == "L":
            visual.extend(items)
        else:
            clusters = []
            for txt, tok in items:
                if not tok and _is_harakah(txt) and clusters:
                    clusters[-1][0] += txt
                else:
                    clusters.append([txt, tok])
            for txt, tok in reversed(clusters):
                if not tok and len(txt) == 1:
                    txt = _MIRROR.get(txt, txt)
                visual.append((txt, tok))
    # إصلاح أزواج الوسوم المعكوسة: </b>..<b>  ->  <b>..</b>
    visual = [list(v) for v in visual]
    stack = []
    for idx, (txt, tok) in enumerate(visual):
        if not tok:
            continue
        m = _TAG_RE.match(txt)
        if not m:
            continue
        g = m.groups()
        slash = g[0] if g[1] else (g[2] if g[3] else g[4])
        name = (g[1] or g[3] or g[5] or "").lower()
        if slash:
            stack.append((name, idx))
        else:
            for s in range(len(stack) - 1, -1, -1):
                if stack[s][0] == name:
                    j = stack.pop(s)[1]
                    visual[idx][0], visual[j][0] = visual[j][0], visual[idx][0]
                    break
    return "".join(t for t, _ in visual)


def _visible_len(s):
    return len(TOKEN_RE.sub("", s))


def _wrap(line, width):
    words, lines, cur = line.split(" "), [], ""
    for w in words:
        cand = (cur + " " + w) if cur else w
        if cur and _visible_len(cand) > width:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    lines.append(cur)
    return lines


MODES = {
    "reshape_reverse": "ربط الحروف + عكس الاتجاه (محركات بلا دعم عربي)",
    "reshape": "ربط الحروف فقط (المحرك يدعم الاتجاه)",
    "none": "بدون معالجة (المحرك يدعم العربية كاملة)",
    "reshape_reverse_lro": "ربط + عكس + تثبيت الاتجاه (RPG Maker / محركات المتصفح)",
}
LRO = "\u202D"


DIALOG_WRAP_RE = re.compile(r"^(\s*(?:\[[^\[\]\n]{1,40}\]\s*:\s*)?\[)([^\[\]\n]*)(\]\s*)$")
def _has_words(s):
    """نص فيه كلمات حقيقية خارج الرموز المحمية (يستحق الترجمة)."""
    return bool(re.search(r"[A-Za-z\u00C0-\u024F\u0400-\u04FF\u3040-\u30FF\u4E00-\u9FFF]{2,}", TOKEN_RE.sub(" ", s or "")))


COLOR_RE = re.compile(r"\\[Cc]\[(\d+)\]")


def _visual_colored(line, lead=""):
    """عكس سطر فيه ألوان RPG Maker (\\C[n]) مع إبقاء كل لون على كلماته بعد العكس."""
    m0 = None
    for m0 in COLOR_RE.finditer(lead or ""):
        pass
    base = m0.group(1) if m0 else None  # اللون الموروث في أول السطر
    segs, cur, pos = [], base, 0
    for m in COLOR_RE.finditer(line):
        segs.append((cur, line[pos:m.start()]))
        cur, pos = m.group(1), m.end()
    segs.append((cur, line[pos:]))
    final = cur
    out, shown = [], base
    for color, txt in reversed(segs):
        if not txt:
            continue
        want = color if color is not None else (base or "0")
        if want != shown:
            out.append("\\C[%s]" % want)
            shown = want
        out.append(_visual_line(txt))
    if final is not None and final != shown:
        out.append("\\C[%s]" % final)  # نعيد اللون الذي يتوقعه ما بعد السطر
    return "".join(out)


def arabize(text, mode="reshape_reverse", wrap=0, strip_harakat=False):
    """يجهّز النص العربي ليظهر صحيحاً داخل اللعبة."""
    if not text or mode == "none" or not has_arabic(text):
        return text
    # \n الحرفية فاصل أسطر في بعض الألعاب، لكنها في RPG Maker رمز (\n<الاسم> صندوق الاسم، \n[1] اسم الممثل)
    lit_nl = re.search(r"\\n(?![<\[])", text)
    sep_default = "\\n" if (lit_nl and "\n" not in text) else "\n"
    parts = re.split(r"(\r\n|\n|\\n(?![<\[]))", text)
    out = []
    for idx, part in enumerate(parts):
        if idx % 2:
            out.append(part)
            continue
        lines = _wrap(part, wrap) if wrap and wrap > 0 else [part]
        done = []
        for ln in lines:
            mw = DIALOG_WRAP_RE.match(ln)
            if mw and has_arabic(mw.group(2)):
                # صيغة حوار بعض الألعاب: [المتحدث]: [النص] — نعالج النص فقط ونبقي الإطار كما هو
                done.append(mw.group(1) + arabize(mw.group(2), mode, 0, strip_harakat) + mw.group(3))
                continue
            lead = ""
            if mode in ("reshape_reverse", "reshape_reverse_lro"):
                # رموز التنسيق في أول السطر (الخط، الحجم، المحاذاة) تبقى في أوله لتُطبَّق على النص بعدها
                while True:
                    m0 = TOKEN_RE.match(ln)
                    if not m0 or m0.start() != 0:
                        break
                    lead += m0.group(0)
                    ln = ln[m0.end():]
                    sp = len(ln) - len(ln.lstrip(" "))
                    lead, ln = lead + ln[:sp], ln[sp:]
            # التشكيل لكل جزء بين الوسوم
            pos, buf = 0, []
            for m in TOKEN_RE.finditer(ln):
                buf.append(reshape(ln[pos:m.start()], strip_harakat))
                buf.append(m.group(0))
                pos = m.end()
            buf.append(reshape(ln[pos:], strip_harakat))
            shaped = "".join(buf)
            if mode in ("reshape_reverse", "reshape_reverse_lro"):
                v = _visual_colored(shaped, lead) if COLOR_RE.search(shaped) else _visual_line(shaped)
                if mode == "reshape_reverse_lro" and has_arabic(v):
                    # يمنع المتصفح من إعادة عكس النص (RPG Maker يرسم عبر Chromium)
                    v = LRO + TOKEN_RE.sub(lambda m: m.group(0) + LRO, v)
                done.append(lead + v)
            else:
                done.append(shaped)
        out.append(sep_default.join(done))
    return "".join(out)


# =====================================================================
# 4) فلترة النصوص القابلة للترجمة
# =====================================================================
def looks_translatable(s):
    if not isinstance(s, str):
        return False
    t = s.strip()
    if len(t) < 1 or not any(c.isalpha() for c in t):
        return False
    if has_arabic(t):
        return False
    if re.match(r"^(https?://|www\.)", t) or re.match(r"^#[0-9a-fA-F]{3,8}$", t) or re.match(r"^[0-9a-fA-F]{6,8}$", t):
        return False
    if " " not in t:
        if re.search(r"[\\/]", t) or re.search(r"\.(png|jpe?g|ogg|wav|mp3|m4a|webm|mp4|json|txt|ttf|otf|asset|prefab|tres|tscn|rpy|js|css)$", t, re.I):
            return False
        if "_" in t or re.match(r"^[a-z]+[A-Z]\w*$", t):  # some_id / camelCase
            return False
        if re.search(r"\.[A-Za-z0-9]{1,6}$", t) and not t.endswith(".."):  # اسم ملف: x.moc3 / a.b
            return False
        if re.search(r"\d", t) and re.search(r"[A-Za-z]", t) and not re.search(r"[a-z]{3}", t):  # رموز مثل A12
            return False
    if not TOKEN_RE.sub("", t).strip():
        return False
    return True


# =====================================================================
# 5) معالجات صيغ الملفات
# =====================================================================
def _read_text(path):
    with open(path, "rb") as f:
        raw = f.read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            txt = raw.decode(enc)
            if enc == "utf-16" and not raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
                continue
            return txt, bom
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace"), bom


def _write_text(path, text, bom=False):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        f.write(text)


class Handler:
    name = "base"
    out_ext = None

    def extract(self, path):  # -> list[(id, text)]
        raise NotImplementedError

    def write(self, path, out_path, tr):  # tr: id -> final text
        raise NotImplementedError


# ---------- JSON عام ----------
class JsonHandler(Handler):
    name = "JSON"

    def _walk(self, node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                if isinstance(v, str):
                    if self.want(node, k, v, path):
                        yield path + [k], v
                else:
                    yield from self._walk(v, path + [k])
        elif isinstance(node, list):
            for i, v in enumerate(node):
                if isinstance(v, str):
                    if self.want(node, i, v, path):
                        yield path + [i], v
                else:
                    yield from self._walk(v, path + [i])

    def want(self, parent, key, value, path):
        if isinstance(key, str) and re.search(r"(^|_)(id|key|path|file|image|icon|sprite|sound|audio|font|url|guid|type)s?$", key, re.I):
            return False
        return looks_translatable(value)

    def _load(self, path):
        txt, bom = _read_text(path)
        return json.loads(txt), txt, bom

    def extract(self, path):
        data, _, _ = self._load(path)
        return [(json.dumps(p, ensure_ascii=False), v) for p, v in self._walk(data, [])]

    def write(self, path, out_path, tr):
        data, txt, bom = self._load(path)
        for p, _ in list(self._walk(data, [])):
            pid = json.dumps(p, ensure_ascii=False)
            if pid in tr:
                node = data
                for k in p[:-1]:
                    node = node[k]
                node[p[-1]] = tr[pid]
        compact = "\n" not in txt.strip()
        out = json.dumps(data, ensure_ascii=False, indent=None if compact else 2,
                         separators=(",", ":") if compact else None)
        _write_text(out_path, out, bom)


# ---------- RPG Maker MV / MZ ----------
RPGM_FILES = re.compile(r"^(Actors|Armors|Classes|CommonEvents|Enemies|Items|Map\d{3}|MapInfos|Skills|States|System|Troops|Weapons)\.json$", re.I)
RPGM_KEYS = {"name", "nickname", "profile", "description", "note_text", "message1", "message2",
             "message3", "message4", "displayName", "gameTitle", "currencyUnit"}
RPGM_SYS_LISTS = {"elements", "skillTypes", "weaponTypes", "armorTypes", "equipTypes"}


_RPGM_ASSETS = {}


def _rpgm_asset_names(data_file):
    """أسماء ملفات الصور والأصوات في اللعبة (بدون الامتداد). بعض الإضافات تبني اسم الصورة من نص القائمة
    (img/menus/main/commands/Items.png)، فترجمة هذا النص تجعل الصورة مفقودة وتتوقف اللعبة."""
    p = os.path.abspath(data_file)
    sep = re.escape(os.sep)
    p = re.sub(sep + re.escape(BACKUP_DIR) + r"[^" + sep + "]*" + sep, lambda m: os.sep, p, count=1)  # النسخة الاحتياطية ← مكانها في اللعبة
    base = os.path.dirname(os.path.dirname(p))
    if base in _RPGM_ASSETS:
        return _RPGM_ASSETS[base]
    names = set()
    for sub in ("img", "audio", "movies"):
        for r, _, fs in os.walk(os.path.join(base, sub)):
            for f in fs:
                n = f
                for _ in range(2):
                    n = os.path.splitext(n)[0] if "." in n else n
                names.add(n.strip().lower())
    _RPGM_ASSETS[base] = names
    return names


class RpgMakerHandler(JsonHandler):
    name = "RPG Maker MV/MZ"

    def extract(self, path):
        assets = _rpgm_asset_names(path)
        return [(p, v) for p, v in JsonHandler.extract(self, path) if v.strip().lower() not in assets]

    def write(self, path, out_path, tr):
        assets = _rpgm_asset_names(path)
        data, _, _ = self._load(path)
        keep = {json.dumps(p, ensure_ascii=False) for p, v in self._walk(data, []) if v.strip().lower() in assets}
        JsonHandler.write(self, path, out_path, {k: v for k, v in tr.items() if k not in keep})


    def _walk(self, node, path, in_terms=False):
        if isinstance(node, dict):
            if "code" in node and isinstance(node.get("parameters"), list):
                code, prm = node["code"], node["parameters"]
                idxs = []
                if code in (401, 405) and prm:
                    idxs = [0]
                elif code == 101 and len(prm) > 4:
                    idxs = [4]
                elif code in (320, 324, 325, 402) and len(prm) > 1:
                    idxs = [1]
                elif code == 102 and prm and isinstance(prm[0], list):
                    for i, ch in enumerate(prm[0]):
                        if isinstance(ch, str) and ch.strip():
                            yield path + ["parameters", 0, i], ch
                for i in idxs:
                    if isinstance(prm[i], str) and prm[i].strip():
                        yield path + ["parameters", i], prm[i]
                return
            audio = any(k in node for k in ("pan", "pitch", "volume"))
            for k, v in node.items():
                if isinstance(v, str):
                    if (in_terms or (k in RPGM_KEYS and not audio)) and v.strip() and not has_arabic(v):
                        yield path + [k], v
                elif k in RPGM_SYS_LISTS and isinstance(v, list):
                    for i, s in enumerate(v):
                        if isinstance(s, str) and s.strip():
                            yield path + [k, i], s
                else:
                    yield from self._walk(v, path + [k], in_terms or k == "terms")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                if isinstance(v, str):
                    if in_terms and v.strip():
                        yield path + [i], v
                else:
                    yield from self._walk(v, path + [i], in_terms)


# ---------- CSV (Godot / I2 Localization / Unity Localization) ----------
class CsvHandler(Handler):
    name = "CSV"

    def _read(self, path):
        txt, bom = _read_text(path)
        sample = txt[:4096]
        delim = "\t" if path.lower().endswith(".tsv") else ","
        try:
            delim = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
        except csv.Error:
            pass
        rows = list(csv.reader(io.StringIO(txt), delimiter=delim))
        return rows, delim, bom

    @staticmethod
    def _cols(header):
        low = [h.strip().lower() for h in header]
        src = None
        for i, h in enumerate(low):
            if h in ("en", "en_us", "en-us", "english", "source", "text", "original") or h.startswith("english") or h.startswith("en ") or h.startswith("en(") or h.endswith("(en)") or h.endswith("[en]"):
                src = i
                break
        if src is None:
            src = 1 if len(header) > 1 and low[0] in ("keys", "key", "id", "name", "term") else 0
        tgt = None
        for i, h in enumerate(low):
            if h in ("ar", "ar_sa", "arabic", "ar-sa") or h.startswith("arabic") or h.endswith("(ar)") or h.endswith("[ar]"):
                tgt = i
        sh = header[src].strip()
        if "[" in sh:
            new = "Arabic [ar]"
        elif "(" in sh:
            new = "Arabic (ar)"
        elif sh.lower().startswith("english"):
            new = "Arabic"
        else:
            new = "ar"
        return src, tgt, new

    def extract(self, path):
        rows, _, _ = self._read(path)
        if len(rows) < 2:
            return []
        src, _, _ = self._cols(rows[0])
        return [(str(r), row[src]) for r, row in enumerate(rows) if r > 0 and len(row) > src and looks_translatable(row[src])]

    def write(self, path, out_path, tr):
        rows, delim, bom = self._read(path)
        if not rows:
            return
        src, tgt, newname = self._cols(rows[0])
        if tgt is None:
            rows[0].append(newname)
            tgt = len(rows[0]) - 1
        for r in range(1, len(rows)):
            row = rows[r]
            while len(row) <= tgt:
                row.append("")
            if str(r) in tr:
                row[tgt] = tr[str(r)]
            elif not row[tgt] and len(row) > src:
                row[tgt] = row[src]
        buf = io.StringIO()
        csv.writer(buf, delimiter=delim, lineterminator="\n").writerows(rows)
        _write_text(out_path, buf.getvalue(), bom)


# ---------- PO / POT (Unreal / Godot / gettext) ----------
def _po_unq(s):
    s = s.strip()
    if s.startswith('"') and s.endswith('"'):
        s = s[1:-1]
    return re.sub(r'\\(["\\ntr])', lambda m: {"n": "\n", "t": "\t", "r": "\r"}.get(m.group(1), m.group(1)), s)


def _po_q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n") + '"'


class PoHandler(Handler):
    name = "PO (Unreal/Godot/gettext)"
    out_ext = ".po"

    def _parse(self, path):
        txt, bom = _read_text(path)
        entries, cur = [], {"c": [], "f": []}

        def push():
            nonlocal cur
            if cur["c"] or cur["f"]:
                entries.append(cur)
            cur = {"c": [], "f": []}
        for line in txt.splitlines():
            s = line.strip()
            if not s:
                push()
                continue
            if s.startswith("#"):
                if cur["f"]:
                    push()
                cur["c"].append(line)
                continue
            if s.startswith('"') and cur["f"]:
                cur["f"][-1][1] += _po_unq(s)
                continue
            m = re.match(r'^(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)\s+(".*")\s*$', s)
            if m:
                key = m.group(1)
                if key in ("msgctxt", "msgid") and any(k.startswith("msgstr") for k, _ in cur["f"]):
                    push()
                cur["f"].append([key, _po_unq(m.group(2))])
        push()
        return entries, bom

    def extract(self, path):
        entries, _ = self._parse(path)
        out = []
        for i, e in enumerate(entries):
            f = dict((k, v) for k, v in e["f"])
            if f.get("msgid"):
                out.append((str(i), f["msgid"]))
                if f.get("msgid_plural"):
                    out.append((str(i) + "p", f["msgid_plural"]))
        return out

    def write(self, path, out_path, tr):
        entries, bom = self._parse(path)
        lines = []
        for i, e in enumerate(entries):
            f = dict((k, v) for k, v in e["f"])
            if f.get("msgid") == "" and "msgstr" in f:  # الترويسة
                hdr = f["msgstr"]
                hdr = re.sub(r"Language: [^\n]*\n", "Language: ar\n", hdr) if "Language:" in hdr else hdr + "Language: ar\n"
                e["f"] = [[k, hdr if k == "msgstr" else v] for k, v in e["f"]]
            for fld in e["f"]:
                k = fld[0]
                if k == "msgstr" or k == "msgstr[0]":
                    if str(i) in tr:
                        fld[1] = tr[str(i)]
                elif k.startswith("msgstr["):
                    t = tr.get(str(i) + "p", tr.get(str(i)))
                    if t is not None:
                        fld[1] = t
            lines.extend(e["c"])
            for k, v in e["f"]:
                if "\n" in v[:-1]:
                    lines.append(k + ' ""')
                    for chunk in re.findall(r"[^\n]*\n|[^\n]+$", v):
                        lines.append(_po_q(chunk))
                else:
                    lines.append(k + " " + _po_q(v))
            lines.append("")
        _write_text(out_path, "\n".join(lines), bom)


# ---------- key=value (XUnity.AutoTranslator / ini / properties) ----------
_KV_SPLIT = re.compile(r"(?<!\\)=")


class KvHandler(Handler):
    name = "key=value (XUnity / INI)"

    @staticmethod
    def _split(line):
        s = line.strip()
        if not s or s.startswith(("//", "#", ";")) or (s.startswith("[") and s.endswith("]")):
            return None
        m = _KV_SPLIT.search(line)
        if not m:
            return None
        return line[:m.start()], line[m.end():]

    @staticmethod
    def _source(k, v):
        if v.strip() == "" or v == k:
            return k.replace("\\=", "="), "key"
        return v, "val"

    def extract(self, path):
        txt, _ = _read_text(path)
        out = []
        for i, line in enumerate(txt.splitlines()):
            kv = self._split(line)
            if kv:
                src, _ = self._source(*kv)
                if looks_translatable(src):
                    out.append((str(i), src))
        return out

    def write(self, path, out_path, tr):
        txt, bom = _read_text(path)
        nl = "\r\n" if "\r\n" in txt else "\n"
        lines = txt.splitlines()
        for i, line in enumerate(lines):
            if str(i) in tr:
                k, v = self._split(line)
                lines[i] = k + "=" + tr[str(i)].replace("\r\n", "\\n").replace("\n", "\\n")
        _write_text(out_path, nl.join(lines) + nl, bom)


class TxtLinesHandler(Handler):
    name = "نص سطري"

    def extract(self, path):
        txt, _ = _read_text(path)
        return [(str(i), l) for i, l in enumerate(txt.splitlines()) if looks_translatable(l)]

    def write(self, path, out_path, tr):
        txt, bom = _read_text(path)
        nl = "\r\n" if "\r\n" in txt else "\n"
        lines = txt.splitlines()
        for i in range(len(lines)):
            if str(i) in tr:
                lines[i] = tr[str(i)].replace("\n", " ")
        _write_text(out_path, nl.join(lines) + nl, bom)


# ---------- XML / RESX / Android strings ----------
class XmlHandler(Handler):
    name = "XML / RESX"

    def _parse(self, path):
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        tree = ET.parse(path, parser=parser)
        return tree

    def _iter(self, tree):
        parents = {c: p for p in tree.iter() for c in p}
        idx = 0
        for el in tree.iter():
            if not isinstance(el.tag, str) or len(el):
                continue
            p = parents.get(el)
            if el.get("translatable") == "false" or (p is not None and p.tag in ("resheader", "metadata")):
                continue
            if el.text and looks_translatable(el.text):
                yield str(idx), el
            idx += 1

    def extract(self, path):
        return [(i, el.text) for i, el in self._iter(self._parse(path))]

    def write(self, path, out_path, tr):
        tree = self._parse(path)
        for i, el in list(self._iter(tree)):
            if i in tr:
                el.text = tr[i]
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        tree.write(out_path, encoding="utf-8", xml_declaration=True)


# ---------- Ren'Py ----------
RENPY_SKIP = {"define", "default", "image", "show", "scene", "play", "stop", "queue", "python", "init",
              "jump", "call", "label", "style", "screen", "transform", "at", "if", "elif", "while",
              "return", "voice", "window", "hide", "with", "old", "$", "translate", "font", "pause",
              "renpy", "config", "use", "add", "key", "action", "textbutton", "imagebutton", "text",
              "bar", "vbox", "hbox", "frame", "grid", "fixed", "style_prefix", "nvl", "camera"}
RENPY_LINE = re.compile(r'^(\s*)((?:[A-Za-z_][\w.]*\s+)*?)"((?:[^"\\]|\\.)*)"(\s*(?:\([^)]*\))?\s*(?:with\s+\w+)?\s*:?\s*(?:#.*)?)$')


class RenPyHandler(Handler):
    name = "Ren'Py"

    def _scan(self, path):
        txt, bom = _read_text(path)
        lines = txt.splitlines()
        tl_mode = any(re.match(r"^translate\s+\w+\s+\w+\s*:", l) for l in lines)
        items = []  # (line_idx, source)
        last_comment = last_old = None
        for i, line in enumerate(lines):
            s = line.strip()
            if tl_mode:
                if s.startswith("# ") and '"' in s:
                    m = RENPY_LINE.match("    " + s[2:])
                    last_comment = m.group(3) if m else None
                    continue
                if s.startswith("old "):
                    m = re.match(r'old\s+"((?:[^"\\]|\\.)*)"', s)
                    last_old = m.group(1) if m else None
                    continue
                if s.startswith("new ") and last_old is not None:
                    items.append((i, last_old))
                    last_old = None
                    continue
                m = RENPY_LINE.match(line)
                if m and last_comment is not None and not s.startswith("#"):
                    items.append((i, last_comment))
                    last_comment = None
            else:
                if s.startswith("#") or '"""' in s:
                    continue
                m = RENPY_LINE.match(line)
                if not m:
                    continue
                words = m.group(2).split()
                if words and words[0] in RENPY_SKIP:
                    continue
                if looks_translatable(m.group(3)) or (m.group(3).strip() and " " in m.group(3)):
                    items.append((i, m.group(3)))
        return lines, items, bom, txt

    def extract(self, path):
        _, items, _, _ = self._scan(path)
        return [(str(i), s) for i, s in items if s.strip()]

    def write(self, path, out_path, tr):
        lines, items, bom, txt = self._scan(path)
        for i, _ in items:
            if str(i) not in tr:
                continue
            new = re.sub(r'(?<!\\)"', '\\"', tr[str(i)].replace("\n", "\\n"))
            line = lines[i]
            if line.strip().startswith("new "):
                lines[i] = re.sub(r'"((?:[^"\\]|\\.)*)"', lambda _m: '"' + new + '"', line, count=1)
            else:
                m = RENPY_LINE.match(line)
                lines[i] = m.group(1) + m.group(2) + '"' + new + '"' + m.group(4)
        nl = "\r\n" if "\r\n" in txt else "\n"
        _write_text(out_path, nl.join(lines) + nl, bom)


# ---------- QSP (Quest Soft Player) ----------
_QSP_SHIFT = 5
_QSP_OUT = re.compile(r"^(\*?pl|\*?p|\*?nl|msg|act|\$?input)\b", re.I)


def _qsp_decode(s):
    return "".join(chr((ord(c) + _QSP_SHIFT) & 0xFFFF) if ord(c) != (0x10000 - _QSP_SHIFT) else chr(_QSP_SHIFT) for c in s)


def _qsp_encode(s):
    return "".join(chr((0x10000 - _QSP_SHIFT)) if ord(c) == _QSP_SHIFT else chr((ord(c) - _QSP_SHIFT) & 0xFFFF) for c in s)


def qsp_read(path):
    """يقرأ ملف لعبة QSP (الصيغة الجديدة). يعيد dict فيه المواقع بنصوصها المفكوكة."""
    raw = open(path, "rb").read()
    ucs = len(raw) >= 2 and raw[1] == 0
    text = raw.decode("utf-16-le", "surrogatepass") if ucs else raw.decode("cp1251", "replace")
    lines = text.split("\r\n")
    if lines[0] != "QSPGAME":
        raise ValueError("صيغة QSP القديمة غير مدعومة (احفظ اللعبة بمحرر QSP حديث)")
    g = {"ucs": ucs, "version": lines[1], "password": lines[2], "locs": [], "tail": []}
    n = int(_qsp_decode(lines[3]))
    i = 4
    for _ in range(n):
        loc = {"name": _qsp_decode(lines[i]), "desc": _qsp_decode(lines[i + 1]), "code": _qsp_decode(lines[i + 2]),
               "acts": []}
        na = int(_qsp_decode(lines[i + 3]))
        i += 4
        for _ in range(na):
            loc["acts"].append({"image": _qsp_decode(lines[i]), "name": _qsp_decode(lines[i + 1]),
                                "code": _qsp_decode(lines[i + 2])})
            i += 3
        g["locs"].append(loc)
    g["tail"] = lines[i:]
    return g


def qsp_write(g, path):
    out = ["QSPGAME", g["version"], g["password"], _qsp_encode(str(len(g["locs"])))]
    for loc in g["locs"]:
        out += [_qsp_encode(loc["name"]), _qsp_encode(loc["desc"]), _qsp_encode(loc["code"]),
                _qsp_encode(str(len(loc["acts"])))]
        for a in loc["acts"]:
            out += [_qsp_encode(a["image"]), _qsp_encode(a["name"]), _qsp_encode(a["code"])]
    text = "\r\n".join(out + g["tail"])
    data = text.encode("utf-16-le", "surrogatepass") if g["ucs"] else text.encode("cp1251", "replace")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    open(path, "wb").write(data)


_QSP57_BOOL_FN = re.compile(r"(?i)(?<![\w$#%])(strcomp|isnum|isplay)\s*\(")


def qsp57_compat_code(code):
    """ألعاب QSP 5.7 (Quest Navigator) تعتبر «الصح» = -1، والمحرك الحالي (5.8) يعيده 1.
    نجعل دوال الصح/الخطأ تعيد -1 كما في 5.7 (بإشارة سالب أمامها)، خارج النصوص فقط."""
    if not code or not _QSP57_BOOL_FN.search(code):
        return code
    lits, i, n = [], 0, len(code)
    while i < n:  # كل النصوص بين علامات التنصيص (العلامة المكررة داخلها تعني علامة حرفية)
        c = code[i]
        if c in "'\"":
            j = i + 1
            while j < n:
                if code[j] == c:
                    if j + 1 < n and code[j + 1] == c:
                        j += 2
                        continue
                    break
                j += 1
            lits.append((i, min(j + 1, n)))
            i = j + 1
        elif c == "!" and (i + 1 < n and code[i + 1] == "!"):  # تعليق حتى نهاية السطر
            e = code.find("\n", i)
            i = n if e < 0 else e
        else:
            i += 1
    out, last = [], 0

    def fix(seg):
        def rep(m):
            before = seg[:m.start()].rstrip()
            if before.endswith("-"):
                return m.group(0)  # عليها سالب أصلاً
            return "-" + m.group(0)
        return _QSP57_BOOL_FN.sub(rep, seg)
    for a, b in lits:
        out.append(fix(code[last:a]))
        out.append(code[a:b])
        last = b
    out.append(fix(code[last:]))
    return "".join(out)


_QSP_COMPOUND = re.compile(r"(\$[A-Za-z_\u0400-\u04FF][\w\u0400-\u04FF.]*(?:\[[^\]\r\n]*\])?)\s*([-*/])=(?!=)")


def qsp57_compound_code(code):
    """في المحرك الحالي (5.8) «‎$x -= 10» و«*=» و«/=» على متغير نصي يحوّل قيمته لسالب أو صفر
    (مثلاً طاقة الشخصية 180 تصير ‎-10 فتبقى «متعبة» دائماً)، بينما ‎5.7 كان يحسبها رقماً.
    نكتبها بالصيغة الطويلة التي تعمل في الاثنين: ‎$x = $x - (10)"""
    if not code or not re.search(r"[-*/]=", code):
        return code
    n = len(code)
    in_str = bytearray(n)
    i = 0
    while i < n:
        c = code[i]
        if c in "'\"":
            j = i + 1
            while j < n:
                if code[j] == c:
                    if j + 1 < n and code[j + 1] == c:
                        j += 2
                        continue
                    break
                j += 1
            for k in range(i, min(j + 1, n)):
                in_str[k] = 1
            i = j + 1
        elif c == "!" and i + 1 < n and code[i + 1] == "!":
            e = code.find("\n", i)
            e = n if e < 0 else e
            for k in range(i, e):
                in_str[k] = 1
            i = e
        else:
            i += 1
    edits = []
    for m in _QSP_COMPOUND.finditer(code):
        if in_str[m.start()] or in_str[m.end() - 1]:
            continue
        j, depth = m.end(), 0  # نهاية التعبير: «&» أو نهاية السطر خارج الأقواس والنصوص
        while j < n:
            ch = code[j]
            if not in_str[j]:
                if ch in "([":
                    depth += 1
                elif ch in ")]":
                    if depth == 0:
                        break
                    depth -= 1
                elif ch in "&\r\n" and depth == 0:
                    break
            j += 1
        expr = code[m.end():j].strip()
        if not expr:
            continue
        var, op = m.group(1), m.group(2)
        tail = code[m.end():j]
        trail = tail[len(tail.rstrip()):]
        edits.append((m.start(), j, "%s = %s %s (%s)%s" % (var, var, op, expr, trail)))
    for a, b, t in reversed(edits):
        code = code[:a] + t + code[b:]
    return code


QSP57_COMPAT_VER = "3"


_QSP_BUILTIN = {"args", "result", "usercom", "counter", "ongload", "ongsave", "onnewloc", "onactsel", "onobjsel",
                "onobjadd", "onobjdel", "curloc", "maintxt", "stattxt", "nosave", "disablescroll", "disablesubex",
                "debug", "fsize", "fname", "bcolor", "fcolor", "lcolor", "backimage", "usehtml", "selobj", "selact",
                "qspver", "user_text", "curacts", "lastobj", "rand", "rnd", "func", "input", "iif", "mid", "len", "instr",
                "replace", "str", "val", "trim", "ucase", "lcase", "max", "min", "arrsize", "arrpos", "arrcomp",
                "countobj", "getobj", "isnum", "isplay", "msecscount", "strcomp", "strfind", "strpos", "desc"}
_QSP_NAME = r"[^\W\d][\w.#]*"


def qsp57_split_vars(g):
    """في QSP 5.7 المتغير الرقمي (day) والنصي ($day) منفصلان، وفي 5.8 هما متغير واحد: تعيين $day يمسح day.
    (مثلاً اليوم يبقى «الاثنين» للأبد). نعيد تسمية النسخة النصية للأسماء المتعارضة فيعودان منفصلين."""
    codes = []
    for loc in g["locs"]:
        codes.append(loc["code"])
        codes += [a["code"] for a in loc["acts"]]
    allc = "\n".join(codes)
    # متغيرات بسيطة فقط (ليست مصفوفات): المصفوفات تحمل حالة اللعبة كلها وتغيير اسمها يضيّع الحفظات القديمة
    strs, arrs = set(), set()
    for m in re.finditer(r"\$(" + _QSP_NAME + r")(?![\w\u0400-\u04ff.#<])(\s*\[)?", allc):
        (arrs if m.group(2) else strs).add(m.group(1).lower())
    strs -= arrs
    # الاستخدام الرقمي يُبحث عنه في الكود خارج النصوص (حتى لا يُحسب class="..." في HTML)
    blank = []
    for c in codes:
        out, last = [], 0
        for a, b, _, _, _ in _qsp_literals(c):
            out.append(c[last:a])
            out.append("''")
            last = b
        out.append(c[last:])
        blank.append("".join(out))
    nums = set()
    for m in re.finditer(r"(?<![\w$.#\u0400-\u04ff'\"])(" + _QSP_NAME + r")\s*(?:[-+*/]?=|[<>!])", "\n".join(blank)):
        nm = m.group(1).lower()
        if nm in strs:
            nums.add(nm)
    bad = {"if", "elseif", "else", "and", "or", "no", "mod", "set", "let", "local", "end", "act", "loop", "while",
           "step", "to", "for"}
    conf = sorted(nums - _QSP_BUILTIN - bad, key=len, reverse=True)
    if not conf:
        return 0
    rx = re.compile(r"\$(" + "|".join(re.escape(c) for c in conf) + r")(?![\w\u0400-\u04ff.#])", re.I)
    sub = lambda t: rx.sub(lambda m: "$" + m.group(1) + "__s", t) if t else t  # noqa: E731
    for loc in g["locs"]:
        loc["code"] = sub(loc["code"])
        loc["desc"] = sub(loc["desc"])
        for a in loc["acts"]:
            a["code"] = sub(a["code"])
            a["name"] = sub(a["name"])
    return len(conf)


def qsp57_compat_file(src, dst):
    """نسخة من ملف اللعبة بقواعد 5.7 لمشغّل Quest Navigator (تُحدّث إذا تغيّر الأصل، مثلاً بعد التعريب)."""
    try:
        if os.path.isfile(dst) and os.path.getmtime(dst) >= os.path.getmtime(src) and \
                open(dst + ".ver").read().strip() == QSP57_COMPAT_VER:
            return dst
    except OSError:
        pass
    g = qsp_read(src)
    qsp57_split_vars(g)
    n = 0
    for loc in g["locs"]:
        loc["desc"] = qsp57_compound_code(loc["desc"])
        c = qsp57_compat_code(qsp57_compound_code(loc["code"]))
        n += c != loc["code"]
        loc["code"] = c
        for a in loc["acts"]:
            c = qsp57_compat_code(qsp57_compound_code(a["code"]))
            n += c != a["code"]
            a["code"] = c
    qsp_write(g, dst + ".tmp")
    os.replace(dst + ".tmp", dst)
    try:
        open(dst + ".ver", "w").write(QSP57_COMPAT_VER)
    except OSError:
        pass
    return dst


_QSP_ASSIGN = re.compile(r"^\$[^\W\d][\w.]*(?:\[[^\]]*\])?\s*=$", re.I)


def _qsp_prose(t):
    """نص موجه للاعب (جملة) وليس قيمة برمجية: ثلاث كلمات فأكثر، أو فيه وسوم عرض HTML."""
    plain = re.sub(r"<[^>]*>", " ", t)  # الوسوم ومسارات الصور ليست كلاماً
    words = [w for w in plain.split() if re.fullmatch(r"[\-–—«\"'(]*[^\W\d_]{2,}[.,!?…:;\"'»)\-]*", w)]
    return len(words) >= 3


def _qsp_literals(code):
    """يحلل كود QSP ويعيد النصوص بين علامات التنصيص: (بداية، نهاية، علامة، المحتوى، هل تُعرض للاعب)."""
    res, i, n = [], 0, len(code)
    stmt_start, depth = 0, 0
    while i < n:
        c = code[i]
        if c in "'\"":
            q, j, buf = c, i + 1, []
            while j < n:
                if code[j] == q:
                    if j + 1 < n and code[j + 1] == q:
                        buf.append(q)
                        j += 2
                        continue
                    break
                buf.append(code[j])
                j += 1
            prefix = code[stmt_start:i]
            pl = prefix.strip()
            low = pl.lower()
            # إزالة شروط if/elseif/else في السطر الواحد: «if x: '...' else: '...'» — ما بعد آخر شرط هو المهم.
            # النصوص السابقة في السطر نُفرغها أولاً حتى لا تُحسب كلماتها أو نقطتاها (مثل «exec:gt»)
            if re.search(r"\b(if|elseif|else)\b", low):
                noq = re.sub(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"", "''", low)
                cut = None
                for mm in re.finditer(r"(?:^|[\s&:'])(?:if|elseif)\b[^:]*:|(?:^|[\s'])else\b\s*:?", noq):
                    cut = mm.end()
                if cut is not None:
                    low = noq[cut:].strip()
            display = False
            if depth == 0:
                if low == "":
                    display = True  # سطر فيه نص فقط = طباعة
                else:
                    m = _QSP_OUT.match(low)
                    if m:
                        kw = m.group(1)
                        tail = low[m.end():].strip()
                        if kw == "act":
                            display = tail == ""  # النص الأول فقط بعد act هو اسم الفعل
                        elif not tail.endswith((",", "(")) and "=" not in tail:
                            display = True
                    elif _QSP_ASSIGN.match(low) and _qsp_prose("".join(buf)):
                        # نص كامل يُخزَّن في متغير ثم يُعرض لاحقاً (مثل نكت مخزنة في مصفوفة: ‎$joke[10] = '...')
                        # إن كان نفس النص يُقارن في مكان آخر يبقى محجوزاً ولا يُترجم (_qsp_reserved)
                        display = True
                    elif _QSP_ASSIGN.match(low) and q == "'":
                        # قيمة قصيرة في متغير ($day = 'Понедельник'): تُترجم فقط إن كان المتغير يُعرض للاعب (_qsp_shown_vars)
                        display = None
            res.append((i, j + 1, q, "".join(buf), display))
            i = j + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth = max(0, depth - 1)
        elif c in "\r\n&" and depth == 0:
            stmt_start = i + 1
        elif c == ":" and depth == 0 and re.match(r"^\s*act\b", code[stmt_start:i], re.I):
            stmt_start = i + 1
        elif c == "!" and depth == 0 and code[stmt_start:i].strip() == "":
            # تعليق فقط في بداية الأمر؛ أما «x ! -1» فهو عامل «لا يساوي»
            # تعليق حتى نهاية السطر — لكن النص بين علامات التنصيص أو الأقواس داخله يبقى جزءاً منه حتى لو امتد أسطراً
            # (!'<div ...>\n...\n</div>' تعليق متعدد الأسطر في QSP)
            while i < n and code[i] not in "\r\n":
                ch = code[i]
                if ch in "'\"":
                    j = i + 1
                    while j < n:
                        if code[j] == ch:
                            if j + 1 < n and code[j + 1] == ch:
                                j += 2
                                continue
                            break
                        j += 1
                    i = j + 1
                    continue
                if ch == "{":
                    d2, j = 1, i + 1
                    while j < n and d2:
                        d2 += {"{": 1, "}": -1}.get(code[j], 0)
                        j += 1
                    i = j
                    continue
                i += 1
            continue
        i += 1
    return res


def _qsp_reserved(g):
    """نصوص تُستخدم في منطق اللعبة (أسماء مواقع، مقارنات، أوامر) — لا نترجمها أبداً حتى لا تتعطل اللعبة."""
    r = {loc["name"] for loc in g["locs"]}
    for loc in g["locs"]:
        for code in [loc["code"]] + [a["code"] for a in loc["acts"]]:
            for _, _, _, val, disp in _qsp_literals(code):
                if disp is False:
                    r.add(val)
    return r


_QSP_VAR_BEFORE = re.compile(r"\$([\w\u0400-\u04ff.]+)\s*=\s*$")


def _qsp_shown_vars(g):
    """متغيرات نصية تُعرض للاعب كما هي (‎<<$day>>‎ داخل نص العرض) ولا تُستخدم كمفتاح أو اسم موقع أو ملف."""
    shown, bad = set(), set()
    for loc in g["locs"]:
        for code in [loc["code"]] + [a["code"] for a in loc["acts"]]:
            for mm in re.finditer(r"<<\s*\$([\w\u0400-\u04ff.]+)\s*>>", code):
                v = mm.group(1).lower()
                ctx = code[max(0, mm.start() - 60):mm.start()]
                line = ctx.rsplit("\n", 1)[-1].lower()
                if re.search(r"\[\s*'?$|src\s*=\s*\S*$|href\s*=\s*\S*$|\b(gt|gs|goto|xgt|xgoto|gosub|func|dynamic|"
                             r"arrpos|play|close|view|addobj|delobj)\b", line):
                    bad.add(v)
                else:
                    shown.add(v)
            for mm in re.finditer(r"\[\s*\$([\w\u0400-\u04ff.]+)\s*\]|\b(?:gt|gs|goto|xgt|xgoto|gosub|func|"
                                  r"arrpos|view|play)\b[^\r\n&]*?\$([\w\u0400-\u04ff.]+)", code, re.I):
                bad.add((mm.group(1) or mm.group(2)).lower())
    return shown - bad


_QSP_EXEC_MSG = re.compile(r"""\bmsg\s*(?:'((?:[^']|'')*)'|"((?:[^"]|"")*)")""", re.I)
_QSP_ASSIGN_BEFORE = re.compile(r"(?:^|[\r\n&:])\s*\$[\w\u0400-\u04ff.#]+(?:\[[^\]]*\])?\s*=\s*$")
_QSP_LABEL = re.compile(r"[^\W\d_][^\W_]*(?:#\d+)?(?: [^\W\d_][^\W_]*){0,2}")


def _qsp_label(v):
    """اسم أو عنوان قصير يبدأ بحرف كبير (Евгения، Неизвестно#5، Сергей Смирнов)."""
    return 3 <= len(v) <= 40 and v[:1].isupper() and bool(_QSP_LABEL.fullmatch(v))


def qnav_display_map(qsp_path):
    """خريطة العرض للمشغّل: نصوص كاملة (قيم محفوظة في المتغيرات وفي ملفات الحفظ القديمة) وأسماء تُستبدل
    عند العرض فقط، دون تغيير منطق اللعبة. تُبنى من ذاكرة الترجمة."""
    d = os.path.dirname(os.path.abspath(qsp_path))
    mem = None
    for _ in range(6):
        p = os.path.join(d, BACKUP_DIR, "memory.json")
        if os.path.isfile(p):
            mem = p
            break
        d = os.path.dirname(d)
    if not mem:
        return None
    try:
        m = json.load(open(mem, encoding="utf-8"))
        m = m.get("memory", m)
    except Exception:  # noqa
        return None
    exact, names, pat = {}, {}, []
    for k, v in m.items():
        if not isinstance(v, str) or not has_arabic(v) or len(k) > 600 or k.strip() != k or not k:
            continue
        if "<<" in k:
            # قالب فيه قيم متغيرة (msg 'Я нашел <<random>> рублей!'): يُطابق النص بعد التعويض
            bare = re.sub(r"<<.*?>>", "", k)
            if "<" not in bare and ">" not in bare and len(bare.strip()) >= 4 and len(k) <= 300 \
                    and all(t in v for t in re.findall(r"<<.*?>>", k)):
                pat.append([k, v])
            continue
        if "<" in k:
            continue
        exact[k] = v
        mm = re.fullmatch(r"(.{2,40}?) \(([^()<>]{1,50})\)", k)
        if _qsp_label(k) or (mm and _qsp_label(mm.group(1))):  # «Chu Chuannan (sister)»
            names[k] = v
    return {"exact": exact, "names": names, "pat": pat}


_QSP_MEDIA_EXT = re.compile(r"\.(?:png|jpe?g|gif|webp|bmp|mp4|webm|ogv|mp3|ogg|wav|m4a)\b", re.I)
_QSP_ASSIGN_VAR = re.compile(r"\$([^\W\d][\w.#Ѐ-ӿ一-鿿]*)(?:\[[^\]]*\])?\s*=\s*$")


def _qsp_path_vars(g):
    """متغيرات نصية تدخل في مسارات الصور/الأصوات (src="images\\npc\\<<$GS.name>>.png"):
    قيمها لا تُترجم في الكود (وإلا ينكسر المسار)، وتُترجم عند العرض فقط."""
    out = set()
    var_rx = re.compile(r"<<\s*\$?([^\W\d][\w.#Ѐ-ӿ一-鿿]*)\s*>>|\$([^\W\d][\w.#Ѐ-ӿ一-鿿]*)")
    for loc in g["locs"]:
        for txt in [loc["desc"], loc["code"]] + [a["code"] for a in loc["acts"]]:
            for line in txt.split("\n"):
                if not _QSP_MEDIA_EXT.search(line):
                    continue
                for m in _QSP_MEDIA_EXT.finditer(line):
                    seg = line[max(0, m.start() - 250):m.start()]
                    low = seg.lower()
                    cut = max(low.rfind("src="), low.rfind("images"), low.rfind("img "), low.rfind("view "),
                              low.rfind("play "))
                    if cut < 0:
                        cut = max(seg.rfind('"'), seg.rfind("'"))
                    for v in var_rx.finditer(seg[max(cut, 0):]):
                        out.add((v.group(1) or v.group(2)).lower())
    return out


def _qsp_short_ok(code, s, val, shown):
    """قيمة قصيرة مخزنة في متغير معروض: كلمات فقط (بدون رموز برمجية)."""
    m = _QSP_VAR_BEFORE.search(code[max(0, s - 120):s])
    if not m or m.group(1).lower() not in shown:
        return False
    return bool(re.fullmatch(r"[^\W\d_][^\W_]*(?:[ \-][^\W_]+){0,4}", val.strip())) and 3 <= len(val.strip()) <= 40


def _qsp_fix_quotes(orig, new):
    """المترجم يحوّل علامات التنصيص المزخرفة (“ ” ’ `) إلى " و ' العادية، وهذه تكسر الكود حين يُدرج النص
    داخل رابط أمر (href="exec:gt '...','<<$x.bio>>'") أو نص QSP. نحوّل ما أضافه المترجم إلى « » و ’
    في النص فقط (لا داخل الوسوم ولا <<...>>)."""
    parts = re.split(r"(<<.*?>>|<[^<>]+>)", orig)
    o_txt = "".join(parts[0::2])
    dq, sq = '"' not in o_txt, "'" not in o_txt
    if not (dq or sq) or ('"' not in new and "'" not in new):
        return new
    out, open_q = [], [True]

    def fix(t):
        if dq and '"' in t:
            buf = []
            for ch in t:
                if ch == '"':
                    buf.append("«" if open_q[0] else "»")
                    open_q[0] = not open_q[0]
                else:
                    buf.append(ch)
            t = "".join(buf)
        if sq:
            t = t.replace("'", "’")
        return t
    for i, p in enumerate(re.split(r"(<<.*?>>|<[^<>]+>)", new)):
        out.append(p if i % 2 else fix(p))
    return "".join(out)


class QspHandler(Handler):
    name = "QSP"

    def _items(self, g):
        reserved = _qsp_reserved(g)
        shown = _qsp_shown_vars(g)
        pvars = _qsp_path_vars(g)

        def ok(t):
            return t and t not in reserved and looks_translatable(TOKEN_QSP.sub("", t) or t)

        def pathval(code, s):
            m = _QSP_ASSIGN_VAR.search(code[max(0, s - 120):s])
            return bool(m and m.group(1).lower() in pvars)

        def lits(code, pre):
            for k, (s, _, _, val, disp) in enumerate(_qsp_literals(code)):
                if (disp or (disp is None and _qsp_short_ok(code, s, val, shown))) and ok(val) \
                        and not pathval(code, s):
                    yield pre + str(k), val
        # أسماء وعناوين تُخزَّن في متغيرات وتُستخدم في منطق اللعبة أيضاً ($characters[] = 'Евгения'):
        # لا نغيّرها في الكود، بل نترجمها لتُستبدل عند العرض فقط (qnav: _arabizer_qnav/dmap.js)
        locnames = {loc["name"] for loc in g["locs"]}
        seen = set()
        for li, loc in enumerate(g["locs"]):
            for code in [loc["code"]] + [a["code"] for a in loc["acts"]]:
                for k, (s, _, _, val, disp) in enumerate(_qsp_literals(code)):
                    if val not in seen and val not in locnames and (
                            (disp is not True and _qsp_label(val) and _QSP_ASSIGN_BEFORE.search(code[max(0, s - 120):s]))
                            or (pathval(code, s) and ok(val))):
                        seen.add(val)
                        yield "X:%d:%d" % (li, k), val
                    # رسائل داخل روابط الأوامر (‎<a href="exec:msg'...'">‎): الرابط لا يُغيَّر، والرسالة تُترجم عند ظهورها
                    if "msg" in val.lower():
                        for j, mm in enumerate(_QSP_EXEC_MSG.finditer(val)):
                            t = (mm.group(1) if mm.group(1) is not None else mm.group(2) or "")
                            t = t.replace("''", "'").replace('""', '"').strip()
                            if t and t not in seen and looks_translatable(TOKEN_QSP.sub("", t) or t):
                                seen.add(t)
                                yield "X:%d:%d:m%d" % (li, k, j), t
        for li, loc in enumerate(g["locs"]):
            if ok(loc["desc"]):
                yield "L%d:d" % li, loc["desc"]
            yield from lits(loc["code"], "L%d:c:" % li)
            for ai, act in enumerate(loc["acts"]):
                if ok(act["name"]):
                    yield "L%d:a%d:n" % (li, ai), act["name"]
                yield from lits(act["code"], "L%d:a%d:c:" % (li, ai))

    def extract(self, path):
        return list(self._items(qsp_read(path)))

    def write(self, path, out_path, tr):
        g = qsp_read(path)

        def patch(code, prefix):
            lits = _qsp_literals(code)
            for k in range(len(lits) - 1, -1, -1):
                key = prefix + str(k)
                if key in tr:
                    s, e, q, val, _ = lits[k]
                    code = code[:s] + q + _qsp_fix_quotes(val, tr[key]).replace(q, q + q) + q + code[e:]
            return code
        for li, loc in enumerate(g["locs"]):
            if "L%d:d" % li in tr:
                loc["desc"] = _qsp_fix_quotes(loc["desc"], tr["L%d:d" % li])
            loc["code"] = patch(loc["code"], "L%d:c:" % li)
            for ai, act in enumerate(loc["acts"]):
                if "L%d:a%d:n" % (li, ai) in tr:
                    act["name"] = _qsp_fix_quotes(act["name"], tr["L%d:a%d:n" % (li, ai)])
                act["code"] = patch(act["code"], "L%d:a%d:c:" % (li, ai))
        qsp_write(g, out_path)


TOKEN_QSP = re.compile(r"<<.*?>>|<[^<>]+>")


SUPPORTED_EXT = {".json", ".csv", ".tsv", ".po", ".pot", ".txt", ".ini", ".properties", ".cfg",
                 ".lang", ".xml", ".resx", ".rpy", ".qsp", ".gam", ".ks", ".rxdata", ".rvdata", ".rvdata2"}


# =====================================================================
# Ruby Marshal 4.8 (قراءة وكتابة) — ملفات بيانات RPG Maker XP / VX / VX Ace
# =====================================================================
class RObj:
    """كائن Ruby عام: اسم الصنف + المتغيرات (@name...)."""
    __slots__ = ("cls", "ivars")

    def __init__(self, cls, ivars=None):
        self.cls, self.ivars = cls, ivars if ivars is not None else {}


class RStr:
    """نص Ruby: بايتات + متغيراته (الترميز E/encoding)."""
    __slots__ = ("data", "ivars")

    def __init__(self, data, ivars=None):
        self.data, self.ivars = data, ivars

    def text(self):
        return self.data.decode("utf-8", "replace")


class RSym(str):
    pass


class RUser:
    """كائن بـ _dump (Table / Color / Tone): بايتات خام."""
    __slots__ = ("cls", "data", "ivars")

    def __init__(self, cls, data, ivars=None):
        self.cls, self.data, self.ivars = cls, data, ivars


class RHash:
    __slots__ = ("items", "default", "ivars")

    def __init__(self, items=None, default=None):
        self.items, self.default, self.ivars = items if items is not None else [], default, None


class RFloat:
    __slots__ = ("raw",)

    def __init__(self, raw):
        self.raw = raw


class RBig:
    __slots__ = ("sign", "data")

    def __init__(self, sign, data):
        self.sign, self.data = sign, data


class RArr(list):
    __slots__ = ("ivars",)

    def __init__(self, *a):
        super().__init__(*a)
        self.ivars = None


class ROther:
    """أنواع نادرة تُحفظ كما هي (صنف/وحدة/تعبير نمطي/بنية/امتداد)."""
    __slots__ = ("tag", "payload", "ivars")

    def __init__(self, tag, payload, ivars=None):
        self.tag, self.payload, self.ivars = tag, payload, ivars


class MarshalReader:
    def __init__(self, data):
        self.d, self.i = data, 0
        self.syms, self.objs = [], []

    def byte(self):
        b = self.d[self.i]
        self.i += 1
        return b

    def bytes_(self, n):
        b = self.d[self.i:self.i + n]
        if len(b) != n:
            raise ValueError("ملف Marshal مقطوع")
        self.i += n
        return b

    def long(self):
        c = self.byte()
        if c >= 128:
            c -= 256
        if c == 0:
            return 0
        if 5 <= c < 128:
            return c - 5
        if -129 < c < -4:
            return c + 5
        if c > 0:
            x = 0
            for k in range(c):
                x |= self.byte() << (8 * k)
            return x
        n = -c
        x = -1
        for k in range(n):
            x &= ~(0xFF << (8 * k))
            x |= self.byte() << (8 * k)
        return x

    def rawstr(self):
        return self.bytes_(self.long())

    def sym(self):
        t = chr(self.byte())
        if t == ":":
            s = RSym(self.rawstr().decode("utf-8", "replace"))
            self.syms.append(s)
            return s
        if t == ";":
            return self.syms[self.long()]
        if t == "I":  # رمز بترميز
            s = self.sym()
            for _ in range(self.long()):
                self.sym()
                self.read()
            return s
        raise ValueError("رمز غير متوقع %r" % t)

    def _reg(self, o):
        self.objs.append(o)
        return o

    def ivars_(self, n):
        out = []
        for _ in range(n):
            k = self.sym()
            out.append((k, self.read()))
        return out

    def load(self):
        if self.bytes_(2) != b"\x04\x08":
            raise ValueError("ليس ملف Ruby Marshal 4.8")
        return self.read()

    def read(self):
        t = chr(self.byte())
        if t == "0":
            return None
        if t == "T":
            return True
        if t == "F":
            return False
        if t == "i":
            return self.long()
        if t in ":;":
            self.i -= 1
            return self.sym()
        if t == "@":
            return self.objs[self.long()]
        if t == "I":
            if self.d[self.i:self.i + 1] in (b":", b";"):
                self.i -= 1
                return self.sym()
            idx = len(self.objs)
            o = self.read()
            iv = self.ivars_(self.long())
            try:
                o.ivars = iv
            except AttributeError:
                self.objs[idx] = ROther("I", (o, iv))
            return o
        if t == '"':
            return self._reg(RStr(self.rawstr()))
        if t == "[":
            a = self._reg(RArr())
            for _ in range(self.long()):
                a.append(self.read())
            return a
        if t in "{}":
            h = self._reg(RHash())
            for _ in range(self.long()):
                k = self.read()
                h.items.append((k, self.read()))
            if t == "}":
                h.default = self.read()
            return h
        if t == "o":
            o = self._reg(RObj(None))
            o.cls = self.sym()
            o.ivars = dict(self.ivars_(self.long()))
            return o
        if t == "u":
            cls = self.sym()
            return self._reg(RUser(cls, self.rawstr()))
        if t == "f":
            return self._reg(RFloat(self.rawstr()))
        if t == "l":
            sign = chr(self.byte())
            n = self.long()
            return self._reg(RBig(sign, self.bytes_(n * 2)))
        if t in "cm":
            return self._reg(ROther(t, self.rawstr()))
        if t == "/":
            o = self._reg(ROther("/", None))
            o.payload = (self.rawstr(), self.byte())
            return o
        if t == "S":
            o = self._reg(ROther("S", None))
            cls = self.sym()
            o.payload = (cls, self.ivars_(self.long()))
            return o
        if t == "e":
            mod = self.sym()
            return ROther("e", (mod, self.read()))
        if t == "C":
            cls = self.sym()
            return ROther("C", (cls, self.read()))
        if t == "U":
            o = self._reg(ROther("U", None))
            cls = self.sym()
            o.payload = (cls, self.read())
            return o
        if t == "d":
            raise ValueError("نوع Marshal غير مدعوم: d")
        raise ValueError("نوع Marshal غير معروف %r عند %d" % (t, self.i - 1))


class MarshalWriter:
    def __init__(self):
        self.out = bytearray(b"\x04\x08")
        self.syms, self.objs = {}, {}

    def long(self, x):
        o = self.out
        if x == 0:
            o.append(0)
        elif 0 < x < 123:
            o.append(x + 5)
        elif -124 < x < 0:
            o.append((x - 5) & 0xFF)
        else:
            buf = []
            for _ in range(4):
                buf.append(x & 0xFF)
                x >>= 8
                if x == 0 or x == -1:
                    break
            n = len(buf)
            o.append(n if x == 0 else (256 - n))
            o.extend(buf)

    def rawstr(self, b):
        self.long(len(b))
        self.out.extend(b)

    def sym(self, s):
        if s in self.syms:
            self.out.append(ord(";"))
            self.long(self.syms[s])
            return
        self.syms[s] = len(self.syms)
        b = s.encode("utf-8")
        if any(c > 127 for c in b):  # رمز بترميز UTF-8
            self.out.append(ord("I"))
            self.out.append(ord(":"))
            self.rawstr(b)
            self.long(1)
            self.sym(RSym("E"))
            self.write(True)
            return
        self.out.append(ord(":"))
        self.rawstr(b)

    def _link(self, o):
        k = id(o)
        if k in self.objs:
            self.out.append(ord("@"))
            self.long(self.objs[k][0])
            return True
        self.objs[k] = (len(self.objs), o)  # نحتفظ بالكائن حتى لا يُعاد استخدام id
        return False

    def _ivars(self, iv):
        self.long(len(iv))
        for k, v in iv:
            self.sym(k)
            self.write(v)

    def dump(self, obj):
        self.write(obj)
        return bytes(self.out)

    def write(self, v):
        o = self.out
        if v is None:
            o.append(ord("0"))
        elif v is True:
            o.append(ord("T"))
        elif v is False:
            o.append(ord("F"))
        elif isinstance(v, RSym):
            self.sym(v)
        elif isinstance(v, int):
            if -(1 << 31) <= v < (1 << 31):
                o.append(ord("i"))
                self.long(v)
            else:  # عدد كبير
                if self._link(v):
                    return
                o.append(ord("l"))
                o.append(ord("+" if v >= 0 else "-"))
                a = abs(v)
                b = a.to_bytes((a.bit_length() + 7) // 8 or 1, "little")
                if len(b) % 2:
                    b += b"\x00"
                self.long(len(b) // 2)
                o.extend(b)
        elif isinstance(v, RStr):
            if self._link(v):
                return
            if v.ivars:
                o.append(ord("I"))
            o.append(ord('"'))
            self.rawstr(v.data)
            if v.ivars:
                self._ivars(v.ivars)
        elif isinstance(v, RArr):
            if self._link(v):
                return
            if getattr(v, "ivars", None):
                o.append(ord("I"))
            o.append(ord("["))
            self.long(len(v))
            for x in v:
                self.write(x)
            if getattr(v, "ivars", None):
                self._ivars(v.ivars)
        elif isinstance(v, RHash):
            if self._link(v):
                return
            if v.ivars:
                o.append(ord("I"))
            o.append(ord("}" if v.default is not None else "{"))
            self.long(len(v.items))
            for k, x in v.items:
                self.write(k)
                self.write(x)
            if v.default is not None:
                self.write(v.default)
            if v.ivars:
                self._ivars(v.ivars)
        elif isinstance(v, RObj):
            if self._link(v):
                return
            o.append(ord("o"))
            self.sym(v.cls)
            self._ivars(list(v.ivars.items()))
        elif isinstance(v, RUser):
            if self._link(v):
                return
            if v.ivars:
                o.append(ord("I"))
            o.append(ord("u"))
            self.sym(v.cls)
            self.rawstr(v.data)
            if v.ivars:
                self._ivars(v.ivars)
        elif isinstance(v, RFloat):
            if self._link(v):
                return
            o.append(ord("f"))
            self.rawstr(v.raw)
        elif isinstance(v, RBig):
            if self._link(v):
                return
            o.append(ord("l"))
            o.append(ord(v.sign))
            self.long(len(v.data) // 2)
            o.extend(v.data)
        elif isinstance(v, ROther):
            t, p = v.tag, v.payload
            if t == "I":
                inner, iv = p
                o.append(ord("I"))
                self.write(inner)
                self._ivars(iv)
            elif t in "cm":
                if self._link(v):
                    return
                o.append(ord(t))
                self.rawstr(p)
            elif t == "/":
                if self._link(v):
                    return
                if v.ivars:
                    o.append(ord("I"))
                o.append(ord("/"))
                self.rawstr(p[0])
                o.append(p[1])
                if v.ivars:
                    self._ivars(v.ivars)
            elif t == "S":
                if self._link(v):
                    return
                o.append(ord("S"))
                self.sym(p[0])
                self._ivars(p[1])
            elif t in "eC":
                o.append(ord(t))
                self.sym(p[0])
                self.write(p[1])
            elif t == "U":
                if self._link(v):
                    return
                o.append(ord("U"))
                self.sym(p[0])
                self.write(p[1])
        else:
            raise TypeError("لا يمكن كتابة %r" % type(v))


def marshal_load(data):
    return MarshalReader(data).load()


def marshal_dump(obj):
    return MarshalWriter().dump(obj)


# ---------- أرشيفات RGSS المشفّرة (‎.rgssad / ‎.rgss2a / ‎.rgss3a) ----------
RGSS_ARCHIVES = ("Game.rgss3a", "Game.rgss2a", "Game.rgssad")


def _rgss_adv(k):
    return (k * 7 + 3) & 0xFFFFFFFF


def _rgss_xor_data(data, key):
    import struct
    n4 = len(data) // 4
    out = bytearray(len(data))
    ks = []
    k = key
    for _ in range(n4 + 1):
        ks.append(k)
        k = _rgss_adv(k)
    if n4:
        words = struct.unpack("<%dI" % n4, data[:n4 * 4])
        out[:n4 * 4] = struct.pack("<%dI" % n4, *[w ^ ks[i] for i, w in enumerate(words)])
    rest = data[n4 * 4:]
    if rest:
        kb = ks[n4].to_bytes(4, "little")
        out[n4 * 4:] = bytes(b ^ kb[i] for i, b in enumerate(rest))
    return bytes(out)


def rgss_list(path):
    """يعيد قائمة (الاسم، الإزاحة، الحجم، مفتاح البيانات) لملفات الأرشيف."""
    import struct
    with open(path, "rb") as fh:
        head = fh.read(8)
        if head[:7] != b"RGSSAD\x00":
            raise ValueError("ليس أرشيف RGSS")
        ver = head[7]
        out = []
        if ver == 3:
            key = (struct.unpack("<I", fh.read(4))[0] * 9 + 3) & 0xFFFFFFFF
            while True:
                raw = fh.read(16)
                if len(raw) < 16:
                    break
                off, size, fkey, nlen = [x ^ key for x in struct.unpack("<4I", raw)]
                if off == 0:
                    break
                kb = key.to_bytes(4, "little")
                name = bytes(b ^ kb[i % 4] for i, b in enumerate(fh.read(nlen)))
                out.append((name.decode("utf-8", "replace").replace("\\", "/"), off, size, fkey))
        elif ver == 1:
            key = 0xDEADCAFE
            while True:
                raw = fh.read(4)
                if len(raw) < 4:
                    break
                nlen = struct.unpack("<I", raw)[0] ^ key
                key = _rgss_adv(key)
                nb = bytearray()
                for b in fh.read(nlen):
                    nb.append(b ^ (key & 0xFF))
                    key = _rgss_adv(key)
                size = struct.unpack("<I", fh.read(4))[0] ^ key
                key = _rgss_adv(key)
                off = fh.tell()
                out.append((bytes(nb).decode("utf-8", "replace").replace("\\", "/"), off, size, key))
                fh.seek(size, 1)
        else:
            raise ValueError("إصدار أرشيف RGSS غير مدعوم: %d" % ver)
    return out


def rgss_extract(path, dest, only_missing=True, log=print):
    """يفك أرشيف RGSS إلى مجلد اللعبة. يعيد قائمة المسارات النسبية التي كُتبت."""
    written = []
    entries = rgss_list(path)
    with open(path, "rb") as fh:
        for name, off, size, k in entries:
            rel = os.path.normpath(name)
            if rel.startswith("..") or os.path.isabs(rel):
                continue
            dst = os.path.join(dest, rel)
            if only_missing and os.path.exists(dst):
                continue
            fh.seek(off)
            data = _rgss_xor_data(fh.read(size), k)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as o:
                o.write(data)
            written.append(rel)
    log("فُك أرشيف %s (%d ملف)" % (os.path.basename(path), len(written)))
    return written


def rgss_pack_v3(files, path, key_seed=0):
    """ينشئ أرشيف ‎.rgss3a‎ (للاختبارات). files: [(الاسم، البايتات)]."""
    import struct
    key = (key_seed * 9 + 3) & 0xFFFFFFFF
    head = b"RGSSAD\x00\x03" + struct.pack("<I", key_seed)
    tsize = sum(16 + len(n.encode("utf-8")) for n, _ in files) + 16
    off = len(head) + tsize
    table, blobs = bytearray(), bytearray()
    kb = key.to_bytes(4, "little")
    for i, (n, data) in enumerate(files):
        nb = n.replace("/", "\\").encode("utf-8")
        fkey = (0x1234567 + i) & 0xFFFFFFFF
        table += struct.pack("<4I", off ^ key, len(data) ^ key, fkey ^ key, len(nb) ^ key)
        table += bytes(b ^ kb[j % 4] for j, b in enumerate(nb))
        blobs += _rgss_xor_data(data, fkey)
        off += len(data)
    table += struct.pack("<4I", 0 ^ key, 0, 0, 0)
    with open(path, "wb") as o:
        o.write(head + table + blobs)


# ---------- نصوص RPG Maker XP / VX / VX Ace ----------
RGSS_FILES = re.compile(r"^(Actors|Armors|Classes|CommonEvents|Enemies|Items|Map\d{3}|Skills|States|System|Troops|Weapons)"
                        r"\.(rxdata|rvdata|rvdata2)$", re.I)
RGSS_KEYS = {"@name", "@nickname", "@description", "@message1", "@message2", "@message3", "@message4",
             "@display_name", "@game_title", "@currency_unit"}
RGSS_NAME_OK = {"RPG::Actor", "RPG::Class", "RPG::Skill", "RPG::Item", "RPG::Weapon", "RPG::Armor", "RPG::Enemy",
                "RPG::State", "RPG::BaseItem", "RPG::UsableItem", "RPG::EquipItem"}
RGSS_LISTS = {"@elements", "@skill_types", "@weapon_types", "@armor_types"}


class _RgssMsg:
    """أسطر رسالة واحدة (أوامر 401 أو 405 المتتالية): تُترجم معاً جملةً كاملة ثم تُوزَّع على الأسطر."""
    __slots__ = ("lst", "cmds", "strs")

    def __init__(self, lst, cmds):
        self.lst, self.cmds = lst, cmds
        self.strs = [c.ivars["@parameters"][0] for c in cmds]

    def text(self):
        lines = [x.text() for x in self.strs]
        out = lines[0]
        for ln in lines[1:]:
            prev = out.rstrip()
            if not prev or not ln.strip() or prev.endswith(":") or re.match(r"^\s*(\\[A-Za-z]|[\"'\-«*(])", ln):
                out += "\n" + ln
            else:
                out += " " + ln.strip()
        return out

    def apply(self, v):
        lines = v.split("\n")
        n = len(self.cmds)
        if len(lines) > n:  # الأسطر الزائدة تُكمَل في آخر أمر (المحرك يفتح صفحة جديدة تلقائياً)
            lines = lines[:n - 1] + ["\n".join(lines[n - 1:])]
        for k, c in enumerate(self.cmds[:len(lines)]):
            self.strs[k].data = lines[k].encode("utf-8")
        extra = {id(c) for c in self.cmds[len(lines):]}
        if extra:
            self.lst[:] = [x for x in self.lst if id(x) not in extra]


def _is_msg_cmd(x, code):
    return isinstance(x, RObj) and str(x.cls) == "RPG::EventCommand" and x.ivars.get("@code") == code and \
        isinstance(x.ivars.get("@parameters"), list) and x.ivars["@parameters"] and \
        isinstance(x.ivars["@parameters"][0], RStr)


class RgssHandler(Handler):
    name = "RPG Maker XP/VX/VX Ace"

    def _strs(self, node, ctx=None, seen=None):
        """يمر على كائنات البيانات ويعيد (كائن RStr) لكل نص قابل للترجمة بترتيب ثابت."""
        if seen is None:
            seen = set()
        if id(node) in seen:
            return
        seen.add(id(node))
        if isinstance(node, RObj):
            cls = str(node.cls)
            iv = node.ivars
            if cls == "RPG::EventCommand":
                code, prm = iv.get("@code"), iv.get("@parameters")
                if not isinstance(prm, list):
                    return
                if code in (401, 405) and prm and isinstance(prm[0], RStr):
                    yield prm[0]
                elif code in (320, 324, 325, 402) and len(prm) > 1 and isinstance(prm[1], RStr):
                    yield prm[1]
                elif code == 102 and prm and isinstance(prm[0], list):
                    for ch in prm[0]:
                        if isinstance(ch, RStr):
                            yield ch
                return
            terms = cls.startswith("RPG::System::") or ctx == "terms"
            for k, v in iv.items():
                if isinstance(v, RStr):
                    if (terms and not cls.startswith("RPG::AudioFile")) or \
                            (k in RGSS_KEYS and (k != "@name" or cls in RGSS_NAME_OK)):
                        yield v
                elif isinstance(v, list) and (k in RGSS_LISTS or terms):
                    for x in v:
                        if isinstance(x, RStr):
                            yield x
                        else:
                            yield from self._strs(x, "terms" if terms else None, seen)
                else:
                    yield from self._strs(v, "terms" if (k in ("@terms", "@words") or terms) else None, seen)
        elif isinstance(node, list):
            i, n = 0, len(node)
            while i < n:
                x = node[i]
                code = x.ivars.get("@code") if isinstance(x, RObj) else None
                if code in (401, 405) and _is_msg_cmd(x, code):
                    j = i
                    while j < n and _is_msg_cmd(node[j], code):
                        j += 1
                    yield _RgssMsg(node, node[i:j])
                    i = j
                    continue
                if not isinstance(x, RStr):
                    yield from self._strs(x, ctx, seen)
                i += 1
        elif isinstance(node, RHash):
            for _k, x in node.items:
                yield from self._strs(x, ctx, seen)

    def _load(self, path):
        with open(path, "rb") as fh:
            return marshal_load(fh.read())

    def _items(self, data, assets=frozenset()):
        done = set()
        for s in self._strs(data):
            key = id(s.cmds[0]) if isinstance(s, _RgssMsg) else id(s)
            if key in done:
                continue
            done.add(key)
            t = s.text()
            # نص يطابق اسم ملف صورة/صوت في اللعبة (بعض السكربتات تبني اسم الملف من اسم الشخصية): لا نترجمه
            if t.strip() and looks_translatable(t) and not has_arabic(t) and t.strip().lower() not in assets:
                yield s, t

    def extract(self, path):
        return [("s%d" % i, t) for i, (_s, t) in enumerate(self._items(self._load(path), rgss_assets(path)))]

    def write(self, path, out_path, tr):
        data = self._load(path)
        for i, (s, _t) in enumerate(list(self._items(data, rgss_assets(path)))):
            v = tr.get("s%d" % i)
            if v is not None:
                if isinstance(s, _RgssMsg):
                    s.apply(v)
                else:
                    s.data = v.encode("utf-8")
        tmp = out_path + ".arabizer_tmp"
        with open(tmp, "wb") as o:
            o.write(marshal_dump(data))
        os.replace(tmp, out_path)


_RGSS_ASSETS = {}


def rgss_assets(path):
    """أسماء ملفات الصور والأصوات في اللعبة (بلا امتداد، بحروف صغيرة)، من المجلدات ومن الأرشيف."""
    d = os.path.dirname(os.path.abspath(path))
    root = None
    for _ in range(4):
        if any(os.path.exists(os.path.join(d, n)) for n in ("Game.ini", "Graphics") + RGSS_ARCHIVES):
            root = d
            break
        d = os.path.dirname(d)
    if not root:
        return frozenset()
    if os.path.basename(root) == BACKUP_DIR:
        root = os.path.dirname(root)
    if root in _RGSS_ASSETS:
        return _RGSS_ASSETS[root]
    names = set()
    for sub in ("Graphics", "Audio", "Movies"):
        for dp, _dn, fn in os.walk(os.path.join(root, sub)):
            names.update(os.path.splitext(f)[0].lower() for f in fn)
    for base in (root, os.path.join(root, BACKUP_DIR)):
        for n in RGSS_ARCHIVES:
            a = os.path.join(base, n)
            if os.path.isfile(a):
                try:
                    names.update(os.path.splitext(os.path.basename(x))[0].lower() for x, *_ in rgss_list(a)
                                 if x.split("/")[0] in ("Graphics", "Audio", "Movies"))
                except Exception:  # noqa
                    pass
    _RGSS_ASSETS[root] = frozenset(names)
    return _RGSS_ASSETS[root]


RGSS_FONT_URL = "https://github.com/dejavu-fonts/dejavu-fonts/releases/download/version_2_37/dejavu-fonts-ttf-2.37.zip"
RGSS_FONT_FILE = "DejaVuSans.ttf"
RGSS_FONT_FAMILY = "DejaVu Sans"


def _rgss_font(log=print):
    """خط فيه اللاتينية وأشكال الحروف العربية (DejaVu Sans): محركات RGSS لا تبدّل الخط حرفاً بحرف."""
    import zipfile
    import shutil
    # أجمل من DejaVu: خطوط الماك/ويندوز التي فيها العربية واللاتينية وأشكال الحروف المتصلة معاً
    for src, fam in ((os.path.join(CACHE_DIR, "fonts", "Tahoma.ttf"), "Tahoma"),
                     ("/System/Library/Fonts/Supplemental/Tahoma.ttf", "Tahoma"),
                     ("/Library/Fonts/Tahoma.ttf", "Tahoma"),
                     ("C:\\Windows\\Fonts\\tahoma.ttf", "Tahoma"),
                     ("/System/Library/Fonts/Supplemental/Arial.ttf", "Arial")):
        if os.path.isfile(src) and os.path.getsize(src) > 100000:
            try:
                dst = os.path.join(CACHE_DIR, "fonts", os.path.basename(src))
                if not os.path.isfile(dst):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(src, dst)
                log("خط RPG Maker: %s" % fam)
                return dst, fam
            except OSError:
                pass
    dst = os.path.join(CACHE_DIR, "fonts", RGSS_FONT_FILE)
    if os.path.isfile(dst) and os.path.getsize(dst) > 100000:
        return dst, RGSS_FONT_FAMILY
    try:
        z = os.path.join(CACHE_DIR, "downloads", "dejavu.zip")
        download(RGSS_FONT_URL, z, timeout=30, curl_timeout=120)
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if n.endswith("/" + RGSS_FONT_FILE):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as o:
                        o.write(zf.read(n))
                    return dst, RGSS_FONT_FAMILY
    except Exception as e:  # noqa
        log("تعذر تحميل خط DejaVu: %s — سيُستخدم Noto Sans Arabic" % e)
    try:
        return _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log), "Noto Sans Arabic"
    except Exception:  # noqa
        return None, None


RGSS_FONT_SCRIPT = """# Arabizer: Arabic font for all game text (kept first even if the game sets its own font)
def arabizer_log(m)
  File.open(File.join(ENV["HOME"].to_s, ".game_arabizer", "logs", "rgss_arabizer.txt"), "a") { |f| f.puts(Time.now.to_s + " " + m.to_s) }
rescue Exception
end
arabizer_log("script loaded, RGSS " + (defined?(RGSS_VERSION) ? RGSS_VERSION.to_s : "?"))
begin
  $arabizer_font = %s
  class << Font
    alias_method :arabizer_set_default_name, :default_name=
    def default_name=(v)
      arabizer_set_default_name(([$arabizer_font] + Array(v)).uniq)
    end
  end
  class Font
    alias_method :arabizer_set_name, :name=
    def name=(v)
      arabizer_set_name(([$arabizer_font] + Array(v)).uniq)
    end
  end
  Font.default_name = Font.default_name
rescue Exception
end
# Arabizer: right-to-left alignment for Arabic lines (evaluated safely: older engines simply skip it)
begin
  eval(%%q{
    $arabizer_ar = Regexp.new("[\\u0600-\\u06FF\\uFB50-\\uFDFF\\uFE70-\\uFEFF]")
    # مجلد اللعبة: النسبي يعمل في Windows/Wine، والمطلق في mkxp-z على الماك
    $arabizer_dir = (File.exist?("Game.ini") || File.exist?("Game.exe")) ? "." : "@ARABIZER_ROOT@"
    arabizer_log("ui dir=" + $arabizer_dir + " pwd=" + Dir.pwd.to_s)
    $arabizer_ui = {}
    $arabizer_ui_seen = {}
    $arabizer_ui_mt = nil
    $arabizer_ui_chk = -999
    def arabizer_ui_reload
      f = File.join($arabizer_dir, "arabizer_ui.tsv")
      m = File.exist?(f) ? File.mtime(f) : nil
      return if m.nil? || m == $arabizer_ui_mt
      $arabizer_ui_mt = m
      h = {}
      File.open(f, "rb") do |io|
        io.each_line do |l|
          k, v = l.force_encoding("UTF-8").chomp.split("\t", 2)
          h[k] = v if k && v && !v.empty?
        end
      end
      $arabizer_ui = h
      arabizer_log("ui map loaded: #{h.size}")
    rescue Exception => e
      arabizer_log("ui reload failed: #{e.class}: #{e.message}")
    end
    # Arabizer: live UI translation - English text drawn by the game's own scripts (menus, options...)
    # is written to arabizer_ui_missing.txt; Game Arabizer translates it into arabizer_ui.tsv while you play
    def arabizer_ui_tr(s)
      fc = Graphics.frame_count
      if (fc - $arabizer_ui_chk).abs >= 90
        $arabizer_ui_chk = fc
        arabizer_ui_reload
      end
      t = $arabizer_ui[s]
      return t if t
      unless $arabizer_ui_seen[s]
        $arabizer_ui_seen[s] = true
        begin
          File.open(File.join($arabizer_dir, "arabizer_ui_missing.txt"), "ab") do |io|
            io.write(s.tr("\t\n", "  ") + "\n")
          end
        rescue Exception => e
          arabizer_log("ui missing write failed: #{e.class}: #{e.message}") if $arabizer_ui_seen.size < 3
        end
      end
      s
    end
    class Bitmap
      alias_method :arabizer_draw_text, :draw_text
      def draw_text(*a)
        i = a[0].is_a?(Rect) ? 2 : 5
        s = a[i - 1]
        if s.is_a?(String) && s.length > 1 && s =~ /[a-z]/ && s !~ $arabizer_ar
          begin
            t = arabizer_ui_tr(s)
            if t != s
              a[i - 1] = t
              s = t
            end
          rescue Exception
          end
        end
        if s.is_a?(String) && s.length > 1 && (a[i].nil? || a[i] == 0) && s =~ $arabizer_ar
          a[i] = 2
        end
        arabizer_draw_text(*a)
      end
    end
    class Window_Base
      def arabizer_rtl_x(text, x)
        line = text.to_s.split("\\n", 2)[0].to_s
        return x unless line =~ $arabizer_ar
        plain = line.gsub(/\\e[A-Z]+\\[[^\\]]*\\]|\\e[A-Z]+|\\e./i, "")
        # الرسائل تُرسم حرفاً حرفاً، فنقيس العرض بنفس الطريقة (مجموع عرض كل حرف)
        w = plain.each_char.inject(0) { |sum, c| sum + text_size(c).width }
        nx = contents_width - w - 4
        $arabizer_dbg = ($arabizer_dbg || 0) + 1
        if $arabizer_dbg < 40
          arabizer_log("line cw=#{contents_width} x=#{x} w=#{w} whole=#{text_size(plain).width} font=#{contents.font.name.inspect}/#{contents.font.size} nx=#{nx} text=#{plain.inspect}")
        end
        nx > x ? nx : x
      end
      if method_defined?(:process_new_line) && method_defined?(:draw_text_ex)
        alias_method :arabizer_process_new_line, :process_new_line
        def process_new_line(text, pos)
          arabizer_log("  line ended at x=#{pos[:x]}") if ($arabizer_dbg || 0) < 40
          arabizer_process_new_line(text, pos)
          pos[:x] = arabizer_rtl_x(text, pos[:x])
        end
        def draw_text_ex(x, y, text)
          reset_font_settings
          text = convert_escape_characters(text)
          pos = {:x => x, :y => y, :new_x => x, :height => calc_line_height(text)}
          pos[:x] = arabizer_rtl_x(text, x)
          process_character(text.slice!(0, 1), text, pos) until text.empty?
        end
      end
    end
    if defined?(Window_Message) && Window_Message.method_defined?(:new_page)
      class Window_Message
        alias_method :arabizer_new_page, :new_page
        def new_page(text, pos)
          arabizer_new_page(text, pos)
          pos[:x] = arabizer_rtl_x(text, pos[:x])
        end
      end
    end
    # F8: «هذه الجملة غلط» - the current message is saved for review in Game Arabizer
    def arabizer_flag_text
      t = nil
      t = $game_message.all_text if defined?($game_message) && $game_message && $game_message.respond_to?(:all_text)
      t = $game_temp.message_text if (t.nil? || t.empty?) && defined?($game_temp) && $game_temp.respond_to?(:message_text)
      t.to_s
    rescue Exception
      ""
    end
    if defined?(Window_Message)
      class Window_Message
        alias_method :arabizer_flag_update, :update
        def update
          arabizer_flag_update
          hit = (Input.trigger?(:F8) rescue false)
          hit ||= (defined?(Input::F8) && Input.trigger?(Input::F8)) rescue false
          return unless hit
          t = arabizer_flag_text
          return if t.empty?
          line = '{"hex": "' + t.dup.force_encoding("ASCII-8BIT").unpack("H*")[0] + '"}' + 10.chr
          File.open(File.join($arabizer_dir, "arabizer_flags.txt"), "ab") { |io| io.write(line) }
          (Sound.play_ok rescue nil) if defined?(Sound)
        rescue Exception => e
          arabizer_log("flag failed: #{e.class}: #{e.message}")
        end
      end
    end
    arabizer_log("RTL alignment ready; process_new_line=" + Window_Base.method_defined?(:process_new_line).to_s + " new_page=" + (defined?(Window_Message) && Window_Message.method_defined?(:new_page)).to_s)
  })
rescue Exception => e
  arabizer_log("RTL alignment failed: #{e.class}: #{e.message}")
end
"""


def install_rgss_font(info, log=print):
    """ينسخ الخط إلى Fonts/ اللعبة (VX/VX Ace) وإلى خطوط Wine، ويضيف سكربتاً يجعله الخط الافتراضي."""
    import shutil
    import zlib
    root = info["root"]
    font, fam = _rgss_font(log)
    if not font:
        return
    fdir = os.path.join(root, "Fonts")
    new_dir = not os.path.isdir(fdir)
    os.makedirs(fdir, exist_ok=True)
    dst = os.path.join(fdir, os.path.basename(font))
    if not os.path.exists(dst):
        shutil.copy2(font, dst)
        _record_installed(root, ["Fonts"] if new_dir else [os.path.relpath(dst, root)])
    wfonts = os.path.join(CACHE_DIR, "wineprefix", "drive_c", "windows", "Fonts")
    if os.path.isdir(wfonts) and not os.path.exists(os.path.join(wfonts, os.path.basename(font))):
        try:
            shutil.copy2(font, os.path.join(wfonts, os.path.basename(font)))  # XP لا يقرأ مجلد Fonts الخاص باللعبة
        except OSError:
            pass
    sp = info.get("scripts")
    if not sp or not os.path.isfile(sp):
        return
    try:
        data = marshal_load(open(sp, "rb").read())
        _backup_once(root, sp)
        # نحذف نسختنا السابقة ونضع الجديدة قبل سكربت Main مباشرة: بعد أي خط تضعه اللعبة لنفسها
        data[:] = [x for x in data if not (isinstance(x, list) and len(x) > 1 and isinstance(x[1], RStr)
                                            and x[1].data == b"Arabizer")]
        code = (RGSS_FONT_SCRIPT % ('"%s"' % fam)).replace(
            "@ARABIZER_ROOT@", root.replace("\\", "/").replace('"', '')).encode("utf-8")
        name = RStr(b"Arabizer")
        if sp.endswith(".rvdata2"):
            name.ivars = [(RSym("E"), True)]
        pos = None
        # نضعه قبل السكربت الذي يشغّل اللعبة (rgss_main / SceneManager.run)، فما بعده لا يُنفَّذ أبداً
        for key in (b"rgss_main", b"SceneManager.run", b"$scene.main"):
            for k in range(len(data) - 1, -1, -1):  # آخر سكربت يحتويه = Main عادةً
                x = data[k]
                try:
                    src = zlib.decompress(x[2].data)
                except Exception:
                    continue
                if key in src:
                    pos = k
                    break
            if pos is not None:
                break
        if pos is None:
            pos = len(data)
            for k, x in enumerate(data):
                if isinstance(x, list) and len(x) > 1 and isinstance(x[1], RStr) and b"main" in x[1].data.strip().lower():
                    pos = k
        log("سكربت الخط/الاتجاه في الموضع %d من %d" % (pos, len(data)))
        try:
            with open(os.path.join(CACHE_DIR, "logs", "rgss_install.txt"), "a", encoding="utf-8") as _f:
                _f.write("%s %s font=%s pos=%d/%d names=%r\n" % (time.strftime("%H:%M:%S"), sp, fam, pos, len(data),
                         [bytes(x[1].data[:20]).decode("utf-8", "replace") for x in data[max(0, pos - 3):pos + 2]
                          if isinstance(x, list) and len(x) > 1 and isinstance(x[1], RStr)]))
        except Exception:
            pass
        data.insert(pos, RArr([77700, name, RStr(zlib.compress(code))]))
        with open(sp + ".arabizer_tmp", "wb") as o:
            o.write(marshal_dump(data))
        os.replace(sp + ".arabizer_tmp", sp)
        log("أُضيف الخط العربي (%s) إلى سكربتات اللعبة" % fam)
    except Exception as e:  # noqa
        log("تعذر تعديل سكربتات اللعبة لإضافة الخط: %s" % e)


# ---------- Twine (SugarCube / Harlowe / Chapbook) و TyranoScript ----------
_INLINE_TAGS = {"b", "i", "em", "strong", "u", "s", "span", "small", "big", "sup", "sub", "mark", "font", "a", "q", "code"}
_TW_LINK_MACROS = {"link", "button", "linkreplace", "linkappend", "linkprepend", "choice", "click", "actions",
                   "link-goto", "link-reveal", "link-repeat", "link-reveal-goto", "link-undo", "link-rerun",
                   "link-show", "cycling-link", "seq-link", "dropdown"}
_TW_INLINE_MACROS = {"print", "=", "-", "upper", "lower", "capitalize"}
_TW_SKIP_PASSAGES = {"StoryInit", "PassageReady", "PassageDone", "StoryInterface", "StoryShare", "StoryData",
                     "StoryTitle", "StorySettings"}


class _Runs:
    """يجمع مقاطع النص: raw (يبقى كما هو) أو text (يُترجم) أو fn (رابط/وسم يُعاد بناؤه بالترجمة)."""
    def __init__(self):
        self.segs = []
        self.buf = []

    def ch(self, s):
        self.buf.append(s)

    def flush(self):
        if not self.buf:
            return
        run = "".join(self.buf)
        self.buf = []
        core = run.strip()
        if core and looks_translatable(core):
            lead = run[:len(run) - len(run.lstrip())]
            trail = run[len(run.rstrip()):]
            if lead:
                self.segs.append(("raw", lead))
            self.segs.append(("text", core))
            if trail:
                self.segs.append(("raw", trail))
        else:
            self.segs.append(("raw", run))

    def raw(self, s):
        self.flush()
        self.segs.append(("raw", s))

    def fn(self, label, build):
        """مقطع قابل للترجمة داخل بنية (رابط/وسيط ماكرو): build(النص) يعيد الشكل النهائي."""
        self.flush()
        if label.strip() and looks_translatable(label):
            self.segs.append(("fn", label, build))
        else:
            self.segs.append(("raw", build(label)))

    def done(self):
        self.flush()
        return self.segs


def _segs_items(segs):
    return [s[1] for s in segs if s[0] in ("text", "fn")]


def _segs_join(segs, tr):
    """tr: قائمة الترجمات بالترتيب (None = اترك الأصل)."""
    out, k = [], 0
    for s in segs:
        if s[0] == "raw":
            out.append(s[1])
        else:
            t = tr[k] if k < len(tr) else None
            k += 1
            if s[0] == "text":
                out.append(t if t is not None else s[1])
            else:
                out.append(s[2](t if t is not None else s[1]))
    return "".join(out)


def _first_literal(raw, r):
    """في ماكرو رابط: يجعل أول نص بين علامتي تنصيص قابلاً للترجمة."""
    m = re.search(r'"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\'', raw)
    if not m:
        r.raw(raw)
        return
    q = '"' if m.group(1) is not None else "'"
    val = m.group(1) if m.group(1) is not None else m.group(2)
    pre, post = raw[:m.start()], raw[m.end():]
    r.raw(pre)
    r.fn(val, lambda t, q=q: q + t.replace(q, "\\" + q) + q)
    r.raw(post)


def _twine_link(inner, r):
    """[[نص|هدف]] و[[نص->هدف]] و[[هدف<-نص]] و[[هدف]]: يُترجم النص ويبقى الهدف."""
    link, setter = (inner.split("][", 1) + [None])[:2] if "][" in inner else (inner, None)
    tail = ("][" + setter if setter is not None else "") + "]]"
    if "|" in link:
        label, target = link.split("|", 1)
        r.fn(label, lambda t: "[[" + t + "|" + target + tail)
    elif "->" in link:
        label, target = link.rsplit("->", 1)
        r.fn(label, lambda t: "[[" + t + "->" + target + tail)
    elif "<-" in link:
        target, label = link.split("<-", 1)
        r.fn(label, lambda t: "[[" + target + "<-" + t + tail)
    else:
        r.fn(link, lambda t: "[[" + (link if t == link else t + "|" + link) + tail)


def _balanced(s, i, open_, close):
    depth, j, q = 0, i, None
    while j < len(s):
        c = s[j]
        if q:
            if c == "\\":
                j += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == open_:
            depth += 1
        elif c == close:
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return len(s)


def twine_segments(src):
    r = _Runs()
    i, n = 0, len(src)
    low = src.lower()
    while i < n:
        c = src[i]
        two = src[i:i + 2]
        if two == "/*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            r.raw(src[i:j]); i = j; continue
        if two == "/%":
            j = src.find("%/", i + 2)
            j = n if j < 0 else j + 2
            r.raw(src[i:j]); i = j; continue
        if src.startswith("<!--", i):
            j = src.find("-->", i + 4)
            j = n if j < 0 else j + 3
            r.raw(src[i:j]); i = j; continue
        if low.startswith("<<script", i) or low.startswith("<script", i) or low.startswith("<style", i):
            end = "<</script>>" if low.startswith("<<script", i) else ("</script>" if low.startswith("<script", i) else "</style>")
            j = low.find(end, i)
            j = n if j < 0 else j + len(end)
            r.raw(src[i:j]); i = j; continue
        if two == "<<":
            j = src.find(">>", i + 2)
            j = n if j < 0 else j + 2
            raw = src[i:j]
            name = re.match(r"<<\s*/?\s*([\w=\-]*)", raw).group(1).lower()
            if name in _TW_INLINE_MACROS:
                r.ch(raw)
            elif name in _TW_LINK_MACROS and not raw.startswith("<</"):
                inner_link = re.search(r"\[\[(.*?)\]\]", raw)
                if inner_link:
                    r.raw(raw[:inner_link.start()])
                    _twine_link(inner_link.group(1), r)
                    r.raw(raw[inner_link.end():])
                else:
                    _first_literal(raw, r)
            else:
                r.raw(raw)
            i = j
            continue
        if two == "[[":
            j = src.find("]]", i + 2)
            if j < 0:
                r.raw(src[i:]); break
            _twine_link(src[i + 2:j], r)
            i = j + 2
            continue
        m = re.match(r"\((?:[\w-]+):", src[i:i + 40]) if c == "(" else None
        if m:  # ماكرو Harlowe
            j = _balanced(src, i, "(", ")")
            raw = src[i:j]
            name = raw[1:raw.index(":")].lower()
            if name in _TW_LINK_MACROS:
                _first_literal(raw, r)
            elif name in ("print",):
                r.ch(raw); i = j; continue
            else:
                r.raw(raw)
            i = j
            continue
        if c == "<":
            m = re.match(r"</?([A-Za-z][\w-]*)[^<>]*>", src[i:i + 400])
            if m:
                if m.group(1).lower() in _INLINE_TAGS:
                    r.ch(m.group(0))
                else:
                    r.raw(m.group(0))
                i += len(m.group(0))
                continue
        if c in "[]" or c == "\n":
            r.raw(c); i += 1; continue
        m = re.match(r"\|[\w-]+>|<[\w-]+\||@@[#.\w-]*;|@@", src[i:i + 60]) if c in "|<@" else None
        if m:
            r.raw(m.group(0)); i += len(m.group(0)); continue
        r.ch(c)
        i += 1
    return r.done()


_TW2_RE = re.compile(r'(<tw-passagedata\b[^>]*>)(.*?)(</tw-passagedata>)', re.S)
_TW1_RE = re.compile(r'(<div\s+tiddler="[^"]*"[^>]*>)(.*?)(</div>)', re.S)
TWINE_RTL_CSS = ('<style id="arabizer-rtl">tw-story,tw-passage,tw-sidebar,#story,#passages,.passage,#ui-bar,'
                 '#ui-dialog-body,.macro-linkreplace{direction:rtl;text-align:right;}</style>')


def _attr(tag, name):
    m = re.search(r'\b%s="([^"]*)"' % name, tag)
    return html_unescape(m.group(1)) if m else ""


def html_unescape(s):
    import html
    return html.unescape(s)


class TwineHandler(Handler):
    name = "Twine (SugarCube / Harlowe)"

    def _passages(self, txt):
        v1 = "<tw-storydata" not in txt
        rx = _TW1_RE if v1 else _TW2_RE
        for m in rx.finditer(txt):
            tag = m.group(1)
            pname = _attr(tag, "tiddler" if v1 else "name")
            tags = set(_attr(tag, "tags").split())
            if pname in _TW_SKIP_PASSAGES or tags & {"script", "stylesheet", "Twine.private", "annotation"}:
                continue
            body = html_unescape(m.group(2))
            if v1:
                body = body.replace("\\n", "\n").replace("\\t", "\t").replace("\\s", "\\")
            yield m, body, v1

    def extract(self, path):
        txt, _ = _read_text(path)
        out = []
        for pi, (m, body, v1) in enumerate(self._passages(txt)):
            for k, t in enumerate(_segs_items(twine_segments(body))):
                out.append(("%d.%d" % (m.start(), k), t))
        return out

    def write(self, path, out_path, tr):
        import html
        txt, bom = _read_text(path)
        parts, last = [], 0
        for m, body, v1 in list(self._passages(txt)):
            segs = twine_segments(body)
            n = len(_segs_items(segs))
            trl = [tr.get("%d.%d" % (m.start(), k)) for k in range(n)]
            if not any(x is not None for x in trl):
                continue
            nb = _segs_join(segs, trl)
            if v1:
                nb = nb.replace("\\", "\\s").replace("\n", "\\n").replace("\t", "\\t")
            parts.append(txt[last:m.start(2)])
            parts.append(html.escape(nb, quote=True))
            last = m.end(2)
        parts.append(txt[last:])
        out = "".join(parts)
        if "arabizer-rtl" not in out:
            out = re.sub(r"(</head>)", TWINE_RTL_CSS + r"\1", out, count=1, flags=re.I)
        _write_text(out_path, out, bom)


def is_twine_html(path):
    try:
        with open(path, "rb") as fh:
            head = fh.read(4 * 1024 * 1024)
        return b"<tw-storydata" in head or (b'id="storeArea"' in head and b"tiddler=" in head)
    except OSError:
        return False


# ---------- TyranoScript (‎.ks‎) ----------
_TY_TEXT_ATTR = {"glink": "text", "ptext": "text", "mtext": "text", "dialog": "text", "chara_new": "jname",
                 "button": "hint", "glyph": None}


def tyrano_segments(line):
    r = _Runs()
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if c == "[":
            j = line.find("]", i)
            if j < 0:
                r.raw(line[i:]); break
            tag = line[i:j + 1]
            m = re.match(r"\[\s*([\w-]+)", tag)
            name = m.group(1).lower() if m else ""
            if re.fullmatch(r"\[(l|r|p|cm|er|heart)\]", tag, re.I):
                r.ch(tag)  # وسوم داخل الجملة: تبقى محمية
            elif _TY_TEXT_ATTR.get(name):
                am = re.search(r'\b%s\s*=\s*("([^"]*)"|\'([^\']*)\'|([^\s\]]+))' % _TY_TEXT_ATTR[name], tag)
                if am:
                    val = am.group(2) if am.group(2) is not None else (am.group(3) if am.group(3) is not None else am.group(4))
                    a = _TY_TEXT_ATTR[name]
                    r.raw(tag[:am.start()])
                    r.fn(val, lambda t, a=a: '%s="%s"' % (a, t.replace('"', "'")))
                    r.raw(tag[am.end():])
                else:
                    r.raw(tag)
            else:
                r.raw(tag)
            i = j + 1
            continue
        r.ch(c)
        i += 1
    return r.done()


class TyranoHandler(Handler):
    name = "TyranoScript"

    def _lines(self, txt):
        """يعيد (رقم السطر، المقاطع) للأسطر التي فيها نص."""
        block = None
        for no, line in enumerate(txt.split("\n")):
            s = line.strip()
            low = s.lower()
            if block:
                if re.match(r"^[\[@]\s*end%s\b" % block, low):
                    block = None
                continue
            m = re.match(r"^[\[@]\s*(iscript|html)\b", low)
            if m:
                block = "script" if m.group(1) == "iscript" else "html"
                continue
            if not s or s[0] in ";*@#":
                continue
            segs = tyrano_segments(line)
            if _segs_items(segs):
                yield no, segs

    def extract(self, path):
        txt, _ = _read_text(path)
        out = []
        for no, segs in self._lines(txt):
            for k, t in enumerate(_segs_items(segs)):
                out.append(("%d.%d" % (no, k), t))
        return out

    def write(self, path, out_path, tr):
        txt, bom = _read_text(path)
        lines = txt.split("\n")
        for no, segs in list(self._lines(txt)):
            n = len(_segs_items(segs))
            trl = [tr.get("%d.%d" % (no, k)) for k in range(n)]
            if any(x is not None for x in trl):
                lines[no] = _segs_join(segs, trl)
        _write_text(out_path, "\n".join(lines), bom)


# ---------- أرشيف Electron ‎app.asar‎ (قراءة واستبدال ملفات) ----------
def _asar_header(path):
    import struct
    with open(path, "rb") as fh:
        a, hsize = struct.unpack("<II", fh.read(8))
        hdr = fh.read(hsize)
    jlen = struct.unpack("<I", hdr[4:8])[0]
    return json.loads(hdr[8:8 + jlen].decode("utf-8")), 8 + hsize


def asar_files(path):
    """يعيد {المسار: (الإزاحة، الحجم)} لكل ملف داخل الأرشيف (عدا غير المحزوم)."""
    tree, base = _asar_header(path)
    out = {}

    def walk(node, pre):
        for name, v in (node.get("files") or {}).items():
            p = pre + name
            if "files" in v:
                walk(v, p + "/")
            elif not v.get("unpacked") and "offset" in v:
                out[p] = (base + int(v["offset"]), int(v["size"]))
    walk(tree, "")
    return out


def asar_read(path, rel):
    off, size = asar_files(path)[rel]
    with open(path, "rb") as fh:
        fh.seek(off)
        return fh.read(size)


def asar_replace(path, repl, log=print):
    """يعيد بناء الأرشيف مع استبدال ملفات: repl = {المسار: بايتات جديدة}."""
    import hashlib
    import struct
    tree, base = _asar_header(path)
    entries = []

    def walk(node, pre):
        for name, v in (node.get("files") or {}).items():
            p = pre + name
            if "files" in v:
                walk(v, p + "/")
            elif not v.get("unpacked") and "offset" in v:
                entries.append((int(v["offset"]), p, v))
    walk(tree, "")
    entries.sort(key=lambda e: e[0])
    tmp = path + ".arabizer_tmp"
    data_tmp = tmp + ".data"
    with open(path, "rb") as src, open(data_tmp, "wb") as dst:
        off = 0
        for old_off, p, v in entries:
            if p in repl:
                b = repl[p]
            else:
                src.seek(base + old_off)
                b = src.read(int(v["size"]))
            v["offset"] = str(off)
            v["size"] = len(b)
            if "integrity" in v or p in repl:
                bs = 4 * 1024 * 1024
                v["integrity"] = {"algorithm": "SHA256", "hash": hashlib.sha256(b).hexdigest(), "blockSize": bs,
                                  "blocks": [hashlib.sha256(b[k:k + bs]).hexdigest() for k in range(0, max(len(b), 1), bs)]}
            dst.write(b)
            off += len(b)
    js = json.dumps(tree, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    pad = (4 - len(js) % 4) % 4
    payload = struct.pack("<I", len(js)) + js + b"\x00" * pad
    hdr = struct.pack("<I", len(payload)) + payload
    with open(tmp, "wb") as o, open(data_tmp, "rb") as d:
        o.write(struct.pack("<II", 4, len(hdr)) + hdr)
        while True:
            chunk = d.read(1 << 20)
            if not chunk:
                break
            o.write(chunk)
    os.remove(data_tmp)
    os.replace(tmp, path)
    _asar_fix_plist(path, js)
    log("حُدّث الأرشيف %s (%d ملف)" % (os.path.basename(path), len(repl)))


def _asar_fix_plist(asar_path, header_json):
    """تطبيقات Electron على ماك قد تتحقق من بصمة الأرشيف في Info.plist: نحدّثها."""
    import hashlib
    import plistlib
    res = os.path.dirname(asar_path)
    plist = os.path.join(os.path.dirname(res), "Info.plist")
    if os.path.basename(res) != "Resources" or not os.path.isfile(plist):
        return
    try:
        with open(plist, "rb") as fh:
            pl = plistlib.load(fh)
        integ = pl.get("ElectronAsarIntegrity")
        key = "Resources/" + os.path.basename(asar_path)
        if isinstance(integ, dict) and key in integ:
            integ[key]["hash"] = hashlib.sha256(header_json).hexdigest()
            with open(plist, "wb") as fh:
                plistlib.dump(pl, fh)
    except Exception:  # noqa
        pass


class GodotTextHandler(Handler):
    """نصوص Godot النصية: مشاهد ‎.tscn/.tres‎ (text = "…")، وحوارات Dialogic ‎.dtl‎ و Dialogue Manager ‎.dialogue‎."""
    name = "Godot"
    PROP = re.compile(r'^(\s*(?:text|title|tooltip_text|placeholder_text|hint_tooltip|bbcode_text|dialog_text)\s*=\s*")'
                      r'((?:[^"\\]|\\.)*)("\s*)$')
    SPEAK = re.compile(r"^(\s*(?:-\s+)?(?:[\w\u00C0-\uFFFF .'-]{1,40}:\s+)?)(.+?)(\s*)$")

    def _items(self, txt, ext):
        for no, line in enumerate(txt.split("\n")):
            if ext in (".tscn", ".tres"):
                m = self.PROP.match(line)
                if m and m.group(2).strip():
                    val = m.group(2).replace('\\"', '"').replace("\\n", "\n")
                    yield no, m.group(1), val, m.group(3), True
            else:  # .dtl / .dialogue: سطر حوار «الاسم: النص» أو خيار «- النص»
                s = line.strip()
                if not s or s.startswith(("#", "[", "~", "=>", "if ", "elif ", "else", "do ", "set ", "jump ",
                                          "label ", "join ", "leave ", "import ", "using ", "%", "{")):
                    continue
                m = self.SPEAK.match(line)
                if m and re.search(r"[^\W\d_]{2,}", m.group(2)):
                    yield no, m.group(1), m.group(2), m.group(3), False

    def extract(self, path):
        txt, _ = _read_text(path)
        ext = os.path.splitext(path)[1].lower()
        return [("%d" % no, val) for no, _, val, _, _ in self._items(txt, ext) if looks_translatable(val)]

    def write(self, path, out_path, tr):
        txt, bom = _read_text(path)
        ext = os.path.splitext(path)[1].lower()
        lines = txt.split("\n")
        for no, pre, val, post, quoted in list(self._items(txt, ext)):
            t = tr.get("%d" % no)
            if t is None:
                continue
            if quoted:
                t = t.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
            lines[no] = pre + t + post
        _write_text(out_path, "\n".join(lines), bom)


def handler_for(path):
    base = os.path.basename(path)
    ext = os.path.splitext(base)[1].lower()
    if ext in (".tscn", ".tres", ".dtl", ".dialogue"):
        return GodotTextHandler()
    if ext == ".locres":
        return LocresHandler()
    if ext == ".json":
        return RpgMakerHandler() if RPGM_FILES.match(base) else JsonHandler()
    if ext in (".csv", ".tsv"):
        return CsvHandler()
    if ext in (".po", ".pot"):
        return PoHandler()
    if ext in (".xml", ".resx"):
        return XmlHandler()
    if ext == ".rpy":
        return RenPyHandler()
    if ext in (".rxdata", ".rvdata", ".rvdata2"):
        return RgssHandler() if RGSS_FILES.match(base) else None
    if ext in (".html", ".htm"):
        return TwineHandler() if is_twine_html(path) else None
    if ext == ".ks":
        return TyranoHandler()
    if ext in (".qsp", ".gam"):
        return QspHandler()
    if ext in (".ini", ".properties", ".cfg", ".lang"):
        return KvHandler()
    if ext == ".txt":
        txt, _ = _read_text(path)
        lines = [l for l in txt.splitlines() if l.strip() and not l.strip().startswith(("//", "#", ";"))]
        if lines and sum(1 for l in lines if _KV_SPLIT.search(l)) >= len(lines) * 0.5:
            return KvHandler()
        return TxtLinesHandler()
    return None


def collect_files(inputs, out_dir=None):
    files = []
    for p in inputs:
        p = os.path.abspath(p)
        if os.path.isfile(p):
            files.append((p, os.path.dirname(p)))
        elif os.path.isdir(p):
            for root, dirs, names in os.walk(p):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("arabized_output", "__pycache__", "node_modules")
                           and not (out_dir and os.path.abspath(os.path.join(root, d)) == os.path.abspath(out_dir))]
                for n in names:
                    if os.path.splitext(n)[1].lower() in SUPPORTED_EXT and not n.endswith(".arabizer.json"):
                        fp = os.path.join(root, n)
                        if os.path.getsize(fp) < 50 * 1024 * 1024:
                            files.append((fp, p))
    return files


# =====================================================================
# 6) الترجمة الآلية
# =====================================================================
DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "openai": "gpt-4o-mini"}


_NOWIN = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW


def _curl(args, timeout):
    import subprocess
    import shutil
    exe = shutil.which("curl") or shutil.which("curl.exe")
    if not exe:
        raise RuntimeError("no curl")
    r = subprocess.run([exe, "-sS", "-L", "--fail"] + args, capture_output=True, timeout=timeout, creationflags=_NOWIN)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip() or "curl failed")
    return r.stdout


def _http_raw(url, body=None, headers=None, timeout=120):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = dict(headers or {})
    hdrs["User-Agent"] = "GameArabizer/" + VERSION
    if data is not None:
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError:
        raise
    except Exception as e:  # SSL / شهادات / بروكسي -> نجرب curl الخاص بالنظام
        args = []
        for k, v in hdrs.items():
            args += ["-H", "%s: %s" % (k, v)]
        if data is not None:
            args += ["--data-binary", data.decode("utf-8")]
        try:
            return _curl(args + [url], timeout)
        except Exception:  # noqa
            raise e


def _http(url, body=None, headers=None, timeout=120):
    return json.loads(_http_raw(url, body, headers, timeout).decode("utf-8"))


def download(url, dest, progress=None, timeout=60, curl_timeout=3600):
    """تحميل ملف مع شريط تقدم، مع curl كبديل."""
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    tmp = dest + ".part"
    try:
        hd = {"User-Agent": "GameArabizer/" + VERSION}
        if "f95zone.to" in url:
            hd = {"User-Agent": BROWSER_UA, "Referer": "https://f95zone.to/",
                  "Accept": ("image/gif,image/webp;q=0.9,*/*;q=0.5" if url.lower().split("?")[0].endswith(".gif")
                             else "image/webp,image/png,image/jpeg,image/*;q=0.8")}
            if _f95_cookie():
                hd["Cookie"] = _f95_cookie()
        req = urllib.request.Request(url, headers=hd)
        with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            got = 0
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                if progress:
                    progress(got, total)
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403, 406, 429, 503):
            raise
        ref = "%s://%s/" % urllib.parse.urlparse(url)[:2]
        req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA, "Referer": ref,
                                                   "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
                f.write(r.read())
        except Exception:  # noqa
            _curl(["--retry", "2", "-A", BROWSER_UA, "-e", ref, "-o", tmp, url], curl_timeout)
    except Exception:  # noqa
        _curl(["--retry", "2", "-A", BROWSER_UA, "-o", tmp, url], curl_timeout)
    os.replace(tmp, dest)
    _fix_avif(dest)
    return dest


def _is_animated(path):
    """هل الملف صورة متحركة فيها أكثر من إطار؟"""
    try:
        with open(path, "rb") as f:
            h = f.read(64)
        if not (h[:6] in (b"GIF87a", b"GIF89a") or (h[:4] == b"RIFF" and h[8:12] == b"WEBP" and b"ANIM" in
                                                                   open(path, "rb").read(4096))):
            return False
        from PySide6 import QtGui
        r = QtGui.QImageReader(path)
        return r.supportsAnimation() and r.imageCount() != 1
    except Exception:  # noqa
        return False


def _is_avif(path):
    try:
        with open(path, "rb") as f:
            h = f.read(16)
        return h[4:8] == b"ftyp" and h[8:12] in (b"avif", b"avis")
    except OSError:
        return False


def _fix_avif(path):
    """بعض المواقع (مثل F95zone) ترسل الصور بصيغة AVIF التي لا يعرضها البرنامج: نحوّلها إلى JPEG في مكانها."""
    if not _is_avif(path):
        return path
    import subprocess
    import shutil
    out = path + ".conv.jpg"
    try:
        if sys.platform == "darwin" and shutil.which("sips"):
            subprocess.run(["sips", "-s", "format", "jpeg", path, "--out", out], capture_output=True, timeout=60)
        if not os.path.isfile(out):
            try:
                from PIL import Image
                try:
                    import pillow_avif  # noqa: F401
                except Exception:  # noqa
                    pass
                Image.open(path).convert("RGB").save(out, "JPEG", quality=92)
            except Exception:  # noqa
                ff = shutil.which("ffmpeg")
                if ff:
                    subprocess.run([ff, "-y", "-loglevel", "error", "-i", path, out], capture_output=True,
                                   timeout=60, creationflags=_NOWIN)
        if os.path.isfile(out) and os.path.getsize(out) > 500:
            os.replace(out, path)
    except Exception:  # noqa
        pass
    finally:
        if os.path.exists(out):
            try:
                os.remove(out)
            except OSError:
                pass
    return path


# =====================================================================
# 6a) خدمات الترجمة المدعومة
# =====================================================================
# kind: google | ms_free | ms | deepl | anthropic | oai
PROVIDER_SPECS = {
    "google":     dict(name="Google Translate", group="مجاني بدون مفتاح", kind="google", key=False,
                       desc="مجاني وسريع، جودة جيدة للنصوص القصيرة."),
    "ms_free":    dict(name="Microsoft Translator (مجاني)", group="مجاني بدون مفتاح", kind="ms_free", key=False,
                       desc="مجاني عبر خدمة متصفح Edge. جودة جيدة للعربية. غير رسمي وقد يتوقف أحياناً."),
    "anthropic":  dict(name="Claude (Anthropic)", group="ذكاء اصطناعي", kind="anthropic", key=True,
                       model="claude-haiku-5-5", url="https://console.anthropic.com/",
                       desc="أفضل جودة للحوارات والسياق. مدفوع حسب الاستخدام."),
    "openai":     dict(name="OpenAI (ChatGPT)", group="ذكاء اصطناعي", kind="oai", key=True,
                       base="https://api.openai.com/v1", url="https://platform.openai.com/api-keys",
                       desc="جودة ممتازة. مدفوع حسب الاستخدام."),
    "deepseek":   dict(name="DeepSeek", group="ذكاء اصطناعي", kind="oai", key=True,
                       base="https://api.deepseek.com", model="deepseek-flash",
                       url="https://platform.deepseek.com/api_keys",
                       desc="جودة جيدة جداً وسعر منخفض جداً."),
    "gemini":     dict(name="Google Gemini", group="ذكاء اصطناعي", kind="oai", key=True,
                       base="https://generativelanguage.googleapis.com/v1beta/openai", model="gemini-flash-latest",
                       url="https://aistudio.google.com/apikey",
                       desc="جودة ممتازة، وفيه حصة استخدام مجانية يومية."),
    "openrouter": dict(name="OpenRouter (مئات النماذج)", group="ذكاء اصطناعي", kind="oai", key=True,
                       base="https://openrouter.ai/api/v1", model="openrouter/auto", url="https://openrouter.ai/keys",
                       desc="مفتاح واحد لمئات النماذج، ومنها نماذج مجانية."),
    "groq":       dict(name="Groq", group="ذكاء اصطناعي", kind="oai", key=True,
                       base="https://api.groq.com/openai/v1", url="https://console.groq.com/keys",
                       desc="سريع جداً، وفيه حصة مجانية."),
    "github":     dict(name="GitHub Models (مع اشتراك Copilot)", group="ذكاء اصطناعي", kind="oai", key=True,
                       base="https://models.github.ai/inference", model="openai/gpt-4.1-mini",
                       url="https://github.com/settings/personal-access-tokens/new",
                       desc="نماذج GPT وغيرها بمفتاح GitHub (صلاحية models:read). مجاني بحدود يومية، وتزيد مع اشتراك Copilot."),
    "cerebras":   dict(name="Cerebras", group="ذكاء اصطناعي", kind="oai", key=True,
                       base="https://api.cerebras.ai/v1", model="gpt-oss-120b", url="https://cloud.cerebras.ai/",
                       desc="سريع جداً، وفيه حصة مجانية يومية كبيرة."),
    "mistral":    dict(name="Mistral", group="ذكاء اصطناعي", kind="oai", key=True,
                       base="https://api.mistral.ai/v1", model="mistral-small-latest",
                       url="https://console.mistral.ai/api-keys", desc="نماذج أوروبية جيدة وأسعار مناسبة."),
    "xai":        dict(name="xAI Grok", group="ذكاء اصطناعي", kind="oai", key=True,
                       base="https://api.x.ai/v1", url="https://console.x.ai/", desc="نماذج Grok."),
    "deepl":      dict(name="DeepL", group="خدمات ترجمة رسمية", kind="deepl", key=True,
                       url="https://www.deepl.com/your-account/keys",
                       desc="ترجمة احترافية. الخطة المجانية 500 ألف حرف شهرياً."),
    "ms":         dict(name="Microsoft Azure Translator", group="خدمات ترجمة رسمية", kind="ms", key=True, region=True,
                       url="https://portal.azure.com/", desc="الرسمي من مايكروسوفت. مليونا حرف مجاناً شهرياً."),
    "ollama":     dict(name="Ollama (على جهازك)", group="محلي بدون إنترنت", kind="oai", key=False,
                       base="http://127.0.0.1:11434/v1", url="https://ollama.com/download", model="gemma3:4b",
                       desc="مجاني تماماً ويعمل على جهازك بدون إنترنت. يحتاج جهازاً قوياً."),
    "lmstudio":   dict(name="LM Studio (على جهازك)", group="محلي بدون إنترنت", kind="oai", key=False,
                       base="http://localhost:1234/v1", url="https://lmstudio.ai",
                       desc="مجاني ويعمل على جهازك. شغّل الخادم المحلي من داخل LM Studio."),
    "custom":     dict(name="خدمة أخرى متوافقة مع OpenAI", group="محلي بدون إنترنت", kind="oai", key=False,
                       base="", desc="أي خدمة تدعم صيغة OpenAI: ضع عنوانها ومفتاحها إن وُجد."),
}
_MODEL_PREF = ["flash", "mini", "haiku", "small", "instant", "lite", "turbo", "8b", "7b", "9b", "12b", "14b"]
_MODEL_SKIP = re.compile(r"(embed|whisper|tts|dall|image|audio|moderation|realtime|transcri|search|rerank|guard|vision-exp)", re.I)


def provider_spec(p):
    return PROVIDER_SPECS.get(p) or PROVIDER_SPECS["google"]


def list_models(provider, api_key="", base_url=""):
    """يجلب قائمة النماذج المتاحة من الخدمة نفسها."""
    sp = provider_spec(provider)
    if sp["kind"] == "anthropic":
        r = _http("https://api.anthropic.com/v1/models?limit=100", None,
                  {"x-api-key": api_key, "anthropic-version": "2023-06-01"}, timeout=20)
        return [m["id"] for m in r.get("data", [])]
    if sp["kind"] != "oai":
        return []
    base = (base_url or sp.get("base") or "").rstrip("/")
    h = {"Authorization": "Bearer " + api_key} if api_key else {}
    if provider == "github":
        r = _http("https://models.github.ai/catalog/models", None, h, timeout=20)
        return [m.get("id") for m in (r if isinstance(r, list) else []) if isinstance(m, dict) and m.get("id")]
    r = _http(base + "/models", None, h, timeout=20)
    ids = [m.get("id") for m in (r.get("data") or r.get("models") or []) if isinstance(m, dict) and m.get("id")]
    return [i[len("models/"):] if i.startswith("models/") else i for i in ids]


def pick_model(ids):
    ids = [i for i in ids if not _MODEL_SKIP.search(i)]
    for p in _MODEL_PREF:
        for i in ids:
            if p in i.lower():
                return i
    return ids[0] if ids else ""


# ---------------- نماذج محلية: تثبيت Ollama وتحميل النموذج تلقائياً ----------------
OLLAMA_URL = "http://127.0.0.1:11434"
OLLAMA_DL = "https://github.com/ollama/ollama/releases/latest/download/"
OLLAMA_CATALOG = [  # (الاسم, الوصف, الحجم بالغيغابايت, الذاكرة المقترحة)
    ("gemma3:4b", "Gemma 3 — خفيف وسريع (يناسب Steam Deck)", 3.3, 8),
    ("qwen3:8b", "Qwen 3 — أقوى للعربية", 5.2, 16),
    ("gemma3:12b", "Gemma 3 — أعلى جودة (جهاز قوي)", 8.1, 24),
]
_OLLAMA_PROC = [None]


def total_ram_gb():
    try:
        if sys.platform == "darwin":
            import subprocess
            return int(subprocess.check_output(["sysctl", "-n", "hw.memsize"]).strip()) / 2 ** 30
        if os.name == "nt":
            import ctypes

            class M(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("m", ctypes.c_ulong), ("t", ctypes.c_ulonglong),
                            ("a", ctypes.c_ulonglong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                            ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ae", ctypes.c_ulonglong)]
            m = M()
            m.l = ctypes.sizeof(M)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.t / 2 ** 30
        for line in open("/proc/meminfo"):
            if line.startswith("MemTotal"):
                return int(line.split()[1]) / 2 ** 20
    except Exception:  # noqa
        pass
    return 8.0


def suggest_local_model():
    ram = total_ram_gb()
    best = OLLAMA_CATALOG[0][0]
    for name, _, _, need in OLLAMA_CATALOG:
        if ram + 0.5 >= need:
            best = name
    return best


def ollama_running():
    try:
        _http(OLLAMA_URL + "/api/version", timeout=2)
        return True
    except Exception:  # noqa
        return False


def ollama_models():
    try:
        return [m.get("name", "") for m in _http(OLLAMA_URL + "/api/tags", timeout=5).get("models", [])]
    except Exception:  # noqa
        return []


def _ollama_dir():
    return os.path.join(CACHE_DIR, "ollama")


def ollama_binary():
    import shutil
    for c in (shutil.which("ollama"), "/Applications/Ollama.app/Contents/Resources/ollama",
              "/usr/local/bin/ollama", "/opt/homebrew/bin/ollama",
              os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")):
        if c and os.path.isfile(c):
            return c
    d = _ollama_dir()
    if os.path.isdir(d):
        for r, _, names in os.walk(d):
            for n in names:
                if n in ("ollama", "ollama.exe"):
                    return os.path.join(r, n)
    return None


def _ollama_asset():
    import platform
    m = platform.machine().lower()
    arm = m in ("arm64", "aarch64")
    if sys.platform == "darwin":
        return "ollama-darwin.tgz"
    if os.name == "nt":
        return "ollama-windows-arm64.zip" if arm else "ollama-windows-amd64.zip"
    return "ollama-linux-arm64.tar.zst" if arm else "ollama-linux-amd64.tar.zst"


def _extract_any(arc, dest, log=print):
    import subprocess
    import shutil
    import tarfile
    import zipfile
    os.makedirs(dest, exist_ok=True)
    if arc.endswith(".zip"):
        zipfile.ZipFile(arc).extractall(dest)
        return
    if arc.endswith((".tgz", ".tar.gz")):
        with tarfile.open(arc) as t:
            t.extractall(dest)
        return
    # tar.zst
    for cmd in (["tar", "--zstd", "-xf", arc, "-C", dest], ["tar", "-I", "zstd", "-xf", arc, "-C", dest]):
        try:
            if subprocess.run(cmd, capture_output=True, creationflags=_NOWIN).returncode == 0:
                return
        except Exception:  # noqa
            pass
    if shutil.which("zstd"):
        tmp = arc[:-4]
        if subprocess.run(["zstd", "-d", "-f", arc, "-o", tmp], capture_output=True).returncode == 0:
            with tarfile.open(tmp) as t:
                t.extractall(dest)
            os.remove(tmp)
            return
    log("تثبيت أداة فك zstd ...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "zstandard"],
                   capture_output=True, creationflags=_NOWIN)
    import zstandard
    with open(arc, "rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as rd:
        with tarfile.open(fileobj=rd, mode="r|") as t:
            t.extractall(dest)


def ollama_install(progress=None, log=print):
    asset = _ollama_asset()
    log("تحميل Ollama (%s) ..." % asset)
    arc = download(OLLAMA_DL + asset, os.path.join(CACHE_DIR, "downloads", asset), progress)
    log("فك ضغط Ollama ...")
    _extract_any(arc, _ollama_dir(), log)
    try:
        os.remove(arc)
    except OSError:
        pass
    b = ollama_binary()
    if not b:
        raise RuntimeError("تعذر العثور على Ollama بعد التثبيت")
    if os.name != "nt":
        os.chmod(b, 0o755)
    return b


def ollama_start(binary, log=print):
    import subprocess
    if ollama_running():
        return True
    if sys.platform == "darwin" and binary.startswith("/Applications/Ollama.app"):
        subprocess.Popen(["open", "-g", "-a", "Ollama"])
    else:
        env = os.environ.copy()
        env["OLLAMA_HOST"] = "127.0.0.1:11434"
        _OLLAMA_PROC[0] = subprocess.Popen([binary, "serve"], env=env, stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL, creationflags=_NOWIN)
    for _ in range(60):
        if ollama_running():
            log("✔ Ollama يعمل")
            return True
        time.sleep(0.5)
    raise RuntimeError("لم يبدأ Ollama")


def ollama_stop():
    p = _OLLAMA_PROC[0]
    if p is not None and p.poll() is None:
        p.terminate()


def ollama_pull(model, progress=None, log=print, stop=None):
    log("تحميل النموذج %s ..." % model)
    req = urllib.request.Request(OLLAMA_URL + "/api/pull", data=json.dumps({"model": model, "stream": True}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3600) as r:
        for raw in r:
            if stop is not None and stop.is_set():
                raise RuntimeError("أُوقف التحميل")
            try:
                ev = json.loads(raw.decode("utf-8"))
            except ValueError:
                continue
            if ev.get("error"):
                raise RuntimeError(ev["error"])
            if progress and ev.get("total"):
                progress(int(ev.get("completed") or 0), int(ev["total"]))
            if ev.get("status") == "success":
                log("✔ النموذج %s جاهز" % model)
                return True
    return model in ollama_models() or (model + ":latest") in ollama_models()


def ensure_local_model(model, progress=None, log=print, stop=None):
    """يثبّت Ollama ويشغّله ويحمّل النموذج عند الحاجة. آمن للاستدعاء المتكرر."""
    model = model or suggest_local_model()
    if not ollama_running():
        b = ollama_binary() or ollama_install(progress, log)
        ollama_start(b, log)
    have = ollama_models()
    if model not in have and (model + ":latest") not in have:
        ollama_pull(model, progress, log, stop)
    return model


def local_status(model):
    """حالة مختصرة للعرض في الإعدادات."""
    if not ollama_running():
        return "installed" if ollama_binary() else "missing"
    have = ollama_models()
    return "ready" if (model in have or model + ":latest" in have) else "no_model"


class RateLimited(RuntimeError):
    """الخدمة أوقفت الطلبات مؤقتاً لكثرتها (HTTP 429)."""


_GOOGLE_BLOCK = {"until": 0.0, "wait": 60.0}


def friendly_error(e):
    """رسالة خطأ مفهومة بالعربية بدل رسائل الشبكة التقنية."""
    t = str(e)
    if isinstance(e, RateLimited) or "429" in t or "Too Many" in t or "google_429" in t:
        return ("الخدمة أوقفت الطلبات مؤقتاً لكثرتها (تعود خلال دقائق). "
                "البرنامج يكمل بخدمة Microsoft المجانية تلقائياً حتى تعود.")
    if "401" in t or "403" in t or "Unauthorized" in t or "Forbidden" in t:
        return "المفتاح (API) غير صحيح أو انتهت صلاحيته. تأكد منه في الإعدادات."
    if "402" in t or "insufficient" in t.lower() or "quota" in t.lower() or "billing" in t.lower():
        return "انتهى رصيد الحساب في هذه الخدمة. اشحن الرصيد أو اختر خدمة أخرى."
    if "timed out" in t or "timeout" in t.lower() or "URLError" in t or "Name or service" in t or "nodename" in t:
        return "تعذر الاتصال بالخدمة. تأكد من اتصالك بالإنترنت ثم حاول مرة أخرى."
    return t


class Translator:
    def __init__(self, provider="google", api_key="", model="", base_url="", source_lang="auto", notes="", glossary=None,
                 region=""):
        g = []
        for x in glossary or []:
            if x and x[0] and str(x[0]).strip():
                g.append((str(x[0]).strip(), str(x[1] or "").strip(), bool(x[2]) if len(x) > 2 else False))
        self.glossary = sorted(g, key=lambda x: -len(x[0]))
        self._gre = [re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)", 0 if cs else re.I) for t, _, cs in self.glossary]
        self.provider = provider if provider in PROVIDER_SPECS else "google"
        self.spec = provider_spec(self.provider)
        self.kind = self.spec["kind"]
        self.api_key = api_key
        self.region = (region or "").strip()
        self.model = model or self.spec.get("model", "")
        self.base_url = (base_url or self.spec.get("base") or "https://api.openai.com/v1").rstrip("/")
        self._edge = (None, 0)
        self.source_lang = source_lang or "auto"
        self.notes = notes

    def _prompt(self):
        p = ("You are a professional video game localizer. Translate every string in the JSON array into natural "
             "Modern Standard Arabic suitable for video games (menus, dialogue, items). Keep it concise for UI text. "
             "Tokens like ⟦0⟧ or ⟦G0⟧ are placeholders/tags/fixed terms: keep each one exactly, in a sensible position. "
             "The strings are consecutive lines from the same game, in order: use the neighbouring lines as context "
             "for who is speaking, gender agreement, tone and pronouns, and keep every name and term consistent. "
             "Do not add explanations. Return ONLY a JSON array of strings with the same length and order.")
        if self.notes.strip():
            p += "\nGame context / glossary from the user:\n" + self.notes.strip()
        return p

    def _llm(self, masked):
        user = json.dumps(masked, ensure_ascii=False)
        if not self.model:
            self.model = pick_model(list_models(self.provider, self.api_key, self.base_url))
            if not self.model:
                raise RuntimeError("لم أجد نموذجاً متاحاً؛ اكتب اسم النموذج في الإعدادات")
        if self.kind == "anthropic":
            r = _http("https://api.anthropic.com/v1/messages", {
                "model": self.model, "max_tokens": 8000, "system": self._prompt(),
                "messages": [{"role": "user", "content": user}]},
                {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"})
            text = "".join(b.get("text", "") for b in r.get("content", []))
        else:
            h = {"Authorization": "Bearer " + self.api_key} if self.api_key else {}
            if self.provider == "openrouter":
                h.update({"HTTP-Referer": "https://github.com/game-arabizer", "X-Title": "Game Arabizer"})
            sysmsg = self._prompt() + (" /no_think" if self.model.startswith("qwen3") else "")
            body = {"model": self.model,
                    "messages": [{"role": "system", "content": sysmsg}, {"role": "user", "content": user}]}
            if self.provider == "gemini":
                body["reasoning_effort"] = "low"
            elif not re.search(r"(^o\d|gpt-5|reason)", self.model):
                body["temperature"] = 0.2
            r = _http(self.base_url + "/chat/completions", body, h, timeout=300)
            text = r["choices"][0]["message"].get("content") or ""
        m = re.search(r"\[.*\]", text, re.S)
        arr = json.loads(m.group(0)) if m else []
        if not isinstance(arr, list) or len(arr) != len(masked):
            raise ValueError("عدد النتائج لا يطابق المدخلات")
        return [str(x) for x in arr]

    def _google(self, s):
        if time.time() < _GOOGLE_BLOCK["until"]:
            raise RateLimited("google_429")
        url = ("https://translate.googleapis.com/translate_a/single?client=gtx&dt=t&tl=ar&sl=%s&q=%s"
               % (urllib.parse.quote(self.source_lang), urllib.parse.quote(s)))
        try:
            r = _http(url, timeout=30)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                # Google يوقف الطلبات مؤقتاً: ننتظر فترة تتضاعف (دقيقة ← 10 دقائق) ونستخدم بديلاً حتى تنتهي
                _GOOGLE_BLOCK["until"] = time.time() + _GOOGLE_BLOCK["wait"]
                _GOOGLE_BLOCK["wait"] = min(_GOOGLE_BLOCK["wait"] * 2, 600)
                raise RateLimited("google_429")
            raise
        _GOOGLE_BLOCK["wait"] = 60.0
        return "".join(seg[0] for seg in r[0] if seg and seg[0])

    def _google_one(self, masked, toks):
        m = masked.replace("\r\n", "\n").replace("\n", " ⟦L⟧ ")
        out = self._google(m)
        out = re.sub(r"\s*⟦\s*L\s*⟧\s*", "\n", out)
        return restore(out, toks)

    def _google_seg(self, masked, toks):
        """ترجمة مجزأة: نقسم النص عند الوسوم وفواصل الأسطر، نترجم القطع النصية فقط (على دفعات)
        ثم نعيد تركيبه. لا يمكن أن يضيع وسم لأن الوسوم لا تُرسل لـ Google أصلاً."""
        parts = re.split(r"(⟦[^⟧]*⟧|\r?\n)", masked)
        idx = [i for i, p in enumerate(parts) if re.search(r"[^\W\d_]", p)]
        if not idx:
            return restore(masked, toks)
        out = list(parts)
        groups, cur, size = [], [], 0
        for i in idx:
            ln = len(parts[i]) + 1
            if cur and (size + ln > 1500 or len(cur) >= 20):
                groups.append(cur)
                cur, size = [], 0
            cur.append(i)
            size += ln
        if cur:
            groups.append(cur)
        for grp in groups:
            got = None
            if len(grp) > 1:
                try:
                    lines = self._google("\n".join(parts[i].strip() for i in grp)).split("\n")
                    if len(lines) == len(grp):
                        got = lines
                except RateLimited:
                    raise
                except Exception:  # noqa
                    got = None
            if got is None:
                got = [self._google(parts[i].strip()) for i in grp]
            for i, t in zip(grp, got):
                p = parts[i]
                lead = p[:len(p) - len(p.lstrip())]
                trail = p[len(p.rstrip()):]
                out[i] = lead + t.strip() + trail
        return restore("".join(out), toks)

    def _google_all(self, items, progress, stop):
        """ترجمة Google على دفعات (عدة نصوص في طلب واحد) مع 4 خيوط متوازية."""
        from concurrent.futures import ThreadPoolExecutor
        result, errors, lock = {}, [], threading.Lock()
        batches, cur, size = [], [], 0
        for it in items:
            ln = len(it[1]) + 1
            if cur and (size + ln > 1800 or len(cur) >= 25):
                batches.append(cur)
                cur, size = [], 0
            cur.append(it)
            size += ln
        if cur:
            batches.append(cur)
        done = [0]

        def single(src, masked, toks):
            for attempt in range(3):
                try:
                    tr = self._google_one(masked, toks) if len(masked) <= 1800 else None
                    if tr is None:  # نص طويل أو ضاعت وسومه: نترجم أجزاءه النصية فقط ونبقي الوسوم مكانها
                        tr = self._google_seg(masked, toks)
                    if tr is None:
                        return src, None, "فُقد متغير/وسم أثناء الترجمة"
                    return src, tr, None
                except RateLimited as e:
                    return src, None, str(e)
                except Exception as e:  # noqa
                    err = str(e)
                    time.sleep(1.5 * (attempt + 1))
            return src, None, err

        def run(batch):
            if stop and stop.is_set():
                return
            outs = None
            if len(batch) > 1:
                try:
                    joined = "\n".join(m.replace("\r\n", "\n").replace("\n", " ⟦L⟧ ") for _, m, _ in batch)
                    lines = [l for l in self._google(joined).split("\n")]
                    if len(lines) == len(batch):
                        outs = []
                        for (src, _, toks), l in zip(batch, lines):
                            tr = restore(re.sub(r"\s*⟦\s*L\s*⟧\s*", "\n", l.strip()), toks)
                            outs.append((src, tr, None) if tr is not None else single(src, _m(batch, src), toks))
                except Exception:  # noqa
                    outs = None
            if outs is None:
                outs = [single(s, m, t) for s, m, t in batch]
            with lock:
                for src, tr, err in outs:
                    if tr is not None:
                        result[src] = tr
                    else:
                        errors.append((src, err))
                done[0] += len(batch)
                if progress:
                    progress(done[0], len(items))

        def _m(batch, src):
            for s, m, _ in batch:
                if s == src:
                    return m
        with ThreadPoolExecutor(max_workers=2) as ex:  # طلبان متوازيان فقط: أقل عرضة لإيقاف Google المؤقت
            list(ex.map(run, batches))
        return result, errors

    # ---------- خدمات الترجمة الآلية (مايكروسوفت / DeepL) ----------
    def _edge_token(self, force=False):
        tok, t = self._edge
        if force or not tok or time.time() - t > 480:
            tok = _http_raw("https://edge.microsoft.com/translate/auth", timeout=20).decode("utf-8").strip()
            self._edge = (tok, time.time())
        return tok

    def _ms_call(self, texts):
        q = "api-version=3.0&to=ar" + ("" if self.source_lang in ("", "auto") else "&from=" + self.source_lang)
        body = [{"Text": t} for t in texts]
        if self.kind == "ms_free":
            url = "https://api-edge.cognitive.microsofttranslator.com/translate?" + q
            try:
                r = _http(url, body, {"Authorization": "Bearer " + self._edge_token()}, timeout=60)
            except urllib.error.HTTPError as e:
                if e.code != 401:
                    raise
                r = _http(url, body, {"Authorization": "Bearer " + self._edge_token(True)}, timeout=60)
        else:
            h = {"Ocp-Apim-Subscription-Key": self.api_key}
            if self.region:
                h["Ocp-Apim-Subscription-Region"] = self.region
            r = _http("https://api.cognitive.microsofttranslator.com/translate?" + q, body, h, timeout=60)
        return [x["translations"][0]["text"] for x in r]

    def _deepl_call(self, texts):
        base = "https://api-free.deepl.com" if self.api_key.strip().endswith(":fx") else "https://api.deepl.com"
        body = {"text": texts, "target_lang": "AR"}
        if self.source_lang not in ("", "auto"):
            body["source_lang"] = self.source_lang.upper()
        r = _http(base + "/v2/translate", body, {"Authorization": "DeepL-Auth-Key " + self.api_key.strip()}, timeout=60)
        return [t["text"] for t in r["translations"]]

    def _mt_all(self, items, call, max_n, max_chars, progress, stop):
        from concurrent.futures import ThreadPoolExecutor
        result, errors, lock, done = {}, [], threading.Lock(), [0]
        batches, cur, size = [], [], 0
        for it in items:
            if cur and (len(cur) >= max_n or size + len(it[1]) > max_chars):
                batches.append(cur)
                cur, size = [], 0
            cur.append(it)
            size += len(it[1])
        if cur:
            batches.append(cur)

        def run(batch):
            if stop and stop.is_set():
                return
            outs, err = None, None
            for attempt in range(3):
                try:
                    outs = call([m for _, m, _ in batch])
                    break
                except Exception as e:  # noqa
                    err = str(e)
                    time.sleep(1.5 * (attempt + 1))
            with lock:
                for k, (src, _, toks) in enumerate(batch):
                    if outs is None or k >= len(outs):
                        errors.append((src, err or "فشل"))
                        continue
                    tr = restore(outs[k], toks)
                    if tr is None:
                        errors.append((src, "فُقد متغير/وسم أثناء الترجمة"))
                    else:
                        result[src] = tr
                done[0] += len(batch)
                if progress:
                    progress(done[0], len(items))
        with ThreadPoolExecutor(max_workers=3) as ex:
            list(ex.map(run, batches))
        return result, errors

    def _mask(self, text):
        masked, toks = protect(text)
        for i, rx in enumerate(self._gre):
            masked = rx.sub("⟦G%d⟧" % i, masked)
        return masked, toks

    def _unglos(self, s):
        def rep(m):
            i = int(m.group(1))
            if i >= len(self.glossary):
                return m.group(0)
            return self.glossary[i][1] or self.glossary[i][0]
        return re.sub(r"⟦\s*G\s*(\d+)\s*⟧", rep, s)

    def translate(self, texts, progress=None, stop=None):
        """يعيد dict: source -> translation (للناجح فقط) وقائمة الأخطاء."""
        res, errs = self._translate(texts, progress, stop)
        return {k: self._unglos(v) for k, v in res.items()}, errs

    def _translate(self, texts, progress=None, stop=None):
        result, errors = {}, []
        if self.provider == "ollama":
            self.model = ensure_local_model(self.model, None, lambda m: None, stop)
        items = [(t,) + self._mask(t) for t in texts]
        if self.kind == "google":
            result, errors = self._google_all(items, progress, stop)
            limited = [src for src, e in errors if e and "google_429" in e]
            if limited and not (stop and stop.is_set()):
                # البديل التلقائي: Microsoft المجاني يكمل ما رفضه Google مؤقتاً
                try:
                    alt = Translator("ms_free", source_lang=self.source_lang,
                                     glossary=list(self.glossary))
                    # نعرض تقدّم Microsoft أيضاً، وإلا بدا البرنامج متجمداً والشريط ممتلئ
                    alt_res, alt_errs = alt._translate(limited, progress, stop)
                    for src, tr in alt_res.items():
                        result[src] = alt._unglos(tr)
                    left = set(src for src, _ in alt_errs)
                    errors = [(src, e) for src, e in errors if src not in alt_res and (src in left or "google_429" not in (e or ""))]
                except Exception:  # noqa
                    pass
            return result, errors
        if self.kind in ("ms", "ms_free"):
            return self._mt_all(items, self._ms_call, 100, 20000, progress, stop)
        if self.kind == "deepl":
            return self._mt_all(items, self._deepl_call, 50, 25000, progress, stop)
        B = 10 if self.provider in ("ollama", "lmstudio", "custom") else 40
        for b in range(0, len(items), B):
            if stop and stop.is_set():
                break
            batch = items[b:b + B]
            for attempt in range(3):
                try:
                    outs = self._llm([m for _, m, _ in batch])
                    for (src, _, toks), o in zip(batch, outs):
                        tr = restore(o, toks)
                        if tr is None:
                            errors.append((src, "فُقد متغير/وسم أثناء الترجمة"))
                        else:
                            result[src] = tr
                    break
                except Exception as e:  # noqa
                    if attempt == 2:
                        errors.extend((src, str(e)) for src, _, _ in batch)
                    time.sleep(2 * (attempt + 1))
            if progress:
                progress(min(b + B, len(items)), len(items))
        return result, errors


# =====================================================================
# 7) المشروع: الملفات + ذاكرة الترجمة
# =====================================================================
ENGINE_PRESETS = {
    "unity": ("Unity (XUnity / TextMeshPro / I2)", "reshape_reverse"),
    "rpgmaker": ("RPG Maker MV / MZ", "reshape_reverse_lro"),
    "renpy": ("Ren'Py (مع config.rtl = True)", "none"),
    "godot4": ("Godot 4", "none"),
    "godot3": ("Godot 3", "reshape_reverse"),
    "unreal": ("Unreal Engine", "none"),
    "gamemaker": ("GameMaker / محركات قديمة", "reshape_reverse"),
    "qsp": ("QSP (Quest Soft Player)", "none"),
    "rgss": ("RPG Maker XP / VX / VX Ace", "reshape_reverse"),
    "twine": ("Twine (SugarCube / Harlowe)", "none"),
    "tyrano": ("TyranoScript / TyranoBuilder", "none"),
    "kirikiri": ("Kirikiri / KAG (吉里吉里)", "reshape_reverse"),
    "wolf": ("WOLF RPG Editor", "reshape_reverse"),
    "custom": ("مخصص", None),
}

RENPY_SETUP = """# ملف أضافه معرّب الألعاب: ضعه داخل مجلد game/
# يفعّل اتجاه اليمين لليسار وتشكيل الحروف المدمج في Ren'Py
init python:
    config.rtl = True

# ضع خطاً عربياً (مثل Cairo أو Noto Sans Arabic) داخل game/fonts/ ثم أزل علامة # من الأسطر التالية:
# define gui.text_font = "fonts/NotoSansArabic-Regular.ttf"
# define gui.name_text_font = "fonts/NotoSansArabic-Regular.ttf"
# define gui.interface_text_font = "fonts/NotoSansArabic-Regular.ttf"
"""


class Project:
    def __init__(self):
        self.files = []  # [{"path","root","handler","entries":[(id, src)]}]
        self.memory = {}  # source -> translation (منطقي، قبل المعالجة)

    def add(self, inputs, log=print):
        for path, root in collect_files(inputs):
            if any(f["path"] == path for f in self.files):
                continue
            h = handler_for(path)
            if not h:
                continue
            try:
                entries = h.extract(path)
            except Exception as e:  # noqa
                log("تخطي %s: %s" % (path, e))
                continue
            if entries:
                self.files.append({"path": path, "root": root, "handler": h, "entries": entries})
                log("%s  ←  %d نص  [%s]" % (path, len(entries), h.name))

    def sources(self):
        seen, out = set(), []
        for f in self.files:
            for _, s in f["entries"]:
                if s not in seen:
                    seen.add(s)
                    out.append(s)
        return out

    def missing(self):
        # ترجمة لا تحتوي أي حرف عربي (نُسخت كما هي) تُعدّ غير مترجمة، فتُترجم من جديد
        return [s for s in self.sources()
                if not self.memory.get(s) or (not has_arabic(self.memory[s]) and _has_words(s))
                or not code_intact(s, self.memory[s])]  # ترجمة غيّرت الكود: تُعاد

    def save_memory(self, path):
        _write_text(path, json.dumps({"app": "GameArabizer", "version": VERSION, "memory": self.memory},
                                     ensure_ascii=False, indent=1))

    def load_memory(self, path):
        txt, _ = _read_text(path)
        d = json.loads(txt)
        self.memory.update(d.get("memory", d))

    def export_csv(self, path):
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["original", "arabic"])
        for s in self.sources():
            w.writerow([s, self.memory.get(s, "")])
        _write_text(path, buf.getvalue(), bom=True)  # BOM ليفتح بالعربية في Excel

    def import_csv(self, path):
        txt, _ = _read_text(path)
        n = 0
        for i, row in enumerate(csv.reader(io.StringIO(txt))):
            if i == 0 and row[:1] == ["original"]:
                continue
            if len(row) >= 2 and row[1].strip():
                self.memory[row[0]] = row[1]
                n += 1
        return n

    def export(self, out_dir, mode, wrap=0, strip_harakat=False, keep_untranslated=True, log=print):
        written = 0
        has_rpy = False
        for f in self.files:
            if f.get("out"):
                out_path = f["out"]
            else:
                rel = os.path.relpath(f["path"], f["root"])
                if f["handler"].out_ext:
                    rel = os.path.splitext(rel)[0] + f["handler"].out_ext
                out_path = os.path.join(out_dir, rel)
            tr = {}
            for eid, src in f["entries"]:
                t = self.memory.get(src)
                if t and not code_intact(src, t):
                    t = None  # الترجمة غيّرت جزءاً من الكود: نترك النص الأصلي حتى لا تتعطل اللعبة
                if t:
                    tr[eid] = arabize(t, mode, wrap, strip_harakat)
            if not tr and not keep_untranslated:
                continue
            try:
                f["handler"].write(f["path"], out_path, tr)
                written += 1
                has_rpy = has_rpy or f["path"].lower().endswith(".rpy")
                log("✔ %s  (%d/%d مترجم)" % (out_path, len(tr), len(f["entries"])))
            except Exception as e:  # noqa
                log("✘ %s: %s" % (f["path"], e))
        if has_rpy and out_dir:
            _write_text(os.path.join(out_dir, "arabic_rtl_setup.rpy"), RENPY_SETUP)
        return written

    def in_place(self):
        return bool(self.files) and all(f.get("out") for f in self.files)


# =====================================================================
# 7b) التعريب بضغطة واحدة: كشف المحرك + التطبيق على اللعبة مع نسخة احتياطية
# =====================================================================
BACKUP_DIR = "_arabizer_backup"


def _walk_files(base, exts, skip=(), limit=3000):
    out = []
    for root, dirs, names in os.walk(base):
        dirs[:] = [d for d in dirs if d not in skip and d != BACKUP_DIR and not d.startswith(".")]
        for n in names:
            if os.path.splitext(n)[1].lower() in exts:
                out.append(os.path.join(root, n))
                if len(out) >= limit:
                    return out
    return sorted(out)


def detect_game(folder):
    """يعيد dict: engine, label, root, files, note"""
    f = os.path.abspath(folder)
    if f.endswith("_Data") or (f.endswith(".app") and not find_renpy_game_dir(f)):
        f = os.path.dirname(f)
    j = lambda *p: os.path.join(f, *p)  # noqa
    names = os.listdir(f) if os.path.isdir(f) else []

    def res(engine, files, note="", root=f):
        return {"engine": engine, "label": ENGINE_PRESETS[engine][0], "root": root, "files": files, "note": note}

    # --- Ren'Py (يشمل تطبيقات ماك .app) ---
    gdir = find_renpy_game_dir(f)
    if gdir:
        root = f
        if os.path.abspath(gdir) == f:  # اختار المستخدم مجلد game نفسه
            root = os.path.dirname(f)
            if os.path.basename(root) == "autorun":  # داخل تطبيق ماك
                root = os.path.dirname(os.path.dirname(os.path.dirname(root)))
        return dict(res("renpy", [], "", root=root), game_dir=gdir)
    # --- RPG Maker MV / MZ ---
    # قد توجد أكثر من نسخة من البيانات (نسخة ويندوز في www ونسخة داخل تطبيق الماك): نعرّبها كلها
    cands = [j("www", "data"), j("data"), f, j("Contents", "Resources", "app.nw", "www", "data"),
             j("Contents", "Resources", "app.nw", "data")]
    for n in names:
        if n.endswith(".app"):
            cands += [j(n, "Contents", "Resources", "app.nw", "www", "data"), j(n, "Contents", "Resources", "app.nw", "data")]
    found = []
    for d in cands:
        if os.path.isfile(os.path.join(d, "System.json")) and os.path.abspath(d) not in [os.path.abspath(x) for x in found]:
            found.append(d)
    if found:
        files = []
        for d in found:
            files += [os.path.join(d, n) for n in sorted(os.listdir(d)) if RPGM_FILES.match(n)]
        r = res("rpgmaker", files)
        r["data_dir"] = found[0]
        r["data_dirs"] = found
        return r
    # --- RPG Maker XP / VX / VX Ace ---
    r = detect_rgss(f, names)
    if r:
        return r
    # --- TyranoScript ---
    r = detect_tyrano(f, names)
    if r:
        return r
    # --- WOLF RPG Editor: نتعرف عليها ونضيفها للمكتبة (التعريب قيد البناء) ---
    if any(n.lower().endswith(".wolf") for n in names) or os.path.isfile(j("Data", "BasicData", "Game.dat")) \
            or os.path.isfile(j("Data", "BasicData", "CommonEvent.dat")):
        return res("wolf", [], "لعبة WOLF RPG Editor: تعريبها قيد البناء. أنشئ «تقرير مشكلة» لهذه اللعبة ليصلني شكل ملفاتها.")
    # --- Kirikiri / KAG ---
    r = detect_kirikiri(f, names)
    if r:
        return r
    # --- Twine (ملف HTML واحد) ---
    htmls = [j(n) for n in names if n.lower().endswith((".html", ".htm")) and os.path.isfile(j(n))]
    tw = [h for h in htmls if is_twine_html(h)]
    if tw:
        return res("twine", tw)
    # --- Unity ---
    is_unity = (os.path.isfile(j("UnityPlayer.dll")) or any(n.endswith("_Data") and os.path.isdir(j(n)) for n in names)
                or os.path.isdir(j("Contents", "Resources", "Data")) or os.path.isdir(j("BepInEx")))
    if is_unity:
        tdir = j("BepInEx", "Translation")
        files = _walk_files(tdir, {".txt"}) if os.path.isdir(tdir) else []
        files = [p for p in files if os.path.basename(os.path.dirname(p)).lower() in ("text", "translation") or "Text" in p]
        return res("unity", files, "")
    # --- Godot ---
    if os.path.isfile(j("project.godot")):
        return res("godot4", _walk_files(f, {".csv", ".po", ".pot"}, skip=(".godot", ".import", "addons")))
    r = detect_godot_pck(f, names) if not is_unity else None
    if r:
        return r
    # --- Unreal ---
    if any(n.endswith(".uproject") for n in names) or os.path.isdir(j("Engine")):
        loc = _walk_files(f, {".po"})
        if loc:
            return res("unreal", loc, "")
        r = detect_unreal_pak(f, names)
        if r:
            return r
        return res("unreal", [], "لعبة Unreal: لم أجد أرشيفات ‎.pak‎ فيها نصوص قابلة للتعريب.")
    # --- QSP (يشمل ألعاب Quest Navigator: assets/standalone_content/start.qsp) ---
    qsps = qsp_files(f)
    if qsps:
        main = qsp_main_file(qsps)
        # جذر اللعبة: المجلد الذي فيه ملفها (فوق assets/standalone_content في ألعاب Quest Navigator)
        groot = os.path.dirname(main)
        for skip in ("standalone_content", "assets"):
            if os.path.basename(groot).lower() == skip:
                groot = os.path.dirname(groot)
        if os.path.abspath(groot) != f and os.path.abspath(groot).startswith(f + os.sep):
            qsps = [q for q in qsps if q.startswith(os.path.abspath(groot) + os.sep)]
        else:
            groot = f
        r = res("qsp", qsps, root=os.path.abspath(groot))
        r["qsp_main"] = main
        return r
    # --- غير معروف: لا نعدّل شيئاً تلقائياً (حماية ملفات اللعبة) ---
    return res("custom", [], "لم أتعرف على محرك هذه اللعبة، لذلك لم أعدّل أي ملف حفاظاً عليها.\n"
                         "تأكد أنك اخترت مجلد اللعبة الرئيسي (أو ملف ‎.app‎ على ماك).\n"
                         "ويمكنك تعريب ملفات نصوص محددة يدوياً من «إعدادات متقدمة ← فتح ملفات يدوياً».")


def detect_rgss(f, names):
    """RPG Maker XP / VX / VX Ace: ملفات Data/*.rxdata|rvdata|rvdata2 أو أرشيف Game.rgss*."""
    arch = next((os.path.join(f, n) for n in RGSS_ARCHIVES if os.path.isfile(os.path.join(f, n))), None)
    ddir = os.path.join(f, "Data")
    try:
        dnames = sorted(os.listdir(ddir)) if os.path.isdir(ddir) else []
    except OSError:
        dnames = []
    loose = [os.path.join(ddir, n) for n in dnames if RGSS_FILES.match(n)]
    if not arch and not loose:
        return None
    if arch and not loose:
        try:
            loose = [os.path.join(f, n) for n, *_ in rgss_list(arch) if RGSS_FILES.match(os.path.basename(n))]
        except Exception:  # noqa
            loose = []
    ext = os.path.splitext(loose[0])[1] if loose else {"Game.rgss3a": ".rvdata2", "Game.rgss2a": ".rvdata"}.get(
        os.path.basename(arch or ""), ".rxdata")
    ver = {".rvdata2": "VX Ace", ".rvdata": "VX", ".rxdata": "XP"}.get(ext, "")
    info = {"engine": "rgss", "label": "RPG Maker " + ver, "root": f, "files": sorted(loose),
            "note": "", "scripts": os.path.join(ddir, "Scripts" + ext), "rgss_ver": ver}
    if arch:
        info["archive"] = arch
        info["files"] = sorted(loose) + [arch]
        info["note"] = "اللعبة محزومة في أرشيف مشفّر؛ سيُفك تلقائياً (يُحفظ الأصل ويُعاد عند إزالة التعريب)."
    return info


def detect_tyrano(f, names):
    """TyranoScript: data/scenario/*.ks في المجلد أو داخل تطبيق/‏app.nw أو أرشيف app.asar."""
    bases = [f, os.path.join(f, "resources", "app"), os.path.join(f, "Contents", "Resources", "app.nw"),
             os.path.join(f, "Contents", "Resources", "app"), os.path.join(f, "package.nw")]
    for n in names:
        if n.endswith(".app"):
            bases += [os.path.join(f, n, "Contents", "Resources", "app.nw"), os.path.join(f, n, "Contents", "Resources", "app")]
    for b in bases:
        sd = os.path.join(b, "data", "scenario")
        if os.path.isfile(os.path.join(b, "data", "startup.tjs")) and not os.path.isdir(os.path.join(b, "tyrano")):
            continue  # هذه لعبة Kirikiri مفكوكة (نفس شكل المجلدات)، لا Tyrano
        if os.path.isdir(sd):
            ks = _walk_files(sd, {".ks"})
            if ks:
                return {"engine": "tyrano", "label": ENGINE_PRESETS["tyrano"][0], "root": f, "files": sorted(ks), "note": ""}
    asars = [os.path.join(f, "resources", "app.asar"), os.path.join(f, "Contents", "Resources", "app.asar")]
    asars += [os.path.join(f, n, "Contents", "Resources", "app.asar") for n in names if n.endswith(".app")]
    for a in asars:
        if not os.path.isfile(a):
            continue
        try:
            ks = [p for p in asar_files(a) if p.endswith(".ks") and "data/scenario/" in p]
        except Exception:  # noqa
            continue
        if ks:
            work = os.path.join(f, "_arabizer_work")
            return {"engine": "tyrano", "label": ENGINE_PRESETS["tyrano"][0] + " (app.asar)", "root": f,
                    "files": [os.path.join(work, *k.split("/")) for k in sorted(ks)] + [a], "note": "",
                    "asar": a, "asar_ks": sorted(ks), "work": work}
    return None


# ---------- Unreal Engine: أرشيف ‎.pak‎ وملفات الترجمة ‎.locres‎ ----------
PAK_MAGIC = 0x5A6F12E1
LOCRES_MAGIC = bytes.fromhex("0E147475674A03FC4A15909DC3377F1B")


def _ue_fstring(b, p):
    import struct
    n = struct.unpack_from("<i", b, p)[0]
    p += 4
    if n == 0:
        return "", p
    if n < 0:
        raw = b[p:p - n * 2]
        return raw.decode("utf-16-le", "replace").rstrip("\x00"), p - n * 2
    return b[p:p + n].decode("latin-1").rstrip("\x00"), p + n


def _ue_wstring(s):
    import struct
    if not s:
        return struct.pack("<i", 0)
    try:
        b = s.encode("ascii") + b"\x00"
        return struct.pack("<i", len(b)) + b
    except UnicodeEncodeError:
        b = s.encode("utf-16-le") + b"\x00\x00"
        return struct.pack("<i", -(len(b) // 2)) + b


def pak_open(path):
    """يقرأ فهرس أرشيف Unreal (الإصدارات 1 إلى 11، غير المشفّر). يعيد {ver, mount, files:{مسار: entry}, comp:[...]}"""
    import struct
    with open(path, "rb") as fh:
        fh.seek(0, 2)
        end = fh.tell()
        fh.seek(max(0, end - 512))
        tail = fh.read()
    k = tail.rfind(struct.pack("<I", PAK_MAGIC))
    if k < 0:
        raise ValueError("ليس أرشيف Unreal")
    ver, ioff, isize = struct.unpack_from("<iqq", tail, k + 4)
    enc_index = ver >= 4 and tail[k - 1] == 1
    if enc_index:
        raise ValueError("فهرس الأرشيف مشفّر (مفتاح AES خاص باللعبة)")
    comp = ["None"]
    if ver >= 8:
        q = k + 4 + 4 + 8 + 8 + 20
        while q + 32 <= len(tail):
            nm = tail[q:q + 32].split(b"\x00")[0].decode("ascii", "replace")
            q += 32
            if nm:
                comp.append(nm)
    with open(path, "rb") as fh:
        fh.seek(ioff)
        idx = fh.read(isize)

    def entry(b, p):  # FPakEntry المسلسل
        off, size, usize = struct.unpack_from("<qqq", b, p)
        p += 24
        if ver >= 8:
            cm = struct.unpack_from("<I", b, p)[0]
            p += 4
        else:
            cm = struct.unpack_from("<i", b, p)[0]
            p += 4
        if ver == 1:
            p += 8
        p += 20
        blocks = []
        if ver >= 3:
            if cm:
                n = struct.unpack_from("<I", b, p)[0]
                p += 4
                for _ in range(n):
                    blocks.append(struct.unpack_from("<qq", b, p))
                    p += 16
            flags = b[p]
            p += 1
            bsz = struct.unpack_from("<I", b, p)[0]
            p += 4
        else:
            flags, bsz = 0, 0
        return {"off": off, "size": size, "usize": usize, "cm": cm, "blocks": blocks, "enc": bool(flags & 1),
                "bsz": bsz}, p

    mount, p = _ue_fstring(idx, 0)
    n = struct.unpack_from("<i", idx, p)[0]
    p += 4
    files = {}
    if ver < 10:
        for _ in range(n):
            name, p = _ue_fstring(idx, p)
            e, p = entry(idx, p)
            files[name] = e
    else:
        p += 8  # PathHashSeed
        has_ph = struct.unpack_from("<i", idx, p)[0]
        p += 4
        if has_ph:
            p += 8 + 8 + 20
        has_fd = struct.unpack_from("<i", idx, p)[0]
        p += 4
        fd_off = fd_size = None
        if has_fd:
            fd_off, fd_size = struct.unpack_from("<qq", idx, p)
            p += 16 + 20
        enc_size = struct.unpack_from("<i", idx, p)[0]
        p += 4
        encoded = idx[p:p + enc_size]
        p += enc_size
        nfiles = struct.unpack_from("<i", idx, p)[0]
        p += 4
        plain = []
        for _ in range(nfiles):
            e, p = entry(idx, p)
            plain.append(e)
        if fd_off is None:
            raise ValueError("أرشيف بلا فهرس مسارات")
        with open(path, "rb") as fh:
            fh.seek(fd_off)
            fdi = fh.read(fd_size)

        def decode(o):
            v = struct.unpack_from("<I", encoded, o)[0]
            o += 4
            bsz = (v & 0x3F) << 11
            if (v & 0x3F) == 0x3F:
                bsz = struct.unpack_from("<I", encoded, o)[0]
                o += 4
            nblk = (v >> 6) & 0xFFFF
            enc = bool((v >> 22) & 1)
            cm = (v >> 23) & 0x3F
            def num(big):
                nonlocal o
                if big:
                    x = struct.unpack_from("<I", encoded, o)[0]
                    o += 4
                else:
                    x = struct.unpack_from("<q", encoded, o)[0]
                    o += 8
                return x
            off = num(v & (1 << 31))
            usize = num(v & (1 << 30))
            size = num(v & (1 << 29)) if cm else usize
            blocks = []
            hdr = 8 + 8 + 8 + 4 + 20 + (4 + 16 * nblk if cm else 0) + 1 + 4
            if cm:
                if nblk == 1 and not enc:
                    blocks = [(off + hdr, off + hdr + size)]
                else:
                    cur = off + hdr
                    for _ in range(nblk):
                        bs = struct.unpack_from("<I", encoded, o)[0]
                        o += 4
                        blocks.append((cur, cur + bs))
                        cur += (bs + 15) // 16 * 16 if enc else bs
            return {"off": off, "size": size, "usize": usize, "cm": cm, "blocks": blocks, "enc": enc, "bsz": bsz}
        q = 0
        ndirs = struct.unpack_from("<i", fdi, q)[0]
        q += 4
        for _ in range(ndirs):
            d, q = _ue_fstring(fdi, q)
            nf = struct.unpack_from("<i", fdi, q)[0]
            q += 4
            for _ in range(nf):
                fn, q = _ue_fstring(fdi, q)
                eo = struct.unpack_from("<i", fdi, q)[0]
                q += 4
                name = (d.lstrip("/") + fn).lstrip("/")
                try:
                    files[name] = decode(eo) if eo >= 0 else plain[-eo - 1]
                except Exception:  # noqa
                    pass
    return {"ver": ver, "mount": mount, "files": files, "comp": comp}


def pak_read(path, info, e):
    """يقرأ ملفاً من الأرشيف (غير مضغوط أو مضغوط بـ zlib). Oodle غير مدعوم."""
    import zlib
    if e["enc"]:
        raise ValueError("الملف مشفّر داخل الأرشيف")
    ver = info["ver"]
    hdr = 8 + 8 + 8 + 4 + (8 if ver == 1 else 0) + 20 + ((4 + 16 * len(e["blocks"])) if (e["cm"] and ver >= 3) else 0) + \
        (5 if ver >= 3 else 0)
    with open(path, "rb") as fh:
        if not e["cm"]:
            fh.seek(e["off"] + hdr)
            return fh.read(e["usize"])
        name = info["comp"][e["cm"]] if e["cm"] < len(info["comp"]) else "Zlib"
        if ver < 8:
            name = {1: "Zlib", 2: "Gzip", 4: "Custom"}.get(e["cm"], "Zlib")
        if name.lower() not in ("zlib", "gzip"):
            raise ValueError("ضغط %s غير مدعوم" % name)
        out = b""
        for a, b in e["blocks"]:
            fh.seek(a if ver >= 5 else a)  # الإزاحات نسبية للملف منذ الإصدار 5
            if ver >= 5 and a < e["off"]:
                fh.seek(e["off"] + a)
            out += zlib.decompress(fh.read(b - a), 47 if name.lower() == "gzip" else 15)
        return out


def pak_write(path, mount, files):
    """أرشيف ترقيع بسيط (الإصدار 3، بلا ضغط) يحمّله Unreal فوق الأصل عند تسميته ‎*_P.pak‎."""
    import hashlib
    import struct

    def ent(off, data):
        return struct.pack("<qqqi", off, len(data), len(data), 0) + hashlib.sha1(data).digest() + b"\x00" + \
            struct.pack("<I", 0)
    body, index = b"", b""
    for name, data in files.items():
        off = len(body)
        body += ent(0, data) + data
        index += _ue_wstring(name) + ent(off, data)
    index = _ue_wstring(mount) + struct.pack("<i", len(files)) + index
    foot = struct.pack("<Iiqq", PAK_MAGIC, 3, len(body), len(index)) + hashlib.sha1(index).digest()
    with open(path + ".tmp", "wb") as o:
        o.write(body + index + foot)
    os.replace(path + ".tmp", path)


def locres_parse(b):
    """يعيد (الإصدار، إزاحة جدول النصوص، النصوص[، عدادات الاستخدام])."""
    import struct
    if b[:16] != LOCRES_MAGIC:
        raise ValueError("ملف locres قديم (غير مدعوم)")
    ver = b[16]
    off = struct.unpack_from("<q", b, 17)[0]
    p = off
    n = struct.unpack_from("<i", b, p)[0]
    p += 4
    strs, refs = [], []
    for _ in range(n):
        s, p = _ue_fstring(b, p)
        strs.append(s)
        if ver >= 3:
            refs.append(struct.unpack_from("<i", b, p)[0])
            p += 4
    return ver, off, strs, refs


def locres_build(b, new_strs):
    import struct
    ver, off, strs, refs = locres_parse(b)
    out = b[:off] + struct.pack("<i", len(new_strs))
    for i, s in enumerate(new_strs):
        out += _ue_wstring(s)
        if ver >= 3:
            out += struct.pack("<i", refs[i] if i < len(refs) else 1)
    return out


class LocresHandler(Handler):
    name = "Unreal .locres"

    def extract(self, path):
        _, _, strs, _ = locres_parse(open(path, "rb").read())
        return [(str(i), s) for i, s in enumerate(strs) if s and looks_translatable(s)]

    def write(self, path, out_path, tr):
        b = open(path, "rb").read()
        _, _, strs, _ = locres_parse(b)
        new = [tr.get(str(i), s) for i, s in enumerate(strs)]
        data = locres_build(b, new)
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "wb") as o:
            o.write(data)


UE_PATCH = "zz_arabizer_P.pak"


def detect_unreal_pak(f, names):
    """لعبة Unreal: نبحث في ‎*/Content/Paks/*.pak‎ عن ملفات الترجمة ‎.locres‎ (لغة المصدر، غالباً en)."""
    paks = []
    for r, ds, fs in os.walk(f):
        ds[:] = [d for d in ds if d not in (BACKUP_DIR, "_arabizer_work") and not d.startswith(".")]
        if os.path.basename(r) == "Paks":
            paks += [os.path.join(r, x) for x in fs if x.endswith(".pak") and x != UE_PATCH]
        if r.count(os.sep) - f.count(os.sep) > 4:
            ds[:] = []
    if not paks:
        return None
    note, best = "", None
    for pk in sorted(paks, key=os.path.getsize):
        try:
            info = pak_open(pk)
        except Exception as ex:  # noqa
            note = str(ex)
            continue
        locs = [n for n in info["files"] if n.lower().endswith(".locres")]
        if not locs:
            continue
        by = {}
        for n in locs:
            parts = n.split("/")
            cul = parts[-2].lower() if len(parts) >= 2 else ""
            by.setdefault(cul, []).append(n)
        cul = "en" if "en" in by else next((c for c in by if c.startswith("en")), sorted(by)[0])
        best = (pk, info, by[cul], cul)
        break
    if not best:
        return {"engine": "unreal", "label": ENGINE_PRESETS["unreal"][0], "root": f, "files": [],
                "note": note or "لم أجد ملفات ترجمة ‎(.locres)‎ في أرشيفات اللعبة؛ نصوصها مكتوبة داخل ملفاتها مباشرة."}
    pk, info, locs, cul = best
    work = os.path.join(f, "_arabizer_work", "unreal")
    return {"engine": "unreal", "label": ENGINE_PRESETS["unreal"][0] + " (‎.locres‎ — %s)" % cul, "root": f,
            "files": [os.path.join(work, *n.split("/")) for n in locs], "note": "",
            "ue_pak": pk, "ue_locres": locs, "work": work, "ue_mount": info["mount"]}


# ---------- Godot: أرشيف ‎.pck‎ (منفصل أو مدمج في الملف التنفيذي) ----------
GODOT_TEXT_EXT = (".json", ".csv", ".tscn", ".tres", ".dtl", ".dialogue")


def pck_open(path):
    """يقرأ فهرس الأرشيف: {start, ver, flags, files:[{path, off(مطلق), size, md5, flags}]}"""
    import struct
    with open(path, "rb") as fh:
        start = 0
        if fh.read(4) != b"GDPC":  # مدمج في آخر الملف التنفيذي: [pck][u64 الحجم]["GDPC"]
            fh.seek(-12, 2)
            size, magic = struct.unpack("<Q4s", fh.read(12))
            if magic != b"GDPC":
                raise ValueError("ليس أرشيف Godot")
            fh.seek(-12 - size, 2)
            start = fh.tell()
            if fh.read(4) != b"GDPC":
                raise ValueError("أرشيف Godot المدمج تالف")
        ver, major, minor, patch = struct.unpack("<IIII", fh.read(16))
        flags, base, diroff = 0, 0, None
        if ver >= 2:
            flags, base = struct.unpack("<IQ", fh.read(12))
            if ver >= 3:
                diroff = struct.unpack("<Q", fh.read(8))[0]
        fh.read(64)
        if flags & 1:
            raise ValueError("أرشيف Godot مشفّر (مفتاح خاص باللعبة)")
        if diroff is not None:
            fh.seek(start + diroff)
        n = struct.unpack("<I", fh.read(4))[0]
        files = []
        for _ in range(n):
            ln = struct.unpack("<I", fh.read(4))[0]
            p = fh.read(ln).rstrip(b"\x00").decode("utf-8", "replace")
            off, size = struct.unpack("<QQ", fh.read(16))
            md5 = fh.read(16)
            ff = struct.unpack("<I", fh.read(4))[0] if ver >= 2 else 0
            absoff = start + (base + off if ver >= 2 else off)
            files.append({"path": p, "off": absoff, "size": size, "md5": md5, "flags": ff})
    return {"start": start, "ver": ver, "gv": (major, minor, patch), "flags": flags, "files": files}


def pck_read(path, ent):
    with open(path, "rb") as fh:
        fh.seek(ent["off"])
        return fh.read(ent["size"])


def pck_rewrite(path, repl, log=print):
    """يعيد بناء الأرشيف بنفس صيغته مع استبدال ملفات: repl = {res://المسار: بايتات}."""
    import hashlib
    import struct
    info = pck_open(path)
    ver, start = info["ver"], info["start"]
    ents = info["files"]
    tmp = path + ".arabizer_tmp"

    def enc_path(p):
        b = p.encode("utf-8")
        pad = (4 - len(b) % 4) % 4
        return struct.pack("<I", len(b) + pad) + b + b"\x00" * pad
    with open(path, "rb") as src, open(tmp, "wb") as o:
        if start:  # ملف تنفيذي: ننسخ الجزء التنفيذي كما هو
            src.seek(0)
            left = start
            while left:
                b = src.read(min(left, 1 << 20))
                o.write(b)
                left -= len(b)
        p0 = o.tell()

        def datum(e):
            if e["path"] in repl:
                return repl[e["path"]]
            src.seek(e["off"])
            return src.read(e["size"])
        gv = info["gv"]
        head = b"GDPC" + struct.pack("<IIII", ver, *gv)
        dirb = b""
        if ver == 1:
            hdr_len = len(head) + 64 + 4
            dir_len = sum(len(enc_path(e["path"])) + 16 + 16 for e in ents)
            off = hdr_len + dir_len
            meta, blobs = [], []
            for e in ents:
                d = datum(e)
                meta.append((e, off, d))
                off += len(d)
            o.write(head + b"\x00" * 64 + struct.pack("<I", len(ents)))
            for e, off2, d in meta:
                o.write(enc_path(e["path"]) + struct.pack("<QQ", off2, len(d)) + hashlib.md5(d).digest())
            for e, off2, d in meta:
                o.write(d)
        else:
            flags = (info["flags"] & ~1) | 2  # PACK_REL_FILEBASE
            ent_len = sum(len(enc_path(e["path"])) + 16 + 16 + 4 for e in ents)
            fixed = len(head) + 4 + 8 + (8 if ver >= 3 else 0) + 64
            base = fixed + (0 if ver >= 3 else 4 + ent_len)
            base += (32 - base % 32) % 32
            rel, metas = 0, []
            for e in ents:
                d = datum(e)
                metas.append((e, rel, d))
                rel += len(d) + ((32 - len(d) % 32) % 32)
            diroff = base + rel if ver >= 3 else None
            o.write(head + struct.pack("<IQ", flags, base))
            if ver >= 3:
                o.write(struct.pack("<Q", diroff))
            o.write(b"\x00" * 64)
            for e, r, d in metas:
                dirb += enc_path(e["path"]) + struct.pack("<QQ", r, len(d)) + hashlib.md5(d).digest() + \
                    struct.pack("<I", e["flags"] & ~1)
            if ver < 3:
                o.write(struct.pack("<I", len(ents)) + dirb)
            o.write(b"\x00" * (p0 + base - o.tell()))
            for e, r, d in metas:
                o.write(d + b"\x00" * ((32 - len(d) % 32) % 32))
            if ver >= 3:
                o.write(struct.pack("<I", len(ents)) + dirb)
        if start:
            size = o.tell() - p0
            o.write(struct.pack("<Q", size) + b"GDPC")
    os.replace(tmp, path)
    log("حُدّث أرشيف Godot %s (%d ملف)" % (os.path.basename(path), len(repl)))


def detect_godot_pck(f, names):
    cands = [os.path.join(f, n) for n in names if n.lower().endswith(".pck")]
    cands += [os.path.join(f, n) for n in names if n.lower().endswith((".exe", ".x86_64", ".64")) and
              os.path.getsize(os.path.join(f, n)) > 1 << 20]
    for n in names:
        if n.endswith(".app"):
            res = os.path.join(f, n, "Contents", "Resources")
            if os.path.isdir(res):
                cands += [os.path.join(res, x) for x in os.listdir(res) if x.lower().endswith(".pck")]
    for pk in cands:
        try:
            info = pck_open(pk)
        except Exception as ex:  # noqa
            if "مشفّر" in str(ex):
                return {"engine": "godot4", "label": ENGINE_PRESETS["godot4"][0], "root": f, "files": [],
                        "note": "أرشيف هذه اللعبة مشفّر بمفتاح خاص بها، فلا يمكن تعريبها تلقائياً."}
            continue
        txt = [e for e in info["files"] if e["path"].lower().endswith(GODOT_TEXT_EXT)
               and not e["path"].startswith(("res://.godot/", "res://addons/", ".godot/", "addons/"))]
        eng = "godot3" if info["gv"][0] == 3 else "godot4"
        if not txt:
            return {"engine": eng, "label": ENGINE_PRESETS[eng][0], "root": f, "files": [],
                    "note": "لم أجد نصوصاً قابلة للتعريب داخل أرشيف اللعبة (نصوصها مخزنة بصيغة ثنائية مضغوطة)."}
        work = os.path.join(f, "_arabizer_work", "godot")
        rels = {e["path"]: e for e in txt}

        def loc(p):
            return os.path.join(work, *p.replace("res://", "").split("/"))
        return {"engine": eng, "label": ENGINE_PRESETS[eng][0] + " (‎.pck‎)", "root": f,
                "files": [loc(p) for p in sorted(rels)] + [pk], "note": "",
                "pck": pk, "pck_files": sorted(rels), "work": work}
    return None


# ---------- Kirikiri: أرشيف ‎.xp3‎ (قراءة، وكتابة أرشيف ترقيع ‎patch.xp3‎) ----------
XP3_MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"


def xp3_list(path):
    """يعيد قائمة ملفات الأرشيف: [{name, segs:[(flags, off, orig, packed)], enc}]."""
    import struct
    import zlib
    with open(path, "rb") as fh:
        if fh.read(11) != XP3_MAGIC:
            raise ValueError("ليس أرشيف XP3")
        off = struct.unpack("<Q", fh.read(8))[0]
        if off == 0x17:  # صيغة Kirikiri Z: رأس إضافي
            fh.seek(0x17)
            fh.read(1 + 8)
            off = struct.unpack("<Q", fh.read(8))[0]
        while True:
            fh.seek(off)
            flag = fh.read(1)[0]
            if flag & 0x07 == 1:
                packed, orig = struct.unpack("<QQ", fh.read(16))
                idx = zlib.decompress(fh.read(packed))
            else:
                size = struct.unpack("<Q", fh.read(8))[0]
                idx = fh.read(size)
            if flag & 0x80:  # فهرس مؤجل (نادر)
                off = struct.unpack("<Q", idx[:8])[0]
                continue
            break
    out, p = [], 0
    while p + 12 <= len(idx):
        tag = idx[p:p + 4]
        size = struct.unpack("<Q", idx[p + 4:p + 12])[0]
        body = idx[p + 12:p + 12 + size]
        p += 12 + size
        if tag != b"File":
            continue
        ent = {"name": None, "segs": [], "enc": False}
        q = 0
        while q + 12 <= len(body):
            t2 = body[q:q + 4]
            s2 = struct.unpack("<Q", body[q + 4:q + 12])[0]
            b2 = body[q + 12:q + 12 + s2]
            q += 12 + s2
            if t2 == b"info":
                fl = struct.unpack("<I", b2[:4])[0]
                nl = struct.unpack("<H", b2[20:22])[0]
                ent["name"] = b2[22:22 + nl * 2].decode("utf-16-le", "replace")
                ent["enc"] = bool(fl & 0x80000000)
            elif t2 == b"segm":
                for k in range(0, len(b2) - 27, 28):
                    ent["segs"].append(struct.unpack("<IQQQ", b2[k:k + 28]))
        if ent["name"]:
            out.append(ent)
    return out


def xp3_read(path, ent):
    import zlib
    parts = []
    with open(path, "rb") as fh:
        for fl, off, orig, packed in ent["segs"]:
            fh.seek(off)
            b = fh.read(packed)
            parts.append(zlib.decompress(b) if fl & 0x07 == 1 else b)
    return b"".join(parts)


def xp3_write(path, files):
    """أرشيف XP3 بسيط (غير مضغوط البيانات، فهرس مضغوط) يقرؤه كل إصدارات Kirikiri."""
    import struct
    import zlib
    tmp = path + ".tmp"
    with open(tmp, "wb") as o:
        o.write(XP3_MAGIC + struct.pack("<Q", 0))
        index = b""
        for name, data in files.items():
            off = o.tell()
            o.write(data)
            nm = name.encode("utf-16-le")
            info = struct.pack("<IQQH", 0, len(data), len(data), len(name)) + nm
            segm = struct.pack("<IQQQ", 0, off, len(data), len(data))
            adlr = struct.pack("<I", zlib.adler32(data) & 0xFFFFFFFF)
            body = (b"info" + struct.pack("<Q", len(info)) + info + b"segm" + struct.pack("<Q", len(segm)) + segm +
                    b"adlr" + struct.pack("<Q", len(adlr)) + adlr)
            index += b"File" + struct.pack("<Q", len(body)) + body
        ioff = o.tell()
        z = zlib.compress(index, 9)
        o.write(b"\x01" + struct.pack("<QQ", len(z), len(index)) + z)
        o.seek(11)
        o.write(struct.pack("<Q", ioff))
    os.replace(tmp, path)


def _kag_decode(raw):
    """نصوص KAG: UTF-16 (BOM) أو UTF-8 أو Shift-JIS (الأكثر في الألعاب اليابانية)."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    for enc in ("utf-8-sig", "cp932", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


KAG_PATCH = "patch_arabizer.xp3"


def detect_kirikiri(f, names):
    """Kirikiri 2 / Z (نظام KAG): نصوص ‎*.ks‎ داخل ‎data.xp3‎ (أو أرشيفات ترقيع) أو في مجلد data مفكوك."""
    if os.path.isdir(os.path.join(f, "tyrano")):
        return None
    xp3s = [n for n in names if n.lower().endswith(".xp3") and n != KAG_PATCH]
    loose_dir = os.path.join(f, "data")
    has_loose = os.path.isfile(os.path.join(loose_dir, "startup.tjs")) or os.path.isfile(
        os.path.join(loose_dir, "system", "Config.tjs")) and not xp3s
    if not xp3s and not has_loose:
        return None
    work = os.path.join(f, "_arabizer_work", "kag")
    if not xp3s:
        ks = _walk_files(loose_dir, {".ks"})
        if not ks:
            return None
        return {"engine": "kirikiri", "label": ENGINE_PRESETS["kirikiri"][0], "root": f, "files": [], "note": "",
                "kag_loose": loose_dir, "kag_src": {os.path.relpath(p, loose_dir).replace(os.sep, "/"): (None, p)
                                                     for p in ks}, "work": work,
                "files_pending": True}

    def prio(n):  # data.xp3 أولاً ثم patch.xp3 ثم patch2.xp3 … (الأحدث يغلب)
        low = n.lower()
        if low == "data.xp3":
            return (0, 0)
        m = re.match(r"patch(\d*)\.xp3$", low)
        return (2, int(m.group(1) or 1)) if m else (1, 0)
    src, enc = {}, 0
    for n in sorted(xp3s, key=prio):
        try:
            for e in xp3_list(os.path.join(f, n)):
                if e["name"].lower().endswith(".ks"):
                    if e["enc"]:
                        enc += 1
                        continue
                    src[e["name"].replace("\\", "/")] = (os.path.join(f, n), e)
        except Exception:  # noqa
            continue
    if not src:
        note = ("نصوص هذه اللعبة مشفّرة داخل أرشيف ‎.xp3‎ بتشفير خاص بالناشر، فلا يمكن تعريبها تلقائياً."
                if enc else "لم أجد نصوص KAG ‎(.ks)‎ داخل أرشيفات اللعبة.")
        return {"engine": "kirikiri", "label": ENGINE_PRESETS["kirikiri"][0], "root": f, "files": [], "note": note}
    return {"engine": "kirikiri", "label": ENGINE_PRESETS["kirikiri"][0], "root": f,
            "files": [os.path.join(work, *k.split("/")) for k in sorted(src)], "note": "",
            "kag_src": {k: (v[0], v[1]) for k, v in src.items()}, "work": work}


def engine_pre_prepare(info, log=print):
    """تجهيز خاص قبل النسخ الاحتياطي: فك أرشيف RGSS، واستخراج نصوص Tyrano من app.asar."""
    import shutil
    root = info["root"]
    arch = info.get("archive")
    if arch and os.path.isfile(arch):
        before = set(os.listdir(root))
        written = rgss_extract(arch, root, only_missing=True, log=log)
        newtop = [n for n in os.listdir(root) if n not in before]
        inner = [w for w in written if w.split(os.sep)[0] not in newtop]
        _record_installed(root, newtop + inner)
        bdst = os.path.join(root, BACKUP_DIR, os.path.relpath(arch, root))
        os.makedirs(os.path.dirname(bdst), exist_ok=True)
        if not os.path.exists(bdst):
            os.replace(arch, bdst)  # الأصل محفوظ؛ اللعبة تقرأ الآن الملفات المفكوكة
        else:
            os.remove(arch)
        info["files"] = [p for p in info["files"] if p != arch]
        info.pop("archive", None)
    if info.get("ue_pak") and os.path.isfile(info["ue_pak"]):  # Unreal: نستخرج ملفات locres
        work = info["work"]
        if not os.path.isdir(work):
            _record_installed(root, [os.path.relpath(os.path.dirname(work), root)])
        pinfo = pak_open(info["ue_pak"])
        for n in info["ue_locres"]:
            dst = os.path.join(work, *n.split("/"))
            if not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as o:
                    o.write(pak_read(info["ue_pak"], pinfo, pinfo["files"][n]))
    if info.get("pck") and os.path.isfile(info["pck"]):  # Godot: نستخرج ملفات النصوص من الأرشيف
        work = info["work"]
        if not os.path.isdir(work):
            _record_installed(root, [os.path.relpath(os.path.dirname(work), root)])
        idx = {e["path"]: e for e in pck_open(info["pck"])["files"]}
        for p in info["pck_files"]:
            dst = os.path.join(work, *p.replace("res://", "").split("/"))
            if not os.path.exists(dst) and p in idx:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as o:
                    o.write(pck_read(info["pck"], idx[p]))
    if info.get("kag_src"):  # Kirikiri: نستخرج النصوص بترميز UTF-8 إلى مجلد عمل
        work = info["work"]
        if not os.path.isdir(work):
            _record_installed(root, [os.path.relpath(os.path.dirname(work), root)])
        files = []
        for k, (arch, ent) in sorted(info["kag_src"].items()):
            dst = os.path.join(work, *k.split("/"))
            files.append(dst)
            if not os.path.exists(dst):
                raw = xp3_read(arch, ent) if arch else open(ent, "rb").read()
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "w", encoding="utf-8-sig", newline="") as o:
                    o.write(_kag_decode(raw))
        info["files"] = files
        log("Kirikiri: استُخرج %d ملف نصوص" % len(files))
    if info.get("asar") and os.path.isfile(info["asar"]):
        work = info["work"]
        if not os.path.isdir(work):
            _record_installed(root, [os.path.relpath(work, root)])
        for k in info["asar_ks"]:
            dst = os.path.join(work, *k.split("/"))
            if not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as o:
                    o.write(asar_read(info["asar"], k))


def engine_post_finish(info, log=print):
    if info.get("engine") == "rgss":
        install_rgss_font(info, log)
    if info.get("ue_pak"):  # Unreal: أرشيف ترقيع ‎*_P.pak‎ يُحمَّل فوق الأصل (الأصل لا يُلمس)
        files = {}
        for n in info["ue_locres"]:
            fp = os.path.join(info["work"], *n.split("/"))
            if os.path.isfile(fp):
                files[n] = open(fp, "rb").read()
        if files:
            target = os.path.join(os.path.dirname(info["ue_pak"]), UE_PATCH)
            pak_write(target, info.get("ue_mount") or "../../../", files)
            _record_installed(info["root"], [os.path.relpath(target, info["root"])])
            log("Unreal: كُتب أرشيف الترقيع %s (%d ملف ترجمة)" % (UE_PATCH, len(files)))
    if info.get("pck") and os.path.isfile(info["pck"]):
        repl = {}
        for p in info["pck_files"]:
            fp = os.path.join(info["work"], *p.replace("res://", "").split("/"))
            if os.path.isfile(fp):
                repl[p] = open(fp, "rb").read()
        if repl:
            pck_rewrite(info["pck"], repl, log)
    if info.get("kag_src") and info.get("work"):
        # Kirikiri يقرأ أرشيفات الترقيع تلقائياً: نضع النصوص المعرّبة في أرشيف خاص بنا (UTF-16 كما يحب المحرك)
        root, work = info["root"], info["work"]
        files = {}
        for k in info["kag_src"]:
            p = os.path.join(work, *k.split("/"))
            if os.path.isfile(p):
                txt = open(p, encoding="utf-8-sig").read()
                files[k] = b"\xff\xfe" + txt.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16-le")
        if info.get("kag_loose"):
            for k, data in files.items():  # لعبة مفكوكة: نكتب فوق الملفات نفسها (الأصل في النسخة الاحتياطية)
                dst = os.path.join(info["kag_loose"], *k.split("/"))
                bdst = os.path.join(root, BACKUP_DIR, os.path.relpath(dst, root))
                if not os.path.exists(bdst):
                    os.makedirs(os.path.dirname(bdst), exist_ok=True)
                    import shutil
                    shutil.copy2(dst, bdst)
                with open(dst, "wb") as o:
                    o.write(data)
        elif files:
            # Kirikiri يحمّل patch.xp3 ثم patch2.xp3 …: نأخذ أول اسم بعد آخر ترقيع موجود
            names = os.listdir(root)
            used = [int(m.group(1) or 1) for m in (re.match(r"patch(\d*)\.xp3$", n.lower()) for n in names) if m]
            nxt = max(used + [0]) + 1
            target = os.path.join(root, "patch.xp3" if nxt == 1 else "patch%d.xp3" % nxt)
            old = info.get("kag_patch_name")
            prev = os.path.join(root, BACKUP_DIR, "kag_patch.txt")
            try:
                old = old or open(prev, encoding="utf-8").read().strip()
            except OSError:
                pass
            if old and os.path.isfile(os.path.join(root, old)):
                target = os.path.join(root, old)  # نحدّث أرشيفنا السابق بدل إنشاء جديد
            xp3_write(target, files)
            rel = os.path.basename(target)
            os.makedirs(os.path.join(root, BACKUP_DIR), exist_ok=True)
            open(prev, "w", encoding="utf-8").write(rel)
            _record_installed(root, [rel])
            log("Kirikiri: كُتب أرشيف الترقيع %s (%d ملف)" % (rel, len(files)))
    if info.get("asar") and os.path.isfile(info["asar"]):
        repl = {}
        for k in info["asar_ks"]:
            p = os.path.join(info["work"], *k.split("/"))
            if os.path.isfile(p):
                repl[k] = open(p, "rb").read()
        if repl:
            asar_replace(info["asar"], repl, log)


def prepare_in_place(info, log=print):
    """ينسخ الأصول إلى مجلد احتياطي ويجهّز مشروعاً يكتب فوق ملفات اللعبة."""
    engine_pre_prepare(info, log)
    root = info["root"]
    bdir = os.path.join(root, BACKUP_DIR)
    proj = Project()
    import shutil
    for p in info["files"]:
        rel = os.path.relpath(p, root)
        b = os.path.join(bdir, rel)
        if not os.path.exists(b):
            os.makedirs(os.path.dirname(b), exist_ok=True)
            src = _clean_original(root, rel, p) or p
            if src != p or not _has_arabic_file(p):
                shutil.copy2(src, b)  # الأصل الحقيقي إن وُجد من إزالة سابقة
            else:
                shutil.copy2(p, b)
        h = handler_for(b)
        if not h:
            continue
        try:
            entries = h.extract(b)
        except Exception as e:  # noqa
            log("تخطي %s: %s" % (rel, e))
            continue
        if entries:
            proj.files.append({"path": b, "root": bdir, "handler": h, "entries": entries, "out": p})
    mem = os.path.join(bdir, "memory.json")
    if os.path.exists(mem):
        proj.load_memory(mem)
    return proj


def finish_in_place(info, proj, mode, wrap=0, strip_harakat=False, log=print):
    n = proj.export(None, mode, wrap, strip_harakat, log=log)
    proj.save_memory(os.path.join(info["root"], BACKUP_DIR, "memory.json"))
    if info["engine"] == "rpgmaker" and info.get("data_dir"):
        for _dd in info.get("data_dirs") or [info["data_dir"]]:
            install_rpgmaker_font(_dd, info["root"], log)
            if load_cfg().get("live_rpgm", True):
                install_rpgm_live(os.path.dirname(_dd), info["root"], mode, wrap, log)
    engine_post_finish(info, log)
    return n


def _old_backup(root):
    """أحدث نسخة احتياطية مستعادة سابقاً (_arabizer_backup_restored_*) أو None."""
    import glob
    c = [d for d in glob.glob(os.path.join(root, BACKUP_DIR + "_restored_*")) if os.path.isdir(d)]
    return max(c, key=lambda d: int(re.sub(r"\D", "", d.rsplit("_", 1)[-1]) or 0)) if c else None


_AR_FILE_RE = re.compile(rb"[\xd8-\xdb][\x80-\xbf]|\xef(?:\xad[\x90-\xbf]|[\xae-\xb7][\x80-\xbf]|\xb9[\xb0-\xbf]|\xba[\x80-\xbf]|\xbb[\x80-\xbc])|\\u(?:06[0-9a-fA-F]{2}|[fF][bBcCdD][0-9a-fA-F]{2}|[fF][eE][7-9a-eA-E][0-9a-fA-F])")


def _has_arabic_file(path):
    """هل في الملف نص عربي (حروف عادية أو أشكال العرض أو \\u06xx)؟"""
    low = path.lower()
    if low.endswith((".rxdata", ".rvdata", ".rvdata2")):
        try:
            data = marshal_load(open(path, "rb").read())
            return any(has_arabic(s.text()) for s in RgssHandler()._strs(data))  # noqa (رسائل أو نصوص)
        except Exception:  # noqa
            return False
    if low.endswith(".asar"):
        try:
            return any(_AR_FILE_RE.search(asar_read(path, k)) for k in asar_files(path) if k.endswith(".ks"))
        except Exception:  # noqa
            return False
    if low.endswith((".rgssad", ".rgss2a", ".rgss3a", ".png", ".jpg", ".ogg", ".m4a", ".mp3", ".wav", ".webm",
                     ".mp4", ".ttf", ".otf", ".dll", ".exe", ".pck", ".pak")):
        return False
    try:
        with open(path, "rb") as fh:
            return bool(_AR_FILE_RE.search(fh.read()))
    except OSError:
        return False


def _walk_backup_files(d):
    for r, _, names in os.walk(d):
        for nm in names:
            if not (r == d and nm in ("memory.json", "installed.json")):
                yield nm


def _backup_dirs(root):
    """كل النسخ الاحتياطية: الحالية أولاً ثم المستعادة من الأحدث للأقدم."""
    import glob
    out = []
    b = os.path.join(root, BACKUP_DIR)
    if os.path.isdir(b):
        out.append(b)
    old = [d for d in glob.glob(os.path.join(root, BACKUP_DIR + "_restored_*")) if os.path.isdir(d)]
    old.sort(key=lambda d: int(re.sub(r"\D", "", d.rsplit("_", 1)[-1]) or 0), reverse=True)
    return out + old


def _clean_original(root, rel, fallback=None):
    """أنظف نسخة أصلية للملف: أول نسخة احتياطية بلا عربي، وإلا الأقدم، وإلا fallback."""
    cands = [os.path.join(d, rel) for d in _backup_dirs(root)]
    cands = [c for c in cands if os.path.isfile(c)]
    if fallback and os.path.isfile(fallback):
        cands.append(fallback)
    if not cands:
        return None
    for c in cands:
        if not _has_arabic_file(c):
            return c
    return cands[-1]


def _restore_one(root):
    import shutil
    dirs = _backup_dirs(root)
    if not dirs:
        return 0
    bdir = os.path.join(root, BACKUP_DIR)
    if not os.path.isdir(bdir):
        bdir = dirs[0]
    rels = []
    for d in dirs:
        for r, _, names in os.walk(d):
            for nm in names:
                if r == d and nm in ("memory.json", "installed.json"):
                    continue
                rels.append(os.path.relpath(os.path.join(r, nm), d))
    first = set()
    if os.path.isdir(os.path.join(root, BACKUP_DIR)):
        first = set(rels[:sum(1 for _ in _walk_backup_files(dirs[0]))])
    n = 0
    lines = ["%s  restore %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), root)]
    lines += ["  backup: %s (%d files)" % (os.path.basename(d), sum(1 for _ in _walk_backup_files(d))) for d in dirs]
    for rel in dict.fromkeys(rels):
        b = _clean_original(root, rel)
        dst = os.path.join(root, rel)
        if not b or (first and rel not in first and not os.path.exists(dst)):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(b, dst)  # تاريخ تعديل جديد ليعيد Ren'Py ترجمة السكربت
        if dst.endswith(".rpy") and os.path.exists(dst + "c"):
            os.remove(dst + "c")
        n += 1
        dirty = _has_arabic_file(dst)
        if dirty:
            RESTORE_DIRTY.append(rel)
        lines.append("  %s <- %s%s" % (rel, os.path.relpath(b, root).split(os.sep)[0], "  [ARABIC!]" if dirty else ""))
    try:
        os.makedirs(os.path.join(CACHE_DIR, "logs"), exist_ok=True)
        with open(os.path.join(CACHE_DIR, "logs", "restore.log"), "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except Exception:  # noqa
        pass
    inst = os.path.join(bdir, "installed.json")
    if os.path.exists(inst):
        try:
            for rel in json.load(open(inst, encoding="utf-8")):
                p = os.path.join(root, rel)
                if os.path.isdir(p):
                    shutil.rmtree(p, ignore_errors=True)
                elif os.path.exists(p):
                    os.remove(p)
            os.remove(inst)
        except Exception:  # noqa
            pass
    # بقايا الإصدارات السابقة
    for r, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (BACKUP_DIR, "cache", "saves", "renpy", "lib")]
        for nm in names:
            if nm in ("zz_arabic_rtl.rpy", "zz_arabic_rtl.rpyc"):
                os.remove(os.path.join(r, nm))
    # نُبقي النسخة الأصلية في مكانها لكن نعلّمها كمستعادة
    if os.path.basename(bdir) == BACKUP_DIR:
        try:
            os.replace(bdir, bdir + "_restored_%d" % int(time.time()))
        except OSError:
            pass
    return n


def forget_translations(root):
    """يحذف كل الترجمات المحفوظة لهذه اللعبة (لإعادة تعريبها من الصفر). يعيد عدد الملفات المحذوفة."""
    import glob
    n = 0
    paths = []
    for c in [root] + find_backups(root):
        paths += glob.glob(os.path.join(c, BACKUP_DIR + "*", "memory.json"))
    try:
        info = detect_game(root)
        g = info.get("game_dir")
        if g:
            paths += [_game_cache_path(g), os.path.join(g, "arabizer_ar.json")]
    except Exception:  # noqa
        pass
    paths.append(_draft_path(root))
    for p in dict.fromkeys(paths):
        try:
            if os.path.isfile(p):
                os.remove(p)
                n += 1
        except OSError:
            pass
    return n


RESTORE_DIRTY = []


def restore_original(folder):
    """يعيد الملفات الأصلية من كل النسخ الاحتياطية الموجودة في المجلد أو حوله."""
    del RESTORE_DIRTY[:]
    n = 0
    for root in find_backups(folder):
        n += _restore_one(root)
    return n


# =====================================================================
# 8b) التثبيت التلقائي للإضافات + الخطوط العربية + الترجمة المباشرة أثناء اللعب
# =====================================================================
CACHE_DIR = os.path.join(os.path.expanduser("~"), ".game_arabizer")
LIVE_PORT = 47811

BEPINEX5_URL = "https://github.com/BepInEx/BepInEx/releases/download/v5.4.23.5/BepInEx_%s_5.4.23.5.zip"
BEPINEX6_URL = ("https://builds.bepinex.dev/projects/bepinex_be/793/"
                "BepInEx-Unity.IL2CPP-win-%s-6.0.0-be.793%%2Bdbc82f0.zip")
XUNITY_URL = "https://github.com/bbepis/XUnity.AutoTranslator/releases/download/v5.6.3.1/XUnity.AutoTranslator-BepInEx-5.6.3.1.zip"
XUNITY_IL2CPP_URL = ("https://github.com/bbepis/XUnity.AutoTranslator/releases/download/v5.6.3.1/"
                     "XUnity.AutoTranslator-BepInEx-IL2CPP-5.6.3.1.zip")
TMP_FONTS_URL = "https://github.com/bbepis/XUnity.AutoTranslator/releases/download/v5.5.0/TMP_Font_AssetBundles_2025-12-08.7z"
ARABIC_FONT_URL = "https://notofonts.github.io/arabic/fonts/NotoSansArabic/full/ttf/NotoSansArabic-Regular.ttf"
ARABIC_FONT_NAME = "NotoSansArabic-Regular.ttf"
# خط عربي + لاتيني كامل لداخل الألعاب (Ren'Py)
GAME_FONTS = [
    ("https://raw.githubusercontent.com/google/fonts/main/ofl/ibmplexsansarabic/IBMPlexSansArabic-Regular.ttf",
     "IBMPlexSansArabic-Regular.ttf", "arabizer_font.ttf"),
    ("https://raw.githubusercontent.com/google/fonts/main/ofl/ibmplexsansarabic/IBMPlexSansArabic-Bold.ttf",
     "IBMPlexSansArabic-Bold.ttf", "arabizer_font_bold.ttf"),
]
AR_RANGES = "U+0600-06FF, U+0750-077F, U+08A0-08FF, U+FB50-FDFF, U+FE70-FEFF, U+202D"


def _cached(url, name, log=print, progress=None):
    p = os.path.join(CACHE_DIR, "downloads", name)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        return p
    log("تحميل %s ..." % name)
    return download(url, p, progress)


# ---------------- تركيب الباتشات (محتوى إضافي يأتي في ملف مضغوط مستقل) ----------------
PATCH_EXTS = (".zip", ".7z", ".rar")
PATCH_SKIP = re.compile(r"(^|/)(__MACOSX|\.DS_Store|Thumbs\.db|desktop\.ini|\._[^/]*)(/|$)", re.I)


def patch_store(root):
    """نسخ الملفات التي استبدلها الباتش تُحفظ خارج مجلد اللعبة (لا تختلط بملفاتها ولا يقرأها المترجم)."""
    import hashlib
    h = hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12]
    return os.path.join(CACHE_DIR, "patches", h)


def patch_unpack(archive, log=print):
    """يفك الباتش في مجلد مؤقت (مع حماية من المسارات الخارجة عن المجلد). يعيد مسار المجلد."""
    import tempfile
    import zipfile
    import shutil
    import subprocess
    if os.path.isdir(archive):
        return archive
    tmp = tempfile.mkdtemp(prefix="arabizer_patch_")
    low = archive.lower()
    if low.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                n = info.filename.replace("\\", "/")
                if info.is_dir() or PATCH_SKIP.search(n):
                    continue
                parts = [x for x in n.split("/") if x not in ("", ".")]
                if not parts or ".." in parts:
                    continue
                dst = os.path.join(tmp, *parts)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with z.open(info) as src, open(dst, "wb") as out:
                    shutil.copyfileobj(src, out)
    elif low.endswith(".7z"):
        _extract_7z(archive, tmp, log)
    else:  # rar: أدوات الفك المتوفرة على الجهاز (tar في الماك يدعم rar)
        ok = False
        for cmd in (["unar", "-q", "-f", "-o", tmp, archive], ["7z", "x", "-y", "-o" + tmp, archive],
                    ["7zz", "x", "-y", "-o" + tmp, archive], ["tar", "-xf", archive, "-C", tmp]):
            if shutil.which(cmd[0]):
                try:
                    if subprocess.run(cmd, capture_output=True, timeout=1800).returncode == 0:
                        ok = True
                        break
                except Exception:  # noqa
                    pass
        if not ok:
            raise RuntimeError("تعذر فك ملف rar على هذا الجهاز. فكّه بنفسك ثم اختر المجلد بدل الملف.")
    return tmp


def patch_dests(root):
    """الأماكن المحتملة لملفات الباتش: مجلد اللعبة ومجلدات المحرك، وداخل تطبيق الماك (.app)
    حيث تكون ملفات اللعبة فعلاً في نسخ ماك (app.nw لـ RPG Maker، autorun/game لـ Ren'Py، Data لـ Unity)."""
    j = os.path.join
    bases = [root]
    try:
        bases += [j(root, n) for n in sorted(os.listdir(root)) if n.endswith(".app")]
    except OSError:
        pass
    if root.endswith(".app"):
        bases = [root]
    out = [root]
    for b in bases:
        res = j(b, "Contents", "Resources")
        for sub in ([] if b == root and not root.endswith(".app") else [res]) + [
                j(res, "app.nw"), j(res, "app.nw", "www"), j(res, "app.nw", "www", "data"), j(res, "app.nw", "data"),
                j(res, "app"), j(res, "app", "www"), j(res, "autorun"), j(res, "autorun", "game"), j(res, "Data")]:
            if os.path.isdir(sub) and sub not in out:
                out.append(sub)
    for sub in ("game", "www", "www/data", "data"):
        d = j(root, sub)
        if os.path.isdir(d) and d not in out:
            out.append(d)
    return out


def patch_plan(root, src, engine=None, files=None, own=None):
    """يحدد أين توضع ملفات الباتش داخل اللعبة: يجرب حذف المجلدات الزائدة في أول المسار ومجلدات المحرك
    (game لـ Ren'Py، www لـ RPG Maker، وداخل تطبيق الماك)، ويختار الأكثر تطابقاً مع ملفات اللعبة الموجودة.
    own: ملفات الباتش نفسه (عند فحص باتش مركّب) لا تُحسب تطابقاً."""
    own = own or set()
    if files is None:
        files = []
        for r, ds, ns in os.walk(src):
            ds[:] = [d for d in ds if not PATCH_SKIP.search(d)]
            for n in ns:
                if not PATCH_SKIP.search(n):
                    files.append(os.path.relpath(os.path.join(r, n), src).replace(os.sep, "/"))
    if not files:
        raise RuntimeError("الباتش فاضي.")
    prefs = {""}
    for f in files:
        parts = f.split("/")[:-1]
        for i in range(1, min(len(parts), 4) + 1):
            prefs.add("/".join(parts[:i]) + "/")
    dests = patch_dests(root)
    inbundle = lambda d: ".app" + os.sep in d + os.sep and os.sep + "Contents" + os.sep in d + os.sep
    best = None
    for pr in prefs:
        sel = [f for f in files if f.startswith(pr)]
        if len(sel) < max(1, int(len(files) * 0.6)):
            continue
        for d in dests:
            score = 0
            for f in sel:
                rel = f[len(pr):]
                t = os.path.join(d, *rel.split("/"))
                if t in own:
                    continue
                if os.path.isfile(t):
                    score += 2
                elif "/" in rel and os.path.isdir(os.path.join(d, rel.split("/")[0])) \
                        and os.path.join(d, rel.split("/")[0]) not in own:
                    score += 1
            # بلا تطابق: نسخة ماك ملفاتها داخل التطبيق، فالتطبيق أولى من مجلد اللعبة الخارجي
            key = (score, len(sel), inbundle(d) if score == 0 else 0, -len(pr), d == root)
            if best is None or key > best[0]:
                best = (key, pr, d)
    score, pr, d = best[0][0], best[1], best[2]
    if score == 0:  # لا تطابق: ملفات سكربت Ren'Py مثلاً بدون مجلد game
        exts = {os.path.splitext(f)[1].lower() for f in files}
        if (engine == "renpy" or exts & {".rpy", ".rpyc", ".rpa"}) and os.path.isdir(os.path.join(root, "game")):
            d = os.path.join(root, "game")
            dirs = [f.split("/")[:-1] for f in files]
            common = []
            for parts in zip(*dirs) if dirs and all(dirs) else []:
                if len(set(parts)) == 1:
                    common.append(parts[0])
                else:
                    break
            pr = ("/".join(common) + "/") if common else ""
    mapping, ignored = [], []
    for f in files:
        if f.startswith(pr):
            mapping.append((os.path.join(src, *f.split("/")), os.path.join(d, *f[len(pr):].split("/"))))
        else:
            ignored.append(f)
    new = [m for m in mapping if not os.path.exists(m[1])]
    return {"src": src, "dest": d, "strip": pr, "files": mapping, "new": len(new),
            "replace": len(mapping) - len(new), "ignored": ignored, "score": score}


def patch_list(root):
    out = []
    base = patch_store(root)
    try:
        for pid in sorted(os.listdir(base)):
            try:
                out.append(json.load(open(os.path.join(base, pid, "manifest.json"), encoding="utf-8")))
            except (OSError, ValueError):
                pass
    except OSError:
        pass
    return out


def patch_install(root, plan, name, log=print):
    """يركّب الباتش: يحفظ كل ملف سيستبدله (ونسخته الأصلية المستخدمة للتعريب)، ثم ينسخ الملفات.
    الملف الذي له نسخة أصلية للتعريب: نسخة الباتش تصير هي الأصل الجديد، فالتعريب القادم يترجمها هي."""
    import shutil
    pid = time.strftime("%Y%m%d-%H%M%S")
    bak = os.path.join(patch_store(root), pid)
    items = []
    for src, dst in plan["files"]:
        rel = os.path.relpath(dst, root)
        it = {"rel": rel, "had_game": os.path.isfile(dst), "had_orig": False}
        if it["had_game"]:
            g = os.path.join(bak, "game", rel)
            os.makedirs(os.path.dirname(g), exist_ok=True)
            shutil.copy2(dst, g)
        b = os.path.join(root, BACKUP_DIR, rel)
        if os.path.isfile(b):
            o = os.path.join(bak, "orig", rel)
            os.makedirs(os.path.dirname(o), exist_ok=True)
            shutil.copy2(b, o)
            shutil.copy2(src, b)
            it["had_orig"] = True
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        items.append(it)
    man = {"id": pid, "name": name, "time": time.time(), "files": items,
           "new": plan["new"], "replace": plan["replace"]}
    os.makedirs(bak, exist_ok=True)
    json.dump(man, open(os.path.join(bak, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False)
    log("ركّبت %d ملف (%d جديد، %d مستبدل)" % (len(items), plan["new"], plan["replace"]))
    return man


def patch_uninstall(root, pid, log=print):
    """يزيل الباتش ويعيد الملفات كما كانت قبله."""
    import shutil
    bak = os.path.join(patch_store(root), pid)
    man = json.load(open(os.path.join(bak, "manifest.json"), encoding="utf-8"))
    for it in reversed(man["files"]):
        dst = os.path.join(root, it["rel"])
        if it["had_game"]:
            shutil.copy2(os.path.join(bak, "game", it["rel"]), dst)
        else:
            try:
                os.remove(dst)
            except OSError:
                pass
        if it.get("had_orig"):
            shutil.copy2(os.path.join(bak, "orig", it["rel"]), os.path.join(root, BACKUP_DIR, it["rel"]))
    shutil.rmtree(bak, ignore_errors=True)
    log("أزلت الباتش «%s»" % man.get("name"))
    return man


def patch_misplaced(root, man, engine=None):
    """باتش رُكّب في مكان لا تقرأه اللعبة (مثلاً www خارج تطبيق الماك): يعيد المكان الصحيح أو None."""
    its = man.get("files") or []
    if not its or any(it.get("had_game") or it.get("had_orig") for it in its):
        return None
    rels = [it["rel"].replace(os.sep, "/") for it in its if os.path.isfile(os.path.join(root, it["rel"]))]
    if not rels:
        return None
    own = {os.path.join(root, *r.split("/")) for r in rels}
    own |= {os.path.dirname(x) for x in own}
    try:
        plan = patch_plan(root, root, engine, files=rels, own=own)
    except Exception:  # noqa
        return None
    if plan["score"] <= 0 or plan["replace"] <= 0:
        return None
    return plan


def patch_relocate(root, pid, engine=None, log=print):
    """ينقل باتش مركّب في المكان الخطأ إلى المكان الصحيح (بنسخ احتياطية للملفات التي سيستبدلها)."""
    import shutil
    import tempfile
    bak = os.path.join(patch_store(root), pid)
    man = json.load(open(os.path.join(bak, "manifest.json"), encoding="utf-8"))
    if not patch_misplaced(root, man, engine):
        raise RuntimeError("الباتش في مكانه الصحيح.")
    tmp = tempfile.mkdtemp(prefix="arabizer_patch_")
    dirs = set()
    for it in man["files"]:
        a = os.path.join(root, it["rel"])
        if os.path.isfile(a):
            b = os.path.join(tmp, it["rel"])
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.move(a, b)
            dirs.add(os.path.dirname(a))
    for d in sorted(dirs, key=len, reverse=True):  # المجلدات التي أنشأها الباتش وصارت فاضية
        while d.startswith(root + os.sep) and d != root:
            try:
                os.rmdir(d)
            except OSError:
                break
            d = os.path.dirname(d)
    shutil.rmtree(bak, ignore_errors=True)
    plan = patch_plan(root, tmp, engine)
    try:
        return patch_install(root, plan, man.get("name") or pid, log)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _backup_once(root, path):
    """ينسخ الملف الأصلي إلى مجلد النسخ الاحتياطي قبل أول تعديل."""
    import shutil
    if not os.path.exists(path):
        return
    b = os.path.join(root, BACKUP_DIR, os.path.relpath(path, root))
    if not os.path.exists(b):
        os.makedirs(os.path.dirname(b), exist_ok=True)
        shutil.copy2(path, b)


def _record_installed(root, names):
    p = os.path.join(root, BACKUP_DIR, "installed.json")
    old = []
    if os.path.exists(p):
        try:
            old = json.load(open(p, encoding="utf-8"))
        except Exception:  # noqa
            old = []
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(sorted(set(old) | set(names)), open(p, "w", encoding="utf-8"), ensure_ascii=False)


def _extract_zip(zpath, dest, root):
    """يفك الضغط ويسجّل الملفات الجديدة (لإزالتها عند الاسترجاع)."""
    import zipfile
    new = []
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            target = os.path.join(dest, n)
            top = os.path.relpath(os.path.join(dest, n.split("/")[0]), root)
            if not os.path.exists(target) and top not in new:
                new.append(top)
        z.extractall(dest)
        for info in z.infolist():  # صلاحيات التشغيل على ماك/لينكس
            mode = info.external_attr >> 16
            if mode & 0o111 and os.name != "nt":
                os.chmod(os.path.join(dest, info.filename), mode & 0o777)
    _record_installed(root, [n for n in new if n != BACKUP_DIR])


def _pe_arch(path):
    try:
        with open(path, "rb") as f:
            d = f.read(4096)
        off = int.from_bytes(d[0x3C:0x40], "little")
        m = int.from_bytes(d[off + 4:off + 6], "little")
        return {0x8664: "x64", 0x14C: "x86", 0xAA64: "x64"}.get(m, "x64")
    except Exception:  # noqa
        return "x64"


def unity_info(root):
    """يجمع معلومات لعبة Unity: النظام، المعمارية، Mono/IL2CPP، الإصدار، TextMeshPro."""
    names = os.listdir(root)
    info = {"root": root, "platform": None, "arch": "x64", "il2cpp": False, "version": "", "year": 0,
            "tmp": False, "exe": None, "data": None}
    for n in names:
        if n.endswith("_Data") and os.path.isdir(os.path.join(root, n)):
            info["data"] = os.path.join(root, n)
            base = n[:-5]
            for cand in (base + ".exe", base + ".x86_64", base + ".x86", base):
                if os.path.isfile(os.path.join(root, cand)):
                    info["exe"] = cand
                    break
    apps = [n for n in names if n.endswith(".app") and os.path.isdir(os.path.join(root, n, "Contents", "Resources", "Data"))]
    if info["data"] and info["exe"] and info["exe"].endswith(".exe"):
        info["platform"] = "win"
        dll = os.path.join(root, "UnityPlayer.dll")
        info["arch"] = _pe_arch(dll if os.path.exists(dll) else os.path.join(root, info["exe"]))
        info["il2cpp"] = os.path.exists(os.path.join(root, "GameAssembly.dll"))
    elif apps:
        info["platform"] = "mac"
        info["exe"] = apps[0]
        info["data"] = os.path.join(root, apps[0], "Contents", "Resources", "Data")
        info["il2cpp"] = os.path.exists(os.path.join(root, apps[0], "Contents", "Frameworks", "GameAssembly.dylib"))
    elif info["data"]:
        info["platform"] = "linux"
        info["arch"] = "x86" if (info["exe"] or "").endswith(".x86") else "x64"
        info["il2cpp"] = os.path.exists(os.path.join(root, "GameAssembly.so"))
    d = info["data"]
    if d:
        for fn in ("globalgamemanagers", "data.unity3d", "mainData"):
            p = os.path.join(d, fn)
            if os.path.exists(p):
                with open(p, "rb") as f:
                    head = f.read(1 << 16)
                m = re.search(rb"((?:20\d\d|5|6000)\.\d+\.\d+[abfp]\d+)", head)
                if m:
                    info["version"] = m.group(1).decode()
                    y = int(info["version"].split(".")[0])
                    info["year"] = 2024 if y >= 6000 else (2016 if y == 5 else y)
                    break
        if os.path.exists(os.path.join(d, "Managed", "Unity.TextMeshPro.dll")):
            info["tmp"] = True
        else:
            meta = os.path.join(d, "il2cpp_data", "Metadata", "global-metadata.dat")
            if os.path.exists(meta):
                with open(meta, "rb") as f:
                    info["tmp"] = b"TMPro" in f.read()
    return info


def xunity_installed(root):
    pl = os.path.join(root, "BepInEx", "plugins")
    return os.path.isdir(pl) and any("XUnity" in n for n in os.listdir(pl))


def _set_ini(path, values):
    """يعدّل مفاتيح ملف INI مع الإبقاء على بقية الإعدادات."""
    lines = open(path, encoding="utf-8-sig").read().splitlines() if os.path.exists(path) else []
    for sec, kv in values.items():
        start = None
        for i, l in enumerate(lines):
            if l.strip().lower() == "[%s]" % sec.lower():
                start = i
                break
        if start is None:
            lines += ["", "[%s]" % sec]
            start = len(lines) - 1
        end = start + 1
        while end < len(lines) and not lines[end].strip().startswith("["):
            end += 1
        for k, v in kv.items():
            for i in range(start + 1, end):
                if lines[i].split("=", 1)[0].strip().lower() == k.lower():
                    lines[i] = "%s=%s" % (k, v)
                    break
            else:
                lines.insert(end, "%s=%s" % (k, v))
                end += 1
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def _extract_7z(archive, dest, log=print):
    import shutil
    import subprocess
    os.makedirs(dest, exist_ok=True)
    tries = [["7z", "x", "-y", "-o" + dest, archive], ["7za", "x", "-y", "-o" + dest, archive],
             ["7zz", "x", "-y", "-o" + dest, archive], ["bsdtar", "-xf", archive, "-C", dest]]
    if sys.platform in ("win32", "darwin"):
        tries.append(["tar", "-xf", archive, "-C", dest])  # tar في ويندوز وماك يدعم 7z
    for cmd in tries:
        if shutil.which(cmd[0]):
            r = subprocess.run(cmd, capture_output=True, creationflags=_NOWIN)
            if r.returncode == 0 and os.listdir(dest):
                return True
    try:
        import py7zr  # noqa
    except ImportError:
        log("تثبيت أداة فك 7z ...")
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "py7zr"],
                       capture_output=True, creationflags=_NOWIN)
        import py7zr  # noqa
    with py7zr.SevenZipFile(archive) as z:
        z.extractall(dest)
    return True


def _pick_tmp_bundle(folder, year):
    """يختار حزمة خط TextMeshPro الأقرب لإصدار Unity، مع تفضيل الخطوط الشاملة (Arial Unicode / Noto)."""
    best = None
    for r, _, names in os.walk(folder):
        for n in names:
            low = n.lower()
            if low.endswith((".txt", ".md", ".png", ".jpg", ".manifest")):
                continue
            years = [int(y) for y in re.findall(r"(20[12]\d)", low)] or ([2017] if "u5" in low else [])
            by = max([y for y in years if y <= (year or 2019)] or [0])
            pref = 3 if ("arialuni" in low or "arial_uni" in low) else 2 if "noto" in low and "cjk" not in low else 1 if "arial" in low else 0
            score = (by, pref)
            if by and (best is None or score > best[0]):
                best = (score, os.path.join(r, n))
    return best[1] if best else None


def install_unity_mod(root, log=print, progress=None, source_lang="en"):
    """يثبّت BepInEx + XUnity.AutoTranslator ويضبطهما للعربية والخط العربي والترجمة المباشرة."""
    u = unity_info(root)
    if not u["platform"]:
        raise RuntimeError("لم أتعرف على ملفات تشغيل لعبة Unity في هذا المجلد.")
    log("Unity %s — %s %s — %s%s" % (u["version"] or "?", u["platform"], u["arch"],
                                   "IL2CPP" if u["il2cpp"] else "Mono", " — TextMeshPro" if u["tmp"] else ""))
    if not xunity_installed(root):
        if u["il2cpp"]:
            if u["platform"] != "win":
                raise RuntimeError("ألعاب Unity بنظام IL2CPP مدعومة تلقائياً لنسخ ويندوز فقط.")
            bep = _cached(BEPINEX6_URL % u["arch"], "BepInEx6_il2cpp_%s.zip" % u["arch"], log, progress)
            xu = _cached(XUNITY_IL2CPP_URL, "XUnity_IL2CPP.zip", log, progress)
        else:
            plat = {"win": "win_" + u["arch"], "linux": "linux_" + u["arch"], "mac": "macos_universal"}[u["platform"]]
            bep = _cached(BEPINEX5_URL % plat, "BepInEx5_%s.zip" % plat, log, progress)
            xu = _cached(XUNITY_URL, "XUnity_BepInEx5.zip", log, progress)
        if not os.path.isdir(os.path.join(root, "BepInEx", "core")):
            log("تثبيت BepInEx ...")
            _extract_zip(bep, root, root)
        log("تثبيت XUnity.AutoTranslator ...")
        _extract_zip(xu, root, root)
        if u["platform"] in ("mac", "linux"):
            sh = os.path.join(root, "run_bepinex.sh")
            if os.path.exists(sh):
                t = open(sh, encoding="utf-8").read()
                t = re.sub(r'(?m)^executable_name=".*"', 'executable_name="%s"' % u["exe"], t)
                open(sh, "w", encoding="utf-8").write(t)
                os.chmod(sh, 0o755)
    # ---- الخطوط ----
    ugui_font = "Arial" if u["platform"] == "win" else ("Arial Unicode MS" if u["platform"] == "mac" else "Noto Sans Arabic")
    tmp_font = ""
    if u["tmp"]:
        if u["year"] >= 2023:
            tmp_font = ugui_font  # TextMeshPro 3.2+ يقبل اسم خط النظام مباشرة
        else:
            try:
                arc = _cached(TMP_FONTS_URL, "TMP_Font_AssetBundles.7z", log, progress)
                ex = os.path.join(CACHE_DIR, "tmp_fonts")
                if not os.path.isdir(ex) or not os.listdir(ex):
                    log("فك حزم خطوط TextMeshPro ...")
                    _extract_7z(arc, ex, log)
                pick = _pick_tmp_bundle(ex, u["year"])
                if pick:
                    import shutil
                    dst = os.path.join(root, "ArabizerFonts", os.path.basename(pick))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(pick, dst)
                    _record_installed(root, ["ArabizerFonts"])
                    tmp_font = "ArabizerFonts/" + os.path.basename(pick)
                    log("خط TextMeshPro: " + os.path.basename(pick))
            except Exception as e:  # noqa
                log("تعذر تجهيز خط TextMeshPro: %s" % e)
            if not tmp_font:
                tmp_font = ugui_font
    cfg = os.path.join(root, "BepInEx", "config", "AutoTranslatorConfig.ini")
    _set_ini(cfg, {
        "Service": {"Endpoint": "CustomTranslate", "FallbackEndpoint": ""},
        "General": {"Language": "ar", "FromLanguage": source_lang if source_lang and source_lang != "auto" else "en"},
        "Custom": {"Url": "http://127.0.0.1:%d/translate" % LIVE_PORT},
        # الخط العربي كخط أساسي لنصوص TextMeshPro: «الخط الاحتياطي» لا يعمل في بعض الألعاب (مثل Digimon Survive)
        # فتظهر مربعات. ولا نضعه في الاثنين معاً: حزمة الخط لا تُحمَّل مرتين.
        "Behaviour": {"OverrideFont": ugui_font,
                      "OverrideFontTextMeshPro": tmp_font if tmp_font.startswith("ArabizerFonts/") else "",
                      "FallbackFontTextMeshPro": "" if tmp_font.startswith("ArabizerFonts/") else tmp_font,
                      "MaxCharactersPerTranslation": "1000"},
    })
    _record_installed(root, [os.path.relpath(cfg, root)])
    return u


# ---------------- RPG Maker: خط عربي ----------------
def install_rpgmaker_font(data_dir, root, log=print):
    import shutil
    base = os.path.dirname(data_dir)  # www (MV) أو مجلد اللعبة (MZ)
    try:
        font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
    except Exception as e:  # noqa
        log("تعذر تحميل الخط العربي (سيُستخدم خط النظام): %s" % e)
        install_mz_no_autortl(base, root, log)
        return
    fdir = os.path.join(base, "fonts")
    os.makedirs(fdir, exist_ok=True)
    dst = os.path.join(fdir, ARABIC_FONT_NAME)
    if not os.path.exists(dst):
        shutil.copy2(font, dst)
        _record_installed(root, [os.path.relpath(dst, root)])
    face = ('\n/* Arabizer */\n@font-face { font-family: %s; src: url("%s"); unicode-range: ' + AR_RANGES + '; }\n')
    targets = [(os.path.join(fdir, "gamefont.css"), "GameFont", ARABIC_FONT_NAME),  # MV
               (os.path.join(base, "css", "game.css"), '"rmmz-mainfont"', "../fonts/" + ARABIC_FONT_NAME)]  # MZ
    for css, fam, url in targets:
        if os.path.exists(css):
            t = open(css, encoding="utf-8", errors="replace").read()
            if "Arabizer" not in t:
                _backup_once(root, css)
                # الخط العربي يُضاف لكل خطوط اللعبة المعرّفة (لا الخط الرئيسي فقط) فلا تظهر مربعات
                fams = [fam] + [f_ for f_ in re.findall(r"font-family\s*:\s*([^;}{]+?)\s*;", t)
                                if f_.strip().strip("'\"").lower() not in (fam.strip('"').lower(), "inherit")]
                seen_ = []
                for f_ in fams:
                    if f_ not in seen_:
                        seen_.append(f_)
                with open(css, "a", encoding="utf-8") as f:
                    for f_ in seen_:
                        f.write(face % (f_, url))
                log("أُضيف الخط العربي إلى " + os.path.basename(css))
    install_mz_no_autortl(base, root, log)


MZ_NO_RTL_JS = """// أضافه معرّب الألعاب: النص العربي مُجهَّز مسبقاً بالاتجاه الصحيح،
// فنوقف العكس التلقائي في RPG Maker MZ حتى لا يُعكس مرتين.
(function () {
    if (typeof Utils !== "undefined") {
        Utils.containsArabic = function () { return false; };
    }
})();
"""


def install_mz_no_autortl(base, root, log=print):
    """RPG Maker MZ يعكس النص العربي تلقائياً؛ نوقف ذلك لأن نصوصنا مجهزة مسبقاً."""
    js = os.path.join(base, "js")
    pj = os.path.join(js, "plugins.js")
    if not (os.path.isfile(os.path.join(js, "rmmz_core.js")) and os.path.isfile(pj)):
        return False
    plug = os.path.join(js, "plugins", "Arabizer_NoAutoRTL.js")
    try:
        os.makedirs(os.path.dirname(plug), exist_ok=True)
        new_file = not os.path.exists(plug)
        with open(plug, "w", encoding="utf-8") as f:
            f.write(MZ_NO_RTL_JS)
        if new_file:
            _record_installed(root, [os.path.relpath(plug, root)])
        t = open(pj, encoding="utf-8", errors="replace").read()
        if "Arabizer_NoAutoRTL" not in t:
            m = re.search(r"\$plugins\s*=\s*\[", t)
            if not m:
                return False
            _backup_once(root, pj)
            entry = '\n{"name":"Arabizer_NoAutoRTL","status":true,"description":"Arabizer","parameters":{}},'
            t = t[:m.end()] + entry + t[m.end():]
            with open(pj, "w", encoding="utf-8") as f:
                f.write(t)
            log("أُوقف العكس التلقائي للعربية في RPG Maker MZ")
        return True
    except OSError as e:
        log("تعذر تجهيز اتجاه النص في MZ: %s" % e)
        return False


RPGM_LIVE_JS = r"""// Arabizer_Live.js — أضافه معرّب الألعاب: ترجمة حية للنصوص التي لم تُترجم في ملفات اللعبة
// (نصوص الإضافات والقوائم المكتوبة داخل الكود). يعمل فقط وبرنامج المعرّب مفتوح، ويُتجاهل بهدوء غير ذلك.
(function () {
    var PORT = __PORT__, MODE = "__MODE__", WRAP = __WRAP__;
    var cache = {}, pending = {}, dirty = false, lastFail = 0;
    var AR = /[؀-ۿﭐ-﷿ﹰ-﻿]/;
    var WORD = /[A-Za-z]{2,}/;
    function bare(s) {
        return s.replace(/\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z]+<[^>]*>|\\[{}\\.|!><^$G]|\\[A-Za-z]{1,3}/g, " ");
    }
    function want(s) {
        return typeof s === "string" && s.length > 1 && s.length < 3000 && !AR.test(s) && WORD.test(bare(s))
            && !/^[\w\-\/\.]+\.(png|ogg|m4a|json|js|webm)$/i.test(s);
    }
    function up() { return Date.now() - lastFail > 30000; }
    function url(s, wait) {
        return "http://127.0.0.1:" + PORT + "/?mode=" + MODE + "&wrap=" + WRAP + "&wait=" + wait +
            "&text=" + encodeURIComponent(s);
    }
    function getSync(s) {
        try {
            var x = new XMLHttpRequest();
            x.open("GET", url(s, 10), false);
            x.send();
            if (x.status === 200 && x.responseText) { return x.responseText; }
        } catch (e) { lastFail = Date.now(); }
        return null;
    }
    function getAsync(s) {
        if (pending[s]) { return; }
        pending[s] = 1;
        try {
            var x = new XMLHttpRequest();
            x.open("GET", url(s, 60), true);
            x.timeout = 65000;
            x.onload = function () {
                if (x.status === 200 && x.responseText) { cache[s] = x.responseText; dirty = true; }
                delete pending[s];
            };
            x.onerror = x.ontimeout = function () { delete pending[s]; lastFail = Date.now(); };
            x.send();
        } catch (e) { delete pending[s]; }
    }
    function tr(s, sync) {
        if (!want(s)) { return s; }
        if (cache[s]) { return cache[s]; }
        if (!up()) { return s; }
        if (sync) {
            var r = getSync(s);
            if (r) { cache[s] = r; return r; }
            return s;
        }
        getAsync(s);
        return s;
    }
    window.Arabizer_tr = tr;

    // النص العربي مُجهّز مسبقاً بالاتجاه الصحيح: نوقف العكس التلقائي في MZ
    if (typeof Utils !== "undefined" && Utils.containsArabic) {
        Utils.containsArabic = function () { return false; };
    }

    // F8: «هذه الجملة غلط» — تُحفظ الرسالة الحالية للمراجعة في معرّب الألعاب
    var lastMsg = null;
    if (typeof document !== "undefined") {
        document.addEventListener("keydown", function (ev) {
            if (ev.keyCode !== 119 || !lastMsg) return;
            try {
                var fs = require("fs"), path = require("path");
                var base = path.dirname(process.mainModule.filename);
                fs.appendFileSync(path.join(base, "arabizer_flags.txt"), JSON.stringify(lastMsg) + "\n");
                if (typeof SoundManager !== "undefined") SoundManager.playOk();
            } catch (e) {}
        });
    }
    // الرسائل: تُترجم الرسالة كاملة (كل أسطرها معاً) قبل عرضها
    if (typeof Window_Message !== "undefined") {
        var _start = Window_Message.prototype.startMessage;
        Window_Message.prototype.startMessage = function () {
            try {
                var t = $gameMessage._texts;
                if (t && t.length) {
                    var whole = t.join("\n");
                    lastMsg = { text: whole };
                    if (want(whole)) {
                        var r = tr(whole, true);
                        if (r !== whole) { $gameMessage._texts = r.split("\n"); lastMsg = { src: whole, text: r }; }
                    }
                }
                if ($gameMessage._speakerName && want($gameMessage._speakerName)) {
                    $gameMessage._speakerName = tr($gameMessage._speakerName, true);
                }
            } catch (e) {}
            return _start.apply(this, arguments);
        };
    }
    // إضافات الرسائل (Yanfly Message Core) تدمج أسطر الرسالة حين يكون «التفاف الكلمات» مفعلاً ثم تعيد تقسيمها،
    // فيختلط ترتيب الجمل العربية المجهّزة سطراً سطراً. نوقفه للنص العربي فقط (أسطره مقسّمة مسبقاً).
    if (typeof Window_Base !== "undefined" && Window_Base.prototype.setWordWrap) {
        var _sww = Window_Base.prototype.setWordWrap;
        Window_Base.prototype.setWordWrap = function (text) {
            if (/[\uFB50-\uFDFF\uFE70-\uFEFF]/.test(String(text))) {
                var r = _sww.call(this, String(text).replace(/<(?:WordWrap)>/gi, ""));
                this._wordWrap = false;
                return r;
            }
            return _sww.apply(this, arguments);
        };
    }
    // الخيارات
    if (typeof Game_Message !== "undefined") {
        var _setChoices = Game_Message.prototype.setChoices;
        Game_Message.prototype.setChoices = function (choices) {
            try {
                if (choices && choices.map) {
                    arguments[0] = choices.map(function (c) { return tr(c, true); });
                }
            } catch (e) {}
            return _setChoices.apply(this, arguments);
        };
    }
    // كل نص يُرسم (القوائم ونصوص الإضافات): يُترجم في الخلفية ثم تُحدَّث النوافذ
    if (typeof Bitmap !== "undefined") {
        var _draw = Bitmap.prototype.drawText;
        Bitmap.prototype.drawText = function (text) {
            if (typeof text === "string" && text.length > 1) { arguments[0] = tr(text, false); }
            return _draw.apply(this, arguments);
        };
    }
    if (typeof Window_Base !== "undefined") {
        var _dte = Window_Base.prototype.drawTextEx;
        Window_Base.prototype.drawTextEx = function (text) {
            if (typeof text === "string") { arguments[0] = tr(text, false); }
            return _dte.apply(this, arguments);
        };
    }
    setInterval(function () {
        if (!dirty) { return; }
        dirty = false;
        try {
            var sc = SceneManager._scene;
            var layer = sc && sc._windowLayer;
            (layer ? layer.children : []).forEach(function (w) {
                if (w && w.refresh && !(typeof Window_Message !== "undefined" && w instanceof Window_Message)) {
                    try { w.refresh(); } catch (e) {}
                }
            });
        } catch (e) {}
    }, 400);
})();
"""


def install_rpgm_live(base, root, mode, wrap, log=print):
    """يضيف إضافة الترجمة الحية آخر قائمة إضافات RPG Maker MV/MZ."""
    js = os.path.join(base, "js")
    pj = os.path.join(js, "plugins.js")
    if not os.path.isfile(pj):
        return False
    plug = os.path.join(js, "plugins", "Arabizer_Live.js")
    try:
        os.makedirs(os.path.dirname(plug), exist_ok=True)
        new_file = not os.path.exists(plug)
        code = (RPGM_LIVE_JS.replace("__PORT__", str(LIVE_PORT)).replace("__MODE__", mode or "reshape_reverse_lro")
                .replace("__WRAP__", str(int(wrap or 0))))
        with open(plug, "w", encoding="utf-8") as f:
            f.write(code)
        if new_file:
            _record_installed(root, [os.path.relpath(plug, root)])
        t = open(pj, encoding="utf-8", errors="replace").read()
        if "Arabizer_Live" not in t:
            end = t.rfind("]")
            if end < 0 or not re.search(r"\$plugins\s*=\s*\[", t):
                return False
            _backup_once(root, pj)
            before = t[:end].rstrip()
            sep = "" if before.endswith("[") else ","
            entry = sep + '\n{"name":"Arabizer_Live","status":true,"description":"Arabizer live translation","parameters":{}}\n'
            t = before + entry + t[end:]
            with open(pj, "w", encoding="utf-8") as f:
                f.write(t)
            log("أُضيفت الترجمة الحية لنصوص اللعبة غير المترجمة")
        return True
    except OSError as e:
        log("تعذر إضافة الترجمة الحية: %s" % e)
        return False


# ---------------- Ren'Py: استبدال الخطوط بخط يدعم العربية ----------------
def renpy_setup_script(game_dir):
    fonts = set()
    for r, dirs, names in os.walk(game_dir):
        dirs[:] = [d for d in dirs if d not in ("cache", "saves", "tl")]
        for n in names:
            if n.lower().endswith((".ttf", ".otf", ".ttc")):
                fonts.add(os.path.relpath(os.path.join(r, n), game_dir).replace("\\", "/"))
            elif n.endswith(".rpy"):
                try:
                    for m in re.finditer(r'["\']([^"\']+\.(?:ttf|otf|ttc))["\']', open(os.path.join(r, n), encoding="utf-8", errors="ignore").read()):
                        fonts.add(m.group(1))
                except Exception:  # noqa
                    pass
    fonts.add("DejaVuSans.ttf")
    fonts.discard("DejaVuSans-Bold.ttf")
    lst = ",\n        ".join(repr(f) for f in sorted(fonts))
    return RENPY_SETUP_TMPL % lst


RENPY_SETUP_TMPL = """# أضافه معرّب الألعاب — يفعّل العربية (الاتجاه + ربط الحروف + خط يدعم العربية)
init -10 python:
    config.rtl = True

init 999 python:
    for _ar_f in [
        %s
    ]:
        for _ar_i in (False, True):
            config.font_replacement_map[_ar_f, False, _ar_i] = ("DejaVuSans.ttf", False, _ar_i)
            config.font_replacement_map[_ar_f, True, _ar_i] = ("DejaVuSans-Bold.ttf", False, _ar_i)
"""


# ---------------- Ren'Py: تعريب بدون تعديل ملفات اللعبة ----------------
def _is_renpy_game_dir(g):
    if not os.path.isdir(g):
        return False
    try:
        names = os.listdir(g)
    except OSError:
        return False
    if os.path.isdir(os.path.join(os.path.dirname(g), "renpy")):
        return True
    if any(n.endswith((".rpy", ".rpa", ".rpyc")) for n in names):
        return True
    for n in names:  # سكربتات داخل مجلدات فرعية (مثل game/rpy)
        sub = os.path.join(g, n)
        if os.path.isdir(sub):
            try:
                if any(x.endswith((".rpy", ".rpyc")) for x in os.listdir(sub)):
                    return True
            except OSError:
                pass
    return False


def find_renpy_game_dir(f):
    """يجد مجلد game الخاص بـ Ren'Py، بما فيه داخل تطبيقات ماك (.app)."""
    if not os.path.isdir(f):
        return None
    cands = [f] if os.path.basename(f) == "game" else []
    cands += [os.path.join(f, "game"), os.path.join(f, "Contents", "Resources", "autorun", "game")]
    try:
        for n in os.listdir(f):
            if n.endswith(".app"):
                cands.append(os.path.join(f, n, "Contents", "Resources", "autorun", "game"))
    except OSError:
        pass
    for g in cands:
        if _is_renpy_game_dir(g):
            parent = os.path.dirname(g)
            if os.path.basename(g) != "game" and not os.path.isdir(os.path.join(parent, "renpy")):
                continue
            return g
    return None


def _renpy_unescape(s):
    s = re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s)
    return re.sub(r"[ \t]+", " ", s)


RENPY_UI_LINE = re.compile(r'^\s*(?:textbutton|text|label|tooltip)\s+(?:_\()?"((?:[^"\\]|\\.)*)"')
RENPY_CHARNAME = re.compile(r'Character\(\s*(?:_\(\s*)?"((?:[^"\\]|\\.)+)"')
RENPY_UNDERSCORE = re.compile(r'_\(\s*"((?:[^"\\]|\\.)*)"\s*\)')


def _renpy_scan_text(txt, add):
    in_python = 0
    for line in txt.splitlines():
        s = line.strip()
        ind = len(line) - len(line.lstrip())
        if in_python and s and ind <= in_python - 1:
            in_python = 0
        if re.match(r"^(init\s.*)?python\b.*:$|^\$?\s*python\s*:", s) or s.startswith("init python"):
            in_python = ind + 1
        for m in RENPY_UNDERSCORE.finditer(line):
            add(m.group(1))
        for m in RENPY_CHARNAME.finditer(line):  # أسماء الشخصيات
            add(m.group(1))
        if in_python or s.startswith("#") or '"""' in s:
            continue
        m = RENPY_UI_LINE.match(line)
        if m:
            add(m.group(1))
            continue
        m = RENPY_LINE.match(line)
        if not m:
            continue
        words = m.group(2).split()
        if words and (words[0] in RENPY_SKIP or "=" in m.group(2)):
            continue
        text = m.group(3)
        if words and " " not in text.strip() and text.strip().islower() and not m.group(4).strip().endswith(":"):
            continue
        add(text)


def renpy_extract(game_dir, log=None):
    """يستخرج نصوص الحوار والخيارات والواجهة من .rpy و .rpyc وأرشيفات .rpa — دون تعديل أي ملف."""
    out, seen = [], set()
    stats = {"rpy": 0, "rpyc": 0, "rpa": 0, "fail": 0}

    def add_raw(s):
        s = _renpy_unescape(s)
        if s.strip() and s not in seen and looks_translatable(s):
            seen.add(s)
            out.append(s)

    def add_exact(s):  # من .rpyc: النص كما يراه Ren'Py تماماً
        if isinstance(s, str) and s.strip() and s not in seen and looks_translatable(s):
            seen.add(s)
            out.append(s)
    skipdirs = ("tl", "cache", "saves", "renpy", "python-packages")
    loose_rpy = set()
    for p in _walk_files(game_dir, {".rpy"}, skip=skipdirs):
        if os.path.basename(p).startswith(("zz_arabizer", "zz_arabic_rtl")):
            continue
        try:
            txt, _ = _read_text(p)
        except Exception:  # noqa
            continue
        loose_rpy.add(os.path.relpath(p, game_dir).replace("\\", "/"))
        _renpy_scan_text(txt, add_raw)
        stats["rpy"] += 1
    for p in _walk_files(game_dir, {".rpyc"}, skip=skipdirs):
        rel = os.path.relpath(p, game_dir).replace("\\", "/")
        if rel[:-1] in loose_rpy or os.path.basename(p).startswith(("zz_arabizer", "zz_arabic_rtl")):
            continue
        try:
            rpyc_strings(rpyc_load(open(p, "rb").read()), add_exact)
            stats["rpyc"] += 1
        except Exception:  # noqa
            stats["fail"] += 1
    for p in _walk_files(game_dir, {".rpa"}, skip=skipdirs):
        try:
            idx = rpa_index(p)
        except Exception:  # noqa
            idx = None
        if not idx:
            stats["fail"] += 1
            continue
        stats["rpa"] += 1
        names = set(idx)
        for name, ent in idx.items():
            low = name.lower()
            try:
                if low.endswith(".rpy") and not low.startswith(("renpy/", "tl/")):
                    _renpy_scan_text(rpa_read(p, ent).decode("utf-8", "replace"), add_raw)
                    stats["rpy"] += 1
                elif low.endswith(".rpyc") and name[:-1] not in names and name[:-1] not in loose_rpy \
                        and not low.startswith(("renpy/", "tl/")):
                    rpyc_strings(rpyc_load(rpa_read(p, ent)), add_exact)
                    stats["rpyc"] += 1
            except Exception:  # noqa
                stats["fail"] += 1
    if log:
        log("Ren'Py: قُرئ %(rpy)d سكربت نصي و %(rpyc)d سكربت مُجهّز و %(rpa)d أرشيف (تعذر %(fail)d)" % stats)
    return out


# ---------------- Ren'Py: قراءة الأرشيفات .rpa والسكربتات المُجهّزة .rpyc (قراءة فقط، بدون تنفيذ أي كود) ----------------
class _PDummy(object):
    """بديل آمن لأي صنف داخل ملفات Ren'Py: يحفظ البيانات فقط ولا ينفّذ شيئاً."""
    def __new__(cls, *args, **kw):
        o = object.__new__(cls)
        o.__dict__.update(_args=args, _items=[], _d={})
        return o

    def __init__(self, *a, **k):
        pass

    def __setstate__(self, state):
        if isinstance(state, tuple) and len(state) == 2:
            for part in state:
                if isinstance(part, dict):
                    self.__dict__.update({k: v for k, v in part.items() if isinstance(k, str)})
        elif isinstance(state, dict):
            self.__dict__.update({k: v for k, v in state.items() if isinstance(k, str)})
        else:
            self.__dict__["_state"] = state

    def append(self, x):
        self._items.append(x)

    def extend(self, xs):
        self._items.extend(xs)

    def add(self, x):
        self._items.append(x)

    def __setitem__(self, k, v):
        self._d[k] = v


_PDUMMY_TYPES = {}
_SAFE_BUILTINS = {"set", "frozenset", "list", "dict", "tuple", "str", "int", "float", "bytes", "bytearray",
                  "complex", "bool", "slice", "range", "unicode", "long", "object"}


def _safe_reconstructor(cls, base=None, state=None):
    if isinstance(cls, type) and issubclass(cls, _PDummy):
        o = cls.__new__(cls)
        if state is not None:
            o._args = (state,)
        return o
    return _PDummy()


import pickle as _pickle


class _SafeUnpickler(_pickle.Unpickler):
    def find_class(self, module, name):
        if module in ("builtins", "__builtin__") and name in _SAFE_BUILTINS:
            import builtins
            return getattr(builtins, {"unicode": "str", "long": "int"}.get(name, name))
        if module in ("copyreg", "copy_reg") and name == "_reconstructor":
            return _safe_reconstructor
        key = (module, name)
        t = _PDUMMY_TYPES.get(key)
        if t is None:
            t = _PDUMMY_TYPES[key] = type(str(name), (_PDummy,), {"__module__": str(module)})
        return t


def _safe_loads(raw):
    return _SafeUnpickler(io.BytesIO(raw), encoding="utf-8", errors="replace").load()


def rpa_index(path):
    """يقرأ فهرس أرشيف Ren'Py. يعيد dict: الاسم -> (الإزاحة، الطول، البادئة) أو None."""
    import zlib
    with open(path, "rb") as f:
        header = f.readline()
        parts = header.split()
        try:
            if header.startswith(b"RPA-3.0"):
                off, key = int(parts[1], 16), int(parts[2], 16)
            elif header.startswith(b"RPA-3.2"):
                off, key = int(parts[1], 16), int(parts[3], 16)
            elif header.startswith(b"RPA-2.0"):
                off, key = int(parts[1], 16), 0
            else:
                return None
        except (IndexError, ValueError):
            return None
        f.seek(off)
        idx = _safe_loads(zlib.decompress(f.read()))
    out = {}
    for name, entries in (idx.items() if isinstance(idx, dict) else []):
        if isinstance(name, bytes):
            name = name.decode("utf-8", "replace")
        try:
            e = entries[0]
            prefix = e[2] if len(e) > 2 else b""
            if isinstance(prefix, str):
                prefix = prefix.encode("latin-1", "replace")
            out[name] = (e[0] ^ key, e[1] ^ key, prefix)
        except Exception:  # noqa
            continue
    return out


def rpa_read(path, entry):
    o, l, prefix = entry
    with open(path, "rb") as f:
        f.seek(o)
        return prefix + f.read(l - len(prefix))


def rpyc_load(data):
    """يفك سكربت Ren'Py المُجهّز إلى بيانات (شجرة العبارات) دون تنفيذ أي كود."""
    import struct
    import zlib
    raw = data
    if data.startswith(b"RENPY RPC2"):
        pos, raw = 10, None
        while pos + 12 <= len(data):
            slot, start, length = struct.unpack("<III", data[pos:pos + 12])
            if slot == 0:
                break
            if slot == 1:
                raw = data[start:start + length]
                break
            pos += 12
        if raw is None:
            raise ValueError("no slot 1")
    return _safe_loads(zlib.decompress(raw))


_LIT_RE = re.compile(r'^\s*(?:_{1,2}\(\s*)?[ruRU]?(["\'])((?:\\.|(?!\1).)*)\1\s*\)?\s*$', re.S)
_CHAR_RE = re.compile(r'Character\(\s*(?:_\(\s*)?[ruRU]?(["\'])((?:\\.|(?!\1).)+)\1')


def rpyc_strings(tree, add):
    """يجمع نصوص العرض من شجرة Ren'Py: الحوارات، الخيارات، أسماء الشخصيات، نصوص الشاشات."""
    seen, stack, n = set(), [tree], 0

    def code_of(o):
        if isinstance(o, str):
            return o
        if isinstance(o, _PDummy):
            if o._args and isinstance(o._args[0], str):
                return o._args[0]
            src = o.__dict__.get("source")
            if src is not None and src is not o:
                return code_of(src)
        return None

    while stack and n < 3000000:
        o = stack.pop()
        n += 1
        if isinstance(o, (list, tuple, set, frozenset)):
            stack.extend(o)
            continue
        if isinstance(o, dict):
            stack.extend(o.values())
            continue
        if not isinstance(o, _PDummy) or id(o) in seen:
            continue
        seen.add(id(o))
        cls = type(o).__name__
        d = o.__dict__
        if cls in ("Say", "TranslateSay") and isinstance(d.get("what"), str):
            add(d["what"])
        elif cls == "Menu":
            for it in d.get("items") or []:
                if isinstance(it, (list, tuple)) and it and isinstance(it[0], str):
                    add(it[0])
        if cls in ("PyExpr", "PyCode"):
            code = code_of(o)
            if code:
                m = _LIT_RE.match(code)
                if m:
                    add(m.group(2).replace('\\"', '"').replace("\\'", "'"))
                for m in _CHAR_RE.finditer(code):
                    add(m.group(2))
        stack.extend(v for k, v in d.items() if k not in ("_d",))
        stack.extend(d.get("_d", {}).values())


def find_backups(folder):
    """يبحث عن نسخ احتياطية في المجلد وما حوله (لإصلاح تعريبات سابقة)."""
    f = os.path.abspath(folder)
    cands = [f, os.path.dirname(f), os.path.dirname(os.path.dirname(f))]
    try:
        cands += [os.path.join(f, n) for n in os.listdir(f) if os.path.isdir(os.path.join(f, n))]
    except OSError:
        pass
    return [c for c in dict.fromkeys(cands) if os.path.isdir(os.path.join(c, BACKUP_DIR)) or
            (c == f and _old_backup(c))]


RENPY_SCRIPT = r'''# أضافه معرّب الألعاب — لا يعدّل ملفات اللعبة، بل يستبدل النص عند عرضه.
# للإزالة: احذف zz_arabizer.rpy و zz_arabizer.rpyc و arabizer_ar.json أو اضغط «استرجاع الأصل».
init -10 python:
    config.rtl = True

init 999 python:
    import json as _ar_json, os as _ar_os, time as _ar_time, re as _ar_re
    # يعمل مع Ren'Py 8 (Python 3) و Ren'Py 7 والأقدم (Python 2)
    try:
        _ar_text = basestring  # Python 2
    except NameError:
        _ar_text = str
    try:
        import urllib.request as _ar_req, urllib.error as _ar_err
        from urllib.parse import quote as _ar_quote
    except ImportError:
        try:
            import urllib2 as _ar_req
            _ar_err = _ar_req
            from urllib import quote as _ar_quote
        except Exception:
            _ar_req = None
    _ar_path = _ar_os.path.join(config.gamedir, "arabizer_ar.json")
    try:
        with open(_ar_path, "rb") as _ar_f:
            _ar_map = _ar_json.loads(_ar_f.read().decode("utf-8"))
    except Exception:
        _ar_map = {}
    _ar_state = {"down": 0.0, "errs": set()}
    import threading as _ar_th

    def _ar_spawn(fn, *args):
        _t = _ar_th.Thread(target=fn, args=args)
        _t.daemon = True  # Python 2 لا يقبل daemon= في الإنشاء
        _t.start()
    _ar_lock = _ar_th.Lock()
    _ar_slots = _ar_th.Semaphore(6)
    _ar_pending = set()

    def _ar_save():
        try:
            with _ar_lock:
                data = _ar_json.dumps(_ar_map, ensure_ascii=False)
            if not isinstance(data, bytes):
                data = data.encode("utf-8")
            with open(_ar_path, "wb") as _f:
                _f.write(data)
        except Exception:
            pass

    def _ar_is_ar(s):
        return any(u"\u0600" <= ch <= u"\u06ff" or u"\ufb50" <= ch <= u"\ufeff" for ch in s)

    def _ar_ui_ok(s):
        # نصوص الواجهة والأسماء: نتجاهل الأرقام والرموز والمسارات والعربي
        t = s.strip()
        if len(t) < 2 or len(t) > 400 or _ar_is_ar(t):
            return False
        if not any(ch.isalpha() for ch in t):
            return False
        if ("/" in t or "\\" in t) and " " not in t:
            return False
        return True

    def _ar_bg(s):
        try:
            with _ar_slots:
                r = _ar_live(s)
            if r:
                try:
                    renpy.invoke_in_main_thread(renpy.restart_interaction)
                except Exception:
                    pass
        finally:
            _ar_pending.discard(s)

    def _ar_live(s, timeout=120):
        # ترجمة مباشرة عبر برنامج معرّب الألعاب إن كان مفتوحاً
        if _ar_req is None or _ar_time.time() < _ar_state["down"]:
            return None
        try:
            u = "http://127.0.0.1:@PORT@/translate?mode=none&wait=%d&text=%s" % (int(timeout), _ar_quote(s.encode("utf-8")))
            r = _ar_req.urlopen(u, timeout=timeout + 2).read().decode("utf-8")
            if r and r != s:
                with _ar_lock:
                    _ar_map[s] = r
                _ar_save()
                return r
        except _ar_err.HTTPError:
            return None
        except Exception as e:
            # فقط «البرنامج مغلق» يوقف المحاولات قليلاً؛ البطء لا يوقف شيئاً
            if "refused" in str(e).lower() or "errno 61" in str(e).lower() or "errno 111" in str(e).lower():
                _ar_state["down"] = _ar_time.time() + 15
        return None

    def _ar_tr(s, live):
        if not isinstance(s, _ar_text) or not s.strip():
            return s
        t = _ar_map.get(s)
        if t is None:
            t = _ar_map.get(" ".join(s.split()))
        if t is None and live:
            t = _ar_live(s, 6)  # ننتظر الحوار 6 ثوانٍ كحد أقصى
            if t is None and s not in _ar_pending and _ar_ui_ok(s):
                _ar_pending.add(s)  # يكمل في الخلفية ويُحفظ للمرة القادمة
                _ar_spawn(_ar_bg, s)
        if t:
            # التشكيل (التنوين والحركات) يُرسم في غير مكانه مع RTL في Ren'Py، فنحذفه
            t = _ar_re.sub(u"[\u064B-\u0652\u0670]", u"", t)
        return t or s

    _ar_old_say = config.say_menu_text_filter
    def _ar_fail(where, ex):
        # أي خطأ في التعريب لا يوقف اللعبة أبداً: يظهر النص الأصلي ويُسجَّل الخطأ مرة واحدة
        try:
            if where not in _ar_state["errs"]:
                _ar_state["errs"].add(where)
                _ar_diag("ERROR %s: %r" % (where, ex))
        except Exception:
            pass

    _ar_wrap_n = [0]  # عدد الأحرف في السطر (تقدير احتياطي)
    _ar_wrap_w = [0]  # عرض صندوق الحوار بالبكسل (للقياس الفعلي)

    def _ar_measure(t):
        # قياس عرض السطر فعلياً بخط اللعبة دون تقسيم
        try:
            _t = renpy.text.text.Text(t, style="say_dialogue", layout="nobreak")
            return _t.size()[0]
        except Exception:
            return None

    def _ar_wrap(t, n):
        # نقسم السطر بأنفسنا: Ren'Py يعكس ترتيب الأسطر عند تقسيم النص العربي الطويل
        W = _ar_wrap_w[0] * 0.95 if _ar_wrap_w[0] > 0 else 0
        out = []
        for para in t.split("\n"):
            words, line, ln = para.split(" "), [], 0
            for w in words:
                wl = len(w) - sum(len(x) for x in _ar_re.findall(r"\{[^{}]*\}", w))
                if line:
                    fits = None
                    if W:
                        m = _ar_measure(" ".join(line + [w]))
                        if m is not None:
                            fits = m <= W
                    if fits is None:
                        fits = ln + 1 + wl <= n
                    if not fits:
                        out.append(" ".join(line))
                        line, ln = [w], wl
                        continue
                line.append(w)
                ln += (1 if len(line) > 1 else 0) + wl
            out.append(" ".join(line))
        return "\n".join(out)

    _AR_AR = _ar_re.compile(u"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
    _AR_TAG = _ar_re.compile(r"(?<!\{)\{(?!\{)[^{}]*\}")
    _AR_EDGE = _ar_re.compile(r"^([^\w\[\]]*)(.*?)([^\w\[\]]*)$", _ar_re.S | _ar_re.U)
    _AR_MIR = {u"(": u")", u")": u"(", u"\u00ab": u"\u00bb", u"\u00bb": u"\u00ab", u"<": u">", u">": u"<"}

    def _ar_vis(line):
        # Ren'Py هنا يرصّ الكلمات من اليسار لليمين حتى مع العربية، فنرتّبها نحن ترتيباً مرئياً
        if not _AR_AR.search(line):
            return line
        tags = _AR_TAG.findall(line)
        pre = u"{fast}" if u"{fast}" in tags else u""
        post = u"".join(x for x in (u"{nw}", u"{done}") if x in tags)
        line = _AR_TAG.sub(u"", line)
        out = []
        for tok in line.split(u" "):
            if u"[" in tok or not tok:
                m = _ar_re.match(r"^(.*\])([^\w\[\]]+)$", tok, _ar_re.S | _ar_re.U)
                out.append(m.group(2)[::-1] + m.group(1) if m else tok)
                continue
            m = _AR_EDGE.match(tok)
            a, core, b = m.group(1), m.group(2), m.group(3)
            mir = lambda x: u"".join(_AR_MIR.get(ch, ch) for ch in x[::-1])
            # ما يأتي بعد الحروف العربية تعكسه اللعبة بنفسها (الأقواس)، فلا نعكسه نحن
            out.append(mir(b) + core + a[::-1])
        return pre + u" ".join(reversed(out)) + post

    _ar_need_rev = [None]

    def _ar_probe(style_name):
        # نرسم «ا ــــــــــ» بخط الحوار ونرى أين وقعت الألف:
        # يمين = اللعبة ترتّب العربية بنفسها، يسار = ترصّ الكلمات بالمقلوب
        _t = renpy.text.text.Text(u"\u0627 " + u"\u0640" * 14, style=style_name, layout="nobreak", color="#ffffff")
        _sf = renpy.render_to_surface(_t)
        _w, _h = _sf.get_size()
        _xs = []
        for _x in range(_w):
            for _y in range(0, int(_h * 0.55)):
                if _sf.get_at((_x, _y))[3] > 128:
                    _xs.append(_x)
                    break
        if not _xs or _w < 10:
            return None
        return (sum(_xs) / float(len(_xs))) < _w / 2.0

    def _ar_need_reorder():
        if _ar_need_rev[0] is None:
            _res, _info = None, ""
            for _sn in ("say_dialogue", "default"):
                try:
                    _r = _ar_probe(_sn)
                    _info += " %s=%r" % (_sn, _r)
                    if _res is None:
                        _res = _r
                except Exception as _e:
                    _info += " %s=ERR(%r)" % (_sn, _e)
            _ar_need_rev[0] = True if _res is None else _res
            _ar_diag("word order probe:%s -> reorder=%r" % (_info, _ar_need_rev[0]))
        return _ar_need_rev[0]

    def _ar_in_menu():
        # الحوار فقط يحتاج إعادة ترتيب الكلمات؛ نصوص القوائم تعرضها اللعبة صحيحة بنفسها
        try:
            import sys as _s
            f = _s._getframe(2)
            for _i in range(14):
                if f is None:
                    break
                if f.f_code.co_name in ("display_menu", "menu"):
                    return True
                _self = f.f_locals.get("self")
                if _self is not None and type(_self).__name__ == "Menu":
                    return True
                f = f.f_back
        except Exception:
            pass
        return False

    _ar_last_src = [None]

    def _ar_flag():
        # F8: «هذه الجملة غلط» تُحفظ للمراجعة في معرّب الألعاب
        try:
            import io as _io, json as _j, os as _o
            s = _ar_last_src[0]
            if not s:
                return
            with _io.open(_o.path.join(config.gamedir, "arabizer_flags.txt"), "a", encoding="utf-8") as _f:
                _f.write(u"" + _j.dumps({"src": s}) + u"\n")
            renpy.notify(u"حُفظت الجملة للمراجعة في معرّب الألعاب")
        except Exception as _e:
            _ar_fail("flag", _e)
    try:
        config.keymap["arabizer_flag"] = ["K_F8"]
        config.underlay.append(renpy.Keymap(arabizer_flag=_ar_flag))
    except Exception as _e:
        _ar_fail("flag keymap", _e)

    def _ar_say(s):
        if _ar_old_say is not None:
            s = _ar_old_say(s)
        try:
            r = _ar_tr(s, True)
            if r is not s and not _ar_in_menu():
                _ar_last_src[0] = s
            if r is not s and (_ar_wrap_w[0] > 0 or _ar_wrap_n[0] > 10) and len(r) > 20:
                r = _ar_wrap(r, _ar_wrap_n[0] or 9999)
            if r is not s and not _ar_in_menu() and _ar_need_reorder():
                r = u"\n".join(_ar_vis(_l) for _l in r.split(u"\n"))
            return r
        except Exception as _e:
            _ar_fail("say", _e)
            return s
    config.say_menu_text_filter = _ar_say

    _ar_old_rep = config.replace_text
    def _ar_rep(s):
        # أسماء الشخصيات ونصوص القوائم: تُترجم في الخلفية ثم تُحدَّث الشاشة
        if _ar_old_rep is not None:
            s = _ar_old_rep(s)
        try:
            t = _ar_tr(s, False)
        except Exception as _e:
            _ar_fail("replace", _e)
            return s
        try:
            if t is s and isinstance(s, _ar_text) and s not in _ar_pending and _ar_ui_ok(s) \
                    and _ar_req is not None and _ar_time.time() >= _ar_state["down"]:
                _ar_pending.add(s)
                _ar_spawn(_ar_bg, s)
        except Exception as _e:
            _ar_fail("background", _e)
        return t
    config.replace_text = _ar_rep

    # خط يدعم العربية بدلاً من أي خط تستخدمه اللعبة (حتى لو كانت ملفاتها مضغوطة .rpa)
    _AR_FONT, _AR_FONT_B = "@FONT@", "@FONTB@"
    _ar_seen = set()

    def _ar_diag(line):
        # سجل تشخيص صغير: game/arabizer_debug.txt
        if line in _ar_seen or len(_ar_seen) > 60:
            return
        _ar_seen.add(line)
        try:
            _b = line + "\n"
            if not isinstance(_b, bytes):
                _b = _b.encode("utf-8")
            with open(_ar_os.path.join(config.gamedir, "arabizer_debug.txt"), "ab") as _f:
                _f.write(_b)
        except Exception:
            pass

    try:
        _ar_os.remove(_ar_os.path.join(config.gamedir, "arabizer_debug.txt"))
    except Exception:
        pass
    import sys as _ar_sys
    _ar_diag("Arabizer @VER@ | Ren'Py %s | Python %s | font=%s | rtl=%s | translations=%d" % (
        getattr(renpy, "version_string", "?"), _ar_sys.version.split()[0], _AR_FONT, config.rtl, len(_ar_map)))

    class _ArFontMap(dict):
        _skip = ("icon", "awesome", "symbol", "emoji", "material", "glyph", "dingbat", "webding", "wingding")

        def _map(self, key):
            if dict.__contains__(self, key):
                return dict.__getitem__(self, key)
            try:
                fn, bold, italics = key
            except Exception:
                return None
            try:
                low = (fn if isinstance(fn, _ar_text) else repr(fn)).lower()
            except Exception:
                return None
            if "arabizer_font" in low or any(x in low for x in self._skip):
                return None
            if "dejavu" in low and _AR_FONT.startswith("DejaVu"):
                return None
            _ar_diag("font: %r bold=%r -> %s" % (fn, bold, _AR_FONT_B if bold else _AR_FONT))
            return (_AR_FONT_B if bold else _AR_FONT, False, italics)

        def get(self, key, default=None):
            v = self._map(key)
            return default if v is None else v

        def __contains__(self, key):
            return self._map(key) is not None

        def __getitem__(self, key):
            v = self._map(key)
            if v is None:
                raise KeyError(key)
            return v

    config.font_replacement_map = _ArFontMap(config.font_replacement_map)
    # @FONTS@ (لم يعد مطلوباً؛ يبقى للتوافق)

init 1000 python:
    # معرّب الألعاب: اتجاه من اليمين لليسار — يبدأ الحوار من اليمين، ومربع الاسم على اليمين
    def _ar_rtl_layout():
        _sw = config.screen_width
        try:
            _st = style.say_dialogue
            _st.text_align = 1.0
            try:
                _st.textalign = 1.0
            except Exception:
                pass
            _dx, _dw = getattr(gui, "dialogue_xpos", None), getattr(gui, "dialogue_width", None)
            if isinstance(_dx, int) and isinstance(_dw, int) and _dw > 0 and 0 <= _dx and _dx + _dw <= _sw:
                _st.xminimum = _dw  # عرض الصندوق كاملاً ليظهر النص من اليمين دون أن يتحرك الصندوق
        except Exception:
            pass
        try:
            _nx = getattr(gui, "name_xpos", None)
            if isinstance(_nx, int) and 0 <= _nx < _sw:
                style.namebox.xpos = _sw - _nx
                style.namebox.xanchor = 1.0 - float(getattr(gui, "name_xalign", 0.0) or 0.0)
        except Exception:
            pass
        for _n in ("nvl_dialogue", "history_text"):
            try:
                getattr(style, _n).text_align = 1.0
            except Exception:
                pass
    def _ar_rtl_chars():
        # خصائص النص تُمرَّر لكل شخصية مباشرة: تعمل حتى لو حدّدت شاشة الحوار موضع النص بنفسها
        _g = globals()
        _dx, _dw = getattr(gui, "dialogue_xpos", None), getattr(gui, "dialogue_width", None)
        _n = 0
        for _k, _c in list(_g.items()):
            if _k in ("centered", "vcentered", "style", "gui", "config", "persistent", "store") or _k.startswith("_"):
                continue
            try:  # بعض كائنات Ren'Py (مثل style) ترمي أخطاء غريبة عند السؤال عن خاصية غير موجودة
                _wa = _c.__dict__.get("what_args") if hasattr(type(_c), "__mro__") and hasattr(_c, "__dict__") else None
            except Exception:
                _wa = None
            if not isinstance(_wa, dict):
                continue
            try:
                _c.what_args["text_align"] = 1.0
                if isinstance(_dw, int) and _dw > 0 and isinstance(_dx, int) and 0 <= _dx and \
                        _dx + _dw <= config.screen_width:
                    _c.what_args["xminimum"] = _dw
                    _c.what_args["xmaximum"] = _dw
                _n += 1
            except Exception:
                pass
        _ar_diag("rtl layout: %d characters, dialogue_xpos=%r width=%r name_xpos=%r screen=%r" % (
            _n, _dx, _dw, getattr(gui, "name_xpos", None), config.screen_width))
    try:
        _ar_rtl_layout()
    except Exception:
        pass
    def _ar_install_say_cb():
        # عند كل جملة حوار: نمرر خصائص الاتجاه مع الجملة نفسها (تعمل مهما كانت طريقة تعريف الشخصيات)
        _sw = config.screen_width
        _dx, _dw = getattr(gui, "dialogue_xpos", None), getattr(gui, "dialogue_width", None)
        _nx = getattr(gui, "name_xpos", None)
        _extra = {"what_text_align": 1.0}
        try:  # Ren'Py 8.1+ سمّاها textalign (والاسم القديم قد لا يغلب نمط اللعبة)
            style.default.textalign
            _extra["what_textalign"] = 1.0
            del _extra["what_text_align"]
        except Exception:
            pass
        if isinstance(_dx, int) and isinstance(_dw, int) and _dw > 0 and 0 <= _dx and _dx + _dw <= _sw:
            # نبقي صندوق النص في مكانه الأصلي بعرضه كاملاً، ونحاذي النص لليمين داخله:
            # لا يخرج النص عن الشاشة مهما كان تصميم نافذة الحوار
            _extra["what_xpos"] = _dx
            _extra["what_xanchor"] = 0.0
            _extra["what_xminimum"] = _dw
            _extra["what_xmaximum"] = _dw
        if isinstance(_nx, int) and 0 <= _nx < _sw and "namebox" in (getattr(config, "character_id_prefixes", None) or []):
            _extra["namebox_xpos"] = _sw - _nx
            _extra["namebox_xanchor"] = 1.0 - float(getattr(gui, "name_xalign", 0.0) or 0.0)
        _prev = config.say_arguments_callback

        def _ar_say_args(who, *args, **kwargs):
            if _prev is not None:
                args, kwargs = _prev(who, *args, **kwargs)
                args = tuple(args)
            if who is not None and getattr(who, "name", None) in ("centered", "vcentered"):
                return args, kwargs
            for _kk, _vv in _extra.items():
                kwargs.setdefault(_kk, _vv)
            return args, kwargs
        config.say_arguments_callback = _ar_say_args
        try:
            _sz = None
            try:
                _sz = style.say_dialogue.size
            except Exception:
                pass
            if not isinstance(_sz, int):
                _sz = getattr(gui, "text_size", 22)
            if isinstance(_dw, int) and _dw > 0 and isinstance(_sz, int) and _sz > 0:
                _ar_wrap_n[0] = int(_dw / (_sz * 0.6))
            if isinstance(_dw, int) and _dw > 0:
                _ar_wrap_w[0] = _dw
        except Exception:
            pass
        _ar_diag("rtl say callback: %r wrap=%d w=%d m=%r" % (_extra, _ar_wrap_n[0], _ar_wrap_w[0], _ar_measure(u"\u0645\u0631\u062d\u0628\u0627 test")))
    try:
        _ar_install_say_cb()
    except Exception as _e:
        try:
            _ar_diag("rtl say callback error: %r" % (_e,))
        except Exception:
            pass
    try:
        _ar_rtl_chars()
    except Exception as _e:
        try:
            _ar_diag("rtl layout error: %r" % (_e,))
        except Exception:
            pass
'''


def renpy_fonts(game_dir):
    fonts = {"DejaVuSans.ttf"}
    for r, dirs, names in os.walk(game_dir):
        dirs[:] = [d for d in dirs if d not in ("cache", "saves", "tl")]
        for n in names:
            if n.lower().endswith((".ttf", ".otf", ".ttc")):
                fonts.add(os.path.relpath(os.path.join(r, n), game_dir).replace("\\", "/"))
            elif n.endswith(".rpy"):
                try:
                    t = open(os.path.join(r, n), encoding="utf-8", errors="ignore").read()
                    fonts.update(m.group(1) for m in re.finditer(r'["\']([^"\'\n]+\.(?:ttf|otf|ttc))["\']', t))
                except Exception:  # noqa
                    pass
    fonts.discard("DejaVuSans-Bold.ttf")
    return sorted(fonts)


def renpy_script_text(font="DejaVuSans.ttf", bold="DejaVuSans-Bold.ttf"):
    return (RENPY_SCRIPT.replace("@PORT@", str(LIVE_PORT)).replace("@FONTB@", bold).replace("@FONT@", font)
            .replace("@VER@", VERSION).replace("@FONTS@", ""))


def renpy_upgrade_all(log=print):
    """يحدّث ملف التفعيل داخل كل ألعاب Ren'Py في المكتبة إن كان قديماً."""
    n = 0
    for e in lib_load():
        if e.get("engine") != "renpy" or not os.path.exists(e.get("path", "")):
            continue
        try:
            info = detect_game(e["path"])
            g = info.get("game_dir")
            sp = os.path.join(g, "zz_arabizer.rpy") if g else None
            if not sp or not os.path.exists(sp):
                continue
            cur = open(sp, encoding="utf-8").read()
            if ("Arabizer %s |" % VERSION) in cur and os.path.exists(os.path.join(g, "arabizer_font.ttf")):
                continue
            renpy_install(info, renpy_load_memory(info), log)
            n += 1
        except Exception as ex:  # noqa
            log("تعذر تحديث %s: %s" % (e.get("name"), ex))
    return n


_RPY_INTERP = re.compile(r"(?<!\[)\[(?!\[)[^\[\]\n]+\]")  # [[ حرفية في Ren'Py وليست كوداً
_RPY_TAG = re.compile(r"(?<!\{)\{(?!\{)[^{}\n]*\}")


def repair_interp(src, tr):
    """Ren'Py: ما بين [ ] كود يُنفَّذ و{ } وسوم؛ إن غيّرها المترجم نعيدها كما في الأصل، أو نرفض الترجمة."""
    if not tr:
        return tr
    for rx in (_RPY_INTERP, _RPY_TAG):
        a, b = rx.findall(src or ""), rx.findall(tr)
        if sorted(a) == sorted(b):
            continue
        if len(a) != len(b):
            return None
        it = iter(a)
        tr = rx.sub(lambda m: next(it), tr)
    return tr


def renpy_safe_memory(memory):
    out = {}
    for k, v in (memory or {}).items():
        r = repair_interp(k, v)
        if r:
            out[k] = r
    return out


def renpy_install(info, memory, log=print):
    """يكتب ملف الترجمات وسكربت التفعيل داخل مجلد game."""
    g, root = info["game_dir"], info["root"]
    n0 = len(memory or {})
    memory = renpy_safe_memory(memory)
    if len(memory) < n0:
        log("أُعيدت %d ترجمة للإنجليزي لأن المترجم أفسد فيها كوداً بين [ ]؛ ستُترجم من جديد بحماية أفضل" % (n0 - len(memory)))
    for _off in ("zz_arabizer.rpy.off", "zz_arabizer.rpyc.off"):
        try:
            os.remove(os.path.join(g, _off))
        except OSError:
            pass
    mp = os.path.join(g, "arabizer_ar.json")
    _write_text(mp, json.dumps(memory, ensure_ascii=False, indent=0))
    import shutil
    rel = lambda p: os.path.relpath(p, root)  # noqa
    fonts = []
    for url, cache_name, game_name_ in GAME_FONTS:
        dst = os.path.join(g, game_name_)
        try:
            if not (os.path.isfile(dst) and os.path.getsize(dst) > 20000):
                src = _cached(url, cache_name, log)
                if os.path.getsize(src) < 20000:
                    raise RuntimeError("ملف الخط غير صالح")
                shutil.copyfile(src, dst)
            fonts.append(game_name_)
            _record_installed(root, [rel(dst)])
        except Exception as e:  # noqa
            log("تعذر تجهيز الخط العربي (%s) — سيُستخدم خط Ren'Py المدمج" % e)
            break
    reg = fonts[0] if fonts else "DejaVuSans.ttf"
    bold = fonts[1] if len(fonts) > 1 else ("DejaVuSans-Bold.ttf" if not fonts else reg)
    script = renpy_script_text(reg, bold)
    sp = os.path.join(g, "zz_arabizer.rpy")
    for stale in (sp + "c", os.path.join(g, "zz_arabic_rtl.rpy"), os.path.join(g, "zz_arabic_rtl.rpyc")):
        try:
            os.remove(stale)  # نجبر Ren'Py على قراءة النسخة الجديدة
        except OSError:
            pass
    _write_text(sp, script)
    _record_installed(root, [rel(mp), rel(sp), rel(sp + "c"), rel(os.path.join(g, "arabizer_debug.txt"))])
    try:
        cp = _game_cache_path(g)
        os.makedirs(os.path.dirname(cp), exist_ok=True)
        json.dump(memory, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:  # noqa
        pass
    log("أُضيف تفعيل العربية والخط وملف الترجمات (%d نص)" % len(memory))


def _game_cache_path(game_dir):
    import hashlib
    h = hashlib.md5(os.path.abspath(game_dir).encode("utf-8")).hexdigest()[:12]
    return os.path.join(CACHE_DIR, "memories", h + ".json")


def renpy_load_memory(info, extra_dirs=()):
    """يجمع الترجمات السابقة: من ملف اللعبة، ونسخة البرنامج، والنسخ الاحتياطية القديمة."""
    mem = {}
    srcs = [_game_cache_path(info["game_dir"]), os.path.join(info["game_dir"], "arabizer_ar.json")]
    for d in extra_dirs:
        srcs.append(os.path.join(d, BACKUP_DIR, "memory.json"))
    for p in srcs:
        try:
            d = json.load(open(p, encoding="utf-8"))
            d = d.get("memory", d) if isinstance(d, dict) else {}
            mem.update({k: v for k, v in d.items() if isinstance(v, str) and v.strip()})
        except Exception:  # noqa
            pass
    # الترجمات القديمة قد تكون مُعالجة (حروف متصلة معكوسة)؛ Ren'Py يحتاج النص الطبيعي
    return {k: v for k, v in mem.items() if not re.search(r"[\uFB50-\uFDFF\uFE70-\uFEFF]", v)}


# ---------------- خادم الترجمة المباشرة (يستقبل نصوص اللعبة من XUnity) ----------------
class LiveServer:
    def __init__(self, get_translator, get_wrap=lambda: 0, on_event=None):
        self.get_translator = get_translator
        self.get_wrap = get_wrap
        self.on_event = on_event or (lambda kind, text: None)
        self.mem_path = os.path.join(CACHE_DIR, "live_memory.json")
        self.memory = {}
        try:
            self.memory = json.load(open(self.mem_path, encoding="utf-8"))
        except Exception:  # noqa
            pass
        self.lock = threading.Lock()
        self.count = 0
        self.httpd = None
        self.q = queue.Queue()
        self.inflight = {}  # نص -> حدث الانتظار (نص واحد لا يُترجم مرتين)
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        """يجمع الطلبات التي تصل معاً (قوائم، رسائل هاتف) ويترجمها في طلب واحد."""
        while True:
            batch = [self.q.get()]
            t0 = time.time()
            while len(batch) < 30 and time.time() - t0 < 0.35:
                try:
                    batch.append(self.q.get(timeout=0.05))
                except queue.Empty:
                    pass
            texts = list(dict.fromkeys(batch))
            err = None
            try:
                res, errs = self.get_translator().translate(texts)
                if errs and not res:
                    err = errs[0][1]
            except Exception as e:  # noqa
                res, err = {}, str(e)
            with self.lock:
                for t, v in res.items():
                    if v:
                        self.memory[t] = v
                        self.count += 1
                evs = [self.inflight.pop(t, None) for t in texts]
            if self.count and self.count % 10 < len(res):
                self.save()
            if err:
                self.on_event("err", err)
            for ev in evs:
                if ev:
                    ev.set()

    def translate(self, text, mode="reshape_reverse", wait=120, wrap=None):
        with self.lock:
            t = self.memory.get(text)
            if not t:
                ev = self.inflight.get(text)
                if ev is None:
                    ev = self.inflight[text] = threading.Event()
                    self.q.put(text)
        if not t:
            ev.wait(wait)
            with self.lock:
                t = self.memory.get(text)
            if not t:
                raise RuntimeError("لم تكتمل الترجمة بعد")
        t = known_ui(text) or t
        t = repair_interp(text, t) or text  # لا نُفسد كود Ren'Py بين [ ] أو الوسوم { }
        if mode == "none":
            return t
        return arabize(t, mode if mode in MODES else "reshape_reverse", self.get_wrap() if wrap is None else wrap)

    def save(self):
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            json.dump(self.memory, open(self.mem_path, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception:  # noqa
            pass

    def start(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        srv = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                qs = urllib.parse.parse_qs(u.query)
                text = (qs.get("text") or [""])[0]
                if u.path == "/ping":
                    body, code = b"ok", 200
                elif not text.strip() or has_arabic(text):
                    body, code = text.encode("utf-8"), 200
                else:
                    try:
                        wq = (qs.get("wrap") or [None])[0]
                        out = srv.translate(text, (qs.get("mode") or ["reshape_reverse"])[0],
                                            float((qs.get("wait") or ["120"])[0]),
                                            int(wq) if wq not in (None, "") and wq.lstrip("-").isdigit() else None)
                        body, code = out.encode("utf-8"), 200
                        srv.on_event("ok", text)
                    except Exception as e:  # noqa
                        body, code = str(e).encode("utf-8"), 500
                        srv.on_event("err", str(e))
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # اللعبة لم تعد تنتظر؛ الترجمة محفوظة للمرة القادمة
        self.httpd = None
        for _i in range(12):  # بعد إعادة التشغيل قد تحتاج النسخة السابقة لحظات حتى تُغلق
            try:
                self.httpd = ThreadingHTTPServer(("127.0.0.1", LIVE_PORT), H)
                break
            except OSError:
                try:
                    recent = time.time() - float(open(os.path.join(CACHE_DIR, "restart.flag")).read()) < 30
                except Exception:  # noqa
                    recent = False
                if not recent:
                    return False  # نسخة أخرى من البرنامج تعمل بالفعل
                time.sleep(0.5)
        if self.httpd is None:
            return False
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        return True

    def stop(self):
        self.save()
        if self.httpd:
            self.httpd.shutdown()


# =====================================================================
# 8c) وحدة التحكم المشتركة بين الواجهات: التعريب بضغطة + مكتبة الألعاب + الحفظ
# =====================================================================
def rgss_ui_live_loop(live, stop=None):
    """ترجمة مباشرة لواجهات ألعاب RPG Maker XP/VX/Ace: اللعبة تكتب النصوص الإنجليزية التي ترسمها سكربتاتها
    في arabizer_ui_missing.txt، فنترجمها ونكتبها في arabizer_ui.tsv لتقرأها اللعبة وهي تعمل."""
    offs = {}
    while not (stop and stop.is_set()):
        try:
            for g in lib_load():
                if g.get("engine") != "rgss" or not g.get("path"):
                    continue
                miss = os.path.join(g["path"], "arabizer_ui_missing.txt")
                try:
                    size = os.path.getsize(miss)
                except OSError:
                    continue
                off = offs.get(miss)
                tsv = os.path.join(g["path"], "arabizer_ui.tsv")
                if off is None:
                    off = 0
                if size <= off:
                    offs[miss] = min(off, size)
                    continue
                with open(miss, "rb") as f:
                    f.seek(off)
                    chunk = f.read()
                cut = chunk.rfind(b"\n") + 1
                offs[miss] = off + cut
                have = set()
                try:
                    with open(tsv, encoding="utf-8", errors="replace") as f:
                        have = {ln.split("\t", 1)[0] for ln in f}
                except OSError:
                    pass
                todo = []
                for ln in chunk[:cut].decode("utf-8", "replace").split("\n"):
                    ln = ln.strip("\r")
                    if ln and ln not in have and ln not in todo and looks_translatable(ln) and len(ln) < 300:
                        todo.append(ln)
                rows = []
                for t in todo:
                    try:
                        out = live.translate(t, "reshape_reverse", wait=60, wrap=0)
                    except Exception:  # noqa
                        continue
                    if out and out != t:
                        rows.append("%s\t%s\n" % (t, out.replace("\t", " ").replace("\n", " ")))
                if rows:
                    with open(tsv, "a", encoding="utf-8") as f:
                        f.writelines(rows)
                try:
                    with open(os.path.join(CACHE_DIR, "logs", "rgss_ui.txt"), "a", encoding="utf-8") as f:
                        f.write("%s %s: %d new, %d translated\n" % (time.strftime("%H:%M:%S"), g.get("name"), len(todo), len(rows)))
                except OSError:
                    pass
        except Exception:  # noqa
            pass
        time.sleep(2)


LIB_PATH = os.path.join(CACHE_DIR, "library.json")


class Callbacks:
    """قنوات التواصل بين المحرك والواجهة (أي واجهة)."""

    def __init__(self, log=print, status=print, progress=None, stage=None, stop=None):
        self.log = log
        self.status = status
        self.progress = progress or (lambda d, n: None)
        self.stage = stage or (lambda i: None)
        self.stop = stop or threading.Event()


SLOW_PROVIDERS = ("ollama", "lmstudio", "custom")


def make_live_translator(cfg, root=None):
    """للترجمة أثناء اللعب: النماذج المحلية بطيئة جداً، فنستخدم خدمة سريعة إلا إذا اختار المستخدم غير ذلك."""
    if cfg.get("provider") in SLOW_PROVIDERS and cfg.get("live_fast", True):
        return Translator(cfg.get("live_fast_provider", "google"), source_lang=(cfg.get("source_lang") or "auto"),
                          glossary=list(cfg.get("glossary") or []) + names_glossary(root))
    return make_translator(cfg, root)


def make_translator(cfg, root=None):
    notes = cfg.get("notes", "")
    e = lib_get(root) if root else None
    if e and e.get("name"):
        notes = ("Game title: %s\n" % e["name"]) + notes
    return Translator(cfg.get("provider", "google"), cfg.get("api_key", "").strip(), cfg.get("model", "").strip(),
                      cfg.get("base_url", "").strip(), (cfg.get("source_lang") or "auto").strip(),
                      notes, glossary=list(cfg.get("glossary") or []) + names_glossary(root), region=cfg.get("region", ""))


# ---------------- ترجمة سريعة أولاً ثم تحسين بالنموذج المحلي في الخلفية ----------------
def _draft_path(root):
    import hashlib
    return os.path.join(CACHE_DIR, "drafts", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".json")


def drafts_load(root):
    try:
        return set(json.load(open(_draft_path(root), encoding="utf-8")))
    except Exception:  # noqa
        return set()


def drafts_save(root, drafts):
    p = _draft_path(root)
    try:
        if not drafts:
            if os.path.exists(p):
                os.remove(p)
            return
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(sorted(drafts), f, ensure_ascii=False)
        os.replace(p + ".tmp", p)
    except OSError:
        pass


# ---------------- «هذه الجملة غلط»: F8 داخل اللعبة ----------------
def _flags_path(root):
    import hashlib
    return os.path.join(CACHE_DIR, "flags", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".json")


def flags_load(root):
    try:
        return list(json.load(open(_flags_path(root), encoding="utf-8")))
    except Exception:  # noqa
        return []


def flags_save(root, flags):
    p = _flags_path(root)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(list(dict.fromkeys(flags)), f, ensure_ascii=False)
        os.replace(p + ".tmp", p)
    except OSError:
        pass


def _flag_words(t):
    """كلمات النص العربي بترتيبها المنطقي، سواء كان النص مكتوباً عادياً أو مجهّزاً للعرض (أشكال الحروف + معكوس)."""
    import unicodedata
    t = t or ""
    vis = bool(re.search("[\uFB50-\uFDFF\uFE70-\uFEFF\u202d\u202e]", t))
    if vis:  # لام-ألف المركّبة: نفكّها بالعكس كي تعود صحيحة بعد قلب الكلمة
        t = re.sub("[\uFEF5-\uFEFC]", lambda m: unicodedata.normalize("NFKC", m.group())[::-1], t)
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"\x1b\S*|\\[A-Za-z]+(\[[^\]]*\]|<[^>]*>)?|<[^>]*>|\{[^}]*\}|\[[^\]]*\]", " ", t)
    t = re.sub("[\u064B-\u065F\u0670\u0640]", "", t)
    words = re.findall("[\u0621-\u064A]+", t)
    return {w[::-1] if vis else w for w in words}


def collect_flags(root, info, proj):
    """يقرأ ما أبلغت عنه داخل اللعبة (F8) ويطابقه مع نصوص المشروع. يعيد قائمة النصوص الأصلية المُبلّغ عنها."""
    flags = flags_load(root)
    dirs = {root, os.path.join(root, "www"), os.path.join(root, "game")}
    for k in ("game_dir", "data_dir"):
        if info and info.get(k):
            dirs.add(info[k])
            dirs.add(os.path.dirname(info[k]))
    entries = []
    for d in dirs:
        fp = os.path.join(d, "arabizer_flags.txt")
        if not os.path.isfile(fp):
            continue
        try:
            raw = open(fp, encoding="utf-8", errors="replace").read()
            os.replace(fp, fp + ".read")
        except OSError:
            continue
        for ln in raw.splitlines():
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if isinstance(e, dict):
                if e.get("hex"):
                    try:
                        e["text"] = bytes.fromhex(e["hex"]).decode("utf-8", "replace")
                    except ValueError:
                        pass
                entries.append(e)
    if not entries:
        return flags
    srcs = list(dict.fromkeys(proj.sources()))
    have = set(srcs)
    words = None
    for e in entries:
        s = e.get("src")
        if s and s in have:
            flags.append(s)
            continue
        text = e.get("text") or ""
        if text in have:
            flags.append(text)
            continue
        W = _flag_words(text)
        if not W:
            continue
        if words is None:
            words = [(x, _flag_words(proj.memory.get(x, ""))) for x in srcs if proj.memory.get(x)]
        scored = []
        for x, T in words:
            if T and len(T & W) >= max(1, int(len(T) * 0.8 + 0.5)):
                scored.append((len(T & W), x))
        scored.sort(key=lambda a: -a[0])
        flags.extend(x for _, x in scored[:6])
    flags = list(dict.fromkeys(flags))
    flags_save(root, flags)
    return flags


def fast_first_enabled(cfg):
    return cfg.get("provider") in SLOW_PROVIDERS and cfg.get("fast_first", True)


# عبارات قوائم الألعاب الشائعة: ترجمتها ثابتة (المترجم الآلي يخطئ فيها، مثل Quit = «الإقلاع عن التدخين»)
KNOWN_UI = {
    "Are you sure you want to quit?": "هل أنت متأكد أنك تريد الخروج؟",
    "Are you sure you want to quit the game?": "هل أنت متأكد أنك تريد الخروج من اللعبة؟",
    "Are you sure you want to return to the main menu?\nThis will lose unsaved progress.":
        "هل أنت متأكد أنك تريد العودة إلى القائمة الرئيسية؟\nسيضيع التقدم غير المحفوظ.",
    "Are you sure you want to return to the main menu?": "هل أنت متأكد أنك تريد العودة إلى القائمة الرئيسية؟",
    "Are you sure you want to overwrite your save?": "هل أنت متأكد أنك تريد الحفظ فوق هذا الحفظ؟",
    "Are you sure you want to delete this save?": "هل أنت متأكد أنك تريد حذف هذا الحفظ؟",
    "Loading will lose unsaved progress.\nAre you sure you want to do this?":
        "التحميل سيُضيّع التقدم غير المحفوظ.\nهل أنت متأكد؟",
    "Are you sure you want to skip unseen dialogue to the next choice?":
        "هل تريد تخطي الحوار غير المقروء حتى الخيار التالي؟",
    "Are you sure you want to skip to the next choice?": "هل تريد التخطي إلى الخيار التالي؟",
    "Are you sure you want to end the replay?": "هل تريد إنهاء الإعادة؟",
    "Are you sure you want to begin skipping?": "هل تريد بدء التخطي؟",
    "Yes": "نعم", "No": "لا", "Quit": "خروج", "Exit": "خروج", "Shutdown": "خروج", "Exit Game": "الخروج من اللعبة",
    "Start": "ابدأ", "Load": "تحميل", "Save": "حفظ", "Preferences": "الإعدادات", "Prefs": "الإعدادات",
    "Options": "الخيارات", "Settings": "الإعدادات", "About": "حول اللعبة", "Help": "مساعدة", "Return": "رجوع",
    "Back": "رجوع", "History": "السجل", "Skip": "تخطي", "Auto": "تلقائي", "Q.Save": "حفظ سريع",
    "Q.Load": "تحميل سريع", "Quick Save": "حفظ سريع", "Quick Load": "تحميل سريع", "Main Menu": "القائمة الرئيسية",
    "New Game": "لعبة جديدة", "Continue": "متابعة", "To Title": "إلى الشاشة الرئيسية", "Title": "الشاشة الرئيسية",
    "Display": "العرض", "Window": "نافذة", "Fullscreen": "ملء الشاشة", "Rollback Side": "جهة الرجوع",
    "Disable": "تعطيل", "Left": "يسار", "Right": "يمين", "Unseen Text": "النص غير المقروء",
    "After Choices": "بعد الخيارات", "Transitions": "الانتقالات", "Text Speed": "سرعة النص",
    "Auto-Forward Time": "وقت التقدم التلقائي", "Music Volume": "مستوى الموسيقى", "Sound Volume": "مستوى المؤثرات",
    "Voice Volume": "مستوى الأصوات", "Mute All": "كتم الكل", "Automatic saves": "حفظ تلقائي",
    "Quick saves": "حفظات سريعة", "Empty Slot": "خانة فارغة", "Language": "اللغة", "Gallery": "المعرض",
    "Extras": "إضافات", "Credits": "الشكر", "Replay": "إعادة", "Patreon": "Patreon", "Discord": "Discord",
}
_KNOWN_UI_LOW = {k.lower(): v for k, v in KNOWN_UI.items()}


def known_ui(s):
    """ترجمة ثابتة لعبارة قائمة شائعة (مع الإبقاء على المسافات حولها)، أو None."""
    if not s:
        return None
    core = s.strip()
    v = KNOWN_UI.get(core) or _KNOWN_UI_LOW.get(core.lower())
    if v is None:
        return None
    return s[:len(s) - len(s.lstrip())] + v + s[len(s.rstrip()):]


def translate_project(proj, cfg, cb, todo=None, draft_root=None):
    for _s in list(proj.sources()):  # العبارات الشائعة بترجمتها الصحيحة دائماً (وتصحيح أي ترجمة خاطئة سابقة)
        _k = known_ui(_s)
        if _k:
            proj.memory[_s] = _k
    if todo is None:  # ما تُرجم أثناء اللعب (الترجمة المباشرة) لا نترجمه مرة أخرى
        live = _live_memory()
        if live:
            for _s in proj.missing():
                _t = live.get(_s)
                if _t and has_arabic(_t) and code_intact(_s, _t):
                    proj.memory[_s] = _t
    todo = proj.missing() if todo is None else list(todo)
    if not todo:
        return 0, 0
    cb.stop.clear()
    if draft_root and fast_first_enabled(cfg) and len(todo) >= 20:
        # النموذج المحلي قد يحتاج ساعات: نترجم بسرعة الآن لتلعب فوراً، ثم يحسّنها النموذج في الخلفية
        cb.status("ترجمة سريعة لـ %d نص لتلعب الآن، ثم يحسّنها نموذجك المحلي في الخلفية..." % len(todo))
        res, errs = make_live_translator(dict(cfg, live_fast=True), draft_root).translate(todo, progress=cb.progress, stop=cb.stop)
        if res:
            d = drafts_load(draft_root)
            d.update(res)
            drafts_save(draft_root, d)
        if errs and not cb.stop.is_set():  # ما فشل سريعاً يترجمه النموذج المحلي مباشرة
            cb.status("إكمال %d نص بالنموذج المحلي..." % len(errs))
            res2, errs = make_translator(cfg, draft_root).translate([s for s, _ in errs], progress=None, stop=cb.stop)
            res.update(res2)
    else:
        cb.status("جاري ترجمة %d نص... (يمكنك الإيقاف في أي وقت، وما تُرجم يُحفظ)" % len(todo))
        res, errs = make_translator(cfg, draft_root).translate(todo, progress=cb.progress, stop=cb.stop)
    proj.memory.update(res)
    for s, e in errs[:10]:
        cb.log("  ✘ %s → %s" % (s[:50], friendly_error(e)))
    if len(errs) > 10:
        cb.log("  ... و %d أخطاء أخرى" % (len(errs) - 10))
    return len(res), len(errs)


# ---------------- أسماء الشخصيات: تُستخرج وتُكتب بالعربية مرة واحدة وتثبت في كل الترجمات ----------------
NAME_STOP = set("""i you he she it we they me him her us them my your his our their mom dad mother father sister
brother son daughter wife husband uncle aunt grandma grandpa granny master mistress lady lord sir madam king queen
prince princess guard soldier man woman girl boy kid child teacher student doctor nurse boss maid butler narrator
voice unknown stranger everyone all both player hero heroine villain monster demon angel god goddess will may rose
hope grace faith joy mark bill sky summer april june august art fox wolf cat dog bear lion tiger crow raven dawn
night day morning evening rain snow storm star moon sun river wood stone ash ivy holly lily daisy violet ruby
amber jade pearl crystal honey candy sugar sweet cookie""".split())


def names_path(root):
    import hashlib
    return os.path.join(CACHE_DIR, "names", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".json")


def names_load(root):
    try:
        return [list(x) for x in json.load(open(names_path(root), encoding="utf-8")) if len(x) >= 2]
    except Exception:  # noqa
        return []


def names_save(root, pairs):
    p = names_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump([[a, b] for a, b in pairs if a], open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def _name_ok(n):
    n = (n or "").strip()
    if not (2 <= len(n) <= 30) or has_arabic(n) or TOKEN_RE.search(n):
        return False
    words = n.split()
    if not (1 <= len(words) <= 3):
        return False
    if not all(re.fullmatch(r"[A-Z][A-Za-z'\-\.]*", w) for w in words):
        return False
    return not (len(words) == 1 and n.lower() in NAME_STOP)


def find_names(info, proj=None):
    """أسماء الشخصيات حسب المحرك (الممثلون، أسماء المتحدثين، Character في Ren'Py...)."""
    eng, out = info.get("engine"), []
    try:
        if eng == "rpgmaker":
            for d in info.get("data_dirs") or [info.get("data_dir")]:
                fp = os.path.join(d or "", "Actors.json")
                if os.path.isfile(fp):
                    out += [a.get("name", "") for a in json.load(open(fp, encoding="utf-8")) if isinstance(a, dict)]
            for f in (proj.files if proj else []):
                for eid, t in f.get("entries") or []:
                    if eid.endswith('"parameters", 4]'):  # اسم المتحدث في MZ
                        out.append(t)
        elif eng == "rgss":
            for f in info.get("files") or []:
                if re.match(r"Actors\.", os.path.basename(f)) and os.path.isfile(f):
                    assets = rgss_assets(f)
                    for a in marshal_load(open(f, "rb").read()):
                        if isinstance(a, RObj) and isinstance(a.ivars.get("@name"), RStr) and \
                                a.ivars["@name"].text().strip().lower() not in assets:
                            out.append(a.ivars["@name"].text())
        elif eng == "renpy":
            rx = re.compile(r"""Character\(\s*(?:_\(\s*)?u?["']([^"'\[\]{}\n]{1,30})["']""")
            for fp in _walk_files(info.get("game_dir") or "", {".rpy"}):
                try:
                    out += rx.findall(open(fp, encoding="utf-8", errors="replace").read())
                except OSError:
                    pass
        elif eng == "tyrano":
            for fp in info.get("files") or []:
                if fp.endswith(".ks") and os.path.isfile(fp):
                    out += re.findall(r'jname\s*=\s*"([^"]+)"', open(fp, encoding="utf-8", errors="replace").read())
    except Exception:  # noqa
        pass
    seen, res = set(), []
    for n in out:
        n = (n or "").strip()
        if _name_ok(n) and n not in seen:
            seen.add(n)
            res.append(n)
    return res[:80]


def transliterate_names(names, cfg):
    """يكتب الأسماء بحروف عربية (نقل صوتي لا ترجمة معنى). يعيد {الاسم: بالعربي}."""
    if not names:
        return {}
    t = Translator(cfg.get("provider", "google"), cfg.get("api_key", "").strip(), cfg.get("model", "").strip(),
                   cfg.get("base_url", "").strip(), "en", "", glossary=[], region=cfg.get("region", ""))
    out = {}
    if t.kind in ("oai", "anthropic"):
        t._prompt = lambda: ("Transliterate each character name in the JSON array into Arabic script phonetically "
                             "(how it sounds, never translate its meaning). Return ONLY a JSON array of the same length.")
        try:
            for i in range(0, len(names), 40):
                part = names[i:i + 40]
                for n, a in zip(part, t._llm(part)):
                    if has_arabic(a):
                        out[n] = a.strip()
            return out
        except Exception:  # noqa
            pass
        t = Translator("google", source_lang="en")
    sent = {"My name is %s." % n: n for n in names}
    res, _errs = t.translate(list(sent))
    for s, tr in res.items():
        m = re.search(r"(?:اسمي|إسمي)\s+(.+?)\s*[.۔!]?\s*$", tr or "")
        if m and has_arabic(m.group(1)) and len(m.group(1).split()) <= len(sent[s].split()) + 1:
            out[sent[s]] = m.group(1).strip()
    return out


def ensure_names(info, proj, cfg, cb=None):
    """يكتشف الأسماء الجديدة ويكتبها بالعربية ويحفظها لهذه اللعبة. يعيد الأزواج [الاسم، بالعربي]."""
    if not cfg.get("auto_names", True):
        return names_load(info["root"])
    pairs = names_load(info["root"])
    have = {a for a, _ in pairs}
    new = [n for n in find_names(info, proj) if n not in have]
    if new:
        if cb:
            cb.status("كتابة أسماء الشخصيات بالعربية (%d اسم) لتثبت في كل الترجمة..." % len(new))
        try:
            tr = transliterate_names(new, cfg)
        except Exception:  # noqa
            tr = {}
        pairs += [[n, tr[n]] for n in new if tr.get(n)]
        names_save(info["root"], pairs)
        if cb and tr:
            cb.log("أسماء الشخصيات: " + "، ".join("%s ← %s" % (n, tr[n]) for n in new if tr.get(n))[:400])
    return pairs


def _names_applied_path(root):
    return names_path(root)[:-5] + "_applied.json"


def names_applied(root):
    """الأسماء كما طُبّقت آخر مرة على الترجمات المحفوظة (لنعرف الكتابة القديمة التي نستبدلها)."""
    try:
        return dict(json.load(open(_names_applied_path(root), encoding="utf-8")))
    except Exception:  # noqa
        return None


def _memory_files(root):
    import glob
    paths = []
    for c in [root] + find_backups(root):
        paths += glob.glob(os.path.join(c, BACKUP_DIR + "*", "memory.json"))
    try:
        info = detect_game(root)
        g = info.get("game_dir")
        if g:
            paths += [_game_cache_path(g), os.path.join(g, "arabizer_ar.json")]
    except Exception:  # noqa
        pass
    paths.append(_draft_path(root))
    return [p for p in dict.fromkeys(paths) if os.path.isfile(p)]


def names_apply(root, old=None):
    """يطبّق أسماء الشخصيات الحالية على كل الترجمات المحفوظة دون ترجمة جديدة:
    الكتابة العربية القديمة للاسم تُستبدل بالجديدة، والاسم الذي بقي بالإنجليزي في الترجمة يُكتب بالعربي.
    يعيد عدد الترجمات التي تغيّرت."""
    pairs = [(a, b) for a, b in ((x[0], x[1]) for x in names_load(root)) if a and b]
    old = names_applied(root) if old is None else old
    old = old or {}
    rules = []
    for en, ar in sorted(pairs, key=lambda x: -len(x[0])):
        rx_en = re.compile(r"(?<![\w])" + re.escape(en) + r"(?![\w])")
        o = old.get(en)
        rx_old = re.compile(r"(?<![\w])" + re.escape(o) + r"(?![\w])") if o and o != ar else None
        rules.append((rx_en, rx_old, ar))
    changed = 0
    for fp in _memory_files(root):
        try:
            d = json.load(open(fp, encoding="utf-8"))
        except Exception:  # noqa
            continue
        mem = d.get("memory", d) if isinstance(d, dict) else None
        if not isinstance(mem, dict):
            continue
        n = 0
        for src, tr in list(mem.items()):
            if not isinstance(tr, str) or not tr:
                continue
            new = tr
            for rx_en, rx_old, ar in rules:
                if not rx_en.search(src):
                    continue
                if rx_old is not None:
                    new = rx_old.sub(ar, new)
                if has_arabic(new):
                    new = rx_en.sub(ar, new)
            if new != tr:
                mem[src] = new
                n += 1
        if n:
            _write_text(fp, json.dumps(d, ensure_ascii=False, indent=1))
            changed += n
    p = _names_applied_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(dict(pairs), open(p, "w", encoding="utf-8"), ensure_ascii=False)
    return changed


def names_glossary(root):
    """أسماء اللعبة بصيغة المسرد (حساسة لحالة الأحرف حتى لا تُستبدل كلمات عادية)."""
    return [(a, b, True) for a, b in names_load(root) if a and b] if root else []


# ---------------- مكتبة الألعاب ----------------
def _lib_dedupe(items):
    """يدمج المدخلات المكررة لنفس المجلد (تحدث إن أُضيفت اللعبة من مكانها الجديد قبل تتبّع نقلها):
    نُبقي الأقدم (فيه تاريخ التعريب) ونكمل ناقصه من الأحدث."""
    seen, out = {}, []
    for e in items:
        k = os.path.abspath(e.get("path", "")) if e.get("path") else None
        if not k or k not in seen:
            if k:
                seen[k] = len(out)
            out.append(e)
            continue
        cur = out[seen[k]]
        a, b = (cur, e) if (cur.get("added") or 0) <= (e.get("added") or 0) else (e, cur)
        m = dict(b)
        m.update({x: y for x, y in a.items() if y not in (None, "", 0) or x not in m})
        for f in ("total", "done"):
            m[f] = max(a.get(f) or 0, b.get(f) or 0)
        if a.get("moved_from") and a.get("name") == os.path.basename(a["moved_from"]) and b.get("name"):
            m["name"] = b["name"]  # الاسم القديم كان اسم المجلد القديم: نأخذ الجديد
        out[seen[k]] = m
    return out


def lib_load():
    try:
        return _lib_dedupe(json.load(open(LIB_PATH, encoding="utf-8")))
    except Exception:  # noqa
        return []


def lib_save(items):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        data = json.dumps(items, ensure_ascii=False, indent=1)
        with open(LIB_PATH + ".tmp", "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(LIB_PATH + ".tmp", LIB_PATH)
    except Exception:  # noqa
        pass


# ---------------- تتبّع الألعاب التي تُنقل يدوياً ----------------
GAME_MARK = ".arabizer_id"


def game_mark(root, gid=None):
    """يقرأ بصمة اللعبة المخفية في مجلدها، أو يكتبها إن أُعطيت."""
    fp = os.path.join(root, GAME_MARK)
    if gid:
        try:
            with open(fp, "w", encoding="utf-8") as f:
                f.write(gid)
            return gid
        except OSError:
            return None
    try:
        return open(fp, encoding="utf-8").read().strip() or None
    except OSError:
        return None


def lib_ensure_marks():
    """يعطي كل لعبة موجودة في المكتبة بصمة (إن لم تكن لها)، كي نجدها إن نُقلت."""
    import uuid
    items, changed = lib_load(), False
    for e in items:
        r = e.get("path")
        if not r or not os.path.isdir(r):
            continue
        have = game_mark(r)
        if have and e.get("gid") == have:
            continue
        if have and not e.get("gid"):
            e["gid"] = have
        else:
            gid = e.get("gid") or uuid.uuid4().hex[:16]
            if game_mark(r, gid):
                e["gid"] = gid
        changed = True
    if changed:
        lib_save(items)


def _hash12(path):
    import hashlib
    return hashlib.md5(os.path.abspath(path).encode("utf-8")).hexdigest()[:12]


def migrate_game_path(old, new):
    """ينقل كل ما يرتبط بمسار اللعبة القديم إلى الجديد: المكتبة، الترجمات، المسودات، البلاغات، الأسماء،
    الأغلفة، وملفات حفظ ألعاب RPG Maker. (النسخة الاحتياطية للأصل داخل مجلد اللعبة فتنتقل معها.)"""
    old, new = os.path.abspath(old), os.path.abspath(new)
    # المجلدات الفرعية الشائعة (game/ www/ ...): نطابق قديمها بجديدها نسبياً
    pairs = [(old, new)]
    try:
        for d1 in os.listdir(new):
            p1 = os.path.join(new, d1)
            if not os.path.isdir(p1) or d1.startswith("."):
                continue
            pairs.append((os.path.join(old, d1), p1))
            try:
                for d2 in os.listdir(p1)[:60]:
                    p2 = os.path.join(p1, d2)
                    if os.path.isdir(p2) and not d2.startswith("."):
                        pairs.append((os.path.join(old, d1, d2), p2))
            except OSError:
                pass
    except OSError:
        pass
    hmap = {_hash12(a): _hash12(b) for a, b in pairs}
    moved = 0
    for sub in ("memories", "drafts", "flags", "names", "nwjs_profiles"):
        d = os.path.join(CACHE_DIR, sub)
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            h = n[:12]
            if h in hmap and hmap[h] != h:
                dst = os.path.join(d, hmap[h] + n[12:])
                if not os.path.exists(dst):
                    try:
                        os.replace(os.path.join(d, n), dst)
                        moved += 1
                    except OSError:
                        pass
    ho, hn = _hash12(old), _hash12(new)
    try:
        for n in os.listdir(COVER_DIR):
            if n.startswith(ho):
                try:
                    os.replace(os.path.join(COVER_DIR, n), os.path.join(COVER_DIR, hn + n[len(ho):]))
                except OSError:
                    pass
    except OSError:
        pass

    def fix(v):
        if isinstance(v, str) and (v == old or v.startswith(old + os.sep)):
            return new + v[len(old):]
        if isinstance(v, list):
            return [fix(x) for x in v]
        if isinstance(v, dict):
            return {k: fix(x) for k, x in v.items()}
        return v
    items = lib_load()
    for i, e in enumerate(items):
        if os.path.abspath(e.get("path", "")) == old:
            items[i] = fix(e)
            items[i]["path"] = new
            items[i]["moved_from"] = old
    lib_save(items)
    return moved


def _search_roots(old):
    """أماكن البحث عن لعبة نُقلت: ما فوق مكانها القديم، ثم مجلدات الألعاب المعتادة."""
    roots, home = [], os.path.expanduser("~")
    p = os.path.dirname(os.path.abspath(old))
    for _i in range(3):
        if os.path.isdir(p) and p not in roots and p != home and len(p) > 1:
            roots.append(p)
        p = os.path.dirname(p)
    # (لا نفتش Downloads/Desktop/Documents إلا إن كانت اللعبة فيها: الماك يطلب إذناً لها)
    for d in ("Games", "Applications", "Library/Application Support/itch/apps"):
        q = os.path.join(home, d)
        if os.path.isdir(q) and q not in roots:
            roots.append(q)
    return roots


def find_moved_games(stop=None):
    """يبحث عن ألعاب المكتبة المفقودة ببصمتها (أو باسم مجلدها). يعيد [(القديم، الجديد)]."""
    lost = [e for e in lib_load() if e.get("path") and not os.path.exists(e["path"]) and not e.get("restored_gone")]
    if not lost:
        return []
    want_id = {e["gid"]: e["path"] for e in lost if e.get("gid")}
    want_name = {}
    for e in lost:
        want_name.setdefault(os.path.basename(os.path.abspath(e["path"])), []).append(e["path"])
    found, roots = {}, []
    for e in lost:
        for r in _search_roots(e["path"]):
            if r not in roots:
                roots.append(r)
    skip = {"node_modules", ".git", "Contents", "www", "game", "data", "Data", "img", "audio", "pic", "mp3",
            "movies", "Graphics", "Audio", "js", "css", "fonts", "renpy", "lib"}
    for r in roots:
        base_depth = r.rstrip(os.sep).count(os.sep)
        for dp, dns, fns in os.walk(r):
            if stop and stop.is_set():
                return []
            depth = dp.count(os.sep) - base_depth
            if GAME_MARK in fns:
                gid = game_mark(dp)
                if gid in want_id and want_id[gid] not in found:
                    found[want_id[gid]] = dp
            nm = os.path.basename(dp)
            if nm in want_name and dp not in found.values():
                for o in want_name[nm]:
                    # بالاسم فقط إن لم تكن لها بصمة، وكان المجلد لعبة فعلاً
                    if o not in found and not next((x for x in lost if x["path"] == o and x.get("gid")), None):
                        found[o] = dp
                        break
            dns[:] = [d for d in dns if not d.startswith((".", "_")) and d not in skip
                      and not d.endswith(".app")] if depth < 4 else []
            if len(found) == len(lost):
                break
    return list(found.items())


def game_name(root):
    n = os.path.basename(os.path.abspath(root).rstrip("/\\"))
    return n[:-4] if n.endswith(".app") else n


def lib_update(info, total, done):
    root = os.path.abspath(info["root"])
    old = {}
    items = []
    for x in lib_load():
        if os.path.abspath(x.get("path", "")) == root:
            old = x
        else:
            items.append(x)
    ent = dict(old)  # نحافظ على الغلاف وملف التشغيل ووقت اللعب
    if not ent.get("name"):
        appid, sname = steam_info(root)
        ent["name"] = sname or game_name(root)
        if appid:
            ent["appid"] = appid
    ent.update({"path": root, "engine": info["engine"], "label": info["label"], "total": total, "done": done,
                "date": time.strftime("%Y-%m-%d %H:%M"), "updated": time.time()})
    ent.setdefault("added", time.time())
    ent.pop("restored", None)  # عُرّبت من جديد
    if not ent.get("gid"):
        import uuid
        ent["gid"] = game_mark(root) or uuid.uuid4().hex[:16]
    if game_mark(root) != ent["gid"]:
        game_mark(root, ent["gid"])
    ent.pop("outdated", None)
    items.insert(0, ent)
    lib_save(items[:300])
    try:
        update_fp_save(root)
    except Exception:  # noqa
        pass


# ---------------- اكتشاف تحديث اللعبة بعد تعريبها ----------------
# بعد كل تعريب نحفظ «بصمة» الملفات التي كتبناها + أكبر ملفات اللعبة. إن تغيّرت لاحقاً فقد حدّثها Steam / itch / المستخدم:
# الملفات الجديدة تصير هي «الأصل» (بدل النسخة الاحتياطية القديمة) ويُعاد التعريب من الذاكرة.
FP_NAME = "fingerprint.json"


def _fp_stat(path):
    try:
        st = os.stat(path)
        return [st.st_size, int(st.st_mtime)]
    except OSError:
        return None


def update_fp_save(root):
    root = os.path.abspath(root)
    b = os.path.join(root, BACKUP_DIR)
    if not os.path.isdir(b):
        return
    files = {}
    for dp, dns, fns in os.walk(b):
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), b)
            st = _fp_stat(os.path.join(root, rel))
            if st and len(files) < 3000:
                files[rel] = st
    try:
        for rel in json.load(open(os.path.join(b, "installed.json"), encoding="utf-8")):
            st = _fp_stat(os.path.join(root, rel))
            if st and os.path.isfile(os.path.join(root, rel)):
                files[rel] = st
    except Exception:  # noqa
        pass
    big, n = [], 0
    skip_dirs = {BACKUP_DIR, "BepInEx", "_arabizer_qnav", ".git", "__MACOSX", "cache", "saves", "save", "logs",
                 "Logs", "__pycache__", "Saves", "tmp", "temp", "screenshots"}
    skip_ext = (".log", ".txt", ".rpyb", ".rpyc", ".sav", ".save", ".rvdata2.bak", ".bak", ".tmp", ".ini", ".cfg",
                ".json", ".dat", ".rmmzsave", ".rpgsave", ".lock", ".qsp.ver", ".ver")
    for dp, dns, fns in os.walk(root):
        depth = os.path.relpath(dp, root).count(os.sep)
        dns[:] = [d for d in dns if d not in skip_dirs and not d.startswith("_arabizer") and depth < 4]
        for fn in fns:
            n += 1
            rel = os.path.relpath(os.path.join(dp, fn), root)
            if rel in files or "arabizer" in fn.lower() or fn.lower().endswith(skip_ext) or fn == "package.json" \
                    or fn.lower().startswith(("persistent", "output_log", "player")):
                continue
            st = _fp_stat(os.path.join(dp, fn))
            if st:
                big.append((st[0], rel, st))
        if n > 40000:
            break
    big.sort(reverse=True)
    sig = {rel: st for _, rel, st in big[:10]}
    try:
        _write_text(os.path.join(b, FP_NAME), json.dumps({"t": time.time(), "files": files, "sig": sig}))
    except Exception:  # noqa
        pass


def game_update_check(root):
    """هل تغيّرت ملفات اللعبة منذ آخر تعريب؟ يعيد None أو {"files": [...], "sig": bool, "fresh": bool}."""
    root = os.path.abspath(root)
    try:
        fp = json.load(open(os.path.join(root, BACKUP_DIR, FP_NAME), encoding="utf-8"))
    except Exception:  # noqa
        return None
    changed, newest = [], 0
    for rel, old in (fp.get("files") or {}).items():
        st = _fp_stat(os.path.join(root, rel))
        if st and st != old:
            changed.append(rel)
            newest = max(newest, st[1])
    sig = False
    for rel, old in (fp.get("sig") or {}).items():
        st = _fp_stat(os.path.join(root, rel))
        if st != old:
            sig = True
            newest = max(newest, (st or [0, 0])[1])
    if not changed and not sig:
        return None
    # ملفات تغيّرت للتو: ربما التحديث ما زال جارياً — ننتظر
    return {"files": changed, "sig": sig, "fresh": time.time() - newest < 120}


def game_update_adopt(root, changed, log=print):
    """الملفات التي حدّثتها اللعبة تصير هي الأصل الجديد في النسخة الاحتياطية."""
    import shutil
    root = os.path.abspath(root)
    b = os.path.join(root, BACKUP_DIR)
    n = 0
    for rel in changed:
        g, bk = os.path.join(root, rel), os.path.join(b, rel)
        if not os.path.isfile(g) or not os.path.exists(bk):
            continue
        try:
            if _has_arabic_file(g):
                continue  # ما زال ملفنا المعرّب (تغيّر وقته فقط)
            shutil.copy2(g, bk)
            n += 1
        except Exception as ex:  # noqa
            log("تعذر تحديث النسخة الاحتياطية لـ %s: %s" % (rel, ex))
    return n


def lib_remove(path):
    ap = os.path.abspath(path)
    lib_save([x for x in lib_load() if os.path.abspath(x.get("path", "")) != ap])
    try:  # لعبة GameHub أزالها المستخدم بنفسه: لا نعيد إضافتها تلقائياً
        if gamehub_appid(ap):
            c = load_cfg()
            ig = c.get("gh_ignore") or []
            if ap not in ig:
                c["gh_ignore"] = (ig + [ap])[-200:]
                save_cfg(c)
    except Exception:  # noqa
        pass


# ---------------- مكتبة الألعاب: الأغلفة + التشغيل المباشر + وقت اللعب ----------------
COVER_DIR = os.path.join(CACHE_DIR, "covers")
STEAM_CDN = ["https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/%s/library_600x900.jpg",
             "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/library_600x900.jpg",
             "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/header.jpg"]
SKIP_EXE = re.compile(r"(unitycrashhandler|unins\d*|uninstall|crashpad|crash_?report|notification_helper|^python|"
                      r"zsync|dxsetup|vc_?redist|dotnet|setup|prereq|easyanticheat|start_protected|launcherhelper|"
                      r"\bdx\b|redist|helper|updater)", re.I)


def lib_set(path, **kw):
    items = lib_load()
    for it in items:
        if os.path.abspath(it.get("path", "")) == os.path.abspath(path):
            it.update(kw)
    lib_save(items)


def lib_get(path):
    for it in lib_load():
        if os.path.abspath(it.get("path", "")) == os.path.abspath(path):
            return it
    return None


def steam_info(root):
    """إن كانت اللعبة مثبتة عبر Steam: يعيد (appid, الاسم الرسمي)."""
    p = os.path.abspath(root).replace("\\", "/")
    m = re.search(r"^(.*/steamapps)/common/([^/]+)", p, re.I)
    if not m:
        return None, None
    import glob
    sa, inst = m.group(1), m.group(2)
    for acf in glob.glob(os.path.join(sa, "appmanifest_*.acf")):
        try:
            t = open(acf, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        im = re.search(r'"installdir"\s+"([^"]*)"', t)
        if im and im.group(1).lower() == inst.lower():
            a = re.search(r'"appid"\s+"(\d+)"', t)
            n = re.search(r'"name"\s+"([^"]*)"', t)
            return (a.group(1) if a else None), (n.group(1) if n else None)
    return None, None


def steam_roots():
    h = os.path.expanduser("~")
    c = [os.path.join(h, ".steam", "steam"), os.path.join(h, ".local", "share", "Steam"),
         os.path.join(h, ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam"),
         os.path.join(h, "Library", "Application Support", "Steam"),
         r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    return [x for x in c if os.path.isdir(x)]


# ---------------- صور البرنامج نفسه في مكتبة Steam (إن أُضيف كلعبة خارجية) ----------------
SELF_ART_URL = "https://raw.githubusercontent.com/%s/main/steam-art/" % "eN7eRaF/game-arabizer"
SELF_ART_FILES = {"p.png": "grid_portrait_600x900.png", ".png": "grid_wide_920x430.png",
                  "_hero.png": "hero_1920x620.png", "_logo.png": "logo_transparent.png"}


def steam_shortcuts(vdf_path):
    """يقرأ shortcuts.vdf (صيغة ستيم الثنائية): قائمة {appid, AppName, Exe, icon}."""
    import struct
    data = open(vdf_path, "rb").read()
    out, i, n = [], 0, len(data)

    def cstr(j):
        e = data.index(b"\x00", j)
        return data[j:e].decode("utf-8", "replace"), e + 1
    cur, depth = None, 0
    while i < n:
        t = data[i]
        i += 1
        if t == 0x08:
            depth -= 1
            if depth == 1 and cur is not None:
                out.append(cur)
                cur = None
            if depth <= 0:
                break
            continue
        key, i = cstr(i)
        if t == 0x00:
            depth += 1
            if depth == 2:
                cur = {}
        elif t == 0x01:
            val, i = cstr(i)
            if cur is not None and depth == 2:
                cur[key.lower()] = val
        elif t == 0x02:
            val = struct.unpack("<I", data[i:i + 4])[0]
            i += 4
            if cur is not None and depth == 2:
                cur[key.lower()] = val
        else:
            break
    return out


def _shortcut_appid(sc):
    import zlib
    if sc.get("appid"):
        return sc["appid"] & 0xFFFFFFFF
    key = ((sc.get("exe") or "") + (sc.get("appname") or "")).encode("utf-8")
    return (zlib.crc32(key) & 0xFFFFFFFF) | 0x80000000


def steam_self_art(log=print):
    """إن أُضيف «معرّب الألعاب» إلى Steam كلعبة خارجية: نضع له غلافه وبانره وشعاره (مرة واحدة)."""
    done = 0
    for root in steam_roots():
        ud = os.path.join(root, "userdata")
        try:
            users = [u for u in os.listdir(ud) if u.isdigit()]
        except OSError:
            continue
        for u in users:
            vdf = os.path.join(ud, u, "config", "shortcuts.vdf")
            if not os.path.isfile(vdf):
                continue
            try:
                scs = steam_shortcuts(vdf)
            except Exception as ex:  # noqa
                log("shortcuts.vdf: %s" % ex)
                continue
            for sc in scs:
                hay = ((sc.get("appname") or "") + " " + (sc.get("exe") or "")).lower()
                if not ("arabizer" in hay or "معرّب" in hay or "معرب" in hay):
                    continue
                aid = _shortcut_appid(sc)
                grid = os.path.join(ud, u, "config", "grid")
                os.makedirs(grid, exist_ok=True)
                for suf, name in list(SELF_ART_FILES.items()) + [(None, "icon_256.png")]:
                    dst = os.path.join(grid, "%d%s" % (aid, suf)) if suf else None
                    if dst and os.path.isfile(dst):
                        continue  # صورة وضعها المستخدم أو وضعناها قبل: لا نغيّرها
                    src = os.path.join(CACHE_DIR, "steam-art", name)
                    try:
                        if not os.path.isfile(src):
                            os.makedirs(os.path.dirname(src), exist_ok=True)
                            raw = _http_raw(SELF_ART_URL + name, timeout=30)
                            if not raw or raw[:4] != b"\x89PNG":
                                raise RuntimeError("ملف غير صالح")
                            with open(src, "wb") as f:
                                f.write(raw)
                        if dst:  # الأيقونة تبقى في مجلد البرنامج ليختارها المستخدم من خصائص ستيم
                            import shutil
                            shutil.copyfile(src, dst)
                            done += 1
                    except Exception as ex:  # noqa
                        log("صور ستيم: تعذر %s (%s)" % (name, ex))
    return done


def _norm_name(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def game_art(root):
    """صور موجودة داخل اللعبة نفسها تصلح كغلاف."""
    cands = []
    g = find_renpy_game_dir(root)
    if g:
        for n in ("main_menu.png", "main_menu.jpg", "main_menu.webp", "game_menu.png", "window_icon.png"):
            cands.append(os.path.join(g, "gui", n))
    for base in (os.path.join(root, "www"), root, os.path.join(root, "Contents", "Resources", "app.nw", "www")):
        tdir = os.path.join(base, "img", "titles1")
        if os.path.isdir(tdir):
            first = None
            try:
                sysj = json.load(open(os.path.join(base, "data", "System.json"), encoding="utf-8-sig"))
                first = sysj.get("title1Name")
            except Exception:  # noqa
                pass
            names = sorted(n for n in os.listdir(tdir) if n.lower().endswith((".png", ".jpg")))
            if first and first + ".png" in names:
                names.insert(0, first + ".png")
            cands += [os.path.join(tdir, n) for n in names[:3]]
        cands += [os.path.join(base, "icon", "icon.png")]
    try:
        for n in os.listdir(root):
            if n.endswith("_Data"):
                cands.append(os.path.join(root, n, "Resources", "UnityPlayer.png"))
    except OSError:
        pass
    cands += [os.path.join(root, "icon.png")]
    for c in cands:
        if os.path.isfile(c) and os.path.getsize(c) > 1500:
            return c
    return None


# ---------------- SteamGridDB: أغلفة وأيقونات لكل الألعاب ----------------
SGDB_API = "https://www.steamgriddb.com/api/v2"
SGDB_KEY_URL = "https://www.steamgriddb.com/profile/preferences/api"
SGDB_KINDS = {  # النوع -> (المسار، أبعاد مفضلة)
    "grids": ("grids", "600x900,342x482,660x930"),
    "icons": ("icons", ""),
    "heroes": ("heroes", ""),
    "logos": ("logos", ""),
}


def _sgdb(path, key, timeout=20):
    r = _http(SGDB_API + path, None, {"Authorization": "Bearer " + key.strip()}, timeout=timeout)
    if isinstance(r, dict) and r.get("success") is False:
        raise RuntimeError("; ".join(r.get("errors") or ["SteamGridDB error"]))
    return r.get("data") if isinstance(r, dict) else r


def sgdb_search(name, key):
    """بحث عن لعبة بالاسم. يعيد [{id, name, year}]."""
    data = _sgdb("/search/autocomplete/" + urllib.parse.quote(name.strip()), key) or []
    out = []
    for g in data:
        y = ""
        if g.get("release_date"):
            try:
                y = time.strftime("%Y", time.gmtime(int(g["release_date"])))
            except Exception:  # noqa
                pass
        out.append({"id": g.get("id"), "name": g.get("name", ""), "year": y})
    return out


def sgdb_name_match(a, b):
    """هل الاسمان للعبة نفسها؟ (مطابقة صارمة: لا نقبل «قريب من الاسم»)"""
    def clean(t):
        t = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", t or "")  # [18+] و(Demo) وما شابه
        return _norm_name(re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", t.strip()))
    x, y = clean(a), clean(b)
    if not x or not y:
        return False
    if x == y:
        return True
    short, long_ = sorted((x, y), key=len)
    # فرق بسيط فقط (مثل The أو علامة ترقيم أو كلمة Demo) وليس اسماً مختلفاً
    return len(short) >= 6 and long_.startswith(short) and len(long_) - len(short) <= 4


def sgdb_find(entry, key):
    """رقم اللعبة في SteamGridDB: من رقم Steam، وإلا بالاسم بمطابقة صارمة. None إن لم نتأكد."""
    if entry.get("appid"):
        try:
            gid = sgdb_game_by_steam(entry["appid"], key)
            if gid:
                return gid
        except Exception:  # noqa
            pass
    if entry.get("name"):
        for g in sgdb_search(re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", entry["name"]), key)[:8]:
            if sgdb_name_match(g["name"], entry["name"]):
                return g["id"]
    return None


def sgdb_game_by_steam(appid, key):
    d = _sgdb("/games/steam/%s" % appid, key)
    return d.get("id") if isinstance(d, dict) else None


def sgdb_images(game_id, key, kind="grids"):
    """صور اللعبة: [{url, thumb, width, height, style}] (الأفضل تقييماً أولاً)."""
    path, dims = SGDB_KINDS.get(kind, SGDB_KINDS["grids"])
    q = "?dimensions=" + dims if dims else ""
    data = _sgdb("/%s/game/%s%s" % (path, game_id, q), key) or []
    if not data and dims:  # لا توجد بالأبعاد المفضلة: نأخذ أي أبعاد
        data = _sgdb("/%s/game/%s" % (path, game_id), key) or []
    return [{"url": d.get("url"), "thumb": d.get("thumb") or d.get("url"), "width": d.get("width"),
             "height": d.get("height"), "style": d.get("style", ""), "score": d.get("score", 0)}
            for d in data if d.get("url")]


def sgdb_auto_cover(entry, key, out):
    """يختار غلافاً طولياً تلقائياً من SteamGridDB. يعيد المسار أو None."""
    gid = entry.get("sgdb_id") if entry.get("sgdb_ok") else None
    if not gid:
        gid = sgdb_find(entry, key)  # لا نأخذ أول نتيجة إن لم يطابق الاسم: صور لعبة أخرى أسوأ من لا شيء
    if not gid:
        return None
    lib_set(entry.get("path", ""), sgdb_id=gid, sgdb_ok=True)
    imgs = sgdb_images(gid, key, "grids")
    if not imgs:
        return None
    download(imgs[0]["url"], out, timeout=30, curl_timeout=60)
    return out if os.path.getsize(out) > 1000 else None


def auto_cover_path(root):
    import hashlib
    return os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".jpg")


def _sgdb_key():
    try:
        return (load_cfg().get("sgdb_key") or "").strip()
    except Exception:  # noqa
        return ""


def find_cover(entry, allow_net=True):
    """يعيد مسار صورة غلاف للعبة (مخصص ← Steam المحلي ← Steam CDN ← صور اللعبة ← بحث المتجر)."""
    import hashlib
    import shutil
    import glob
    if entry.get("cover") and os.path.isfile(entry["cover"]):
        return entry["cover"]
    root = entry.get("path", "")
    out = os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".jpg")
    if os.path.isfile(out) and os.path.getsize(out) > 1000:
        return out
    if entry.get("page_url") and allow_net:  # رابط صفحة أضافه المستخدم: صوره وحدها (لا SteamGridDB ولا بحث بالاسم)
        return media_image(entry, "cover", out)
    appid = entry.get("appid") or steam_info(root)[0]
    if appid:
        for sr in steam_roots():
            lc = os.path.join(sr, "appcache", "librarycache")
            for c in [os.path.join(lc, "%s_library_600x900.jpg" % appid)] + \
                    glob.glob(os.path.join(lc, str(appid), "**", "*600x900*.jpg"), recursive=True):
                if os.path.isfile(c):
                    os.makedirs(COVER_DIR, exist_ok=True)
                    shutil.copyfile(c, out)
                    return out
        if allow_net and _sgdb_key():
            try:
                if sgdb_auto_cover(entry, _sgdb_key(), out):
                    return out
            except Exception:  # noqa
                pass
        if allow_net:
            for u in STEAM_CDN:
                try:
                    download(u % appid, out, timeout=15, curl_timeout=40)
                    if os.path.getsize(out) > 1000:
                        return out
                except Exception:  # noqa
                    pass
    if allow_net and _sgdb_key() and not appid:
        try:
            if sgdb_auto_cover(entry, _sgdb_key(), out):
                return out
        except Exception:  # noqa
            pass
    if allow_net and not appid:  # غلاف من منصة اللعبة (itch.io / GOG / بحث بالاسم)
        r = media_image(entry, "cover", out)
        if r:
            return r
    art = game_art(root)
    if art:
        return art
    if allow_net and entry.get("name"):
        try:
            q = urllib.parse.quote(entry["name"])
            r = _http("https://store.steampowered.com/api/storesearch/?term=%s&l=english&cc=US" % q, timeout=15)
            want = _norm_name(entry["name"])
            for item in (r.get("items") or [])[:8]:
                got = _norm_name(item.get("name"))
                if got and (got == want or (len(want) > 4 and (got.startswith(want) or want.startswith(got))
                                            and min(len(got), len(want)) / max(len(got), len(want)) > 0.6)):
                    for u in STEAM_CDN:
                        try:
                            download(u % item["id"], out, timeout=15, curl_timeout=40)
                            if os.path.getsize(out) > 1000:
                                lib_set(root, store_id=str(item["id"]))
                                return out
                        except Exception:  # noqa
                            pass
                    break
        except Exception:  # noqa
            pass
    return None


STEAM_HERO_CDN = ["https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/%s/library_hero.jpg",
                  "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/library_hero.jpg"]


def hero_path(root):
    import hashlib
    return os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + "_hero2.jpg")


def find_hero(entry, allow_net=True):
    """الصورة العريضة للعبة (أعلى صفحة اللعبة): مختارة ← Steam المحلي ← Steam CDN ← SteamGridDB. أو None."""
    import glob
    import shutil
    if entry.get("hero") and os.path.isfile(entry["hero"]):
        return entry["hero"]
    root = entry.get("path", "")
    out = hero_path(root)
    if os.path.isfile(out) and os.path.getsize(out) > 1000:
        return out
    if entry.get("page_url") and allow_net:  # رابط صفحة أضافه المستخدم: صوره وحدها (لا SteamGridDB ولا بحث بالاسم)
        return media_image(entry, "hero", out)
    appid = entry.get("appid") or entry.get("store_id") or steam_info(root)[0]
    if appid:
        for sr in steam_roots():
            lc = os.path.join(sr, "appcache", "librarycache")
            for c in [os.path.join(lc, "%s_library_hero.jpg" % appid)] + \
                    [os.path.join(lc, str(appid), "library_hero.jpg")] + \
                    [g for g in glob.glob(os.path.join(lc, str(appid), "**", "library_hero*.jpg"), recursive=True)
                     if "blur" not in os.path.basename(g).lower()]:
                if os.path.isfile(c):
                    os.makedirs(COVER_DIR, exist_ok=True)
                    shutil.copyfile(c, out)
                    return out
    if not allow_net:
        return None
    if appid:
        for u in STEAM_HERO_CDN:
            try:
                download(u % appid, out, timeout=15, curl_timeout=40)
                if os.path.getsize(out) > 5000:
                    return out
            except Exception:  # noqa
                pass
    if not appid:  # ألعاب itch.io وGOG وغيرها: صورة من صفحة اللعبة في منصتها
        r = media_image(entry, "hero", out)
        if r:
            return r
    key = _sgdb_key()
    if key:
        try:
            gid = (entry.get("sgdb_id") if entry.get("sgdb_ok") else None) or sgdb_find(entry, key)
            if gid:
                imgs = sgdb_images(gid, key, "heroes")
                if imgs:
                    download(imgs[0]["url"], out, timeout=30, curl_timeout=60)
                    if os.path.getsize(out) > 5000:
                        return out
        except Exception:  # noqa
            pass
    try:
        if os.path.exists(out) and os.path.getsize(out) <= 5000:
            os.remove(out)
    except OSError:
        pass
    return None


STEAM_WIDE_CDN = ["https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/%s/header.jpg",
                  "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/header.jpg"]


def _art_path(root, suffix):
    import hashlib
    return os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + suffix)


def find_wide(entry, allow_net=True):
    """صورة عريضة لبطاقة المكتبة: مختارة ← رأس Steam (محلي ثم الإنترنت) ← الصورة العريضة ← الغلاف."""
    import glob
    import shutil
    if entry.get("wide") and os.path.isfile(entry["wide"]):
        return entry["wide"]
    root = entry.get("path", "")
    out = _art_path(root, "_wide.jpg")
    if os.path.isfile(out) and os.path.getsize(out) > 1000:
        return out
    if entry.get("page_url") and allow_net:  # رابط صفحة أضافه المستخدم: صوره وحدها (لا SteamGridDB ولا بحث بالاسم)
        return media_image(entry, "wide", out)
    appid = entry.get("appid") or entry.get("store_id") or steam_info(root)[0]
    if appid:
        for sr in steam_roots():
            lc = os.path.join(sr, "appcache", "librarycache")
            for c in [os.path.join(lc, "%s_header.jpg" % appid)] + \
                    glob.glob(os.path.join(lc, str(appid), "**", "header*.jpg"), recursive=True):
                if os.path.isfile(c):
                    os.makedirs(COVER_DIR, exist_ok=True)
                    shutil.copyfile(c, out)
                    return out
        if allow_net:
            for u in STEAM_WIDE_CDN:
                try:
                    download(u % appid, out, timeout=15, curl_timeout=40)
                    if os.path.getsize(out) > 3000:
                        return out
                except Exception:  # noqa
                    pass
            try:
                if os.path.exists(out) and os.path.getsize(out) <= 3000:
                    os.remove(out)
            except OSError:
                pass
    if allow_net and not appid:
        r = media_image(entry, "wide", out)
        if r:
            return r
    h = find_hero(entry, allow_net=False)
    return h or find_cover(entry, allow_net=False)


BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def _http_page(url, timeout=25, referer=None):
    """جلب صفحة ويب كما يطلبها المتصفح (بعض المواقع ترفض الطلبات الآلية)، مع curl كبديل."""
    hdrs = {"User-Agent": BROWSER_UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9"}
    if referer:
        hdrs["Referer"] = referer
    if "f95zone.to" in url and _f95_cookie():
        hdrs["Cookie"] = _f95_cookie()
    try:
        req = urllib.request.Request(url, headers=hdrs)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                import gzip
                raw = gzip.decompress(raw)
            return raw
    except Exception as e:  # noqa
        args = ["--compressed"]
        for k, v in hdrs.items():
            args += ["-H", "%s: %s" % (k, v)]
        try:
            return _curl(args + [url], timeout + 10)
        except Exception:  # noqa
            raise e


def _http_text(url, timeout=20):
    try:
        return _http_raw(url, timeout=timeout).decode("utf-8", "replace")
    except Exception:  # noqa
        return _http_page(url, timeout=timeout).decode("utf-8", "replace")


def _strip_html(s, limit=700):
    import html
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s or "")
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s).strip()
    if len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0] + "…"
    return s


def itch_receipt(root):
    """بيانات اللعبة من تطبيق itch (‎.itch/receipt.json.gz‎) في مجلدها أو ما فوقه."""
    import gzip
    p = os.path.abspath(root)
    for _ in range(4):
        r = os.path.join(p, ".itch", "receipt.json.gz")
        if os.path.isfile(r):
            try:
                with gzip.open(r, "rt", encoding="utf-8") as f:
                    return (json.load(f) or {}).get("game") or None
            except Exception:  # noqa
                return None
        np_ = os.path.dirname(p)
        if np_ == p:
            break
        p = np_
    return None


def gog_id(root):
    """رقم لعبة GOG من ملف goggame-*.info في مجلدها."""
    import glob
    for pat in ("goggame-*.info", os.path.join("*", "goggame-*.info"), os.path.join("Contents", "Resources", "goggame-*.info")):
        for fp in glob.glob(os.path.join(root, pat)):
            try:
                d = json.load(open(fp, encoding="utf-8"))
                return str(d.get("gameId") or d.get("rootGameId") or "")
            except Exception:  # noqa
                m = re.search(r"goggame-(\d+)", fp)
                if m:
                    return m.group(1)
    return None


def _yt_id(u):
    m = re.search(r"(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=)|youtu\.be/)([\w-]{6,})", u or "")
    return m.group(1) if m else None


def _itch_page(url):
    """صور ومقاطع ومعلومات صفحة لعبة على itch.io."""
    import html
    page = _http_text(url, timeout=25)
    shots = []
    sl = re.search(r'(?is)<div[^>]*class="[^"]*screenshot_list[^"]*"[^>]*>(.*?)</div>', page)
    if sl:
        for m in re.finditer(r'(?is)<a[^>]*href="([^"]+)"[^>]*>\s*<img[^>]*?(?:data-src|src)="([^"]+)"', sl.group(1)):
            shots.append({"full": html.unescape(m.group(1)), "thumb": html.unescape(m.group(2))})
    movies = []
    for m in re.finditer(r'(?is)<iframe[^>]*src="([^"]+)"', page):
        vid = _yt_id(html.unescape(m.group(1)))
        if vid:
            movies.append({"url": "https://www.youtube.com/watch?v=" + vid, "external": True,
                           "thumb": "https://img.youtube.com/vi/%s/hqdefault.jpg" % vid, "name": "YouTube"})
    rows = {}
    for m in re.finditer(r'(?is)<tr>\s*<td>([^<]+)</td>\s*<td>(.*?)</td>\s*</tr>', page):
        rows[m.group(1).strip().lower()] = _strip_html(m.group(2), 160)
    desc = re.search(r'(?is)<div class="formatted_description[^"]*"[^>]*>(.*?)</div>\s*(?:<div class="more_information|<div class="game_info)', page)
    og = re.search(r'(?i)<meta[^>]*property="og:image"[^>]*content="([^"]+)"', page)
    return {"shots": shots[:20], "movies": movies[:3], "rows": rows,
            "desc": _strip_html(desc.group(1)) if desc else "", "og": html.unescape(og.group(1)) if og else ""}


def _itch_search(name):
    """يبحث في itch.io عن لعبة بالاسم ويعيد رابطها إن تطابق الاسم."""
    import html
    q = urllib.parse.quote(re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", name))
    page = _http_text("https://itch.io/search?q=%s" % q, timeout=20)
    want = _norm_name(name)
    for m in re.finditer(r'(?is)<a[^>]*class="[^"]*title game_link[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page):
        got = _norm_name(_strip_html(m.group(2)))
        if got and (got == want or (len(want) > 5 and (got.startswith(want) or want.startswith(got)))):
            return html.unescape(m.group(1))
    return None


def _media_itch(game, url=None):
    url = url or (game or {}).get("url")
    if not url:
        return None
    try:
        pg = _itch_page(url)
    except Exception:  # noqa
        pg = {"shots": [], "movies": [], "rows": {}, "desc": "", "og": ""}
    g = game or {}
    rows = pg["rows"]
    user = g.get("user") or {}
    cover = g.get("cover_url") or g.get("still_cover_url") or pg["og"]
    return {"source": "itch.io", "page": url, "cover": cover, "wide": cover,
            "hero": (pg["shots"][0]["full"] if pg["shots"] else ""),
            "movies": pg["movies"], "shots": pg["shots"],
            "dev": user.get("display_name") or user.get("username") or rows.get("author", ""),
            "pub": "", "date": (g.get("published_at") or "")[:10] or rows.get("release date", "") or rows.get("published", ""),
            "genres": rows.get("genre", ""), "desc": g.get("short_text") or pg["desc"]}


def _media_gog(gid):
    d = _http("https://api.gog.com/products/%s?expand=description,screenshots,videos&locale=en-US" % gid, timeout=20)
    if not d or not d.get("id"):
        return None
    fix = lambda u: ("https:" + u) if (u or "").startswith("//") else (u or "")  # noqa
    im = d.get("images") or {}
    shots = []
    for s in d.get("screenshots") or []:
        t = s.get("formatter_template_url") or ""
        if t:
            shots.append({"thumb": fix(t.replace("{formatter}", "ggvgm")), "full": fix(t.replace("{formatter}", "ggvgl_2x"))})
    movies = []
    for v in d.get("videos") or []:
        vid = _yt_id(v.get("video_url"))
        if vid:
            movies.append({"url": "https://www.youtube.com/watch?v=" + vid, "external": True,
                           "thumb": fix(v.get("thumbnail_url")) or "https://img.youtube.com/vi/%s/hqdefault.jpg" % vid,
                           "name": "YouTube"})
    return {"source": "GOG", "page": fix((d.get("links") or {}).get("product_card")),
            "cover": fix(im.get("logo2x") or im.get("logo")), "wide": fix(im.get("logo2x") or im.get("logo")),
            "hero": fix(im.get("background")), "movies": movies[:3], "shots": shots[:20],
            "dev": "", "pub": "", "date": (d.get("release_date") or "")[:10], "genres": "",
            "desc": _strip_html((d.get("description") or {}).get("lead") or (d.get("description") or {}).get("full"))}


def _media_steam(appid):
    d = {}
    # بعض الألعاب (خصوصاً ألعاب الكبار) لا يعرض Steam بياناتها لمنطقتك: نعيد الطلب بمنطقة أخرى
    for cc in ("", "&cc=us", "&cc=de"):
        try:
            r = _http("https://store.steampowered.com/api/appdetails?appids=%s&l=arabic%s" % (appid, cc), timeout=20)
        except Exception:  # noqa
            continue
        d = ((r or {}).get(str(appid)) or {}).get("data") or {}
        if d:
            break
    if not d:
        return None
    movies = []
    for m in d.get("movies") or []:
        mp4, webm = m.get("mp4") or {}, m.get("webm") or {}
        url = (mp4.get("max") or mp4.get("480") or webm.get("max") or webm.get("480")
               or m.get("hls_h264") or m.get("dash_h264") or "")
        if url:
            movies.append({"thumb": m.get("thumbnail", ""), "url": url, "name": m.get("name", "")})
    shots = [{"thumb": x.get("path_thumbnail", ""), "full": x.get("path_full", "")}
             for x in d.get("screenshots") or [] if x.get("path_full")]
    cdn = "https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/%s/" % appid
    return {"source": "Steam", "appid": str(appid), "page": "https://store.steampowered.com/app/%s" % appid,
            "title": d.get("name", ""), "cover": cdn + "library_600x900.jpg", "wide": cdn + "header.jpg",
            "hero": cdn + "library_hero.jpg",
            "movies": movies[:4], "shots": shots[:20],
            "dev": "، ".join(d.get("developers") or []), "pub": "، ".join(d.get("publishers") or []),
            "date": (d.get("release_date") or {}).get("date", ""),
            "genres": "، ".join(g.get("description", "") for g in (d.get("genres") or [])[:3]),
            "desc": _strip_html(d.get("short_description") or "")}


def _page_imgs(page, url):
    """صور المحتوى في الصفحة (<img>) دون الشعار والأيقونات وصور «ألعاب مشابهة» والإعلانات:
    تُتجاهل أي صورة داخل رابط إلى صفحة أخرى، وما بعد أقسام المقترحات والتعليقات."""
    import html
    body = re.sub(r"(?is)<(script|style|noscript|header|nav|footer|aside)\b.*?</\1>", " ", page)
    cut = re.search(r"(?is)>\s*(?:More Like This|Related (?:Games|Posts)|You May Also Like|Similar Games|"
                    r"Leave a (?:Reply|Comment)|Comments?)\s*<|class=[\"'][^\"']*(?:related|comments?-area|"
                    r"yarpp|jp-relatedposts|similar)", body)
    if cut:
        body = body[:cut.start()]
    linked = []
    for a in re.finditer(r"(?is)<a\b([^>]*)>(.*?)</a>", body):
        h = re.search(r"(?i)href=[\"']([^\"']+)", a.group(1))
        if not (h and re.search(r"(?i)\.(?:png|jpe?g|webp)(?:\?|$)", h.group(1))):
            linked.append((a.start(), a.end()))
    out = []
    for m in re.finditer(r"(?is)<img\b[^>]*>", body):
        if any(a <= m.start() < b for a, b in linked):
            continue
        tag = m.group(0)
        src = ""
        ss = re.search(r"(?i)\b(?:data-lazy-srcset|data-srcset|srcset)=[\"']([^\"']+)", tag)
        if ss:
            best = 0
            for part in ss.group(1).split(","):
                bits = part.strip().split()
                w = int(re.sub(r"\D", "", bits[1]) or 0) if len(bits) > 1 else 0
                if bits and w >= best:
                    best, src = w, bits[0]
        if not src:
            for attr in ("data-lazy-src", "data-src", "data-original", "src"):
                g = re.search(r"(?i)\b%s=[\"']([^\"']+)" % attr, tag)
                if g and not g.group(1).startswith("data:"):
                    src = g.group(1)
                    break
        if not src:
            continue
        u = urllib.parse.urljoin(url, html.unescape(src))
        name = urllib.parse.urlparse(u).path.lower()
        if not re.search(r"\.(?:png|jpe?g|webp)$", name):
            continue
        if re.search(r"logo|favicon|icon|avatar|gravatar|emoji|badge|button|banner|sprite|spinner|loading|placeholder", name):
            continue
        dims = re.search(r"-(\d{2,4})x(\d{2,4})\.(?:png|jpe?g|webp)", name)
        if dims and max(int(dims.group(1)), int(dims.group(2))) < 400:
            continue
        w = re.search(r"(?i)\bwidth=[\"']?(\d+)", tag)
        if w and int(w.group(1)) < 200:
            continue
        if u not in out:
            out.append(u)
    return out


def _media_generic(url):
    """أي موقع آخر: العنوان والصورة والوصف من وسوم المشاركة (Open Graph) وأكبر الصور في الصفحة."""
    import html
    page = _http_page(url, timeout=25).decode("utf-8", "replace")
    _save_last_page(page)

    def meta(*names):
        for n in names:
            m = re.search(r'(?is)<meta[^>]*(?:property|name)=["\']%s["\'][^>]*content=["\']([^"\']+)' % re.escape(n), page) or \
                re.search(r'(?is)<meta[^>]*content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\']%s["\']' % re.escape(n), page)
            if m:
                return html.unescape(m.group(1)).strip()
        return ""
    img = urllib.parse.urljoin(url, meta("og:image", "twitter:image", "og:image:url")) if meta("og:image", "twitter:image", "og:image:url") else ""
    shots, seen = [], {img}
    for m in re.finditer(r'(?is)<a[^>]*href=["\']([^"\']+\.(?:png|jpe?g|webp))(?:\?[^"\']*)?["\']', page):
        u = urllib.parse.urljoin(url, html.unescape(m.group(1)))
        if u not in seen:
            seen.add(u)
            shots.append({"full": u, "thumb": u})
    for u in _page_imgs(page, url):
        if u not in seen:
            seen.add(u)
            shots.append({"full": u, "thumb": u})
    movies = []
    for m in re.finditer(r'(?is)(?:src|href)=["\']([^"\']*(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=)|youtu\.be/)[^"\']+)', page):
        vid = _yt_id(html.unescape(m.group(1)))
        if vid and all(vid not in x["url"] for x in movies):
            movies.append({"url": "https://www.youtube.com/watch?v=" + vid, "external": True,
                           "thumb": "https://img.youtube.com/vi/%s/hqdefault.jpg" % vid, "name": "YouTube"})
    title = meta("og:title", "twitter:title")
    if not title:
        t = re.search(r"(?is)<title>(.*?)</title>", page)
        title = _strip_html(t.group(1), 120) if t else ""
    host = urllib.parse.urlparse(url).netloc.replace("www.", "")
    return {"source": host, "page": url, "title": title, "cover": img, "wide": img,
            "hero": shots[0]["full"] if shots else img, "movies": movies[:3], "shots": shots[:20],
            "dev": meta("author"), "pub": "", "date": meta("article:published_time")[:10], "genres": "",
            "desc": _strip_html(meta("og:description", "description", "twitter:description"))}


F95 = "https://f95zone.to"


class F95LoginNeeded(RuntimeError):
    pass


def _f95_cookie():
    try:
        return (load_cfg().get("f95_cookie") or "").strip()
    except Exception:  # noqa
        return ""


def f95_login(user, pwd):
    """تسجيل الدخول إلى F95zone بحساب المستخدم. لا نحفظ كلمة المرور: نحفظ كوكي الجلسة فقط."""
    import http.cookiejar
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.addheaders = [("User-Agent", BROWSER_UA), ("Accept-Language", "en-US,en;q=0.9")]
    page = op.open(F95 + "/login/", timeout=25).read().decode("utf-8", "replace")
    tok = re.search(r'name="_xfToken"\s+value="([^"]+)"', page) or re.search(r'data-csrf="([^"]+)"', page)
    form = {"login": user, "password": pwd, "remember": "1", "_xfRedirect": F95 + "/",
            "_xfToken": tok.group(1) if tok else ""}
    req = urllib.request.Request(F95 + "/login/login", data=urllib.parse.urlencode(form).encode("utf-8"),
                                 headers={"Referer": F95 + "/login/", "Content-Type": "application/x-www-form-urlencoded"})
    try:
        body = op.open(req, timeout=25).read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
    names = {c.name: c.value for c in jar}
    if "xf_user" not in names:
        if re.search(r"(?i)two-step|two_step|/login/two-step", body):
            raise RuntimeError("حسابك عليه تحقق بخطوتين: استخدم «لصق الكوكي» بدلاً من كلمة المرور.")
        if re.search(r"(?i)captcha|recaptcha|hcaptcha|turnstile", body):
            raise RuntimeError("طلب الموقع إثبات أنك لست روبوتاً: استخدم «لصق الكوكي» بدلاً من كلمة المرور.")
        m = re.search(r'(?is)<div class="blockMessage[^"]*">(.*?)</div>', body)
        raise RuntimeError(_strip_html(m.group(1), 200) if m else "لم ينجح تسجيل الدخول. تأكد من الاسم وكلمة المرور.")
    cookie = "; ".join("%s=%s" % (k, v) for k, v in names.items() if k.startswith("xf_"))
    cfg = load_cfg()
    cfg["f95_cookie"] = cookie
    save_cfg(cfg)
    return cookie


def f95_set_cookie(text):
    """كوكي منسوخ من المتصفح: إما السطر كاملاً أو قيمة xf_user وحدها."""
    t = (text or "").strip().strip('"').strip()
    if t.lower().startswith("cookie:"):
        t = t[7:].strip()
    if t and "=" not in t:
        t = "xf_user=" + t
    cfg = load_cfg()
    cfg["f95_cookie"] = t
    save_cfg(cfg)
    return t


def _diag(msg):
    try:
        os.makedirs(os.path.join(CACHE_DIR, "logs"), exist_ok=True)
        with open(os.path.join(CACHE_DIR, "logs", "accounts.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:  # noqa
        pass


def f95_whoami():
    """اسم المستخدم المسجّل في F95zone (من جلسة الدخول المحفوظة)، أو None إن انتهت الجلسة."""
    if not _f95_cookie():
        return None
    page = ""
    for u in (F95 + "/account/", F95 + "/"):
        try:
            page = _http_page(u, timeout=30, referer=F95 + "/").decode("utf-8", "replace")
            break
        except Exception as ex:  # noqa
            err = ex
    if not page:
        raise err
    if 'data-logged-in="true"' not in page and "/logout/" not in page:
        return None
    m = re.search(r'(?is)<span class="p-navgroup-linkText">\s*([^<]+?)\s*</span>', page) or \
        re.search(r'data-username="([^"]+)"', page)
    name = (m.group(1).strip() if m else "") or "?"
    cfg = load_cfg()
    if cfg.get("f95_user") != name:
        cfg["f95_user"] = name
        save_cfg(cfg)
    return name


def f95_logout():
    cfg = load_cfg()
    cfg.pop("f95_cookie", None)
    cfg.pop("f95_user", None)
    save_cfg(cfg)


ITCH_KEYS_URL = "https://itch.io/user/settings/api-keys"


def _itch_key():
    try:
        return (load_cfg().get("itch_key") or "").strip()
    except Exception:  # noqa
        return ""


def itch_api(path, key=None):
    key = key or _itch_key()
    if not key:
        raise RuntimeError("لا يوجد مفتاح itch.io")
    return _http("https://api.itch.io/" + path.lstrip("/"), headers={"Authorization": "Bearer " + key}, timeout=25)


def itch_whoami(key=None):
    u = (itch_api("profile", key) or {}).get("user") or {}
    return u.get("display_name") or u.get("username")


def itch_owned(refresh=False):
    """ألعابك المشتراة/المملوكة في itch.io (تُحفظ يوماً كاملاً)."""
    if not _itch_key():
        return []
    cache = os.path.join(CACHE_DIR, "itch_owned.json")
    try:
        if not refresh and time.time() - os.path.getmtime(cache) < 86400:
            return json.load(open(cache, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    games, page = [], 1
    while page <= 40:
        d = itch_api("profile/owned-keys?page=%d" % page) or {}
        keys = d.get("owned_keys") or []
        for k in keys:
            g = k.get("game")
            if g and g.get("url") and all(x.get("id") != g.get("id") for x in games):
                games.append(g)
        if len(keys) < int(d.get("per_page") or 50):
            break
        page += 1
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        json.dump(games, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
    except OSError:
        pass
    return games


def itch_owned_match(name):
    """لعبة من مكتبتك في itch.io يطابق اسمها اسم اللعبة."""
    want = _norm_name(re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", name or ""))
    if len(want) < 3:
        return None
    try:
        games = itch_owned()
    except Exception:  # noqa
        return None
    for g in games:
        got = _norm_name(g.get("title"))
        if got and (got == want or (len(want) > 5 and (got.startswith(want) or want.startswith(got)))):
            return g
    return None


def _save_last_page(page):
    """آخر صفحة جُلبت للاستيراد (للتشخيص إن لم تظهر الصور)."""
    try:
        d = os.path.join(CACHE_DIR, "logs")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "last_page.html"), "w", encoding="utf-8") as f:
            f.write(page)
    except Exception:  # noqa
        pass


def _f95_img(u):
    """صورة F95 بحجمها الكامل: المصغّرات على preview.f95zone.to لها أصل بنفس المسار على attachments."""
    u = (u or "").strip()
    if u.startswith("//"):
        u = "https:" + u
    return re.sub(r"^https?://preview\.f95zone\.to/", "https://attachments.f95zone.to/", u)


def _media_f95_thread(url, hint=None):
    """صفحة لعبة على F95zone (‎/threads/...‎): الغلاف ولقطات الشاشة والوصف من أول مشاركة فقط."""
    import html
    page = _http_page(url, timeout=25, referer=F95 + "/").decode("utf-8", "replace")
    _save_last_page(page)
    hint = hint or {}
    first = page
    a = re.search(r'(?is)<article[^>]*class="[^"]*message--post', page)
    if a:
        b = re.search(r'(?is)<article[^>]*class="[^"]*message--post', page[a.end():])
        first = page[a.start(): a.end() + b.start()] if b else page[a.start():]
    body = re.search(r'(?is)<div class="bbWrapper">(.*)', first)
    body = body.group(1) if body else first
    imgs = []

    def add(u):
        u = _f95_img(html.unescape(u)).replace("/thumb/", "/")
        if "attachments.f95zone.to/" in u and re.search(r"(?i)\.(png|jpe?g|webp|gif)(\?|$)", u) and u not in imgs:
            imgs.append(u)
    for m in re.finditer(r'(?is)<a[^>]*href=["\']([^"\']+)["\'][^>]*>\s*<img|<img[^>]*?(?:data-src|data-url|src)=["\']([^"\']+)', body):
        add(m.group(1) or m.group(2))
    t = re.search(r'(?is)<h1[^>]*class="[^"]*p-title-value[^"]*"[^>]*>(.*?)</h1>', page)
    full = _strip_html(re.sub(r'(?is)<a[^>]*labelLink.*?</a>|<span[^>]*class="[^"]*label[^"]*".*?</span>', " ", t.group(1)), 200) \
        if t else (hint.get("title") or "")
    br = re.findall(r"\[([^\]]+)\]", full)
    title = re.sub(r"\s*\[[^\]]*\]", "", full).strip() or hint.get("title") or ""
    dev = br[-1] if len(br) >= 2 else (hint.get("creator") or "")
    text = _strip_html(body, 4000)
    ov = re.search(r"(?is)Overview\s*:?\s*(.+?)(?:\n\s*(?:Thread Updated|Release Date|Developer|Censored|Version|OS)\s*:|$)", text)
    desc = (ov.group(1) if ov else text)[:700].strip()
    rel = re.search(r"(?i)Release Date\s*:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", text)
    tid = re.search(r"/threads/(?:[^/]*\.)?(\d+)", url)
    if not imgs and "Log in or register to see attachments" in body:
        raise F95LoginNeeded("F95zone يُخفي صور الألعاب عن الزوار: سجّل دخولك بحسابك مرة واحدة.")
    if not imgs and not hint and tid and title:  # الزائر لا يرى المرفقات: نأخذها من القائمة برقم الموضوع
        for q in (title, re.sub(r"[^\w\s]", " ", title).strip()):
            try:
                hit = [r for r in _f95_rows(q) if str(r.get("thread_id")) == tid.group(1)]
            except Exception:  # noqa
                hit = []
            if hit:
                hint = hit[0]
                dev = dev or hint.get("creator") or ""
                break
    cover = imgs[0] if imgs else _f95_img(hint.get("cover") or "")
    shots = imgs[1:] or [_f95_img(x) for x in (hint.get("screens") or [])]
    if not cover and not shots:  # بنية غير متوقعة: نجرب الطريقة العامة على نفس الصفحة
        og = re.search(r'(?is)<meta[^>]*property=["\']og:image["\'][^>]*content=["\']([^"\']+)', page)
        cover = _f95_img(html.unescape(og.group(1))) if og and "logo" not in og.group(1).lower() else ""
        shots = [u for u in (_f95_img(x) for x in _page_imgs(first, url)) if u != cover]
        if not cover and shots:
            cover = shots.pop(0)
        if not cover:
            return None
    tags = hint.get("tags") or []
    return {"source": "F95zone", "page": url, "title": title, "cover": cover, "wide": cover,
            "hero": shots[0] if shots else cover, "movies": [],
            "shots": [{"full": u, "thumb": u} for u in shots[:20]],
            "dev": dev, "pub": "", "date": rel.group(1) if rel else "",
            "genres": ", ".join(str(x) for x in tags[:8]) if tags and isinstance(tags[0], str) else "",
            "desc": desc}


def _f95_search(name):
    """يبحث في قائمة F95zone (‎/sam/latest_alpha‎) عن لعبة بالاسم. يعيد بيانات أفضل تطابق أو None."""
    base = re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", name or "")
    base = re.sub(r"(?i)[\s_\-]+(v?\d[\w.]*|final|demo|pc|mac|windows|linux|avenger|completed?)$", "", base)
    base = re.sub(r"[_]+", " ", base).strip()
    if len(_norm_name(base)) < 3:
        return None
    rows = _f95_rows(base)
    want = _norm_name(base)
    best = None
    for r in rows:
        got = _norm_name(r.get("title"))
        if not got:
            continue
        if got == want:
            return r
        if best is None and len(want) > 5 and (got.startswith(want) or want.startswith(got)):
            best = r
    return best


def _f95_rows(text):
    """نتائج بحث قائمة F95zone (‎latest_alpha‎): تظهر فيها الأغلفة واللقطات حتى دون تسجيل دخول."""
    q = urllib.parse.quote(text)
    u = F95 + "/sam/latest_alpha/latest_data.php?cmd=list&cat=games&page=1&search=%s&sort=likes&rows=30&_=%d" % (
        q, int(time.time() * 1000))
    try:
        raw = _http_page(u, timeout=20, referer=F95 + "/sam/latest_alpha/")
    except Exception as ex:  # noqa
        body = b""
        try:
            body = ex.read()[:4000]
        except Exception:  # noqa
            pass
        try:
            with open(os.path.join(CACHE_DIR, "logs", "last_f95_list.json"), "wb") as f:
                f.write(("ERROR %r\n%s\n" % (ex, u)).encode("utf-8") + body)
        except Exception:  # noqa
            pass
        if b"logged in" in body:
            raise F95LoginNeeded("قائمة F95zone تتطلب تسجيل الدخول بحسابك.")
        raise
    try:
        with open(os.path.join(CACHE_DIR, "logs", "last_f95_list.json"), "wb") as f:
            f.write(raw)
    except Exception:  # noqa
        pass
    data = json.loads(raw.decode("utf-8", "replace"))
    return ((data.get("msg") or {}).get("data") if isinstance(data.get("msg"), dict) else None) or data.get("data") or []


def _media_f95(url, name=None):
    """F95zone: رابط موضوع لعبة، أو رابط قائمة latest_alpha (نبحث فيها باسم اللعبة)."""
    m = re.search(r"f95zone\.to/threads/(?:[^/]*\.)?(\d+)", url)
    if m:
        return _media_f95_thread(url.split("#")[0])
    s = re.search(r"search=([^/&#]+)", url)
    q = urllib.parse.unquote_plus(s.group(1)) if s else (name or "")
    r = _f95_search(q) if q else None
    if not r:
        raise RuntimeError("لم أجد اللعبة «%s» في F95zone. افتح صفحة اللعبة هناك والصق رابطها (‎f95zone.to/threads/...‎)." % (q or "?"))
    turl = "%s/threads/%s/" % (F95, r.get("thread_id"))
    try:
        return _media_f95_thread(turl, hint=r)
    except Exception:  # noqa
        cover = _f95_img(r.get("cover") or "")
        shots = [_f95_img(x) for x in (r.get("screens") or [])]
        return {"source": "F95zone", "page": turl, "title": r.get("title") or "", "cover": cover, "wide": cover,
                "hero": shots[0] if shots else cover, "movies": [], "shots": [{"full": u, "thumb": u} for u in shots],
                "dev": r.get("creator") or "", "pub": "", "date": "", "genres": "", "desc": ""}


def media_from_url(url, name=None):
    """يستورد معلومات اللعبة وصورها من رابط صفحتها: Steam أو itch.io أو GOG أو أي موقع."""
    url = (url or "").strip()
    if not re.match(r"^https?://", url):
        url = "https://" + url
    m = re.search(r"store\.steampowered\.com/app/(\d+)|steamcommunity\.com/app/(\d+)", url)
    if m:
        return _media_steam(m.group(1) or m.group(2))
    if "f95zone.to" in url:
        return _media_f95(url, name)
    if ".itch.io/" in url:
        return _media_itch(None, url.split("#")[0].split("?")[0])
    if "gog.com" in url:
        page = _http_text(url, timeout=25)
        g = re.search(r'(?:card-product|data-product-id|productId)["\']?\s*[:=]\s*["\']?(\d{6,})', page)
        if g:
            r = _media_gog(g.group(1))
            if r:
                r["page"] = url
                return r
    return _media_generic(url)


def game_media(entry, allow_net=True):
    """صور ومقاطع ومعلومات اللعبة من منصتها (Steam ← itch.io ← GOG ← بحث itch بالاسم). تُحفظ محلياً."""
    root = entry.get("path", "")
    out = _art_path(root, "_media.json")
    if os.path.isfile(out):
        try:
            d = json.load(open(out, encoding="utf-8"))
            d.setdefault("source", "Steam")
            if d.get("source") == "Steam" and d.get("appid") and not d.get("page"):
                d["page"] = "https://store.steampowered.com/app/%s" % d["appid"]
            return d
        except Exception:  # noqa
            pass
    if not allow_net:
        return None
    info = None
    if entry.get("page_url"):  # رابط أضافه المستخدم: مصدره الوحيد (لا نخلطه بصور لعبة أخرى بنفس الاسم)
        try:
            info = media_from_url(entry["page_url"], entry.get("name"))
        except Exception as ex:  # noqa
            entry["_page_err"] = str(ex)
            if isinstance(ex, F95LoginNeeded):
                entry["_page_login"] = True
            info = None
        if not info:
            return None
    try:
        appid = entry.get("appid") or entry.get("store_id") or steam_info(root)[0]
        if appid and not info:
            info = _media_steam(appid)
        if not info:
            g = itch_receipt(root)
            if g:
                info = _media_itch(g)
        if not info:
            gid = gog_id(root)
            if gid:
                info = _media_gog(gid)
        if not info and entry.get("name") and _itch_key():
            g = itch_owned_match(entry["name"])  # من مكتبتك في itch.io (يشمل الألعاب المخفية عن الزوار)
            if g:
                info = _media_itch(g)
        if not info and entry.get("name"):
            u = _itch_search(entry["name"])
            if u:
                info = _media_itch(None, u)
    except Exception:  # noqa
        info = None
    if not info:
        return None
    try:
        os.makedirs(COVER_DIR, exist_ok=True)
        json.dump(info, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    except OSError:
        pass
    return info


def steam_media(entry, allow_net=True):  # للتوافق مع النسخ السابقة
    return game_media(entry, allow_net)


def media_image(entry, kind, out):
    """ينزّل صورة (cover / wide / hero) من بيانات منصة اللعبة إلى out. يعيد المسار أو None."""
    m = game_media(entry, allow_net=True) or {}
    u = m.get(kind) or (m.get("hero") if kind == "wide" else "") or \
        ((m.get("shots") or [{}])[0].get("full") if kind in ("hero", "wide") else "")
    if not u:
        return None
    try:
        download(u, out, timeout=20, curl_timeout=60)
        if os.path.getsize(out) > 2000:
            return out
    except Exception:  # noqa
        pass
    try:
        os.remove(out)
    except OSError:
        pass
    return None


def media_file(url):
    """مسار التخزين المحلي لصورة من الإنترنت (يُحمّل عند الطلب)."""
    import hashlib
    ext = os.path.splitext(urllib.parse.urlparse(url).path)[1][:5] or ".jpg"
    p = os.path.join(COVER_DIR, "media", hashlib.md5(url.encode("utf-8")).hexdigest()[:16] + ext)
    if "f95zone" in url and os.path.isfile(p):
        _fix_avif(p)  # نسخ قديمة نزلت بصيغة AVIF
    return p


def fetch_media_file(url):
    p = media_file(url)
    if os.path.isfile(p) and os.path.getsize(p) > 500:
        return _fix_avif(p)
    try:
        download(url, p, timeout=20, curl_timeout=60)
        return p if os.path.getsize(p) > 500 else None
    except Exception:  # noqa
        return None


def fmt_ago(ts):
    if not ts:
        return ""
    d = max(0, time.time() - ts)
    if d < 90:
        return "الآن"
    if d < 3600:
        return "منذ %d دقيقة" % (d // 60)
    if d < 86400:
        h = int(d // 3600)
        return "منذ ساعة" if h == 1 else ("منذ ساعتين" if h == 2 else "منذ %d ساعات" % h if h <= 10 else "منذ %d ساعة" % h)
    days = int(d // 86400)
    return "أمس" if days == 1 else ("منذ يومين" if days == 2 else "منذ %d أيام" % days if days <= 10 else "منذ %d يوماً" % days)


def game_status(e):
    """حالة التعريب لعرضها على الغلاف: (النص، النوع ok|warn|info|bad)."""
    if not os.path.exists(e.get("path", "")):
        return "غير موجودة", "bad"
    total, done = e.get("total") or 0, e.get("done") or 0
    if not total and not e.get("updated"):
        return "غير معرّبة", "plain"  # أُضيفت بالاكتشاف ولم تُعرّب بعد
    if total:
        pct = done * 100 // total
        return ("معرّبة", "ok") if pct >= 99 else ("%d%%" % pct, "warn")
    if e.get("engine") in ("unity", "renpy"):
        return "تعريب حي", "info"
    return "جديدة", "info"


def runner_label(e, how=None):
    """طريقة التشغيل باختصار لعرضها على الغلاف، أو "" إن لم تكن مهمة (ويندوز)."""
    if os.name == "nt":
        return "Steam" if (how or {}).get("kind") == "steam" else ""
    try:
        how = how or (find_launch(e) if os.path.exists(e.get("path", "")) else None)
    except Exception:  # noqa
        how = None
    if not how:
        return ""
    k = how.get("kind")
    if k == "steam":
        return "Steam"
    if k == "gamehub":
        return "GameHub"
    if k == "win":
        pref = e.get("runner") or load_cfg().get("win_runner", "")
        return dict(WIN_RUNNERS).get(pref, "").split(" (")[0] if pref else "تطبيق ويندوز"
    return "أصلي"


# ---------------- «نسخة جديدة متوفرة»: F95zone و itch.io ----------------
_VER_RX = re.compile(r"(?i)(?:\b(?:ver(?:sion)?\.?|v)\s*)?(\d+(?:\.\d+)+[a-z]?)\b")


def _ver_tuple(v):
    m = re.match(r"(\d+(?:\.\d+)*)([a-z]?)", re.sub(r"^[^\d]*", "", (v or "").strip().lower()))
    if not m:
        return None
    return tuple(int(x) for x in m.group(1).split(".")) + ((ord(m.group(2)) - 96,) if m.group(2) else ())


def _ver_newer(a, b):
    """هل النسخة a أحدث من b؟ (نقارن فقط صيغاً متشابهة: 0.71 مقابل 0.70، لا Ver.70 مقابل 0.71)."""
    ta, tb = _ver_tuple(a), _ver_tuple(b)
    if not ta or not tb:
        return False
    if (len(ta) == 1) != (len(tb) == 1):
        return False
    n = max(len(ta), len(tb))
    return ta + (0,) * (n - len(ta)) > tb + (0,) * (n - len(tb))


def installed_version(entry):
    """رقم النسخة المثبتة: يدوي ← من اسم المجلد ومجلداته الأعلى ← من اسم اللعبة."""
    if entry.get("inst_ver"):
        return entry["inst_ver"]
    p = os.path.abspath(entry.get("path") or "")
    parts = [x for x in p.split(os.sep)[-3:] if x] + [entry.get("name") or ""]
    for part in reversed(parts):
        if part == BACKUP_DIR:
            continue
        m = re.search(r"(?i)\b(?:ver(?:sion)?\.?|v)\s*(\d+(?:\.\d+)+[a-z]?)\b", part.replace("_", " "))
        if not m:
            m = re.search(r"(?<![\d.])(\d+\.\d+(?:\.\d+)*[a-z]?)(?![\d.])", part.replace("_", " "))
        if m:
            return m.group(1)
    return None


def latest_version(entry):
    """آخر نسخة منشورة في صفحة اللعبة (F95zone: عنوان الموضوع، itch.io: أسماء ملفات التحميل)."""
    url = (entry.get("page_url") or "").strip()
    if not url:
        return None
    if "f95zone.to" in url:
        html_ = _http_page(url, timeout=25).decode("utf-8", "replace")
        t = re.search(r"(?is)<title>(.*?)</title>", html_)
        t = t.group(1) if t else ""
        m = re.search(r"\[\s*v?\s*(\d+(?:\.\d+)*[a-z]?)[^\]]*\]", t, re.I) or \
            re.search(r"(?i)<b>\s*Version\s*</b>\s*:\s*v?(\d+(?:\.\d+)*[a-z]?)", html_)
        return m.group(1) if m else None
    if ".itch.io/" in url:
        html_ = _http_text(url.split("#")[0], timeout=25)
        names = re.findall(r'class="name"[^>]*title="([^"]+)"', html_) + re.findall(r'class="upload_name".*?<strong[^>]*>([^<]+)<', html_, re.S)
        best = None
        for n in names:
            for v in _VER_RX.findall(n.replace("_", " ")):
                if best is None or _ver_newer(v, best):
                    best = v
        return best
    return None


def check_new_version(entry):
    """يعيد رقم النسخة الأحدث إن وُجدت، وإلا None."""
    cur = installed_version(entry)
    if not cur:
        return None
    try:
        lat = latest_version(entry)
    except Exception:  # noqa
        return None
    return lat if lat and _ver_newer(lat, cur) else None


# ---------------- اكتشاف الألعاب المثبتة (Steam / itch.io / GOG / Epic / Heroic / مجلدات الألعاب) ----------------
def _vdf_values(text, key):
    return re.findall(r'"%s"\s+"([^"]*)"' % re.escape(key), text, re.I)


def gamehub_libs():
    """مكتبات GameHub: يثبّت ألعاب Steam بنفس ترتيب Steam داخل ~/GameHub (وفي مكتبات إضافية يختارها المستخدم)."""
    h = os.path.join(os.path.expanduser("~"), "GameHub")
    libs = []
    for lib in (h, os.path.join(h, "SteamLibrary")):
        if os.path.isdir(os.path.join(lib, "steamapps")):
            libs.append(lib)
        for vf in ("libraryfolder.vdf", "libraryfolders.vdf"):
            try:
                libs += [p.replace("\\\\", "\\") for p in
                         _vdf_values(open(os.path.join(lib, vf), encoding="utf-8", errors="replace").read(), "path")]
            except OSError:
                pass
    return libs


GAMEHUB_BUNDLE = "com.gamemac.www"


def gamehub_app():
    for p in ("/Applications/GameHub.app", os.path.expanduser("~/Applications/GameHub.app")):
        if os.path.isdir(p):
            return p
    return _find_app(["GameHub"]) if sys.platform == "darwin" else None


def gamehub_appid(root, entry=None):
    """رقم اللعبة في GameHub إن كانت مثبتة من مكتبته (~/GameHub/.../steamapps/common/اللعبة)، وإلا None."""
    root = os.path.abspath(root or "")
    for lib in gamehub_libs():
        sa = os.path.abspath(os.path.join(lib, "steamapps"))
        common = os.path.join(sa, "common") + os.sep
        if not root.startswith(common):
            continue
        inst = root[len(common):].split(os.sep)[0]
        try:
            for n in os.listdir(sa):
                if n.startswith("appmanifest_") and n.endswith(".acf"):
                    t = open(os.path.join(sa, n), encoding="utf-8", errors="replace").read()
                    if (_vdf_values(t, "installdir") or [""])[0] == inst:
                        return (_vdf_values(t, "appid") or [n[12:-4]])[0]
        except OSError:
            pass
        return (entry or {}).get("appid")
    return None


def gamehub_native_ok(entry, root):
    """هل يستطيع البرنامج تشغيل هذه اللعبة بنفسه بدون Wine؟ (RPG Maker و Ren'Py و QSP)"""
    try:
        if rpgm_app_dir(root):
            return True
        if entry.get("engine") in ("rgss", "renpy", "qsp"):
            return True
        return is_rgss_folder(root, os.listdir(root))
    except Exception:  # noqa
        return False


def gamehub_prefers(entry, root):
    """لعبة من GameHub: تُشغَّل عبره أم من البرنامج؟ اختيار المستخدم أولاً، وإلا: البرنامج للألعاب التي يشغّلها أصلياً."""
    pref = entry.get("gh_launch")
    if pref is not None:
        return bool(pref)
    return not gamehub_native_ok(entry, root)


def gamehub_launch(appid):
    """يشغّل اللعبة داخل GameHub مباشرة، بنفس طريقة الاختصارات في إصدار GameHub الحالي:
    الرابط يمر عبر macOS (LaunchServices) فيصل GameHub كرابط تشغيل. تمريره للبرنامج كوسيط يجعله يظنه
    ملفاً جديداً ويفتح نافذة «Add Game»."""
    import subprocess
    link = "gamehub://launch/steam/%s" % appid
    try:
        r = subprocess.run(["/usr/bin/open", link], capture_output=True, text=True, timeout=20)
        _diag("gamehub open %s -> %s %s" % (link, r.returncode, (r.stderr or r.stdout or "").strip()[:300]))
        if r.returncode == 0:
            return
    except Exception as ex:  # noqa
        _diag("gamehub open failed: %r" % ex)
    app = gamehub_app()
    try:  # بديل: نطلب من GameHub نفسه فتح الرابط
        r = subprocess.run(["/usr/bin/open", "-a", app or "GameHub", link], capture_output=True, text=True, timeout=20)
        _diag("gamehub open -a -> %s %s" % (r.returncode, (r.stderr or "").strip()[:300]))
        if r.returncode == 0:
            return
    except Exception as ex:  # noqa
        _diag("gamehub open -a failed: %r" % ex)
    subprocess.Popen(["/usr/bin/open", "-b", GAMEHUB_BUNDLE, "--args", link])


def gamehub_sync():
    """يضيف ألعاب GameHub المثبتة إلى المكتبة تلقائياً. يعيد أسماء الألعاب المضافة."""
    added = []
    have = {os.path.abspath(x.get("path", "")) for x in lib_load()}
    ignored = set(load_cfg().get("gh_ignore") or [])
    for g in _steam_games():
        if g.get("via") != "GameHub" or os.path.abspath(g["path"]) in ignored:
            continue
        p = os.path.abspath(g["path"])
        if p in have or any(h.startswith(p + os.sep) or p.startswith(h + os.sep) for h in have):
            continue
        try:
            info = detect_game(p)
        except Exception:  # noqa
            continue
        eng = info.get("engine")
        if not eng or eng == "custom":
            continue
        root = os.path.abspath(info.get("root") or p)
        if lib_add_discovered({"name": g.get("name") or game_name(root), "path": root, "engine": eng,
                               "label": info.get("label", ""), "source": "GameHub", "appid": g.get("appid")}):
            added.append(g.get("name") or game_name(root))
            have.add(root)
    return added


def _steam_games():
    out = []
    seen = set()
    groups = []
    for sr in steam_roots():
        libs = [sr]
        for vf in (os.path.join(sr, "steamapps", "libraryfolders.vdf"), os.path.join(sr, "config", "libraryfolders.vdf")):
            try:
                libs += [p.replace("\\\\", "\\") for p in _vdf_values(open(vf, encoding="utf-8", errors="replace").read(), "path")]
            except OSError:
                pass
        groups.append(("Steam", libs))
    groups.append(("GameHub", gamehub_libs()))
    for src, libs in groups:
        for lib in libs:
            sa = os.path.join(lib, "steamapps")
            try:
                mans = [n for n in os.listdir(sa) if n.startswith("appmanifest_") and n.endswith(".acf")]
            except OSError:
                continue
            for n in mans:
                try:
                    t = open(os.path.join(sa, n), encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                appid = (_vdf_values(t, "appid") or [""])[0]
                name = (_vdf_values(t, "name") or [""])[0]
                inst = (_vdf_values(t, "installdir") or [""])[0]
                if not inst or re.search(r"steamworks|redistributable|proton|steam linux runtime|sdk", name, re.I):
                    continue
                try:  # لعبة لم يكتمل تنزيلها بعد (4 = مثبتة بالكامل)
                    if not int((_vdf_values(t, "StateFlags") or ["4"])[0]) & 4:
                        continue
                except ValueError:
                    pass
                p = os.path.join(sa, "common", inst)
                if os.path.isdir(p) and os.path.abspath(p) not in seen:
                    seen.add(os.path.abspath(p))
                    g = {"path": p, "name": name or inst, "source": "Steam", "appid": appid}
                    if src != "Steam":
                        g["via"] = src
                    out.append(g)
    return out


def _itch_games():
    import gzip
    h = os.path.expanduser("~")
    bases = [os.path.join(h, "Library", "Application Support", "itch", "apps"), os.path.join(h, ".config", "itch", "apps"),
             os.path.join(os.environ.get("APPDATA", ""), "itch", "apps") if os.environ.get("APPDATA") else ""]
    out = []
    for b in bases:
        try:
            dirs = sorted(os.listdir(b))
        except OSError:
            continue
        for d in dirs:
            p = os.path.join(b, d)
            if not os.path.isdir(p):
                continue
            title = None
            try:
                with gzip.open(os.path.join(p, ".itch", "receipt.json.gz"), "rt", encoding="utf-8") as f:
                    title = (json.load(f).get("game") or {}).get("title")
            except Exception:  # noqa
                pass
            out.append({"path": p, "name": title, "source": "itch.io"})
    return out


def _json_install_paths(path, keys=("install_path", "installPath", "InstallLocation")):
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:  # noqa
        return []
    found = []

    def walk(x):
        if isinstance(x, dict):
            p = next((x.get(k) for k in keys if x.get(k)), None)
            if p:
                found.append((p, x.get("title") or x.get("DisplayName") or x.get("app_name")))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return found


def _other_games():
    import glob
    h = os.path.expanduser("~")
    out = []
    # Epic (ويندوز) + Heroic/Legendary (Epic وGOG على ماك ولينكس)
    mans = glob.glob(r"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests\*.item")
    for cfgdir in (os.path.join(h, ".config"), os.path.join(h, "Library", "Application Support")):
        mans += [os.path.join(cfgdir, "legendary", "installed.json"), os.path.join(cfgdir, "heroic", "gog_store", "installed.json"),
                 os.path.join(cfgdir, "heroic", "legendaryConfig", "legendary", "installed.json")]
    for m in mans:
        src = "Epic" if ("Epic" in m or "legendary" in m) else "GOG"
        for p, t in _json_install_paths(m):
            if os.path.isdir(p):
                out.append({"path": p, "name": t, "source": src})
    # مجلدات الألعاب المعتادة
    folders = [(os.path.join(h, "Games"), "مجلد الألعاب"), (os.path.join(h, "GOG Games"), "GOG"),
               (os.path.join(h, "GameHub"), "GameHub"), (os.path.join(h, "Games", "Heroic"), "Heroic"),
               (r"C:\GOG Games", "GOG"), (r"C:\Program Files (x86)\GOG Galaxy\Games", "GOG"), (r"C:\Games", "مجلد الألعاب")]
    for base, src in folders:
        try:
            for d in sorted(os.listdir(base)):
                p = os.path.join(base, d)
                if os.path.isdir(p) and not d.startswith("."):
                    out.append({"path": p, "name": None, "source": src})
        except OSError:
            pass
    if sys.platform == "darwin":  # ألعاب ماك الأصلية (Ren'Py/Unity) المثبتة كتطبيقات
        for base in ("/Applications", os.path.join(h, "Applications")):
            try:
                for d in sorted(os.listdir(base)):
                    if d.endswith(".app"):
                        out.append({"path": os.path.join(base, d), "name": d[:-4], "source": "تطبيقات الماك",
                                    "only": ("renpy", "unity", "rpgmaker", "tyrano")})
            except OSError:
                pass
    return out


def discover_games(progress=None):
    """يبحث عن الألعاب المثبتة القابلة للتعريب. يعيد قائمة مرتبة: name, path, source, engine, label, appid, in_lib."""
    cands = []
    for fn in (_steam_games, _itch_games, _other_games):
        try:
            cands += fn()
        except Exception:  # noqa
            pass
    have = {os.path.abspath(x.get("path", "")) for x in lib_load()}
    out, seen = [], set()
    for n, c in enumerate(cands):
        if progress:
            progress(n + 1, len(cands), c.get("name") or os.path.basename(c["path"]))
        tries = [c["path"]]
        try:  # لعبة itch أو مجلد عام قد تكون داخل مجلد فرعي (مثل «Game 1.0»)
            kids = [os.path.join(c["path"], d) for d in sorted(os.listdir(c["path"]))
                    if os.path.isdir(os.path.join(c["path"], d)) and not d.startswith((".", "_"))]
            if c.get("source") == "مجلد الألعاب":
                # مجلدات تصنيف يرتبها المستخدم (مثل Games/Adults/QSP/لعبة): نفحص مستويين
                tries += kids[:40]
                for k in kids[:40]:
                    try:
                        tries += [os.path.join(k, d) for d in sorted(os.listdir(k))
                                  if os.path.isdir(os.path.join(k, d)) and not d.startswith((".", "_"))][:40]
                    except OSError:
                        pass
            else:
                tries += kids[:6]
        except OSError:
            pass
        many = c.get("source") == "مجلد الألعاب"  # مجلد قد يضم عدة ألعاب مصنفة
        for p in tries:
            if many and any(p == r or p.startswith(r + os.sep) for r in seen):
                continue
            try:
                info = detect_game(p)
            except Exception:  # noqa
                continue
            eng = info.get("engine")
            if eng == "custom" or (c.get("only") and eng not in c["only"]):
                continue
            root = os.path.abspath(info.get("root") or p)
            if root in seen:
                if many:
                    continue
                break
            seen.add(root)
            appid, sname = steam_info(root)
            out.append({"name": (None if many else c.get("name")) or sname or game_name(root), "path": root,
                        "source": c.get("via") or c["source"], "engine": eng, "label": info.get("label", ""),
                        "appid": c.get("appid") or appid, "in_lib": root in have})
            if not many:
                break
    out.sort(key=lambda x: (x["in_lib"], x["source"], x["name"].lower()))
    return out


def lib_add_discovered(g):
    """يضيف لعبة مكتشفة إلى المكتبة دون تعديل أي ملف فيها."""
    items = lib_load()
    root = os.path.abspath(g["path"])
    if any(os.path.abspath(x.get("path", "")) == root for x in items):
        return False
    ent = {"name": g["name"], "path": root, "engine": g["engine"], "label": g["label"], "total": 0, "done": 0,
           "added": time.time(), "source": g.get("source")}
    if g.get("appid"):
        ent["appid"] = str(g["appid"])
    items.insert(0, ent)
    lib_save(items[:300])
    return True

def _exe_score(path, root):
    n = os.path.splitext(os.path.basename(path))[0].lower()
    folder = _norm_name(game_name(root))
    s = 0
    try:
        names = os.listdir(os.path.dirname(path))
    except OSError:
        names = []
    if any(x.lower() == n + "_data" for x in names):
        s += 20  # Unity
    if _norm_name(n) == folder:
        s += 10
    if n in ("game", "nw"):
        s += 6  # RPG Maker
    if n.endswith("-32") or n.endswith("32"):
        s -= 2
    try:
        s += min(os.path.getsize(path) / 50e6, 5)
    except OSError:
        pass
    return s


def find_launch(entry):
    """يحدد طريقة تشغيل اللعبة: dict(kind=steam|app|exe|sh|bin|wine, target=...) أو None."""
    import shutil
    root = os.path.abspath(entry.get("path", ""))
    custom = entry.get("exe")
    if custom and os.path.exists(custom):
        if custom.endswith(".app"):
            return {"kind": "app", "target": custom}
        if custom.lower().endswith(".exe") and os.name != "nt":
            return {"kind": "win", "target": custom}
        if custom.endswith(".sh"):
            return {"kind": "sh", "target": custom}
        return {"kind": "exe" if os.name == "nt" else "bin", "target": custom}
    gid = gamehub_appid(root, entry) if sys.platform == "darwin" else None
    if gid:  # لعبة مثبتة من GameHub
        if gamehub_prefers(entry, root):
            # تشغيلها كلعبة ويندوز عبر GameHub يجعله يطلب «Add Game» من جديد، فنشغلها برابطه
            return {"kind": "gamehub", "target": gid}
        entry = dict(entry, launch="direct")  # يشغّلها البرنامج بنفسه (لا عبر Steam ولا GameHub)
        if entry.get("runner") == "gamehub":  # اختيار قديم «لعبة ويندوز عبر GameHub»: نعود للتشغيل الأصلي
            entry["runner"], entry["native"] = None, None
    appid = entry.get("appid") or steam_info(root)[0]
    if appid and entry.get("launch") != "direct":
        return {"kind": "steam", "target": appid}
    if not os.path.isdir(root):
        return None
    names = os.listdir(root)
    if os.name != "nt" and entry.get("native") is not False:
        # ألعاب RPG Maker تعمل دائماً بمحرك NW.js الحديث، حتى لو جاءت بنسخة ماك أو لينكس:
        # المحركات القديمة المرفقة بها تعكس النص العربي ولا تعمل على الأنظمة الحديثة
        rd = rpgm_app_dir(root)
        if rd:
            return {"kind": "nwjs", "target": rd}
        if sys.platform == "darwin" and (entry.get("engine") == "rgss" or is_rgss_folder(root, names)):
            return {"kind": "mkxpz", "target": root, "ver": rgss_version(root)}
    if sys.platform == "darwin":
        apps = [root] if root.endswith(".app") else [os.path.join(root, n) for n in names if n.endswith(".app")]
        # اختار المستخدم تطبيق ويندوز لهذه اللعبة: نحترم اختياره بدل نسخة الماك
        if entry.get("runner") and any(n.lower().endswith(".exe") and not SKIP_EXE.search(n) for n in names):
            apps = []
        if apps:
            return {"kind": "app", "target": apps[0]}
    if os.name != "nt" and "run_bepinex.sh" in names:
        return {"kind": "sh", "target": os.path.join(root, "run_bepinex.sh")}
    exes = [os.path.join(root, n) for n in names if n.lower().endswith(".exe") and not SKIP_EXE.search(n)]
    if entry.get("engine") == "twine":
        h = [os.path.join(root, n) for n in names if n.lower().endswith((".html", ".htm"))]
        h = [x for x in h if is_twine_html(x)]
        if h:
            return {"kind": "open", "target": h[0]}
    if entry.get("engine") == "qsp":
        q = qsp_files(root)
        if sys.platform == "darwin" and q and entry.get("native") is not False:
            mf = qsp_main_file(q)
            sk = qnav_skin_html(mf)
            if sk:  # لعبة بواجهة Quest Navigator خاصة: نشغّلها بواجهتها الأصلية
                return {"kind": "qnav", "target": sk, "qsp": mf}
            return {"kind": "qspider", "target": mf}
        players = [p for p in exes if re.search(r"(qsp|quest|player|navigator|spider)", os.path.basename(p), re.I)]
        if os.name == "nt" and players:
            return {"kind": "exe", "target": players[0]}
        if q:
            return {"kind": "open", "target": q[0]}
    if os.name == "nt":
        if exes:
            return {"kind": "exe", "target": max(exes, key=lambda p: _exe_score(p, root))}
        return None
    native = []
    mac_ok = True
    if sys.platform == "darwin":
        # ملفات .sh في نسخ الويندوز/لينكس من ألعاب Ren'Py لا تعمل على الماك إلا إن وُجدت مكتبات ماك
        try:
            libs = os.listdir(os.path.join(root, "lib"))
        except OSError:
            libs = []
        mac_ok = any("mac" in l or "darwin" in l for l in libs)
    for n in names:
        p = os.path.join(root, n)
        if not os.path.isfile(p) or SKIP_EXE.search(n):
            continue
        if sys.platform == "darwin":
            if n.endswith(".sh") and mac_ok:
                native.append(p)
            continue
        if n.endswith((".x86_64", ".x86", ".sh")) or (n in ("Game", "nw") and os.access(p, os.X_OK)):
            native.append(p)
    if native:
        best = max(native, key=lambda p: _exe_score(p, root) + (3 if p.endswith(".sh") else 0))
        return {"kind": "sh" if best.endswith(".sh") else "bin", "target": best}
    # التشغيل الأصلي مقدَّم حتى لو اختير تطبيق ويندوز سابقاً؛ يُلغى فقط إن أوقفه المستخدم لهذه اللعبة
    if exes and entry.get("native") is not False:
        rp = renpy_native_plan(root)
        if rp:
            return {"kind": "renpy_sdk", "target": rp[0], "ver": rp[1],
                    "exe": max(exes, key=lambda p: _exe_score(p, root))}
    if exes:
        return {"kind": "win", "target": max(exes, key=lambda p: _exe_score(p, root))}
    return None


# ---------------- تشغيل ألعاب ويندوز على ماك/لينكس (GameHub / CrossOver / Wine / تطبيق آخر) ----------------
WIN_RUNNERS = [("", "لم يُحدد — اسألني عند التشغيل"), ("gamehub", "GameHub"), ("crossover", "CrossOver"),
               ("wine", "Wine"), ("custom", "تطبيق آخر (Whisky / Sikarugir / ...)")]
# على الماك: Wine العادي لا يعمل جيداً مع الألعاب (ولا نستخدمه)، فنخفيه — GameHub والتشغيل الأصلي يغنيان عنه
WINE_HIDDEN = sys.platform == "darwin"
if WINE_HIDDEN:
    WIN_RUNNERS = [x for x in WIN_RUNNERS if x[0] != "wine"]
NEED_RUNNER = "NEED_RUNNER"
CX_BOTTLE = "GameArabizer"


def _find_app(keys):
    for base in ("/Applications", os.path.expanduser("~/Applications")):
        try:
            for n in sorted(os.listdir(base)):
                if n.endswith(".app") and any(k.lower() in n.lower() for k in keys):
                    return os.path.join(base, n)
        except OSError:
            pass
    return None


def detect_runners():
    """يكتشف برامج تشغيل ألعاب ويندوز المثبتة على الجهاز."""
    import shutil
    r = {}
    if os.name == "nt":
        return r
    if sys.platform == "darwin":
        gh = _find_app(["GameHub"])
        if gh:
            r["gamehub"] = gh
        for base in ("/Applications", os.path.expanduser("~/Applications")):
            cx = os.path.join(base, "CrossOver.app", "Contents", "SharedSupport", "CrossOver", "bin", "wine")
            if os.path.isfile(cx):
                r["crossover"] = cx
                break
    else:
        for cx in (os.path.expanduser("~/cxoffice/bin/wine"), "/opt/cxoffice/bin/wine"):
            if os.path.isfile(cx):
                r["crossover"] = cx
                break
    w, _app = (None, None) if WINE_HIDDEN else find_wine()
    if w:
        r["wine"] = w
    return r


def pick_runner(pref="", custom_app=None):
    """يعيد التطبيق الذي اختاره المستخدم فقط — لا اختيار تلقائي."""
    if pref == "custom":
        return ("custom", custom_app) if custom_app and os.path.exists(custom_app) else (None, None)
    found = detect_runners()
    if pref in found:
        return pref, found[pref]
    return None, None


def _crossover_bottle(cx_wine):
    """يجهّز قنينة CrossOver خاصة بالبرنامج (مرة واحدة)."""
    import subprocess
    dirs = [os.path.expanduser("~/Library/Application Support/CrossOver/Bottles"), os.path.expanduser("~/.cxoffice")]
    if any(os.path.isdir(os.path.join(d, CX_BOTTLE)) for d in dirs):
        return CX_BOTTLE
    cxb = os.path.join(os.path.dirname(cx_wine), "cxbottle")
    if os.path.isfile(cxb):
        for tmpl in ("win10_64", "win10", "win7_64"):
            try:
                r = subprocess.run([cxb, "--create", "--bottle", CX_BOTTLE, "--template", tmpl],
                                   capture_output=True, timeout=300)
                if r.returncode == 0:
                    return CX_BOTTLE
            except Exception:  # noqa
                break
    return None  # نستخدم القنينة الافتراضية


# ---------------- Wine: اكتشاف وتثبيت وإصلاح (ماك ولينكس) ----------------
WINE_TAG = "11.18"
WINE_URL = "https://github.com/Gcenx/macOS_Wine_builds/releases/download/%s/wine-staging-%s-osx64.tar.xz" % (WINE_TAG, WINE_TAG)
GST_PKG_URL = "https://gstreamer.freedesktop.org/data/pkg/osx/1.28.5/gstreamer-1.0-1.28.5-universal.pkg"


def wine_prefix():
    return os.path.join(CACHE_DIR, "wineprefix")


def find_wine():
    """يعيد (مسار wine، مسار تطبيق .app أو None)."""
    import shutil
    if sys.platform == "darwin":
        for base in ("/Applications", os.path.expanduser("~/Applications")):
            try:
                apps = sorted(n for n in os.listdir(base) if n.lower().startswith("wine") and n.endswith(".app"))
            except OSError:
                apps = []
            # نفضّل Staging ثم Stable ثم Devel
            apps.sort(key=lambda n: (0 if "staging" in n.lower() else 1 if "stable" in n.lower() else 2))
            for n in apps:
                for b in ("wine", "wine64"):
                    w = os.path.join(base, n, "Contents", "Resources", "wine", "bin", b)
                    if os.path.isfile(w):
                        return w, os.path.join(base, n)
    for w in (shutil.which("wine"), shutil.which("wine64"), "/opt/homebrew/bin/wine", "/usr/local/bin/wine"):
        if w and os.path.isfile(w):
            return w, None
    return None, None


def _run(cmd, timeout=60, env=None):
    import subprocess
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env, creationflags=_NOWIN)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return -9, "timeout"
    except OSError as e:
        return -1, "%s" % e


def _admin_sh(cmd):
    """ينفّذ أمراً بصلاحيات المدير على ماك (يظهر طلب كلمة المرور من النظام)."""
    esc = cmd.replace("\\", "\\\\").replace('"', '\\"')
    return _run(["/usr/bin/osascript", "-e", 'do shell script "%s" with administrator privileges' % esc], timeout=1800)


def _wine_env():
    env = os.environ.copy()
    env["WINEPREFIX"] = wine_prefix()
    env.setdefault("WINEDEBUG", "-all")
    return env


def wine_doctor(step=print, log=print, install_wine=True, install_gst=False, progress=None):
    """يفحص Wine ويصلحه خطوة بخطوة. يعيد قائمة (الخطوة، ناجح؟، التفاصيل)."""
    import platform
    rep = []
    mac = sys.platform == "darwin"

    def add(name, ok, detail=""):
        rep.append((name, ok, detail))
        step("%s %s%s" % ("✔" if ok else "✘", name, (" — " + detail) if detail else ""))
        log("[%s] %s: %s" % ("OK" if ok else "FAIL", name, detail))
    # 1) Rosetta 2
    if mac and platform.machine() == "arm64":
        ok = _run(["/usr/bin/arch", "-x86_64", "/usr/bin/true"], 20)[0] == 0
        if not ok:
            step("⏳ تثبيت Rosetta 2 (سيطلب النظام كلمة المرور)...")
            _admin_sh("/usr/sbin/softwareupdate --install-rosetta --agree-to-license")
            ok = _run(["/usr/bin/arch", "-x86_64", "/usr/bin/true"], 20)[0] == 0
        add("Rosetta 2", ok, "مثبت" if ok else "تعذر التثبيت — ثبّته من: softwareupdate --install-rosetta")
        if not ok:
            return rep
    # 2) Wine موجود؟
    wine, app = find_wine()
    if not wine and mac and install_wine:
        step("⏳ تحميل Wine Staging %s (حوالي 200 ميغابايت)..." % WINE_TAG)
        import tarfile
        arc = download(WINE_URL, os.path.join(CACHE_DIR, "downloads", os.path.basename(WINE_URL)), progress)
        dest = os.path.expanduser("~/Applications")
        os.makedirs(dest, exist_ok=True)
        step("⏳ فك الضغط إلى %s ..." % dest)
        with tarfile.open(arc) as t:
            t.extractall(dest)
        try:
            os.remove(arc)
        except OSError:
            pass
        wine, app = find_wine()
    if not wine:
        add("Wine", False, "غير مثبت" + ("" if mac else " — ثبّته من مدير الحزم في توزيعتك (مثلاً: sudo apt install wine)"))
        return rep
    add("Wine", True, (os.path.basename(app) if app else wine))
    # 3) حجر macOS (quarantine)
    if mac and app:
        q = _run(["/usr/bin/xattr", "-p", "com.apple.quarantine", app], 10)[0] == 0
        if q:
            step("⏳ إزالة حظر macOS عن Wine...")
            rc, _ = _run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", app], 120)
            if rc != 0 or _run(["/usr/bin/xattr", "-p", "com.apple.quarantine", app], 10)[0] == 0:
                _admin_sh("/usr/bin/xattr -dr com.apple.quarantine '%s'" % app.replace("'", "'\\''"))
            q = _run(["/usr/bin/xattr", "-p", "com.apple.quarantine", app], 10)[0] == 0
        add("حظر macOS (Gatekeeper)", not q, "أزيل" if not q else "تعذرت الإزالة")
    # 4) هل يعمل Wine؟
    rc, out = _run([wine, "--version"], 60)
    ok = rc == 0 and "wine" in out.lower()
    hint = ""
    if not ok:
        low = out.lower()
        hint = ("يحتاج Rosetta 2" if "bad cpu" in low or "errno 86" in low else
                "محظور من macOS — افتح إعدادات النظام ← الخصوصية والأمان ← «فتح على أي حال»" if "killed" in low or rc == -9 else out.strip()[-200:])
    add("تشغيل Wine", ok, out.strip().splitlines()[0] if ok and out.strip() else hint)
    if not ok:
        return rep
    # 5) GStreamer (ماك)
    if mac:
        has = os.path.isdir("/Library/Frameworks/GStreamer.framework")
        if not has and install_gst:
            step("⏳ تحميل GStreamer (للفيديو والصوت في الألعاب)...")
            pkg = download(GST_PKG_URL, os.path.join(CACHE_DIR, "downloads", os.path.basename(GST_PKG_URL)), progress)
            step("⏳ تثبيت GStreamer (سيطلب النظام كلمة المرور)...")
            _admin_sh("/usr/sbin/installer -pkg '%s' -target /" % pkg)
            has = os.path.isdir("/Library/Frameworks/GStreamer.framework")
        add("GStreamer", has, "مثبت" if has else "غير مثبت (بعض الألعاب لن تعرض الفيديو أو تتعطل)")
    # 6) تجهيز بيئة الألعاب
    step("⏳ تجهيز بيئة Wine للألعاب (أول مرة قد تأخذ دقيقة أو دقيقتين)...")
    env = _wine_env()
    os.makedirs(os.path.dirname(wine_prefix()), exist_ok=True)
    rc, out = _run([wine, "wineboot", "--init"], 600, env)
    ready = os.path.exists(os.path.join(wine_prefix(), "system.reg"))
    add("بيئة الألعاب", ready, wine_prefix() if ready else out.strip()[-200:])
    if not ready:
        return rep
    # 7) اختبار فعلي
    rc, out = _run([wine, "cmd", "/c", "echo", "ARABIZER_OK"], 180, env)
    add("اختبار تشغيل برنامج ويندوز", "ARABIZER_OK" in out, "" if "ARABIZER_OK" in out else out.strip()[-200:])
    return rep


def wine_needs_gst():
    return sys.platform == "darwin" and not os.path.isdir("/Library/Frameworks/GStreamer.framework")


def run_windows_exe(exe, kind, tool, root=None):
    """يشغّل ملف exe عبر أداة التوافق. يعيد Popen (أو None إن تعذّر تتبّع العملية)."""
    import subprocess
    env = os.environ.copy()
    overrides = []
    if root and os.path.exists(os.path.join(root, "winhttp.dll")):
        overrides.append("winhttp=n,b")  # ليعمل BepInEx / XUnity (تعريب Unity)
    if overrides:
        env["WINEDLLOVERRIDES"] = ";".join(overrides + ([env["WINEDLLOVERRIDES"]] if env.get("WINEDLLOVERRIDES") else []))
    cwd = os.path.dirname(exe)
    if kind in ("gamehub", "custom"):
        cmd = ["open", "-a", tool]
        if env.get("WINEDLLOVERRIDES"):
            cmd += ["--env", "WINEDLLOVERRIDES=" + env["WINEDLLOVERRIDES"]]
        subprocess.Popen(cmd + [exe])
        return None
    if kind in ("wine", "crossover"):
        logp = os.path.join(CACHE_DIR, "logs", "wine_%s.log" % re.sub(r"\W+", "_", os.path.basename(root or cwd))[:60])
        os.makedirs(os.path.dirname(logp), exist_ok=True)
        lf = open(logp, "w", encoding="utf-8", errors="replace")
        lf.write("$ %s %s\n" % (tool, exe))
        lf.flush()
        if kind == "wine":
            env.setdefault("WINEPREFIX", wine_prefix())
            wine_kill_stale(tool)
            env.setdefault("WINEDEBUG", "err+all,fixme-all")
            p = subprocess.Popen([tool, exe], cwd=cwd, env=env, stdout=lf, stderr=subprocess.STDOUT)
        else:
            b = _crossover_bottle(tool)
            p = subprocess.Popen([tool] + (["--bottle", b] if b else []) + ["--cx-app", exe], cwd=cwd, env=env,
                                 stdout=lf, stderr=subprocess.STDOUT)
        p.arabizer_log = logp
        return p
    raise RuntimeError("أداة غير معروفة")


# ---------------- تشغيل ألعاب RPG Maker MV/MZ أصلياً عبر NW.js (بدون Wine) ----------------
NWJS_VER = "0.120.0"
NWJS_FALLBACK = "0.119.2"


def _nw_arch():
    import platform
    m = platform.machine().lower()
    if sys.platform == "darwin":
        try:  # حتى لو كان Python يعمل تحت Rosetta نختار نسخة المعالج الحقيقي
            import subprocess
            if subprocess.run(["sysctl", "-n", "hw.optional.arm64"], capture_output=True,
                              timeout=5).stdout.strip() == b"1":
                return "osx-arm64"
        except Exception:  # noqa
            pass
        return "osx-arm64" if m in ("arm64", "aarch64") else "osx-x64"
    return "linux-arm64" if m in ("arm64", "aarch64") else "linux-x64"


def nwjs_url(ver=NWJS_VER):
    a = _nw_arch()
    ext = "zip" if a.startswith("osx") else "tar.gz"
    return "https://dl.nwjs.io/v%s/nwjs-v%s-%s.%s" % (ver, ver, a, ext)


def _nwjs_home():
    return os.path.join(CACHE_DIR, "nwjs")


def find_nwjs():
    """مسار ملف تشغيل NW.js المحمّل، أو None."""
    base = _nwjs_home()
    if not os.path.isdir(base):
        return None
    for d in sorted(os.listdir(base), reverse=True):
        for sub, _dirs, files in os.walk(os.path.join(base, d)):
            if sys.platform == "darwin":
                if sub.endswith(os.path.join("nwjs.app", "Contents", "MacOS")) and "nwjs" in files:
                    return os.path.join(sub, "nwjs")
            elif "nw" in files and os.access(os.path.join(sub, "nw"), os.X_OK):
                return os.path.join(sub, "nw")
            if sub.count(os.sep) - base.count(os.sep) > 5:
                break
    return None


def install_nwjs(progress=None, step=print):
    """يحمّل NW.js الرسمي (مرة واحدة، حوالي 100 ميغابايت)."""
    import subprocess
    import tarfile
    err = None
    vers = []
    try:  # أحدث نسخة مستقرة رسمية، ثم النسخ المجرَّبة
        req = urllib.request.Request("https://nwjs.io/versions.json", headers={"User-Agent": "GameArabizer/" + VERSION})
        st = str(json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8")).get("stable", "")).lstrip("v")
        if re.match(r"^\d+\.\d+\.\d+$", st):
            vers.append(st)
    except Exception:  # noqa
        pass
    vers += [v for v in (NWJS_VER, NWJS_FALLBACK) if v not in vers]
    for ver in vers:
        url = nwjs_url(ver)
        try:
            step("⏳ تحميل مشغّل ألعاب RPG Maker (NW.js %s)..." % ver)
            arc = download(url, os.path.join(CACHE_DIR, "downloads", os.path.basename(url)), progress)
            dest = os.path.join(_nwjs_home(), "%s-%s" % (ver, _nw_arch()))
            tmp = dest + ".tmp"
            if os.path.isdir(tmp):
                import shutil
                shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp, exist_ok=True)
            step("⏳ فك الضغط...")
            if arc.endswith(".zip"):
                # ditto يحفظ الروابط الرمزية داخل nwjs.app (zipfile في Python يكسرها)
                r = subprocess.run(["/usr/bin/ditto", "-x", "-k", arc, tmp], capture_output=True, timeout=600)
                if r.returncode != 0:
                    raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
                subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", tmp], capture_output=True, timeout=120)
            else:
                with tarfile.open(arc) as t:
                    try:
                        t.extractall(tmp, filter="tar")
                    except TypeError:
                        t.extractall(tmp)
            if os.path.isdir(dest):
                import shutil
                shutil.rmtree(dest, ignore_errors=True)
            os.replace(tmp, dest)
            b = find_nwjs()
            if b:
                try:
                    os.chmod(b, os.stat(b).st_mode | 0o111)
                except OSError:
                    pass
                return b
            err = "لم أجد ملف التشغيل بعد فك الضغط"
        except Exception as e:  # noqa
            err = str(e)
    raise RuntimeError("تعذر تحميل NW.js: %s" % err)


def rpgm_app_dir(root):
    """يعيد مجلد لعبة RPG Maker MV/MZ القابل للتشغيل بـ NW.js (فيه package.json)، أو None."""
    if not root or not os.path.isdir(root):
        return None
    # نسخ ماك من ألعاب RPG Maker: ملفات اللعبة داخل Game.app/Contents/Resources/app.nw
    cands = [root, os.path.join(root, "Contents", "Resources", "app.nw")]
    try:
        cands += [os.path.join(root, n, "Contents", "Resources", "app.nw") for n in sorted(os.listdir(root)) if n.endswith(".app")]
    except OSError:
        pass
    for c in cands:
        if c != root and _rpgm_dir_ok(c):
            return c
    return root if _rpgm_dir_ok(root) else None


def _rpgm_dir_ok(root):
    if not os.path.isfile(os.path.join(root, "package.json")):
        return False
    for web in ("www", ""):
        w = os.path.join(root, web) if web else root
        if os.path.isfile(os.path.join(w, "index.html")) and (
                os.path.isdir(os.path.join(w, "tyrano")) or os.path.isfile(os.path.join(w, "js", "rpg_core.js")) or os.path.isfile(os.path.join(w, "js", "rmmz_core.js"))
                or os.path.isfile(os.path.join(w, "js", "rpg_managers.js")) or os.path.isfile(os.path.join(w, "js", "rmmz_managers.js"))):
            return True
    return False


def _nwjs_fix_manifest(root):
    """NW.js الحديث يرفض package.json بدون اسم (كثير من ألعاب MZ تتركه فارغاً). نصلحه مع نسخة احتياطية."""
    pj = os.path.join(root, "package.json")
    try:
        raw = open(pj, "rb").read()
        data = json.loads(raw.decode("utf-8-sig"))
    except Exception:  # noqa
        return
    if not isinstance(data, dict):
        return
    changed = False
    if not str(data.get("name") or "").strip():
        data["name"] = "arabizer-" + re.sub(r"[^a-z0-9]+", "-", os.path.basename(root.rstrip("/")).lower()).strip("-")[:40] or "game"
        changed = True
    if not data.get("main"):
        data["main"] = "www/index.html" if os.path.isfile(os.path.join(root, "www", "index.html")) else "index.html"
        changed = True
    # إعدادات قديمة في بعض الألعاب لا يدعمها المحرك الحديث وتسبب شاشة سوداء
    ca = data.get("chromium-args")
    if isinstance(ca, str) and ca.strip():
        kept = [f for f in ca.split() if f.split("=")[0] not in NWJS_BAD_FLAGS]
        if len(kept) != len(ca.split()):
            data["chromium-args"] = " ".join(kept)
            changed = True
    if changed:
        bak = pj + ".arabizer_orig"
        try:
            if not os.path.exists(bak):
                open(bak, "wb").write(raw)
            tmp = pj + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, pj)
        except OSError:
            pass


RPGM_COMPAT_JS = r"""// أضافه معرّب الألعاب: توافق التشغيل المباشر بدون Wine.
// إضافات Steam (Greenworks) تحتاج ملفات خاصة بمحرك اللعبة القديم؛ عند تعذر تحميلها
// نعطي اللعبة بديلاً صامتاً فتكمل كأن Steam غير مشغّل، بدل أن تتوقف بخطأ.
(function () {
    if (typeof window === "undefined" || typeof window.require !== "function" || window.__arabizerCompat) return;
    window.__arabizerCompat = true;
    var realRequire = window.require;
    var stub = new Proxy(function () {}, {
        get: function (t, k) {
            if (k === "then" || typeof k === "symbol") return undefined;
            if (/^(init|initAPI|isSteamRunning|isCloudEnabled|isCloudEnabledForUser|activateAchievement)$/.test(k)) {
                return function () { return false; };
            }
            if (k === "getSteamId") return function () { return { screenName: "", accountId: 0, staticAccountId: "0" }; };
            return stub;
        },
        set: function () { return true; },
        apply: function () { return undefined; }
    });
    var wrapped = function (name) {
        try {
            return realRequire.apply(this, arguments);
        } catch (e) {
            if (/greenworks|steamworks|steam_api/i.test(String(name))) {
                console.log("[Arabizer] Steam API unavailable, using a silent stand-in: " + name);
                return stub;
            }
            throw e;
        }
    };
    for (var k in realRequire) { try { wrapped[k] = realRequire[k]; } catch (e2) {} }
    window.require = wrapped;
})();
"""


def install_rpgm_compat(js_dir):
    """يضيف إضافة التوافق أول قائمة إضافات RPG Maker (MV وMZ) مع نسخة من الأصل بجانبها."""
    pj = os.path.join(js_dir, "plugins.js")
    if not os.path.isfile(pj):
        return False
    try:
        plug = os.path.join(js_dir, "plugins", "Arabizer_Compat.js")
        os.makedirs(os.path.dirname(plug), exist_ok=True)
        if not os.path.isfile(plug) or open(plug, encoding="utf-8").read() != RPGM_COMPAT_JS:
            with open(plug, "w", encoding="utf-8") as f:
                f.write(RPGM_COMPAT_JS)
        t = open(pj, encoding="utf-8", errors="replace").read()
        if "Arabizer_Compat" in t:
            return True
        m = re.search(r"\$plugins\s*=\s*\[", t)
        if not m:
            return False
        bak = pj + ".arabizer_orig"
        if not os.path.exists(bak):
            with open(bak, "w", encoding="utf-8") as f:
                f.write(t)
        t = t[:m.end()] + '\n{"name":"Arabizer_Compat","status":true,"description":"Arabizer","parameters":{}},' + t[m.end():]
        with open(pj, "w", encoding="utf-8") as f:
            f.write(t)
        return True
    except OSError:
        return False


NWJS_BAD_FLAGS = ("--single-process", "--in-process-gpu", "--disable-gpu-compositing", "--use-gl")


def run_nwjs(root, nw):
    import subprocess
    import hashlib
    _nwjs_fix_manifest(root)
    for jd in (os.path.join(root, "www", "js"), os.path.join(root, "js")):
        if install_rpgm_compat(jd):
            break
    prof = os.path.join(CACHE_DIR, "nwjs_profiles", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12])
    os.makedirs(prof, exist_ok=True)
    nm = os.path.basename(root.rstrip("/"))
    if nm == "app.nw":  # داخل تطبيق ماك: نسمّي السجل باسم اللعبة
        nm = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(root.rstrip("/")))))) or nm
    logp = os.path.join(CACHE_DIR, "logs", "nwjs_%s.log" % re.sub(r"\W+", "_", nm)[:60])
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    qnav_harvest_livetr(logp)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    lf.write("# qsp %s\n" % os.path.abspath(qsp_path))
    cmd = [nw, "--user-data-dir=" + prof, "--autoplay-policy=no-user-gesture-required",
           "--enable-logging=stderr", root]  # أخطاء JavaScript في اللعبة تظهر في السجل والتقرير
    lf.write("$ %s\n" % " ".join(cmd))
    lf.flush()
    p = subprocess.Popen(cmd, cwd=root, stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p


# ---------------- mkxp-z: تشغيل RPG Maker XP / VX / VX Ace أصلياً على ماك (بدون Wine) ----------------
MKXPZ_BASE = "https://github.com/m5kro/mkxp-z/releases/download/launcher/"
RTP_NAMES = {1: "Standard", 2: "RPGVX", 3: "RPGVXace"}


# ---------------- QSP: البحث عن ملف اللعبة وتشغيلها بـ qSpider ----------------
QSPIDER_DMG = "https://github.com/QSPFoundation/qspider/releases/download/v1.3.1/qSpider_1.3.1_universal.dmg"


def _qspider_dmg_url():
    """رابط أحدث إصدار ماك من qSpider (من GitHub)، وإلا الإصدار المعروف."""
    try:
        rel = _http("https://api.github.com/repos/QSPFoundation/qspider/releases/latest", timeout=20)
        for a in rel.get("assets") or []:
            if a.get("name", "").endswith("universal.dmg"):
                return a["browser_download_url"]
    except Exception:  # noqa
        pass
    return QSPIDER_DMG
_QSP_SKIP = {"pic", "pics", "img", "images", "mp3", "music", "sound", "sounds", "video", "videos", "css", "js",
             "fonts", "skins", BACKUP_DIR, "__MACOSX"}


def qsp_files(root, depth=3):
    """ملفات ‎.qsp/.gam‎ حتى عمق 3 (مع تخطي مجلدات الصور والأصوات الكبيرة)."""
    out = []
    root = os.path.abspath(root)
    base = root.rstrip(os.sep).count(os.sep)
    for dp, dns, fns in os.walk(root):
        out += [os.path.join(dp, n) for n in fns if n.lower().endswith((".qsp", ".gam"))
                and not n.lower().endswith((".bak.qsp",))]
        if dp.count(os.sep) - base >= depth:
            dns[:] = []
        else:
            dns[:] = [d for d in dns if d.lower() not in _QSP_SKIP and not d.startswith(".")]
    return sorted(out)


def qsp_main_file(files):
    """الملف الرئيسي: start.qsp إن وجد، وإلا الأكبر حجماً."""
    if not files:
        return None
    for f in files:
        if os.path.basename(f).lower() in ("start.qsp", "game.qsp", "main.qsp"):
            return f
    return max(files, key=lambda x: os.path.getsize(x) if os.path.exists(x) else 0)


def qspider_home():
    return os.path.join(CACHE_DIR, "qspider")


def find_qspider():
    mac = os.path.join(qspider_home(), "qSpider.app", "Contents", "MacOS")
    try:
        for n in os.listdir(mac):
            if os.access(os.path.join(mac, n), os.X_OK):
                return os.path.join(mac, n)
    except OSError:
        pass
    return None


def install_qspider(progress=None, step=print):
    """يحمّل qSpider (المشغّل الرسمي الحديث لألعاب QSP، نسخة ماك أصلية) مرة واحدة."""
    import shutil
    import subprocess
    import tempfile
    home = qspider_home()
    step("⏳ تحميل مشغّل qSpider (مرة واحدة لكل ألعاب QSP)...")
    try:
        dmg = download(_qspider_dmg_url(), os.path.join(CACHE_DIR, "downloads", "qSpider.dmg"), progress)
    except Exception:  # noqa
        dmg = download(QSPIDER_DMG, os.path.join(CACHE_DIR, "downloads", "qSpider.dmg"), progress)
    step("⏳ تثبيت المشغّل...")
    mnt = tempfile.mkdtemp(prefix="qspider_")
    r = subprocess.run(["/usr/bin/hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mnt, dmg],
                       capture_output=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError("تعذر فتح ملف qSpider: " + r.stderr.decode("utf-8", "replace")[-200:])
    try:
        app = next((os.path.join(mnt, n) for n in os.listdir(mnt) if n.endswith(".app")), None)
        if not app:
            raise RuntimeError("لم أجد التطبيق داخل ملف qSpider")
        os.makedirs(home, exist_ok=True)
        dst = os.path.join(home, "qSpider.app")
        shutil.rmtree(dst, ignore_errors=True)
        subprocess.run(["/usr/bin/ditto", app, dst], check=True, timeout=600)
    finally:
        subprocess.run(["/usr/bin/hdiutil", "detach", "-force", mnt], capture_output=True, timeout=120)
    subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", os.path.join(home, "qSpider.app")],
                   capture_output=True, timeout=120)
    try:
        os.remove(dmg)
    except OSError:
        pass
    exe = find_qspider()
    if not exe:
        raise RuntimeError("لم أجد qSpider بعد التثبيت")
    return exe


def qsp_write_cfg(qsp_path, title=None):
    """يكتب game.cfg بجانب ملف اللعبة (إن لم يكن موجوداً) ليعرف qSpider طريقة عرضها:
    وضع aero لألعاب Quest Navigator (فيها config.xml)، مع أنماطها وورقة اتجاه للعربية."""
    d = os.path.dirname(os.path.abspath(qsp_path))
    cfg = os.path.join(d, "game.cfg")
    if os.path.exists(cfg) and "arabizer" not in open(cfg, encoding="utf-8", errors="ignore").read():
        return cfg  # للعبة إعدادها الخاص
    aero = os.path.isfile(os.path.join(d, "config.xml"))
    styles = []
    for rel in ("skins", "css"):
        sd = os.path.join(d, rel)
        for dp, _dns, fns in os.walk(sd):
            for n in sorted(fns):
                if n.lower().endswith(".css"):
                    styles.append(os.path.relpath(os.path.join(dp, n), d).replace(os.sep, "/"))
    if os.path.isfile(os.path.join(d, "arabizer_rtl.css")):
        styles.append("arabizer_rtl.css")
    gr = d
    for skip in ("standalone_content", "assets"):
        if os.path.basename(gr).lower() == skip:
            gr = os.path.dirname(gr)
    t = (title or (lib_get(gr) or {}).get("name") or game_name(gr)).replace('"', "'")
    lines = ["# arabizer: أنشأه معرّب الألعاب لتشغيل اللعبة في qSpider", "[[game]]",
             'id = "arabizer-%s"' % _hash12(qsp_path), 'title = "%s"' % t,
             'file = "%s"' % os.path.basename(qsp_path)]
    if aero:
        lines.append('mode = "aero"')
    if styles:
        lines += ["", "[game.resources]", "styles = [" + ", ".join('"%s"' % x for x in styles) + "]"]
    try:
        with open(cfg, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except OSError:
        pass
    return cfg


def run_qspider(qsp_path, exe):
    import subprocess
    qsp_write_cfg(qsp_path)
    logp = os.path.join(CACHE_DIR, "logs", "qspider.log")
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    return subprocess.Popen([exe, qsp_path], cwd=os.path.dirname(qsp_path),
                            stdout=open(logp, "w"), stderr=subprocess.STDOUT)


# ---------------- Quest Navigator: تشغيل ألعاب QSP ذات الواجهة الخاصة أصلياً (NW.js + محرك QSP الرسمي) ----------------
QNAV_ENGINE_VER = "1.0.5"  # محرك بقواعد QSP 5.7 (الصح = -1) التي صُنعت عليها ألعاب Quest Navigator
QNAV_HOST_JS = r'''
/* معرّب الألعاب: مشغّل Quest Navigator الأصلي على الماك.
 * يحل محل مكتبة Awesomium في المشغّل الأصلي (QspLibAwesomium) ويربط واجهة اللعبة (skin)
 * بمحرك QSP الرسمي (@qsp/wasm-engine). */
(function () {
  'use strict';
  var CFG = window.ARABIZER_QNAV || {};

  var api = null;
  var skin = {
    hideScrollAny: 0, hideScrollArrows: 0, hideScrollMain: 0, hideScrollActs: 0, hideScrollVars: 0,
    hideScrollObjs: 0, useHtml: 0, noSave: 0, disableScroll: 0, viewAlwaysShow: 0, isStandalone: 1,
    showActs: 1, showVars: 1, showObjs: 1, showInput: 1,
    msgTextFormat: '%TEXT%', inputTextFormat: '%TEXT%', mainDescTextFormat: '%TEXT%', varsDescTextFormat: '%TEXT%'
  };
  var state = { main: '', vars: '', acts: [], objs: [], dirty: {}, scheduled: false, started: false };
  var pend = { msg: null, menu: null, input: null, save: null };
  var timerId = null, timerMs = 500, muted = false, sounds = {};

  function log() {
    try { console.log.apply(console, ['[qnav]'].concat([].slice.call(arguments).map(function (a) {
      if (a && typeof a === 'object') { try { return a instanceof Error ? (a.message || String(a)) : JSON.stringify(a).slice(0, 400); } catch (e) { return String(a); } }
      return a;
    }))); } catch (e) { /* */ }
  }
  // رسائل المحرك كانت تظهر في السجل «[object Object]»: نكتبها بنصها حتى نعرف الخطأ من تقرير المشكلة
  (function () {
    var orig = console.log;
    console.log = function () {
      var args = [].slice.call(arguments).map(function (a) {
        if (a && typeof a === 'object' && !(a instanceof Element)) { try { return JSON.stringify(a).slice(0, 300); } catch (e) { return String(a); } }
        return a;
      });
      return orig.apply(console, args);
    };
  })();
  function toast(t) {
    try {
      var d = document.createElement('div');
      d.textContent = t;
      d.setAttribute('dir', 'rtl');
      d.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:2147483647;' +
        'background:rgba(20,22,28,.92);color:#fff;padding:10px 18px;border-radius:12px;font:15px sans-serif;' +
        'box-shadow:0 6px 24px rgba(0,0,0,.4)';
      document.body.appendChild(d);
      setTimeout(function () { d.remove(); }, 3500);
    } catch (e) { /* */ }
  }

  // ---------- قراءة متغيرات إعداد الواجهة من اللعبة ----------
  function readVar(name) {
    var tries = [name];
    if (name.charAt(0) === '$') tries.push(name.substr(1)); else tries.push('$' + name);
    for (var i = 0; i < tries.length; i++) {
      try {
        var v = api.readVariable(tries[i]);
        if (v !== undefined && v !== null && v !== '') return v;
      } catch (e) { /* */ }
    }
    return null;
  }
  function num(name) { var v = readVar(name); return (typeof v === 'number') ? v : (parseInt(v, 10) || 0); }
  function str(name, def) { var v = readVar('$' + name); return (typeof v === 'string' && v.length) ? v : def; }

  function refreshSkin() {
    skin.hideScrollAny = num('HIDE_ALL_SCROLL');
    skin.hideScrollArrows = num('HIDE_SCROLL_ARROWS');
    skin.hideScrollMain = num('HIDE_MAIN_SCROLL');
    skin.hideScrollActs = num('HIDE_ACTS_SCROLL');
    skin.hideScrollVars = num('HIDE_STAT_SCROLL');
    skin.hideScrollObjs = num('HIDE_OBJS_SCROLL');
    skin.useHtml = num('USEHTML');
    skin.noSave = num('NOSAVE');
    skin.disableScroll = num('DISABLESCROLL');
    skin.viewAlwaysShow = num('ALWAYS_SHOW_VIEW');
    skin.msgTextFormat = fixFormat(str('MSG_FORMAT', '%TEXT%'));
    skin.inputTextFormat = fixFormat(str('INPUT_FORMAT', '%TEXT%'));
    skin.mainDescTextFormat = fixFormat(str('MAIN_FORMAT', '%TEXT%'));
    skin.varsDescTextFormat = fixFormat(str('STAT_FORMAT', '%TEXT%'));
  }

  // ---------- تحويل نص اللعبة إلى HTML كما يفعل المشغّل الأصلي ----------
  function replaceNewlines(s) {
    var out = '', i = 0;
    while (i < s.length) {
      var lt = s.indexOf('<', i);
      var txt = lt < 0 ? s.substr(i) : s.substring(i, lt);
      out += txt.replace(/\r\n|\r|\n/g, '<br />');
      if (lt < 0) break;
      var gt = s.indexOf('>', lt);
      if (gt < 0) { out += s.substr(lt); break; }
      out += s.substring(lt, gt + 1);
      i = gt + 1;
    }
    return out;
  }
  function escapeHtml(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  // مسارات ويندوز (images\pic.jpg) لا يفهمها المتصفح: نحوّل \ إلى / في روابط الصور والأصوات فقط
  function fixPaths(s) {
    if (s.indexOf('\\') < 0) return s;
    s = s.replace(/(\b(?:src|href|background|poster)\s*=\s*["'])([^"']*)/gi, function (m, a, b) {
      return /^\s*exec:/i.test(b) ? m : a + b.replace(/\\/g, '/');
    });
    return s.replace(/url\(\s*(["']?)([^)"']*)\1\s*\)/gi, function (m, q, b) { return 'url(' + q + b.replace(/\\/g, '/') + q + ')'; });
  }
  // ---------- خريطة العرض: أسماء ونصوص مخزنة في متغيرات اللعبة أو في حفظ قديم تُعرض بالعربي ----------
  // (لا نغيّر قيمها داخل المحرك لأن اللعبة تستخدمها في منطقها، بل نستبدلها عند العرض فقط)
  var DMAP = window.ARABIZER_DMAP || { exact: {}, names: {} }, nameRx = null;
  try {
    var nk = Object.keys(DMAP.names || {}).sort(function (a, b) { return b.length - a.length; });
    if (nk.length) {
      nameRx = new RegExp('(^|[^\\p{L}\\p{N}#])(' + nk.map(function (k) {
        return k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      }).join('|') + ')(?![\\p{L}\\p{N}#])', 'gu');
    }
  } catch (e) { log('dmap', e); }
  // قوالب فيها قيم متغيرة: «Я нашел <<random>> рублей!» ← «وجدت <<random>> روبل!»
  var patB = {};
  (DMAP.pat || []).forEach(function (p) {
    try {
      var parts = p[0].split(/(<<[\s\S]*?>>)/), toks = [], rx = '^';
      parts.forEach(function (x, i) {
        if (i % 2) { toks.push(x); rx += '([\\s\\S]*?)'; } else rx += x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      });
      var key = parts[0].slice(0, 4);
      (patB[key] = patB[key] || []).push({ rx: new RegExp(rx + '$'), toks: toks, tr: p[1] });
    } catch (e) { /* */ }
  });
  function trPat(k) {
    var list = [];
    for (var n = 4; n >= 0; n--) list = list.concat(patB[k.slice(0, n)] || []);
    for (var i = 0; i < list.length; i++) {
      var p = list[i], mm = p.rx.exec(k);
      if (!mm) continue;
      var out = p.tr;
      p.toks.forEach(function (tk, j) { out = out.split(tk).join(mm[j + 1]); });
      return out;
    }
    return null;
  }
  function trText(t) {
    var k = t.trim();
    if (!k) return t;
    var v = (DMAP.exact && DMAP.exact[k]) || trPat(k);
    if (v) return t.replace(k, function () { return v; });
    if (nameRx && /[^\u0000-\u007f\u0600-\u06ff\s\d]|[A-Za-z]/.test(k)) {
      return t.replace(nameRx, function (m, p, n) { return p + DMAP.names[n]; });
    }
    return t;
  }
  // حفظ قديم فيه أسماء مترجمة داخل مسارات الصور (images\npc_l\<<$GS.name>>.png): نرجّع الاسم الأصلي للمسار
  var revList = null;
  function revPath(src) {
    if (!revList) {
      revList = [];
      var seen = {};
      [DMAP.exact || {}, DMAP.names || {}].forEach(function (m) {
        Object.keys(m).forEach(function (k) {
          var v = m[k];
          if (v && v.length >= 2 && !seen[v] && /[؀-ۿ]/.test(v)) { seen[v] = 1; revList.push([v, k]); }
        });
      });
      revList.sort(function (a, b) { return b[0].length - a[0].length; });
    }
    var out = src;
    for (var i = 0; i < revList.length; i++) if (out.indexOf(revList[i][0]) >= 0) out = out.split(revList[i][0]).join(revList[i][1]);
    return out;
  }
  document.addEventListener('error', function (e) {
    var el = e.target;
    if (!el || !/^(IMG|VIDEO|SOURCE|AUDIO)$/.test(el.tagName) || el.__arRev) return;
    var src = el.getAttribute('src') || '';
    var dec = src;
    try { dec = decodeURI(src); } catch (x) { /* */ }
    var fixed = /[\u0600-\u06ff]/.test(dec) ? revPath(dec) : dec;
    // أخطاء في اللعبة الأصلية: «Empire s daughter» والملف «Empire's daughter»
    if (fixed === dec && /[A-Za-z] s\b/.test(dec)) fixed = dec.replace(/([A-Za-z]) s\b/g, "$1's");
    if (fixed !== dec) { el.__arRev = 1; el.setAttribute('src', fixed); }
  }, true);
  var dmapOn = !!(nameRx || Object.keys(DMAP.exact || {}).length || (DMAP.pat || []).length);
  function trHtml(s) {
    // نمر على عُقد النص فقط (لا نلمس الروابط والأوامر داخل الوسوم)
    if (!dmapOn || !/[^\u0000-\u007f\u0600-\u06ff]|[A-Za-z]/.test(s)) return s;
    try {
      var tpl = document.createElement('template');
      tpl.innerHTML = s;
      var w = document.createTreeWalker(tpl.content, NodeFilter.SHOW_TEXT), n, changed = false;
      while ((n = w.nextNode())) {
        var p = n.parentNode && n.parentNode.nodeName;
        if (p === 'SCRIPT' || p === 'STYLE') continue;
        var v = trText(n.nodeValue);
        if (v !== n.nodeValue) { n.nodeValue = v; changed = true; }
      }
      return changed ? tpl.innerHTML : s;
    } catch (e) { return s; }
  }
  // ---------- ترجمة احتياطية تلقائية: نص ظاهر فات التعريب يُترجم عند العرض ويُحفظ ----------
  var LT = { on: CFG.liveTr !== false, cache: {}, queue: [], busy: 0, fail: {}, timer: null };
  try { LT.cache = JSON.parse(localStorage.getItem('arabizer_livetr') || '{}') || {}; } catch (e) { LT.cache = {}; }
  (function () {
    var n = 0;
    for (var k in LT.cache) { if (!DMAP.exact) DMAP.exact = {}; if (!DMAP.exact[k]) { DMAP.exact[k] = LT.cache[k]; n++; } }
    if (n) dmapOn = true;
  })();
  function ltWanted(k) {
    if (k.length < 3 || k.length > 1500 || (DMAP.exact && DMAP.exact[k]) || LT.fail[k]) return false;
    // حروف لغة أجنبية: لاتينية أو روسية أو غيرها (أي حرف ليس عربياً)
    var lat = (k.match(/[A-Za-z\u00C0-\u024F\u0370-\u03FF\u0400-\u04FF\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]/g) || []).length;
    if (lat < 3 || !/[A-Za-z\u00C0-\u024F\u0400-\u04FF]{3,}|[\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]{2,}/.test(k)) return false;
    var ar = (k.match(/[؀-ۿ]/g) || []).length;
    if (ar > lat) return false;
    if (/^(https?:|exec:|[\w.\/\\-]+\.(png|jpe?g|gif|webp|mp3|ogg|mp4)$)/i.test(k)) return false;
    if (/^(Ver\.?|v)?[\d.\s:%/+-]+[A-Za-z]{0,3}$/.test(k)) return false;  // أرقام وإصدارات
    return true;
  }
  function ltSave() {
    try { localStorage.setItem('arabizer_livetr', JSON.stringify(LT.cache)); } catch (e) { /* */ }
  }
  function ltApply(k, v) {
    if (!DMAP.exact) DMAP.exact = {};
    DMAP.exact[k] = v;
    dmapOn = true;
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), n, hit = false;
    while ((n = w.nextNode())) {
      if (n.nodeValue.trim() === k) { n.nodeValue = n.nodeValue.replace(k, function () { return v; }); hit = true; }
    }
    if (hit) scheduleDir();
  }
  function ltPump() {
    while (LT.busy < 3 && LT.queue.length) {
      var k = LT.queue.shift();
      LT.busy++;
      (function (k) {
        var url = 'https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ar&dt=t&q=' + encodeURIComponent(k);
        fetch(url).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then(function (j) {
          var v = (j && j[0] || []).map(function (s) { return s && s[0] || ''; }).join('');
          if (!v || v === k || !/[؀-ۿ]/.test(v)) { LT.fail[k] = 1; return; }
          // المترجم يحوّل “ ” إلى " — نعرضها « » حتى لا تختلط بالكود
          if (k.indexOf('"') < 0) { var o = true; v = v.replace(/"/g, function () { o = !o; return o ? '»' : '«'; }); }
          LT.cache[k] = v;
          ltSave();
          ltApply(k, v);
          try { console.log('ARABIZER_LIVETR ' + JSON.stringify([k, v])); } catch (e) { /* */ }
        }).catch(function (e) { LT.fail[k] = 1; log('livetr', String(e)); }).then(function () {
          LT.busy--;
          ltPump();
        });
      })(k);
    }
  }
  function ltScan() {
    LT.timer = null;
    if (!LT.on || !document.body) return;
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), n, seen = {};
    while ((n = w.nextNode())) {
      var p = n.parentNode;
      if (!p || /^(SCRIPT|STYLE|TEXTAREA|INPUT|OPTION)$/.test(p.nodeName)) continue;
      var k = n.nodeValue.trim();
      if (!k || seen[k]) continue;
      seen[k] = 1;
      if (LT.cache[k]) { ltApply(k, LT.cache[k]); continue; }
      if (ltWanted(k) && LT.queue.indexOf(k) < 0 && LT.queue.length < 200) LT.queue.push(k);
    }
    ltPump();
  }
  function ltSchedule() { if (LT.on && !LT.timer) LT.timer = setTimeout(ltScan, 600); }
  try { new MutationObserver(ltSchedule).observe(document.documentElement, { childList: true, subtree: true, characterData: true }); } catch (e) { /* */ }

  function fixHtml(s) {
    s = (s === null || s === undefined) ? '' : fixPaths(String(s));
    if (!skin.useHtml) return escapeHtml(trText(s)).replace(/\r\n|\r|\n/g, '<br />');
    // مشغّل QSP الأصلي يمرّر كود روابط exec كما هو: «a=5 &gt 'x'» تعني «a=5 & gt 'x'».
    // المتصفح يقرأ &gt على أنها «>» فينكسر الأمر (Type mismatch) — نحمي & داخل هذه الروابط
    s = s.replace(/(href\s*=\s*)("exec:[^"]*"|'exec:[^']*')/gi, function (m, h, v) {
      return h + v.replace(/&(?!amp;)/g, '&amp;');
    });
    s = trHtml(s);
    return replaceNewlines(s.replace(/&(?![a-z][a-z0-9]*;|#[0-9]+;|#x[0-9a-f]+;)/gi, '&amp;'));
  }
  function fixFormat(s) { return replaceNewlines(String(s || '%TEXT%')); }

  // ---------- تجميع التحديثات وإرسالها للواجهة دفعة واحدة ----------
  function mark(k) {
    lastEv = Date.now();
    state.dirty[k] = true;
    if (state.scheduled) return;
    state.scheduled = true;
    setTimeout(flush, 0);
  }
  function flush() {
    state.scheduled = false;
    if (typeof qspSetGroupedContent !== 'function') return;
    refreshSkin();
    var d = state.dirty, c = { skin: skin };
    state.dirty = {};
    if (d.main) { c.main = fixHtml(state.main); c.scrollmain = 0; }
    if (d.vars) c.vars = fixHtml(state.vars);
    if (d.acts) c.acts = state.acts.map(function (a) { return { desc: fixHtml(a.name), image: a.image || '' }; });
    if (d.objs) {
      var sel = -1;
      try { sel = api.getSelectedObjectIndex(); } catch (e) { /* */ }
      c.objs = state.objs.map(function (o, i) {
        return { desc: fixHtml(o.name), image: o.image || '', selected: i === sel ? 1 : 0 };
      });
    }
    try { qspSetGroupedContent(c); } catch (e) { log('qspSetGroupedContent', e); }
  }

  // ---------- الحفظ (IndexedDB داخل ملف تعريف اللعبة) ----------
  var SLOTS = CFG.slots || 10, dbp = null;
  function db() {
    if (dbp) return dbp;
    dbp = new Promise(function (ok, bad) {
      var r = indexedDB.open('arabizer_qnav_saves', 1);
      r.onupgradeneeded = function () { r.result.createObjectStore('saves'); };
      r.onsuccess = function () { ok(r.result); };
      r.onerror = function () { bad(r.error); };
    });
    return dbp;
  }
  function idb(mode, fn) {
    return db().then(function (d) {
      return new Promise(function (ok, bad) {
        var tx = d.transaction('saves', mode), st = tx.objectStore('saves'), res;
        var q = fn(st);
        if (q) q.onsuccess = function () { res = q.result; };
        tx.oncomplete = function () { ok(res); };
        tx.onerror = function () { bad(tx.error); };
      });
    });
  }
  // الحفظ والتحميل لا يحدثان والمحرك متوقف بانتظار ردنا (يتلف ذاكرته): نكمل المحرك أولاً ثم ننفّذهما
  // المحرك قد يكون ما زال يكمل تنفيذ بقية الموقع بعد أمر الحفظ: نعيد المحاولة بعد لحظة بدل إظهار خطأ
  // ننتظر حتى يهدأ المحرك تماماً (لا أوامر معلّقة ولا أحداث منذ لحظة) قبل الحفظ أو التحميل
  function whenIdle(fn, t0) {
    t0 = t0 || Date.now();
    if ((busy() || queue.length || Date.now() - lastEv < 350) && Date.now() - t0 < 15000) {
      setTimeout(function () { whenIdle(fn, t0); }, 120);
      return;
    }
    run(fn);
  }
  var savingNow = 0;
  function putSave(key, tries) {
    tries = tries || 0;
    return new Promise(function (ok) {
      whenIdle(function () {
        var data = null, err = null;
        savingNow = 1;
        try { data = api.saveGame(); } catch (e) { err = e; log('saveGame try ' + tries, e); }
        savingNow = 0;
        if (!data) {
          if (tries < 6) {
            setTimeout(function () { putSave(key, tries + 1).then(ok); }, 250 + tries * 250);
          } else {
            toast('تعذّر الحفظ الآن، حاول مرة ثانية بعد لحظة');
            ok(false);
          }
          return;
        }
        idb('readwrite', function (st) { return st.put({ data: data, time: Date.now() }, key); })
          .then(function () { if (tries) log('saved after retry', tries); if (/^slot/.test(key)) toast('✔ تم الحفظ'); ok(true); },
                function (e) { log('save idb', e); toast('تعذّر حفظ الملف'); ok(false); });
      });
    });
  }
  function getSave(key) {
    return idb('readonly', function (st) { return st.get(key); }).then(function (v) {
      if (!v || !v.data) return false;
      return new Promise(function (ok) {
        whenIdle(function () {
          try { api.loadSave(v.data); ok(true); } catch (e) { log('loadSave', e); ok(false); }
        });
      });
    });
  }
  function slotsInfo() {
    return idb('readonly', function (st) { return st.getAll ? null : null; }).then(function () {
      var ps = [];
      for (var i = 1; i <= SLOTS; i++) {
        (function (i) {
          ps.push(idb('readonly', function (st) { return st.get('slot' + i); }).then(function (v) {
            var label = v ? (i + ' — ' + new Date(v.time).toLocaleString()) : '-empty-';
            if (v && CFG.slotSep) label = label + CFG.slotSep + new Date(v.time).toLocaleString() + CFG.slotSep + '';
            return label;
          }));
        })(i);
      }
      return Promise.all(ps);
    }).catch(function () { var a = []; for (var i = 0; i < SLOTS; i++) a.push('-empty-'); return a; });
  }
  function showSlots(open) {
    slotsInfo().then(function (s) { qspShowSaveSlotsDialog({ open: open, slots: s }); });
  }

  // ---------- الأصوات ----------
  function playFile(path, volume) {
    var key = String(path).toLowerCase();
    var a = sounds[key];
    if (!a) {
      a = new Audio(String(path).replace(/\\/g, '/'));
      sounds[key] = a;
      a.addEventListener('ended', function () { delete sounds[key]; });
    }
    a.volume = muted ? 0 : Math.max(0, Math.min(1, (volume === undefined ? 100 : volume) / 100));
    a._vol = a.volume;
    if (a.paused) { var pr = a.play(); if (pr && pr.catch) pr.catch(function (e) { log('play', path, e); }); }
  }
  function closeFile(path) {
    Object.keys(sounds).forEach(function (k) {
      if (!path || k === String(path).toLowerCase()) { try { sounds[k].pause(); } catch (e) { /* */ } delete sounds[k]; }
    });
  }

  function setTimer(ms) {
    timerMs = ms > 0 ? ms : 500;
    if (timerId) clearInterval(timerId);
    timerId = setInterval(function () {
      if (!state.started || busy() || queue.length) return;
      try { api.execCounter(); } catch (e) {
        log('counter', e);
        if (/out of bounds|unreachable|RuntimeError/.test(String(e))) {
          clearInterval(timerId); timerId = null;
          try { qspMsg('حدث خطأ في محرك اللعبة. أغلق النافذة وشغّلها من جديد، ثم حمّل آخر حفظ.'); } catch (x) { /* */ }
        }
      }
    }, timerMs);
  }

  // ---------- الكائن الذي تنتظره مكتبة qsplib (بدل Awesomium) ----------
  var lib = {
    restartGame: function () {
      if (!api) return;
      closeFile('');
      state.started = true;
      api.restartGame();
      setTimer(timerMs);
    },
    executeAction: function (i) { run(function () { api.selectAction(parseInt(i, 10)); api.execSelectedAction(); }); },
    selectObject: function (i) { run(function () { api.selectObject(parseInt(i, 10)); mark('objs'); }); },
    loadGame: function () { pend.save = null; showSlots(1); },
    saveGame: function () { pend.save = null; showSlots(0); },
    saveSlotSelected: function (slot, open) {
      var cb = pend.save; pend.save = null;
      slot = parseInt(slot, 10);
      if (cb) cb();  // نكمل المحرك أولاً (أمر OPENGAME/SAVEGAME من اللعبة)، ثم نحفظ أو نحمّل بعد أن يفرغ
      if (slot > 0) {
        setTimeout(function () {
          (open ? getSave('slot' + slot) : putSave('slot' + slot)).catch(function (e) { log('save', e); });
        }, 0);
      }
    },
    msgResult: function () { var c = pend.msg; pend.msg = null; if (c) c(); },
    errorResult: function () { /* */ },
    userMenuResult: function (i) { var c = pend.menu; pend.menu = null; if (c) c(parseInt(i, 10)); },
    inputResult: function (t) {
      var c = pend.input; pend.input = null;
      // الأرقام العربية (٠١٢...) والفارسية تتحول لأرقام عادية: اللعبة تفحص المدخلات بـ [0-9]
      t = String(t || '').replace(/[\u0660-\u0669]/g, function (d) { return String(d.charCodeAt(0) - 0x660); })
        .replace(/[\u06F0-\u06F9]/g, function (d) { return String(d.charCodeAt(0) - 0x6F0); }).trim();
      if (c) c(t);
    },
    setInputString: function (t) { try { api.updateUserInput(String(t || '')); } catch (e) { /* */ } },
    runInputString: function () {
      var loc = readVar('$USERCOM');
      if (loc) run(function () { api.execLoc(String(loc)); });
    },
    setMute: function (m) {
      muted = !!m;
      Object.keys(sounds).forEach(function (k) { sounds[k].volume = muted ? 0 : (sounds[k]._vol || 1); });
    },
    alert: function (t) { log('alert', t); },
    openGameFile: function () { }, runDefaultGame: function () { }, selectLocalGameInGamestock: function () { },
    moveTaskToBackground: function () { }
  };
  window.QspLibAwesomium = lib;

  // ---------- اتجاه النص العربي ----------
  // نجعل كل فقرة نصها عربي من اليمين لليسار (حتى تقع علامات الترقيم في مكانها)،
  // دون تغيير اتجاه حاويات التصميم نفسها حتى لا ينقلب ترتيب الواجهة.
  var AR = /[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]/;
  function isInline(el) {
    var d = getComputedStyle(el).display;
    return d === 'inline' || d === 'inline-block' && el.tagName === 'A' || d === 'contents';
  }
  function hasBlockKids(el) {
    for (var c = el.firstElementChild; c; c = c.nextElementSibling) {
      var d = getComputedStyle(c).display;
      if (d === 'block' || d === 'flex' || d === 'grid' || d === 'table' || d === 'list-item') {
        if (c.tagName !== 'P' && c.tagName !== 'BR') return true;
      }
    }
    return false;
  }
  function fixDir(root) {
    root = root || document.body;
    if (!root) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null), n, seen = [];
    while ((n = w.nextNode())) {
      if (!AR.test(n.nodeValue)) continue;
      var el = n.parentElement;
      if (!el || el.closest('script,style')) continue;
      while (el.parentElement && el !== document.body && isInline(el)) el = el.parentElement;
      if (el === document.body || el.getAttribute('data-ar-dir')) continue;
      if (hasBlockKids(el)) {  // حاوية تصميم: نضبط اتجاه المقاطع النصية داخلها فقط
        var t = n.parentElement;
        if (t && t !== el && !t.getAttribute('dir')) t.setAttribute('dir', 'auto');
        continue;
      }
      seen.push(el);
    }
    seen.forEach(function (el) {
      el.setAttribute('data-ar-dir', '1');
      el.setAttribute('dir', 'rtl');
      var ta = getComputedStyle(el).textAlign;
      if (ta === 'left') el.style.textAlign = 'right';
    });
  }
  var dirTimer = null;
  // محرك Awesomium القديم لم يكن يقص الفيديو بحواف الحاوية الدائرية، فظهر مستطيلًا للمطور.
  // في المحرك الحديث تتحول الحاوية (border-radius: 100%) إلى شكل بيضاوي، فنزيل التدوير عن حاويات الفيديو.
  function fixVideos() {
    var vs = document.querySelectorAll('video:not([data-ar-vid]), img:not([data-ar-vid])');
    for (var i = 0; i < vs.length; i++) {
      var v = vs[i];
      if (v.tagName === 'IMG' && !(v.complete && v.offsetWidth)) continue;  // نعيد الفحص بعد تحميل الصورة
      v.setAttribute('data-ar-vid', '1');
      for (var el = v.parentElement, d = 0; el && el !== document.body && d < 5; el = el.parentElement, d++) {
        if (el.clientWidth < 300 || el.clientHeight < 150) continue;  // الأيقونات الصغيرة الدائرية تبقى كما هي
        var r = getComputedStyle(el).borderTopLeftRadius || '';
        var px = parseFloat(r) || 0;
        if (r.indexOf('%') >= 0 ? px >= 25 : px > Math.min(el.clientWidth, el.clientHeight) / 4) el.style.borderRadius = '20px';
      }
    }
  }
  // بعض الألعاب تضع ارتفاع سطر أصغر من الخط (line-height:10px مع خط 17px): إذا التف الرابط لسطرين يتراكب فوق ما قبله
  function fixTightLines() {
    var els = document.body ? document.body.querySelectorAll('a, span, font, b, strong') : [];
    for (var i = 0; i < els.length && i < 3000; i++) {
      var el = els[i];
      if (el.__lhOk || el.getClientRects().length < 2) continue;
      var cs = getComputedStyle(el), lh = parseFloat(cs.lineHeight), fs = parseFloat(cs.fontSize);
      if (lh && fs && lh < fs * 0.9) el.style.lineHeight = '1.2';
      el.__lhOk = 1;
    }
  }
  document.addEventListener('load', function (e) { if (e.target && e.target.tagName === 'IMG') scheduleDir(); }, true);
  function scheduleDir() {
    if (dirTimer) return;
    dirTimer = setTimeout(function () {
      dirTimer = null;
      try { fixDir(); } catch (e) { log('dir', e); }
      try { fixVideos(); } catch (e) { log('vid', e); }
      try { fixTightLines(); } catch (e) { log('lh', e); }
    }, 30);
  }
  try {
    new MutationObserver(scheduleDir).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  } catch (e) { /* */ }

  // ---------- ملاءمة الواجهة لحجم النافذة ----------
  // الواجهة مصممة على مقاس ثابت (من config.xml): نكبّرها أو نصغّرها لتملأ النافذة دون أن ينقص منها شيء
  // كثير من ألعاب QSP تستخدم جزءاً فقط من المقاس المعلن، فنقيس المحتوى الفعلي ونكبّره ليملأ عرض النافذة
  var lastK = 0;
  function contentBox() {
    var vw = window.innerWidth, L = 1e9, R = -1e9, imgB = 0, bigA = 40000, bigW = 0;
    var els = document.body.getElementsByTagName('*');
    for (var i = 0; i < els.length && i < 4000; i++) {
      var el = els[i], r = el.getBoundingClientRect();
      if (r.width < 4 || r.height < 4) continue;
      if (r.width >= vw * 0.9) {
        // صورة تملأ العرض (شاشة عنوان أو خلفية): الواجهة مصممة لتملأ النافذة أصلاً — نرجع للمقاس المعلن
        if (el.tagName === 'IMG' || el.tagName === 'VIDEO' || el.tagName === 'CANVAS' ||
            (getComputedStyle(el).backgroundImage || 'none') !== 'none') return { full: true };
        continue;
      }
      if (el.tagName !== 'IMG' && !el.childElementCount && !(el.textContent || '').trim()) continue;
      var cs = getComputedStyle(el);
      if (cs.visibility === 'hidden' || cs.display === 'none' || cs.position === 'fixed') continue;
      if (r.left < L) L = r.left;
      if (r.right > R) R = r.right;
      if (el.tagName === 'IMG' && r.width * r.height > bigA) { bigA = r.width * r.height; bigW = r.width; imgB = r.bottom; }
    }
    // نحسب حساب الصورة الرئيسية فقط (صورة المشهد العريضة)، لا صور الشبكات والمعارض الصغيرة
    if (R > L && bigW < (R - L) * 0.35) imgB = 0;
    return R > L ? { w: R - L, imgB: imgB ? imgB + window.scrollY : 0 } : null;
  }
  function fitZoom() {
    if (!document.body) return;
    var sz = window.ARABIZER_QNAV_SIZE;
    var de = document.documentElement, old = de.style.zoom;
    de.style.zoom = 1;
    var k = 0, box = null;
    try { box = contentBox(); } catch (e) { /* */ }
    if (box && box.full) box = null;
    if (box && box.w > 200) {
      k = window.innerWidth * 0.96 / box.w;
      if (box.imgB > 0) k = Math.min(k, window.innerHeight * 0.80 / box.imgB);  // الصورة الرئيسية تبقى ظاهرة كاملة
    } else if (sz) {
      k = Math.min(window.innerWidth / sz[0], window.innerHeight / sz[1]);
    }
    if (!(k > 0)) { de.style.zoom = old; return; }
    k = Math.max(0.5, Math.min(k, 2.5));
    if (Math.abs(k - 1) < 0.02) k = 1;
    if (lastK && Math.abs(k - lastK) / lastK < 0.04) k = lastK;  // لا نهتز مع كل تغيير صغير
    lastK = k;
    de.style.zoom = k;
  }
  var fitTimer = null;
  function scheduleFit(ms) { clearTimeout(fitTimer); fitTimer = setTimeout(fitZoom, ms || 250); }
  window.addEventListener('resize', function () { lastK = 0; scheduleFit(120); });
  document.addEventListener('DOMContentLoaded', fitZoom);
  document.addEventListener('load', function (e) { if (e.target && e.target.tagName === 'IMG') scheduleFit(400); }, true);
  setTimeout(fitZoom, 0);
  setTimeout(fitZoom, 1500);

  // ---------- روابط exec: داخل نصوص اللعبة ----------
  document.addEventListener('click', function (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
    if (!a) return;
    var href = a.getAttribute('href') || '';
    if (/^exec:/i.test(href)) {
      ev.preventDefault(); ev.stopPropagation();
      var code = href.substr(5);
      try { code = decodeURIComponent(code); } catch (e) { /* */ }
      code = code.replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
      if (pend.msg || pend.menu || pend.input) return;
      log('exec', code.substr(0, 120));
      run(function () { api.execCode(code); });
    } else if (/^https?:/i.test(href)) {
      ev.preventDefault();
      try { window.open(href, '_blank'); } catch (e) { /* */ }
    }
  }, true);

  // المحرك يعلّق التنفيذ ثم يكمل بعد استدعاء الرد: نستدعيه بعد انتهاء الحدث لا داخله
  // ردود فورية (صوت، إصدار، حفظ): نرد على المحرك في نفس اللحظة بدل التأجيل. التأجيل يجعل المحرك «ينام» ثم يستيقظ،
  // وهذا في محرك QSP 5.8 يطلق خطأ فارغاً ويترك الذاكرة بحالة تالفة (memory access out of bounds عند الحفظ لاحقاً)
  function now(fn, arg) { lastEv = Date.now(); try { fn(arg); } catch (e) { log('callback', e); } }
  function later(fn, arg) { setTimeout(function () { try { fn(arg); } catch (e) { log('callback', e); } }, 0); }

  // المحرك يتوقف مؤقتاً بانتظار ردودنا (صوت، رسالة، انتظار...): لا نبدأ أمراً جديداً قبل أن يكمل،
  // وإلا يتداخل التنفيذ ويظهر «Unknown error». الأوامر التي تأتي أثناءه تُنفّذ بعده بالترتيب.
  var waiting = 0, queue = [], lastEv = 0;
  function hold(cb) {
    waiting++;
    lastEv = Date.now();
    var used = false;
    return function (v) {
      if (used) return;
      used = true;
      waiting = Math.max(0, waiting - 1);
      try { cb(v); } catch (e) { log('callback', e); }
      setTimeout(drain, 0);
    };
  }
  // المحرك متوقف في منتصف تنفيذ (ينتظر رداً أو يكمل بعده): أي استدعاء له الآن يتلف ذاكرته.
  // عدّاد الردود وحده لا يكفي: بعد الرد يكمل المحرك تنفيذه، فنسأل المحرك نفسه.
  function engineBusy() {
    try { var A = api && api.module && api.module.Asyncify; return !!(A && A.currData); } catch (e) { return false; }
  }
  function busy() { return waiting > 0 || engineBusy(); }
  var drainTimer = null;
  function scheduleDrain() {
    if (drainTimer) return;
    drainTimer = setTimeout(function () { drainTimer = null; drain(); }, 60);
  }
  function drain() {
    while (!busy() && queue.length) {
      var f = queue.shift();
      try { f(); } catch (e) { log('queued', e); }
    }
    if (queue.length) scheduleDrain();
  }
  function run(f) {
    if (busy()) { queue.push(f); scheduleDrain(); return; }
    try { f(); } catch (e) { log('run', e); }
    drain();
  }

  // ---------- تشغيل المحرك ----------
  function bindEngine() {
    api.on('main_changed', function (t) { state.main = t || ''; mark('main'); });
    api.on('stats_changed', function (t) { state.vars = t || ''; mark('vars'); });
    api.on('actions_changed', function (a) { state.acts = a || []; mark('acts'); });
    api.on('objects_changed', function (o) { state.objs = o || []; mark('objs'); });
    api.on('panel_visibility', function (type, shown) {
      var v = shown ? 1 : 0;
      if (type === 4) skin.showActs = v; else if (type === 8) skin.showObjs = v;
      else if (type === 2) skin.showVars = v; else if (type === 16) skin.showInput = v;
      mark('skin');
    });
    api.on('user_input', function (t) { try { qspSetInputString(t || ''); } catch (e) { /* */ } });
    api.on('error', function (e) {
      log('QSP error', JSON.stringify(e));
      if (savingNow) return;  // خطأ أثناء محاولة حفظ: نعيد المحاولة بأنفسنا بدل إزعاج اللاعب
      try { qspError({ desc: e.description, loc: e.location, actIndex: e.actionIndex, line: e.line }); } catch (x) { /* */ }
    });
    api.on('menu', function (items, select) {
      flush();
      pend.menu = hold(select);
      qspMenu((items || []).map(function (m) { return { desc: fixHtml(m.name), image: m.image || '' }; }));
    });
    api.on('msg', function (text, closed) { flush(); pend.msg = hold(closed); qspMsg(fixHtml(text)); });
    api.on('input', function (text, onInput) { flush(); pend.input = hold(onInput); qspInput(fixHtml(text)); });
    api.on('version', function (type, cb) { now(cb, type === 'platform' ? 'Mac' : 'Quest Navigator'); });
    api.on('wait', function (ms, done) { flush(); setTimeout(hold(done), ms); });
    api.on('timer', function (ms) { setTimer(ms); });
    api.on('view', function (path) { flush(); try { qspView(String(path || '').replace(/\\/g, '/')); } catch (e) { /* */ } });
    api.on('open_game', function (path, isNew, done) {
      done = hold(done);
      fetch(String(path).replace(/\\/g, '/')).then(function (r) { return r.arrayBuffer(); })
        .then(function (b) { api.openGame(b, isNew); later(done); })
        .catch(function (e) { log('open_game', path, e); later(done); });
    });
    api.on('save_game', function (path, done) {
      if (path) { now(done); setTimeout(function () { putSave('file:' + path).catch(log); }, 0); return; }
      // نكمل المحرك فوراً ثم نعرض نافذة الخانات: لا يبقى متوقفاً طوال اختيارك (وإلا يتلف مع المؤقت والأصوات)
      now(done); pend.save = null; setTimeout(function () { flush(); showSlots(0); }, 0);
    });
    api.on('load_save', function (path, done) {
      if (path) { now(done); setTimeout(function () { getSave('file:' + path).catch(log); }, 0); return; }
      now(done); pend.save = null; setTimeout(function () { flush(); showSlots(1); }, 0);
    });
    api.on('is_play', function (f, cb) { var a = sounds[String(f).toLowerCase()]; now(cb, !!(a && !a.paused)); });
    api.on('play_file', function (p, vol, done) { try { playFile(p, vol); } catch (e) { log('play', e); } now(done); });
    api.on('close_file', function (p, done) { closeFile(p); now(done); });
    api.on('system_cmd', function (cmd) {
      cmd = String(cmd || '');
      if (/^js:/i.test(cmd)) { try { qspExecJS(cmd.substr(3)); } catch (e) { log('js', e); } }
    });
  }

  window.arabizerQnavStart = function (initQspEngine) {
    Promise.all([
      fetch(CFG.wasm).then(function (r) { return r.arrayBuffer(); }),
      fetch(CFG.game).then(function (r) { return r.arrayBuffer(); })
    ]).then(function (res) {
      // الإصدارات القديمة من المحرك تأخذ رابط ملف wasm، والحديثة تأخذ محتواه
      return initQspEngine(res[0]).catch(function () { return initQspEngine(CFG.wasm); }).then(function (a) {
        api = a;
        window.arabizerQspApi = a;
        bindEngine();
        api.openGame(res[1], true);
        log('engine', api.version(), 'game loaded');
        // مكتبة qsplib تبدأ اللعبة بنفسها (qspLibOnInitApi → restartGame)
        if (typeof onWebDeviceReady === 'function') onWebDeviceReady();
      });
    }).catch(function (e) {
      log('start failed', e);
      document.body.insertAdjacentHTML('afterbegin',
        '<div style="position:fixed;z-index:99999;top:0;left:0;right:0;padding:12px;background:#a00;color:#fff;font:14px sans-serif">' +
        'تعذر تشغيل اللعبة: ' + escapeHtml(String(e && e.message || e)) + '</div>');
    });
  };
})();
'''


def qnav_skin_html(qsp_path):
    """واجهة Quest Navigator المرفقة مع اللعبة (gameAwesomium.html بجوار ملف اللعبة ومكتبة qsplib)."""
    if not qsp_path:
        return None
    sc = os.path.dirname(os.path.abspath(qsp_path))
    if not os.path.isdir(os.path.join(os.path.dirname(sc), "qsplib", "js")):
        return None
    for n in ("gameAwesomium.html", "gameAIR.html", "game.html"):
        f = os.path.join(sc, n)
        if os.path.isfile(f):
            return f
    return None


def qnav_engine_dir():
    return os.path.join(CACHE_DIR, "qnav", "engine-" + QNAV_ENGINE_VER)


def ensure_qnav_engine():
    """ينزّل محرك QSP الرسمي (@qsp/wasm-engine) مرة واحدة."""
    import tarfile
    import shutil
    d = qnav_engine_dir()
    if os.path.isfile(os.path.join(d, "qsp-engine.wasm")) and os.path.isfile(os.path.join(d, "wasm-engine.modern.js")):
        return d
    tgz = os.path.join(CACHE_DIR, "downloads", "qsp-wasm-engine.tgz")
    download("https://registry.npmjs.org/@qsp/wasm-engine/-/wasm-engine-%s.tgz" % QNAV_ENGINE_VER, tgz, timeout=60,
             curl_timeout=300)
    tmp = d + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    with tarfile.open(tgz, "r:gz") as t:
        for m in t.getmembers():
            if m.isfile() and m.name.startswith("package/dist/") and "/" not in m.name[len("package/dist/"):] \
                    and not m.name.endswith((".map", ".d.ts", ".d.cts")):
                with t.extractfile(m) as src, open(os.path.join(tmp, os.path.basename(m.name)), "wb") as dst:
                    shutil.copyfileobj(src, dst)
    shutil.rmtree(d, ignore_errors=True)
    os.replace(tmp, d)
    try:
        os.remove(tgz)
    except OSError:
        pass
    return d


def _qnav_refs(page):
    return [m for m in re.findall(r"""(?:src|href)\s*=\s*["']([^"'#][^"']*)["']""", page)
            if not re.match(r"(?i)(exec:|https?:|data:|javascript:|mailto:)", m)]


def _qnav_page_source(skin_html, sc, assets):
    """صفحة واجهة اللعبة. إذا كانت ملفات تصميمها (skins/...) ناقصة من التحميل، نستخدم أحد التصاميم المرفقة
    في assets/skins بعد تصحيح مساراتها، بدل صفحة بيضاء."""
    page = open(skin_html, encoding="utf-8-sig", errors="replace").read()
    missing = [r for r in _qnav_refs(page) if not os.path.exists(os.path.normpath(os.path.join(sc, r)))]
    if not any(r.replace("\\", "/").lower().startswith(("skins/", "../standalone_content/skins/")) for r in missing):
        return page
    alt = None
    for name in ("default", "classic"):
        f = os.path.join(assets, "skins", name, "gameAwesomium.html")
        if os.path.isfile(f):
            alt = f
            break
    if not alt:
        for f in sorted(glob.glob(os.path.join(assets, "skins", "*", "gameAwesomium.html"))):
            alt = f
            break
    if not alt:
        return page
    base = os.path.dirname(alt)
    page = open(alt, encoding="utf-8-sig", errors="replace").read()

    def fix(m):
        ref = m.group(2)
        if re.match(r"(?i)(#|exec:|https?:|data:|javascript:|mailto:)", ref):
            return m.group(0)
        if os.path.exists(os.path.normpath(os.path.join(sc, ref))):
            return m.group(0)
        cands = [os.path.join(base, ref)]
        if ref.startswith("../standalone_content/"):
            cands.append(os.path.join(base, ref[len("../standalone_content/"):]))
        for c in cands:
            c = os.path.normpath(c)
            if os.path.exists(c):
                return m.group(1) + os.path.relpath(c, sc).replace(os.sep, "/") + m.group(3)
        return m.group(0)
    page = re.sub(r"""((?:src|href)\s*=\s*["'])([^"']+)(["'])""", fix, page)
    return page


def prepare_qnav(skin_html, qsp_path):
    """يجهّز اللعبة لتعمل في NW.js بواجهتها الأصلية. يعيد مجلد التطبيق (assets)."""
    import shutil
    import hashlib
    sc = os.path.dirname(os.path.abspath(skin_html))
    assets = os.path.dirname(sc)
    eng = ensure_qnav_engine()
    hd = os.path.join(sc, "_arabizer_qnav")
    mark = os.path.join(hd, "engine_version.txt")
    try:
        old_ver = open(mark).read().strip()
    except OSError:
        old_ver = ""
    if old_ver != QNAV_ENGINE_VER:
        shutil.rmtree(hd, ignore_errors=True)
    os.makedirs(hd, exist_ok=True)
    with open(mark, "w") as f:
        f.write(QNAV_ENGINE_VER)
    for n in os.listdir(eng):
        src, dst = os.path.join(eng, n), os.path.join(hd, n)
        if not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(src):
            shutil.copyfile(src, dst)
    with open(os.path.join(hd, "host.js"), "w", encoding="utf-8") as f:
        f.write(QNAV_HOST_JS)
    w, h, title = 1280, 720, os.path.basename(os.path.dirname(assets)) or "QSP"
    cx = ""
    try:
        cx = open(os.path.join(sc, "config.xml"), encoding="utf-8", errors="replace").read()
        m = re.search(r'width\s*=\s*"?(\d+)', cx)
        w = int(m.group(1)) if m else w
        m = re.search(r'height\s*=\s*"?(\d+)', cx)
        h = int(m.group(1)) if m else h
        m = re.search(r'title\s*=\s*"([^"]+)"', cx)
        title = m.group(1) if m else title
    except OSError:
        pass
    saves = os.path.join(CACHE_DIR, "qnav_saves", hashlib.md5(os.path.abspath(qsp_path).encode("utf-8")).hexdigest()[:12])
    game_rel = os.path.relpath(qsp_path, sc).replace(os.sep, "/")
    try:  # المحرك 5.8: نشغّل نسخة بقواعد 5.7 التي صُنعت عليها اللعبة
        qsp57_compat_file(qsp_path, os.path.join(hd, "game57.qsp"))
        game_rel = "_arabizer_qnav/game57.qsp"
    except Exception:  # noqa
        pass
    slots, sep = 10, ""
    try:
        m = re.search(r'gameslotsnumber\s*=\s*"?(\d+)', cx)
        slots = max(3, min(200, int(m.group(1)))) if m else 10
    except Exception:  # noqa
        pass
    try:  # نسخ معدّلة من qsplib تقرأ اسم الحفظ ونوعه من نص الخانة مفصولة بـ ∧∨
        if "∧∨" in open(os.path.join(assets, "qsplib", "js", "api.js"), encoding="utf-8", errors="replace").read():
            sep = "∧∨"
    except OSError:
        pass
    cfg = {"game": game_rel, "wasm": "_arabizer_qnav/qsp-engine.wasm", "slots": slots, "slotSep": sep,
           "saves": saves, "title": title}
    try:  # ترجمة احتياطية تلقائية للنصوص التي فاتت التعريب (تُطفأ من قائمة اللعبة)
        d = os.path.dirname(os.path.abspath(qsp_path))
        for _ in range(7):
            e_ = lib_get(d)
            if e_:
                cfg["liveTr"] = e_.get("live_tr", True) is not False
                break
            d = os.path.dirname(d)
    except Exception:  # noqa
        pass
    page = _qnav_page_source(skin_html, sc, assets)
    dm_tag = ""
    # تعريب واجهة مرسومة كصور (أزرار القائمة): ملف CSS خاص باللعبة يُحفظ مع نسخها الاحتياطية
    try:
        d = os.path.dirname(os.path.abspath(qsp_path))
        for _ in range(6):
            ov = os.path.join(d, BACKUP_DIR, "qnav_overlay.css")
            if os.path.isfile(ov):
                dm_tag += "<style>\n" + open(ov, encoding="utf-8").read().replace("</", "<\\/") + "\n</style>\n"
                break
            d = os.path.dirname(d)
    except OSError:
        pass
    try:
        dm = qnav_display_map(qsp_path)
        if dm:
            with open(os.path.join(hd, "dmap.js"), "w", encoding="utf-8") as f:
                f.write("window.ARABIZER_DMAP=" + json.dumps(dm, ensure_ascii=False) + ";")
            dm_tag = '<script src="_arabizer_qnav/dmap.js"></script>\n'
    except Exception as ex:  # noqa
        print("dmap:", ex)
    inject = (dm_tag + '<script>window.ARABIZER_QNAV=%s;</script>\n'
              '<script src="_arabizer_qnav/host.js"></script>\n'
              '<script type="module">import {initQspEngine} from "./_arabizer_qnav/wasm-engine.modern.js";\n'
              'function go(){arabizerQnavStart(initQspEngine);}\n'
              'if (document.readyState === "complete") go(); else window.addEventListener("load", go);</script>\n'
              % json.dumps(cfg, ensure_ascii=False))
    page = re.sub(r"(?i)</body>", lambda m: inject + m.group(0), page, count=1) if re.search(r"(?i)</body>", page) \
        else page + inject
    # بعض الألعاب عدّلت مكتبة qsplib لتستخدم require('fs') من مشغّلها (Awesomium/Node): نوفّر بديلاً فارغاً
    # حتى لا يتوقف ملف api.js كله عند هذا السطر (فتختفي نوافذ الحفظ وغيرها)
    shim = ('<script>if (typeof require === "undefined") { window.require = function (m) { return {}; }; }'
            'window.ARABIZER_QNAV_SIZE = [%d, %d];</script>\n' % (w, h))
    page = re.sub(r"(?i)<head[^>]*>", lambda m: m.group(0) + "\n" + shim, page, count=1) \
        if re.search(r"(?i)<head[^>]*>", page) else shim + page
    with open(os.path.join(sc, "arabizer_qnav.html"), "w", encoding="utf-8") as f:
        f.write(page)
    ww, wh = w, h
    try:  # نافذة اللعبة لا تتجاوز الشاشة (بعض الألعاب مصممة على 1920×1080)، والواجهة تُصغَّر داخلها
        from PySide6 import QtGui
        g = QtGui.QGuiApplication.primaryScreen().availableGeometry()
        k = min(1.0, (g.width() - 40) / float(w), (g.height() - 60) / float(h))
        ww, wh = int(w * k), int(h * k)
    except Exception:  # noqa
        pass
    pkg = {"name": "arabizer-qnav-" + hashlib.md5(assets.encode("utf-8")).hexdigest()[:8],
           "main": os.path.basename(sc) + "/arabizer_qnav.html",
           "window": {"title": title, "width": ww, "height": wh, "min_width": 640, "min_height": 400,
                      "resizable": True, "position": "center"},
           "nodejs": False,  # صفحة متصفح عادية: محرك QSP يعمل كما في المتصفح
           "chromium-args": "--autoplay-policy=no-user-gesture-required"}
    with open(os.path.join(assets, "package.json"), "w", encoding="utf-8") as f:
        json.dump(pkg, f, ensure_ascii=False, indent=1)
    return assets


def qnav_harvest_livetr(logp):
    """ترجمات «الترجمة الاحتياطية التلقائية» من آخر تشغيل (في سجل المشغّل) تُضاف لذاكرة ترجمة اللعبة."""
    try:
        txt = open(logp, encoding="utf-8", errors="replace").read()
    except OSError:
        return 0
    m = re.search(r"^# qsp (.+)$", txt, re.M)
    if not m:
        return 0
    mem = {}
    for mm in re.finditer(r'ARABIZER_LIVETR (\[.*?\])", source:', txt, re.S):
        try:
            k, v = json.loads(mm.group(1))
        except Exception:  # noqa
            continue
        if isinstance(k, str) and isinstance(v, str) and k.strip() and has_arabic(v):
            mem[k.strip()] = v
    if not mem:
        return 0
    d = os.path.dirname(m.group(1).strip())
    for _ in range(7):
        if os.path.isdir(os.path.join(d, BACKUP_DIR)):
            try:
                return tr_merge_into(d, mem)
            except Exception as ex:  # noqa
                print("livetr:", ex)
                return 0
        d = os.path.dirname(d)
    return 0


def run_qnav(skin_html, qsp_path, nw):
    import subprocess
    import hashlib
    app = prepare_qnav(skin_html, qsp_path)
    prof = os.path.join(CACHE_DIR, "nwjs_profiles", "qnav_" + hashlib.md5(app.encode("utf-8")).hexdigest()[:12])
    os.makedirs(prof, exist_ok=True)
    logp = os.path.join(CACHE_DIR, "logs", "qnav.log")
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    qnav_harvest_livetr(logp)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    lf.write("# qsp %s\n" % os.path.abspath(qsp_path))
    cmd = [nw, "--user-data-dir=" + prof, "--autoplay-policy=no-user-gesture-required", "--enable-logging=stderr", app]
    lf.write("$ %s\n" % " ".join(cmd))
    lf.flush()
    p = subprocess.Popen(cmd, cwd=app, stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p


def mkxpz_home():
    return os.path.join(CACHE_DIR, "mkxpz")


def find_mkxpz():
    exe = os.path.join(mkxpz_home(), "Z-universal.app", "Contents", "MacOS", "Z-universal")
    return exe if os.path.isfile(exe) else None


def _unzip_to(arc, dest):
    import shutil
    import subprocess
    os.makedirs(dest, exist_ok=True)
    if sys.platform == "darwin":
        r = subprocess.run(["/usr/bin/ditto", "-x", "-k", arc, dest], capture_output=True, timeout=1800)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
        subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", dest], capture_output=True, timeout=600)
    else:
        import zipfile
        with zipfile.ZipFile(arc) as z:
            for zi in z.infolist():
                z.extract(zi, dest)
                mode = (zi.external_attr >> 16) & 0o777
                if mode:
                    try:
                        os.chmod(os.path.join(dest, zi.filename), mode)
                    except OSError:
                        pass
    shutil.rmtree(os.path.join(dest, "__MACOSX"), ignore_errors=True)


def install_mkxpz(progress=None, step=print):
    """يحمّل mkxp-z (نسخة مجهزة لماك بمعالجات Apple وIntel) مع ترقيعات التوافق Kawariki (مرة واحدة، 35 ميغابايت)."""
    home = mkxpz_home()
    step("⏳ تحميل محرك mkxp-z (مرة واحدة لكل ألعاب RPG Maker XP/VX/Ace)...")
    arc = download(MKXPZ_BASE + "Z-universal.zip", os.path.join(CACHE_DIR, "downloads", "Z-universal.zip"), progress)
    step("⏳ فك الضغط...")
    import shutil
    shutil.rmtree(os.path.join(home, "Z-universal.app"), ignore_errors=True)
    _unzip_to(arc, home)
    try:
        k = download(MKXPZ_BASE + "kawariki.zip", os.path.join(CACHE_DIR, "downloads", "kawariki.zip"), progress)
        shutil.rmtree(os.path.join(home, "kawariki"), ignore_errors=True)
        _unzip_to(k, home)
    except Exception:  # noqa — الترقيعات اختيارية
        pass
    exe = find_mkxpz()
    if not exe:
        raise RuntimeError("لم أجد mkxp-z بعد فك الضغط")
    os.chmod(exe, os.stat(exe).st_mode | 0o111)
    for a in (arc,):
        try:
            os.remove(a)
        except OSError:
            pass
    return exe


def rgss_version(root):
    """1 = XP، 2 = VX، 3 = VX Ace (من Game.ini ثم الأرشيف ثم ملفات البيانات)."""
    ini = os.path.join(root, "Game.ini")
    try:
        t = open(ini, encoding="utf-8", errors="replace").read()
        m = re.search(r"(?im)^\s*Library\s*=.*?RGSS(\d)", t)
        if m:
            return int(m.group(1))
    except OSError:
        pass
    for n, v in (("Game.rgss3a", 3), ("Game.rgss2a", 2), ("Game.rgssad", 1)):
        if os.path.isfile(os.path.join(root, n)) or os.path.isfile(os.path.join(root, BACKUP_DIR, n)):
            return v
    for ext, v in ((".rvdata2", 3), (".rvdata", 2), (".rxdata", 1)):
        if os.path.isfile(os.path.join(root, "Data", "Scripts" + ext)):
            return v
    return 3


def rgss_needs_rtp(root, ver):
    """هل تعتمد اللعبة على حزمة RTP (صور وأصوات المحرك غير المرفقة باللعبة)؟"""
    try:
        t = open(os.path.join(root, "Game.ini"), encoding="utf-8", errors="replace").read()
        if not re.search(r"(?im)^\s*RTP\d?\s*=\s*\S", t):
            return False
    except OSError:
        return False
    probe = "Graphics/Windowskins" if ver == 1 else "Graphics/System/Window.png"
    if os.path.exists(os.path.join(root, *probe.split("/"))):
        return False
    for n in RGSS_ARCHIVES:
        a = os.path.join(root, n)
        if os.path.isfile(a):
            try:
                if any(x.lower().startswith(probe.lower()) for x, *_ in rgss_list(a)):
                    return False
            except Exception:  # noqa
                pass
    return True


def find_rtp(ver):
    want = RTP_NAMES.get(ver, "RPGVXace").lower()
    base = os.path.join(mkxpz_home(), "RTP")
    for d, dirs, _f in os.walk(base):
        for x in dirs:
            if x.lower() == want:
                return os.path.join(d, x)
        if d.count(os.sep) - base.count(os.sep) > 2:
            dirs[:] = []
    return None


def install_rtp(progress=None, step=print):
    """حزمة RTP لألعاب RPG Maker XP/VX/Ace التي تعتمد عليها (مرة واحدة، حوالي 250 ميغابايت)."""
    step("⏳ تحميل حزمة RTP (صور وأصوات المحرك، مرة واحدة لكل الألعاب)...")
    arc = download(MKXPZ_BASE + "RTP.zip", os.path.join(CACHE_DIR, "downloads", "RTP.zip"), progress)
    step("⏳ فك الضغط...")
    import shutil
    dest = os.path.join(mkxpz_home(), "RTP")
    shutil.rmtree(dest, ignore_errors=True)
    _unzip_to(arc, dest)
    try:
        os.remove(arc)
    except OSError:
        pass
    if not find_rtp(3) and not find_rtp(1):
        raise RuntimeError("لم أجد مجلدات RTP بعد فك الضغط")
    return dest


def run_mkxpz(root, ver, exe):
    import subprocess
    cfgp = os.path.join(os.path.dirname(os.path.dirname(exe)), "Game", "mkxp.json")
    os.makedirs(os.path.dirname(cfgp), exist_ok=True)
    conf = {"gameFolder": root, "rgssVersion": int(ver or 0), "winResizable": True, "fixedAspectRatio": True,
            "smoothScaling": 1, "enableReset": True, "allowSymlinks": True,
            "dataPathOrg": "GameArabizer", "dataPathApp": re.sub(r"\W+", "_", os.path.basename(root))[:40] or "game"}
    rtp = find_rtp(ver) if rgss_needs_rtp(root, ver) else None
    if rtp:
        conf["RTP"] = [rtp]
    pre = os.path.join(mkxpz_home(), "kawariki", "preload.rb")
    if os.path.isfile(pre):
        conf["preloadScript"] = [pre]
    with open(cfgp, "w", encoding="utf-8") as f:
        json.dump(conf, f, ensure_ascii=False, indent=2)
    logp = os.path.join(CACHE_DIR, "logs", "mkxpz_%s.log" % re.sub(r"\W+", "_", os.path.basename(root))[:60])
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    cmd = [exe, root]
    lf.write("$ %s\n%s\n" % (" ".join(cmd), json.dumps(conf, ensure_ascii=False)))
    lf.flush()
    p = subprocess.Popen(cmd, cwd=root, stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p


def is_rgss_folder(root, names=None):
    names = names if names is not None else (os.listdir(root) if os.path.isdir(root) else [])
    if "Game.ini" not in names:
        return False
    if any(n in names for n in RGSS_ARCHIVES):
        return True
    d = os.path.join(root, "Data")
    return any(os.path.isfile(os.path.join(d, "Scripts" + e)) for e in (".rvdata2", ".rvdata", ".rxdata"))


def wine_kill_stale(wine):
    """يغلق جلسات Wine العالقة: سبب «Created new window in existing browser session» واللعبة لا تظهر."""
    ws = os.path.join(os.path.dirname(wine), "wineserver")
    if os.path.isfile(ws):
        env = os.environ.copy()
        env.setdefault("WINEPREFIX", wine_prefix())
        _run([ws, "-k"], 20, env)
        time.sleep(0.5)


# ---------------- تقارير المشاكل واكتشاف أخطاء الألعاب ----------------
def _scrub_cfg(c):
    """يحذف المفاتيح السرية من الإعدادات قبل وضعها في التقرير."""
    if isinstance(c, dict):
        out = {}
        for k, v in c.items():
            if re.search(r"key|token|secret|password", str(k), re.I):
                out[k] = "***" if v else v
            else:
                out[k] = _scrub_cfg(v)
        return out
    if isinstance(c, list):
        return [_scrub_cfg(x) for x in c]
    return c


def _renpy_base(root):
    g = find_renpy_game_dir(root) if root else None
    return (g, os.path.dirname(g)) if g else (None, None)


def make_report(entry=None):
    """ينشئ ملف zip واحداً فيه كل ما يلزم لتشخيص المشكلة (بدون مفاتيح API). يعيد مساره."""
    import platform
    import zipfile
    os.makedirs(os.path.join(CACHE_DIR, "reports"), exist_ok=True)
    name = re.sub(r"[^\w.-]+", "_", (entry or {}).get("name") or "general")[:40]
    out = os.path.join(CACHE_DIR, "reports", "GameArabizer-report-%s-%s.zip" % (name, time.strftime("%Y%m%d-%H%M%S")))

    def tail(p, n=200000):
        try:
            with open(p, "rb") as f:
                f.seek(0, 2)
                size = f.tell()
                f.seek(max(0, size - n))
                return f.read()
        except OSError:
            return None
    sysinfo = ["Game Arabizer %s" % VERSION, "Platform: %s %s" % (platform.platform(), platform.machine()),
               "Python: %s" % sys.version.split()[0]]
    if sys.platform == "darwin":
        sysinfo.append("macOS: %s" % platform.mac_ver()[0])
    try:
        sysinfo.append("Runners: %s" % detect_runners())
        sysinfo.append("Wine: %s" % (find_wine()[0],))
        sysinfo.append("NW.js: %s" % find_nwjs())
    except Exception as e:  # noqa
        sysinfo.append("runner check failed: %s" % e)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("system.txt", "\n".join(sysinfo))
        try:
            z.writestr("settings.json", json.dumps(_scrub_cfg(load_cfg()), ensure_ascii=False, indent=1, default=str))
        except Exception:  # noqa
            pass
        logs = os.path.join(CACHE_DIR, "logs")
        try:
            for n in sorted(os.listdir(logs)):
                p = os.path.join(logs, n)
                if os.path.isfile(p) and time.time() - os.path.getmtime(p) < 7 * 86400:
                    d = tail(p)
                    if d is not None:
                        z.writestr("logs/" + n, d)
        except OSError:
            pass
        if not entry:  # تقرير عام: محتوى مجلد كل لعبة وطريقة تشغيلها، لتشخيص الاكتشاف
            rows = []
            for e in lib_load():
                r = e.get("path", "")
                try:
                    how = find_launch(e) if os.path.exists(r) else None
                    top = sorted(os.listdir(r))[:60] if os.path.isdir(r) else []
                    www = sorted(os.listdir(os.path.join(r, "www")))[:30] if os.path.isdir(os.path.join(r, "www")) else []
                except Exception as ex:  # noqa
                    how, top, www = str(ex), [], []
                rows.append({"name": e.get("name"), "engine": e.get("engine"), "path": r,
                             "launch": how, "native": e.get("native"), "runner": e.get("runner"),
                             "files": top, "www": www})
            z.writestr("library.json", json.dumps(rows, ensure_ascii=False, indent=1, default=str))
        if entry:
            z.writestr("game/library_entry.json", json.dumps(entry, ensure_ascii=False, indent=1, default=str))
            root = entry.get("path", "")
            try:
                how = find_launch(entry)
                z.writestr("game/launch.txt", json.dumps(how, ensure_ascii=False, default=str))
            except Exception:  # noqa
                pass
            try:  # ما يراه البرنامج في اللعبة: المحرك وسبب عدم وجود نصوص (مثل أرشيف مشفّر)
                di = detect_game(root)
                z.writestr("game/detect.txt", json.dumps({k: v for k, v in di.items() if k in (
                    "engine", "label", "note", "root", "ue_pak", "pck", "asar", "archive")} | {
                    "n_files": len(di.get("files") or [])}, ensure_ascii=False, indent=1, default=str))
                listing = []
                for r, ds, fs in os.walk(root):  # شجرة الملفات (عمق 4) لمعرفة شكل اللعبة
                    ds[:] = [d for d in ds if d not in (BACKUP_DIR,) and not d.startswith(".")][:60]
                    depth = os.path.relpath(r, root).count(os.sep) + (0 if r == root else 1)
                    if depth > 4:
                        ds[:] = []
                        continue
                    for fn in fs[:80]:
                        try:
                            sz = os.path.getsize(os.path.join(r, fn))
                        except OSError:
                            sz = -1
                        listing.append("%s\t%d" % (os.path.relpath(os.path.join(r, fn), root), sz))
                    if len(listing) > 3000:
                        break
                z.writestr("game/tree.txt", "\n".join(listing))
            except Exception as ex:  # noqa
                z.writestr("game/detect.txt", "error: %s" % ex)
            for rel in ("BepInEx/LogOutput.log", "BepInEx/config/AutoTranslatorConfig.ini",
                        "BepInEx/Translation/ar/Text/_AutoGeneratedTranslations.txt", "doorstop_config.ini"):
                d = tail(os.path.join(root, *rel.split("/")), 60000)  # Unity: سجل الإضافة وإعداداتها وعينة الترجمات
                if d is not None:
                    z.writestr("game/" + rel.replace("/", "__"), d)
            g, base = _renpy_base(root)
            files = []
            if g:
                files += [os.path.join(g, "arabizer_debug.txt")]
            if base:
                files += [os.path.join(base, n) for n in ("traceback.txt", "errors.txt", "log.txt")]
            for p in files:
                d = tail(p, 100000)
                if d is not None:
                    z.writestr("game/" + os.path.basename(p), d)
            if g and entry.get("engine") == "renpy":
                try:  # شاشة الحوار وأنماطها: لفهم مشاكل الاتجاه والمواضع
                    out_l = []
                    for fp in _walk_files(g, {".rpy"})[:400]:
                        if os.path.basename(fp).startswith("zz_arabizer"):
                            continue
                        try:
                            lines = open(fp, encoding="utf-8", errors="replace").read().split("\n")
                        except OSError:
                            continue
                        for i, ln in enumerate(lines):
                            if re.match(r"\s*screen\s+(say|nvl|choice)\b", ln):
                                out_l.append("=== %s:%d" % (os.path.relpath(fp, g), i + 1))
                                out_l += lines[i:i + 45]
                            elif re.search(r"say_dialogue|say_label|namebox|dialogue_(xpos|ypos|width|text_xalign)|"
                                           r"text_align|textalign|config\.rtl|character_id_prefixes", ln):
                                out_l.append("%s:%d: %s" % (os.path.relpath(fp, g), i + 1, ln.strip()[:200]))
                    rpyc = len(_walk_files(g, {".rpyc"}))
                    out_l.insert(0, "rpy files: %d, rpyc files: %d" % (len(_walk_files(g, {".rpy"})), rpyc))
                    z.writestr("game/renpy_screens.txt", "\n".join(out_l)[:400000])
                except Exception as ex:  # noqa
                    z.writestr("game/renpy_screens_error.txt", str(ex))
            if entry.get("engine") == "rpgmaker":
                try:
                    _rpgm_report(z, root)
                except Exception as ex:  # noqa
                    z.writestr("game/rpgm_report_error.txt", str(ex))
            try:
                listing = []
                for n in sorted(os.listdir(root))[:200]:
                    listing.append(n + ("/" if os.path.isdir(os.path.join(root, n)) else ""))
                z.writestr("game/folder_listing.txt", "\n".join(listing))
            except OSError:
                pass
    return out


def _rpgm_report(z, root):
    """لألعاب RPG Maker: قائمة الإضافات وعينات من النصوص التي بقيت بالإنجليزية ومكانها."""
    info = detect_game(root)
    lines = ["detect: engine=%s data_dir=%s" % (info.get("engine"), info.get("data_dir")),
             "run dir (nwjs): %s" % rpgm_app_dir(root)]
    # كل نسخ بيانات اللعبة داخل المجلد (قد توجد أكثر من نسخة: www ونسخة داخل تطبيق الماك)
    datas = []
    for r, dirs, files in os.walk(root):
        depth = r[len(root):].count(os.sep)
        dirs[:] = [d for d in dirs if d not in ("img", "audio", "movies", "fonts", "_arabizer_backup", "save", "icon")] if depth < 7 else []
        if depth <= 3 or "app.nw" in r:
            lines.append("  " * depth + os.path.basename(r) + "/  [" + ", ".join(sorted(files)[:12]) + "]")
        if "System.json" in files:
            datas.append(r)
    for d in datas:
        try:
            sysj = json.load(open(os.path.join(d, "System.json"), encoding="utf-8-sig"))
            lines.append("DATA %s | title=%r | Arabic=%s" % (d, sysj.get("gameTitle"), has_arabic(json.dumps(sysj, ensure_ascii=False))))
        except Exception as ex:  # noqa
            lines.append("DATA %s | error %s" % (d, ex))
        for pjn in ("package.json", os.path.join("..", "package.json"), os.path.join("..", "..", "package.json")):
            pj_ = os.path.normpath(os.path.join(d, pjn))
            if os.path.isfile(pj_):
                lines.append("  package.json %s: %s" % (pj_, open(pj_, encoding="utf-8", errors="replace").read()[:600]))
    z.writestr("game/structure.txt", "\n".join(lines))
    dd = info.get("data_dir") or (datas[0] if datas else None)
    if not dd:
        return
    base = os.path.dirname(dd)
    pj = os.path.join(base, "js", "plugins.js")
    if os.path.isfile(pj):
        t = open(pj, encoding="utf-8", errors="replace").read()
        z.writestr("game/plugins.js", t[:400000])
    # إضافات العرض والحوار (لمعرفة كيف ترسم اللعبة النص)
    pdir = os.path.join(base, "js", "plugins")
    total = 0
    try:
        for n in sorted(os.listdir(pdir)):
            if n.endswith(".js") and re.search(r"convo|choice|message|text|gui|window|title|font|core|menu|dialog|lamb", n, re.I):
                p = os.path.join(pdir, n)
                sz = os.path.getsize(p)
                if total + sz > 4000000:
                    break
                total += sz
                z.write(p, "game/plugins/" + n)
    except OSError:
        pass
    found = []
    latin = re.compile(r"[A-Za-z]{3,}")

    def walk(x, path):
        if len(found) >= 1500:
            return
        if isinstance(x, dict):
            code = x.get("code")
            for k, v in x.items():
                walk(v, path + ("/code%s" % code if code is not None and k == "parameters" else "/" + str(k)))
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, path + "[%d]" % i if len(path) < 120 else path)
        elif isinstance(x, str):
            if latin.search(x) and not has_arabic(x) and len(x.strip()) > 3 and not re.match(r"^[\w./-]+$", x):
                found.append("%s\t%s" % (path, x[:200].replace("\n", "\\n")))
    for d in (datas or [dd]):
        tag = os.path.relpath(d, root)
        for n in sorted(os.listdir(d)):
            if n.endswith(".json"):
                try:
                    walk(json.load(open(os.path.join(d, n), encoding="utf-8-sig")), tag + "/" + n)
                except Exception:  # noqa
                    pass
    z.writestr("game/untranslated_samples.txt", "\n".join(found))
    try:
        z.writestr("game/data_files.txt", "\n".join(sorted(os.listdir(dd))))
        pics = os.path.join(base, "img", "pictures")
        if os.path.isdir(pics):
            z.writestr("game/pictures.txt", "\n".join(sorted(os.listdir(pics))[:800]))
    except OSError:
        pass


def reveal_file(path):
    import subprocess
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        elif os.name == "nt":
            subprocess.Popen(["explorer", "/select,", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])
    except Exception:  # noqa
        pass


def renpy_crash_info(root, since):
    """إن كتبت لعبة Ren'Py تقرير خطأ بعد وقت التشغيل، يعيد (المسار، النص)."""
    _g, base = _renpy_base(root)
    if not base:
        return None
    for n in ("traceback.txt", "errors.txt"):
        p = os.path.join(base, n)
        try:
            if os.path.getmtime(p) >= since - 2:
                return p, open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            pass
    return None


def explain_renpy_error(text):
    """شرح مختصر بالعربية لسبب خطأ Ren'Py. يعيد (من_التعريب؟، الشرح)."""
    lines = [l for l in text.splitlines() if l.strip()]
    last = next((l.strip() for l in reversed(lines) if re.match(r"\s*\w*(Error|Exception)\b", l.strip())), "")
    where = next((l.strip() for l in lines if 'File "game/' in l), "")
    if "zz_arabizer" in text:
        return True, ("الخطأ من ملف التعريب الذي أضافه البرنامج داخل اللعبة.\n"
                      "أوقف التعريب مؤقتاً لتعمل اللعبة، وأرسل التقرير لإصلاحه.")
    if re.search(r"text tag|TextTag|interpolat|KeyError|format|unclosed|Unknown text", text, re.I):
        return None, ("قد يكون السبب جملة مترجمة كسرت رمزاً داخل النص (مثل {b} أو [name]).\n"
                      "جرّب إيقاف التعريب مؤقتاً: إن عملت اللعبة فالمشكلة من الترجمة.\n\n%s\n%s" % (where, last))
    return False, ("يبدو أن الخطأ من اللعبة نفسها وليس من التعريب.\n"
                   "للتأكد: أوقف التعريب مؤقتاً وشغّلها، فإن ظهر نفس الخطأ فهو من اللعبة.\n\n%s\n%s" % (where, last))


def renpy_script_enabled(root):
    g, _b = _renpy_base(root)
    if not g:
        return None
    if os.path.exists(os.path.join(g, "zz_arabizer.rpy")):
        return True
    if os.path.exists(os.path.join(g, "zz_arabizer.rpy.off")):
        return False
    return None


def renpy_set_script(root, enable):
    """إيقاف/إعادة تفعيل ملف التعريب داخل لعبة Ren'Py دون حذف أي ترجمة."""
    g, _b = _renpy_base(root)
    if not g:
        return False
    for ext in (".rpy", ".rpyc"):
        on, off = os.path.join(g, "zz_arabizer" + ext), os.path.join(g, "zz_arabizer" + ext + ".off")
        src, dst = (off, on) if enable else (on, off)
        if os.path.exists(src):
            if os.path.exists(dst):
                os.remove(dst)
            os.replace(src, dst)
    return renpy_script_enabled(root) is bool(enable)


# ---------------- تشغيل ألعاب Ren'Py الخاصة بالويندوز أصلياً عبر Ren'Py SDK المطابق ----------------
def renpy_game_version(base):
    """يقرأ إصدار Ren'Py الذي بُنيت به اللعبة (مثل 8.3.7). يعيد None إن تعذر."""
    if not base:
        return None
    rd = os.path.join(base, "renpy")
    pat3 = re.compile(r"(\d+)\.(\d+)\.(\d+)")
    # 1) vc_version.py في الإصدارات الحديثة: version = '8.3.7.25031702'
    try:
        t = open(os.path.join(rd, "vc_version.py"), encoding="utf-8", errors="replace").read()
        m = re.search(r"""version\s*=\s*['"](\d+\.\d+\.\d+)""", t)
        if m:
            return m.group(1)
    except OSError:
        pass
    # 2) __init__.py: version_tuple = (7, 4, 8, vc_version)
    try:
        t = open(os.path.join(rd, "__init__.py"), encoding="utf-8", errors="replace").read()
        m = re.search(r"version_tuple\s*=\s*\w*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", t)
        if m:
            return ".".join(m.groups())
    except OSError:
        pass
    # 3) ملفات مترجمة فقط (.pyc/.pyo) أو سجلات تشغيل سابقة
    cands = []
    for n in ("vc_version.pyo", "vc_version.pyc", "__init__.pyo", "__init__.pyc"):
        cands.append(os.path.join(rd, n))
    try:
        pc = os.path.join(rd, "__pycache__")
        cands += [os.path.join(pc, n) for n in os.listdir(pc) if n.startswith("vc_version")]
    except OSError:
        pass
    for p in cands:
        try:
            m = re.search(rb"(\d+\.\d+\.\d+)\.\d{3,}", open(p, "rb").read())
            if m:
                return m.group(1).decode()
        except OSError:
            pass
    for n in ("log.txt", "traceback.txt", os.path.join("game", "arabizer_debug.txt")):
        try:
            m = re.search(r"Ren'Py (\d+\.\d+\.\d+)", open(os.path.join(base, n), encoding="utf-8", errors="replace").read(4000))
            if m:
                return m.group(1)
        except OSError:
            pass
    return None


def _renpy_sdk_home(ver):
    return os.path.join(CACHE_DIR, "renpy_sdk", ver)


def find_renpy_sdk(ver):
    """مسار renpy.sh داخل SDK المحمّل لهذا الإصدار، أو None."""
    if not ver:
        return None
    base = _renpy_sdk_home(ver)
    for p in (os.path.join(base, "renpy-%s-sdk" % ver, "renpy.sh"), os.path.join(base, "renpy.sh")):
        if os.path.isfile(p):
            return p
    try:
        for n in os.listdir(base):
            p = os.path.join(base, n, "renpy.sh")
            if os.path.isfile(p):
                return p
    except OSError:
        pass
    return None


def install_renpy_sdk(ver, progress=None, step=print):
    """يحمّل Ren'Py SDK الرسمي لهذا الإصدار (مرة واحدة لكل إصدار، 110 إلى 150 ميغابايت)."""
    import subprocess
    import shutil
    import tarfile
    exts = ["zip", "tar.bz2"] if sys.platform == "darwin" else ["tar.bz2", "zip"]
    err = None
    for ext in exts:
        url = "https://www.renpy.org/dl/%s/renpy-%s-sdk.%s" % (ver, ver, ext)
        try:
            step("⏳ تحميل Ren'Py %s (مرة واحدة لكل الألعاب المبنية بهذا الإصدار)..." % ver)
            arc = download(url, os.path.join(CACHE_DIR, "downloads", os.path.basename(url)), progress)
            dest = _renpy_sdk_home(ver)
            tmp = dest + ".tmp"
            shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp, exist_ok=True)
            step("⏳ فك الضغط...")
            if ext == "zip":
                if sys.platform == "darwin":
                    r = subprocess.run(["/usr/bin/ditto", "-x", "-k", arc, tmp], capture_output=True, timeout=900)
                    if r.returncode != 0:
                        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
                else:
                    import zipfile
                    with zipfile.ZipFile(arc) as z:
                        for zi in z.infolist():
                            z.extract(zi, tmp)
                            mode = (zi.external_attr >> 16) & 0o777
                            if mode:
                                try:
                                    os.chmod(os.path.join(tmp, zi.filename), mode)
                                except OSError:
                                    pass
            else:
                with tarfile.open(arc) as t:
                    try:
                        t.extractall(tmp, filter="tar")
                    except TypeError:
                        t.extractall(tmp)
            if sys.platform == "darwin":
                subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", tmp], capture_output=True, timeout=300)
            shutil.rmtree(dest, ignore_errors=True)
            os.replace(tmp, dest)
            try:
                os.remove(arc)  # الملف المضغوط كبير ولم نعد نحتاجه
            except OSError:
                pass
            sh = find_renpy_sdk(ver)
            if sh:
                for d, _dirs, files in os.walk(os.path.dirname(sh)):
                    if os.sep + "lib" + os.sep in d + os.sep or d == os.path.dirname(sh):
                        for f in files:
                            if f.endswith(".sh") or "." not in f:
                                try:
                                    p = os.path.join(d, f)
                                    os.chmod(p, os.stat(p).st_mode | 0o111)
                                except OSError:
                                    pass
                return sh
            err = "لم أجد renpy.sh بعد فك الضغط"
        except Exception as e:  # noqa
            err = str(e)
    raise RuntimeError("تعذر تحميل Ren'Py %s: %s" % (ver, err))


def renpy_native_plan(root):
    """إن كانت لعبة Ren'Py بلا نسخة لهذا النظام، يعيد (مجلد اللعبة الأساسي، الإصدار)."""
    if os.name == "nt":
        return None
    g = find_renpy_game_dir(root)
    if not g:
        return None
    base = os.path.dirname(g)
    if ".app" + os.sep in base + os.sep:
        return None  # نسخة ماك أصلية
    ver = renpy_game_version(base)
    return (base, ver) if ver else None


def rosetta_ok():
    import platform
    if sys.platform != "darwin" or platform.machine() != "arm64":
        return True
    return _run(["/usr/bin/arch", "-x86_64", "/usr/bin/true"], 20)[0] == 0


def install_rosetta(progress=None, step=print):
    step("⏳ تثبيت Rosetta 2 من Apple (سيطلب النظام كلمة المرور)...")
    _admin_sh("/usr/sbin/softwareupdate --install-rosetta --agree-to-license")
    if not rosetta_ok():
        raise RuntimeError("تعذر تثبيت Rosetta 2")
    return True


def run_renpy_sdk(base, sh):
    import subprocess
    logp = os.path.join(CACHE_DIR, "logs", "renpysdk_%s.log" % re.sub(r"\W+", "_", os.path.basename(base))[:60])
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    lf.write("$ bash %s %s\n" % (sh, base))
    lf.flush()
    p = subprocess.Popen(["bash", sh, base], cwd=os.path.dirname(sh), stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p


NO_RUNNER_MSG = ("هذه لعبة ويندوز، وتحتاج برنامجاً يشغّل ألعاب ويندوز على هذا الجهاز.\n\n"
                 "ثبّت واحداً من هذه ثم اضغط «تشغيل» مرة أخرى، والبرنامج سيستخدمه تلقائياً:\n"
                 "• GameHub (مجاني)\n• CrossOver (مدفوع، الأكثر توافقاً)\n• Wine\n\n"
                 "أو اختر أي تطبيق آخر من الإعدادات ← «ألعاب ويندوز على ماك/لينكس».")


def launch_game(entry):
    """يشغّل اللعبة. يعيد (Popen أو None, رسالة خطأ أو None)."""
    import subprocess
    how = find_launch(entry)
    if not how:
        return None, "لم أجد ملف تشغيل لهذه اللعبة. اختر «تغيير ملف التشغيل» من قائمة ⋯ وحدده يدوياً."
    k, t = how["kind"], how["target"]
    try:
        if k == "gamehub":
            gamehub_launch(t)
            return None, None
        if k == "steam":
            url = "steam://rungameid/%s" % t
            if os.name == "nt":
                os.startfile(url)  # noqa
            elif sys.platform == "darwin":
                subprocess.Popen(["open", url])
            else:
                subprocess.Popen(["xdg-open", url])
            return None, None
        cwd = os.path.dirname(t)
        if k == "open":  # يُفتح بالمشغّل المرتبط بالملف (QSP Player / Quest Navigator / qSpider)
            if os.name == "nt":
                os.startfile(t)  # noqa
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", t])
            return None, None
        if k == "app":
            return subprocess.Popen(["open", "-W", t]), None
        if k == "exe":
            return subprocess.Popen([t], cwd=cwd), None
        if k == "renpy_sdk":
            sh = find_renpy_sdk(how.get("ver"))
            if not sh:
                return None, "NEED_RENPY_SDK:" + how.get("ver", "")
            if _ver_tuple(how.get("ver", "8"))[0] < 8 and not rosetta_ok():
                return None, "NEED_ROSETTA"  # Ren'Py 7 على الماك مبني لمعالجات Intel
            return run_renpy_sdk(t, sh), None
        if k == "qnav":
            nw = find_nwjs()
            if not nw:
                return None, "NEED_NWJS"
            try:
                return run_qnav(t, how["qsp"], nw), None
            except Exception as e:  # noqa
                return None, "تعذر تجهيز مشغّل Quest Navigator: %s" % friendly_error(e)
        if k == "qspider":
            exe = find_qspider()
            if not exe:
                return None, "NEED_QSPIDER"
            return run_qspider(t, exe), None
        if k == "mkxpz":
            exe = find_mkxpz()
            if not exe:
                return None, "NEED_MKXPZ"
            v = how.get("ver") or 3
            if rgss_needs_rtp(t, v) and not find_rtp(v):
                return None, "NEED_RTP"
            return run_mkxpz(t, v, exe), None
        if k == "nwjs":
            nw = find_nwjs()
            if not nw:
                return None, "NEED_NWJS"
            return run_nwjs(t, nw), None
        if k == "win":
            c = load_cfg()
            pref = entry.get("runner") or c.get("win_runner", "")
            if pref == "auto":  # إعداد قديم
                pref = ""
            rk, tool = pick_runner(pref, entry.get("runner_app") or c.get("win_runner_app"))
            if not rk:
                return None, NEED_RUNNER
            return run_windows_exe(t, rk, tool, entry.get("path")), None
        if k in ("sh", "bin"):
            try:
                os.chmod(t, os.stat(t).st_mode | 0o111)
            except OSError:
                pass
            return subprocess.Popen(["bash", t] if k == "sh" else [t], cwd=cwd), None
    except OSError as e:
        if getattr(e, "errno", None) == 86 or "bad cpu" in str(e).lower():
            return None, "WINE_ROSETTA"
        return None, "تعذر تشغيل اللعبة: %s" % e
    except Exception as e:  # noqa
        return None, "تعذر تشغيل اللعبة: %s" % e
    return None, "طريقة تشغيل غير معروفة"


def fmt_playtime(sec):
    sec = int(sec or 0)
    if sec < 60:
        return ""
    if sec < 3600:
        return "%d دقيقة لعب" % (sec // 60)
    return "%.1f ساعة لعب" % (sec / 3600.0)


# ---------------- Unity: قراءة/حفظ ترجمات XUnity من المحرر ----------------
def _xunity_files(root):
    tdir = os.path.join(root, "BepInEx", "Translation")
    if not os.path.isdir(tdir):
        return []
    return [p for p in _walk_files(tdir, {".txt"}) if os.sep + "Text" + os.sep in p or "/Text/" in p]


def _live_memory():
    try:
        return json.load(open(os.path.join(CACHE_DIR, "live_memory.json"), encoding="utf-8"))
    except Exception:  # noqa
        return {}


def unity_load(info):
    keys = []
    for p in _xunity_files(info["root"]):
        txt, _ = _read_text(p)
        for line in txt.splitlines():
            kv = KvHandler._split(line)
            if kv:
                k = kv[0].replace("\\=", "=").replace("\\n", "\n")
                if looks_translatable(k) and k not in keys:
                    keys.append(k)
    live = _live_memory()
    mem = {k: live[k] for k in keys if live.get(k)}
    return keys, mem


def unity_save(info, mem, wrap=0, log=print):
    n = 0
    for p in _xunity_files(info["root"]):
        txt, bom = _read_text(p)
        lines = txt.splitlines()
        for i, line in enumerate(lines):
            kv = KvHandler._split(line)
            if not kv:
                continue
            k = kv[0].replace("\\=", "=").replace("\\n", "\n")
            if mem.get(k):
                lines[i] = kv[0] + "=" + arabize(mem[k], "reshape_reverse", wrap).replace("\n", "\\n")
                n += 1
        _write_text(p, "\n".join(lines) + "\n", bom)
    live = _live_memory()
    live.update({k: v for k, v in mem.items() if v})
    try:
        json.dump(live, open(os.path.join(CACHE_DIR, "live_memory.json"), "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:  # noqa
        pass
    log("حُفظت %d ترجمة في ملفات XUnity (اضغط Alt+R داخل اللعبة لإعادة تحميلها)" % n)
    return n


def _unity_tips(u):
    how = "شغّل اللعبة بشكل عادي"
    if u["platform"] in ("mac", "linux"):
        how = "شغّل اللعبة عبر الملف run_bepinex.sh الموجود في مجلدها"
    msg = ("1) %s.\n2) اترك هذا البرنامج مفتوحاً أثناء اللعب.\n\n"
           "ستتحول النصوص إلى العربية تلقائياً عند ظهورها، مع خط عربي.\n"
           "النصوص المترجمة تُحفظ داخل اللعبة، فلن تحتاج البرنامج لها مرة أخرى." % how)
    if u["il2cpp"]:
        msg += "\n\nأول تشغيل للعبة سيكون أبطأ من المعتاد (دقيقة أو أكثر) لأن الإضافة تجهّز نفسها."
    if sys.platform == "darwin" and u["platform"] == "win":
        msg += ("\n\nهذه نسخة ويندوز: عند ضغط «تشغيل» في المكتبة ستختار التطبيق الذي يشغّلها (GameHub أو CrossOver أو Wine...).\n"
                "مع CrossOver وWine يضبط البرنامج تشغيل إضافة التعريب تلقائياً. أما GameHub فإن لم يظهر التعريب فيه،\n"
                "فعّل في إعدادات اللعبة داخل GameHub خيار DLL override لـ winhttp (n,b) أو جرّب CrossOver/Wine.")
    if IS_LINUX and u["platform"] == "win":
        msg += ("\n\nأنت على لينكس / Steam Deck (Proton): في Steam افتح خصائص اللعبة ← خيارات الإطلاق، والصق:\n"
                'WINEDLLOVERRIDES="winhttp=n,b" %command%')
    return msg


# ---------------- التعريب بضغطة واحدة ----------------
def arabize_game(folder, cfg, cb):
    """ينفّذ التعريب الكامل ويعيد dict: ok, title, message, info, proj."""
    wrap, strip = cfg_wrap(cfg), bool(cfg.get("strip"))
    cb.stage(0)
    cb.status("جاري فحص اللعبة...")
    info = detect_game(folder)
    cb.log("المحرك المكتشف: %s" % info["label"])

    def done_result(proj, title, message):
        total = len(proj.sources()) if proj else 0
        done = sum(1 for s in proj.sources() if proj.memory.get(s)) if proj else 0
        lib_update(info, total, done)
        try:
            chk = verify_game(info["root"], proj)
            if chk:
                message = message + "\n\n🩺 فحص السلامة:\n" + verify_summary(chk)
        except Exception as e:  # noqa
            cb.log("تعذر فحص السلامة: %s" % e)
        cb.stage(4)
        cb.progress(1, 1)
        return {"ok": True, "title": title, "message": message, "info": info, "proj": proj,
                "total": total, "done": done}

    # ---------- Unity ----------
    if info["engine"] == "unity":
        cb.stage(1)
        cb.status("جاري تثبيت إضافات التعريب والخط العربي في اللعبة...")
        u = install_unity_mod(info["root"], cb.log, cb.progress, cfg.get("source_lang", "en"))
        keys, mem = unity_load(info)
        proj = Project()
        proj.files = [{"path": info["root"], "root": info["root"], "handler": None,
                       "entries": [(str(i), k) for i, k in enumerate(keys)]}]
        proj.memory = mem
        if proj.missing():
            cb.stage(2)
            translate_project(proj, cfg, cb, draft_root=info["root"])
            cb.stage(3)
            unity_save(info, proj.memory, wrap, cb.log)
        return done_result(proj, "✔ تم تجهيز اللعبة للتعريب!", _unity_tips(u))

    # ---------- Ren'Py ----------
    if info["engine"] == "renpy":
        cb.stage(1)
        old = find_backups(info["root"])
        mem = renpy_load_memory(info, old)
        if old:
            cb.status("إصلاح تعريب سابق: استرجاع ملفات اللعبة الأصلية...")
            cb.log("استُرجع %d ملف أصلي من تعريب سابق" % restore_original(info["root"]))
        cb.status("جاري استخراج نصوص اللعبة (بدون تعديل أي ملف)...")
        texts = renpy_extract(info["game_dir"], cb.log)
        cb.log("Ren'Py — %d نص للحوار والواجهة" % len(texts))
        proj = Project()
        proj.files = [{"path": info["game_dir"], "root": info["root"], "handler": None,
                       "entries": [(str(i), t) for i, t in enumerate(texts)]}]
        proj.memory = mem
        cb.stage(2)
        ensure_names(info, proj, cfg, cb)
        translate_project(proj, cfg, cb, draft_root=info["root"])
        cb.stage(3)
        renpy_install(info, proj.memory, cb.log)
        if not texts:
            return done_result(proj, "✔ تم تجهيز اللعبة!",
                               "نصوص هذه اللعبة مضغوطة، لذلك ستُترجم أثناء اللعب:\n"
                               "شغّل اللعبة واترك هذا البرنامج مفتوحاً، وكل جملة تظهر ستتحول للعربية وتُحفظ.")
        done = sum(1 for t in texts if proj.memory.get(t))
        return done_result(proj, "✔ تم تعريب اللعبة!",
                           "النصوص المترجمة: %d من %d\n\n"
                           "لم يُعدَّل أي ملف من ملفات اللعبة؛ أُضيف ملفان صغيران فقط داخل مجلد game.\n"
                           "اترك هذا البرنامج مفتوحاً أثناء اللعب لتُترجم أي نصوص إضافية تلقائياً." % (done, len(texts)))

    # ---------- بقية المحركات (تعديل مع نسخة احتياطية) ----------
    if not info["files"]:
        return {"ok": False, "title": "لم يُعثر على نصوص قابلة للتعريب", "info": info, "proj": None,
                "message": info["note"] or "لم أجد ملفات نصوص في هذا المجلد. تأكد أنك اخترت مجلد اللعبة الرئيسي."}
    cb.stage(1)
    cb.status("تم اكتشاف %s — جاري استخراج النصوص..." % info["label"])
    proj = prepare_in_place(info, cb.log)
    if not proj.files:
        return {"ok": False, "title": "لا توجد نصوص", "info": info, "proj": None,
                "message": "الملفات موجودة لكن لا تحتوي نصوصاً قابلة للترجمة."}
    cb.stage(2)
    ensure_names(info, proj, cfg, cb)
    translate_project(proj, cfg, cb, draft_root=info["root"])
    cb.stage(3)
    cb.status("جاري تطبيق التعريب على اللعبة...")
    mode = game_mode(info)
    wrap = game_wrap(info, cfg)
    n = finish_in_place(info, proj, mode, wrap, strip, cb.log)
    total = len(proj.sources())
    done = sum(1 for s in proj.sources() if proj.memory.get(s))
    msg = ("المحرك: %s\nالملفات المعدّلة: %d\nالنصوص المترجمة: %d من %d\n\n"
           "شغّل اللعبة الآن. الأصل محفوظ، وللتراجع اضغط «استرجاع الأصل»." % (info["label"], n, done, total))
    if done < total:
        msg += "\n\nبعض النصوص لم تُترجم. اضغط «متابعة» على اللعبة في المكتبة لإكمالها."
    return done_result(proj, "✔ تم تعريب اللعبة!", msg)


def load_project(folder, cb=None):
    """يحمّل نصوص وترجمات لعبة سبق تعريبها لعرضها في المحرر (بدون ترجمة)."""
    cb = cb or Callbacks()
    info = detect_game(folder)
    proj = Project()
    if info["engine"] == "unity":
        keys, mem = unity_load(info)
        proj.files = [{"path": info["root"], "root": info["root"], "handler": None,
                       "entries": [(str(i), k) for i, k in enumerate(keys)]}]
        proj.memory = mem
    elif info["engine"] == "renpy":
        texts = renpy_extract(info["game_dir"])
        proj.files = [{"path": info["game_dir"], "root": info["root"], "handler": None,
                       "entries": [(str(i), t) for i, t in enumerate(texts)]}]
        proj.memory = renpy_load_memory(info)
    elif info["files"]:
        proj = prepare_in_place(info, cb.log)
    return info, proj


AUTO_WRAP = {"rpgmaker": 40, "rgss": 36}  # طول السطر التقريبي في نافذة الحوار (حرف) لكل محرك


def cfg_wrap(cfg):
    """طول السطر العام: أقل من 12 حرفاً يعني قيمة تغيّرت بالخطأ، فنعاملها كـ «تلقائي»."""
    try:
        w = int(cfg.get("wrap") or 0)
    except (TypeError, ValueError):
        return 0
    return w if w >= 12 else 0


def game_wrap(info, cfg):
    """طول السطر لتقسيم النص العربي: اختيار اللعبة (‎-1‎ = بلا تقسيم) ← الإعداد العام ← تلقائي حسب المحرك."""
    e = lib_get(info.get("root", "")) or {}
    try:
        w = int(e.get("wrap") or 0)
    except (TypeError, ValueError):
        w = 0
    # أقل من 12 حرفاً ليس طول سطر حقيقياً (غالباً تغيّر بالخطأ بتمرير العجلة فوق الخانة): يقطع كل كلمة في سطر
    if w >= 12:
        return w
    if w < 0:
        return 0
    if int(cfg.get("wrap") or 0) >= 12:
        return int(cfg["wrap"])
    return AUTO_WRAP.get(info.get("engine"), 0) if cfg.get("auto_wrap", True) else 0


def game_mode(info):
    """طريقة معالجة العربي لهذه اللعبة: اختيار المستخدم إن وُجد، وإلا الافتراضي للمحرك."""
    e = lib_get(info.get("root", "")) or {}
    m = e.get("ar_mode")
    return m if m in MODES else (ENGINE_PRESETS[info["engine"]][1] or "reshape_reverse")


def save_project(info, proj, cfg, cb=None):
    """يحفظ تعديلات المحرر على اللعبة حسب نوع المحرك."""
    cb = cb or Callbacks()
    wrap, strip = game_wrap(info, cfg), bool(cfg.get("strip"))
    if info["engine"] == "renpy":
        renpy_install(info, proj.memory, cb.log)
    elif info["engine"] == "unity":
        unity_save(info, proj.memory, wrap, cb.log)
    elif proj.in_place():
        finish_in_place(info, proj, game_mode(info), game_wrap(info, cfg), strip, cb.log)
    else:
        raise RuntimeError("لا توجد لعبة محددة للحفظ عليها")
    total = len(proj.sources())
    lib_update(info, total, sum(1 for s in proj.sources() if proj.memory.get(s)))


# ---------------- فحص سلامة التعريب ----------------
def _codes(s):
    return sorted(m.group(0).lower() for m in TOKEN_RE.finditer(s or ""))


def verify_game(root, proj=None):
    """يفحص التعريب دون تشغيل اللعبة. يعيد قائمة (الحالة ok|warn|bad، الرسالة)."""
    out = []
    add = lambda st, msg: out.append((st, msg))  # noqa
    try:
        info = detect_game(root)
    except Exception as e:  # noqa
        return [("bad", "تعذر فحص مجلد اللعبة: %s" % e)]
    eng = info.get("engine")
    if proj is not None:
        srcs = proj.sources()
        miss = [x for x in srcs if not proj.memory.get(x)]
        if srcs:
            add("ok" if not miss else "warn",
                "كل النصوص مترجمة (%d)" % len(srcs) if not miss else
                "%d نص من %d لم يُترجم بعد (اضغط «متابعة التعريب»)" % (len(miss), len(srcs)))
        lost = [x for x in srcs if proj.memory.get(x) and _codes(x) != _codes(proj.memory[x])]
        if lost:
            add("warn", "%d ترجمة تختلف رموزها عن الأصل (ألوان أو متغيرات)، مثل: «%s»" % (len(lost), lost[0][:60]))
        elif srcs:
            add("ok", "رموز الألوان والمتغيرات سليمة في كل الترجمات")
    if eng == "rpgmaker":
        bad = []
        for p in info.get("files", []):
            try:
                json.load(open(p, encoding="utf-8-sig"))
            except Exception:  # noqa
                bad.append(os.path.basename(p))
        add("bad" if bad else "ok", ("ملفات بيانات تالفة: " + "، ".join(bad[:5])) if bad else
            "ملفات بيانات اللعبة سليمة (عددها %d)" % len(info.get("files", [])))
        bases = [os.path.dirname(d) for d in (info.get("data_dirs") or [info.get("data_dir") or ""])]
        fonts_ok = all(os.path.isfile(os.path.join(b, "fonts", ARABIC_FONT_NAME)) for b in bases)
        add("ok" if fonts_ok else "warn", "الخط العربي مثبت في اللعبة" if fonts_ok else
            "الخط العربي غير مثبت: قد تظهر مربعات بدل الحروف (أعد التعريب مع اتصال بالإنترنت)")
        if len(bases) > 1:
            add("ok", "عُرّبت كل نسخ بيانات اللعبة (%d نسخ)" % len(bases))
        for base in bases:
            if os.path.isfile(os.path.join(base, "js", "rmmz_core.js")):
                try:
                    reg = "Arabizer_NoAutoRTL" in open(os.path.join(base, "js", "plugins.js"), encoding="utf-8").read()
                except OSError:
                    reg = False
                ok = reg and os.path.isfile(os.path.join(base, "js", "plugins", "Arabizer_NoAutoRTL.js"))
                add("ok" if ok else "bad", "RPG Maker MZ: منع العكس المزدوج للعربية مفعّل" if ok else
                    "RPG Maker MZ: إضافة منع العكس غير مثبتة، سيظهر النص معكوساً (اضغط «متابعة التعريب / تحديث»)")
    elif eng == "renpy":
        g = info.get("game_dir")
        sp = os.path.join(g, "zz_arabizer.rpy") if g else ""
        if not sp or not os.path.isfile(sp):
            add("warn" if os.path.isfile(sp + ".off") else "bad",
                "التعريب موقوف مؤقتاً في هذه اللعبة" if os.path.isfile(sp + ".off") else "ملف التعريب غير موجود داخل اللعبة")
        else:
            t = open(sp, encoding="utf-8").read()
            add("ok" if ("Arabizer %s |" % VERSION) in t else "warn",
                "ملف التعريب داخل اللعبة محدَّث" if ("Arabizer %s |" % VERSION) in t else
                "ملف التعريب داخل اللعبة قديم (يتحدث تلقائياً عند فتح البرنامج)")
            errs = []
            for bl in re.findall(r"init -?\d+ python:\n((?:    .*\n|\n)+)", t):
                try:
                    import textwrap
                    compile(textwrap.dedent(bl), "zz_arabizer.rpy", "exec")
                except SyntaxError as e:
                    errs.append(str(e))
            add("bad" if errs else "ok", ("خطأ في ملف التعريب: " + errs[0]) if errs else "ملف التعريب سليم برمجياً")
            try:
                n = len(json.load(open(os.path.join(g, "arabizer_ar.json"), encoding="utf-8")))
                add("ok", "ملف الترجمات سليم (%d جملة)" % n)
            except Exception:  # noqa
                add("bad", "ملف الترجمات داخل اللعبة تالف أو مفقود")
            fonts = [f for f in ("arabizer_font.ttf", "arabizer_font_bold.ttf") if os.path.isfile(os.path.join(g, f))]
            add("ok" if fonts else "bad", "الخط العربي موجود داخل اللعبة" if fonts else "الخط العربي مفقود: ستظهر مربعات")
            r = renpy_crash_info(root, os.path.getmtime(sp))
            if r:
                ours, why = explain_renpy_error(r[1])
                add("bad" if ours else "warn", "آخر تشغيل انتهى بخطأ: " + why.split("\n")[0])
    elif eng == "unity":
        r_ = info.get("root")
        has = os.path.isdir(os.path.join(r_, "BepInEx"))
        add("ok" if has else "bad", "إضافة التعريب (BepInEx) مثبتة" if has else "إضافة التعريب غير مثبتة")
        if has and os.name != "nt" and os.path.isfile(os.path.join(r_, "winhttp.dll")):
            add("ok", "إعداد تشغيل الإضافة عبر Wine موجود")
    if drafts_load(root):
        add("warn", "%d نص بترجمة سريعة، ونموذجك المحلي يحسّنها في الخلفية" % len(drafts_load(root)))
    return out


def verify_summary(items):
    icon = {"ok": "✔", "warn": "⚠", "bad": "✘"}
    return "\n".join("%s %s" % (icon.get(st, "•"), msg) for st, msg in items)


AI_KINDS = ("anthropic", "oai")


def cfg_for_provider(cfg, p):
    """نسخة من الإعدادات تستخدم خدمة p بمفتاحها ونموذجها المحفوظين."""
    snap = dict(cfg)
    snap["provider"] = p
    snap["api_key"] = ((cfg.get("keys") or {}).get(p) or "").strip()
    snap["model"] = ((cfg.get("models") or {}).get(p) or provider_spec(p).get("model", "") or "").strip()
    snap["base_url"] = ((cfg.get("bases") or {}).get(p) or provider_spec(p).get("base", "") or "").strip()
    return snap


def ai_providers_ready(cfg):
    """خدمات الذكاء الاصطناعي التي لها مفتاح محفوظ (أو محلية مفعّلة)، الحالية أولاً."""
    out = []
    keys = cfg.get("keys") or {}
    for p, sp in PROVIDER_SPECS.items():
        if sp["kind"] not in AI_KINDS:
            continue
        if sp["key"] and not (keys.get(p) or "").strip():
            continue
        if not sp["key"] and p not in ("ollama", "lmstudio"):
            continue
        if not sp["key"] and cfg.get("provider") != p:
            continue  # المحلية فقط إن كانت هي المختارة (أي أنها مثبتة ومجرّبة)
        out.append(p)
    cur = cfg.get("provider")
    out.sort(key=lambda p: p != cur)
    return out


def refine_game(root, cfg, cb, stop, chunk=40, save_every=100):
    """يحسّن الترجمات السريعة بالنموذج المحلي على دفعات، ويحفظها في اللعبة كل فترة. يعيد عدد ما حُسّن."""
    drafts = drafts_load(root)
    if not drafts:
        return 0
    quiet = Callbacks(log=lambda m: None, status=lambda m: None)
    info, proj = load_project(root, quiet)
    have = set(proj.sources())
    # بترتيب ظهورها في اللعبة (لا أبجدياً): كل دفعة مقطع متصل، فيفهم النموذج السياق والمتكلم
    todo = [s for s in dict.fromkeys(proj.sources()) if s in drafts]
    drafts &= have
    ep = (lib_get(root) or {}).get("refine_provider")
    if ep:
        cfg = cfg_for_provider(cfg, ep)
    tr = make_translator(cfg, root)
    done, since, improved = 0, 0, 0
    for i in range(0, len(todo), chunk):
        if stop.is_set():
            break
        batch = todo[i:i + chunk]
        res, errs = tr.translate(batch, stop=stop)
        if stop.is_set() and not res:
            break
        if stop.is_set() or _refine_blocked(root):
            break  # أُوقف أو أُزيل التعريب: لا نكتب شيئاً في ملفات اللعبة
        proj.memory.update(res)
        drafts -= set(res)
        drafts -= set(s for s, _ in errs)  # ما فشل يبقى بالترجمة السريعة
        done += len(batch)
        since += len(res)
        improved += len(res)
        cb.progress(done, len(todo))
        if since >= save_every and not _refine_blocked(root):
            save_project(info, proj, cfg, quiet)
            drafts_save(root, drafts)
            since = 0
    if since and not stop.is_set() and not _refine_blocked(root):
        save_project(info, proj, cfg, quiet)
    if not _refine_blocked(root):
        drafts_save(root, drafts)
        if not drafts and ep:
            lib_set(root, refine_provider=None)
    return improved


def _refine_blocked(root):
    """لا يُحسَّن ولا يُكتب في لعبة أُزيل تعريبها."""
    e = lib_get(root) or {}
    return bool(e.get("restored"))


# =====================================================================
# 8) سطر الأوامر
# =====================================================================
def cli(argv):
    ap = argparse.ArgumentParser(prog="arabizer", description=APP_NAME)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("gui", help="فتح الواجهة الرسومية")
    fx = sub.add_parser("fix", help="معالجة نص عربي جاهز (ربط + عكس)")
    fx.add_argument("text")
    fx.add_argument("--mode", default="reshape_reverse", choices=list(MODES))
    fx.add_argument("--wrap", type=int, default=0)
    r = sub.add_parser("run", help="تعريب ملفات أو مجلد لعبة")
    r.add_argument("inputs", nargs="+")
    r.add_argument("-o", "--out", default="arabized_output", help="مجلد الإخراج (لا تُعدَّل الملفات الأصلية)")
    r.add_argument("--engine", default="unity", choices=list(ENGINE_PRESETS))
    r.add_argument("--mode", choices=list(MODES), help="يتجاوز إعداد المحرك")
    r.add_argument("--wrap", type=int, default=0, help="عدد الأحرف قبل كسر السطر (0 = بدون)")
    r.add_argument("--strip-harakat", action="store_true")
    r.add_argument("--provider", default="none", choices=["none"] + list(PROVIDER_SPECS))
    r.add_argument("--region", default="", help="منطقة Azure Translator")
    r.add_argument("--api-key", default=os.environ.get("ARABIZER_API_KEY", ""))
    r.add_argument("--model", default="")
    r.add_argument("--base-url", default="", help="لخدمات متوافقة مع OpenAI مثل http://localhost:11434/v1")
    r.add_argument("--source-lang", default="auto")
    r.add_argument("--notes", default="", help="سياق اللعبة أو مسرد مصطلحات")
    r.add_argument("--memory", help="ملف ذاكرة الترجمة .json (يُقرأ ويُحفظ)")
    r.add_argument("--export-csv", help="تصدير النصوص لملف CSV للترجمة اليدوية ثم الخروج")
    r.add_argument("--import-csv", help="استيراد ترجمات من CSV (original,arabic)")
    a = ap.parse_args(argv)

    if a.cmd == "fix":
        print(arabize(a.text, a.mode, a.wrap))
        return 0
    if a.cmd != "run":
        return gui()
    proj = Project()
    proj.add(a.inputs)
    if not proj.files:
        print("لم يُعثر على نصوص قابلة للترجمة.")
        return 1
    if a.memory and os.path.exists(a.memory):
        proj.load_memory(a.memory)
    if a.import_csv:
        print("استُورد %d ترجمة" % proj.import_csv(a.import_csv))
    if a.export_csv:
        proj.export_csv(a.export_csv)
        print("صُدِّر %d نص إلى %s" % (len(proj.sources()), a.export_csv))
        return 0
    if a.provider != "none":
        miss = proj.missing()
        print("ترجمة %d نص عبر %s ..." % (len(miss), a.provider))
        t = Translator(a.provider, a.api_key, a.model, a.base_url, a.source_lang, a.notes, region=a.region)
        res, errs = t.translate(miss, progress=lambda d, n: print("\r  %d/%d" % (d, n), end="", flush=True))
        print()
        proj.memory.update(res)
        for s, e in errs[:10]:
            print("  خطأ:", s[:40], "→", e)
        if a.memory:
            proj.save_memory(a.memory)
    mode = a.mode or ENGINE_PRESETS[a.engine][1] or "reshape_reverse"
    n = proj.export(a.out, mode, a.wrap, a.strip_harakat)
    print("تم: %d ملف في %s" % (n, os.path.abspath(a.out)))
    return 0


# =====================================================================
# 9) الواجهة الرسومية
# =====================================================================
IS_LINUX = sys.platform.startswith("linux")


def _disp(s):
    """Tk على لينكس لا يربط الحروف العربية، فنعالجها للعرض فقط."""
    s = (s or "").replace("\n", " ⏎ ")
    return arabize(s, "reshape_reverse") if IS_LINUX and has_arabic(s) else s


def _dispm(s):
    if not IS_LINUX:
        return s
    return "\n".join(arabize(l, "reshape_reverse") if has_arabic(l) else l for l in (s or "").split("\n"))


def tk_gui():
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
        import tkinter.font as tkfont
    except ImportError:
        print("Tkinter غير متوفر. استخدم ملف التشغيل Start-* ليثبّت كل شيء تلقائياً.")
        return 1

    class _MB:
        def __getattr__(self, n):
            f = getattr(messagebox, n)
            return lambda title, msg, **kw: f(_dispm(title), _dispm(msg), **kw)
    mb = _MB()

    cfg_path = os.path.join(os.path.expanduser("~"), ".game_arabizer.json")
    try:
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:  # noqa
        cfg = {}

    root = tk.Tk()
    root.title(_disp(APP_NAME) + "  v" + VERSION)
    root.geometry("1150x780")
    root.minsize(900, 600)
    try:
        st = ttk.Style()
        st.theme_use("clam")
        base = tkfont.nametofont("TkDefaultFont")
        base.configure(size=11)
        tkfont.nametofont("TkTextFont").configure(size=11)
        st.configure("Big.TButton", font=(base.actual("family"), 15, "bold"), padding=(18, 12))
        st.configure("Title.TLabel", font=(base.actual("family"), 18, "bold"))
        st.configure("Treeview", rowheight=26)
    except Exception:  # noqa
        pass

    state = {"proj": Project(), "info": None}
    q = queue.Queue()
    stop_evt = threading.Event()
    busy = [False]

    V = {k: tk.StringVar(value=cfg.get(k, d)) for k, d in [
        ("provider", "google"), ("api_key", ""), ("model", ""), ("base_url", ""), ("source_lang", "auto"),
        ("engine", ENGINE_PRESETS["unity"][0]), ("mode", MODES["reshape_reverse"]), ("filter", "")]}
    wrap_var = tk.IntVar(value=cfg.get("wrap", 0))
    strip_var = tk.BooleanVar(value=cfg.get("strip", False))
    status = tk.StringVar(value=_disp("اختر مجلد اللعبة وسيتولى البرنامج الباقي: كشف المحرك، الترجمة، والتطبيق."))

    def L(parent, text, **kw):
        return ttk.Label(parent, text=_disp(text), **kw)

    # ================= الجزء العلوي: التعريب بضغطة =================
    hero = ttk.Frame(root, padding=(16, 12))
    hero.pack(fill="x")
    L(hero, "🎮 معرّب الألعاب", style="Title.TLabel").pack(side="right")
    hb = ttk.Frame(hero)
    hb.pack(side="left")
    main_btn = ttk.Button(hb, text=_disp("عرّب لعبة الآن"), style="Big.TButton")
    main_btn.pack(side="right", padx=6)
    restore_btn = ttk.Button(hb, text=_disp("↩ استرجاع الأصل"))
    restore_btn.pack(side="right", padx=6)
    stop_btn = ttk.Button(hb, text=_disp("⏹ إيقاف"), command=stop_evt.set)
    stop_btn.pack(side="right", padx=6)

    sf = ttk.Frame(root, padding=(16, 0))
    sf.pack(fill="x")
    ttk.Label(sf, textvariable=status, anchor="e").pack(fill="x")
    pb = ttk.Progressbar(sf, mode="determinate")
    pb.pack(fill="x", pady=4)

    # ================= خيارات الترجمة (مختصرة) =================
    opt = ttk.Frame(root, padding=(16, 4))
    opt.pack(fill="x")
    prov_names = {"google": "Google (مجاني)", "anthropic": "Claude (أفضل جودة)", "openai": "OpenAI / Ollama / DeepSeek"}
    prov_show = tk.StringVar(value=_disp(prov_names.get(V["provider"].get(), "Google (مجاني)")))
    L(opt, "الترجمة عبر:").pack(side="right")
    pc = ttk.Combobox(opt, textvariable=prov_show, state="readonly", width=26,
                      values=[_disp(v) for v in prov_names.values()])
    pc.pack(side="right", padx=6)
    key_lbl = L(opt, "مفتاح API:")
    key_ent = ttk.Entry(opt, textvariable=V["api_key"], show="•", width=34)
    adv_shown = tk.BooleanVar(value=False)
    adv_btn = ttk.Checkbutton(opt, text=_disp("إعدادات متقدمة"), variable=adv_shown)
    adv_btn.pack(side="left")

    def on_prov(*_):
        for k, v in prov_names.items():
            if _disp(v) == prov_show.get():
                V["provider"].set(k)
        if V["provider"].get() == "google":
            key_lbl.pack_forget()
            key_ent.pack_forget()
        else:
            key_lbl.pack(side="right", padx=(12, 0))
            key_ent.pack(side="right", padx=6)
    pc.bind("<<ComboboxSelected>>", on_prov)
    on_prov()

    # ================= إعدادات متقدمة (مخفية) =================
    adv = ttk.LabelFrame(root, text=_disp("إعدادات متقدمة"), padding=8)

    def arow(r, c, label, w):
        L(adv, label).grid(row=r, column=c * 2 + 1, sticky="e", padx=4, pady=3)
        w.grid(row=r, column=c * 2, sticky="we", padx=4, pady=3)
    for c in (0, 2, 4):
        adv.columnconfigure(c, weight=1)
    eng_cb = ttk.Combobox(adv, textvariable=V["engine"], state="readonly", values=[v[0] for v in ENGINE_PRESETS.values()])
    arow(0, 2, "المحرك:", eng_cb)
    mode_cb = ttk.Combobox(adv, textvariable=V["mode"], state="readonly", values=list(MODES.values()), width=40)
    arow(0, 1, "معالجة العربية:", mode_cb)
    wf = ttk.Frame(adv)
    ttk.Spinbox(wf, from_=0, to=200, width=5, textvariable=wrap_var).pack(side="right")
    ttk.Checkbutton(wf, text=_disp("حذف التشكيل"), variable=strip_var).pack(side="right", padx=8)
    arow(0, 0, "كسر السطر بعد (حرف):", wf)
    arow(1, 2, "النموذج:", ttk.Entry(adv, textvariable=V["model"]))
    arow(1, 1, "Base URL:", ttk.Entry(adv, textvariable=V["base_url"]))
    arow(1, 0, "لغة المصدر:", ttk.Entry(adv, textvariable=V["source_lang"]))
    notes = tk.Text(adv, height=2, wrap="word")
    notes.insert("1.0", cfg.get("notes", ""))
    L(adv, "سياق اللعبة / مسرد مصطلحات:").grid(row=2, column=5, sticky="ne", padx=4)
    notes.grid(row=2, column=0, columnspan=5, sticky="we", padx=4, pady=3)
    tools = ttk.Frame(adv)
    tools.grid(row=3, column=0, columnspan=6, sticky="e", pady=(6, 0))

    def on_engine(*_):
        for _, (label, m) in ENGINE_PRESETS.items():
            if label == V["engine"].get() and m:
                V["mode"].set(MODES[m])
    eng_cb.bind("<<ComboboxSelected>>", on_engine)

    def mode_key():
        for k, v in MODES.items():
            if v == V["mode"].get():
                return k
        return "reshape_reverse"

    # ================= الجدول =================
    mid = ttk.Frame(root, padding=(16, 6))

    def toggle_adv(*_):
        if adv_shown.get():
            adv.pack(fill="x", padx=16, before=mid)
        else:
            adv.pack_forget()
    adv_shown.trace_add("write", toggle_adv)
    mid.pack(fill="both", expand=True)

    ff = ttk.Frame(mid)
    ff.pack(fill="x", pady=(0, 4))
    apply_btn = ttk.Button(ff, text=_disp("💾 حفظ تعديلاتي على اللعبة"))
    apply_btn.pack(side="left")
    stats = ttk.Label(ff, text="")
    stats.pack(side="left", padx=10)
    L(ff, "بحث:").pack(side="right")
    fe = ttk.Entry(ff, textvariable=V["filter"], width=30)
    fe.pack(side="right", padx=4)

    tv = ttk.Frame(mid)
    tv.pack(fill="both", expand=True)
    tree = ttk.Treeview(tv, columns=("ar", "src"), show="headings", selectmode="extended")
    tree.heading("src", text=_disp("النص الأصلي"))
    tree.heading("ar", text=_disp("الترجمة العربية (انقر مرتين للتعديل)"))
    tree.column("src", width=520)
    tree.column("ar", width=520, anchor="e")
    sb = ttk.Scrollbar(tv, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)
    tree.tag_configure("todo", foreground="#b03030")

    logw = tk.Text(root, height=5, wrap="none", bg="#f4f4f4", relief="flat")
    logw.pack(fill="x", padx=16, pady=(0, 10))

    # ================= منطق =================
    def log(msg):
        q.put(("log", msg))

    def refresh():
        proj = state["proj"]
        tree.delete(*tree.get_children())
        flt = V["filter"].get().strip().lower()
        srcs = proj.sources()
        done = 0
        shown = 0
        for i, s in enumerate(srcs):
            t = proj.memory.get(s, "")
            done += bool(t)
            if flt and flt not in s.lower() and flt not in t.lower():
                continue
            if shown < 20000:
                tree.insert("", "end", iid=str(i), values=(_disp(t), s.replace("\n", " ⏎ ")), tags=() if t else ("todo",))
                shown += 1
        stats.config(text=_disp("الملفات: %d   النصوص: %d   مترجم: %d" % (len(proj.files), len(srcs), done)))
    fe.bind("<KeyRelease>", lambda e: refresh())

    def pump():
        try:
            while True:
                kind, val = q.get_nowait()
                if kind == "log":
                    logw.insert("end", _disp(val) + "\n")
                    logw.see("end")
                elif kind == "status":
                    status.set(_disp(val))
                elif kind == "prog":
                    pb["maximum"], pb["value"] = max(val[1], 1), val[0]
                elif kind == "refresh":
                    refresh()
                elif kind == "info":
                    mb.showinfo(APP_NAME, val)
                elif kind == "warn":
                    mb.showwarning(APP_NAME, val)
                elif kind == "idle":
                    busy[0] = False
                    for b in (main_btn, restore_btn, apply_btn):
                        b.state(["!disabled"])
        except queue.Empty:
            pass
        root.after(120, pump)

    def run_bg(fn):
        if busy[0]:
            return
        busy[0] = True
        for b in (main_btn, restore_btn, apply_btn):
            b.state(["disabled"])

        def w():
            try:
                fn()
            except Exception as e:  # noqa
                log("خطأ: %s" % e)
                q.put(("warn", "حدث خطأ:\n%s" % e))
            q.put(("refresh", None))
            q.put(("idle", None))
        threading.Thread(target=w, daemon=True).start()

    def translator():
        return Translator(V["provider"].get(), V["api_key"].get().strip(), V["model"].get().strip(),
                          V["base_url"].get().strip(), V["source_lang"].get().strip() or "auto", notes.get("1.0", "end"))

    def need_key():
        if V["provider"].get() != "google" and not V["api_key"].get().strip() and not V["base_url"].get().strip():
            mb.showwarning(APP_NAME, "أدخل مفتاح API للخدمة المختارة، أو اختر Google (مجاني).")
            return True
        return False

    def translate_missing(proj, todo=None):
        todo = proj.missing() if todo is None else todo
        if not todo:
            return 0, 0
        stop_evt.clear()
        t = translator()
        q.put(("status", "جاري ترجمة %d نص... (يمكنك الإيقاف في أي وقت، وما تُرجم يُحفظ)" % len(todo)))
        res, errs = t.translate(todo, progress=lambda d, n: (q.put(("prog", (d, n))),
                                                            q.put(("refresh", None)) if d % 100 < 25 else None),
                                stop=stop_evt)
        proj.memory.update(res)
        for s, e in errs[:10]:
            log("  ✘ %s → %s" % (s[:50], e))
        return len(res), len(errs)

    # ---- الزر الرئيسي ----
    def one_click():
        if need_key():
            return
        folder = filedialog.askdirectory(title="اختر مجلد اللعبة")
        if not folder:
            return

        def job():
            q.put(("status", "جاري فحص اللعبة..."))
            info = detect_game(folder)
            log("المحرك المكتشف: %s  —  %d ملف نصوص" % (info["label"], len(info["files"])))
            if info["engine"] == "unity":
                return unity_job(info)
            if info["engine"] == "renpy":
                return renpy_job(info)
            if not info["files"]:
                q.put(("status", "لم يُعثر على نصوص قابلة للتعريب."))
                q.put(("info", info["note"] or "لم أجد ملفات نصوص في هذا المجلد. تأكد أنك اخترت مجلد اللعبة الرئيسي."))
                return
            q.put(("status", "تم اكتشاف %s — جاري استخراج النصوص..." % info["label"]))
            proj = prepare_in_place(info, log)
            state["proj"], state["info"] = proj, info
            q.put(("refresh", None))
            if not proj.files:
                q.put(("info", "الملفات موجودة لكن لا تحتوي نصوصاً إنجليزية قابلة للترجمة."))
                return
            ok, bad = translate_missing(proj)
            mode = ENGINE_PRESETS[info["engine"]][1] or mode_key()
            q.put(("status", "جاري تطبيق التعريب على اللعبة..."))
            n = finish_in_place(info, proj, mode, wrap_var.get(), strip_var.get(), log)
            total = len(proj.sources())
            done = sum(1 for s in proj.sources() if proj.memory.get(s))
            msg = ("✔ تم تعريب اللعبة!\n\nالمحرك: %s\nالملفات المعدّلة: %d\nالنصوص المترجمة: %d من %d\n\n"
                   "شغّل اللعبة الآن. الأصل محفوظ في مجلد %s داخل اللعبة،\nوللتراجع اضغط «استرجاع الأصل»."
                   % (info["label"], n, done, total, BACKUP_DIR))
            if done < total:
                msg += "\n\nبعض النصوص لم تُترجم (توقفت أو حدث خطأ). اضغط «عرّب لعبة الآن» على نفس المجلد لإكمالها."
            if info["engine"] == "renpy":
                msg += "\n\nأُضيف ملف zz_arabic_rtl.rpy لتفعيل العربية في Ren'Py."
            q.put(("status", "✔ تم! يمكنك مراجعة الترجمات أدناه وتعديلها ثم «حفظ تعديلاتي على اللعبة»."))
            q.put(("prog", (1, 1)))
            q.put(("info", msg))
        run_bg(job)
    main_btn.configure(command=one_click)

    def renpy_job(info):
        old = find_backups(info["root"])
        mem = renpy_load_memory(info, old)
        if old:
            q.put(("status", "إصلاح تعريب سابق: استرجاع ملفات اللعبة الأصلية..."))
            n = restore_original(info["root"])
            log("استُرجع %d ملف أصلي من تعريب سابق (الملفات لم تعد تُعدَّل مباشرة)" % n)
        q.put(("status", "جاري استخراج نصوص اللعبة (بدون تعديل أي ملف)..."))
        texts = renpy_extract(info["game_dir"])
        log("Ren'Py — %d نص للحوار والواجهة" % len(texts))
        proj = Project()
        proj.files = [{"path": info["game_dir"], "root": info["root"], "handler": None,
                       "entries": [(str(i), t) for i, t in enumerate(texts)]}]
        proj.memory = mem
        state["proj"], state["info"] = proj, info
        q.put(("refresh", None))
        if proj.missing():
            translate_missing(proj)
        renpy_install(info, proj.memory, log)
        q.put(("prog", (1, 1)))
        done = sum(1 for t in texts if proj.memory.get(t))
        msg = ("✔ تم تعريب اللعبة!\n\nالنصوص المترجمة: %d من %d\n\n"
               "لم يُعدَّل أي ملف من ملفات اللعبة؛ أُضيف ملفان صغيران فقط داخل مجلد game.\n"
               "اترك هذا البرنامج مفتوحاً أثناء اللعب لتُترجم أي نصوص إضافية تلقائياً.\n"
               "وللتراجع اضغط «استرجاع الأصل»." % (done, len(texts)))
        if not texts:
            msg = ("✔ تم تجهيز اللعبة!\n\nنصوص هذه اللعبة مضغوطة، لذلك ستُترجم أثناء اللعب:\n"
                   "شغّل اللعبة واترك هذا البرنامج مفتوحاً، وكل جملة تظهر ستتحول للعربية وتُحفظ.")
        q.put(("status", "✔ تم! شغّل اللعبة واترك البرنامج مفتوحاً."))
        q.put(("info", msg))

    def dl_progress(got, total):
        if total:
            q.put(("prog", (got, total)))
            q.put(("status", "جاري تحميل المكوّنات... %d%%" % (got * 100 // total)))

    def unity_job(info):
        root_dir = info["root"]
        fresh = not xunity_installed(root_dir)
        q.put(("status", "جاري تثبيت إضافات التعريب والخط العربي في اللعبة..." if fresh else "جاري تحديث إعدادات التعريب..."))
        u = install_unity_mod(root_dir, log, dl_progress, V["source_lang"].get().strip())
        state["info"] = info
        # أي نصوص محفوظة سابقاً ولم تُترجم
        info = detect_game(root_dir)
        if info["files"]:
            proj = prepare_in_place(info, log)
            state["proj"], state["info"] = proj, info
            if proj.missing():
                translate_missing(proj)
            finish_in_place(info, proj, "reshape_reverse", wrap_var.get(), strip_var.get(), log)
        q.put(("prog", (1, 1)))
        how = "شغّل اللعبة بشكل عادي"
        if u["platform"] in ("mac", "linux"):
            how = "شغّل اللعبة عبر الملف run_bepinex.sh الموجود في مجلدها"
        msg = ("✔ تم تجهيز اللعبة للتعريب!\n\n"
               "1) %s.\n2) اترك هذا البرنامج مفتوحاً أثناء اللعب.\n\n"
               "ستتحول النصوص إلى العربية تلقائياً عند ظهورها، مع خط عربي.\n"
               "النصوص المترجمة تُحفظ داخل اللعبة، فلن تحتاج البرنامج لها مرة أخرى." % how)
        if u["il2cpp"]:
            msg += "\n\nملاحظة: أول تشغيل للعبة سيكون أبطأ من المعتاد (دقيقة أو أكثر) لأن الإضافة تجهّز نفسها."
        if IS_LINUX and u["platform"] == "win":
            msg += ("\n\nبما أنك على لينكس (Proton/Wine): في Steam اضغط كليك يمين على اللعبة ← خصائص ← خيارات الإطلاق، والصق:\n"
                    'WINEDLLOVERRIDES="winhttp=n,b" %command%')
        msg += "\n\nللتراجع وإزالة كل شيء اضغط «استرجاع الأصل»."
        q.put(("status", "🎮 جاهز — شغّل اللعبة واترك البرنامج مفتوحاً. الترجمة المباشرة تعمل."))
        q.put(("info", msg))

    def do_restore():
        folder = (state["info"] or {}).get("root") or filedialog.askdirectory(title="اختر مجلد اللعبة لاسترجاع ملفاتها الأصلية")
        if not folder:
            return
        if not find_backups(folder):
            mb.showinfo(APP_NAME, "لا توجد نسخة احتياطية في هذا المجلد.")
            return
        if not mb.askyesno(APP_NAME, "استرجاع ملفات اللعبة الأصلية (الإنجليزية)؟\nستبقى ترجماتك محفوظة لاستخدامها لاحقاً."):
            return
        n = restore_original(folder)
        status.set(_disp("↩ استُرجع %d ملف أصلي." % n))
        mb.showinfo(APP_NAME, "تم استرجاع %d ملف أصلي." % n)
    restore_btn.configure(command=do_restore)

    def do_apply():
        proj, info = state["proj"], state["info"]
        if not proj.files:
            mb.showinfo(APP_NAME, "اضغط «عرّب لعبة الآن» أولاً.")
            return
        if info and info.get("engine") == "renpy":
            run_bg(lambda: (renpy_install(info, proj.memory, log), q.put(("info", "تم حفظ التعديلات على اللعبة."))))
        elif proj.in_place() and info:
            mode = ENGINE_PRESETS[info["engine"]][1] or mode_key()
            run_bg(lambda: (finish_in_place(info, proj, mode, wrap_var.get(), strip_var.get(), log),
                            q.put(("status", "✔ حُفظت تعديلاتك على اللعبة.")), q.put(("info", "تم حفظ التعديلات على اللعبة."))))
        else:
            out = filedialog.askdirectory(title="اختر مجلد الإخراج")
            if out:
                m = mode_key()
                run_bg(lambda: log("تم تصدير %d ملف إلى %s" % (proj.export(out, m, wrap_var.get(), strip_var.get(), log=log), out)))
    apply_btn.configure(command=do_apply)

    def edit(_=None):
        sel = tree.focus()
        if not sel:
            return
        proj = state["proj"]
        src = proj.sources()[int(sel)]
        w = tk.Toplevel(root)
        w.title(_disp("تعديل الترجمة"))
        w.geometry("720x400")
        L(w, "النص الأصلي:").pack(anchor="e", padx=10, pady=(8, 0))
        a = tk.Text(w, height=5, wrap="word")
        a.insert("1.0", src)
        a.config(state="disabled")
        a.pack(fill="x", padx=10)
        L(w, "الترجمة العربية:").pack(anchor="e", padx=10, pady=(8, 0))
        b = tk.Text(w, height=7, wrap="word")
        b.insert("1.0", proj.memory.get(src, ""))
        b.pack(fill="both", expand=True, padx=10)
        b.focus_set()
        if IS_LINUX:
            L(w, "ملاحظة: الحروف قد تظهر منفصلة أثناء الكتابة هنا على لينكس فقط، وستظهر سليمة في اللعبة.").pack(pady=2)

        def save():
            v = b.get("1.0", "end-1c")
            _, toks = protect(src)
            miss = [t for t in toks if t not in v]
            if miss and not mb.askyesno(APP_NAME, "هذه الوسوم غير موجودة في الترجمة:\n%s\nحفظ رغم ذلك؟" % " ".join(miss)):
                return
            if v.strip():
                proj.memory[src] = v
            else:
                proj.memory.pop(src, None)
            w.destroy()
            refresh()
        bf = ttk.Frame(w)
        bf.pack(fill="x", pady=8)
        ttk.Button(bf, text=_disp("حفظ"), command=save).pack(side="right", padx=10)
        ttk.Button(bf, text=_disp("إلغاء"), command=w.destroy).pack(side="right")

        def retr():
            if need_key():
                return
            try:
                res, errs = translator().translate([src])
                if res.get(src):
                    b.delete("1.0", "end")
                    b.insert("1.0", res[src])
                else:
                    mb.showwarning(APP_NAME, errs[0][1] if errs else "فشلت الترجمة")
            except Exception as e:  # noqa
                mb.showwarning(APP_NAME, str(e))
        ttk.Button(bf, text=_disp("🌐 ترجمة آلية لهذا السطر"), command=retr).pack(side="left", padx=10)
    tree.bind("<Double-1>", edit)
    tree.bind("<Return>", edit)

    # ---- أدوات يدوية في الإعدادات المتقدمة ----
    def open_files():
        ps = filedialog.askopenfilenames(title="اختر ملفات النصوص", filetypes=[
            ("ملفات مدعومة", " ".join("*" + e for e in sorted(SUPPORTED_EXT))), ("الكل", "*.*")])
        if ps:
            state["info"] = None
            if state["proj"].in_place():
                state["proj"] = Project()
            run_bg(lambda: state["proj"].add(list(ps), log))

    def translate_sel():
        if need_key():
            return
        proj = state["proj"]
        srcs = proj.sources()
        todo = [srcs[int(i)] for i in tree.selection()] or None
        run_bg(lambda: (lambda r: log("تُرجم %d، أخطاء %d" % r))(translate_missing(proj, todo)))

    def exp_csv():
        p = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if p:
            state["proj"].export_csv(p)
            log("صُدِّرت النصوص إلى " + p)

    def imp_csv():
        p = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if p:
            log("استُورد %d ترجمة" % state["proj"].import_csv(p))
            refresh()

    def test_text():
        w = tk.Toplevel(root)
        w.title(_disp("تجربة المعالجة"))
        w.geometry("640x300")
        i = tk.Text(w, height=5)
        i.insert("1.0", "مرحباً {0}! لديك <color=red>3</color> رسائل جديدة.")
        i.pack(fill="x", padx=8, pady=4)
        o = tk.Text(w, height=5)
        o.pack(fill="x", padx=8, pady=4)

        def go():
            o.delete("1.0", "end")
            o.insert("1.0", arabize(i.get("1.0", "end-1c"), mode_key(), wrap_var.get(), strip_var.get()))
            root.clipboard_clear()
            root.clipboard_append(o.get("1.0", "end-1c"))
        ttk.Button(w, text=_disp("معالجة ونسخ"), command=go).pack(pady=4)

    for text, cmd in [("فتح ملفات يدوياً", open_files), ("ترجمة المحدد / الناقص", translate_sel),
                      ("تصدير CSV", exp_csv), ("استيراد CSV", imp_csv), ("تجربة نص", test_text)]:
        ttk.Button(tools, text=_disp(text), command=cmd).pack(side="right", padx=3)

    def on_close():
        stop_evt.set()
        try:
            live.stop()
        except Exception:  # noqa
            pass
        c = {k: v.get() for k, v in V.items() if k != "filter"}
        c.update(wrap=wrap_var.get(), strip=strip_var.get(), notes=notes.get("1.0", "end-1c"))
        try:
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump(c, f, ensure_ascii=False)
        except Exception:  # noqa
            pass
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)
    live_count = [0]

    def live_event(kind, text):
        if kind == "ok":
            live_count[0] += 1
            q.put(("status", "🎮 الترجمة المباشرة تعمل — عُرّب %d نص من اللعبة حتى الآن" % live_count[0]))
        else:
            log("ترجمة مباشرة: " + text)
    live = LiveServer(translator, lambda: wrap_var.get(), live_event)
    if live.start():
        log("خادم الترجمة المباشرة يعمل (لألعاب Unity) على المنفذ %d" % LIVE_PORT)
    log("أهلاً! اضغط «عرّب لعبة الآن» واختر مجلد اللعبة.")
    refresh()
    pump()
    root.mainloop()
    return 0


# =====================================================================
# 10) الواجهة الحديثة (Qt / PySide6) — تعرض العربية بشكل صحيح على كل الأنظمة ومنها Steam Deck
# =====================================================================
CFG_PATH = os.path.join(os.path.expanduser("~"), ".game_arabizer.json")
UI_FONT_PATH = os.path.join(CACHE_DIR, "fonts", ARABIC_FONT_NAME)

PROVIDERS = [("google", "Google — مجاني بدون مفتاح"), ("anthropic", "Claude — أفضل جودة (يحتاج مفتاح)"),
             ("openai", "OpenAI / DeepSeek / OpenRouter / Ollama")]
STAGES = ["فحص اللعبة", "تجهيز النصوص", "الترجمة", "التطبيق"]
ENGINE_ICON = {"qsp": "📜", "unity": "🧊", "renpy": "📖", "rpgmaker": "⚔️", "godot4": "🤖", "godot3": "🤖",
               "unreal": "🎬", "gamemaker": "🕹", "custom": "📁", "rgss": "🗡", "twine": "📄", "tyrano": "🎭", "kirikiri": "🌸", "wolf": "🐺"}


def load_cfg():
    try:
        return json.load(open(CFG_PATH, encoding="utf-8"))
    except Exception:  # noqa
        return {}


def save_cfg(cfg):
    """حفظ آمن: يُكتب لملف مؤقت ثم يُستبدل، فلا يتلف الملف أبداً."""
    try:
        data = json.dumps(cfg, ensure_ascii=False, indent=1, default=str)
        tmp = CFG_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(tmp, CFG_PATH)
    except Exception:  # noqa
        pass


def ensure_ui_font():
    """خط عربي للواجهة نفسها (Steam Deck ولينكس غالباً بلا خط عربي)."""
    if os.path.exists(UI_FONT_PATH) and os.path.getsize(UI_FONT_PATH) > 10000:
        return UI_FONT_PATH
    try:
        download(ARABIC_FONT_URL, UI_FONT_PATH, timeout=15)
        return UI_FONT_PATH
    except Exception:  # noqa
        return None


def qss(theme):
    if theme == "light":
        c = dict(bg="#f4f5f8", panel="#ffffff", panel2="#eceef3", text="#15171d", muted="#5f6575",
                 border="#dcdfe7", accent="#1fa971", accent2="#17945f", ok="#1f9d61", warn="#b26b00", bad="#c93c3c",
                 sel="#dff3ea", on_accent="#ffffff", side="#ffffff", okbg="#dff3ea", warnbg="#fbefd9", infobg="#e3e8ff",
                 info="#3346b8", badbg="#fbe1e1", panel3="#e2e5ec", border2="#cfd3dd")
    else:
        # ألوان GameHub (مقيسة من نافذته): رمادي محايد بلا زرقة، وأخضر نعناعي للتمييز
        c = dict(bg="#161618", panel="#1F1F21", panel2="#262628", text="#EDEDEF", muted="#8E939A",
                 border="#2A2B2D", accent="#7FE3C9", accent2="#9BEBD6", ok="#9BEBD6", warn="#F2C94C", bad="#F0A8A8",
                 sel="#303032", on_accent="#121214", side="#1A1A1C", okbg="#22302C", warnbg="#2E2A1A", infobg="#25272C",
                 info="#C9D6EA", badbg="#2E1C1C", panel3="#303032", border2="#343537")
    try:  # سهم القوائم المنسدلة (مثل GameHub)
        chev = os.path.join(CACHE_DIR, "chev_%s.svg" % theme)
        if not os.path.exists(chev):
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(chev, "w") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" '
                        'stroke="%s" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
                        '<path d="M6 9l6 6 6-6"/></svg>' % c["muted"])
        c["chev"] = chev.replace("\\", "/")
    except OSError:
        c["chev"] = ""
    return c, """
    * { color: %(text)s; }
    QMainWindow, QWidget#root { background: %(bg)s; }
    QFrame#sidebar { background: %(side)s; border-left: 1px solid %(border)s; }
    QToolButton#nav { border: none; border-radius: 12px; padding: 8px 2px; font-size: 11px; color: %(muted)s;
                      background: transparent; }
    QToolButton#nav:hover { background: %(panel2)s; color: %(text)s; }
    QToolButton#nav:checked { background: %(panel2)s; color: %(text)s; font-weight: bold; }
    QLabel#logo { background: %(accent)s; color: %(on_accent)s; border-radius: 12px; font-size: 20px; font-weight: bold; }
    QFrame#hero { border-radius: 20px; }
    QLabel#heroKicker { color: %(accent)s; font-size: 13px; font-weight: bold; background: transparent; }
    QLabel#heroTitle { color: #FFFFFF; font-size: 30px; font-weight: bold; background: transparent; }
    QLabel#heroMeta { color: #C9CDD6; font-size: 13px; background: transparent; }
    QPushButton#heroBack { background: rgba(22,22,24,0.72); color: #FFFFFF; border: none; border-radius: 10px;
                           padding: 8px 14px; }
    QPushButton#play { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 14px;
                       padding: 14px 34px; font-size: 17px; font-weight: bold; }
    QPushButton#play:hover { background: %(accent2)s; }
    QPushButton#play:disabled { background: %(panel2)s; color: %(muted)s; }
    QPushButton#ghost { background: rgba(31,31,33,0.9); color: #E8EAF0; border: 1px solid #343537; border-radius: 14px;
                        padding: 14px 20px; font-size: 15px; }
    QToolButton#ghostMore { background: rgba(31,31,33,0.9); color: #E8EAF0; border: 1px solid #343537;
                            border-radius: 14px; padding: 12px 16px; font-size: 18px; font-weight: bold; }
    QToolButton#ghostMore::menu-indicator { image: none; }
    QLabel#pill { border-radius: 10px; padding: 3px 10px; font-size: 12px; background: %(panel2)s; color: %(text)s; }
    QLabel#pill[tone="ok"] { background: %(okbg)s; color: %(ok)s; }
    QLabel#pill[tone="warn"] { background: %(warnbg)s; color: %(warn)s; }
    QLabel#pill[tone="info"] { background: %(infobg)s; color: %(info)s; }
    QLabel#pill[tone="bad"] { background: %(badbg)s; color: %(bad)s; }
    QLabel#pill[tone="dark"] { background: rgba(22,22,24,0.85); color: #C9CDD6; }
    QLabel#pill[tone="run"] { background: %(accent)s; color: %(on_accent)s; font-weight: bold; }
    QPushButton#chipBtn { border-radius: 16px; padding: 6px 16px; background: %(panel)s; border: 1px solid %(border)s; }
    QPushButton#chipBtn:checked { background: %(text)s; color: %(bg)s; border-color: %(text)s; font-weight: bold; }
    QPushButton#tab { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0;
                      padding: 10px 16px; font-size: 15px; color: %(muted)s; }
    QPushButton#tab:checked { color: %(text)s; border-bottom: 2px solid %(accent)s; font-weight: bold; }
    QPushButton#flat { background: transparent; border: none; text-align: right; padding: 10px 12px; border-radius: 10px; }
    QPushButton#flat:hover { background: %(panel2)s; }
    QFrame#stat { background: %(panel)s; border: 1px solid %(border)s; border-radius: 14px; }
    QLabel#statVal { font-size: 22px; font-weight: bold; }
    QRadioButton#runOpt { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 12px; padding: 12px; }
    QRadioButton#runOpt:checked { background: %(sel)s; border-color: %(accent)s; }
    QFrame#tile2 { background: transparent; border: none; }
    QLabel#tileCover { border-radius: 14px; }
    QLabel#tileName { font-size: 14px; font-weight: bold; }
    QPushButton#nav { text-align: right; padding: 12px 18px; border: none; border-radius: 10px;
                      font-size: 15px; background: transparent; }
    QPushButton#nav:hover { background: %(panel2)s; }
    QPushButton#nav:checked { background: %(sel)s; color: %(text)s; font-weight: bold; }
    QLabel#brand { font-size: 20px; font-weight: bold; padding: 18px 12px 6px 12px; }
    QLabel#brandSub { color: %(muted)s; padding: 0 12px 16px 12px; }
    QLabel#h1 { font-size: 26px; font-weight: bold; }
    QLabel#h2 { font-size: 18px; font-weight: bold; }
    QLabel#h3 { font-size: 15px; font-weight: bold; padding-top: 8px; }
    QLabel#muted { color: %(muted)s; }
    QFrame#card { background: %(panel)s; border: 1px solid %(border)s; border-radius: 14px; }
    QFrame#drop { background: %(panel)s; border: 2px dashed %(accent)s; border-radius: 18px; }
    QFrame#drop[hover="true"] { background: %(sel)s; }
    QPushButton { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 9px; padding: 8px 14px; }
    QPushButton:hover { border-color: %(accent)s; }
    QPushButton:disabled { color: %(muted)s; }
    QPushButton#primary { background: %(accent)s; border: none; color: %(on_accent)s; font-weight: bold;
                          padding: 14px 28px; font-size: 17px; border-radius: 12px; }
    QPushButton#primary:hover { background: %(accent2)s; }
    QPushButton#accent { background: %(accent)s; border: none; color: %(on_accent)s; font-weight: bold; }
    QPushButton#danger { color: %(bad)s; }
    QPushButton#link { background: transparent; border: none; color: %(accent)s; text-decoration: underline; }
    QLineEdit, QPlainTextEdit, QComboBox, QSpinBox { background: %(panel2)s; border: 1px solid %(border)s;
                          border-radius: 8px; padding: 7px; selection-background-color: %(accent)s; }
    QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus { border-color: %(accent)s; }
    QComboBox QAbstractItemView { background: %(panel)s; selection-background-color: %(sel)s; }
    QProgressBar { background: %(panel2)s; border: none; border-radius: 6px; height: 12px; text-align: center; }
    QProgressBar::chunk { background: %(accent)s; border-radius: 6px; }
    QTableView { background: %(panel)s; alternate-background-color: %(panel2)s; border: 1px solid %(border)s;
                 border-radius: 10px; gridline-color: %(border)s; selection-background-color: %(sel)s;
                 selection-color: %(text)s; }
    QHeaderView::section { background: %(panel2)s; border: none; padding: 8px; font-weight: bold; }
    QLabel#stage { padding: 6px 12px; border-radius: 13px; background: %(panel2)s; color: %(muted)s; }
    QLabel#stage[state="active"] { background: %(accent)s; color: %(on_accent)s; font-weight: bold; }
    QLabel#stage[state="done"] { background: %(sel)s; color: %(ok)s; }
    QLabel#badge { padding: 3px 10px; border-radius: 10px; background: %(panel2)s; color: %(muted)s; }
    QStatusBar { background: %(panel)s; border-top: 1px solid %(border)s; }
    QScrollArea { border: none; background: transparent; }
    QCheckBox { spacing: 8px; }
    QToolTip { background: %(panel)s; border: 1px solid %(border)s; padding: 6px; }
    QListWidget#grid { background: transparent; border: none; }
    QListWidget#grid::item { background: transparent; border: none; }
    QListWidget#grid::item:hover, QListWidget#grid::item:selected { background: transparent; }
    QFrame#tile { background: %(panel)s; border: 1px solid %(border)s; border-radius: 14px; }
    QFrame#tile:hover { border: 2px solid %(accent)s; }
    QFrame#addTile { background: transparent; border: 2px dashed %(border)s; border-radius: 14px; }
    QFrame#addTile:hover { border-color: %(accent)s; background: %(panel)s; }
    QLabel#tileName { font-size: 14px; font-weight: bold; }
    QLabel#chip { background: rgba(0,0,0,0.62); color: white; border-radius: 9px; padding: 3px 9px; font-size: 11px; }
    QToolButton#more { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 9px; padding: 6px 10px;
                       font-weight: bold; }
    QToolButton#more::menu-indicator { image: none; }
    QMenu { background: %(panel)s; border: 1px solid %(border)s; padding: 6px; }
    QMenu::item { padding: 8px 18px; border-radius: 6px; }
    QMenu::item:selected { background: %(sel)s; }
    /* ---- تصميم 5.2 (بأسلوب GameHub) ---- */
    QWidget#scrollBody, QWidget#qt_scrollarea_viewport { background: transparent; }
    QFrame#sideWrap { background: transparent; }
    QFrame#rail { background: %(panel)s; border: 1px solid %(border)s; border-radius: 26px; }
    QToolButton#nav { border: none; border-radius: 14px; background: transparent; padding: 0; }
    QToolButton#nav:hover { background: %(panel2)s; }
    QToolButton#nav:checked { background: %(panel3)s; }
    QLabel#logo { border-radius: 13px; font-size: 19px; }
    QToolButton#logoBtn { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 13px;
                          font-size: 19px; font-weight: bold; }
    QToolButton#logoBtn[back="true"] { background: %(panel2)s; border: 1px solid %(border2)s; }
    QToolButton#logoBtn[back="true"]:hover { background: %(panel3)s; }
    QFrame#spotPanel { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 22px; }
    QLineEdit#spotEdit { background: transparent; border: none; font-size: 20px; padding: 6px 4px; }
    QLabel#spotHdr { font-size: 16px; font-weight: bold; }
    QPushButton#spotChip { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 15px;
                           padding: 6px 14px; font-size: 13px; }
    QPushButton#spotChip:hover { background: %(panel3)s; border-color: %(muted)s; }
    QPushButton#spotLink { background: transparent; border: none; color: %(muted)s; font-size: 13px; padding: 4px 6px; }
    QPushButton#spotLink:hover { color: %(text)s; }
    QFrame#spotRow { border-radius: 12px; background: transparent; }
    QFrame#spotRow:hover, QFrame#spotRow[sel="true"] { background: %(panel2)s; }
    QFrame#setNav { background: %(panel)s; border: 1px solid %(border)s; border-radius: 26px; }
    QToolButton#setNavBtn { border: none; border-radius: 14px; background: transparent; padding: 10px 14px;
                            font-size: 14px; color: %(muted)s; text-align: right; }
    QToolButton#setNavBtn:hover { background: %(panel2)s; color: %(text)s; }
    QToolButton#setNavBtn:checked { background: %(panel3)s; color: %(text)s; font-weight: bold; }
    QFrame#setCard { background: %(panel)s; border: 1px solid %(border)s; border-radius: 20px; }
    QLabel#setTitle { font-size: 15px; font-weight: 600; }
    QLabel#setDesc { color: %(muted)s; font-size: 12px; }
    QLabel#setH1 { font-size: 30px; font-weight: 800; }
    QLabel#verLbl { color: %(muted)s; font-size: 10px; }
    QComboBox#pillCombo { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 18px;
                          padding: 7px 14px; font-size: 13px; min-height: 22px; }
    QComboBox#pillCombo:hover { border-color: %(muted)s; }
    QComboBox#pillCombo::drop-down { border: none; width: 26px; }
    QComboBox#pillCombo::down-arrow { image: url(%(chev)s); width: 11px; height: 11px; }
    QPushButton#pillBtn { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 18px;
                          padding: 8px 16px; font-size: 13px; min-height: 20px; }
    QPushButton#pillBtn:hover { border-color: %(muted)s; background: %(panel2)s; }
    QPushButton#pillIcon { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 18px;
                           padding: 8px 10px; min-height: 20px; }
    QPushButton#pillIcon:hover { border-color: %(muted)s; background: %(panel2)s; }
    QPushButton#accentPill { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 18px;
                             padding: 8px 16px; font-size: 13px; font-weight: bold; min-height: 20px; }
    QPushButton#accentPill:hover { background: %(accent2)s; }
    QPushButton#dangerPill { background: transparent; color: %(bad)s; border: 1px solid %(border2)s; border-radius: 18px;
                             padding: 8px 14px; font-size: 13px; min-height: 20px; }
    QPushButton#dangerPill:hover { background: %(badbg)s; }
    QLineEdit#searchBox { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 18px;
                          padding: 7px 10px; font-size: 13px; min-height: 22px; }
    QLineEdit#searchBox:focus { border-color: %(accent)s; }
    QFrame#vsep { background: %(border2)s; border: none; }
    QFrame#gcard { background: transparent; border: none; }
    QLabel#cardName { font-size: 13px; font-weight: 500; }
    QFrame#sideHdrLine { background: %(border)s; border: none; }
    QLabel#pctBadge { color: %(warn)s; font-size: 12px; font-weight: bold; }
    QLabel#secTitle { font-size: 20px; font-weight: bold; }
    QLabel#secCount { color: %(muted)s; font-size: 13px; }
    QFrame#hline { background: %(border)s; border: none; }
    QFrame#sideCard { background: %(panel)s; border: 1px solid %(border)s; border-radius: 20px; }
    QLabel#sideTitle { font-size: 15px; font-weight: bold; }
    QLabel#contName { font-size: 14px; font-weight: bold; }
    QFrame#innerCard { background: %(bg)s; border: 1px solid %(border)s; border-radius: 14px; }
    QLabel#statCap { color: %(muted)s; font-size: 11px; }
    QLabel#statBig { font-size: 17px; font-weight: bold; }
    QPushButton#playSmall { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 16px;
                            padding: 7px 14px; font-size: 13px; font-weight: bold; min-height: 20px; }
    QPushButton#playSmall:hover { background: %(accent2)s; }
    QPushButton#playSmall:disabled { background: %(panel2)s; color: %(muted)s; }
    QLabel#pageTitle { font-size: 28px; font-weight: 800; }
    QToolButton#backBtn { background: %(panel)s; border: 1px solid %(border)s; border-radius: 20px; }
    QToolButton#backBtn:hover { background: %(panel2)s; }
    QFrame#playBar { background: rgba(24,24,26,0.74); border: 1px solid rgba(255,255,255,0.12); border-radius: 35px; }
    QPushButton#playWhite { background: #FFFFFF; color: #1A1A1C; border: none; border-radius: 23px;
                            padding: 0 30px; font-size: 16px; font-weight: bold; min-height: 46px; max-height: 46px; }
    QPushButton#playWhite:hover { background: #E6E9EF; }
    QPushButton#playWhite:disabled { background: #3A3E48; color: #B4BAC6; }
    QPushButton#arabizeBtn { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 23px;
                             padding: 0 22px; font-size: 15px; font-weight: bold; min-height: 46px; max-height: 46px; }
    QToolButton#dotsBtn { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.14);
                          border-radius: 23px; }
    QToolButton#dotsBtn:hover { background: rgba(255,255,255,0.14); }
    QToolButton#dotsBtn::menu-indicator { image: none; }
    QScrollArea#thumbStrip, QWidget#thumbHolder { background: transparent; border: none; }
    QPushButton#addThumb { background: rgba(22,22,24,0.72); color: #E8EAF0; border: 1px dashed rgba(255,255,255,0.35);
                           border-radius: 12px; font-size: 12px; }
    QPushButton#addThumb:hover { background: rgba(22,22,24,0.9); border-color: %(accent)s; }
    QFrame#bigCard { background: %(panel)s; border: 1px solid %(border)s; border-radius: 20px; }
    QLabel#cardTitle { font-size: 16px; font-weight: bold; }
    QLabel#bigCount { font-size: 19px; font-weight: bold; }
    QLabel#descText { font-size: 13px; color: %(muted)s; }
    QProgressBar#greenBar { background: %(panel2)s; border: none; border-radius: 4px; }
    QProgressBar#greenBar::chunk { background: %(accent)s; border-radius: 4px; }
    QFrame#infoPanel { background: %(panel)s; border: 1px solid %(border)s; border-radius: 22px; }
    QLabel#infoHead { font-size: 17px; font-weight: bold; }
    QLabel#chipOut { border: 1px solid %(border2)s; border-radius: 12px; padding: 3px 11px; font-size: 12px; }
    QLabel#infoKey { color: %(muted)s; font-size: 13px; }
    QLabel#infoVal { font-size: 13px; font-weight: 600; }
    QFrame#infoSep { background: %(border)s; border: none; }
    QStatusBar { background: %(bg)s; border-top: none; color: %(muted)s; }
    """ % c


def qt_gui():
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtCore import Qt, Signal

    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")

    def _excepthook(t, v, tb):
        import traceback
        traceback.print_exception(t, v, tb)  # يذهب لسجل الجلسة
        try:
            QtWidgets.QMessageBox.warning(None, "خطأ", "حدث خطأ غير متوقع:\n%s\n\nلم يُغلق البرنامج، وسُجّل الخطأ." % v)
        except Exception:  # noqa
            pass
    sys.excepthook = _excepthook
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    app.setApplicationName("Game Arabizer")
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    try:
        _qtr = QtCore.QTranslator(app)
        if _qtr.load("qtbase_ar", QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.TranslationsPath)):
            app.installTranslator(_qtr)
    except Exception:  # noqa
        pass

    # ---- الخط العربي للواجهة ----
    fam = None
    _fr = []
    _t = threading.Thread(target=lambda: _fr.append(ensure_ui_font()), daemon=True)
    _t.start()
    _t.join(20)
    fp = _fr[0] if _fr else None
    if fp:
        fid = QtGui.QFontDatabase.addApplicationFont(fp)
        fams = QtGui.QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        fam = fams[0] if fams else None
    base_font = app.font()
    if fam:
        base_font.setFamilies([fam, base_font.family()])
    base_font.setPointSize(11)
    app.setFont(base_font)

    cfg = load_cfg()
    cfg.setdefault("provider", "google")
    cfg.setdefault("theme", "dark")
    cfg.setdefault("glossary", [])
    colors, sheet = qss(cfg["theme"])
    app.setStyleSheet(sheet)

    # ---------------------------------------------------------------
    class Bridge(QtCore.QObject):
        log = Signal(str)
        status = Signal(str)
        progress = Signal(int, int)
        stage = Signal(int)
        finished = Signal(object)
        failed = Signal(str)
        live = Signal(str, str)
        ui = Signal(object)  # تنفيذ دالة على الخيط الرئيسي

    # ---------------------------------------------------------------
    class TextModel(QtCore.QAbstractTableModel):
        HEAD = ["#", "النص الأصلي", "الترجمة العربية", "الحالة"]
        edited = Signal()

        def __init__(self):
            super().__init__()
            self.rows, self.mem, self._tok = [], {}, {}

        def load(self, rows, mem):
            self.beginResetModel()
            self.rows, self.mem, self._tok = list(rows), mem, {}
            self.endResetModel()

        def tokens(self, s):
            t = self._tok.get(s)
            if t is None:
                t = self._tok[s] = protect(s)[1]
            return t

        def state(self, s):
            t = self.mem.get(s)
            if not t:
                return 0
            return 2 if any(x not in t for x in self.tokens(s)) else 1

        def rowCount(self, parent=QtCore.QModelIndex()):
            return 0 if parent.isValid() else len(self.rows)

        def columnCount(self, parent=QtCore.QModelIndex()):
            return 4

        def headerData(self, sec, orient, role=Qt.ItemDataRole.DisplayRole):
            if orient == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
                return self.HEAD[sec]
            return None

        def data(self, idx, role=Qt.ItemDataRole.DisplayRole):
            if not idx.isValid():
                return None
            s, c = self.rows[idx.row()], idx.column()
            if role == Qt.ItemDataRole.DisplayRole:
                if c == 0:
                    return idx.row() + 1
                if c == 1:
                    return s.replace("\n", " ⏎ ")
                if c == 2:
                    return self.mem.get(s, "").replace("\n", " ⏎ ")
                return ["⏳ غير مترجم", "✔ مترجم", "⚠ وسوم ناقصة"][self.state(s)]
            if role == Qt.ItemDataRole.EditRole and c == 2:
                return self.mem.get(s, "")
            if role == Qt.ItemDataRole.ToolTipRole and c in (1, 2):
                return s if c == 1 else self.mem.get(s, "")
            if role == Qt.ItemDataRole.ForegroundRole and c == 3:
                return QtGui.QColor([colors["muted"], colors["ok"], colors["warn"]][self.state(s)])
            if role == Qt.ItemDataRole.TextAlignmentRole and c == 1:
                return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            if role == Qt.ItemDataRole.UserRole:
                return s
            return None

        def flags(self, idx):
            f = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            if idx.column() == 2:
                f |= Qt.ItemFlag.ItemIsEditable
            return f

        def setData(self, idx, value, role=Qt.ItemDataRole.EditRole):
            if role != Qt.ItemDataRole.EditRole or idx.column() != 2:
                return False
            s = self.rows[idx.row()]
            v = str(value)
            if v.strip():
                self.mem[s] = v
            else:
                self.mem.pop(s, None)
            self.dataChanged.emit(self.index(idx.row(), 0), self.index(idx.row(), 3))
            self.edited.emit()
            return True

        def refresh(self):
            if self.rows:
                self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, 3))

        def counts(self):
            st = [self.state(s) for s in self.rows]
            return len(st), st.count(1) + st.count(2), st.count(2)

    class FilterModel(QtCore.QSortFilterProxyModel):
        def __init__(self):
            super().__init__()
            self.text, self.mode = "", 0
            self.flag_set = set()  # (ليس self.flags: هذا اسم دالة في Qt، وتغطيتها تعطل البرنامج)

        def set(self, text=None, mode=None):
            if text is not None:
                self.text = text.lower()
            if mode is not None:
                self.mode = mode
            self.invalidateFilter()

        def filterAcceptsRow(self, r, parent):
            m = self.sourceModel()
            s = m.rows[r]
            st = m.state(s)
            if self.mode == 1 and st != 0:
                return False
            if self.mode == 2 and st != 1:
                return False
            if self.mode == 3 and st != 2:
                return False
            if self.mode == 4 and s not in self.flag_set:
                return False
            if self.text:
                return self.text in s.lower() or self.text in m.mem.get(s, "").lower()
            return True

    # ---------------------------------------------------------------
    def card():
        f = QtWidgets.QFrame()
        f.setObjectName("card")
        return f

    def label(text, name=None, wrap=False):
        lb = QtWidgets.QLabel(text)
        if name:
            lb.setObjectName(name)
        lb.setWordWrap(wrap)
        return lb

    def button(text, name=None, cb=None, tip=None):
        b = QtWidgets.QPushButton(text)
        if name:
            b.setObjectName(name)
        if cb:
            b.clicked.connect(lambda *_: cb())
        if tip:
            b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        return b

    def repolish(w):
        w.style().unpolish(w)
        w.style().polish(w)

    # ---------------------------------------------------------------
    # ---------------------------------------------------------------

    def make_cover(path, w, h, name, engine):
        import hashlib
        canvas = QtGui.QPixmap(w, h)
        canvas.fill(Qt.GlobalColor.transparent)
        p = QtGui.QPainter(canvas)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        clip = QtGui.QPainterPath()
        clip.addRoundedRect(QtCore.QRectF(0, 0, w, h), 12, 12)
        p.setClipPath(clip)
        pm = QtGui.QPixmap(path) if path else QtGui.QPixmap()
        hue = int(hashlib.md5((name or "?").encode("utf-8")).hexdigest()[:4], 16) % 360
        icon_mode = (not pm.isNull()) and pm.width() < w * 0.8 and pm.height() < h * 0.55
        if not pm.isNull() and not icon_mode:
            s = pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((w - s.width()) // 2, (h - s.height()) // 2, s)
        else:
            g = QtGui.QLinearGradient(0, 0, w, h)
            g.setColorAt(0, QtGui.QColor.fromHsv(hue, 150, 210))
            g.setColorAt(1, QtGui.QColor.fromHsv((hue + 50) % 360, 200, 70))
            p.fillRect(0, 0, w, h, g)
            p.setPen(QtGui.QColor("white"))
            f = p.font()
            if icon_mode:
                s = pm.scaled(int(w * 0.55), int(w * 0.55), Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap((w - s.width()) // 2, 46, s)
                top = 60 + s.height()
            else:
                f.setPointSize(42)
                p.setFont(f)
                p.drawText(QtCore.QRectF(0, 34, w, 110), int(Qt.AlignmentFlag.AlignCenter), ENGINE_ICON.get(engine, "🎮"))
                top = 150
            f.setPointSize(15)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QtCore.QRectF(14, top, w - 28, h - top - 10),
                       int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), name or "")
        # تدرّج سفلي خفيف لشارة المحرك
        g2 = QtGui.QLinearGradient(0, h - 60, 0, h)
        g2.setColorAt(0, QtGui.QColor(0, 0, 0, 0))
        g2.setColorAt(1, QtGui.QColor(0, 0, 0, 150))
        p.fillRect(0, h - 60, w, 60, g2)
        p.end()
        return canvas

    # ---- أيقونات خطية بسيطة (SVG) ----
    ICON_SVG = {
        "library": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/>'
                   '<rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
        "translate": '<path d="M4 5h9M8.5 3v2M6 5c0 4 3 7 6 8M11 5c0 4-3 7-6 8"/><path d="M13 21l4-9 4 9M14.5 18h5"/>',
        "book": '<path d="M4 4h6a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H4z"/><path d="M20 4h-6a3 3 0 0 0-3 3v13a2 2 0 0 1 2-2h7z"/>',
        "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1'
                    'M4.9 19.1L7 17M17 7l2.1-2.1"/>',
        "theme": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
        "ops": '<path d="M12 3v11M7.5 9.5L12 14l4.5-4.5"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
        "back": '<path d="M9 5l7 7-7 7"/>',
        "play": '<path d="M8 5.5v13l10.5-6.5z" fill="#1A1A1C" stroke="#1A1A1C"/>',
        "stop": '<rect x="7" y="7" width="10" height="10" rx="2" fill="#1A1A1C" stroke="#1A1A1C"/>',
        "trash": '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
        "dots": '<circle cx="12" cy="5" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="12" cy="19" r="1.4"/>',
        "plus": '<path d="M12 5v14M5 12h14"/>',
        "refresh": '<path d="M20 11a8 8 0 0 0-14.5-4.5L4 8M4 4v4h4M4 13a8 8 0 0 0 14.5 4.5L20 16M20 20v-4h-4"/>',
        "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
        "file": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>',
        "radar": '<path d="M12 12l6-6"/><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/>',
        "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.6 2.6L16 9.5"/>',
        "bolt": '<path d="M13 3L5 13h6l-1 8 8-10h-6z"/>',
        "chart": '<path d="M5 20V11M10 20V5M15 20v-7M20 20v-4"/>',
        "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
    }

    def make_icon(name, color="#C9CDD6", size=24):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 24 24" fill="none" '
               'stroke="%s" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">%s</svg>'
               % (size, size, color, ICON_SVG.get(name, "")))
        pm = QtGui.QPixmap()
        try:
            pm.loadFromData(svg.encode("utf-8"), "SVG")
        except Exception:  # noqa
            return QtGui.QIcon()
        return QtGui.QIcon(pm) if not pm.isNull() else QtGui.QIcon()

    def pill(text, tone=None):
        lb = QtWidgets.QLabel(text)
        lb.setObjectName("pill")
        if tone:
            lb.setProperty("tone", tone)
        return lb

    class HeroArt(QtWidgets.QFrame):
        """خلفية عريضة: صورة اللعبة مقصوصة لتملأ المساحة مع تعتيم سفلي ليُقرأ النص فوقها."""
        def __init__(self, height, radius=20):
            super().__init__()
            self.setObjectName("hero")
            self.setMinimumHeight(height)
            self.radius = radius
            self.pm = None
            self.hue = 280

        def set_image(self, path, name=""):
            import hashlib
            self.hue = int(hashlib.md5((name or "?").encode("utf-8")).hexdigest()[:4], 16) % 360
            pm = QtGui.QPixmap(path) if path else QtGui.QPixmap()
            self.pm = None if pm.isNull() else pm
            self.update()

        def paintEvent(self, ev):
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
            # بطاقات المكتبة: الإطار كله (لا الصورة وحدها) يكبر عند التمرير/التحديد مثل GameHub
            gp = float(getattr(self, "grow_pad", 0) or 0)
            ins = gp * (1.0 - self.zoom)
            r = QtCore.QRectF(self.rect()).adjusted(ins, ins, -ins, -ins)
            if gp and self.zoom > 0.01:  # ظل خفيف تحت البطاقة المرفوعة
                p.setPen(Qt.PenStyle.NoPen)
                for k in range(3):
                    p.setBrush(QtGui.QColor(0, 0, 0, int(28 * self.zoom)))
                    p.drawRoundedRect(r.adjusted(-k - 1, -k + 1, k + 1, k + 3), self.radius + k, self.radius + k)
            clip = QtGui.QPainterPath()
            clip.addRoundedRect(r, self.radius, self.radius)
            p.setClipPath(clip)
            if self.pm is not None:
                s = self.pm.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                   Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap(int((self.width() - s.width()) / 2), int((self.height() - s.height()) / 3), s)
            else:
                p.fillRect(r, QtGui.QColor.fromHsv(self.hue, 90, 42))
                pen = QtGui.QPen(QtGui.QColor.fromHsv(self.hue, 90, 52))
                pen.setWidth(22)
                p.setPen(pen)
                for x in range(-self.height(), self.width() + self.height(), 44):
                    p.drawLine(x, self.height(), x + self.height(), 0)
            g = QtGui.QLinearGradient(0, self.height() * 0.25, 0, self.height())
            g.setColorAt(0, QtGui.QColor(11, 12, 16, 0))
            g.setColorAt(0.55, QtGui.QColor(11, 12, 16, 170))
            g.setColorAt(1, QtGui.QColor(11, 12, 16, 240))
            p.fillRect(r, g)
            p.end()

    class OpsDialog(QtWidgets.QDialog):
        """لوحة العمليات: التعريب الجاري، قائمة الانتظار، والتحسين بالذكاء الاصطناعي — إيقاف واستئناف وترتيب."""
        def __init__(self, main):
            super().__init__(main)
            self.main = main
            self.setWindowTitle("العمليات وقائمة الانتظار")
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            self.setMinimumSize(620, 560)
            v = QtWidgets.QVBoxLayout(self)
            v.setSpacing(10)

            v.addWidget(label("🌐 التعريب", "h2"))
            self.job_lbl = label("", "muted", True)
            v.addWidget(self.job_lbl)
            jr = QtWidgets.QHBoxLayout()
            self.b_jpause = button("⏸ إيقاف مؤقت", None, lambda: (main.job_pause(), self.refresh()))
            self.b_jstop = button("⏹ إيقاف", "danger", lambda: (main.cancel(), self.refresh()))
            jr.addWidget(self.b_jpause)
            jr.addWidget(self.b_jstop)
            jr.addStretch(1)
            v.addLayout(jr)
            v.addWidget(label("قائمة الانتظار (تبدأ تلقائياً واحدة بعد الأخرى):", "muted"))
            self.jlist = QtWidgets.QListWidget()
            self.jlist.setMinimumHeight(120)
            v.addWidget(self.jlist)
            qr = QtWidgets.QHBoxLayout()
            for txt, fn in (("▶ ابدأ / استئناف", self.j_resume), ("⏸ إيقاف مؤقت", self.j_pause),
                            ("⬆", lambda: self.j_move(-1)), ("⬇", lambda: self.j_move(1)), ("✕ إزالة", self.j_remove)):
                qr.addWidget(button(txt, None, fn))
            qr.addStretch(1)
            qr.addWidget(button("➕ إضافة ألعاب…", None, self.j_add))
            v.addLayout(qr)

            v.addSpacing(8)
            v.addWidget(label("✨ تحسين الترجمة بالذكاء الاصطناعي (في الخلفية)", "h2"))
            self.ref_lbl = label("", "muted", True)
            v.addWidget(self.ref_lbl)
            rr = QtWidgets.QHBoxLayout()
            self.b_rpause = button("⏸ إيقاف مؤقت", None, lambda: (main.refine_pause_current(), self.refresh()))
            self.hold = QtWidgets.QCheckBox("إيقاف التحسين في الخلفية كلياً حتى أشغّله")
            self.hold.toggled.connect(lambda on: main.refine_set_hold(on))
            rr.addWidget(self.b_rpause)
            rr.addWidget(self.hold)
            rr.addStretch(1)
            v.addLayout(rr)
            self.rlist = QtWidgets.QListWidget()
            self.rlist.setMinimumHeight(110)
            v.addWidget(self.rlist)
            r2 = QtWidgets.QHBoxLayout()
            for txt, fn in (("▶ استئناف", self.r_resume), ("⏸ إيقاف مؤقت", self.r_pause),
                            ("⬆", lambda: self.r_move(-1)), ("⬇", lambda: self.r_move(1)), ("✕ إزالة", self.r_remove)):
                r2.addWidget(button(txt, None, fn))
            r2.addStretch(1)
            v.addLayout(r2)

            self.timer = QtCore.QTimer(self)
            self.timer.timeout.connect(self.refresh)
            self.timer.start(1000)
            self.refresh()

        # ---- عرض ----
        def _name(self, p):
            return (lib_get(p) or {}).get("name") or game_name(p)

        def _fill(self, lw, items, fmt):
            cur = lw.currentItem().data(Qt.ItemDataRole.UserRole) if lw.currentItem() else None
            lw.blockSignals(True)
            lw.clear()
            for i, p in enumerate(items):
                it = QtWidgets.QListWidgetItem(fmt(i, p))
                it.setData(Qt.ItemDataRole.UserRole, p)
                lw.addItem(it)
                if p == cur:
                    lw.setCurrentItem(it)
            lw.blockSignals(False)

        def refresh(self):
            m = self.main
            if m.busy and getattr(m, "job_root", None):
                d, n = getattr(m, "job_prog", (0, 0))
                st = STAGES[min(getattr(m, "job_stage", 0), len(STAGES) - 1)]
                self.job_lbl.setText("⏳ يعمل الآن: %s — %s%s" % (self._name(m.job_root), st,
                                                                  ("  (%d / %d)" % (d, n)) if n else ""))
            elif getattr(m, "batch", None):
                self.job_lbl.setText("⏳ «تحديث الكل» يعمل")
            else:
                self.job_lbl.setText("لا يوجد تعريب يعمل الآن.")
            self.b_jpause.setEnabled(bool(m.busy))
            self.b_jstop.setEnabled(bool(m.busy))
            batch = list(getattr(m, "batch", None) or [])
            self._fill(self.jlist, m.jq + [b for b in batch if b not in m.jq],
                       lambda i, p: "%d. %s%s" % (i + 1, self._name(p),
                                                  "   ⏸ موقوفة" if p in m.jq_paused else
                                                  ("   (تحديث الكل)" if p in batch else "   ⌛ في الانتظار")))
            if m.refine_root and m.refine_info:
                _, nm, how, d, n = m.refine_info
                self.ref_lbl.setText("✨ يعمل الآن: %s %s — %d / %d" % (nm, how, d, n))
            elif m.refine_hold:
                self.ref_lbl.setText("⏸ التحسين في الخلفية موقوف.")
            else:
                self.ref_lbl.setText("لا يوجد تحسين يعمل الآن." + (" (ينتظر انتهاء التعريب)" if m.busy and m.refine_queue else ""))
            self.b_rpause.setEnabled(bool(m.refine_root))
            self.hold.blockSignals(True)
            self.hold.setChecked(bool(m.refine_hold))
            self.hold.blockSignals(False)
            self._fill(self.rlist, list(m.refine_queue),
                       lambda i, p: "%d. %s%s" % (i + 1, self._name(p),
                                                  "   ⏸ موقوفة" if p in m.refine_paused else "   ⌛ في الانتظار"))

        # ---- قائمة التعريب ----
        def _sel(self, lw):
            it = lw.currentItem()
            return it.data(Qt.ItemDataRole.UserRole) if it else None

        def j_resume(self):
            m, p = self.main, self._sel(self.jlist)
            if not p:
                QtCore.QTimer.singleShot(0, m.jq_next)
                return
            m.jq_paused.discard(p)
            if p not in m.jq:
                m.jq.append(p)
            if not m.busy and not getattr(m, "batch", None):
                m.jq.remove(p)
                m.jq.insert(0, p)
                m.jq_next()
            self.refresh()

        def j_pause(self):
            p = self._sel(self.jlist)
            if p:
                self.main.jq_paused.add(p)
                if p not in self.main.jq:
                    self.main.jq.append(p)
                    b = getattr(self.main, "batch", None)
                    if b and p in b:
                        b.remove(p)
            self.refresh()

        def j_move(self, d):
            m, p = self.main, self._sel(self.jlist)
            if p in m.jq:
                i = m.jq.index(p)
                j = max(0, min(len(m.jq) - 1, i + d))
                m.jq.insert(j, m.jq.pop(i))
            self.refresh()

        def j_remove(self):
            m, p = self.main, self._sel(self.jlist)
            if p in m.jq:
                m.jq.remove(p)
            m.jq_paused.discard(p)
            b = getattr(m, "batch", None)
            if b and p in b:
                b.remove(p)
            self.refresh()

        def j_add(self):
            m = self.main
            menu = QtWidgets.QMenu(self)
            for e in sorted(lib_load(), key=lambda e: (e.get("name") or "").lower()):
                p = e.get("path")
                if not p or p in m.jq or p == getattr(m, "job_root", None):
                    continue
                menu.addAction(e.get("name") or game_name(p), lambda *_, p=p: (m.start_job(p) if m.busy else
                                                                               (m.jq.append(p), m.jq_next()),
                                                                               self.refresh()))
            menu.exec(QtGui.QCursor.pos())

        # ---- قائمة التحسين ----
        def r_resume(self):
            m, p = self.main, self._sel(self.rlist)
            if m.refine_hold:
                m.refine_set_hold(False)
            if p:
                m.refine_paused.discard(p)
                if p in m.refine_queue:
                    m.refine_queue.remove(p)
                    m.refine_queue.insert(0, p)
            else:
                m.refine_paused.clear()
            m.resume_refines()
            self.refresh()

        def r_pause(self):
            m, p = self.main, self._sel(self.rlist)
            if p:
                m.refine_paused.add(p)
            self.refresh()

        def r_move(self, d):
            m, p = self.main, self._sel(self.rlist)
            if p in m.refine_queue:
                i = m.refine_queue.index(p)
                j = max(0, min(len(m.refine_queue) - 1, i + d))
                m.refine_queue.insert(j, m.refine_queue.pop(i))
            self.refresh()

        def r_remove(self):
            m, p = self.main, self._sel(self.rlist)
            if p in m.refine_queue:
                m.refine_queue.remove(p)
                m.refine_paused.add(p)  # لا تعود تلقائياً في هذه الجلسة
            self.refresh()

    class WideArt(QtWidgets.QFrame):
        """صورة عريضة بحواف دائرية تملأ مساحتها (بطاقات المكتبة ومعرض صفحة اللعبة)."""
        def __init__(self, radius=18):
            super().__init__()
            self.radius = radius
            self.pm = None
            self.name = ""
            self.hue = 220
            self.hover = False
            self.dim = 0
            self.play_mark = False
            self._cache = None
            self.zoom = 0.0  # حركة التمرير مثل GameHub: تكبير ناعم للصورة وإطار فاتح
            self._zanim = None

        def animate_hover(self, on):
            if self._zanim is None:
                self._zanim = QtCore.QVariantAnimation(self)
                self._zanim.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
                self._zanim.valueChanged.connect(self._zstep)
            self._zanim.stop()
            self._zanim.setDuration(180)
            self._zanim.setStartValue(float(self.zoom))
            self._zanim.setEndValue(1.0 if on else 0.0)
            self._zanim.start()

        def _zstep(self, v):
            try:
                self.zoom = float(v)
                self.update()
            except RuntimeError:
                pass

        def set_image(self, path, name=None):
            import hashlib
            if name is not None:
                self.name = name or ""
            self.hue = int(hashlib.md5((self.name or "?").encode("utf-8")).hexdigest()[:4], 16) % 360
            if getattr(self, "movie", None) is not None:
                self.movie.stop()
                self.movie.deleteLater()
                self.movie = None
            if path and _is_animated(path):  # صورة متحركة (GIF / WebP متحرك): نعرض إطاراتها
                mv = QtGui.QMovie(path)
                mv.setParent(self)  # تُحذف الحركة مع الصورة فلا تحدّث عنصراً محذوفاً
                mv.setCacheMode(QtGui.QMovie.CacheMode.CacheAll)
                mv.frameChanged.connect(self._movie_frame)
                self.movie = mv
                mv.start()
                if not self.isVisible():
                    mv.setPaused(True)
                pm = mv.currentPixmap()
            else:
                pm = QtGui.QPixmap(path) if path else QtGui.QPixmap()
            self.pm = None if pm.isNull() else pm
            self._cache = None
            self.update()

        def _movie_frame(self, *_):
            try:
                mv = getattr(self, "movie", None)
                if mv is None:
                    return
                pm = mv.currentPixmap()
                if not pm.isNull():
                    self.pm = pm
                    self._cache = None
                    self.update()
            except RuntimeError:  # حُذفت الصورة وما زالت الحركة تعمل
                try:
                    self.sender() and self.sender().stop()
                except Exception:  # noqa
                    pass

        def showEvent(self, ev):
            if getattr(self, "movie", None) is not None:
                self.movie.setPaused(False)
            super().showEvent(ev)

        def hideEvent(self, ev):
            if getattr(self, "movie", None) is not None:
                self.movie.setPaused(True)  # لا نستهلك المعالج لصورة غير ظاهرة
            super().hideEvent(ev)

        def paintEvent(self, ev):
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
            # بطاقات المكتبة: الإطار كله (لا الصورة وحدها) يكبر عند التمرير/التحديد مثل GameHub
            gp = float(getattr(self, "grow_pad", 0) or 0)
            ins = gp * (1.0 - self.zoom)
            r = QtCore.QRectF(self.rect()).adjusted(ins, ins, -ins, -ins)
            if gp and self.zoom > 0.01:  # ظل خفيف تحت البطاقة المرفوعة
                p.setPen(Qt.PenStyle.NoPen)
                for k in range(3):
                    p.setBrush(QtGui.QColor(0, 0, 0, int(28 * self.zoom)))
                    p.drawRoundedRect(r.adjusted(-k - 1, -k + 1, k + 1, k + 3), self.radius + k, self.radius + k)
            clip = QtGui.QPainterPath()
            clip.addRoundedRect(r, self.radius, self.radius)
            p.setClipPath(clip)
            if self.pm is not None:
                key = (self.width(), self.height())
                if not self._cache or self._cache[0] != key:
                    mode = Qt.TransformationMode.FastTransformation if getattr(self, "fast", False) \
                        else Qt.TransformationMode.SmoothTransformation
                    self._cache = (key, self.pm.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding, mode))
                s = self._cache[1]
                src = QtCore.QRectF((s.width() - self.width()) / 2, (s.height() - self.height()) / 2,
                                    self.width(), self.height())
                if not gp and self.zoom > 0.01:  # المعرض: تكبير الصورة داخل إطار ثابت
                    z = 1.0 + 0.06 * self.zoom
                    cw, ch = src.width() / z, src.height() / z
                    src = QtCore.QRectF(src.center().x() - cw / 2, src.center().y() - ch / 2, cw, ch)
                p.drawPixmap(r, s, src)
            else:
                g = QtGui.QLinearGradient(0, 0, self.width(), self.height())
                g.setColorAt(0, QtGui.QColor.fromHsv(self.hue, 120, 150))
                g.setColorAt(1, QtGui.QColor.fromHsv((self.hue + 40) % 360, 170, 55))
                p.fillRect(r, g)
                p.setPen(QtGui.QColor("white"))
                f = p.font()
                f.setPointSize(max(11, min(22, self.height() // 9)))
                f.setBold(True)
                p.setFont(f)
                p.drawText(r.adjusted(16, 10, -16, -10),
                           int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), self.name)
            if getattr(self, "shade", False):  # تظليل يبرز النص فوق الصورة (لافتة الصفحة الرئيسية)
                g1 = QtGui.QLinearGradient(self.width(), 0, 0, 0)
                g1.setColorAt(0, QtGui.QColor(0, 0, 0, 215))
                g1.setColorAt(0.55, QtGui.QColor(0, 0, 0, 90))
                g1.setColorAt(1, QtGui.QColor(0, 0, 0, 0))
                p.fillRect(r, g1)
                g2 = QtGui.QLinearGradient(0, self.height(), 0, self.height() * 0.4)
                g2.setColorAt(0, QtGui.QColor(0, 0, 0, 170))
                g2.setColorAt(1, QtGui.QColor(0, 0, 0, 0))
                p.fillRect(r, g2)
            if self.dim:
                p.fillRect(r, QtGui.QColor(0, 0, 0, self.dim))
            if self.play_mark:
                d = max(28, min(64, self.height() // 3))
                c = QtCore.QPointF(self.width() / 2, self.height() / 2)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QtGui.QColor(0, 0, 0, 150))
                p.drawEllipse(c, d / 2, d / 2)
                p.setBrush(QtGui.QColor("white"))
                tri = QtGui.QPolygonF([QtCore.QPointF(c.x() - d * 0.14, c.y() - d * 0.22),
                                       QtCore.QPointF(c.x() - d * 0.14, c.y() + d * 0.22),
                                       QtCore.QPointF(c.x() + d * 0.24, c.y())])
                p.drawPolygon(tri)
            prog = getattr(self, "progress", None)
            if prog is not None:  # شريط تقدم الفيديو أسفل الإطار
                p.fillRect(QtCore.QRectF(0, self.height() - 4, self.width(), 4), QtGui.QColor(255, 255, 255, 50))
                p.fillRect(QtCore.QRectF(0, self.height() - 4, self.width() * max(0.0, min(1.0, prog)), 4),
                           QtGui.QColor(colors.get("accent", "#7FE3C9")))
            p.setClipping(False)
            if self.zoom > 0.01 or self.hover:
                a = int(170 * (self.zoom if self.zoom > 0.01 else 1.0))
                pen = QtGui.QPen(QtGui.QColor(255, 255, 255, a))
                pen.setWidthF(1.6)
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r.adjusted(0.8, 0.8, -0.8, -0.8), self.radius, self.radius)
            p.end()

    class FlowLayout(QtWidgets.QLayout):
        """صف من «الرقائق» يلتف لسطر جديد عند امتلاء العرض."""
        def __init__(self, parent=None, gap=10):
            super().__init__(parent)
            self.items, self.gap = [], gap
            self.setContentsMargins(0, 0, 0, 0)

        def addItem(self, item):
            self.items.append(item)

        def count(self):
            return len(self.items)

        def itemAt(self, i):
            return self.items[i] if 0 <= i < len(self.items) else None

        def takeAt(self, i):
            return self.items.pop(i) if 0 <= i < len(self.items) else None

        def expandingDirections(self):
            return Qt.Orientation(0)

        def hasHeightForWidth(self):
            return True

        def heightForWidth(self, w):
            return self._do(QtCore.QRect(0, 0, w, 0), True)

        def setGeometry(self, r):
            super().setGeometry(r)
            self._do(r, False)

        def sizeHint(self):
            return self.minimumSize()

        def minimumSize(self):
            sz = QtCore.QSize()
            for it in self.items:
                sz = sz.expandedTo(it.minimumSize())
            return sz

        def _do(self, r, test):
            rtl = QtWidgets.QApplication.layoutDirection() == Qt.LayoutDirection.RightToLeft
            x, y, lh = 0, r.y(), 0
            for it in self.items:
                hs = it.sizeHint()
                if x and x + hs.width() > r.width():
                    x, y, lh = 0, y + lh + self.gap, 0
                if not test:
                    gx = r.right() - x - hs.width() + 1 if rtl else r.x() + x
                    it.setGeometry(QtCore.QRect(QtCore.QPoint(gx, y), hs))
                x += hs.width() + self.gap
                lh = max(lh, hs.height())
            return y + lh - r.y()

    class SearchOverlay(QtWidgets.QWidget):
        """بحث سريع بأسلوب GameHub: نافذة في الوسط والخلفية مغبّشة، فيها سجل البحث وألعاب مقترحة ونتائج فورية."""
        def __init__(self, main):
            super().__init__(main.centralWidget())
            self.main = main
            self.hide()
            self.panel = QtWidgets.QFrame(self)
            self.panel.setObjectName("spotPanel")
            pv = QtWidgets.QVBoxLayout(self.panel)
            pv.setContentsMargins(0, 0, 0, 14)
            pv.setSpacing(0)
            top = QtWidgets.QHBoxLayout()
            top.setContentsMargins(22, 14, 22, 14)
            ic = QtWidgets.QLabel()
            ic.setPixmap(make_icon("search", "#C9CDD6", 24).pixmap(24, 24))
            top.addWidget(ic)
            self.ed = QtWidgets.QLineEdit()
            self.ed.setObjectName("spotEdit")
            self.ed.setPlaceholderText("ابحث في ألعابك…")
            self.ed.textChanged.connect(self.update_results)
            self.ed.returnPressed.connect(self.open_first)
            self.ed.installEventFilter(self)
            top.addWidget(self.ed, 1)
            pv.addLayout(top)
            ln = QtWidgets.QFrame()
            ln.setObjectName("sideHdrLine")
            ln.setFixedHeight(1)
            pv.addWidget(ln)
            self.body = QtWidgets.QWidget()
            self.bv = QtWidgets.QVBoxLayout(self.body)
            self.bv.setContentsMargins(22, 16, 22, 4)
            self.bv.setSpacing(12)
            pv.addWidget(self.body)
            self.results = []
            self.sel = 0

        # ---------- الإظهار والإخفاء ----------
        def open(self):
            par = self.parentWidget()
            self.setGeometry(par.rect())
            # خلفية مغبّشة: لقطة للصفحة نصغّرها ثم نكبّرها بنعومة (أسرع وأثبت من تأثيرات Qt)
            try:
                shot = par.grab()
                w_, h_ = max(1, shot.width() // 14), max(1, shot.height() // 14)
                small = shot.scaled(w_, h_, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                self.bg = small.scaled(shot.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation)
            except Exception:  # noqa
                self.bg = None
            self.ed.clear()
            self.update_results()
            self.show()
            self.raise_()
            self.ed.setFocus()

        def close_(self):
            self.hide()
            self.bg = None

        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            self.place()

        def place(self):
            w = min(760, max(420, self.width() - 160))
            self.panel.setFixedWidth(w)
            lay = self.panel.layout()
            lay.activate()
            h = lay.totalHeightForWidth(w) if lay.hasHeightForWidth() else lay.totalSizeHint().height()
            self.panel.setFixedHeight(min(max(120, h), self.height() - 80))
            self.panel.move((self.width() - w) // 2, max(60, int(self.height() * 0.14)))

        def paintEvent(self, ev):
            p = QtGui.QPainter(self)
            if getattr(self, "bg", None) is not None:
                p.drawPixmap(0, 0, self.bg)
            p.fillRect(self.rect(), QtGui.QColor(0, 0, 0, 140))
            p.end()

        def mousePressEvent(self, ev):
            if not self.panel.geometry().contains(ev.position().toPoint()):
                self.close_()

        def keyPressEvent(self, ev):
            if ev.key() == Qt.Key.Key_Escape:
                self.close_()
            else:
                super().keyPressEvent(ev)

        def eventFilter(self, obj, ev):
            if obj is self.ed and ev.type() == QtCore.QEvent.Type.KeyPress:
                k = ev.key()
                if k == Qt.Key.Key_Escape:
                    self.close_()
                    return True
                if k in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.results:
                    self.sel = (self.sel + (1 if k == Qt.Key.Key_Down else -1)) % len(self.results)
                    self.paint_sel()
                    return True
            return False

        # ---------- المحتوى ----------
        def clear_body(self):
            while self.bv.count():
                it = self.bv.takeAt(0)
                w = it.widget()
                if w:
                    w.hide()
                    w.deleteLater()
                elif it.layout():
                    lay = it.layout()
                    while lay.count():
                        x = lay.takeAt(0)
                        if x.widget():
                            x.widget().deleteLater()

        def header(self, title, btn_text=None, btn_icon=None, cb=None):
            h = QtWidgets.QHBoxLayout()
            h.addWidget(label(title, "spotHdr"))
            h.addStretch(1)
            if cb:
                b = button(btn_text or "", "spotLink", cb)
                if btn_icon:
                    b.setIcon(make_icon(btn_icon, "#C9CDD6", 18))
                h.addWidget(b)
            self.bv.addLayout(h)

        def chips(self, items):
            box = QtWidgets.QWidget()
            sp = box.sizePolicy()
            sp.setHeightForWidth(True)
            box.setSizePolicy(sp)
            fl = FlowLayout(box, 10)
            for text, cb in items:
                b = button(text, "spotChip", cb)
                fl.addWidget(b)
            self.bv.addWidget(box)

        def update_results(self, *_):
            self.clear_body()
            self.results = []
            q = self.ed.text().strip().lower()
            items = lib_load()
            if not q:
                hist = [h for h in (cfg.get("search_hist") or []) if h][:10]
                if hist:
                    self.header("سجل البحث", "", "trash", self.clear_hist)
                    self.chips([(h, (lambda h=h: self.ed.setText(h))) for h in hist])
                import random
                pick, seen_n = [], set()
                for e in items:
                    n = (e.get("name") or "").strip().lower()
                    if os.path.exists(e.get("path", "")) and n not in seen_n:
                        seen_n.add(n)
                        pick.append(e)
                random.shuffle(pick)
                if pick:
                    self.header("ألعاب من مكتبتك", "تحديث", "refresh", self.update_results)
                    self.chips([(e.get("name") or game_name(e["path"]), (lambda p=e["path"]: self.go_game(p)))
                                for e in pick[:10]])
                if not hist and not pick:
                    self.bv.addWidget(label("مكتبتك فارغة.", "muted"))
            else:
                hits = [e for e in items if q in (e.get("name") or "").lower()]
                hits.sort(key=lambda e: (not (e.get("name") or "").lower().startswith(q), (e.get("name") or "").lower()))
                if not hits:
                    self.bv.addWidget(label("لا توجد لعبة بهذا الاسم في مكتبتك.", "muted"))
                for e in hits[:7]:
                    r = QtWidgets.QFrame()
                    r.setObjectName("spotRow")
                    r.setCursor(Qt.CursorShape.PointingHandCursor)
                    hl = QtWidgets.QHBoxLayout(r)
                    hl.setContentsMargins(10, 8, 10, 8)
                    hl.setSpacing(14)
                    art = WideArt(8)
                    art.setFixedSize(96, 54)
                    art.set_image(find_wide(e, allow_net=False), e.get("name"))
                    hl.addWidget(art)
                    tv = QtWidgets.QVBoxLayout()
                    tv.setSpacing(2)
                    tv.addWidget(label(e.get("name") or "?", "setTitle"))
                    st = game_status(e)[0]
                    tv.addWidget(label(" · ".join(x for x in (e.get("label") or e.get("engine") or "", st) if x), "setDesc"))
                    hl.addLayout(tv, 1)
                    pb = button("▶ تشغيل", "playSmall", (lambda p=e["path"]: (self.remember(), self.close_(), self.main.play(p))))
                    hl.addWidget(pb)
                    r.mouseReleaseEvent = (lambda ev, p=e["path"]: self.go_game(p))
                    self.bv.addWidget(r)
                    self.results.append((r, e["path"]))
                self.sel = 0
                self.paint_sel()
            QtCore.QTimer.singleShot(0, self.place)

        def paint_sel(self):
            for i, (r, _p) in enumerate(self.results):
                r.setProperty("sel", "true" if i == self.sel else "false")
                repolish(r)

        def remember(self):
            q = self.ed.text().strip()
            if not q:
                return
            h = [x for x in (cfg.get("search_hist") or []) if x.lower() != q.lower()]
            cfg["search_hist"] = ([q] + h)[:10]
            save_cfg(cfg)

        def clear_hist(self):
            cfg["search_hist"] = []
            save_cfg(cfg)
            self.update_results()

        def go_game(self, p):
            self.remember()
            self.close_()
            self.main.open_game(p)

        def open_first(self):
            if self.results:
                self.go_game(self.results[self.sel][1])

    class TileGrid(QtWidgets.QWidget):
        """شبكة بطاقات عريضة: عدد الأعمدة وعرض البطاقة يتبعان عرض النافذة فتملأ السطر كاملاً."""
        MINW, MAXW, GAP = 150, 340, 20

        def __init__(self):
            super().__init__()
            self.lay = QtWidgets.QGridLayout(self)
            self.lay.setContentsMargins(0, 0, 0, 0)
            self.lay.setHorizontalSpacing(self.GAP)
            self.lay.setVerticalSpacing(24)
            self.items = []
            self.cols = 0
            self.tw = 0
            self.avail = None
            self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)

        def set_items(self, widgets):
            for w in self.items:
                self.lay.removeWidget(w)
                w.hide()
                w.deleteLater()
            self.items = list(widgets)
            self.cols = 0
            self.relayout()

        def relayout(self, avail=None):
            if avail is None:
                avail = self.avail() if getattr(self, "avail", None) else self.width()
            try:
                avail = int(avail)
            except (TypeError, ValueError):
                avail = 0
            if avail > 50:
                # مثل GameHub: 4 أعمدة ثابتة في الأحجام المعتادة، والبطاقات تكبر مع النافذة
                cols = 2 if avail < 360 else 3 if avail < 500 else 4 if avail < 1150 else 5 if avail < 1450 else 6
                tw = min(self.MAXW, max(120, (avail - self.GAP * (cols - 1)) // cols))
            else:
                cols, tw = 3, self.MINW
            if cols == self.cols and tw == self.tw and self.lay.count() == len(self.items):
                return
            self.cols, self.tw = cols, tw
            for w in self.items:
                self.lay.removeWidget(w)
            for i, w in enumerate(self.items):
                w.set_width(tw)
                self.lay.addWidget(w, i // cols, i % cols, Qt.AlignmentFlag.AlignTop)
                w.show()
            for c in range(cols + 1):
                self.lay.setColumnStretch(c, 0)
            self.lay.setColumnStretch(cols, 1)

        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            self.relayout()

    def status_badge(it):
        """علامة صغيرة بجانب اسم اللعبة: ✓ معرّبة، نسبة، تعريب حي، أو لا شيء."""
        st, tone = game_status(it)
        lb = QtWidgets.QLabel()
        lb.setObjectName("badgeIcon")
        if tone == "ok":
            lb.setPixmap(make_icon("check", colors.get("accent", "#7FE3C9"), 22).pixmap(22, 22))
            lb.setToolTip("معرّبة بالكامل")
        elif tone == "warn":
            lb.setText(st)
            lb.setObjectName("pctBadge")
            lb.setToolTip("نسبة النصوص المعرّبة")
        elif tone == "info":
            lb.setPixmap(make_icon("bolt", colors.get("info", "#B9C2FF"), 20).pixmap(20, 20))
            lb.setToolTip(st)
        elif tone == "bad":
            lb.setText("⚠")
            lb.setToolTip(st)
        return lb

    class Tile(QtWidgets.QFrame):
        """بطاقة لعبة عريضة: الصورة ثم الاسم وحالة التعريب. ضغطة تفتح صفحتها، والزر الأيمن يفتح القائمة."""
        def __init__(self, main, it):
            super().__init__()
            self.main, self.it = main, it
            self.path = it.get("path", "")
            self.setObjectName("gcard")
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip(it.get("name", ""))
            v = QtWidgets.QVBoxLayout(self)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(9)
            self.art = WideArt(14)
            v.addWidget(self.art)
            row = QtWidgets.QHBoxLayout()
            row.setContentsMargins(2, 0, 2, 0)
            row.setSpacing(8)
            self.nm = QtWidgets.QLabel()
            self.nm.setObjectName("cardName")
            self.nm.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(self.nm, 1)
            self.badge = status_badge(it)
            row.addWidget(self.badge)
            v.addLayout(row)
            self.run_pill = pill("●  قيد التشغيل", "run")
            self.run_pill.setParent(self.art)
            self.run_pill.adjustSize()
            self.run_pill.move(12, 12)
            self.run_pill.hide()
            self.nver_pill = None
            if it.get("new_ver"):
                self.nver_pill = pill("⬆  v%s" % it["new_ver"], "ok")
                self.nver_pill.setParent(self.art)
                self.nver_pill.setToolTip("نسخة جديدة متوفرة في صفحة اللعبة")
                self.nver_pill.adjustSize()
            self.set_width(TileGrid.MINW)
            self.set_cover(find_wide(it, allow_net=False))
            self.set_running(self.path in self.main.running)

        def set_width(self, w):
            h = int(w * 0.575)
            self.art.setFixedSize(w, h)
            self.art.grow_pad = max(4, int(w * 0.025))  # مساحة يكبر فيها الإطار عند التمرير
            self.setFixedSize(w, h + 34)
            if getattr(self, "nver_pill", None) is not None:
                self.nver_pill.move(w - self.nver_pill.width() - 12, 12)
            fm = QtGui.QFontMetrics(self.nm.font())
            bw = self.badge.sizeHint().width() if (self.badge.text() or not self.badge.pixmap().isNull()) else 0
            self.nm.setText(fm.elidedText(self.it.get("name", "?"), Qt.TextElideMode.ElideRight, w - bw - 16))

        def set_cover(self, path):
            try:
                self.art.set_image(path, self.it.get("name"))
            except RuntimeError:
                pass  # حُذفت البطاقة قبل وصول الصورة

        def set_running(self, on):
            try:
                self.run_pill.setVisible(bool(on))
            except RuntimeError:
                pass

        def _can_quick_play(self):
            return os.path.exists(self.path) and self.path not in self.main.running

        def _on_play_mark(self, pt):
            if not self.art.play_mark:
                return False
            d = max(28, min(64, self.art.height() // 3))
            c = self.art.geometry().center()
            return (pt.x() - c.x()) ** 2 + (pt.y() - c.y()) ** 2 <= (d / 2 + 6) ** 2

        def enterEvent(self, e):
            self.art.hover = True
            quick = self._can_quick_play()
            self.art.play_mark = quick  # تشغيل سريع من البطاقة مثل منصات الألعاب
            self.art.dim = 55 if quick else 0
            self.art.animate_hover(True)

        def leaveEvent(self, e):
            self.art.hover = False
            self.art.play_mark = False
            self.art.dim = 0
            self.art.animate_hover(False)

        def mouseReleaseEvent(self, e):
            if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
                pt = e.position().toPoint()
                if self._on_play_mark(pt) and self._can_quick_play():
                    self.art.play_mark = False
                    self.art.dim = 0
                    self.art.update()
                    QtCore.QTimer.singleShot(0, lambda p=self.path: self.main.play(p))
                else:
                    QtCore.QTimer.singleShot(0, lambda p=self.path: self.main.open_game(p))

        def build_menu(self):
            return self.main.build_game_menu(self.path, self.it)

        def contextMenuEvent(self, e):
            m = self.build_menu()
            m.exec(e.globalPos())
            m.deleteLater()

    class MediaStage(QtWidgets.QWidget):
        """معرض صفحة اللعبة: صورة كبيرة، مصغّرات للصور والمقاطع، وشريط التشغيل العائم أسفلها."""
        def __init__(self, main, items, name, bar, path=None):
            super().__init__()
            self.main, self.name, self.items, self.path = main, name, list(items), path
            self.n_hidden = 0
            self.cur = -1
            self.player = self.video = self.audio = None
            self.art = WideArt(26)
            self.art.setParent(self)
            self.art.setCursor(Qt.CursorShape.PointingHandCursor)
            self.art.mousePressEvent = lambda e: self.toggle_video()  # ضغطة على الفيديو: إيقاف مؤقت / استئناف
            self.strip = QtWidgets.QScrollArea(self)
            self.strip.setObjectName("thumbStrip")
            self.strip.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            self.strip.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.strip.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.strip.setWidgetResizable(True)
            # أثناء الفيديو يختفي شريط الصور بنعومة، ويظهر إذا اقتربت الفأرة منه (مثل GameHub)
            self.strip_fx = QtWidgets.QGraphicsOpacityEffect(self.strip)
            self.strip_fx.setOpacity(1.0)
            self.strip.setGraphicsEffect(self.strip_fx)
            self.strip_anim = QtCore.QPropertyAnimation(self.strip_fx, b"opacity", self)
            self.strip_anim.setDuration(220)
            self.strip_shown = True
            # الصور أيضاً: بعد ثوانٍ بلا حركة قرب الشريط يختفي، ويعود عند اقتراب الفأرة
            self.strip_idle = QtCore.QTimer(self)
            self.strip_idle.setSingleShot(True)
            self.strip_idle.setInterval(3500)
            self.strip_idle.timeout.connect(self._strip_idle_hide)
            QtCore.QTimer.singleShot(0, self.strip_idle.start)
            self.setMouseTracking(True)
            self.art.setMouseTracking(True)
            self.art.installEventFilter(self)
            self.strip.viewport().installEventFilter(self)
            holder = QtWidgets.QWidget()
            holder.setObjectName("thumbHolder")
            self.tl = QtWidgets.QVBoxLayout(holder)
            self.tl.setContentsMargins(0, 0, 0, 0)
            self.tl.setSpacing(12)
            self.thumbs = []
            for i, it in enumerate(self.items):
                t = WideArt(12)
                t.setCursor(Qt.CursorShape.PointingHandCursor)
                t.set_image(it.get("thumb_local"), name)
                t.play_mark = it.get("kind") == "video"
                t.setToolTip("مقطع: " + (it.get("title") or "") if t.play_mark else "")
                t.mousePressEvent = lambda e, i=i: (self.select(i) if e.button() == Qt.MouseButton.LeftButton else None)
                t.contextMenuEvent = lambda e, i=i: self.item_menu(i, e.globalPos())
                self.tl.addWidget(t)
                self.thumbs.append(t)
            self.add_btn = None
            if path:
                self.add_btn = QtWidgets.QPushButton("＋  إضافة صور")
                self.add_btn.setObjectName("addThumb")
                self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                self.add_btn.setToolTip("أضف صوراً من جهازك إلى معرض هذه اللعبة")
                self.add_btn.clicked.connect(lambda *_: self.main.media_add(self.path))
                self.tl.addWidget(self.add_btn)
            self.tl.addStretch(1)
            self.strip.setWidget(holder)
            self.strip.setVisible(len(self.items) > 1 or bool(path))
            self.art.contextMenuEvent = lambda e: self.item_menu(self.cur, e.globalPos())
            self.bar = bar
            bar.setParent(self)
            self.hold_until = 0.0
            self.select(0, user=False)
            # عرض الصور تلقائياً واحدة تلو الأخرى (يتوقف عند مرور الفأرة، أو بعد اختيارك صورة، أو أثناء مقطع)
            self.auto = QtCore.QTimer(self)
            self.auto.setInterval(6000)
            self.auto.timeout.connect(self.auto_next)
            if sum(1 for it in self.items if it.get("kind") != "video") > 1:
                self.auto.start()

        def auto_next(self):
            try:
                if not self.isVisible() or self.underMouse() or time.time() < self.hold_until:
                    return
                if getattr(self, "playing_video", False):
                    return
                n = len(self.items)
                for k in range(1, n + 1):
                    j = (self.cur + k) % n
                    if self.items[j].get("kind") != "video":
                        break
                else:
                    return
                if j == self.cur:
                    return
                self.select(j, user=False)
                self.strip.ensureWidgetVisible(self.thumbs[j], 0, 12)
                # نجهّز الصورة التالية مسبقاً حتى تظهر بجودتها الكاملة فوراً
                nxt = self.items[(j + 1) % n]
                if nxt.get("full") and not nxt.get("full_local") and nxt.get("kind") != "video":
                    url, ni = nxt["full"], (j + 1) % n

                    def pre():
                        fp = fetch_media_file(url)
                        if fp:
                            self.main.bridge.ui.emit(lambda: self.items[ni].__setitem__("full_local", fp))
                    threading.Thread(target=pre, daemon=True).start()
            except RuntimeError:
                pass

        def item_menu(self, i, pos):
            """قائمة الصورة: تعيينها خلفية أو صورة البطاقة، حفظها، حذفها من المعرض، أو إضافة صور."""
            if not self.path:
                return
            it = self.items[i] if 0 <= i < len(self.items) else None
            m = QtWidgets.QMenu(self.main)
            p, mn = self.path, self.main
            if it and it.get("kind") != "video":
                m.addAction("🖼  اجعلها صورة الخلفية في صفحة اللعبة", lambda: mn.media_set(p, it, "hero"))
                m.addAction("🃏  اجعلها صورة البطاقة في المكتبة", lambda: mn.media_set(p, it, "wide"))
                m.addAction("💾  حفظ الصورة في جهازي…", lambda: mn.media_save(it))
                m.addSeparator()
            if it and it.get("key") not in (None, "wide"):
                m.addAction("🗑  حذف من المعرض" if not it.get("user") else "🗑  حذف هذه الصورة",
                            lambda: mn.media_hide(p, it))
            m.addAction("＋  إضافة صور من جهازي…", lambda: mn.media_add(p))
            if self.n_hidden:
                m.addAction("↩  إظهار الصور المحذوفة (%d)" % self.n_hidden, lambda: mn.media_unhide(p))
            m.exec(pos)
            m.deleteLater()

        def set_thumb(self, i, path):
            try:
                self.items[i]["thumb_local"] = path
                self.thumbs[i].set_image(path)
                if i == self.cur and self.items[i].get("kind") != "video" and not self.items[i].get("full_local"):
                    self.art.set_image(path)
            except (RuntimeError, IndexError):
                pass

        def set_full(self, i, path):
            try:
                self.items[i]["full_local"] = path
                if i == self.cur:
                    self.art.set_image(path)
            except (RuntimeError, IndexError):
                pass

        def stop_video(self):
            try:
                if self.player is not None:
                    self.player.stop()
                was = getattr(self, "playing_video", False)
                self.playing_video = False
                if was:  # انتهى الفيديو: يعود الشريط، ثم يختفي بعد مهلة كالصور
                    self.show_strip(True)
                    self.strip_idle.start()
                self.art.fast = False
                self.art.progress = None
                self.art.play_mark = False
                self.art.dim = 0
            except RuntimeError:
                pass

        def select(self, i, user=True):
            if not self.items:
                self.art.set_image(None, self.name)
                return
            i = max(0, min(i, len(self.items) - 1))
            self.cur = i
            it = self.items[i]
            if user:  # اخترت صورة بنفسك: نوقف العرض التلقائي قليلاً لتتأملها
                self.hold_until = time.time() + 20
            if it.get("kind") == "video":
                self.hold_until = float("inf")
            for j, t in enumerate(self.thumbs):
                t.hover = j == i
                t.dim = 0 if j == i else 80
                t.update()
            self.stop_video()
            self.art.set_image(it.get("full_local") or it.get("thumb_local"), self.name)
            if it.get("kind") == "video":
                if it.get("external"):  # يوتيوب: يُفتح من مصدره مباشرة
                    self.main.video_fallback(it.get("url"), it.get("store"))
                else:
                    self.play_video(it.get("url"))
            elif it.get("full") and not it.get("full_local"):
                url = it["full"]

                def job():
                    fp = fetch_media_file(url)
                    if fp:
                        self.main.bridge.ui.emit(lambda: self.set_full(i, fp))
                threading.Thread(target=job, daemon=True).start()

        def show_strip(self, on):
            if on == self.strip_shown:
                return
            self.strip_shown = on
            self.strip_anim.stop()
            self.strip_anim.setStartValue(self.strip_fx.opacity())
            self.strip_anim.setEndValue(1.0 if on else 0.0)
            self.strip_anim.start()
            self.strip.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, not on)

        def _strip_idle_hide(self):
            try:
                if self.strip.underMouse() or self._near_strip(self.mapFromGlobal(QtGui.QCursor.pos())):
                    self.strip_idle.start()  # الفأرة عنده: نؤجل
                    return
                self.show_strip(False)
            except RuntimeError:
                pass

        def _near_strip(self, pos):
            g = self.strip.geometry().adjusted(-90, -30, 90, 30)
            return g.contains(pos)

        def eventFilter(self, obj, ev):
            try:
                t = ev.type()
                video = getattr(self, "playing_video", False)
                if t == QtCore.QEvent.Type.MouseMove:
                    pos = obj.mapTo(self, ev.position().toPoint())
                    if self._near_strip(pos):
                        self.show_strip(True)
                        self.strip_idle.stop()
                    elif video:
                        self.show_strip(False)
                    elif self.strip_shown and not self.strip_idle.isActive():
                        self.strip_idle.start()
                elif t == QtCore.QEvent.Type.Enter and obj is self.strip.viewport():
                    self.show_strip(True)
                    self.strip_idle.stop()
                elif t == QtCore.QEvent.Type.Leave:
                    if video and obj is self.art:
                        QtCore.QTimer.singleShot(150, lambda: getattr(self, "playing_video", False)
                                                 and not self.strip.underMouse() and self.show_strip(False))
                    else:
                        self.strip_idle.start()
            except RuntimeError:
                pass
            return False

        def play_video(self, url):
            """يعرض الفيديو داخل إطار الصورة نفسه (يملأ الإطار بحوافه الدائرية، بلا أشرطة سوداء)."""
            if not url:
                return
            try:
                from PySide6 import QtMultimedia
                if self.player is None:
                    self.player = QtMultimedia.QMediaPlayer(self)
                    self.audio = QtMultimedia.QAudioOutput(self)
                    self.audio.setVolume(0.6)
                    self.player.setAudioOutput(self.audio)
                    self.sink = QtMultimedia.QVideoSink(self)
                    self.player.setVideoSink(self.sink)
                    self.sink.videoFrameChanged.connect(self._video_frame)
                    self.player.positionChanged.connect(self._video_pos)
                    self.player.playbackStateChanged.connect(self._video_state)
                self.playing_video = True
                QtCore.QTimer.singleShot(1200, lambda: getattr(self, "playing_video", False)
                                         and not self._near_strip(self.mapFromGlobal(QtGui.QCursor.pos()))
                                         and self.show_strip(False))
                self.art.fast = True
                self.art.progress = 0.0
                self.player.setSource(QtCore.QUrl(url))
                self.player.play()
            except Exception:  # noqa — بدون مكتبة الفيديو: نعرض تنزيلها أو نفتح المقطع خارج البرنامج
                it = self.items[self.cur] if 0 <= self.cur < len(self.items) else {}
                self.main.video_fallback(url, it.get("store"), lambda: self.cur >= 0 and self.select(self.cur))

        def _video_frame(self, frame):
            if not getattr(self, "playing_video", False):
                return
            try:
                img = frame.toImage()
                if img.isNull():
                    return
                self.art.pm = QtGui.QPixmap.fromImage(img)
                self.art._cache = None
                self.art.update()
            except RuntimeError:
                pass

        def _video_pos(self, pos):
            try:
                d = self.player.duration()
                if getattr(self, "playing_video", False) and d > 0:
                    self.art.progress = pos / d
            except RuntimeError:
                pass

        def _video_state(self, st):
            try:
                from PySide6 import QtMultimedia
                paused = st == QtMultimedia.QMediaPlayer.PlaybackState.PausedState
                self.art.play_mark = paused and getattr(self, "playing_video", False)
                self.art.dim = 60 if self.art.play_mark else 0
                self.art.update()
            except Exception:  # noqa
                pass

        def toggle_video(self):
            from PySide6 import QtMultimedia
            if self.player is None or not getattr(self, "playing_video", False):
                return False
            if self.player.playbackState() == QtMultimedia.QMediaPlayer.PlaybackState.PlayingState:
                self.player.pause()
            else:
                self.player.play()
            return True

        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            w = self.width()
            ah = max(240, min(520, int(w * 0.48)))
            bh = self.bar.sizeHint().height()
            want = ah + 6
            if self.minimumHeight() != want or self.maximumHeight() != want:
                self.setMinimumHeight(want)
                self.setMaximumHeight(want)
            self.art.setGeometry(0, 0, w, ah)
            tw = max(110, min(180, int(w * 0.15)))
            th = int(tw * 0.56)
            for t in self.thumbs:
                t.setFixedSize(tw, th)
            if self.add_btn is not None:
                self.add_btn.setFixedSize(tw, max(40, th // 2))
            x = w - tw - 22 if self.isRightToLeft() else 22
            self.strip.setGeometry(x, 22, tw, max(th, ah - 44))
            self.strip.raise_()
            bw = self.bar.sizeHint().width()
            self.bar.setGeometry((w - bw) // 2, ah - bh - 22, bw, bh)
            self.bar.raise_()

        def relayout_bar(self):
            """زر التشغيل تغيّر نصه (تشغيل / جاري التشغيل / إنهاء اللعبة): نعيد قياس الشريط حتى لا يُقص النص."""
            try:
                self.bar.adjustSize()
                ah = self.art.height()
                bw, bh = self.bar.sizeHint().width(), self.bar.sizeHint().height()
                self.bar.setGeometry((self.width() - bw) // 2, ah - bh - 22, bw, bh)
                self.bar.raise_()
            except RuntimeError:
                pass

        def wheelEvent(self, e):
            e.ignore()

    def external_game_pids(root):
        """عمليات لعبة ويندوز شغّلها GameHub أو Steam (نعرفها من اسم ملف التشغيل exe في سطر الأوامر)."""
        import subprocess
        try:
            exes = [n for n in os.listdir(root) if n.lower().endswith(".exe") and not SKIP_EXE.search(n)]
        except OSError:
            return []
        pids = []
        for n in exes:
            try:
                out = subprocess.run(["pgrep", "-f", re.escape(n)], capture_output=True, text=True, timeout=5).stdout
                pids += [int(x) for x in out.split() if x.strip().isdigit() and int(x) != os.getpid()]
            except Exception:  # noqa
                pass
        return sorted(set(pids))

    class Main(QtWidgets.QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("معرّب الألعاب  v" + VERSION)
            self.resize(1240, 820)
            self.setMinimumSize(960, 640)
            self.setAcceptDrops(True)
            self.bridge = Bridge()
            self.bridge.log.connect(self.on_log)
            self.bridge.status.connect(self.on_status)
            self.bridge.progress.connect(self.on_progress)
            self.bridge.stage.connect(self.on_stage)
            self.bridge.finished.connect(self.on_finished)
            self.bridge.failed.connect(self.on_failed)
            self.bridge.live.connect(self.on_live)
            self.bridge.ui.connect(lambda fn: fn())
            self.stop = threading.Event()
            self.busy = False
            self.info, self.proj = None, Project()
            self.dirty = False
            self.t0 = time.time()
            self.live_n = 0
            self.running, self.tiles = {}, {}
            self.run_logs = {}
            self.launches = {}
            self.refine_stop = threading.Event()
            self.refine_root = None
            self.refine_queue = []
            self.jq = []              # قائمة انتظار التعريب
            self.jq_paused = set()    # عناصر موقوفة في القائمة (لا تبدأ تلقائياً)
            self.job_from_queue = False
            self.refine_hold = bool(cfg.get("refine_hold"))  # إيقاف التحسين في الخلفية كلياً
            self.refine_paused = set()
            self.refine_info = None
            self.ops_dlg = None
            self.ops_done = []      # العمليات المنتهية في هذه الجلسة
            self._refresh_pending = False
            self.run_timer = QtCore.QTimer(self)
            self.run_timer.timeout.connect(self.poll_running)

            root = QtWidgets.QWidget()
            root.setObjectName("root")
            self.setCentralWidget(root)
            h = QtWidgets.QHBoxLayout(root)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(0)

            # ---- الشريط الجانبي: عمود أيقونات عائم بحواف دائرية ----
            side = QtWidgets.QFrame()
            side.setObjectName("sideWrap")
            side.setFixedWidth(84)
            sw = QtWidgets.QVBoxLayout(side)
            sw.setContentsMargins(12, 14, 10, 14)
            rail = QtWidgets.QFrame()
            rail.setObjectName("rail")
            sw.addWidget(rail)
            sv = QtWidgets.QVBoxLayout(rail)
            sv.setContentsMargins(8, 20, 8, 16)
            sv.setSpacing(12)
            logo = QtWidgets.QToolButton()  # شعار البرنامج، ويتحول لزر رجوع داخل صفحة اللعبة (مثل GameHub)
            logo.setObjectName("logoBtn")
            logo.setText("ع")
            logo.setFixedSize(42, 42)
            logo.setIconSize(QtCore.QSize(22, 22))
            logo.setCursor(Qt.CursorShape.PointingHandCursor)
            logo.setToolTip("معرّب الألعاب — المكتبة")
            logo.clicked.connect(lambda *_: self.logo_clicked())
            self.logo_btn = logo
            sv.addWidget(logo, 0, Qt.AlignmentFlag.AlignHCenter)
            sv.addSpacing(26)
            self.pages = QtWidgets.QStackedWidget()
            self.navs = []
            grp = QtWidgets.QButtonGroup(self)
            self.nav_page = [0, 1, 2, 5, 3]  # زر الشريط ← رقم الصفحة (صفحة اللعبة 4 بلا زر)
            for i, (ic, t) in enumerate([("library", "المكتبة"), ("translate", "مراجعة الترجمة"), ("book", "المسرد"),
                                         ("ops", "العمليات وقائمة الانتظار"), ("settings", "الإعدادات")]):
                b = QtWidgets.QToolButton()
                b.setObjectName("nav")
                b.setToolTip(t)
                b.setIcon(make_icon(ic, "#C9CDD6", 26))
                b.setIconSize(QtCore.QSize(22, 22))
                b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
                b.setCheckable(True)
                b.setFixedSize(48, 48)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.clicked.connect(lambda _=False, i=i: self.pages.currentIndex() != self.nav_page[i]
                                  and self.go(self.nav_page[i]))
                # التبديل من غير نقرة (لوحة المفاتيح / أدوات الوصول) يغيّر الصفحة أيضاً
                b.toggled.connect(lambda on, i=i: on and not getattr(self, "_nav_sync", False)
                                  and self.pages.currentIndex() != self.nav_page[i] and self.go(self.nav_page[i]))
                grp.addButton(b)
                if i == 4:
                    sv.addStretch(1)
                sv.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
                self.navs.append(b)
            self.search_btn = QtWidgets.QToolButton()
            self.search_btn.setObjectName("nav")
            self.search_btn.setIcon(make_icon("search", "#C9CDD6", 24))
            self.search_btn.setIconSize(QtCore.QSize(22, 22))
            self.search_btn.setFixedSize(48, 48)
            self.search_btn.setToolTip("بحث سريع (⌘K)")
            self.search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.search_btn.clicked.connect(lambda *_: self.open_spot())
            self.theme_btn = QtWidgets.QToolButton()
            self.theme_btn.setObjectName("nav")
            self.theme_btn.setIcon(make_icon("theme", "#C9CDD6", 24))
            self.theme_btn.setIconSize(QtCore.QSize(22, 22))
            self.theme_btn.setFixedSize(48, 48)
            self.theme_btn.setToolTip("التبديل بين الوضع الداكن والفاتح")
            self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.theme_btn.clicked.connect(lambda *_: self.toggle_theme())
            sv.insertWidget(sv.indexOf(self.navs[4]), self.search_btn, 0, Qt.AlignmentFlag.AlignHCenter)
            sv.addWidget(self.theme_btn, 0, Qt.AlignmentFlag.AlignHCenter)
            ver = QtWidgets.QPushButton("v" + VERSION)  # ضغطة على رقم الإصدار: فحص التحديث
            ver.setObjectName("verLbl")
            ver.setFlat(True)
            ver.setStyleSheet("QPushButton#verLbl{background:transparent;border:none;padding:2px;}"
                              "QPushButton#verLbl:hover{text-decoration:underline;}")
            ver.setCursor(Qt.CursorShape.PointingHandCursor)
            ver.setToolTip("فحص التحديث الآن")
            ver.clicked.connect(lambda *_: self.check_update_now())
            sv.addWidget(ver)
            h.addWidget(side)
            h.addWidget(self.pages, 1)
            self.side_wrap = side
            self.page_hist = []
            self._cur_page = 0
            self.pages.currentChanged.connect(self.on_page_changed)

            # شريط الحالة يُنشأ أولاً لأن صفحة الإعدادات تحدّثه أثناء بنائها
            sb = self.statusBar()
            self.live_lbl = QtWidgets.QLabel()
            self.prov_lbl = QtWidgets.QLabel()
            sb.addWidget(self.live_lbl, 1)
            self.refine_lbl = QtWidgets.QLabel()
            self.refine_lbl.hide()
            sb.addPermanentWidget(self.refine_lbl)
            self.ops_btn = QtWidgets.QPushButton("📋 العمليات")
            self.ops_btn.setObjectName("link")
            self.ops_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.ops_btn.setToolTip("التعريب والتحسين الجاري وقائمة الانتظار: إيقاف مؤقت، استئناف، ترتيب")
            self.ops_btn.clicked.connect(lambda *_: self.open_ops())
            sb.addPermanentWidget(self.ops_btn)
            # إصدار أحدث وصل إلى الجهاز أثناء عمل البرنامج: زر لإعادة التشغيل به فوراً
            self.update_btn = QtWidgets.QPushButton()
            self.update_btn.setObjectName("accentPill")
            self.update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.update_btn.clicked.connect(lambda *_: self.restart_new_version())
            self.update_btn.hide()
            sb.addPermanentWidget(self.update_btn)
            sb.addPermanentWidget(self.prov_lbl)
            self.upd_timer = QtCore.QTimer(self)
            self.upd_timer.timeout.connect(self.check_new_version)
            self.upd_timer.start(15000)
            # التحديث التلقائي من GitHub: بعد الفتح بقليل ثم كل نصف ساعة (في الخلفية)
            self.gh_upd_timer = QtCore.QTimer(self)
            self.gh_upd_timer.timeout.connect(self.github_update_bg)
            self.gh_upd_timer.start(30 * 60 * 1000)
            # ألعاب حدّثها Steam / itch بعد تعريبها: نعيد تعريبها من الذاكرة تلقائياً
            self.gupd_timer = QtCore.QTimer(self)
            self.gupd_timer.timeout.connect(lambda: self.game_updates_bg())
            self.gupd_timer.start(20 * 60 * 1000)
            QtCore.QTimer.singleShot(25000, lambda: self.game_updates_bg())
            # «نسخة جديدة متوفرة» لألعاب F95zone و itch.io (كل لعبة تُفحص مرة يومياً)
            self.nver_timer = QtCore.QTimer(self)
            self.nver_timer.timeout.connect(lambda: self.new_versions_bg())
            self.nver_timer.start(3 * 3600 * 1000)
            QtCore.QTimer.singleShot(60000, lambda: self.new_versions_bg())
            if os.name != "nt":  # أُضيف البرنامج إلى Steam (الدك)؟ نضع غلافه وصوره تلقائياً
                def _self_art():
                    try:
                        n = steam_self_art(lambda m: None)
                    except Exception:  # noqa
                        n = 0
                    if n:
                        self.bridge.ui.emit(lambda: self.statusBar().showMessage(
                            "🖼 وضعت غلاف «معرّب الألعاب» وصوره في مكتبة Steam — تظهر بعد إعادة تشغيل Steam. "
                            "الأيقونة في: " + os.path.join(CACHE_DIR, "steam-art", "icon_256.png"), 15000))
                QtCore.QTimer.singleShot(8000, lambda: threading.Thread(target=_self_art, daemon=True).start())
            QtCore.QTimer.singleShot(12000, self.github_update_bg)

            self.pages.addWidget(self.build_home())
            self.pages.addWidget(self.build_editor())
            self.pages.addWidget(self.build_glossary())
            self.pages.addWidget(self.build_settings())
            self.pages.addWidget(self.build_game_page())
            self.pages.addWidget(self.build_ops_page())

            self.update_prov_label()

            # ---- اختصارات ----
            QtGui.QShortcut(QtGui.QKeySequence("Ctrl+S"), self).activated.connect(lambda *_: self.save_to_game())
            QtGui.QShortcut(QtGui.QKeySequence("Ctrl+F"), self).activated.connect(lambda *_: self.focus_search())
            QtGui.QShortcut(QtGui.QKeySequence("Ctrl+O"), self).activated.connect(lambda *_: self.pick_folder())
            QtGui.QShortcut(QtGui.QKeySequence("Ctrl+K"), self).activated.connect(lambda *_: self.open_spot())

            # ---- الترجمة المباشرة ----
            self.live = LiveServer(lambda: make_live_translator(cfg), lambda: cfg_wrap(cfg),
                                   lambda k, t: self.bridge.live.emit(k, t))
            threading.Thread(target=rgss_ui_live_loop, args=(self.live,), daemon=True).start()
            if self.live.start():
                self.live_lbl.setText("🟢 الترجمة المباشرة جاهزة (Unity و Ren'Py و RPG Maker أثناء اللعب)")
            else:
                self.live_lbl.setText("⚪ الترجمة المباشرة تعمل في نافذة أخرى من البرنامج")
            self.go(0)
            self.refresh_library()
            gh_t = QtCore.QTimer(self)  # لعبة تُثبَّت في GameHub والبرنامج مفتوح تظهر خلال دقيقة
            gh_t.timeout.connect(lambda: self.pages.currentIndex() == 0 and self.gamehub_auto_sync())
            gh_t.start(60000)

            def _upgrade():
                n = renpy_upgrade_all(lambda m: None)
                if n:
                    self.bridge.ui.emit(lambda: self.statusBar().showMessage(
                        "✔ حُدِّث التعريب والخط العربي في %d لعبة Ren'Py" % n, 10000))
            threading.Thread(target=_upgrade, daemon=True).start()
            QtCore.QTimer.singleShot(4000, self.resume_refines)
            QtCore.QTimer.singleShot(2500, self.track_moved_games)

        # ================= الصفحة الرئيسية: مكتبة الألعاب =================
        def build_home(self):
            main_ = self

            class HomePage(QtWidgets.QWidget):
                def showEvent(self, ev):
                    super().showEvent(ev)
                    QtCore.QTimer.singleShot(0, main_.align_side)

                def resizeEvent(self, ev):
                    super().resizeEvent(ev)
                    main_.align_side()
                    side = getattr(main_, "home_side", None)
                    if side is not None:
                        side.setVisible(self.width() >= 1020)
                    for g in getattr(main_, "grids", []):
                        try:
                            g.relayout()
                        except RuntimeError:
                            pass
            page = HomePage()
            outer = QtWidgets.QHBoxLayout(page)
            outer.setContentsMargins(26, 22, 30, 0)
            outer.setSpacing(30)
            left = QtWidgets.QVBoxLayout()
            left.setSpacing(18)

            ttl = QtWidgets.QLabel("ألعابي")
            ttl.setStyleSheet("font-size: 34px; font-weight: 800; background: transparent;")
            left.addWidget(ttl)
            # ---- شريط الأدوات: التصفية والترتيب والإضافة والبحث ----
            hdr = QtWidgets.QHBoxLayout()
            hdr.setSpacing(12)
            self.lib_filter = cfg.get("lib_filter", "all")
            self.lib_filter_cb = QtWidgets.QComboBox()
            self.lib_filter_cb.setObjectName("pillCombo")
            self.lib_filter_cb.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents)
            for k, t in (("all", "الكل"), ("done", "معرّبة"), ("part", "قيد التعريب"), ("none", "غير معرّبة"),
                         ("win", "ألعاب ويندوز")):
                self.lib_filter_cb.addItem(t, k)
            self.lib_filter_cb.setCurrentIndex(max(0, self.lib_filter_cb.findData(self.lib_filter)))

            def _filter_changed(_i):
                self.lib_filter = self.lib_filter_cb.currentData() or "all"
                cfg["lib_filter"] = self.lib_filter
                save_cfg(cfg)
                self.refresh_library()
            self.lib_filter_cb.currentIndexChanged.connect(_filter_changed)
            hdr.addWidget(self.lib_filter_cb)
            self.lib_sort = QtWidgets.QComboBox()
            self.lib_sort.setObjectName("pillCombo")
            self.lib_sort.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents)
            self.lib_sort.addItems(["آخر نشاط", "الاسم (أ - ي)", "وقت اللعب"])
            self.lib_sort.setCurrentIndex(int(cfg.get("lib_sort", 0)))
            self.lib_sort.currentIndexChanged.connect(lambda i: (cfg.__setitem__("lib_sort", i), save_cfg(cfg),
                                                                  self.refresh_library()))
            hdr.addWidget(self.lib_sort)
            sep = QtWidgets.QFrame()
            sep.setObjectName("vsep")
            sep.setFixedSize(1, 30)
            hdr.addWidget(sep)
            self.main_btn = button("إضافة لعبة", "pillBtn", None, "إضافة لعبة لمكتبتك (Ctrl+O لاختيار مجلد)")
            self.main_btn.setIcon(make_icon("plus", "#C9CDD6", 20))
            add_menu = QtWidgets.QMenu(self.main_btn)
            add_menu.addAction("📁  اختيار مجلد لعبة…", self.pick_folder)
            add_menu.addAction("📄  اختيار ملف تشغيلها (exe أو app)…", self.pick_file)
            add_menu.addSeparator()
            add_menu.addAction("🔍  اكتشاف ألعابي المثبتة تلقائياً", self.discover_ui)
            self.main_btn.setMenu(add_menu)
            hdr.addWidget(self.main_btn)
            self.batch_btn = button("", "pillIcon", self.batch_ui,
                                    "تحديث الكل: تطبيق آخر إصلاحات التعريب على كل ألعابك، أو تعريب عدة ألعاب ورا بعض")
            self.batch_btn.setIcon(make_icon("refresh", "#C9CDD6", 20))
            hdr.addWidget(self.batch_btn)
            hdr.addStretch(1)
            self.lib_search = QtWidgets.QLineEdit()
            self.lib_search.setObjectName("searchBox")
            self.lib_search.setPlaceholderText("ابحث في ألعابك...")
            self.lib_search.setClearButtonEnabled(True)
            self.lib_search.setMinimumWidth(160)
            self.lib_search.setMaximumWidth(260)
            self.lib_search.addAction(make_icon("search", "#8A90A0", 20), QtWidgets.QLineEdit.ActionPosition.LeadingPosition)
            self.lib_search.textChanged.connect(lambda *_: self.refresh_library())
            hdr.addWidget(self.lib_search)
            left.addLayout(hdr)

            # بطاقة التقدم
            self.prog_card = card()
            pv = QtWidgets.QVBoxLayout(self.prog_card)
            pv.setContentsMargins(20, 14, 20, 14)
            top = QtWidgets.QHBoxLayout()
            self.job_title = label("", "h2")
            top.addWidget(self.job_title, 1)
            top.addWidget(button("📋 العمليات", None, lambda: self.open_ops()))
            self.cancel_btn = button("⏹ إيقاف", "danger", self.cancel)
            top.addWidget(self.cancel_btn)
            self.close_prog = button("✕", None, lambda: self.prog_card.hide(), "إخفاء")
            top.addWidget(self.close_prog)
            pv.addLayout(top)
            st = QtWidgets.QHBoxLayout()
            self.stage_lbls = []
            for i, s in enumerate(STAGES):
                lb = label("%d  %s" % (i + 1, s), "stage")
                st.addWidget(lb)
                self.stage_lbls.append(lb)
                if i < len(STAGES) - 1:
                    st.addWidget(label("←", "muted"))
            st.addStretch(1)
            pv.addLayout(st)
            self.pbar = QtWidgets.QProgressBar()
            self.pbar.setTextVisible(False)
            pv.addWidget(self.pbar)
            sl = QtWidgets.QHBoxLayout()
            self.status_lbl = label("", None, True)
            sl.addWidget(self.status_lbl, 1)
            self.eta_lbl = label("", "muted")
            sl.addWidget(self.eta_lbl)
            pv.addLayout(sl)
            self.log_toggle = button("عرض التفاصيل ▾", "link", self.toggle_log)
            pv.addWidget(self.log_toggle, 0, Qt.AlignmentFlag.AlignRight)
            self.logw = QtWidgets.QPlainTextEdit()
            self.logw.setReadOnly(True)
            self.logw.setMaximumHeight(150)
            self.logw.hide()
            pv.addWidget(self.logw)
            self.prog_card.hide()
            left.addWidget(self.prog_card)

            class _ShowWatch(QtCore.QObject):  # ظهور/اختفاء بطاقة التقدم: نعيد محاذاة اللوحة الجانبية تلقائياً
                def eventFilter(self_, obj, ev):
                    if ev.type() in (QtCore.QEvent.Type.Show, QtCore.QEvent.Type.Hide, QtCore.QEvent.Type.Resize):
                        QtCore.QTimer.singleShot(0, main_.align_side)
                        QtCore.QTimer.singleShot(60, main_.align_side)
                    return False
            self._prog_watch = _ShowWatch(page)
            self.prog_card.installEventFilter(self._prog_watch)

            # حالة فارغة: منطقة إفلات كبيرة
            self.home_stack = QtWidgets.QStackedWidget()
            self.drop = QtWidgets.QFrame()
            self.drop.setObjectName("drop")
            dv = QtWidgets.QVBoxLayout(self.drop)
            dv.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon = label("🎮")
            icon.setStyleSheet("font-size: 60px;")
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dv.addWidget(icon)
            t = label("مكتبتك فارغة — اسحب مجلد لعبة إلى هنا لتعريبها", "h2")
            t.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dv.addWidget(t)
            hint = label("بعد التعريب تظهر اللعبة هنا بصورتها، وتشغّلها مباشرة بضغطة «تشغيل».\n"
                         "Ren'Py • RPG Maker MV/MZ و XP/VX/VX Ace • Unity • Twine • TyranoScript • QSP • Godot • Unreal", "muted")
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dv.addWidget(hint)
            dv.addSpacing(10)
            big = button("🔍  اكتشاف ألعابي المثبتة تلقائياً", "primary", self.discover_ui)
            dv.addWidget(big, 0, Qt.AlignmentFlag.AlignCenter)
            dv.addWidget(button("أو اختر مجلد لعبة بنفسك", "link", self.pick_folder), 0, Qt.AlignmentFlag.AlignCenter)
            self.home_stack.addWidget(self.drop)

            class LibScroll(QtWidgets.QScrollArea):
                def resizeEvent(self, ev):
                    super().resizeEvent(ev)
                    for g in getattr(main_, "grids", []):
                        try:
                            g.relayout()
                        except RuntimeError:
                            pass
            scroll = LibScroll()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.lib_scroll = scroll
            body = QtWidgets.QWidget()
            body.setObjectName("scrollBody")
            self.sections_box = QtWidgets.QVBoxLayout(body)
            self.sections_box.setContentsMargins(0, 10, 4, 30)
            self.sections_box.setSpacing(34)
            self.sections_box.addStretch(1)
            self.sections = []
            self.grids = []
            self.sections_box.insertWidget(0, self.build_lib_hero())
            scroll.setWidget(body)
            self.home_stack.addWidget(scroll)
            left.addWidget(self.home_stack, 1)
            outer.addLayout(left, 1)

            # ---- اللوحة الجانبية: تابع اللعب + مكتبتك + خدمة الترجمة + الاكتشاف ----
            self.home_side = QtWidgets.QScrollArea()
            self.home_side.setWidgetResizable(True)
            self.home_side.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            self.home_side.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.home_side.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # يُمرَّر بعجلة الماوس
            self.home_side.setFixedWidth(290)
            side_body = QtWidgets.QWidget()
            side_body.setObjectName("scrollBody")
            sd = QtWidgets.QVBoxLayout(side_body)
            sd.setContentsMargins(0, 118, 6, 20)
            self.side_lay = sd
            sd.setSpacing(16)

            def side_card(title, icon_name):
                f = QtWidgets.QFrame()
                f.setObjectName("sideCard")
                fv = QtWidgets.QVBoxLayout(f)
                fv.setContentsMargins(0, 0, 0, 0)
                fv.setSpacing(0)
                hr = QtWidgets.QHBoxLayout()
                hr.setContentsMargins(18, 12, 14, 12)
                hr.setSpacing(10)
                ic = QtWidgets.QLabel()
                ic.setPixmap(make_icon(icon_name, "#C9CDD6", 22).pixmap(22, 22))
                hr.addWidget(ic)
                hr.addWidget(label(title, "sideTitle"), 1)
                fv.addLayout(hr)
                ln = QtWidgets.QFrame()  # خط تحت العنوان يمتد لعرض البطاقة كاملاً
                ln.setObjectName("sideHdrLine")
                ln.setFixedHeight(1)
                fv.addWidget(ln)
                lv = QtWidgets.QVBoxLayout()
                lv.setContentsMargins(16, 14, 16, 16)
                lv.setSpacing(12)
                fv.addLayout(lv)
                sd.addWidget(f)
                f._hdr = hr
                return f, lv


            def avatar(letter, hue, size=44):
                av = QtWidgets.QLabel(letter)
                av.setFixedSize(size, size)
                av.setAlignment(Qt.AlignmentFlag.AlignCenter)
                av.setStyleSheet("background: %s; color: white; border-radius: %dpx; font-size: %dpx; font-weight: 800;"
                                 % (QtGui.QColor.fromHsv(hue, 150, 170).name(), size // 2, size // 2 - 4))
                return av

            def stats_box(keys):
                inner = QtWidgets.QFrame()
                inner.setObjectName("innerCard")
                il = QtWidgets.QHBoxLayout(inner)
                il.setContentsMargins(8, 12, 8, 12)
                il.setSpacing(2)
                vals = {}
                for k, cap in keys:
                    col = QtWidgets.QVBoxLayout()
                    col.setSpacing(5)
                    c1 = label(cap, "statCap")
                    c1.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    c2 = label("0", "statBig")
                    c2.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    col.addWidget(c1)
                    col.addWidget(c2)
                    il.addLayout(col, 1)
                    vals[k] = c2
                return inner, vals
            STATS = (("games", "الألعاب"), ("done", "المعرّبة"), ("time", "وقت اللعب"))

            # بطاقة المكتبة (مثل بطاقة الملف الشخصي في GameHub)
            lc, ll = side_card("مكتبتك", "chart")
            who = QtWidgets.QHBoxLayout()
            who.setSpacing(12)
            who.addWidget(avatar("ع", 150))
            wv = QtWidgets.QVBoxLayout()
            wv.setSpacing(2)
            wv.addWidget(label("معرّب الألعاب", "contName"))
            self.lib_count = label("", "muted")
            wv.addWidget(self.lib_count)
            who.addLayout(wv, 1)
            ll.addLayout(who)
            box, self.stat_vals = stats_box(STATS)
            ll.addWidget(box)

            # بطاقات الحسابات: F95zone و itch.io
            self.acct_ui = {}
            for kind, title, ic in (("f95", "F95zone", "globe"), ("itch", "itch.io", "globe")):
                f, lv = side_card(title, ic)
                st = pill("", None)
                f._hdr.addWidget(st)
                rb = button("", "pillIcon", lambda: self.accounts_check(force=True), "التحقق من الحساب الآن")
                rb.setIcon(make_icon("refresh", "#C9CDD6", 18))
                f._hdr.addWidget(rb)
                on = QtWidgets.QWidget()
                ov = QtWidgets.QVBoxLayout(on)
                ov.setContentsMargins(0, 0, 0, 0)
                ov.setSpacing(12)
                row = QtWidgets.QHBoxLayout()
                row.setSpacing(12)
                av = avatar("?", 20 if kind == "f95" else 350)
                row.addWidget(av)
                nv = QtWidgets.QVBoxLayout()
                nv.setSpacing(2)
                nm = label("", "contName")
                sub = label("", "muted")
                for w_ in (nm, sub):
                    w_.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
                nv.addWidget(nm)
                nv.addWidget(sub)
                row.addLayout(nv, 1)
                ov.addLayout(row)
                sbox, svals = stats_box(STATS)
                ov.addWidget(sbox)
                lv.addWidget(on)
                off = QtWidgets.QFrame()
                off.setObjectName("innerCard")
                fv = QtWidgets.QHBoxLayout(off)
                fv.setContentsMargins(12, 12, 12, 12)
                if kind == "f95":
                    lb = button("تسجيل الدخول إلى F95zone", "pillBtn", lambda: (self.f95_login_dialog(), self.accounts_check(True)))
                else:
                    lb = button("ربط حساب itch.io", "pillBtn", self.itch_link_dialog)
                fv.addWidget(lb, 1)
                lv.addWidget(off)
                self.acct_ui[kind] = dict(state=st, on=on, off=off, av=av, name=nm, sub=sub, vals=svals)
            self.acct_info = {}
            QtCore.QTimer.singleShot(1500, lambda: self.accounts_check())
            sd.addStretch(1)
            self.home_side.setWidget(side_body)
            outer.addWidget(self.home_side)
            return page

        def align_side(self):
            try:
                # اللوحة الجانبية تبدأ مع أول محتوى تحت شريط الأدوات: بطاقة التقدم إن ظهرت، وإلا الأقسام
                pc = getattr(self, "prog_card", None)
                ref = pc if (pc is not None and pc.isVisible()) else self.home_stack
                top = ref.geometry().top() - 22 + 10  # نفس الموضع دائماً: تحت شريط الأدوات مباشرة، فلا تتحرك
                m = self.side_lay.contentsMargins()
                if top > 0 and m.top() != top:
                    self.side_lay.setContentsMargins(m.left(), top, m.right(), m.bottom())
            except (AttributeError, RuntimeError):
                pass

        @staticmethod
        def game_platform(e):
            u = ((e.get("page_url") or "") + " " + (e.get("source") or "")).lower()
            if "f95zone" in u:
                return "f95"
            if "itch.io" in u:
                return "itch"
            return None

        def accounts_side_update(self, items=None):
            """يحدّث بطاقات الحسابات في اللوحة الجانبية من الحالة المحفوظة (بلا اتصال بالإنترنت)."""
            if not getattr(self, "acct_ui", None):
                return
            if items is None:
                items = lib_load()
            c = load_cfg()
            linked = {"f95": bool(c.get("f95_cookie")), "itch": bool(c.get("itch_key"))}
            names = {"f95": c.get("f95_user") or "", "itch": c.get("itch_user") or ""}
            for kind, ui in self.acct_ui.items():
                info = self.acct_info.get(kind)  # None = لم نتحقق بعد، أو ("ok"|"bad"|"net", الاسم)
                on = linked[kind]
                ui["on"].setVisible(on)
                ui["off"].setVisible(not on)
                if not on:
                    tone, txt = None, "غير مرتبط"
                elif info is None:
                    tone, txt = None, "جاري التحقق"
                elif info[0] == "ok":
                    tone, txt = "ok", "متصل"
                elif info[0] == "net":
                    tone, txt = "warn", "لا يمكن الوصول"
                else:
                    tone, txt = "bad", "انتهت الجلسة"
                ui["state"].setText(txt)
                ui["state"].setProperty("tone", tone or "")
                repolish(ui["state"])
                nm = (info[1] if info and info[1] else names[kind]) or "حسابك"
                ui["name"].setText(nm)
                ui["av"].setText((nm[:1] or "?").upper())
                mine = [x for x in items if self.game_platform(x) == kind]
                ui["sub"].setText("%d لعبة من %s في مكتبتك" % (len(mine), "F95zone" if kind == "f95" else "itch.io"))
                secs = sum(x.get("playtime") or 0 for x in mine)
                ui["vals"]["games"].setText(str(len(mine)))
                ui["vals"]["done"].setText(str(sum(1 for x in mine if game_status(x)[1] in ("ok", "info"))))
                ui["vals"]["time"].setText(("%.0f س" % (secs / 3600)) if secs >= 3600 else ("%d د" % (secs // 60)))

        def accounts_check(self, force=False):
            """يتحقق من الحسابات في الخلفية (مرة عند التشغيل، أو عند الضغط على زر التحديث)."""
            if getattr(self, "_acct_checking", False) or (self.acct_info and not force):
                return
            self._acct_checking = True
            c = load_cfg()
            self.acct_info = {}
            self.accounts_side_update()

            def job():
                res = {}
                if c.get("f95_cookie"):
                    try:
                        n = f95_whoami()
                        res["f95"] = ("ok", n) if n else ("bad", None)
                    except Exception:  # noqa
                        res["f95"] = ("net", None)
                if c.get("itch_key"):
                    try:
                        n = itch_whoami()
                        res["itch"] = ("ok", n) if n else ("bad", None)
                        if n:
                            cc = load_cfg()
                            if cc.get("itch_user") != n:
                                cc["itch_user"] = n
                                save_cfg(cc)
                    except Exception as ex:  # noqa
                        res["itch"] = ("bad" if re.search(r"401|403|invalid", str(ex), re.I) else "net", None)

                def done():
                    self._acct_checking = False
                    self.acct_info = res
                    try:
                        self.accounts_side_update()
                    except RuntimeError:
                        pass
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        def itch_link_dialog(self):
            k, ok = QtWidgets.QInputDialog.getText(
                self, "ربط حساب itch.io",
                "الصق مفتاح API من صفحة إعدادات حسابك في itch.io:\n" + ITCH_KEYS_URL)
            k = (k or "").strip()
            if not ok or not k:
                return
            c = load_cfg()
            c["itch_key"] = k
            c.pop("itch_user", None)
            save_cfg(c)
            try:
                os.remove(os.path.join(CACHE_DIR, "itch_owned.json"))
            except OSError:
                pass
            self.accounts_check(force=True)

        def build_lib_hero(self):
            """لافتة كبيرة أعلى المكتبة لآخر لعبة لعبتها (مثل الصفحة الرئيسية في GameHub)."""
            main_ = self

            class Hero(WideArt):
                def resizeEvent(self, ev):
                    super().resizeEvent(ev)
                    h = max(200, min(330, int(self.width() * 0.3)))
                    if self.height() != h:
                        self.setFixedHeight(h)

                def mouseReleaseEvent(self, ev):
                    if ev.button() == Qt.MouseButton.LeftButton and main_.hero_path:
                        main_.open_game(main_.hero_path)

                def enterEvent(self, e):
                    self.hover = True
                    self.update()

                def leaveEvent(self, e):
                    self.hover = False
                    self.update()
            hero = Hero(22)
            hero.shade = True
            hero.setFixedHeight(260)
            hero.setCursor(Qt.CursorShape.PointingHandCursor)
            hv = QtWidgets.QVBoxLayout(hero)
            hv.setContentsMargins(34, 26, 34, 28)
            hv.setSpacing(8)
            tag = QtWidgets.QLabel("تابع اللعب")
            tag.setStyleSheet("color: rgba(255,255,255,0.85); font-size: 13px; font-weight: 600;"
                              "background: rgba(255,255,255,0.14); border-radius: 10px; padding: 4px 12px;")
            hv.addWidget(tag, 0, Qt.AlignmentFlag.AlignLeft)
            hv.addStretch(1)
            self.hero_title = QtWidgets.QLabel()
            self.hero_title.setStyleSheet("color: white; font-size: 30px; font-weight: 800; background: transparent;")
            self.hero_title.setMaximumWidth(620)
            hv.addWidget(self.hero_title, 0, Qt.AlignmentFlag.AlignLeft)
            self.hero_meta = QtWidgets.QLabel()
            self.hero_meta.setStyleSheet("color: rgba(255,255,255,0.78); font-size: 14px; background: transparent;")
            hv.addWidget(self.hero_meta, 0, Qt.AlignmentFlag.AlignLeft)
            hv.addSpacing(8)
            br = QtWidgets.QHBoxLayout()
            br.setSpacing(10)
            self.hero_play = button("▶  تشغيل", "playSmall", lambda: self.hero_path and self.play(self.hero_path))
            self.hero_play.setMinimumWidth(150)
            br.addWidget(self.hero_play)
            self.hero_more = button("صفحة اللعبة", "pillBtn", lambda: self.hero_path and self.open_game(self.hero_path))
            br.addWidget(self.hero_more)
            br.addStretch(1)
            hv.addLayout(br)
            self.cont_art = hero
            self.cont_card = hero
            self.hero_path = None
            hero.hide()
            return hero

        def update_home_hero(self, items):
            recent = [x for x in items if x.get("last_played") and os.path.exists(x.get("path", ""))]
            # إحصائيات المكتبة
            try:
                done_n = sum(1 for x in items if game_status(x)[1] in ("ok", "info"))
                secs = sum(x.get("playtime") or 0 for x in items)
                self.stat_vals["games"].setText(str(len(items)))
                self.stat_vals["done"].setText(str(done_n))
                self.stat_vals["time"].setText(("%.0f س" % (secs / 3600)) if secs >= 3600 else ("%d د" % (secs // 60)))
                texts = sum(x.get("done") or 0 for x in items)
                self.lib_count.setText(("{:,} نص مترجم في كل ألعابك".format(texts)) if texts else "")
                self.lib_count.setText("%d لعبة%s" % (len(items), (" • " + "{:,} نص مترجم".format(texts)) if texts else ""))
                self.accounts_side_update(items)
            except Exception as ex:  # noqa
                _diag("side panel: %r" % ex)
            if not recent:
                self.cont_card.hide()
                self.hero_path = None
                return
            e = max(recent, key=lambda x: x.get("last_played") or 0)
            self.hero_path = e.get("path")
            self.cont_card.show()
            self.hero_title.ensurePolished()
            fm = QtGui.QFontMetrics(self.hero_title.font())
            self.hero_title.setText(fm.elidedText(e.get("name", ""), Qt.TextElideMode.ElideRight, 600))
            self.hero_title.setToolTip(e.get("name", ""))
            pt = fmt_playtime(e.get("playtime"))
            self.hero_meta.setText(" · ".join(x for x in ("آخر لعب " + fmt_ago(e.get("last_played")), pt) if x))
            running = self.hero_path in self.running
            self.hero_play.setText("●  قيد التشغيل" if running else "▶  تشغيل")
            self.hero_play.setEnabled(not running)
            self.cont_art.set_image(find_hero(e, allow_net=False) or find_wide(e, allow_net=False), e.get("name"))
            self.ensure_hero(e, lambda path, w=self.cont_art, n=e.get("name"), p=self.hero_path:
                             self.hero_path == p and w.set_image(path, n))

        def ensure_hero(self, e, apply):
            """يجلب الصورة العريضة من الإنترنت مرة يومياً على الأكثر، ثم يعرضها."""
            if find_hero(e, allow_net=False) or time.time() - (e.get("hero_tried") or 0) < 86400:
                return
            lib_set(e.get("path"), hero_tried=time.time())

            def job():
                hp = find_hero(e, allow_net=True)
                if hp:
                    self.bridge.ui.emit(lambda: apply(hp))
            threading.Thread(target=job, daemon=True).start()

        # ================= الألعاب المنقولة يدوياً =================
        def track_moved_games(self):
            """في الخلفية: يعطي الألعاب بصمة، ويبحث عن المفقودة منها وينقل بياناتها لمكانها الجديد."""
            if getattr(self, "_tracking", False):
                return
            self._tracking = True

            def work():
                moved = []
                try:
                    lib_ensure_marks()
                    for old, new in find_moved_games():
                        migrate_game_path(old, new)
                        moved.append((old, new))
                    lib_ensure_marks()
                except Exception:  # noqa
                    pass

                def done():
                    self._tracking = False
                    if not moved:
                        return
                    self.refresh_library()
                    names = ["%s ← %s" % ((lib_get(n) or {}).get("name") or game_name(n),
                                          os.path.basename(os.path.dirname(n))) for _o, n in moved]
                    self.statusBar().showMessage("✔ وجدت ألعاباً نقلتها وحدّثت مكانها: " + "، ".join(names), 15000)
                    if getattr(self, "game_path", None) and self.pages.currentIndex() == 4:
                        for o, n in moved:
                            if os.path.abspath(o) == os.path.abspath(self.game_path):
                                self.open_game(n)
                self.bridge.ui.emit(done)
            threading.Thread(target=work, daemon=True).start()

        def gamehub_bepinex_hint(self, p):
            """ألعاب Unity في GameHub: ملف الترجمة (winhttp.dll) لا يعمل إلا بإعداد واحد في GameHub.
            إن لم يسبق أن عمل في هذه اللعبة نشرح الخطوة مرة واحدة."""
            e = lib_get(p) or {}
            root = e.get("path") or p
            if e.get("engine") != "unity" or not os.path.exists(os.path.join(root, "winhttp.dll")):
                return
            if os.path.exists(os.path.join(root, "BepInEx", "LogOutput.log")) or e.get("gh_hint_shown"):
                return
            lib_set(p, gh_hint_shown=True)
            d = QtWidgets.QMessageBox(self)
            d.setWindowTitle("خطوة واحدة للتعريب أثناء اللعب")
            d.setText("حتى يعرّب البرنامج «%s» أثناء اللعب، فعّل ملف الترجمة في GameHub مرة واحدة:\n\n"
                      "1. في GameHub افتح صفحة اللعبة واضغط ⋮ بجانب Play ثم Game Settings\n"
                      "2. من General اضغط + بجانب Environment variables\n"
                      "3. اكتب في المفتاح: WINEDLLOVERRIDES\n"
                      "   وفي القيمة: winhttp=n,b\n"
                      "4. أغلق اللعبة وشغّلها من جديد\n\n"
                      "أول تشغيل بعدها يأخذ دقيقة أو دقيقتين لتجهيز الترجمة." % (e.get("name") or game_name(root)))
            cp = d.addButton("نسخ القيمة", QtWidgets.QMessageBox.ButtonRole.ActionRole)
            d.addButton("حسناً", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
            d.exec()
            if d.clickedButton() is cp:
                QtWidgets.QApplication.clipboard().setText("winhttp=n,b")

        def gamehub_auto_sync(self):
            """ألعاب GameHub تظهر في المكتبة وحدها، بلا «اكتشاف» ولا إضافة يدوية."""
            if sys.platform != "darwin" or getattr(self, "_gh_syncing", False):
                return
            self._gh_syncing = True

            def work():
                try:
                    added = gamehub_sync()
                except Exception as ex:  # noqa
                    _diag("gamehub sync: %r" % ex)
                    added = []

                def done():
                    self._gh_syncing = False
                    if added:
                        self.refresh_library()
                        self.statusBar().showMessage("✔ أُضيفت من GameHub تلقائياً: " + "، ".join(added), 12000)
                self.bridge.ui.emit(done)
            threading.Thread(target=work, daemon=True).start()

        def relocate_game(self, p):
            e = lib_get(p) or {}
            start = os.path.dirname(os.path.dirname(os.path.abspath(p)))
            if not os.path.isdir(start):
                start = os.path.expanduser("~")
            new = QtWidgets.QFileDialog.getExistingDirectory(
                self, "اختر مجلد «%s» في مكانه الجديد" % (e.get("name") or game_name(p)), start)
            if not new:
                return
            new = os.path.abspath(new)
            gid = game_mark(new)
            if e.get("gid") and gid and gid != e["gid"]:
                QtWidgets.QMessageBox.warning(self, "مجلد مختلف", "هذا المجلد لعبة أخرى من مكتبتك، وليس «%s»."
                                              % (e.get("name") or game_name(p)))
                return
            if not gid:
                try:
                    info = detect_game(new)
                except Exception:  # noqa
                    info = {}
                if e.get("engine") and info.get("engine") and info["engine"] != e["engine"]:
                    r = QtWidgets.QMessageBox.question(
                        self, "تأكيد", "يبدو أن هذا المجلد ليس نفس اللعبة (المحرك مختلف). أكمل على أي حال؟")
                    if r != QtWidgets.QMessageBox.StandardButton.Yes:
                        return
            migrate_game_path(p, new)
            lib_ensure_marks()
            self.refresh_library()
            self.statusBar().showMessage("✔ حُدّث مكان اللعبة، وانتقل معها تعريبها وبياناتها", 8000)
            self.open_game(new)

        def refresh_library(self):
            """إعادة بناء المكتبة بعد انتهاء الحدث الحالي (حذف بطاقة وقائمتها مفتوحة يسبب انهيار Qt)."""
            if getattr(self, "_refresh_pending", False):
                return
            self._refresh_pending = True
            QtCore.QTimer.singleShot(0, self._do_refresh_library)

        def _do_refresh_library(self):
            self._refresh_pending = False
            every = lib_load()
            items = list(every)
            q = str(self.lib_search.text()).strip().lower() if hasattr(self, "lib_search") else ""
            q = "" if q.startswith("<") else q
            if q:
                items = [x for x in items if q in x.get("name", "").lower()]
            f = getattr(self, "lib_filter", "all")
            if f == "done":
                items = [x for x in items if game_status(x)[1] in ("ok", "info")]
            elif f == "part":
                items = [x for x in items if game_status(x)[1] == "warn"]
            elif f == "none":
                items = [x for x in items if game_status(x)[1] == "plain"]
            elif f == "win":
                items = [x for x in items if os.path.exists(x.get("path", "")) and
                         (find_launch(x) or {}).get("kind") in ("win", "nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav")]
            mode = int(self.lib_sort.currentIndex()) if hasattr(self, "lib_sort") else 0
            if mode == 1:
                items.sort(key=lambda x: x.get("name", "").lower())
            elif mode == 2:
                items.sort(key=lambda x: -(x.get("playtime") or 0))
            else:
                items.sort(key=lambda x: -max(x.get("last_played") or 0, x.get("updated") or 0, x.get("added") or 0))
            self.home_stack.setCurrentIndex(1 if every else 0)
            self.update_home_hero(every)
            if q or f != "all" or not cfg.get("lib_hero", False):
                self.cont_card.hide()
            # أقسام مثل «مثبتة / غير مثبتة»: معرّبة، قيد التعريب، غير معرّبة، غير موجودة
            for w in self.sections:
                self.sections_box.removeWidget(w)
                w.hide()
                w.deleteLater()
            self.sections, self.grids, self.tiles = [], [], {}
            groups = [("معرّبة", ("ok", "info")), ("قيد التعريب", ("warn",)), ("غير معرّبة", ("plain",)),
                      ("غير موجودة في مكانها", ("bad",))]
            pos = self.sections_box.indexOf(self.cont_card) + 1
            for title, tones in groups:
                part = [x for x in items if game_status(x)[1] in tones]
                if not part:
                    continue
                sec = QtWidgets.QWidget()
                sv = QtWidgets.QVBoxLayout(sec)
                sv.setContentsMargins(0, 0, 0, 0)
                sv.setSpacing(22)
                hr = QtWidgets.QHBoxLayout()
                hr.setSpacing(12)
                hr.addWidget(label(title, "secTitle"))
                hr.addWidget(label("(%d)" % len(part), "secCount"), 0, Qt.AlignmentFlag.AlignBottom)
                ln = QtWidgets.QFrame()
                ln.setObjectName("hline")
                ln.setFixedHeight(1)
                hr.addWidget(ln, 1, Qt.AlignmentFlag.AlignVCenter)
                sv.addLayout(hr)
                g = TileGrid()
                g.avail = lambda: self.lib_scroll.viewport().width() - 12
                widgets = []
                for e in part:
                    t = Tile(self, e)
                    widgets.append(t)
                    self.tiles[e.get("path")] = t
                    fresh = time.time() - (e.get("cover_tried") or 0) > 86400
                    want_sgdb = bool(cfg.get("sgdb_key")) and not e.get("cover") and not os.path.exists(auto_cover_path(e["path"]))
                    if fresh and (want_sgdb or not find_cover(e, allow_net=False)):
                        self.fetch_cover(e)
                    if time.time() - (e.get("wide_tried2") or 0) > 86400 and \
                            not os.path.exists(_art_path(e["path"], "_wide.jpg")):
                        self.fetch_wide(e)
                g.set_items(widgets)
                sv.addWidget(g)
                self.sections_box.insertWidget(pos, sec)
                pos += 1
                self.sections.append(sec)
                self.grids.append(g)
            if not self.sections and every:
                sec = label("لا توجد ألعاب بهذا البحث أو التصفية.", "muted")
                self.sections_box.insertWidget(pos, sec)
                self.sections.append(sec)
            if self.pages.currentIndex() == 4 and getattr(self, "game_path", None) and lib_get(self.game_path):
                self.open_game(self.game_path)

        def fetch_wide(self, e):
            p = e.get("path")
            lib_set(p, wide_tried2=time.time())

            def job():
                c = find_wide(e, allow_net=True)
                if c:
                    self.bridge.ui.emit(lambda: self.tiles.get(p) and self.tiles[p].set_cover(c))
            threading.Thread(target=job, daemon=True).start()

        # ================= صفحة اللعبة (بأسلوب منصات الألعاب) =================
        def build_game_page(self):
            self.game_scroll = QtWidgets.QScrollArea()
            self.game_scroll.setWidgetResizable(True)
            self.game_scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            self.game_scroll.setWidget(QtWidgets.QWidget())
            self.game_path = None
            return self.game_scroll

        def open_game(self, p):
            e = lib_get(p)
            if not e:
                return
            old_stage = getattr(self, "game_stage", None)
            if old_stage is not None:
                try:
                    old_stage.stop_video()
                except RuntimeError:
                    pass
            self.game_path = p
            exists = os.path.exists(p)
            try:
                how = find_launch(e) if exists else None
            except Exception:  # noqa
                how = None
            st, tone = game_status(e)
            rl = runner_label(e, how)
            ver = str(how.get("ver")) if how and how.get("kind") == "renpy_sdk" and how.get("ver") else None
            eng = (e.get("label") or "").split(" (")[0]
            media = game_media(e, allow_net=False)
            body = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(body)
            v.setContentsMargins(26, 22, 34, 40)
            v.setSpacing(24)

            # ---- العنوان: رجوع + اسم اللعبة كبير + شارات ----
            tr = QtWidgets.QHBoxLayout()
            tr.setSpacing(16)
            back = QtWidgets.QToolButton()
            back.setObjectName("backBtn")
            back.setIcon(make_icon("back", "#C9CDD6", 22))
            back.setIconSize(QtCore.QSize(22, 22))
            back.setFixedSize(40, 40)
            back.setToolTip("العودة للمكتبة")
            back.setCursor(Qt.CursorShape.PointingHandCursor)
            back.clicked.connect(lambda *_: self.go(0))
            back.hide()  # الرجوع صار من شعار الشريط الجانبي (مثل GameHub)، فلا نكرره هنا
            t = label(e.get("name", ""), "pageTitle")
            t.setWordWrap(True)
            tr.addWidget(t, 1)
            pills = QtWidgets.QHBoxLayout()
            pills.setSpacing(6)
            pills.addWidget(pill(st if st != "معرّبة" else "معرّبة 100%", tone))
            if rl:
                pills.addWidget(pill(("تشغيل أصلي بدون Wine" if rl == "أصلي" else "عبر " + rl), "info"))
            tr.addLayout(pills)
            v.addLayout(tr)
            if not exists:
                mrow = QtWidgets.QHBoxLayout()
                mrow.addWidget(label("⚠ مجلد اللعبة غير موجود في مكانه. إن نقلتها، حدّد مكانها الجديد وينتقل معها "
                                     "تعريبها وكل بياناتها.", "muted", True), 1)
                mrow.addWidget(button("📂 حدّد مكانها الجديد…", "accentPill", lambda: self.relocate_game(p)))
                v.addLayout(mrow)

            cols = QtWidgets.QHBoxLayout()
            cols.setSpacing(28)
            mainc = QtWidgets.QVBoxLayout()
            mainc.setSpacing(24)

            # ---- المعرض: صورة كبيرة + مصغّرات (صور ومقاطع Steam) + شريط التشغيل العائم ----
            items = []
            hero = find_hero(e, allow_net=False)
            if hero:
                items.append({"kind": "image", "thumb_local": hero, "full_local": hero, "key": "hero"})
            for x in e.get("media_extra") or []:  # صور أضافها المستخدم
                if os.path.isfile(x):
                    items.append({"kind": "image", "thumb_local": x, "full_local": x, "key": x, "user": True})
            for mv in (media or {}).get("movies", [])[:3]:
                items.append({"kind": "video", "thumb": mv.get("thumb"), "url": mv.get("url"), "title": mv.get("name"),
                              "key": mv.get("url"),
                              "store": media.get("page"), "external": mv.get("external"),
                              "thumb_local": media_file(mv["thumb"]) if mv.get("thumb") and
                              os.path.isfile(media_file(mv["thumb"])) else None})
            for sh in (media or {}).get("shots", [])[:12]:
                items.append({"kind": "image", "thumb": sh.get("thumb"), "full": sh.get("full"), "key": sh.get("full"),
                              "thumb_local": media_file(sh["thumb"]) if sh.get("thumb") and
                              os.path.isfile(media_file(sh["thumb"])) else None,
                              "full_local": media_file(sh["full"]) if os.path.isfile(media_file(sh["full"])) else None})
            hidden = set(e.get("media_hidden") or [])
            n_hidden = sum(1 for it in items if it.get("key") in hidden)
            items = [it for it in items if it.get("key") not in hidden]
            if not items:
                w_ = find_wide(e, allow_net=False)
                if w_:
                    items.append({"kind": "image", "thumb_local": w_, "full_local": w_, "key": "wide"})
            bar = QtWidgets.QFrame()
            bar.setObjectName("playBar")
            bl = QtWidgets.QHBoxLayout(bar)
            bl.setContentsMargins(12, 12, 12, 12)
            bl.setSpacing(10)
            if tone == "plain" and exists:
                bl.addWidget(button("تعريب الآن", "arabizeBtn", lambda: self.start_job(p)))
            running = p in self.running
            self.game_play = button("", "playWhite", lambda: self.play_or_end(p))
            self.game_play.setIconSize(QtCore.QSize(18, 18))
            running = running or bool(getattr(self, "ext_running", {}).get(p))
            self.set_play_state(p, "running" if running else "idle")
            if exists and (find_launch(e) or {}).get("kind") in ("gamehub", "steam") \
                    and p not in getattr(self, "ext_running", {}):
                QtCore.QTimer.singleShot(300, lambda: self.watch_external(p, 40))  # شغّلتها من GameHub نفسه؟
            bl.addWidget(self.game_play)
            more = QtWidgets.QToolButton()
            more.setObjectName("dotsBtn")
            more.setIcon(make_icon("dots", "#E8EAF0", 22))
            more.setIconSize(QtCore.QSize(22, 22))
            more.setFixedSize(46, 46)
            more.setToolTip("كل خيارات اللعبة")
            more.setCursor(Qt.CursorShape.PointingHandCursor)
            more.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
            more.setMenu(self.build_game_menu(p, e))
            self.hover_open(more, more.showMenu)
            bl.addWidget(more)
            stage = MediaStage(self, items, e.get("name", ""), bar, p)
            stage.n_hidden = n_hidden
            self.game_stage = stage
            mainc.addWidget(stage)
            # تحميل المصغّرات في الخلفية
            pend = [(i, it["thumb"]) for i, it in enumerate(items) if it.get("thumb") and not it.get("thumb_local")]
            if pend:
                def thumbs_job(pend=pend, stage=stage):
                    for i, u in pend:
                        fp = fetch_media_file(u)
                        if fp:
                            self.bridge.ui.emit(lambda i=i, fp=fp: stage.set_thumb(i, fp))
                threading.Thread(target=thumbs_job, daemon=True).start()
            # جلب الصور والمقاطع والمعلومات من Steam مرة يومياً، ثم إعادة فتح الصفحة
            if media is None and time.time() - (e.get("media_tried2") or 0) > 86400 and exists:
                lib_set(p, media_tried2=time.time())

                def media_job():
                    if game_media(e, allow_net=True):
                        self.bridge.ui.emit(lambda: self.game_path == p and self.pages.currentIndex() == 4
                                            and self.open_game(p))
                threading.Thread(target=media_job, daemon=True).start()
            if not hero:
                self.ensure_hero(e, lambda path: self.game_path == p and self.open_game(p))

            # ---- التعريب (مثل بطاقة الإنجازات) ----
            total, done = e.get("total") or 0, e.get("done") or 0
            ac = QtWidgets.QFrame()
            ac.setObjectName("bigCard")
            al = QtWidgets.QVBoxLayout(ac)
            al.setContentsMargins(26, 22, 26, 22)
            al.setSpacing(14)
            ah = QtWidgets.QHBoxLayout()
            ah.setSpacing(10)
            ah.addWidget(label("التعريب", "cardTitle"))
            gi = QtWidgets.QLabel()
            gi.setPixmap(make_icon("globe", "#8A90A0", 20).pixmap(20, 20))
            ah.addWidget(gi)
            ah.addStretch(1)
            ah.addWidget(button("🩺 فحص التعريب", "pillBtn", lambda: self.verify_ui(p)))
            al.addLayout(ah)
            cnt = QtWidgets.QHBoxLayout()
            cnt.setSpacing(8)
            if total:
                big = label("{:,}/{:,}".format(done, total), "bigCount")
                pct = label("(%d%%)" % (done * 100 // max(total, 1)), "muted")
            else:
                big = label("تُعرّب أثناء اللعب" if e.get("engine") in ("unity", "renpy") and e.get("updated")
                            else "لم تُعرّب بعد", "bigCount")
                pct = label("", "muted")
            cnt.addWidget(big)
            cnt.addWidget(pct, 0, Qt.AlignmentFlag.AlignBottom)
            cnt.addStretch(1)
            al.addLayout(cnt)
            pb = QtWidgets.QProgressBar()
            pb.setObjectName("greenBar")
            pb.setTextVisible(False)
            pb.setFixedHeight(10)
            pb.setMaximum(max(total, 1))
            pb.setValue(done if total else (1 if tone in ("ok", "info") else 0))
            al.addWidget(pb)
            if e.get("new_ver"):
                nv = QtWidgets.QHBoxLayout()
                cur_v = installed_version(e)
                nv.addWidget(label("⬆  نسخة جديدة متوفرة: v%s%s" % (e["new_ver"], ("   (عندك v%s)" % cur_v) if cur_v else ""),
                                   "cardTitle"))
                nv.addStretch(1)
                nv.addWidget(button("فتح صفحة اللعبة", "accentPill",
                                    lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(e.get("page_url") or ""))))
                nv.addWidget(button("✕", "pillBtn", lambda: (lib_set(p, new_ver=None, ver_dismiss=e.get("new_ver")),
                                                             self.refresh_library(), self.open_game(p)), "تجاهل هذه النسخة"))
                al.addLayout(nv)
                al.addWidget(label("بعد ما تنزّلها: أضف مجلدها الجديد، وتنتقل له ترجمات هذه النسخة تلقائياً فلا يُترجم إلا الجديد.",
                                   "muted", True))
            # ---- تقدّم التعريب الجاري لهذه اللعبة (نفس عدّاد المكتبة، يتحدث لحظياً) ----
            jb = QtWidgets.QFrame()
            jl = QtWidgets.QVBoxLayout(jb)
            jl.setContentsMargins(0, 0, 0, 0)
            jl.setSpacing(6)
            jrow = QtWidgets.QHBoxLayout()
            jstage = label("", "cardTitle")
            jrow.addWidget(jstage)
            jrow.addStretch(1)
            jstop = button("■ إيقاف", "pillBtn", self.cancel)
            jrow.addWidget(jstop)
            jl.addLayout(jrow)
            jstatus = label("", "muted", True)
            jl.addWidget(jstatus)
            jb.hide()
            al.addWidget(jb)
            self.gp = dict(root=p, big=big, pct=pct, bar=pb, box=jb, stage=jstage, status=jstatus,
                           total=total, done=done)
            QtCore.QTimer.singleShot(0, self.gp_job_refresh)  # إن فُتحت الصفحة والتعريب جارٍ
            live = e.get("engine") in ("unity", "renpy")
            prov = PROVIDER_SPECS.get(cfg.get("provider", "google"), {}).get("name", "")
            al.addWidget(label(("الترجمة الحية تعمل أثناء اللعب: أي نص جديد يُترجم ويُحفظ تلقائياً. " if live else "")
                               + "خدمة الترجمة الحالية: " + prov, "muted", True))
            br = QtWidgets.QHBoxLayout()
            br.setSpacing(10)
            for txt, nm_, cb, en in (("متابعة التعريب / تحديث", "accentPill", lambda: self.start_job(p), exists),
                                     ("مراجعة الترجمة", "pillBtn", lambda: self.open_editor(p), exists)):
                bb = button(txt, nm_, cb)
                bb.setEnabled(en)
                br.addWidget(bb)
                self.gp.setdefault("btns", []).append(bb)
            if e.get("engine") == "renpy" and exists:
                stt = renpy_script_enabled(p)
                if stt is True:
                    br.addWidget(button("إيقاف التعريب مؤقتاً", "pillBtn",
                                        lambda: (self.toggle_renpy_script(p, False), self.open_game(p))))
                elif stt is False:
                    br.addWidget(button("إعادة تفعيل التعريب", "accentPill",
                                        lambda: (self.toggle_renpy_script(p, True), self.open_game(p))))
            br.addStretch(1)
            rb = button("إزالة / استعادة…", "dangerPill", lambda: self.restore(p, rb))
            rb.setEnabled(exists)
            self.hover_open(rb, lambda: self.restore(p, rb))
            br.addWidget(rb)
            al.addLayout(br)
            mainc.addWidget(ac)

            # ---- عن اللعبة (وصف Steam) ----
            if media and media.get("desc"):
                dc = QtWidgets.QFrame()
                dc.setObjectName("bigCard")
                dl = QtWidgets.QVBoxLayout(dc)
                dl.setContentsMargins(26, 22, 26, 22)
                dl.setSpacing(10)
                dl.addWidget(label("عن اللعبة", "cardTitle"))
                dd = label(media["desc"], "descText", True)
                dd.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                dl.addWidget(dd)
                mainc.addWidget(dc)

            # ---- التشغيل ----
            mainc.addWidget(label("التشغيل", "secTitle"))
            fc = QtWidgets.QFrame()
            fc.setObjectName("bigCard")
            fcl = QtWidgets.QVBoxLayout(fc)
            fcl.setContentsMargins(26, 20, 26, 20)
            fcl.setSpacing(10)
            fcl.addWidget(label("ملف التشغيل", "cardTitle"))
            tgt = (how or {}).get("exe") or (how or {}).get("target") or ""
            if (how or {}).get("kind") == "steam":
                cur_txt = "عبر Steam (رقم اللعبة %s)" % tgt
            elif (how or {}).get("kind") == "gamehub":
                cur_txt = "عبر GameHub مباشرة (رقم اللعبة %s)" % tgt
            else:
                cur_txt = os.path.relpath(tgt, p) if tgt and str(tgt).startswith(p) else (str(tgt) or "لم يُعثر عليه")
            fcl.addWidget(label(("مختار يدوياً: " if e.get("exe") else "اختيار تلقائي: ") + cur_txt, "muted", True))
            frow = QtWidgets.QHBoxLayout()
            frow.addWidget(button("تغيير ملف التشغيل…", "pillBtn", lambda: (self.change_exe(p), self.open_game(p))))
            if e.get("exe"):
                frow.addWidget(button("العودة للاختيار التلقائي", "link", lambda: (lib_set(p, exe=None), self.open_game(p))))
            frow.addStretch(1)
            fcl.addLayout(frow)
            if sys.platform == "darwin" and gamehub_appid(p, e):
                ghc = QtWidgets.QCheckBox("التشغيل عبر GameHub (بدون علامة: يشغّلها البرنامج بنفسه)")
                ghc.setChecked(gamehub_prefers(e, p))
                ghc.toggled.connect(lambda on: (lib_set(p, gh_launch=bool(on), **({} if on else {"native": None, "runner": None})),
                                                self.open_game(p)))
                fcl.addWidget(ghc)
            elif e.get("appid"):
                stc = QtWidgets.QCheckBox("التشغيل عبر Steam")
                stc.setChecked(e.get("launch") != "direct")
                stc.toggled.connect(lambda on: (lib_set(p, launch="steam" if on else "direct"), self.open_game(p)))
                fcl.addWidget(stc)
            mainc.addWidget(fc)
            if exists:
                pats = patch_list(p)
                pc = QtWidgets.QFrame()
                pc.setObjectName("bigCard")
                pcl = QtWidgets.QVBoxLayout(pc)
                pcl.setContentsMargins(26, 20, 26, 20)
                pcl.setSpacing(10)
                ph = QtWidgets.QHBoxLayout()
                ph.addWidget(label("الباتشات", "cardTitle"), 1)
                ph.addWidget(button("📦 تركيب باتش…", "pillBtn", lambda: self.install_patch_ui(p)))
                pcl.addLayout(ph)
                if not pats:
                    pcl.addWidget(label("لعبة ناقصة محتوى؟ ركّب الباتش من هنا أو اسحب ملفه (zip) أو مجلده المفكوك وأفلته على هذه الصفحة. "
                                        "تقدر تزيله متى ما بغيت وترجع اللعبة كما كانت.", "muted", True))
                for pt in pats:
                    rw = QtWidgets.QHBoxLayout()
                    rw.addWidget(label("📦 %s" % pt.get("name"), "contName"))
                    rw.addWidget(label("%d ملف · %s" % (len(pt.get("files") or []),
                                                         time.strftime("%Y-%m-%d", time.localtime(pt.get("time") or 0))),
                                       "muted"), 1)
                    rw.addWidget(button("إزالة", "dangerPill", lambda pid=pt["id"], nm=pt.get("name"): self.remove_patch_ui(p, pid, nm)))
                    pcl.addLayout(rw)
                mainc.addWidget(pc)
                if pats:
                    self.patch_autofix(p, pats, e.get("engine"))
            if e.get("engine") not in ("renpy", "unity") and exists:
                mc = QtWidgets.QFrame()
                mc.setObjectName("bigCard")
                mcl = QtWidgets.QVBoxLayout(mc)
                mcl.setContentsMargins(26, 20, 26, 20)
                mcl.setSpacing(10)
                mcl.addWidget(label("طريقة عرض العربي داخل اللعبة", "cardTitle"))
                mcl.addWidget(label("إن ظهر النص معكوساً أو بحروف مفككة، جرّب طريقة أخرى. يُعاد تطبيق التعريب فوراً "
                                    "دون ترجمة جديدة.", "muted", True))
                mcb = QtWidgets.QComboBox()
                default_m = ENGINE_PRESETS.get(e.get("engine"), ("", "reshape_reverse"))[1] or "reshape_reverse"
                mcb.addItem("تلقائي (%s)" % MODES.get(default_m, ""), "")
                for mk, mt in MODES.items():
                    mcb.addItem(mt, mk)
                mcb.setCurrentIndex(max(0, mcb.findData(e.get("ar_mode") or "")))

                def _mode_changed(_i, p=p, mcb=mcb):
                    lib_set(p, ar_mode=mcb.currentData() or None)
                    self.start_job(p)
                mcb.currentIndexChanged.connect(_mode_changed)
                mcl.addWidget(mcb)
                wr = QtWidgets.QHBoxLayout()
                wr.addWidget(label("طول السطر في نافذة الحوار:", "muted"))
                wsp = QtWidgets.QSpinBox()
                wsp.setRange(0, 200)
                auto_w = AUTO_WRAP.get(e.get("engine"), 0)
                wsp.setSpecialValueText("تلقائي (%s)" % (("%d حرف" % auto_w) if auto_w else "بدون تقسيم"))
                wsp.setValue(max(0, int(e.get("wrap") or 0)))
                wsp.setToolTip("تلقائي، أو عدد الأحرف في السطر. يقسّم الجمل العربية الطويلة حتى لا تخرج عن نافذة الحوار.\n"
                               "لإيقاف التقسيم ضع رقماً كبيراً مثل 200.")
                wr.addWidget(wsp)
                wr.addWidget(button("تطبيق", "pillBtn", lambda wsp=wsp: (lib_set(p, wrap=wsp.value()), self.start_job(p))))
                wr.addStretch(1)
                mcl.addLayout(wr)
                mainc.addWidget(mc)
            # ---- أسماء الشخصيات ----
            nc = QtWidgets.QFrame()
            nc.setObjectName("bigCard")
            ncl = QtWidgets.QVBoxLayout(nc)
            ncl.setContentsMargins(26, 20, 26, 20)
            ncl.setSpacing(8)
            nh = QtWidgets.QHBoxLayout()
            nh.addWidget(label("أسماء الشخصيات", "cardTitle"))
            nh.addStretch(1)
            nh.addWidget(button("اكتشاف الأسماء الآن", "pillBtn", lambda: self.detect_names_ui(p)))
            pairs = names_load(p)
            if pairs and (e.get("done") or 0) > 0:
                nh.addWidget(button("✔ تطبيق الأسماء على اللعبة", "pillBtn", lambda: self.apply_names_ui(p)))
            ncl.addLayout(nh)
            ncl.addWidget(label("تُكتب الأسماء بالعربية مرة واحدة وتثبت في كل الترجمة. عدّل أي اسم ثم اضغط "
                                "«تطبيق الأسماء على اللعبة»: يتغيّر في كل النصوص المعرّبة فوراً بدون ترجمة من جديد.",
                                "muted", True))
            if names_applied(p) is None and getattr(self, "_names_orig_for", None) != p:
                self._names_orig = {x[0]: x[1] for x in pairs}  # الكتابة الحالية = المطبّقة في الترجمات
                self._names_orig_for = p
            ngrid = QtWidgets.QGridLayout()
            ngrid.setHorizontalSpacing(12)
            ngrid.setVerticalSpacing(6)
            self._name_edits = []
            for r_, (en, ar) in enumerate(pairs[:60]):
                ngrid.addWidget(label(en, "infoVal"), r_, 0)
                ed = QtWidgets.QLineEdit(ar)
                ed.setMaximumWidth(260)
                ed.editingFinished.connect(lambda p=p: self.save_names_ui(p))
                ngrid.addWidget(ed, r_, 1)
                rm = button("✕", "flat", lambda en=en, p=p: (names_save(p, [x for x in names_load(p) if x[0] != en]),
                                                             self.open_game(p)), "حذف الاسم")
                ngrid.addWidget(rm, r_, 2)
                self._name_edits.append((en, ed))
            if pairs:
                ncl.addLayout(ngrid)
            else:
                ncl.addWidget(label("لا توجد أسماء بعد. تُكتشف تلقائياً عند التعريب، أو اضغط «اكتشاف الأسماء الآن».", "muted", True))
            add_r = QtWidgets.QHBoxLayout()
            n_en = QtWidgets.QLineEdit()
            n_en.setPlaceholderText("الاسم كما في اللعبة (مثل Akane)")
            n_ar = QtWidgets.QLineEdit()
            n_ar.setPlaceholderText("بالعربي (مثل أكاني)")
            add_r.addWidget(n_en)
            add_r.addWidget(n_ar)
            add_r.addWidget(button("إضافة", "pillBtn", lambda: n_en.text().strip() and n_ar.text().strip() and (
                names_save(p, [x for x in names_load(p) if x[0] != n_en.text().strip()] + [[n_en.text().strip(), n_ar.text().strip()]]),
                self.open_game(p))))
            ncl.addLayout(add_r)
            mainc.addWidget(nc)
            win_game = os.name != "nt" and how and how.get("kind") in ("win", "nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav")
            if win_game:
                rc = QtWidgets.QFrame()
                rc.setObjectName("bigCard")
                rcl = QtWidgets.QVBoxLayout(rc)
                rcl.setContentsMargins(26, 20, 26, 20)
                rcl.setSpacing(10)
                rcl.addWidget(label("طريقة تشغيل هذه اللعبة على جهازك", "cardTitle"))
                rgrp = QtWidgets.QButtonGroup(rc)
                native_ok = bool(rpgm_app_dir(p) or renpy_native_plan(p) or (sys.platform == "darwin" and is_rgss_folder(p)))
                found = detect_runners()
                cur_native = how.get("kind") in ("nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav")
                cur = e.get("runner") or ""
                opts = []
                if native_ok:
                    opts.append(("native", "أصلي بدون Wine (موصى به)", "الأسرع والأكثر استقراراً", True))
                for k, nm in WIN_RUNNERS[1:]:
                    if k == "custom":
                        app_ = e.get("runner_app") or cfg.get("win_runner_app")
                        if app_:
                            opts.append((k, "تطبيق آخر: " + os.path.basename(app_.rstrip("/")), "", True))
                        continue
                    opts.append((k, nm, "مثبت على جهازك" if k in found else "غير مثبت", k in found))
                for k, nm, note, ok in opts:
                    r_ = QtWidgets.QRadioButton(nm + (("   —   " + note) if note else ""))
                    r_.setObjectName("runOpt")
                    r_.setEnabled(ok)
                    r_.setChecked((k == "native" and cur_native) or (not cur_native and k == (cur or cfg.get("win_runner", ""))))
                    r_.toggled.connect(lambda on, k=k: on and self.set_game_runner(p, k))
                    rgrp.addButton(r_)
                    rcl.addWidget(r_)
                rcl.addWidget(button("📂 اختيار تطبيق آخر لتشغيلها...", "link", lambda: (self.choose_runner(p, False), self.open_game(p))))
                if not WINE_HIDDEN:
                    rcl.addWidget(button("🍷 تثبيت / إصلاح Wine", "link", self.wine_doctor_ui))
                mainc.addWidget(rc)
            cols.addLayout(mainc, 1)

            # ---- اللوحة الجانبية: معلومات اللعبة بصفوف مفصولة بخطوط ----
            side = QtWidgets.QVBoxLayout()
            side.setSpacing(18)
            ip = QtWidgets.QFrame()
            ip.setObjectName("infoPanel")
            ip.setFixedWidth(310)
            ipl = QtWidgets.QVBoxLayout(ip)
            ipl.setContentsMargins(22, 20, 22, 14)
            ipl.setSpacing(0)
            head = label(st if st != "معرّبة" else "معرّبة بالكامل", "infoHead")
            ipl.addWidget(head)
            ipl.addSpacing(14)
            srcs = []
            if media and media.get("source"):
                srcs.append(media["source"])
            elif e.get("appid"):
                srcs.append("Steam")
            elif "itch" in p.lower():
                srcs.append("itch.io")
            elif "gog" in p.lower():
                srcs.append("GOG")
            chips = QtWidgets.QHBoxLayout()
            chips.setSpacing(6)
            for c_ in srcs + ([eng] if eng else []):
                chips.addWidget(label(c_, "chipOut"))
            chips.addStretch(1)
            ipl.addLayout(chips)
            ipl.addSpacing(10)
            kind_txt = {"steam": "عبر Steam", "nwjs": "أصلي بدون Wine", "renpy_sdk": "أصلي بدون Wine", "mkxpz": "أصلي بدون Wine (mkxp-z)", "qspider": "أصلي بدون Wine (qSpider)", "qnav": "أصلي بدون Wine (Quest Navigator)",
                        "app": "تطبيق ماك", "sh": "أصلي", "bin": "أصلي", "exe": "مباشر", "open": "مشغّل QSP"}
            launch_txt = kind_txt.get((how or {}).get("kind"), "") or ("عبر " + rl if rl else "—")
            rows = []
            if media:
                rows += [("المطوّر", media.get("dev")), ("الناشر", media.get("pub")), ("تاريخ الإصدار", media.get("date")),
                         ("النوع", media.get("genres"))]
            rows += [("المحرك", eng + ((" " + ver) if ver else "")), ("التشغيل", launch_txt),
                     ("النصوص المعرّبة", ("{:,} / {:,}".format(done, total)) if total else "—"),
                     ("وقت اللعب", fmt_playtime(e.get("playtime")) or "لم تُلعب بعد"),
                     ("آخر لعب", fmt_ago(e.get("last_played")) or "—"),
                     ("خدمة الترجمة", prov)]
            rows = [(k_, v_) for k_, v_ in rows if v_]
            for n_, (k_, v_) in enumerate(rows):
                rr = QtWidgets.QHBoxLayout()
                rr.setContentsMargins(0, 11, 0, 11)
                rr.addWidget(label(k_, "infoKey"))
                rr.addStretch(1)
                vv = label(v_, "infoVal")
                vv.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                vv.setWordWrap(len(v_) > 22)
                vv.setMaximumWidth(210)
                rr.addWidget(vv)
                ipl.addLayout(rr)
                if n_ < len(rows) - 1:
                    sp = QtWidgets.QFrame()
                    sp.setObjectName("infoSep")
                    sp.setFixedHeight(1)
                    ipl.addWidget(sp)
            side.addWidget(ip)
            lk = QtWidgets.QFrame()
            lk.setObjectName("infoPanel")
            lk.setFixedWidth(310)
            lkl = QtWidgets.QVBoxLayout(lk)
            lkl.setContentsMargins(18, 16, 18, 16)
            lkl.setSpacing(8)
            lkl.addWidget(label("رابط صفحة اللعبة", "cardTitle"))
            lkl.addWidget(label("الصق رابطها من F95zone أو Steam أو itch.io أو GOG أو أي موقع (أو رابط قائمة F95 فأبحث فيها باسم اللعبة)، فأجلب منه الصور والمقاطع والمعلومات.",
                                "muted", True))
            link_ed = QtWidgets.QLineEdit(e.get("page_url") or (media or {}).get("page") or "")
            link_ed.setPlaceholderText("https://...")
            link_ed.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            lkl.addWidget(link_ed)
            lrow = QtWidgets.QHBoxLayout()
            lrow.addWidget(button("استيراد", "accentPill", lambda: self.import_page_url(p, link_ed.text())))
            if e.get("page_url"):
                lrow.addWidget(button("إلغاء الرابط", "link", lambda: self.import_page_url(p, "")))
            if media and media.get("title") and media["title"].strip() != e.get("name", "").strip():
                lkl.addWidget(button("اعتماد الاسم: " + media["title"][:40], "link",
                                     lambda t=media["title"].strip(): (lib_set(p, name=t), self.refresh_library())))
            lrow.addStretch(1)
            lkl.addLayout(lrow)
            side.addWidget(lk)
            acts = QtWidgets.QFrame()
            acts.setObjectName("infoPanel")
            acts.setFixedWidth(310)
            acl = QtWidgets.QVBoxLayout(acts)
            acl.setContentsMargins(12, 12, 12, 12)
            acl.setSpacing(2)
            if media and media.get("page"):
                acl.addWidget(button("فتح صفحة اللعبة على " + media.get("source", "المتجر"), "flat",
                                     lambda u=media["page"]: QtGui.QDesktopServices.openUrl(QtCore.QUrl(u))))
            acl.addWidget(button("إضافة صور إلى المعرض…", "flat", lambda: self.media_add(p)))
            if n_hidden:
                acl.addWidget(button("إظهار الصور المحذوفة (%d)" % n_hidden, "flat", lambda: self.media_unhide(p)))
            for txt, cb in (("اختيار صور اللعبة من SteamGridDB", lambda: self.pick_cover_sgdb(p)),
                            ("تغيير الغلاف (صورة من جهازك)", lambda: self.change_cover(p)),
                            ("إعادة التسمية", lambda: (self.rename_game(p), self.open_game(p))),
                            ("فتح مجلد اللعبة", lambda: self.open_folder(p)),
                            ("إنشاء تقرير مشكلة", lambda: self.report_ui(p)),
                            ("إزالة من المكتبة", lambda: (lib_remove(p), self.go(0)))):
                acl.addWidget(button(txt, "flat", cb))
            side.addWidget(acts)
            side.addStretch(1)
            cols.addLayout(side)
            v.addLayout(cols)
            v.addStretch(1)
            old_body = self.game_scroll.takeWidget()  # لا نحذف الصفحة القديمة فوراً (قد تكون قائمتها مفتوحة)
            if old_body is not None:
                old_body.hide()
                old_body.deleteLater()
            body.setObjectName("scrollBody")
            # خلفية الصفحة تأخذ لون غلاف اللعبة كتوهّج خافت من الأعلى (مثل GameHub)
            try:
                glow_src = hero or find_wide(e, allow_net=False)
                img = QtGui.QImage(glow_src) if glow_src else QtGui.QImage()
                if not img.isNull() and cfg.get("theme", "dark") != "light":
                    gc = img.scaled(1, 1, Qt.AspectRatioMode.IgnoreAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation).pixelColor(0, 0)
                    h, sat, val, _ = gc.getHsv()
                    gc = QtGui.QColor.fromHsv(max(0, h), min(255, int(sat * 1.25) + 20), min(255, max(120, val)))
                    body.setObjectName("gameBody")
                    body.setStyleSheet(
                        "QWidget#gameBody{background:qradialgradient(cx:0.42,cy:0.0,radius:0.75,fx:0.42,fy:0.0,"
                        "stop:0 rgba(%d,%d,%d,70),stop:0.55 rgba(%d,%d,%d,22),stop:1 rgba(0,0,0,0));}"
                        % (gc.red(), gc.green(), gc.blue(), gc.red(), gc.green(), gc.blue()))
            except Exception:  # noqa
                pass
            self.game_scroll.setWidget(body)
            self.fade_in(body, 260)
            if self.pages.currentIndex() != 4:
                self.go(4)

        def discover_ui(self):
            """نافذة اكتشاف الألعاب المثبتة واختيار ما يُضاف إلى المكتبة."""
            d = QtWidgets.QDialog(self)
            d.setWindowTitle("اكتشاف ألعابي")
            d.resize(720, 560)
            v = QtWidgets.QVBoxLayout(d)
            v.setSpacing(10)
            v.addWidget(label("اكتشاف الألعاب المثبتة على جهازك", "h2"))
            v.addWidget(label("أبحث في Steam وitch.io وGOG وEpic وHeroic ومجلدات الألعاب، وأعرض فقط الألعاب التي "
                              "يعرف البرنامج تعريبها. الإضافة لا تغيّر أي ملف في اللعبة.", "muted", True))
            status = label("⏳ جاري البحث...", "muted")
            v.addWidget(status)
            lst = QtWidgets.QListWidget()
            lst.setAlternatingRowColors(False)
            v.addWidget(lst, 1)
            row = QtWidgets.QHBoxLayout()
            sel_all = button("تحديد الكل", None, None)
            row.addWidget(sel_all)
            row.addStretch(1)
            cancel = button("إغلاق", None, d.reject)
            row.addWidget(cancel)
            add = button("إضافة المحدد إلى المكتبة", "accent", d.accept)
            add.setEnabled(False)
            row.addWidget(add)
            v.addLayout(row)
            found = []

            def toggle_all():
                for i in range(lst.count()):
                    it = lst.item(i)
                    if it.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                        it.setCheckState(Qt.CheckState.Checked)
            sel_all.clicked.connect(lambda *_: toggle_all())

            def prog(n, total, name):
                self.bridge.ui.emit(lambda: status.setText("⏳ فحص %d من %d: %s" % (n, total, name)))

            def done(res):
                found[:] = res
                try:
                    lst.clear()
                except RuntimeError:
                    return
                new = [g for g in res if not g["in_lib"]]
                status.setText(("وجدت %d لعبة قابلة للتعريب، منها %d ليست في مكتبتك." % (len(res), len(new)))
                               if res else "لم أجد ألعاباً قابلة للتعريب في الأماكن المعتادة. أضف لعبتك بزر «إضافة لعبة».")
                for g in res:
                    eng = (g.get("label") or "").split(" (")[0]
                    it = QtWidgets.QListWidgetItem("%s\n%s · %s%s" % (g["name"], g["source"], eng,
                                                                      "   (موجودة في مكتبتك)" if g["in_lib"] else ""))
                    it.setToolTip(g["path"])
                    if g["in_lib"]:
                        it.setFlags(Qt.ItemFlag.ItemIsEnabled)
                    else:
                        it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                        it.setCheckState(Qt.CheckState.Checked)
                    lst.addItem(it)
                add.setEnabled(bool(new))

            def job():
                try:
                    res = discover_games(prog)
                except Exception as ex:  # noqa
                    res = []
                    self.bridge.ui.emit(lambda m=str(ex): status.setText("تعذر البحث: " + m))
                self.bridge.ui.emit(lambda: done(res))
            threading.Thread(target=job, daemon=True).start()
            if d.exec() != QtWidgets.QDialog.DialogCode.Accepted:
                return
            n = 0
            for i, g in enumerate(found):
                it = lst.item(i)
                if it is not None and not g["in_lib"] and it.checkState() == Qt.CheckState.Checked:
                    n += 1 if lib_add_discovered(g) else 0
            self.refresh_library()
            if n:
                self.statusBar().showMessage("✔ أُضيفت %d لعبة إلى مكتبتك. افتح أي لعبة واضغط «متابعة التعريب» لتعريبها." % n, 12000)

        # ---------- تحسين الترجمة السريعة بالنموذج المحلي في الخلفية ----------
        # ================= صفحة العمليات (بأسلوب قسم التحميلات) =================
        def build_ops_page(self):
            w = QtWidgets.QWidget()
            outer = QtWidgets.QVBoxLayout(w)
            outer.setContentsMargins(28, 22, 28, 18)
            head = QtWidgets.QHBoxLayout()
            head.addWidget(label("العمليات", "h1"))
            head.addStretch(1)
            self.ops_hold_cb = QtWidgets.QCheckBox("إيقاف التحسين بالذكاء الاصطناعي في الخلفية")
            self.ops_hold_cb.toggled.connect(lambda on: self.refine_set_hold(on))
            head.addWidget(self.ops_hold_cb)
            head.addWidget(button("➕ إضافة ألعاب للتعريب…", "pillBtn", self.ops_add_menu))
            outer.addLayout(head)
            sa = QtWidgets.QScrollArea()
            sa.setWidgetResizable(True)
            sa.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            inner = QtWidgets.QWidget()
            inner.setObjectName("scrollBody")
            self.ops_v = QtWidgets.QVBoxLayout(inner)
            self.ops_v.setContentsMargins(4, 8, 6, 8)
            self.ops_v.setSpacing(10)
            sa.setWidget(inner)
            outer.addWidget(sa, 1)
            self.ops_page = w
            self.ops_sig = None
            self.ops_rows = {}
            t = QtCore.QTimer(w)
            t.timeout.connect(lambda: self.pages.currentIndex() == 5 and self.ops_page_refresh())
            t.start(1000)
            return w

        def ops_items(self):
            """[(القسم، المفتاح، الجذر، النوع)] بالترتيب المعروض."""
            out = []
            if self.busy and getattr(self, "job_root", None):
                out.append(("run", ("job", self.job_root), self.job_root, "تعريب"))
            if self.refine_root:
                out.append(("run", ("ref", self.refine_root), self.refine_root, "تحسين"))
            batch = list(getattr(self, "batch", None) or [])
            for p in self.jq + [b for b in batch if b not in self.jq]:
                out.append(("queue", ("jq", p), p, "تعريب"))
            for p in self.refine_queue:
                out.append(("queue", ("rq", p), p, "تحسين"))
            for i, (p, kind, msg, t) in enumerate(self.ops_done[:30]):
                out.append(("done", ("done", i, p, t), p, kind))
            return out

        def ops_section(self, title, n, extra=None):
            h = QtWidgets.QHBoxLayout()
            h.setContentsMargins(0, 14, 0, 2)
            h.setSpacing(12)
            h.addWidget(label(title, "secTitle"))
            if n:
                h.addWidget(label("(%d)" % n, "secCount"), 0, Qt.AlignmentFlag.AlignBottom)
            line = QtWidgets.QFrame()
            line.setObjectName("hline")
            line.setFixedHeight(1)
            h.addWidget(line, 1, Qt.AlignmentFlag.AlignVCenter)
            if extra is not None:
                h.addWidget(extra, 0, Qt.AlignmentFlag.AlignVCenter)
            return h

        def ops_clear_done(self, i=None):
            """مسح المكتملة: عنصر واحد أو الكل (مثل «مسح» في قائمة التنزيلات)."""
            if i is None:
                self.ops_done.clear()
            elif 0 <= i < len(self.ops_done):
                del self.ops_done[i]
            self.ops_page_refresh(True)

        def ops_row(self, sect, key, root, kind):
            card_ = QtWidgets.QFrame()
            card_.setObjectName("bigCard")
            h = QtWidgets.QHBoxLayout(card_)
            h.setContentsMargins(14, 10, 14, 10)
            h.setSpacing(14)
            art = WideArt(radius=10)
            art.setFixedSize(150, 70)
            e = lib_get(root) or {"path": root, "name": game_name(root)}
            try:
                art.set_image(find_wide(e, allow_net=False), e.get("name"))
            except Exception:  # noqa
                art.set_image(None, e.get("name"))
            h.addWidget(art)
            mid = QtWidgets.QVBoxLayout()
            mid.setSpacing(4)
            top = QtWidgets.QHBoxLayout()
            top.addWidget(label(e.get("name") or game_name(root), "cardTitle"))
            top.addWidget(pill(kind, "ok" if kind == "تعريب" else None))
            top.addStretch(1)
            mid.addLayout(top)
            info = label("", "muted")
            mid.addWidget(info)
            bar = QtWidgets.QProgressBar()
            bar.setTextVisible(False)
            bar.setFixedHeight(6)
            bar.setVisible(sect == "run")
            mid.addWidget(bar)
            h.addLayout(mid, 1)
            btns = QtWidgets.QHBoxLayout()
            btns.setSpacing(6)
            k0 = key[0]
            if k0 == "job":
                btns.addWidget(button("⏸ إيقاف مؤقت", None, lambda: (self.job_pause(), self.ops_page_refresh(True))))
                btns.addWidget(button("⏹ إيقاف", "danger", lambda: (self.cancel(), self.ops_page_refresh(True))))
            elif k0 == "ref":
                btns.addWidget(button("⏸ إيقاف مؤقت", None, lambda: (self.refine_pause_current(), self.ops_page_refresh(True))))
            elif k0 in ("jq", "rq"):
                paused = root in (self.jq_paused if k0 == "jq" else self.refine_paused)
                btns.addWidget(button("▶ استئناف" if paused else "⏸ إيقاف مؤقت", None,
                                      lambda k0=k0, root=root: self.ops_toggle(k0, root)))
                btns.addWidget(button("⬆", None, lambda k0=k0, root=root: self.ops_move(k0, root, -1), "تقديم في القائمة"))
                btns.addWidget(button("⬇", None, lambda k0=k0, root=root: self.ops_move(k0, root, 1), "تأخير في القائمة"))
                btns.addWidget(button("إزالة", None, lambda k0=k0, root=root: self.ops_remove(k0, root)))
            else:
                btns.addWidget(button("فتح", None, lambda root=root: self.open_game(root)))
                x = button("✕", None, lambda i=key[1]: self.ops_clear_done(i), "إزالة من القائمة")
                x.setFixedWidth(40)
                btns.addWidget(x)
            h.addLayout(btns)
            card_._info, card_._bar, card_._key = info, bar, key
            return card_

        def ops_page_refresh(self, force=False):
            items = self.ops_items()
            sig = [(s_, k) for s_, k, _, _ in items] + [("p", tuple(sorted(self.jq_paused)), tuple(sorted(self.refine_paused)))]
            if force or sig != self.ops_sig:
                self.ops_sig = sig
                while self.ops_v.count():
                    it = self.ops_v.takeAt(0)
                    if it.widget():
                        it.widget().deleteLater()
                    elif it.layout():
                        lay = it.layout()
                        while lay.count():
                            x = lay.takeAt(0)
                            if x.widget():
                                x.widget().deleteLater()
                self.ops_rows = {}
                names = {"run": "يعمل الآن", "queue": "قائمة الانتظار", "done": "المكتملة"}
                for sect in ("run", "queue", "done"):
                    rows = [x for x in items if x[0] == sect]
                    clr = None
                    if sect == "done" and rows:
                        clr = button("🧹  مسح المكتملة", "pillBtn", lambda: self.ops_clear_done(), "إزالة كل العمليات المكتملة من القائمة")
                    self.ops_v.addLayout(self.ops_section(names[sect], len(rows), clr))
                    if not rows:
                        self.ops_v.addWidget(label({"run": "لا توجد عملية تعمل الآن.",
                                                    "queue": "القائمة فارغة.",
                                                    "done": "لا شيء بعد في هذه الجلسة."}[sect], "muted"))
                    for s_, k, root, kind in rows:
                        row = self.ops_row(s_, k, root, kind)
                        self.ops_rows[k] = row
                        self.ops_v.addWidget(row)
                self.ops_v.addStretch(1)
            self.ops_hold_cb.blockSignals(True)
            self.ops_hold_cb.setChecked(bool(self.refine_hold))
            self.ops_hold_cb.blockSignals(False)
            # تحديث النصوص والتقدم دون إعادة البناء
            for k, row in self.ops_rows.items():
                try:
                    if k[0] == "job":
                        d, n = getattr(self, "job_prog", (0, 0))
                        st = STAGES[min(getattr(self, "job_stage", 0), len(STAGES) - 1)]
                        row._info.setText("%s%s" % (st, ("   %s / %s" % ("{:,}".format(d), "{:,}".format(n))) if n else ""))
                        row._bar.setRange(0, n or 0)
                        row._bar.setValue(d if n else 0)
                    elif k[0] == "ref":
                        ri = self.refine_info
                        if ri:
                            _, _, how, d, n = ri
                            row._info.setText("تحسين %s   %s / %s" % (how, "{:,}".format(d), "{:,}".format(n)))
                            row._bar.setRange(0, n or 0)
                            row._bar.setValue(d)
                    elif k[0] == "jq":
                        b = list(getattr(self, "batch", None) or [])
                        row._info.setText("⏸ موقوفة — اضغط «استئناف» لتعود للدور" if k[1] in self.jq_paused else
                                          ("ضمن «تحديث الكل»" if k[1] in b and k[1] not in self.jq else
                                           "⌛ في الانتظار — رقم %d" % (self.jq.index(k[1]) + 1 if k[1] in self.jq else 0)))
                    elif k[0] == "rq":
                        row._info.setText("⏸ موقوفة" if k[1] in self.refine_paused else
                                          ("⏸ التحسين موقوف كلياً" if self.refine_hold else
                                           ("⌛ تبدأ بعد انتهاء التعريب" if self.busy else "⌛ في الانتظار")))
                    else:
                        _, _, msg, t = self.ops_done[k[1]]
                        row._info.setText("%s   •   %s" % (msg[:90], time.strftime("%H:%M", time.localtime(t))))
                except (RuntimeError, IndexError, ValueError):
                    pass

        def ops_toggle(self, k0, root):
            if k0 == "jq":
                if root in self.jq_paused:
                    self.jq_paused.discard(root)
                    QtCore.QTimer.singleShot(0, self.jq_next)
                else:
                    self.jq_paused.add(root)
                    if root not in self.jq:
                        self.jq.append(root)
                        b = getattr(self, "batch", None)
                        if b and root in b:
                            b.remove(root)
            else:
                if root in self.refine_paused:
                    self.refine_paused.discard(root)
                    if self.refine_hold:
                        self.refine_set_hold(False)
                    QtCore.QTimer.singleShot(0, self._next_refine)
                else:
                    self.refine_paused.add(root)
            self.ops_page_refresh(True)

        def ops_move(self, k0, root, d):
            lst = self.jq if k0 == "jq" else self.refine_queue
            if root in lst:
                i = lst.index(root)
                j = max(0, min(len(lst) - 1, i + d))
                lst.insert(j, lst.pop(i))
            self.ops_page_refresh(True)

        def ops_remove(self, k0, root):
            if k0 == "jq":
                if root in self.jq:
                    self.jq.remove(root)
                self.jq_paused.discard(root)
                b = getattr(self, "batch", None)
                if b and root in b:
                    b.remove(root)
            else:
                if root in self.refine_queue:
                    self.refine_queue.remove(root)
                self.refine_paused.add(root)
            self.ops_page_refresh(True)

        def ops_add_menu(self):
            menu = QtWidgets.QMenu(self)
            for e in sorted(lib_load(), key=lambda e: (e.get("name") or "").lower()):
                p = e.get("path")
                if not p or p in self.jq or p == getattr(self, "job_root", None) or not os.path.exists(p):
                    continue
                menu.addAction(e.get("name") or game_name(p), lambda *_, p=p: (self.start_job(p), self.ops_page_refresh(True)))
            menu.exec(QtGui.QCursor.pos())

        # ================= العمليات وقائمة الانتظار =================
        def jq_next(self):
            """يبدأ أول لعبة غير موقوفة في قائمة انتظار التعريب."""
            if self.busy or getattr(self, "batch", None):
                return
            nxt = next((f for f in self.jq if f not in self.jq_paused), None)
            if nxt:
                self.start_job(nxt, batch_label="📋 ", from_queue=True)
            self.ops_refresh()

        def job_pause(self):
            """إيقاف مؤقت للتعريب الجاري: يُحفظ ما تُرجم، وتعود اللعبة لأول القائمة موقوفة حتى تستأنفها."""
            r = getattr(self, "job_root", None)
            if not (self.busy and r):
                return
            if r in self.jq:
                self.jq.remove(r)
            self.jq.insert(0, r)
            self.jq_paused.add(r)
            self.cancel()
            self.ops_refresh()

        def refine_pause_current(self):
            if self.refine_root:
                self.refine_paused.add(self.refine_root)
                self.pause_refine()
            self.ops_refresh()

        def refine_set_hold(self, hold):
            self.refine_hold = bool(hold)
            cfg["refine_hold"] = self.refine_hold
            save_cfg(cfg)
            if hold:
                self.pause_refine()
            else:
                self.resume_refines()
            self.ops_refresh()

        def ops_refresh(self):
            if getattr(self, "ops_page", None) is not None and self.pages.currentIndex() == 5:
                try:
                    self.ops_page_refresh()
                except RuntimeError:
                    pass
            d = getattr(self, "ops_dlg", None)
            if d is not None:
                try:
                    d.refresh()
                except RuntimeError:
                    self.ops_dlg = None

        def open_ops(self):
            self.go(5)
            return
            if self.ops_dlg is not None:
                try:
                    self.ops_dlg.show()
                    self.ops_dlg.raise_()
                    self.ops_dlg.activateWindow()
                    self.ops_dlg.refresh()
                    return
                except RuntimeError:
                    self.ops_dlg = None
            self.ops_dlg = OpsDialog(self)
            self.ops_dlg.show()

        def resume_refines(self):
            if self.busy or self.refine_hold:
                return
            for e in lib_load():
                r = e.get("path")
                if e.get("restored"):
                    continue
                if not fast_first_enabled(cfg) and not e.get("refine_provider"):
                    continue
                if r and os.path.exists(r) and drafts_load(r) and r not in self.refine_queue and r != self.refine_root:
                    self.refine_queue.append(r)
            self._next_refine()

        def pause_refine(self):
            if self.refine_root:
                if self.refine_root not in self.refine_queue:
                    self.refine_queue.insert(0, self.refine_root)
                self.refine_stop.set()

        def _next_refine(self):
            if self.refine_root or self.busy or not self.refine_queue or self.refine_hold:
                return
            root = next((r for r in self.refine_queue if r not in self.refine_paused), None)
            if not root:
                return
            self.refine_queue.remove(root)
            self.refine_root = root
            self.refine_stop = threading.Event()
            stop, snap = self.refine_stop, dict(cfg)
            name = (lib_get(root) or {}).get("name") or game_name(root)
            total = [len(drafts_load(root))]

            ep = (lib_get(root) or {}).get("refine_provider")
            how = ("بـ" + provider_spec(ep)["name"]) if ep else "بنموذجك المحلي"

            def prog(d, n):
                self.refine_info = (root, name, how, d, n)
                self.bridge.ui.emit(lambda: (self.refine_lbl.setText("✨ تحسين ترجمة %s %s: %d / %d" % (name, how, d, n)),
                                             self.refine_lbl.show()))
            cb = Callbacks(log=lambda m: None, status=lambda m: None, progress=prog, stop=stop)
            prog(0, total[0])

            def job():
                n, err = 0, None
                try:
                    n = refine_game(root, snap, cb, stop)
                except Exception as ex:  # noqa
                    err = str(ex)

                def done():
                    self.refine_root = None
                    self.refine_info = None
                    self.refine_lbl.hide()
                    self.ops_refresh()
                    if err:
                        self.statusBar().showMessage("تعذر تحسين ترجمة %s: %s" % (name, friendly_error(err)), 10000)
                    elif n and not stop.is_set():
                        self.ops_done.insert(0, (root, "تحسين", "✔ حُسّن %d نص %s" % (n, how), time.time()))
                        self.statusBar().showMessage("✔ حُسّنت ترجمة %s %s (%d نص). أعد تشغيل اللعبة لترى التحسين." % (name, how, n), 15000)
                        self.refresh_library()
                    if not stop.is_set():
                        QtCore.QTimer.singleShot(2000, self._next_refine)
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        def build_game_menu(self, p, it):
            """قائمة اللعبة (على الغلاف بالزر الأيمن، وزر ⋮ في صفحة اللعبة) مرتّبة في أقسام فرعية."""
            m = QtWidgets.QMenu(self)  # أب ثابت: لا تُحذف القائمة مع البطاقة
            main = self
            it = it or {}

            # ─── التعريب ───
            t = m.addMenu("🌐  التعريب")
            t.addAction("🌐  متابعة التعريب / تحديث", lambda *_: main.start_job(p))
            t.addAction("✏️  مراجعة الترجمة", lambda *_: main.open_editor(p))
            t.addAction("🚩  الجمل المُبلّغ عنها (F8 داخل اللعبة)", lambda *_: main.open_flags(p))
            t.addAction("✨  تحسين الترجمة بالذكاء الاصطناعي…", lambda *_: main.ai_refine_ask(p))
            if it.get("engine") == "renpy" and os.path.exists(p):
                st = renpy_script_enabled(p)
                if st is True:
                    t.addAction("⏸  إيقاف التعريب مؤقتاً", lambda *_: main.toggle_renpy_script(p, False))
                elif st is False:
                    t.addAction("▶  إعادة تفعيل التعريب", lambda *_: main.toggle_renpy_script(p, True))
            if it.get("engine") == "qsp":
                a = t.addAction("🪄  ترجمة احتياطية تلقائية أثناء اللعب")
                a.setCheckable(True)
                a.setChecked(it.get("live_tr", True) is not False)
                a.setToolTip("أي نص إنجليزي فات التعريب يُترجم عند ظهوره ويُحفظ للمرات القادمة")
                a.toggled.connect(lambda on, p=p: lib_set(p, live_tr=bool(on)))
            t.addSeparator()
            t.addAction("📤  تصدير التعريب (لجهاز آخر)…", lambda *_: main.tr_export_ui(p))
            t.addAction("📥  استيراد تعريب…", lambda *_: main.tr_import_ui(p))
            t.addSeparator()
            t.addAction("↩  إزالة / استعادة التعريب…", lambda *_: main.restore(p))

            # ─── الغلاف والمعلومات ───
            c = m.addMenu("🖼  الغلاف والمعلومات")
            c.addAction("🎨  اختيار غلاف من SteamGridDB...", lambda *_: main.pick_cover_sgdb(p))
            c.addAction("🖼  تغيير الغلاف (صورة من جهازك)...", lambda *_: main.change_cover(p))
            c.addAction("🔄  البحث عن غلاف تلقائياً", lambda *_: main.refetch_cover(p))
            c.addAction("🔗  استيراد معلومات وصور من رابط صفحة اللعبة…", lambda *_: main.import_page_url_ask(p))
            c.addSeparator()
            c.addAction("✏  إعادة التسمية", lambda *_: main.rename_game(p))

            # ─── التشغيل ───
            r = m.addMenu("▶  التشغيل")
            r.addAction("🎯  تغيير ملف التشغيل...", lambda *_: main.change_exe(p))
            gh_game = sys.platform == "darwin" and bool(gamehub_appid(p, it))
            if gh_game:
                a = r.addAction("🎮  التشغيل عبر GameHub")
                a.setCheckable(True)
                a.setChecked(gamehub_prefers(it, p))
                a.setToolTip("بدون علامة: يشغّلها البرنامج بنفسه (مفيد إذا GameHub لا يشغّلها)")
                a.toggled.connect(lambda on: (lib_set(p, gh_launch=bool(on), **({} if on else {"native": None, "runner": None})),
                                              main.refresh_library(),
                                              main.game_path == p and main.open_game(p)))
            elif it.get("appid"):
                a = r.addAction("التشغيل عبر Steam")
                a.setCheckable(True)
                a.setChecked(it.get("launch") != "direct")
                a.toggled.connect(lambda on: (lib_set(p, launch="steam" if on else "direct"), main.refresh_library()))
            how = find_launch(it) if os.path.exists(p) else None
            if os.name != "nt" and os.path.exists(p) and how and how.get("kind") in ("nwjs", "renpy_sdk", "mkxpz", "win") \
                    and (how.get("kind") != "win" or rpgm_app_dir(p) or renpy_native_plan(p)
                         or (sys.platform == "darwin" and is_rgss_folder(p))):
                a = r.addAction("⚡  تشغيل أصلي بدون Wine (أسرع وأكثر استقراراً)")
                a.setCheckable(True)
                a.setChecked(how.get("kind") in ("nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav"))
                a.toggled.connect(lambda on: (lib_set(p, native=None, runner=None) if on else lib_set(p, native=False),
                                              main.refresh_library()))
            if how and how.get("kind") == "win":
                r.addAction("🍷  اختيار تطبيق تشغيل لعبة ويندوز...", lambda *_: main.choose_runner(p, False))
                if "gamehub" in detect_runners():
                    r.addAction("📥  إضافة اللعبة إلى GameHub يدوياً", lambda *_: main.add_to_gamehub(p, how["target"]))

            # ─── أدوات ───
            tl = m.addMenu("🛠  أدوات")
            if os.path.isdir(p):
                tl.addAction("📦  تركيب باتش…", lambda *_: main.install_patch_ui(p))
            tl.addAction("📂  فتح مجلد اللعبة", lambda *_: main.open_folder(p))
            if "f95zone.to" in (it.get("page_url") or "") or ".itch.io/" in (it.get("page_url") or ""):
                tl.addAction("⬆  فحص وجود نسخة جديدة", lambda *_: (lib_set(p, ver_chk=0, ver_dismiss=None),
                                                                    main.statusBar().showMessage("⏳ أفحص صفحة اللعبة…", 5000),
                                                                    main.new_versions_bg()))
            tl.addAction("📤  إنشاء تقرير مشكلة (أرسله لي)", lambda *_: main.report_ui(p))
            if it.get("engine") == "unity" and os.path.isdir(os.path.join(p, "BepInEx")):
                ucfg = os.path.join(p, "BepInEx", "config", "AutoTranslatorConfig.ini")
                try:
                    dbg_on = "EnableSilentMode=False" in open(ucfg, encoding="utf-8", errors="replace").read()
                except OSError:
                    dbg_on = False
                a = tl.addAction("🩺  وضع التشخيص لإضافة الترجمة (يسجّل كل نص تراه)")
                a.setCheckable(True)
                a.setChecked(dbg_on)
                a.toggled.connect(lambda on, p=p: main.unity_debug_toggle(p, on))

            m.addSeparator()
            m.addAction("✕  إزالة من المكتبة", lambda *_: (lib_remove(p), main.refresh_library()))
            return m

        def hover_open(self, btn, opener, delay=220):
            """يفتح قائمة الزر بمجرد مرور الماوس عليه، ويغلقها إذا ابتعد الماوس عنها وعن الزر."""
            main = self

            class _Hover(QtCore.QObject):
                def __init__(s):
                    super().__init__(btn)
                    s.t = QtCore.QTimer(s, singleShot=True, interval=delay)
                    s.t.timeout.connect(s.fire)

                def eventFilter(s, obj, ev):
                    k = ev.type()
                    if k == QtCore.QEvent.Type.Enter:
                        s.t.start()
                    elif k in (QtCore.QEvent.Type.Leave, QtCore.QEvent.Type.MouseButtonPress):
                        s.t.stop()
                    return False

                def fire(s):
                    try:
                        if not btn.isVisible() or not btn.isEnabled() or not btn.underMouse():
                            return
                    except RuntimeError:
                        return
                    if QtWidgets.QApplication.activePopupWidget() is not None or not main.isActiveWindow():
                        return
                    guard = QtCore.QTimer(btn, interval=150)
                    miss = [0]

                    def check():
                        pop = QtWidgets.QApplication.activePopupWidget()
                        if pop is None:
                            guard.stop()
                            guard.deleteLater()
                            return
                        cur = QtGui.QCursor.pos()
                        try:
                            inside = btn.rect().contains(btn.mapFromGlobal(cur))
                        except RuntimeError:
                            inside = False
                        for w in QtWidgets.QApplication.topLevelWidgets():
                            if isinstance(w, QtWidgets.QMenu) and w.isVisible() \
                                    and w.frameGeometry().adjusted(-24, -24, 24, 24).contains(cur):
                                inside = True
                                break
                        miss[0] = 0 if inside else miss[0] + 1
                        if miss[0] >= 4:  # ~0.6 ثانية بعيد عن القائمة والزر
                            guard.stop()
                            while QtWidgets.QApplication.activePopupWidget() is not None:
                                QtWidgets.QApplication.activePopupWidget().close()
                    guard.timeout.connect(check)
                    guard.start()
                    opener()

            h = _Hover()
            btn.installEventFilter(h)
            btn._hover_open = h
            return h

        def verify_ui(self, p):
            try:
                info, proj = load_project(p, Callbacks(log=lambda m: None, status=lambda m: None))
                items = verify_game(p, proj)
            except Exception as ex:  # noqa
                items = [("bad", "تعذر الفحص: %s" % ex)]
            worst = "bad" if any(st == "bad" for st, _ in items) else ("warn" if any(st == "warn" for st, _ in items) else "ok")
            box = QtWidgets.QMessageBox(self)
            box.setWindowTitle("فحص التعريب")
            box.setIcon({"ok": QtWidgets.QMessageBox.Icon.Information, "warn": QtWidgets.QMessageBox.Icon.Warning,
                         "bad": QtWidgets.QMessageBox.Icon.Critical}[worst])
            box.setText({"ok": "التعريب سليم ✔", "warn": "التعريب يعمل مع ملاحظات", "bad": "وجدت مشكلة تحتاج إصلاحاً"}[worst])
            box.setInformativeText(verify_summary(items))
            fix = None
            if worst != "ok":
                fix = box.addButton("إصلاح (متابعة التعريب / تحديث)", QtWidgets.QMessageBox.ButtonRole.ActionRole)
            box.addButton("حسناً", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
            box.exec()
            if fix is not None and box.clickedButton() is fix:
                self.start_job(p)

        def set_game_runner(self, p, k):
            if k == "native":
                lib_set(p, native=None, runner=None)
                msg = "✔ ستعمل اللعبة أصلياً بدون Wine"
            else:
                lib_set(p, native=False, runner=k)
                msg = "✔ ستعمل اللعبة عبر " + dict(WIN_RUNNERS).get(k, k).split(" (")[0]
            self.statusBar().showMessage(msg, 6000)
            QtCore.QTimer.singleShot(0, lambda: self.game_path == p and self.open_game(p))

        def set_play_state(self, p, state):
            """زر التشغيل بأسلوب GameHub: تشغيل ← جاري التشغيل… ← إنهاء اللعبة."""
            b = getattr(self, "game_play", None)
            if b is None:
                return
            try:
                b.setProperty("pstate", state)
                if state == "running":
                    b.setIcon(make_icon("stop", "#1A1A1C", 18))
                    b.setText("  إنهاء اللعبة")
                    b.setEnabled(True)
                elif state == "starting":
                    b.setIcon(QtGui.QIcon())
                    b.setText("جاري التشغيل…")
                    b.setEnabled(False)
                else:
                    b.setIcon(make_icon("play", "#1A1A1C", 18))
                    b.setText("  تشغيل")
                    b.setEnabled(os.path.exists(p))
                b.adjustSize()
                st = getattr(self, "game_stage", None)
                if st is not None:
                    st.relayout_bar()
            except RuntimeError:
                pass

        def install_patch_ui(self, p, archive=None):
            """تركيب باتش: نفكه، نعرض أين ستوضع ملفاته، نركّبه بنسخ احتياطية، ثم نعرّب الجديد تلقائياً."""
            if not archive:
                m = QtWidgets.QMenu(self)
                a_file = m.addAction("🗜  ملف مضغوط (zip / 7z / rar)…")
                a_dir = m.addAction("📂  مجلد مفكوك…")
                pick = m.exec(QtGui.QCursor.pos())
                if pick is a_file:
                    archive, _ = QtWidgets.QFileDialog.getOpenFileName(
                        self, "اختر ملف الباتش", os.path.expanduser("~/Downloads"),
                        "ملفات مضغوطة (*.zip *.7z *.rar);;كل الملفات (*)")
                elif pick is a_dir:
                    archive = QtWidgets.QFileDialog.getExistingDirectory(
                        self, "اختر مجلد الباتش", os.path.expanduser("~/Downloads"))
                else:
                    return
            if not archive or not self.game_closed_ok(p):
                return
            e = lib_get(p) or {}
            name = os.path.basename(archive.rstrip("/")) if os.path.isdir(archive) else os.path.splitext(os.path.basename(archive))[0]
            self.statusBar().showMessage("⏳ فك الباتش «%s»…" % name)

            def job():
                try:
                    src = patch_unpack(archive)
                    plan = patch_plan(p, src, e.get("engine"))
                    res = (plan, None)
                except Exception as ex:  # noqa
                    res = (None, ex)
                self.bridge.ui.emit(lambda: self._patch_confirm(p, name, *res))
            threading.Thread(target=job, daemon=True).start()

        def _patch_confirm(self, p, name, plan, err):
            self.statusBar().clearMessage()
            if err is not None:
                QtWidgets.QMessageBox.warning(self, "تركيب باتش", "تعذر قراءة الباتش:\n" + friendly_error(err))
                return
            dest = os.path.relpath(plan["dest"], p)
            txt = ("سيُركّب «%s» في %s\n\n• %d ملف جديد\n• %d ملف سيُستبدل (تُحفظ نسخته وتقدر ترجعه بإزالة الباتش)"
                   % (name, "مجلد اللعبة" if dest == "." else "مجلد «%s»" % dest, plan["new"], plan["replace"]))
            if plan["strip"]:
                txt += "\n\nملاحظة: تجاهلت المجلد الزائد «%s» في بداية الباتش." % plan["strip"].rstrip("/")
            if plan["ignored"]:
                txt += "\nملفات خارج محتوى الباتش لن تُركّب: %d" % len(plan["ignored"])
            if plan["score"] == 0 and plan["replace"] == 0:
                txt += "\n\n⚠ ما لقيت ملفات مشتركة مع اللعبة. تأكد أن الباتش لهذه اللعبة."
            e = lib_get(p) or {}
            auto = e.get("engine") != "unity" and (e.get("done") or 0) > 0
            if auto:
                txt += "\n\nبعد التركيب أعرّب النصوص الجديدة تلقائياً."
            r = QtWidgets.QMessageBox.question(self, "تركيب باتش", txt)
            if r != QtWidgets.QMessageBox.StandardButton.Yes:
                return

            def job():
                try:
                    man = patch_install(p, plan, name)
                    res = (man, None)
                except Exception as ex:  # noqa
                    res = (None, ex)

                def done():
                    man, ex = res
                    if ex is not None:
                        QtWidgets.QMessageBox.warning(self, "تركيب باتش", "تعذر التركيب:\n" + friendly_error(ex))
                        return
                    self.statusBar().showMessage("✔ ركّبت الباتش «%s» (%d ملف)" % (name, len(man["files"])), 10000)
                    if self.game_path == p:
                        self.open_game(p)
                    if auto:
                        self.start_job(p)  # يكمل التعريب: الجديد فقط يُترجم، والقديم من الذاكرة
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        def patch_autofix(self, p, pats, engine):
            """باتش رُكّب سابقاً في مكان لا تقرأه اللعبة (نسخ الماك: الملفات داخل التطبيق): ننقله تلقائياً."""
            done_ids = getattr(self, "_patch_fixed", set())
            self._patch_fixed = done_ids
            todo = [pt for pt in pats if pt.get("id") not in done_ids]
            if not todo or p in getattr(self, "running", {}) or p in getattr(self, "ext_running", {}):
                return
            for pt in todo:
                done_ids.add(pt.get("id"))

            def job():
                fixed = []
                for pt in todo:
                    try:
                        if patch_misplaced(p, pt, engine):
                            patch_relocate(p, pt["id"], engine)
                            fixed.append(pt.get("name"))
                    except Exception as ex:  # noqa
                        print("patch relocate:", ex)
                if not fixed:
                    return

                def done():
                    self.statusBar().showMessage("✔ نقلت الباتش «%s» إلى داخل ملفات اللعبة (كان في مكان لا تقرأه)"
                                                 % "، ".join(fixed), 15000)
                    if self.game_path == p:
                        self.open_game(p)
                    e = lib_get(p) or {}
                    if engine != "unity" and (e.get("done") or 0) > 0:
                        self.start_job(p)
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        def remove_patch_ui(self, p, pid, name):
            if QtWidgets.QMessageBox.question(
                    self, "إزالة باتش", "إزالة الباتش «%s» وإرجاع ملفات اللعبة كما كانت قبله؟" % name) \
                    != QtWidgets.QMessageBox.StandardButton.Yes or not self.game_closed_ok(p):
                return
            try:
                patch_uninstall(p, pid)
                self.statusBar().showMessage("✔ أزلت الباتش «%s»" % name, 8000)
            except Exception as ex:  # noqa
                QtWidgets.QMessageBox.warning(self, "إزالة باتش", friendly_error(ex))
            if self.game_path == p:
                self.open_game(p)

        def watch_external(self, p, tries=0):
            """لعبة يشغّلها GameHub/Steam: نتابع عمليتها لنعرض «إنهاء اللعبة» ثم نعيد الزر بعد إغلاقها."""
            if not hasattr(self, "ext_running"):
                self.ext_running = {}

            def job():
                pids = external_game_pids(p)

                def done():
                    try:
                        if pids:
                            first = p not in self.ext_running
                            self.ext_running[p] = pids
                            if first:
                                lib_set(p, last_played=time.time())
                                self.ext_t0 = getattr(self, "ext_t0", {})
                                self.ext_t0[p] = time.time()
                            if self.game_path == p:
                                self.set_play_state(p, "running")
                            QtCore.QTimer.singleShot(3000, lambda: self.watch_external(p, 0))
                        elif p in self.ext_running:  # انتهت اللعبة
                            del self.ext_running[p]
                            t0 = getattr(self, "ext_t0", {}).pop(p, None)
                            if t0:
                                e = lib_get(p) or {}
                                lib_set(p, playtime=(e.get("playtime") or 0) + (time.time() - t0), last_played=time.time())
                            if self.game_path == p:
                                self.set_play_state(p, "idle")
                        elif tries < 40:  # ما زالت تبدأ (GameHub يجهّزها): نعيد الفحص حتى دقيقتين
                            QtCore.QTimer.singleShot(3000, lambda: self.watch_external(p, tries + 1))
                        elif self.game_path == p:
                            self.set_play_state(p, "idle")
                    except RuntimeError:
                        pass
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        def play_or_end(self, p):
            ext = getattr(self, "ext_running", {}).get(p)
            if ext:
                if QtWidgets.QMessageBox.question(self, "إنهاء اللعبة", "إغلاق اللعبة الآن؟ احفظ تقدمك أولاً.") \
                        != QtWidgets.QMessageBox.StandardButton.Yes:
                    return
                import signal
                for pid in ext:
                    try:
                        os.kill(pid, signal.SIGTERM)
                    except OSError:
                        pass
                return
            if p in self.running:
                proc = self.running[p][0]
                if QtWidgets.QMessageBox.question(self, "إنهاء اللعبة", "إغلاق اللعبة الآن؟ احفظ تقدمك أولاً.") \
                        != QtWidgets.QMessageBox.StandardButton.Yes:
                    return
                try:
                    proc.terminate()
                except Exception:  # noqa
                    pass
                return
            self.set_play_state(p, "starting")
            QtCore.QTimer.singleShot(50, lambda: self.play(p))
            # الألعاب التي يشغّلها Steam أو GameHub: نتابع عملية اللعبة نفسها
            how = find_launch(lib_get(p) or {"path": p}) or {}
            if how.get("kind") in ("gamehub", "steam"):
                QtCore.QTimer.singleShot(4000, lambda: self.watch_external(p))
            else:
                QtCore.QTimer.singleShot(6000, lambda: p not in self.running and self.game_path == p
                                         and self.set_play_state(p, "idle"))

        def sync_running(self, p):
            """تحديث أزرار التشغيل في المكتبة وصفحة اللعبة."""
            on = p in self.running
            if p in self.tiles:
                self.tiles[p].set_running(on)
            try:
                if getattr(self, "game_path", None) == p and hasattr(self, "game_play"):
                    self.set_play_state(p, "running" if on else "idle")
                if getattr(self, "hero_path", None) == p:
                    self.hero_play.setText("●  قيد التشغيل" if on else "▶  تشغيل")
                    self.hero_play.setEnabled(not on)
            except RuntimeError:
                pass

        def fetch_cover(self, e):
            p = e.get("path")
            lib_set(p, cover_tried=time.time())

            def job():
                c = find_cover(e, allow_net=True)
                if c:
                    self.bridge.ui.emit(lambda: self.tiles.get(p) and self.tiles[p].set_cover(find_wide(e, allow_net=False) or c))
            threading.Thread(target=job, daemon=True).start()

        # ================= تشغيل الألعاب =================
        def play(self, p, skip_upd=False):
            e = lib_get(p)
            if not e:
                return
            skipped = getattr(self, "_upd_skip", set())
            if not skip_upd and p not in skipped and (e.get("done") or e.get("updated")) and not e.get("restored") \
                    and p != getattr(self, "job_root", None):
                r = game_update_check(p)
                if r:
                    box = QtWidgets.QMessageBox(self)
                    box.setWindowTitle("اللعبة تحدّثت")
                    box.setIcon(QtWidgets.QMessageBox.Icon.Information)
                    box.setText("«%s» تحدّثت بعد تعريبها، فبعض نصوصها رجعت إنجليزي." % e.get("name", game_name(p)))
                    box.setInformativeText("أعيد تعريبها الآن؟ تُستخدم الترجمات المحفوظة ويُترجم الجديد فقط (عادةً ثوانٍ).")
                    re_ = box.addButton("⟳ أعد التعريب", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
                    box.addButton("شغّل كما هي", QtWidgets.QMessageBox.ButtonRole.RejectRole)
                    box.exec()
                    if box.clickedButton() is re_:
                        game_update_adopt(p, r["files"])
                        lib_set(p, outdated=time.time())
                        self.start_job(p)
                        return
                    self._upd_skip = skipped | {p}  # لا نسأل مرة ثانية في هذه الجلسة
            proc, err = launch_game(e)
            if err == NEED_RUNNER:
                if self.choose_runner(p, True):
                    self.play(p)
                return
            if err == "NEED_NWJS":
                self.install_nwjs_ui(lambda: self.play(p))
                return
            if err == "NEED_QSPIDER":
                self.install_runtime_ui(install_qspider, "qSpider",
                                        "⏳ تجهيز تشغيل ألعاب QSP على الماك بدون Wine (مرة واحدة)...",
                                        lambda: self.play(p), title="تشغيل بدون Wine")
                return
            if err == "NEED_MKXPZ":
                self.install_runtime_ui(install_mkxpz, "mkxp-z",
                                        "⏳ تجهيز تشغيل ألعاب RPG Maker XP/VX/Ace بدون Wine (مرة واحدة، 35 ميغابايت)...",
                                        lambda: self.play(p), title="تشغيل بدون Wine")
                return
            if err == "NEED_RTP":
                if QtWidgets.QMessageBox.question(
                        self, "حزمة RTP",
                        "هذه اللعبة تعتمد على صور وأصوات RPG Maker الأساسية (حزمة RTP) غير المرفقة معها.\n"
                        "تنزيلها الآن؟ (حوالي 250 ميغابايت، مرة واحدة لكل الألعاب)") \
                        == QtWidgets.QMessageBox.StandardButton.Yes:
                    self.install_runtime_ui(install_rtp, "RTP", "⏳ تحميل حزمة RTP...", lambda: self.play(p),
                                            title="تشغيل بدون Wine")
                return
            if err == "NEED_ROSETTA":
                if QtWidgets.QMessageBox.question(
                        self, "Rosetta 2", "هذه اللعبة مبنية بإصدار Ren'Py قديم يحتاج Rosetta 2 من Apple ليعمل على معالجك.\n"
                                           "تثبيته الآن؟ (مجاني، سيطلب النظام كلمة المرور مرة واحدة)") \
                        == QtWidgets.QMessageBox.StandardButton.Yes:
                    self.install_runtime_ui(install_rosetta, "Rosetta 2", "⏳ تثبيت Rosetta 2...", lambda: self.play(p))
                return
            if err and err.startswith("NEED_RENPY_SDK:"):
                ver = err.split(":", 1)[1]
                self.install_runtime_ui(lambda pr, st: install_renpy_sdk(ver, pr, st), "Ren'Py %s" % ver,
                                        "⏳ تجهيز تشغيل ألعاب Ren'Py %s بدون Wine (مرة واحدة لهذا الإصدار)..." % ver,
                                        lambda: self.play(p))
                return
            if err == "WINE_ROSETTA":
                if QtWidgets.QMessageBox.question(
                        self, "Wine يحتاج Rosetta 2",
                        "Wine على جهازك يحتاج Rosetta 2 ليعمل على معالجات Apple.\nتثبيته وإصلاح Wine الآن؟") \
                        == QtWidgets.QMessageBox.StandardButton.Yes:
                    self.wine_doctor_ui()
                return
            if err:
                QtWidgets.QMessageBox.warning(self, "تشغيل اللعبة", err)
                return
            lib_set(p, last_played=time.time())
            self.launches[p] = time.time()
            live = e.get("engine") in ("unity", "renpy")
            how = find_launch(e) or {}
            via = ""
            if how.get("kind") == "steam":
                via = " عبر Steam"
            elif how.get("kind") == "gamehub":
                via = " عبر GameHub"
                QtCore.QTimer.singleShot(90000, lambda p=p: self.gamehub_bepinex_hint(p))  # بعد دقيقة ونصف: هل عمل ملف الترجمة؟
            elif how.get("kind") in ("nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav"):
                via = " (تشغيل أصلي بدون Wine)"
            elif how.get("kind") == "win":
                rk, _t = pick_runner(e.get("runner") or cfg.get("win_runner", ""), e.get("runner_app") or cfg.get("win_runner_app"))
                via = " عبر " + dict(WIN_RUNNERS).get(rk, "").split(" (")[0]
                if rk in ("gamehub", "custom"):
                    via += " (إن فُتح GameHub دون بدء اللعبة: قائمة ⋯ ← «إضافة اللعبة إلى GameHub»)"
            msg = "▶ تم تشغيل %s%s" % (e.get("name"), via)
            if live:
                msg += " — اترك البرنامج مفتوحاً لترجمة أي نص جديد مباشرة"
            self.statusBar().showMessage(msg, 15000)
            if proc is not None:
                self.running[p] = (proc, time.time())
                self.run_logs[p] = getattr(proc, "arabizer_log", None)
                self.sync_running(p)
                if not self.run_timer.isActive():
                    self.run_timer.start(2000)

        def poll_running(self):
            for p, (proc, t0) in list(self.running.items()):
                if proc.poll() is not None:
                    del self.running[p]
                    self.sync_running(p)
                    logp = self.run_logs.pop(p, None)
                    if logp and proc.returncode not in (0, None) and time.time() - t0 < 25:
                        QtCore.QTimer.singleShot(0, lambda lp=logp, rc=proc.returncode, pp=p: self.show_launch_failure(lp, rc, pp))
                    e = lib_get(p) or {}
                    lib_set(p, playtime=(e.get("playtime") or 0) + (time.time() - t0), last_played=time.time())
                    if e.get("engine") == "renpy":
                        QtCore.QTimer.singleShot(300, lambda pp=p: self.check_game_errors(pp))
                    self.statusBar().showMessage("⏹ أُغلقت %s" % e.get("name", ""), 6000)
                    if self.pages.currentIndex() == 0:
                        self.refresh_library()
            if not self.running:
                self.run_timer.stop()

        def change_cover(self, p):
            f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "اختر صورة الغلاف", "",
                                                         "الصور (*.png *.jpg *.jpeg *.webp *.bmp)")
            if not f:
                return
            import hashlib
            import shutil
            os.makedirs(COVER_DIR, exist_ok=True)
            dst = os.path.join(COVER_DIR, "custom_" + hashlib.md5(p.encode("utf-8")).hexdigest()[:12]
                               + os.path.splitext(f)[1].lower())
            shutil.copyfile(f, dst)
            lib_set(p, cover=dst)
            self.refresh_library()

        def refetch_cover(self, p):
            import hashlib
            auto = os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(p).encode("utf-8")).hexdigest()[:12] + ".jpg")
            if os.path.exists(auto):
                os.remove(auto)
            lib_set(p, cover=None, cover_tried=0)
            self.refresh_library()
            e = lib_get(p)
            if e:
                self.fetch_cover(e)

        def refetch_all_covers(self):
            if not cfg.get("sgdb_key") and not self.ask_sgdb_key():
                return
            import hashlib
            n = 0
            for e in lib_load():
                if e.get("cover"):
                    continue  # غلاف اختاره المستخدم يبقى
                auto = os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(e["path"]).encode("utf-8")).hexdigest()[:12] + ".jpg")
                if os.path.exists(auto):
                    os.remove(auto)
                lib_set(e["path"], cover_tried=0)
                n += 1
            self.go(0)
            self.refresh_library()
            QtCore.QTimer.singleShot(300, lambda: [self.fetch_cover(x) for x in lib_load() if not x.get("cover")])
            self.statusBar().showMessage("⏳ جاري جلب الأغلفة لـ %d لعبة من SteamGridDB..." % n, 8000)

        def change_exe(self, p):
            f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "اختر ملف تشغيل اللعبة", p,
                                                         "ملفات التشغيل (*.exe *.app *.sh *.x86_64 *.x86);;كل الملفات (*)")
            if f:
                lib_set(p, exe=f, launch="direct")
                self.statusBar().showMessage("✔ سيتم تشغيل اللعبة من: " + os.path.basename(f), 6000)

        def add_to_gamehub(self, p, exe):
            import subprocess
            gh = detect_runners().get("gamehub")
            if not gh:
                return
            subprocess.Popen(["open", "-a", gh])
            subprocess.Popen(["open", "-R", exe])  # إظهار ملف اللعبة في Finder
            QtWidgets.QMessageBox.information(
                self, "إضافة إلى GameHub",
                "فتحت لك GameHub، وأظهرت ملف اللعبة في Finder:\n%s\n\n"
                "في GameHub اختر استيراد لعبة محلية (Import local game)، أو اسحب الملف إليه.\n"
                "بعدها يعمل زر «تشغيل» هنا مباشرة." % os.path.basename(exe))

        def changeEvent(self, ev):
            super().changeEvent(ev)
            try:
                if ev.type() == QtCore.QEvent.Type.ActivationChange and self.isActiveWindow():
                    # ألعاب شُغّلت عبر Steam أو open لا نتتبع عمليتها: نفحص أخطاءها عند العودة للبرنامج
                    for p in list(self.launches):
                        if p not in self.running:
                            QtCore.QTimer.singleShot(200, lambda pp=p: self.check_game_errors(pp))
            except Exception:  # noqa
                pass

        def check_game_errors(self, p):
            t0 = self.launches.get(p)
            e = lib_get(p) or {}
            if not t0 or e.get("engine") != "renpy" or getattr(self, "_err_box_open", False):
                return
            r = renpy_crash_info(p, t0)
            if not r:
                return
            path, text = r
            try:
                mt = os.path.getmtime(path)
            except OSError:
                return
            if e.get("tb_seen") and abs(e.get("tb_seen") - mt) < 1:
                return
            lib_set(p, tb_seen=mt)
            self.launches.pop(p, None)
            ours, why = explain_renpy_error(text)
            self._err_box_open = True
            try:
                box = QtWidgets.QMessageBox(self)
                box.setWindowTitle("حدث خطأ داخل اللعبة")
                box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
                box.setText("«%s» توقفت بسبب خطأ.\n\n%s" % (e.get("name", ""), why))
                box.setDetailedText(text[-4000:])
                off = None
                if ours is not False and renpy_script_enabled(p):
                    off = box.addButton("⏸ إيقاف التعريب مؤقتاً وتشغيل اللعبة", QtWidgets.QMessageBox.ButtonRole.ActionRole)
                rep = box.addButton("📤 إنشاء تقرير", QtWidgets.QMessageBox.ButtonRole.ActionRole)
                box.addButton("إغلاق", QtWidgets.QMessageBox.ButtonRole.RejectRole)
                box.exec()
                if off is not None and box.clickedButton() is off:
                    if renpy_set_script(p, False):
                        self.statusBar().showMessage("⏸ أُوقف التعريب مؤقتاً. أعد تفعيله من قائمة ⋯ للعبة.", 10000)
                        self.play(p)
                elif box.clickedButton() is rep:
                    self.report_ui(p)
            finally:
                self._err_box_open = False

        def toggle_renpy_script(self, p, enable):
            if renpy_set_script(p, enable):
                self.statusBar().showMessage("▶ أُعيد تفعيل التعريب" if enable else
                                             "⏸ أُوقف التعريب مؤقتاً (الترجمات محفوظة)", 8000)
            else:
                QtWidgets.QMessageBox.warning(self, "التعريب", "تعذر تغيير حالة التعريب في هذه اللعبة.")
            self.refresh_library()

        def report_ui(self, p):
            try:
                out = make_report(lib_get(p) if p else None)
            except Exception as ex:  # noqa
                QtWidgets.QMessageBox.warning(self, "تقرير المشكلة", "تعذر إنشاء التقرير: %s" % ex)
                return
            tok = (cfg.get("gh_report_token") or "").strip()
            if tok:  # رفع تلقائي إلى مستودع التقارير الخاص على GitHub
                self.statusBar().showMessage("⏳ أرفع التقرير إلى GitHub…")

                def job():
                    try:
                        url = github_upload_report(out, tok, cfg.get("gh_report_repo") or REPORT_REPO)
                        res = (True, url)
                    except Exception as ex:  # noqa
                        res = (False, str(ex))

                    def done():
                        ok, info = res
                        if ok:
                            self.statusBar().showMessage("✔ رُفع التقرير إلى GitHub", 10000)
                            QtWidgets.QMessageBox.information(
                                self, "تقرير المشكلة",
                                "رفعت التقرير إلى مستودع التقارير الخاص على GitHub ✔\n\n%s\n\n"
                                "قل في المحادثة «رفعت تقرير» وأطّلع عليه مباشرة." % os.path.basename(out))
                        else:
                            self.statusBar().clearMessage()
                            reveal_file(out)
                            QtWidgets.QMessageBox.warning(
                                self, "تقرير المشكلة",
                                "تعذّر الرفع إلى GitHub: %s\n\nفتحت لك مكان الملف، أرفقه في المحادثة يدوياً." % info)
                    self.bridge.ui.emit(done)
                threading.Thread(target=job, daemon=True).start()
                return
            reveal_file(out)
            QtWidgets.QApplication.clipboard().setText(out)
            QtWidgets.QMessageBox.information(
                self, "تقرير المشكلة",
                "جهّزت ملف التقرير وفتحت مكانه:\n%s\n\nأرفقه في المحادثة كما هو. "
                "لا يحتوي مفاتيحك السرية (API).\n\n"
                "تقدر تخلي التقارير ترتفع تلقائياً إلى GitHub من: الإعدادات ← عام ← رفع التقارير." % os.path.basename(out))

        def show_diag(self, p):
            info = detect_game(p)
            f = os.path.join(info.get("game_dir") or p, "arabizer_debug.txt")
            if not os.path.exists(f):
                QtWidgets.QMessageBox.information(self, "سجل التشخيص",
                                                  "لا يوجد سجل بعد. شغّل اللعبة مرة واحدة ثم أعد المحاولة.")
                return
            txt = open(f, encoding="utf-8", errors="replace").read()
            QtWidgets.QApplication.clipboard().setText(txt)
            QtWidgets.QMessageBox.information(self, "سجل التشخيص (نُسخ إلى الحافظة)", txt[:3000])

        def show_launch_failure(self, logp, rc, p=None):
            try:
                tail = open(logp, encoding="utf-8", errors="replace").read()[-2500:]
            except OSError:
                tail = ""
            if os.path.basename(logp or "").startswith(("nwjs_", "renpysdk_")):
                box = QtWidgets.QMessageBox(self)
                box.setWindowTitle("أُغلقت اللعبة فوراً")
                box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
                box.setText("لم تعمل اللعبة بالتشغيل الأصلي (رمز %s).\nبعض الألعاب تحتاج إضافات ويندوز خاصة، "
                            "جرّب تشغيلها عبر تطبيق ويندوز بدلاً من ذلك." % rc)
                box.setDetailedText(tail)
                alt = box.addButton("🍷 تشغيلها عبر تطبيق ويندوز", QtWidgets.QMessageBox.ButtonRole.ActionRole)
                cp = box.addButton("نسخ السجل", QtWidgets.QMessageBox.ButtonRole.ActionRole)
                box.addButton("إغلاق", QtWidgets.QMessageBox.ButtonRole.RejectRole)
                box.exec()
                if box.clickedButton() is alt and p:
                    lib_set(p, native=False)
                    self.play(p)
                elif box.clickedButton() is cp:
                    QtWidgets.QApplication.clipboard().setText(tail)
                return
            box = QtWidgets.QMessageBox(self)
            box.setWindowTitle("أُغلقت اللعبة فوراً")
            box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
            box.setText("أُغلقت اللعبة بعد التشغيل مباشرة (رمز %s).\nغالباً المشكلة في Wine نفسه." % rc)
            box.setDetailedText(tail)
            fix = box.addButton("🔧 إصلاح Wine", QtWidgets.QMessageBox.ButtonRole.ActionRole)
            cp = box.addButton("نسخ السجل", QtWidgets.QMessageBox.ButtonRole.ActionRole)
            box.addButton("إغلاق", QtWidgets.QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() is fix:
                self.wine_doctor_ui()
            elif box.clickedButton() is cp:
                QtWidgets.QApplication.clipboard().setText(tail)

        def install_nwjs_ui(self, then=None):
            """تحميل مشغّل ألعاب RPG Maker الأصلي (مرة واحدة) ثم المتابعة."""
            self.install_runtime_ui(install_nwjs, "مشغّل ألعاب RPG Maker",
                                    "⏳ تجهيز التشغيل الأصلي لألعاب RPG Maker (مرة واحدة فقط)...", then)

        # ---------- تحديث إلى إصدار أحدث وصل للجهاز ----------
        def check_new_version(self):
            try:
                inst = os.path.join(CACHE_DIR, "app", "arabizer.py")
                iv = _file_version(inst)
                if iv and _ver_tuple(iv) > _ver_tuple(VERSION):
                    self.update_btn.setText("⟳  تحديث جاهز %s — إعادة التشغيل" % iv)
                    self.update_btn.setToolTip("يغلق البرنامج ويفتحه بالإصدار الجديد فوراً")
                    self.update_btn.show()
            except Exception:  # noqa
                pass

        def github_update_bg(self):
            def job():
                v = github_update_fetch()
                if v:
                    self.bridge.ui.emit(self.check_new_version)
            threading.Thread(target=job, daemon=True).start()

        def tr_export_ui(self, p):
            nm = re.sub(r"[^\w\-]+", "_", game_name(p))[:50]
            out, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, "تصدير التعريب", os.path.join(os.path.expanduser("~/Desktop"), nm + ".arabizer.zip"),
                "تعريب (*.arabizer.zip *.zip)")
            if not out:
                return
            try:
                n = tr_export_file(p, out)
            except Exception as ex:  # noqa
                QtWidgets.QMessageBox.warning(self, "تصدير التعريب", friendly_error(ex))
                return
            reveal_file(out)
            QtWidgets.QMessageBox.information(
                self, "تصدير التعريب", "صدّرت %d ترجمة ✔\n\nانقل الملف لجهازك الآخر، ثم من صفحة نفس اللعبة هناك: "
                "⋮ ← «استيراد تعريب…» — يطبَّق فوراً بدون ترجمة من جديد." % n)

        def tr_import_ui(self, p):
            src, _ = QtWidgets.QFileDialog.getOpenFileName(self, "استيراد تعريب", os.path.expanduser("~"),
                                                           "تعريب (*.arabizer.zip *.zip)")
            if not src:
                return
            try:
                n = tr_import_file(p, src)
            except Exception as ex:  # noqa
                QtWidgets.QMessageBox.warning(self, "استيراد تعريب", "الملف ليس تعريباً صالحاً: %s" % friendly_error(ex))
                return
            if not n:
                QtWidgets.QMessageBox.information(self, "استيراد تعريب", "كل ترجمات هذا الملف موجودة عندك أصلاً.")
                return
            self.statusBar().showMessage("✔ استُوردت %d ترجمة — جاري تطبيقها على اللعبة…" % n, 10000)
            self.start_job(p)

        def unity_debug_toggle(self, p, on):
            """يجعل XUnity يسجّل كل نص يمر عليه ومساره، لنعرف لماذا لا تُترجم الحوارات (ثم نرفع تقريراً)."""
            if not self.game_closed_ok(p):
                return
            ucfg = os.path.join(p, "BepInEx", "config", "AutoTranslatorConfig.ini")
            try:
                _set_ini(ucfg, {"Behaviour": {"EnableSilentMode": "False" if on else "True",
                                              "EnableTextPathLogging": "True" if on else "False"},
                                "Debug": {"EnableLog": "True" if on else "False"}})
            except Exception as ex:  # noqa
                QtWidgets.QMessageBox.warning(self, "وضع التشخيص", friendly_error(ex))
                return
            if on:
                QtWidgets.QMessageBox.information(
                    self, "وضع التشخيص",
                    "فعّلت وضع التشخيص ✔\n\nشغّل اللعبة، وافتح مشهداً فيه حوار وانتظر عليه قليلاً، ثم أغلقها "
                    "وأنشئ «تقرير مشكلة» لهذه اللعبة.\n\nبعد حل المشكلة أطفئه من نفس القائمة (يبطئ اللعبة قليلاً).")
            else:
                self.statusBar().showMessage("أُطفئ وضع التشخيص", 6000)

        def check_update_now(self):
            """زر «فحص التحديث»: يسأل GitHub الآن ويخبرك بالنتيجة."""
            self.statusBar().showMessage("⏳ أفحص التحديثات على GitHub…")

            def job():
                st, info = github_update_fetch(manual=True)

                def done():
                    if st in ("new", "ready"):
                        self.check_new_version()
                        self.statusBar().showMessage("✔ تحديث جاهز %s — اضغط زر «إعادة التشغيل» أسفل النافذة" % info, 15000)
                        if QtWidgets.QMessageBox.question(
                                self, "تحديث جاهز", "الإصدار %s جاهز.\nإعادة تشغيل البرنامج الآن عليه؟" % info) == \
                                QtWidgets.QMessageBox.StandardButton.Yes:
                            self.restart_new_version()
                    elif st == "latest":
                        self.statusBar().showMessage("✔ أنت على آخر إصدار (%s)" % VERSION, 8000)
                        QtWidgets.QMessageBox.information(self, "التحديث", "أنت على آخر إصدار (%s)." % VERSION)
                    else:
                        self.statusBar().clearMessage()
                        QtWidgets.QMessageBox.warning(self, "التحديث", info or "تعذّر فحص التحديث.")
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        def restart_new_version(self):
            if self.busy:
                QtWidgets.QMessageBox.information(self, "انتظر", "هناك عملية تعريب تعمل الآن؛ أعد التشغيل بعد انتهائها.")
                return
            inst = os.path.join(CACHE_DIR, "app", "arabizer.py")
            try:
                self.live.stop() if hasattr(self, "live") and hasattr(self.live, "stop") else None
            except Exception:  # noqa
                pass
            import subprocess
            if sys.platform == "darwin":
                # على الماك يجب أن يُفتح التطبيق نفسه من جديد (لا Python وحده)، بعد أن يُغلق هذا
                # نفتح نفس نسخة التطبيق التي تعمل الآن (لا أي نسخة قديمة أخرى على الجهاز)، ثم نُغلق هذه
                bundle = None
                for pid in (os.getpid(), os.getppid()):
                    try:
                        r = subprocess.run(["/usr/bin/lsappinfo", "info", "-only", "bundlepath", "-app", "pid=%d" % pid],
                                           capture_output=True, text=True, timeout=5)
                        m = re.search(r'"LSBundlePath"\s*=\s*"([^"]+\.app)"', r.stdout or "")
                        if m:
                            bundle = m.group(1)
                            break
                    except Exception:  # noqa
                        pass
                try:
                    with open(os.path.join(CACHE_DIR, "restart.flag"), "w") as f:
                        f.write(str(time.time()))
                except OSError:
                    pass
                cmd = ["/usr/bin/open", "-n", "-a", bundle] if bundle else ["/usr/bin/open", "-n", "-b", "app.gamearabizer"]
                _env = {k: v for k, v in os.environ.items() if k != "ARABIZER_NO_REDIRECT"}
                subprocess.Popen(cmd, env=_env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                try:
                    self.live.stop()
                except Exception:  # noqa
                    pass
                QtCore.QTimer.singleShot(800, QtWidgets.QApplication.quit)
                return
            os.environ["ARABIZER_NO_REDIRECT"] = "1"
            QtWidgets.QApplication.processEvents()
            os.execv(sys.executable, [sys.executable, inst] + sys.argv[1:])

        # ---------- استيراد معلومات اللعبة من رابط ----------
        def import_page_url(self, p, url):
            url = (url or "").strip()
            if url and not re.match(r"^(https?://)?[\w.-]+\.[a-z]{2,}(/|$)", url, re.I):
                QtWidgets.QMessageBox.information(self, "رابط غير صحيح", "الصق رابط صفحة اللعبة كاملاً، مثل:\n"
                                                  "https://store.steampowered.com/app/123456\nhttps://dev.itch.io/game")
                return
            e = lib_get(p) or {}
            # نحذف الصور المجلوبة تلقائياً سابقاً (لا الصور التي اخترتها أنت) لتُجلب من الرابط الجديد
            for f in (_art_path(p, "_media.json"), _art_path(p, "_wide.jpg"), hero_path(p), auto_cover_path(p)):
                try:
                    os.remove(f)
                except OSError:
                    pass
            lib_set(p, page_url=url or None, media_tried2=0, wide_tried2=0, cover_tried=0)
            self.statusBar().showMessage("⏳ جاري جلب معلومات اللعبة وصورها من الرابط..." if url else "أُلغي الرابط", 8000)

            def job():
                ent = dict(lib_get(p) or e)
                err = None
                try:
                    m = game_media(ent, allow_net=True)
                    if url and not m and ent.get("_page_login"):
                        def ask_login():
                            if self.f95_login_dialog(ent.get("_page_err")):
                                self.import_page_url(p, url)
                        self.bridge.ui.emit(ask_login)
                        return
                    if url and not m:
                        err = "لم أستطع قراءة معلومات من هذه الصفحة."
                        if ent.get("_page_err"):
                            err += "\n\nالسبب: " + friendly_error(Exception(ent["_page_err"]))
                        ent.pop("_page_err", None)
                    find_wide(ent, allow_net=True)
                    find_hero(ent, allow_net=True)
                    find_cover(ent, allow_net=True)
                    lib_set(p, media_tried2=time.time(), wide_tried2=time.time(), cover_tried=time.time())
                except Exception as ex:  # noqa
                    err = friendly_error(ex)

                def done():
                    if err:
                        QtWidgets.QMessageBox.warning(self, "استيراد معلومات اللعبة", err)
                    else:
                        self.statusBar().showMessage("✔ استُوردت معلومات اللعبة وصورها", 6000)
                    self.refresh_library()
                    if self.game_path == p:
                        self.open_game(p)
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        # ---------------- الحسابات ----------------
        def accounts_refresh(self):
            """يحدّث حالة الحسابات في الإعدادات (يتحقق من الإنترنت في الخلفية)."""
            c = load_cfg()
            if c.get("f95_cookie"):
                self.f95_status.setText("⏳ جاري التحقق...")
                self.f95_btn.setText("تسجيل الخروج")
            else:
                self.f95_status.setText("غير مرتبط")
                self.f95_btn.setText("تسجيل الدخول")
            if c.get("itch_key"):
                self.itch_status.setText("⏳ جاري التحقق...")
            else:
                self.itch_status.setText("غير مرتبط")

            def job():
                f95 = itch = None
                f95_err = itch_err = None
                if c.get("f95_cookie"):
                    try:
                        f95 = f95_whoami()
                    except Exception as ex:  # noqa
                        _diag("F95 whoami: %r" % ex)
                        f95_err = ("لا يمكن الوصول إلى f95zone.to من شبكتك الآن (قد يكون محجوباً لديك، "
                                   "جرّب مع VPN). جلسة الدخول ما زالت محفوظة.") \
                            if re.search(r"nodename|servname|getaddrinfo|Name or service|reset by peer", str(ex)) \
                            else friendly_error(ex)
                if c.get("itch_key"):
                    try:
                        itch = itch_whoami()
                    except Exception as ex:  # noqa
                        itch_err = friendly_error(ex)

                def apply():
                    try:
                        if c.get("f95_cookie"):
                            self.f95_status.setText("✔ متصل باسم: %s" % f95 if f95 else
                                                    ("⚠ %s" % f95_err if f95_err else
                                                     "⚠ انتهت الجلسة، سجّل الدخول من جديد"))
                        if c.get("itch_key"):
                            self.itch_status.setText("✔ متصل باسم: %s" % itch if itch else
                                                     ("⚠ المفتاح غير صالح أو تعذر الاتصال: %s" % (itch_err or "")))
                    except RuntimeError:
                        pass  # أُغلقت الصفحة
                self.bridge.ui.emit(apply)
            threading.Thread(target=job, daemon=True).start()

        def account_f95_toggle(self):
            if load_cfg().get("f95_cookie"):
                if QtWidgets.QMessageBox.question(self, "F95zone", "تسجيل الخروج من F95zone في البرنامج؟") != \
                        QtWidgets.QMessageBox.StandardButton.Yes:
                    return
                f95_logout()
            else:
                self.f95_login_dialog()
            self.accounts_refresh()
            self.accounts_check(force=True)

        def account_itch_save(self):
            k = self.itch_e.text().strip()
            c = load_cfg()
            if c.get("itch_key", "") != k:
                c["itch_key"] = k
                save_cfg(c)
                try:
                    os.remove(os.path.join(CACHE_DIR, "itch_owned.json"))
                except OSError:
                    pass
            self.accounts_refresh()
            self.accounts_check(force=True)

        def f95_login_dialog(self, why=""):
            """نافذة تسجيل الدخول إلى F95zone. يكتب المستخدم بياناته بنفسه، ونحفظ كوكي الجلسة فقط."""
            d = QtWidgets.QDialog(self)
            d.setWindowTitle("تسجيل الدخول إلى F95zone")
            d.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
            d.setMinimumWidth(460)
            lay = QtWidgets.QVBoxLayout(d)
            info = QtWidgets.QLabel((why + "\n\n" if why else "") +
                                    "سجّل دخولك بحسابك في F95zone مرة واحدة، فيحفظ البرنامج جلسة الدخول فقط "
                                    "(لا يحفظ كلمة المرور) ليجلب صور ألعابك من الموقع.")
            info.setWordWrap(True)
            lay.addWidget(info)
            form = QtWidgets.QFormLayout()
            u = QtWidgets.QLineEdit()
            u.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
            pw = QtWidgets.QLineEdit()
            pw.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
            pw.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
            form.addRow("اسم المستخدم أو البريد:", u)
            form.addRow("كلمة المرور:", pw)
            lay.addLayout(form)
            alt = QtWidgets.QLabel("أو إن كان حسابك عليه تحقق بخطوتين: انسخ قيمة الكوكي <b>xf_user</b> من متصفحك "
                                   "(أدوات المطور ← Storage/Application ← Cookies ← f95zone.to) والصقها هنا:")
            alt.setWordWrap(True)
            lay.addWidget(alt)
            ck = QtWidgets.QLineEdit()
            ck.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
            ck.setPlaceholderText("xf_user=...")
            lay.addWidget(ck)
            msg = QtWidgets.QLabel("")
            msg.setWordWrap(True)
            msg.setStyleSheet("color:#ff7a7a")
            lay.addWidget(msg)
            bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok |
                                            QtWidgets.QDialogButtonBox.StandardButton.Cancel)
            bb.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText("دخول")
            bb.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
            lay.addWidget(bb)
            bb.rejected.connect(d.reject)

            def go():
                msg.setText("")
                try:
                    if ck.text().strip():
                        f95_set_cookie(ck.text())
                    elif u.text().strip() and pw.text():
                        msg.setText("⏳ جاري تسجيل الدخول...")
                        QtWidgets.QApplication.processEvents()
                        f95_login(u.text().strip(), pw.text())
                    else:
                        msg.setText("اكتب اسم المستخدم وكلمة المرور، أو الصق الكوكي.")
                        return
                    pw.clear()
                    d.accept()
                except Exception as ex:  # noqa
                    pw.clear()
                    msg.setText(str(ex) if re.search(r"[\u0600-\u06FF]", str(ex)) else friendly_error(ex))
            bb.accepted.connect(go)
            return d.exec() == QtWidgets.QDialog.DialogCode.Accepted

        def import_page_url_ask(self, p):
            e = lib_get(p) or {}
            url, ok = QtWidgets.QInputDialog.getText(self, "رابط صفحة اللعبة",
                                                     "الصق رابط صفحة اللعبة (F95zone أو Steam أو itch.io أو GOG أو أي موقع):",
                                                     text=e.get("page_url") or "")
            if ok:
                self.import_page_url(p, url)

        # ---------- أسماء الشخصيات ----------
        def save_names_ui(self, p):
            try:
                names_save(p, [[en, ed.text().strip()] for en, ed in self._name_edits])
                self.statusBar().showMessage("✔ حُفظت الأسماء", 3000)
            except RuntimeError:
                pass

        def apply_names_ui(self, p):
            if not self.game_closed_ok(p):
                return
            if getattr(self, "_name_edits", None):
                self.save_names_ui(p)
            old = names_applied(p)
            if old is None:
                old = getattr(self, "_names_orig", {}) if getattr(self, "_names_orig_for", None) == p else {}
            self.statusBar().showMessage("⏳ تطبيق الأسماء على الترجمات…")

            def job():
                try:
                    n = names_apply(p, old)
                    res = (n, None)
                except Exception as ex:  # noqa
                    res = (0, ex)

                def done():
                    n, ex = res
                    if ex is not None:
                        QtWidgets.QMessageBox.warning(self, "تطبيق الأسماء", friendly_error(ex))
                        return
                    self.statusBar().showMessage("✔ تغيّرت الأسماء في %d نص — جاري تطبيقها على اللعبة…" % n, 8000)
                    self.start_job(p)  # يعيد كتابة ملفات اللعبة من الترجمات المحفوظة (بدون ترجمة جديدة)
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        def detect_names_ui(self, p):
            self.statusBar().showMessage("جاري اكتشاف أسماء الشخصيات...", 10000)

            def job():
                try:
                    info = detect_game(p)
                    proj = None
                    if info.get("engine") == "rpgmaker":
                        proj = Project()
                        for f in info.get("files") or []:
                            h = handler_for(f)
                            if h and os.path.isfile(f):
                                try:
                                    proj.files.append({"entries": h.extract(f)})
                                except Exception:  # noqa
                                    pass
                    before = len(names_load(p))
                    pairs = ensure_names(info, proj, dict(cfg, auto_names=True))
                    msg = "✔ وُجد %d اسم جديد" % (len(pairs) - before) if len(pairs) > before else "لم أجد أسماء جديدة"
                except Exception as ex:  # noqa
                    msg = "تعذر اكتشاف الأسماء: %s" % friendly_error(ex)
                self.bridge.ui.emit(lambda: (self.statusBar().showMessage(msg, 6000),
                                             self.game_path == p and self.open_game(p)))
            threading.Thread(target=job, daemon=True).start()

        # ---------- إدارة صور معرض اللعبة ----------
        def _media_reopen(self, p):
            QtCore.QTimer.singleShot(0, lambda: self.game_path == p and self.open_game(p))

        def media_add(self, p):
            import hashlib
            import shutil
            fs, _ = QtWidgets.QFileDialog.getOpenFileNames(self, "اختر صوراً لمعرض اللعبة", os.path.expanduser("~"),
                                                           "صور (*.png *.jpg *.jpeg *.webp *.gif *.bmp)")
            if not fs:
                return
            d = os.path.join(COVER_DIR, "user")
            os.makedirs(d, exist_ok=True)
            tag = hashlib.md5(os.path.abspath(p).encode("utf-8")).hexdigest()[:12]
            extra = list((lib_get(p) or {}).get("media_extra") or [])
            for k, f in enumerate(fs):
                dst = os.path.join(d, "%s_%d_%d%s" % (tag, int(time.time()), k, os.path.splitext(f)[1].lower() or ".jpg"))
                try:
                    shutil.copyfile(f, dst)
                    extra.append(dst)
                except OSError:
                    pass
            lib_set(p, media_extra=extra)
            self.statusBar().showMessage("✔ أُضيفت %d صورة إلى المعرض" % len(fs), 5000)
            self._media_reopen(p)

        def media_hide(self, p, it):
            e = lib_get(p) or {}
            key = it.get("key")
            if it.get("user"):
                lib_set(p, media_extra=[x for x in (e.get("media_extra") or []) if x != key])
                for k_ in ("hero", "wide"):
                    if e.get(k_) == key:
                        lib_set(p, **{k_: None})
                try:
                    os.remove(key)
                except OSError:
                    pass
            else:
                lib_set(p, media_hidden=list(dict.fromkeys(list(e.get("media_hidden") or []) + [key])))
            self.statusBar().showMessage("✔ حُذفت الصورة من المعرض", 5000)
            self._media_reopen(p)

        def media_unhide(self, p):
            lib_set(p, media_hidden=[])
            self._media_reopen(p)

        def _media_local(self, it):
            """مسار الصورة كاملة على الجهاز (تُنزَّل إن لزم)."""
            f = it.get("full_local")
            if f and os.path.isfile(f):
                return f
            if it.get("full"):
                return fetch_media_file(it["full"])
            return it.get("thumb_local")

        def media_set(self, p, it, kind):
            import hashlib
            import shutil

            def job():
                src = self._media_local(it)
                if not src:
                    self.bridge.ui.emit(lambda: self.statusBar().showMessage("تعذر تنزيل الصورة", 5000))
                    return
                d = os.path.join(COVER_DIR, "user")
                os.makedirs(d, exist_ok=True)
                tag = hashlib.md5(os.path.abspath(p).encode("utf-8")).hexdigest()[:12]
                dst = os.path.join(d, "%s_%s_%d%s" % (tag, kind, int(time.time()), os.path.splitext(src)[1] or ".jpg"))
                shutil.copyfile(src, dst)
                old = (lib_get(p) or {}).get(kind)

                def apply():
                    lib_set(p, **{kind: dst})
                    if old and os.path.dirname(old) == d and old not in ((lib_get(p) or {}).get("media_extra") or []):
                        try:
                            os.remove(old)
                        except OSError:
                            pass
                    self.statusBar().showMessage("✔ تم تعيين " + ("صورة الخلفية" if kind == "hero" else "صورة البطاقة"), 5000)
                    if kind == "wide" and self.tiles.get(p):
                        self.tiles[p].set_cover(dst)
                    self._media_reopen(p)
                self.bridge.ui.emit(apply)
            threading.Thread(target=job, daemon=True).start()

        def media_save(self, it):
            import shutil

            def job():
                src = self._media_local(it)
                self.bridge.ui.emit(lambda: ask(src))

            def ask(src):
                if not src:
                    return
                dst, _ = QtWidgets.QFileDialog.getSaveFileName(self, "حفظ الصورة", os.path.join(
                    os.path.expanduser("~"), "Downloads", os.path.basename(src)))
                if dst:
                    shutil.copyfile(src, dst)
                    self.statusBar().showMessage("✔ حُفظت الصورة", 5000)
            threading.Thread(target=job, daemon=True).start()

        def video_fallback(self, url, store=None, retry=None):
            """تشغيل المقطع من مصدره مباشرة دون تنزيل أي إضافة: Safari على ماك (يشغّل مقاطع Steam فوراً)،
            وصفحة اللعبة في المتجر على الأنظمة الأخرى."""
            import subprocess
            if sys.platform == "darwin" and url:
                try:
                    subprocess.Popen(["open", "-a", "Safari", url])
                    self.statusBar().showMessage("▶ يُشغَّل المقطع في Safari مباشرة من Steam", 6000)
                    return
                except Exception:  # noqa
                    pass
            QtGui.QDesktopServices.openUrl(QtCore.QUrl(store if (store and ".m3u8" in (url or "")) else url))
            self.statusBar().showMessage("▶ فُتح المقطع في المتصفح", 6000)

        def install_runtime_ui(self, installer, what, first_msg, then=None, title="تشغيل بدون Wine"):
            if getattr(self, "_nw_busy", False):
                return
            self._nw_busy = True
            dlg = QtWidgets.QProgressDialog(first_msg, None, 0, 0, self)
            dlg.setWindowTitle(title)
            dlg.setMinimumWidth(460)
            dlg.setCancelButton(None)
            dlg.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
            dlg.show()

            def ui(fn):
                self.bridge.ui.emit(fn)

            def prog(a, b):
                if b:
                    ui(lambda: (dlg.setRange(0, 100), dlg.setValue(int(a * 100 / b)),
                                dlg.setLabelText("⏳ تحميل %s: %d / %d ميغابايت" % (what, a >> 20, b >> 20))))

            def step(t):
                ui(lambda: (dlg.setRange(0, 0), dlg.setLabelText(t)))

            def done(err):
                self._nw_busy = False
                dlg.close()
                if err:
                    QtWidgets.QMessageBox.warning(self, title, err + "\n\nتأكد من الاتصال بالإنترنت ثم حاول مرة أخرى.")
                elif then:
                    then()

            def job():
                try:
                    installer(prog, step)
                    ui(lambda: done(None))
                except Exception as e:  # noqa
                    ui(lambda m=str(e): done(m))
            threading.Thread(target=job, daemon=True).start()

        def wine_doctor_ui(self):
            """نافذة فحص وإصلاح Wine خطوة بخطوة."""
            mac = sys.platform == "darwin"
            wine, app = find_wine()
            if not wine and not mac:
                QtWidgets.QMessageBox.information(self, "Wine", "ثبّت Wine من مدير الحزم في توزيعتك، ثم أعد المحاولة.\n"
                                                  "على Steam Deck الأسهل تشغيل ألعاب ويندوز عبر Steam (Proton).")
                return
            if not wine and QtWidgets.QMessageBox.question(
                    self, "تثبيت Wine", "Wine غير مثبت. تحميل Wine Staging %s الرسمي وتثبيته الآن؟\n"
                                       "(حوالي 200 ميغابايت، يُثبَّت في مجلد Applications الخاص بك)" % WINE_TAG) \
                    != QtWidgets.QMessageBox.StandardButton.Yes:
                return
            gst = False
            if wine_needs_gst():
                gst = QtWidgets.QMessageBox.question(
                    self, "GStreamer", "Wine على الماك يحتاج GStreamer لتشغيل الفيديو والصوت في كثير من الألعاب، "
                                       "وغيابه سبب شائع للأخطاء.\nتثبيته الآن؟ (سيطلب النظام كلمة المرور)") \
                    == QtWidgets.QMessageBox.StandardButton.Yes
            d = QtWidgets.QDialog(self)
            d.setWindowTitle("تثبيت / إصلاح Wine")
            d.resize(640, 460)
            v = QtWidgets.QVBoxLayout(d)
            v.addWidget(label("فحص Wine وإصلاحه", "h2"))
            steps = QtWidgets.QListWidget()
            v.addWidget(steps, 1)
            pb = QtWidgets.QProgressBar()
            pb.setRange(0, 0)
            v.addWidget(pb)
            logw = QtWidgets.QPlainTextEdit()
            logw.setReadOnly(True)
            logw.setMaximumHeight(110)
            v.addWidget(logw)
            row = QtWidgets.QHBoxLayout()
            cp = button("نسخ التقرير", None, lambda: QtWidgets.QApplication.clipboard().setText(
                "\n".join(steps.item(i).text() for i in range(steps.count())) + "\n\n" + logw.toPlainText()))
            row.addWidget(cp)
            row.addStretch(1)
            close = button("إغلاق", "accent", d.accept)
            close.setEnabled(False)
            row.addWidget(close)
            v.addLayout(row)

            def ui(fn):
                self.bridge.ui.emit(fn)

            def step(t):
                ui(lambda: (steps.addItem(t), steps.scrollToBottom()))

            def log(t):
                ui(lambda: logw.appendPlainText(t))

            def prog(a, b):
                if b:
                    ui(lambda: (pb.setRange(0, 100), pb.setValue(int(a * 100 / b))))

            def job():
                try:
                    rep_ = wine_doctor(step, log, install_wine=True, install_gst=gst, progress=prog)
                    ok = rep_ and all(r[1] for r in rep_ if r[0] != "GStreamer")
                except Exception as e:  # noqa
                    rep_, ok = [], False
                    step("✘ خطأ: %s" % e)

                def done():
                    pb.setRange(0, 1)
                    pb.setValue(1)
                    close.setEnabled(True)
                    steps.addItem("")
                    steps.addItem("✅ Wine جاهز لتشغيل الألعاب." if ok else
                                  "⚠ بقيت مشكلة — انسخ التقرير وأرسله لي.")
                    if hasattr(self, "runner_found"):
                        self.update_runner_status()
                ui(done)
            threading.Thread(target=job, daemon=True).start()
            d.exec()

        def choose_runner(self, p, for_launch):
            """نافذة اختيار التطبيق الذي يشغّل ألعاب ويندوز. يعيد True إذا اختار المستخدم."""
            e = lib_get(p) or {}
            found = detect_runners()
            d = QtWidgets.QDialog(self)
            d.setWindowTitle("تشغيل لعبة ويندوز")
            d.setMinimumWidth(460)
            v = QtWidgets.QVBoxLayout(d)
            v.addWidget(label("«%s» لعبة ويندوز." % e.get("name", ""), "h2"))
            v.addWidget(label("اختر التطبيق الذي تريد تشغيلها به على هذا الجهاز:", "muted", True))
            grp = QtWidgets.QButtonGroup(d)
            opts = []
            cur = e.get("runner") or cfg.get("win_runner", "")
            for k, t in WIN_RUNNERS[1:]:
                if k == "custom":
                    continue
                rb = QtWidgets.QRadioButton(t + ("" if k in found else "   (غير مثبت)"))
                rb.setEnabled(k in found)
                rb.setChecked(k == cur and k in found)
                grp.addButton(rb)
                v.addWidget(rb)
                opts.append((rb, k, None))
            app_path = [e.get("runner_app") or cfg.get("win_runner_app") or ""]
            rc = QtWidgets.QRadioButton("تطبيق آخر: " + (os.path.basename(app_path[0]) or "اختر..."))
            rc.setChecked(cur == "custom")
            grp.addButton(rc)
            v.addWidget(rc)

            def pick_app():
                start = "/Applications" if sys.platform == "darwin" else os.path.expanduser("~")
                f, _ = QtWidgets.QFileDialog.getOpenFileName(d, "اختر التطبيق", start, "تطبيقات (*.app);;كل الملفات (*)")
                if f:
                    app_path[0] = f
                    rc.setText("تطبيق آخر: " + os.path.basename(f))
                    rc.setChecked(True)
            rc.clicked.connect(lambda *_: (not app_path[0]) and pick_app())
            v.addWidget(button("📂 اختيار تطبيق آخر...", "link", pick_app))
            if not WINE_HIDDEN:
                v.addWidget(button("🍷 تثبيت / إصلاح Wine...", "link", lambda: (d.reject(), self.wine_doctor_ui())))
            v.addSpacing(6)
            scope_all = QtWidgets.QRadioButton("استخدمه لكل ألعاب ويندوز")
            scope_one = QtWidgets.QRadioButton("لهذه اللعبة فقط")
            (scope_one if e.get("runner") else scope_all).setChecked(True)
            sg = QtWidgets.QButtonGroup(d)
            sg.addButton(scope_all)
            sg.addButton(scope_one)
            v.addWidget(scope_all)
            v.addWidget(scope_one)
            if not found:
                v.addWidget(label("لم أجد GameHub أو CrossOver أو Wine على جهازك. ثبّت أحدها أو اختر تطبيقاً آخر.",
                                  "muted", True))
            bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                            | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
            bb.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText("▶ تشغيل" if for_launch else "حفظ")
            bb.accepted.connect(d.accept)
            bb.rejected.connect(d.reject)
            v.addWidget(bb)
            if d.exec() != QtWidgets.QDialog.DialogCode.Accepted:
                return False
            choice = None
            for rb, k, _ in opts:
                if rb.isChecked():
                    choice = k
            if rc.isChecked():
                if not app_path[0]:
                    return False
                choice = "custom"
            if not choice:
                return False
            if scope_all.isChecked():
                cfg["win_runner"] = choice
                if choice == "custom":
                    cfg["win_runner_app"] = app_path[0]
                save_cfg(cfg)
                lib_set(p, runner=None, runner_app=None)
                if hasattr(self, "runner"):
                    self.runner.setCurrentIndex(max(0, self.runner.findData(choice)))
                    self.update_runner_status()
            else:
                lib_set(p, runner=choice, runner_app=app_path[0] if choice == "custom" else None)
            self.statusBar().showMessage("✔ ستُشغَّل ألعاب ويندوز عبر " + dict(WIN_RUNNERS)[choice].split(" (")[0], 6000)
            return True

        # ---------- SteamGridDB ----------
        def ask_sgdb_key(self):
            d = QtWidgets.QDialog(self)
            d.setWindowTitle("مفتاح SteamGridDB")
            v = QtWidgets.QVBoxLayout(d)
            v.addWidget(label("SteamGridDB فيه أغلفة وأيقونات لآلاف الألعاب. يحتاج مفتاحاً مجانياً:", None, True))
            v.addWidget(label("1) سجّل الدخول في الموقع (بحساب Steam مثلاً)\n2) افتح صفحة المفتاح واضغط Generate\n3) الصق المفتاح هنا", "muted"))
            v.addWidget(button("🔗 فتح صفحة المفتاح", "link", lambda: self.open_url(SGDB_KEY_URL)))
            ed = QtWidgets.QLineEdit(cfg.get("sgdb_key", ""))
            ed.setPlaceholderText("الصق مفتاح SteamGridDB هنا")
            v.addWidget(ed)
            bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                            | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
            bb.accepted.connect(d.accept)
            bb.rejected.connect(d.reject)
            v.addWidget(bb)
            if d.exec() == QtWidgets.QDialog.DialogCode.Accepted and ed.text().strip():
                cfg["sgdb_key"] = ed.text().strip()
                save_cfg(cfg)
                if hasattr(self, "sgdb_e"):
                    self.sgdb_e.setText(cfg["sgdb_key"])
                return True
            return False

        def pick_cover_sgdb(self, p):
            """نافذة اختيار غلاف أو أيقونة من SteamGridDB."""
            if not cfg.get("sgdb_key") and not self.ask_sgdb_key():
                return
            e = lib_get(p) or {}
            key = cfg["sgdb_key"]
            d = QtWidgets.QDialog(self)
            d.setWindowTitle("اختيار غلاف من SteamGridDB")
            d.resize(980, 700)
            v = QtWidgets.QVBoxLayout(d)
            top = QtWidgets.QHBoxLayout()
            q = QtWidgets.QLineEdit(re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", e.get("name", "")))
            q.setPlaceholderText("اسم اللعبة بالإنجليزية")
            top.addWidget(q, 1)
            sb = button("🔍 بحث", "accent")
            top.addWidget(sb)
            v.addLayout(top)
            mid = QtWidgets.QHBoxLayout()
            games = QtWidgets.QListWidget()
            games.setMaximumWidth(260)
            mid.addWidget(games)
            right = QtWidgets.QVBoxLayout()
            kind = QtWidgets.QComboBox()
            for k, t in [("grids", "أغلفة طولية"), ("icons", "أيقونات"), ("heroes", "صور عريضة"), ("logos", "شعارات")]:
                kind.addItem(t, k)
            right.addWidget(kind)
            grid = QtWidgets.QListWidget()
            grid.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
            grid.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
            grid.setMovement(QtWidgets.QListView.Movement.Static)
            grid.setIconSize(QtCore.QSize(150, 225))
            grid.setSpacing(8)
            right.addWidget(grid, 1)
            mid.addLayout(right, 1)
            v.addLayout(mid, 1)
            status = label("", "muted")
            v.addWidget(status)
            bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                            | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
            bb.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText("✔ استخدام الصورة المحددة")
            bb.accepted.connect(d.accept)
            bb.rejected.connect(d.reject)
            v.addWidget(bb)
            tdir = os.path.join(CACHE_DIR, "sgdb_thumbs")
            gen = [0]

            def run(fn, done):
                def job():
                    try:
                        r, err = fn(), None
                    except Exception as ex:  # noqa
                        r, err = None, str(ex)
                    self.bridge.ui.emit(lambda: done(r, err))
                threading.Thread(target=job, daemon=True).start()

            def do_search():
                status.setText("⏳ جاري البحث...")
                games.clear()
                grid.clear()

                def find():
                    res = sgdb_search(q.text(), key)
                    steam_id = None
                    if e.get("appid"):
                        try:
                            steam_id = sgdb_game_by_steam(e["appid"], key)
                        except Exception:  # noqa
                            steam_id = None
                    return res, steam_id

                def done(r, err):
                    if err:
                        status.setText("✘ " + err[:150] + ("  — تأكد من المفتاح" if "401" in err or "403" in err else ""))
                        return
                    res, steam_id = r
                    if steam_id and all(g["id"] != steam_id for g in res):
                        res = [{"id": steam_id, "name": e.get("name", ""), "year": ""}] + res
                    sure = None  # اللعبة التي نتأكد أنها هي: رقم Steam، أو اختيارك السابق، أو اسم مطابق تماماً
                    for g in res:
                        mark = ""
                        if steam_id and g["id"] == steam_id:
                            mark = "✔ Steam  "
                        elif e.get("sgdb_ok") and g["id"] == e.get("sgdb_id"):
                            mark = "✔ "
                        it = QtWidgets.QListWidgetItem(mark + g["name"] + (" (%s)" % g["year"] if g["year"] else ""))
                        it.setData(Qt.ItemDataRole.UserRole, g["id"])
                        games.addItem(it)
                        if sure is None and (mark or sgdb_name_match(g["name"], e.get("name", ""))):
                            sure = games.count() - 1
                    if not games.count():
                        status.setText("لا نتائج — جرّب اسماً آخر")
                    elif sure is not None:
                        games.setCurrentRow(sure)
                    else:
                        status.setText("%d نتيجة — لم أجد اسماً مطابقاً تماماً: اختر لعبتك الصحيحة من القائمة" % games.count())
                run(find, done)

            def load_images(*_):
                it = games.currentItem()
                if not it:
                    return
                gid, k = it.data(Qt.ItemDataRole.UserRole), kind.currentData()
                gen[0] += 1
                my = gen[0]
                grid.clear()
                status.setText("⏳ جاري تحميل الصور...")
                big = k in ("heroes", "logos")
                grid.setIconSize(QtCore.QSize(300, 100) if big else (QtCore.QSize(128, 128) if k == "icons" else QtCore.QSize(150, 225)))

                def done(imgs, err):
                    if my != gen[0]:
                        return
                    if err:
                        status.setText("✘ " + err[:150])
                        return
                    status.setText("%d صورة — اختر واحدة ثم اضغط «استخدام»" % len(imgs) if imgs else "لا توجد صور من هذا النوع")
                    for n, im in enumerate(imgs[:60]):
                        li = QtWidgets.QListWidgetItem("%sx%s" % (im["width"], im["height"]))
                        li.setData(Qt.ItemDataRole.UserRole, im["url"])
                        grid.addItem(li)

                        def thumb(im=im, li=li):
                            import hashlib
                            fp = os.path.join(tdir, hashlib.md5(im["thumb"].encode()).hexdigest() + os.path.splitext(im["thumb"])[1][:5])
                            if not os.path.exists(fp):
                                download(im["thumb"], fp, timeout=20, curl_timeout=40)
                            return fp

                        def set_icon(fp, err, li=li):
                            if fp and my == gen[0]:
                                try:
                                    li.setIcon(QtGui.QIcon(fp))
                                except RuntimeError:
                                    pass
                        run(thumb, set_icon)
                run(lambda: sgdb_images(gid, key, k), done)
            sb.clicked.connect(lambda *_: do_search())
            q.returnPressed.connect(do_search)
            games.currentItemChanged.connect(load_images)
            kind.currentIndexChanged.connect(load_images)
            grid.itemDoubleClicked.connect(lambda *_: d.accept())
            do_search()
            if d.exec() != QtWidgets.QDialog.DialogCode.Accepted or not grid.currentItem():
                return
            url = grid.currentItem().data(Qt.ItemDataRole.UserRole)
            import hashlib
            dst = os.path.join(COVER_DIR, "sgdb_" + hashlib.md5(p.encode("utf-8")).hexdigest()[:12]
                               + (os.path.splitext(url)[1][:5] or ".png"))
            try:
                download(url, dst, timeout=60)
            except Exception as ex:  # noqa
                QtWidgets.QMessageBox.warning(self, "SteamGridDB", "تعذر تحميل الصورة: %s" % ex)
                return
            gi = games.currentItem()
            field = {"heroes": "hero", "logos": "logo"}.get(kind.currentData(), "cover")
            lib_set(p, **{field: dst, "sgdb_id": gi.data(Qt.ItemDataRole.UserRole) if gi else e.get("sgdb_id"),
                          "sgdb_ok": True})
            if getattr(self, "game_path", None) == p and self.pages.currentIndex() == 4:
                self.open_game(p)
            self.refresh_library()
            self.statusBar().showMessage("✔ تم تغيير الصورة", 5000)

        def rename_game(self, p):
            e = lib_get(p) or {}
            name, ok = QtWidgets.QInputDialog.getText(self, "إعادة التسمية", "اسم اللعبة:", text=e.get("name", ""))
            if ok and name.strip():
                lib_set(p, name=name.strip())
                self.refresh_library()


        # ================= صفحة المراجعة =================
        def build_editor(self):
            page = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(page)
            v.setContentsMargins(24, 20, 24, 16)
            v.setSpacing(10)
            hdr = QtWidgets.QHBoxLayout()
            self.ed_title = label("مراجعة الترجمة", "h1")
            hdr.addWidget(self.ed_title, 1)
            self.ed_stats = label("", "muted")
            hdr.addWidget(self.ed_stats)
            v.addLayout(hdr)

            tb = QtWidgets.QHBoxLayout()
            self.search = QtWidgets.QLineEdit()
            self.search.setPlaceholderText("🔍 ابحث في الأصل أو الترجمة...  (Ctrl+F)")
            self.search.setClearButtonEnabled(True)
            self.search.textChanged.connect(lambda t: (self.fmodel.set(text=t), self.update_stats()))
            tb.addWidget(self.search, 2)
            self.filter_cb = QtWidgets.QComboBox()
            self.filter_cb.addItems(["كل النصوص", "غير المترجمة", "المترجمة", "مشاكل الوسوم ⚠", "🚩 المُبلّغ عنها (F8)"])
            self.filter_cb.setToolTip("🚩: الجمل التي ضغطت عليها F8 داخل اللعبة لأنها غلط. تختفي من القائمة بعد تعديلها.")
            self.filter_cb.currentIndexChanged.connect(lambda i: (self.fmodel.set(mode=i), self.update_stats()))
            tb.addWidget(self.filter_cb)
            tb.addWidget(button("🌐 ترجمة المحدد", None, self.translate_selected, "ترجمة الأسطر المحددة آلياً من جديد"))
            tb.addWidget(button("ترجمة الناقص", None, self.translate_missing, "ترجمة كل ما لم يُترجم بعد"))
            tb.addWidget(button("🔁 بحث واستبدال", None, self.find_replace))
            more = QtWidgets.QToolButton()
            more.setText("⋯ المزيد")
            more.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
            menu = QtWidgets.QMenu(more)
            menu.addAction("تصدير CSV (للترجمة في Excel)", lambda *_: self.export_csv())
            menu.addAction("استيراد CSV", lambda *_: self.import_csv())
            menu.addSeparator()
            menu.addAction("فتح ملفات نصوص يدوياً...", lambda *_: self.open_manual())
            menu.addAction("مسح الترجمات المحددة", lambda *_: self.clear_selected())
            more.setMenu(menu)
            tb.addWidget(more)
            self.save_btn = button("💾 حفظ على اللعبة", "accent", self.save_to_game, "Ctrl+S")
            tb.addWidget(self.save_btn)
            v.addLayout(tb)

            split = QtWidgets.QSplitter(Qt.Orientation.Vertical)
            self.model = TextModel()
            self.model.edited.connect(self.mark_dirty)
            self.fmodel = FilterModel()
            self.fmodel.setSourceModel(self.model)
            self.table = QtWidgets.QTableView()
            self.table.setModel(self.fmodel)
            self.table.setAlternatingRowColors(True)
            self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
            self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.DoubleClicked
                                       | QtWidgets.QAbstractItemView.EditTrigger.EditKeyPressed)
            self.table.verticalHeader().hide()
            hh = self.table.horizontalHeader()
            hh.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
            hh.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
            hh.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.Stretch)
            hh.setSectionResizeMode(3, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
            self.table.selectionModel().currentRowChanged.connect(self.on_row)
            split.addWidget(self.table)

            det = card()
            dv = QtWidgets.QVBoxLayout(det)
            dv.setContentsMargins(14, 10, 14, 10)
            dh = QtWidgets.QHBoxLayout()
            dh.addWidget(label("النص الأصلي", "muted"))
            dh.addStretch(1)
            self.tok_lbl = label("", "muted")
            dh.addWidget(self.tok_lbl)
            dv.addLayout(dh)
            self.d_src = QtWidgets.QPlainTextEdit()
            self.d_src.setReadOnly(True)
            self.d_src.setMaximumHeight(70)
            self.d_src.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            dv.addWidget(self.d_src)
            dv.addWidget(label("الترجمة — Ctrl+Enter للحفظ والانتقال للتالي", "muted"))
            self.d_tr = QtWidgets.QPlainTextEdit()
            self.d_tr.setMaximumHeight(90)
            dv.addWidget(self.d_tr)
            db = QtWidgets.QHBoxLayout()
            db.addWidget(button("✔ حفظ والتالي", "accent", self.detail_save))
            db.addWidget(button("🌐 ترجمة آلية", None, self.detail_auto))
            db.addWidget(button("نسخ الأصل", None, lambda: self.d_tr.setPlainText(self.d_src.toPlainText())))
            db.addStretch(1)
            dv.addLayout(db)
            sc = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+Return"), self.d_tr)
            sc.setContext(Qt.ShortcutContext.WidgetShortcut)
            sc.activated.connect(lambda *_: self.detail_save())
            split.addWidget(det)
            split.setStretchFactor(0, 4)
            split.setStretchFactor(1, 1)
            v.addWidget(split, 1)
            self.empty_ed = label("افتح لعبة من «الرئيسية» (زر ✏️ مراجعة) لعرض نصوصها هنا.", "muted")
            v.addWidget(self.empty_ed)
            return page

        # ================= صفحة المسرد =================
        def build_glossary(self):
            page = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(page)
            v.setContentsMargins(32, 24, 32, 20)
            v.setSpacing(12)
            v.addWidget(label("المسرد والسياق", "h1"))
            v.addWidget(label("أضف أسماء الشخصيات والمصطلحات لتُترجم دائماً بنفس الطريقة. اترك خانة الترجمة فارغة "
                              "لإبقاء الكلمة كما هي (مثل أسماء الشخصيات).", "muted", True))
            self.gloss = QtWidgets.QTableWidget(0, 2)
            self.gloss.setHorizontalHeaderLabels(["المصطلح الأصلي", "الترجمة (فارغ = لا تترجم)"])
            self.gloss.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
            self.gloss.verticalHeader().hide()
            for term, tr in cfg.get("glossary", []):
                self.add_gloss_row(term, tr)
            self.gloss.itemChanged.connect(self.save_gloss)
            v.addWidget(self.gloss, 1)
            gb = QtWidgets.QHBoxLayout()
            gb.addWidget(button("➕ إضافة مصطلح", "accent", lambda: self.add_gloss_row("", "", True)))
            gb.addWidget(button("🗑 حذف المحدد", None, self.del_gloss))
            gb.addStretch(1)
            v.addLayout(gb)
            v.addWidget(label("سياق اللعبة (يُرسل مع الترجمة عبر Claude / OpenAI)", "h2"))
            self.notes = QtWidgets.QPlainTextEdit(cfg.get("notes", ""))
            self.notes.setPlaceholderText("مثال: لعبة فانتازيا. البطل يتحدث بأسلوب ودّي. استخدم لغة عربية فصحى بسيطة.")
            self.notes.setMaximumHeight(110)
            self.notes.textChanged.connect(lambda: (cfg.__setitem__("notes", self.notes.toPlainText()), save_cfg(cfg)))
            v.addWidget(self.notes)
            return page

        def add_gloss_row(self, term, tr, focus=False):
            self.gloss.blockSignals(True)
            r = self.gloss.rowCount()
            self.gloss.insertRow(r)
            self.gloss.setItem(r, 0, QtWidgets.QTableWidgetItem(term))
            self.gloss.setItem(r, 1, QtWidgets.QTableWidgetItem(tr))
            self.gloss.blockSignals(False)
            if focus:
                self.gloss.setCurrentCell(r, 0)
                self.gloss.editItem(self.gloss.item(r, 0))

        def save_gloss(self, *_):
            rows = []
            for r in range(self.gloss.rowCount()):
                a = self.gloss.item(r, 0)
                b = self.gloss.item(r, 1)
                if a and a.text().strip():
                    rows.append([a.text().strip(), b.text().strip() if b else ""])
            cfg["glossary"] = rows
            save_cfg(cfg)

        def del_gloss(self):
            for r in sorted({i.row() for i in self.gloss.selectedIndexes()}, reverse=True):
                self.gloss.removeRow(r)
            self.save_gloss()

        # ================= صفحة الإعدادات =================
        def build_settings(self):
            page = QtWidgets.QWidget()
            outer = QtWidgets.QVBoxLayout(page)
            outer.setContentsMargins(0, 0, 0, 0)
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            outer.addWidget(scroll)
            body = QtWidgets.QWidget()
            scroll.setWidget(body)
            v = QtWidgets.QVBoxLayout(body)
            v.setContentsMargins(32, 24, 32, 24)
            v.setSpacing(14)
            v.addWidget(label("الإعدادات", "h1"))

            c1 = card()
            f1 = QtWidgets.QFormLayout(c1)
            f1.setContentsMargins(20, 16, 20, 16)
            f1.setSpacing(10)
            self.f1 = f1
            f1.addRow(label("خدمة الترجمة", "h2"))
            self.prov = QtWidgets.QComboBox()
            self.prov.setMaxVisibleItems(25)
            grp = None
            for k, sp in PROVIDER_SPECS.items():
                if sp["group"] != grp:
                    grp = sp["group"]
                    self.prov.addItem("──  " + grp + "  ──", None)
                    it = self.prov.model().item(self.prov.count() - 1)
                    it.setEnabled(False)
                self.prov.addItem("    " + sp["name"], k)
            self.prov.setCurrentIndex(max(1, self.prov.findData(cfg.get("provider", "google"))))
            f1.addRow("الخدمة:", self.prov)
            dr = QtWidgets.QHBoxLayout()
            self.prov_desc = label("", "muted", True)
            dr.addWidget(self.prov_desc, 1)
            self.get_key_btn = button("🔗 احصل على مفتاح", "link", lambda: self.open_url(provider_spec(self.cur_prov()).get("url")))
            dr.addWidget(self.get_key_btn)
            f1.addRow(dr)
            self.key = QtWidgets.QLineEdit()
            self.key.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
            f1.addRow("مفتاح API:", self.key)
            self.region_e = QtWidgets.QLineEdit(cfg.get("region", ""))
            self.region_e.setPlaceholderText("مثال: westeurope أو uaenorth (اتركه فارغاً للمورد العالمي)")
            f1.addRow("المنطقة (Region):", self.region_e)
            mr = QtWidgets.QHBoxLayout()
            self.model_cb = QtWidgets.QComboBox()
            self.model_cb.setEditable(True)
            self.model_cb.setMinimumWidth(260)
            mr.addWidget(self.model_cb, 1)
            self.fetch_btn = button("🔄 جلب النماذج", None, self.fetch_models, "جلب أحدث النماذج المتاحة من الخدمة")
            mr.addWidget(self.fetch_btn)
            self.model_w = QtWidgets.QWidget()
            self.model_w.setLayout(mr)
            f1.addRow("النموذج:", self.model_w)
            self.base_e = QtWidgets.QLineEdit()
            self.base_e.setPlaceholderText("https://.../v1")
            f1.addRow("عنوان الخدمة:", self.base_e)

            # لوحة النماذج المحلية (Ollama)
            self.local_w = QtWidgets.QFrame()
            lv = QtWidgets.QVBoxLayout(self.local_w)
            lv.setContentsMargins(0, 4, 0, 4)
            ram = total_ram_gb()
            sug = suggest_local_model()
            lv.addWidget(label("ذاكرة جهازك: %.0f غيغابايت — النموذج المقترح لك: %s" % (ram, sug), "muted", True))
            lr = QtWidgets.QHBoxLayout()
            self.local_cb = QtWidgets.QComboBox()
            for name, desc, size, need in OLLAMA_CATALOG:
                self.local_cb.addItem("%s  •  %s  •  %.1f GB  •  يحتاج %d GB ذاكرة" % (name, desc, size, need), name)
            cur_local = (cfg.get("models") or {}).get("ollama") or sug
            if self.local_cb.findData(cur_local) < 0:
                self.local_cb.addItem(cur_local, cur_local)
            self.local_cb.setCurrentIndex(max(0, self.local_cb.findData(cur_local)))
            lr.addWidget(self.local_cb, 1)
            self.local_btn = button("⬇️ تثبيت وتجهيز", "accent", lambda: self.install_local())
            lr.addWidget(self.local_btn)
            lv.addLayout(lr)
            self.local_pb = QtWidgets.QProgressBar()
            self.local_pb.setTextVisible(False)
            self.local_pb.setFixedHeight(8)
            self.local_pb.hide()
            lv.addWidget(self.local_pb)
            self.local_lbl = label("", "muted", True)
            lv.addWidget(self.local_lbl)
            f1.addRow(self.local_w)

            self.src_lang = QtWidgets.QComboBox()
            for code, name in [("auto", "تلقائي"), ("en", "الإنجليزية"), ("ja", "اليابانية"), ("zh", "الصينية"),
                               ("ko", "الكورية"), ("ru", "الروسية"), ("es", "الإسبانية"), ("fr", "الفرنسية"),
                               ("de", "الألمانية"), ("pt", "البرتغالية")]:
                self.src_lang.addItem(name, code)
            i = self.src_lang.findData(cfg.get("source_lang", "auto"))
            self.src_lang.setCurrentIndex(max(0, i))
            f1.addRow("لغة اللعبة الأصلية:", self.src_lang)
            tr = QtWidgets.QHBoxLayout()
            tr.addWidget(button("🧪 اختبار الاتصال", None, self.test_conn))
            self.test_lbl = label("", "muted", True)
            tr.addWidget(self.test_lbl, 1)
            f1.addRow(tr)
            v.addWidget(c1)
            self._loading = False
            self.load_provider_fields()

            c2 = card()
            f2 = QtWidgets.QFormLayout(c2)
            f2.setContentsMargins(20, 16, 20, 16)
            f2.setSpacing(10)
            f2.addRow(label("عرض النص داخل اللعبة", "h2"))
            self.wrap = QtWidgets.QSpinBox()
            self.wrap.setRange(0, 300)
            _w0 = int(cfg.get("wrap") or 0)
            self.wrap.setValue(_w0 if _w0 >= 12 else 0)
            self.wrap.setSpecialValueText("تلقائي حسب المحرك")
            self.wrap.setToolTip("تلقائي: يُقسَّم النص الطويل على الأسطر حسب عرض نافذة الحوار في ألعاب RPG Maker.\n"
                                 "أو حدد عدد الأحرف في السطر لكل الألعاب (مثلاً 40). ويمكن تغييره لكل لعبة من صفحتها.")
            f2.addRow("كسر السطر بعد (حرف):", self.wrap)
            self.strip = QtWidgets.QCheckBox("حذف التشكيل (يفيد مع الخطوط التي تعرضه بشكل سيئ)")
            self.strip.setChecked(bool(cfg.get("strip")))
            f2.addRow(self.strip)
            self.live_fast = QtWidgets.QCheckBox("عند اختيار نموذج محلي: استخدم Google للترجمة أثناء اللعب (أسرع بكثير)")
            self.live_fast.setChecked(cfg.get("live_fast", True))
            self.live_fast.setToolTip("النماذج المحلية تتأخر ثواني في كل جملة. يبقى نموذجك المحلي لتعريب اللعبة كاملة مسبقاً.")
            self.live_fast.toggled.connect(lambda on: (cfg.__setitem__("live_fast", bool(on)), save_cfg(cfg)))
            f2.addRow(self.live_fast)
            self.fast_first = QtWidgets.QCheckBox("عند اختيار نموذج محلي: ترجم بسرعة أولاً لألعب فوراً، ثم حسّن الترجمة بالنموذج في الخلفية")
            self.fast_first.setChecked(cfg.get("fast_first", True))
            self.fast_first.setToolTip("بدل انتظار ساعات: تصبح اللعبة جاهزة خلال دقائق، ويستبدل نموذجك المحلي الترجمات تدريجياً بترجمة أفضل.")
            self.fast_first.toggled.connect(lambda on: (cfg.__setitem__("fast_first", bool(on)), save_cfg(cfg),
                                                        self.resume_refines() if on else self.pause_refine()))
            f2.addRow(self.fast_first)
            v.addWidget(c2)

            if os.name != "nt":
                c4 = card()
                f4 = QtWidgets.QFormLayout(c4)
                f4.setContentsMargins(20, 16, 20, 16)
                f4.setSpacing(10)
                f4.addRow(label("ألعاب ويندوز على ماك / لينكس", "h2"))
                f4.addRow(label("اختر التطبيق الذي يشغّل ألعاب ويندوز (.exe). البرنامج لا يختار من نفسه؛ "
                                "إن لم تحدد شيئاً سيسألك عند أول تشغيل. وتقدر تحدد تطبيقاً مختلفاً لكل لعبة من قائمة ⋯.",
                                "muted", True))
                self.runner = QtWidgets.QComboBox()
                for k, t in WIN_RUNNERS:
                    if k == "gamehub" and sys.platform != "darwin":
                        continue
                    self.runner.addItem(t, k)
                _wr = cfg.get("win_runner", "")
                self.runner.setCurrentIndex(max(0, self.runner.findData("" if _wr == "auto" else _wr)))
                f4.addRow("التشغيل عبر:", self.runner)
                rr = QtWidgets.QHBoxLayout()
                self.runner_app_lbl = label(os.path.basename(cfg.get("win_runner_app") or "") or "لم يُختر", "muted")
                rr.addWidget(button("اختيار تطبيق...", None, self.pick_runner_app))
                rr.addWidget(self.runner_app_lbl, 1)
                f4.addRow("تطبيق آخر:", rr)
                self.runner_found = label("", "muted", True)
                f4.addRow("المكتشف على جهازك:", self.runner_found)
                if not WINE_HIDDEN:
                    wr = QtWidgets.QHBoxLayout()
                    wr.addWidget(button("🍷 تثبيت / إصلاح Wine", "accent", lambda: self.wine_doctor_ui(),
                                        "يفحص Wine ويصلح مشاكله الشائعة خطوة بخطوة"))
                    wr.addStretch(1)
                    f4.addRow(wr)
                self.runner.currentIndexChanged.connect(lambda *_: (cfg.__setitem__("win_runner", self.runner.currentData()),
                                                                     save_cfg(cfg), self.update_runner_status()))
                v.addWidget(c4)
                self.update_runner_status()

            c5 = card()
            f5 = QtWidgets.QFormLayout(c5)
            f5.setContentsMargins(20, 16, 20, 16)
            f5.setSpacing(10)
            f5.addRow(label("الحسابات", "h2"))
            f5.addRow(label("اربط حساباتك في المنصات ليجلب البرنامج صور ألعابك ومعلوماتها، حتى ما يظهر للأعضاء فقط. "
                            "لا يحفظ البرنامج كلمات المرور: يحفظ جلسة الدخول أو المفتاح فقط، على جهازك.", "muted", True))

            # F95zone
            f5.addRow(label("F95zone", "h3"))
            fr = QtWidgets.QHBoxLayout()
            self.f95_status = label("", "muted")
            fr.addWidget(self.f95_status)
            fr.addSpacing(12)
            self.f95_btn = button("", None, self.account_f95_toggle)
            fr.addWidget(self.f95_btn)
            fr.addStretch(1)
            f5.addRow(fr)

            # itch.io
            f5.addRow(label("itch.io", "h3"))
            ir = QtWidgets.QHBoxLayout()
            self.itch_e = QtWidgets.QLineEdit(cfg.get("itch_key", ""))
            self.itch_e.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
            self.itch_e.setPlaceholderText("مفتاح API من إعدادات حسابك في itch.io")
            self.itch_e.editingFinished.connect(self.account_itch_save)
            self.itch_e.setMinimumWidth(340)
            ir.addWidget(self.itch_e, 1)
            ir.addWidget(button("🔗 احصل على مفتاح", "link", lambda: self.open_url(ITCH_KEYS_URL)))
            f5.addRow("المفتاح:", ir)
            ir2 = QtWidgets.QHBoxLayout()
            self.itch_status = label("", "muted")
            ir2.addWidget(self.itch_status)
            ir2.addSpacing(12)
            ir2.addWidget(button("تحقق", None, self.account_itch_save))
            ir2.addStretch(1)
            f5.addRow(ir2)

            # SteamGridDB
            f5.addRow(label("SteamGridDB (أغلفة الألعاب)", "h3"))
            f5.addRow(label("مع مفتاحه المجاني يجلب البرنامج أغلفة لكل الألعاب وليس ألعاب Steam فقط، "
                            "وتقدر تختار الغلاف أو الأيقونة من قائمة ⋯ على أي لعبة.", "muted", True))
            sr = QtWidgets.QHBoxLayout()
            self.sgdb_e = QtWidgets.QLineEdit(cfg.get("sgdb_key", ""))
            self.sgdb_e.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
            self.sgdb_e.setPlaceholderText("مفتاح SteamGridDB")
            self.sgdb_e.setMinimumWidth(340)
            self.sgdb_e.textChanged.connect(lambda t: (cfg.__setitem__("sgdb_key", t.strip()), save_cfg(cfg)))
            sr.addWidget(self.sgdb_e, 1)
            sr.addWidget(button("🔗 احصل على مفتاح", "link", lambda: self.open_url(SGDB_KEY_URL)))
            f5.addRow("المفتاح:", sr)
            rr2 = QtWidgets.QHBoxLayout()
            rr2.addWidget(button("🔄 تحديث أغلفة كل الألعاب الآن", None, self.refetch_all_covers))
            rr2.addStretch(1)
            f5.addRow(rr2)
            v.addWidget(c5)
            self.accounts_refresh()

            c3 = card()
            f3 = QtWidgets.QVBoxLayout(c3)
            f3.setContentsMargins(20, 16, 20, 16)
            f3.addWidget(label("الذاكرة والبيانات", "h2"))
            f3.addWidget(label("ذاكرة الترجمة تحفظ كل جملة تُرجمت لتُعاد استخدامها دون ترجمتها مرة أخرى.", "muted", True))
            r3 = QtWidgets.QHBoxLayout()
            r3.addWidget(button("📂 فتح مجلد بيانات البرنامج", None, lambda: self.open_folder(CACHE_DIR)))
            r3.addWidget(button("📤 إنشاء تقرير مشكلة", None, lambda: self.report_ui(None),
                                "ملف واحد فيه السجلات ومعلومات الجهاز، بدون مفاتيحك السرية"))
            r3.addStretch(1)
            f3.addLayout(r3)
            v.addWidget(c3)
            v.addStretch(1)

            for w in (self.key, self.base_e, self.region_e):
                w.textChanged.connect(self.save_settings)
            self.model_cb.currentTextChanged.connect(self.save_settings)
            self.local_cb.currentIndexChanged.connect(lambda *_: (self.save_settings(), self.check_local(True)))
            self.prov.currentIndexChanged.connect(self.on_prov_changed)
            self.src_lang.currentIndexChanged.connect(self.save_settings)
            self.wrap.valueChanged.connect(self.save_settings)
            self.strip.toggled.connect(self.save_settings)
            return self.build_settings_shell([c1, c2, locals().get("c4"), c5, c3])

        def build_settings_shell(self, cards):
            """الإعدادات بأسلوب GameHub: قائمة أقسام جانبية بزر «رجوع»، وكل قسم صفحة بعنوان كبير وبطاقات."""
            c1, c2, c4, c5, c3 = cards
            for c in cards:
                if c is not None:
                    c.setObjectName("setCard")

            def srow(icon, title, desc, control):
                f = QtWidgets.QFrame()
                hl = QtWidgets.QHBoxLayout(f)
                hl.setContentsMargins(22, 16, 22, 16)
                hl.setSpacing(16)
                ic = QtWidgets.QLabel()
                ic.setPixmap(make_icon(icon, "#C9CDD6", 24).pixmap(24, 24))
                ic.setFixedWidth(28)
                hl.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
                tv = QtWidgets.QVBoxLayout()
                tv.setSpacing(3)
                tv.addWidget(label(title, "setTitle"))
                if desc:
                    d = label(desc, "setDesc", True)
                    tv.addWidget(d)
                hl.addLayout(tv, 1)
                if control is not None:
                    hl.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
                return f

            def rows_card(rows):
                c = QtWidgets.QFrame()
                c.setObjectName("setCard")
                cv = QtWidgets.QVBoxLayout(c)
                cv.setContentsMargins(0, 8, 0, 8)
                cv.setSpacing(0)
                for r in rows:
                    cv.addWidget(r)
                return c

            # قسم «عام»: صفوف بأيقونة وعنوان ووصف والزر في الطرف
            theme_b = button("تبديل", "pillBtn", self.toggle_theme)
            hero_cb = QtWidgets.QCheckBox()
            hero_cb.setChecked(bool(cfg.get("lib_hero", False)))
            hero_cb.toggled.connect(lambda on: (cfg.__setitem__("lib_hero", bool(on)), save_cfg(cfg), self.refresh_library()))
            rep_tok = QtWidgets.QLineEdit(cfg.get("gh_report_token") or "")
            rep_tok.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
            rep_tok.setPlaceholderText("مفتاح GitHub (github_pat_…)")
            rep_tok.setMinimumWidth(240)
            rep_tok.editingFinished.connect(
                lambda: (cfg.__setitem__("gh_report_token", rep_tok.text().strip()), save_cfg(cfg),
                         self.statusBar().showMessage("✔ حُفظ مفتاح رفع التقارير", 5000)))
            sync_cb = QtWidgets.QCheckBox()
            sync_cb.setChecked(cfg.get("tr_sync", True) is not False)
            sync_cb.toggled.connect(lambda on: (cfg.__setitem__("tr_sync", bool(on)), save_cfg(cfg)))
            rear_cb = QtWidgets.QCheckBox()
            rear_cb.setChecked(cfg.get("auto_rearabize", True) is not False)
            rear_cb.toggled.connect(lambda on: (cfg.__setitem__("auto_rearabize", bool(on)), save_cfg(cfg)))
            auto_cb = QtWidgets.QCheckBox()
            auto_cb.setChecked(cfg.get("auto_update", True) is not False)
            auto_cb.toggled.connect(lambda on: (cfg.__setitem__("auto_update", bool(on)), save_cfg(cfg)))
            gen = rows_card([
                srow("theme", "المظهر", "التبديل بين الوضع الداكن والفاتح", theme_b),
                srow("library", "لافتة «تابع اللعب»", "عرض آخر لعبة لعبتها بصورة كبيرة أعلى المكتبة", hero_cb),
                srow("file", "مجلد بيانات البرنامج", "ذاكرة الترجمة والأغلفة والسجلات محفوظة هنا على جهازك",
                     button("فتح المجلد", "pillBtn", lambda: self.open_folder(CACHE_DIR))),
                srow("chart", "تقرير مشكلة", "ملف واحد فيه السجلات ومعلومات الجهاز، بدون مفاتيحك السرية",
                     button("إنشاء", "pillBtn", lambda: self.report_ui(None))),
                srow("refresh", "مزامنة التعريبات بين أجهزتك",
                     "بنفس مفتاح GitHub: بعد كل تعريب تُرفع ترجمات اللعبة، وقبل التعريب على جهاز آخر تُجلب فلا تُترجم من جديد",
                     sync_cb),
                srow("refresh", "إعادة التعريب بعد تحديث اللعبة",
                     "إذا حدّث Steam أو itch لعبة معرّبة، يعيد تعريبها تلقائياً من الترجمات المحفوظة (الجديد فقط يُترجم)",
                     rear_cb),
                srow("globe", "رفع التقارير إلى GitHub",
                     "ضع مفتاحاً يكتب على مستودع التقارير الخاص (%s) فقط، فيرتفع كل تقرير تلقائياً بدل إرفاقه يدوياً"
                     % REPORT_REPO, rep_tok),
                srow("check", "الإصدار", "معرّب الألعاب %s" % VERSION,
                     button("فحص التحديث", "pillBtn", self.check_update_now)),
                srow("refresh", "التحديث التلقائي", "يفحص GitHub عند الفتح وكل نصف ساعة، ويُظهر «تحديث جاهز» إن وجد إصداراً أحدث",
                     auto_cb),
            ])
            sections = [("general", "عام", "settings", [gen]),
                        ("translate", "الترجمة", "translate", [c1]),
                        ("display", "عرض النص", "book", [c2]),
                        ("accounts", "الحسابات", "globe", [c5])]
            if c4 is not None:
                sections.append(("windows", "ألعاب ويندوز", "file", [c4]))
            if c3 is not None:
                c3.hide()  # محتواه صار في «عام»

            page = QtWidgets.QWidget()
            hl = QtWidgets.QHBoxLayout(page)
            hl.setContentsMargins(12, 14, 26, 14)
            hl.setSpacing(26)
            nav = QtWidgets.QFrame()
            nav.setObjectName("setNav")
            nav.setFixedWidth(210)
            nv = QtWidgets.QVBoxLayout(nav)
            nv.setContentsMargins(12, 22, 12, 16)
            nv.setSpacing(6)
            back = QtWidgets.QToolButton()
            back.setObjectName("setNavBtn")
            back.setText("  رجوع")
            back.setIcon(make_icon("back", "#C9CDD6", 20))
            back.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            back.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
            back.setCursor(Qt.CursorShape.PointingHandCursor)
            back.clicked.connect(lambda *_: self.go_back())
            nv.addWidget(back)
            nv.addSpacing(18)
            stack = QtWidgets.QStackedWidget()
            grp = QtWidgets.QButtonGroup(nav)
            self.set_secs = {}
            for i, (key, title, icon, cards_) in enumerate(sections):
                b = QtWidgets.QToolButton()
                b.setObjectName("setNavBtn")
                b.setText("  " + title)
                b.setIcon(make_icon(icon, "#C9CDD6", 20))
                b.setIconSize(QtCore.QSize(20, 20))
                b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
                b.setCheckable(True)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                grp.addButton(b)
                nv.addWidget(b)
                sc = QtWidgets.QScrollArea()
                sc.setWidgetResizable(True)
                sc.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
                sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                body = QtWidgets.QWidget()
                body.setObjectName("scrollBody")
                bv = QtWidgets.QVBoxLayout(body)
                bv.setContentsMargins(10, 26, 10, 26)
                bv.setSpacing(18)
                bv.addWidget(label(title, "setH1"))
                for c in cards_:
                    bv.addWidget(c)
                bv.addStretch(1)
                sc.setWidget(body)
                stack.addWidget(sc)

                def _show(_=False, i=i, b=b, key=key):
                    b.setChecked(True)
                    stack.setCurrentIndex(i)
                    cfg["settings_sec"] = key
                b.clicked.connect(_show)
                self.set_secs[key] = _show
            nv.addStretch(1)
            hl.addWidget(nav)
            hl.addWidget(stack, 1)
            (self.set_secs.get(cfg.get("settings_sec")) or self.set_secs["general"])()
            return page

        def show_settings(self, key):
            self.go(3)
            f = getattr(self, "set_secs", {}).get(key)
            if f:
                f()

        def update_runner_status(self):
            found = detect_runners()
            names = dict(WIN_RUNNERS)
            parts = [("✔ " if k in found else "✘ ") + names[k].split(" (")[0]
                     for k in (["gamehub"] if sys.platform == "darwin" else []) + ["crossover"] + ([] if WINE_HIDDEN else ["wine"])]
            k, _ = pick_runner(cfg.get("win_runner", ""), cfg.get("win_runner_app"))
            self.runner_found.setText("   ".join(parts) + ("   ←  المختار: " + names[k].split(" (")[0] if k else
                                                           "   ←  لم تختر بعد؛ سيسألك البرنامج عند أول تشغيل"))

        def pick_runner_app(self):
            start = "/Applications" if sys.platform == "darwin" else os.path.expanduser("~")
            f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "اختر التطبيق الذي يشغّل ألعاب ويندوز", start,
                                                         "تطبيقات (*.app);;كل الملفات (*)")
            if f:
                cfg.update(win_runner_app=f, win_runner="custom")
                save_cfg(cfg)
                self.runner_app_lbl.setText(os.path.basename(f))
                self.runner.setCurrentIndex(max(0, self.runner.findData("custom")))
                self.update_runner_status()

        def cur_prov(self):
            d = self.prov.currentData()
            if isinstance(d, str) and d in PROVIDER_SPECS:
                return d
            p = cfg.get("provider", "google")
            return p if isinstance(p, str) and p in PROVIDER_SPECS else "google"

        def open_url(self, u):
            if u:
                QtGui.QDesktopServices.openUrl(QtCore.QUrl(u))

        def load_provider_fields(self):
            """يعرض الحقول المناسبة للخدمة المختارة ويملؤها بقيمها المحفوظة."""
            self._loading = True
            p = self.cur_prov()
            sp = provider_spec(p)
            kind = sp["kind"]
            self.key.setText((cfg.get("keys") or {}).get(p, cfg.get("api_key", "") if cfg.get("provider") == p else ""))
            self.key.setPlaceholderText("الصق المفتاح هنا" + (" (اختياري)" if not sp["key"] else ""))
            self.model_cb.clear()
            m = (cfg.get("models") or {}).get(p) or sp.get("model", "")
            if m:
                self.model_cb.addItem(m)
            self.model_cb.setEditText(m)
            self.model_cb.lineEdit().setPlaceholderText("فارغ = يختار البرنامج نموذجاً مناسباً تلقائياً")
            self.base_e.setText((cfg.get("bases") or {}).get(p) or sp.get("base", ""))
            llm = kind in ("anthropic", "oai") and p != "ollama"
            vis = {self.key: sp["key"] or p == "custom", self.region_e: bool(sp.get("region")),
                   self.model_w: llm, self.base_e: p in ("custom", "lmstudio"), self.local_w: p == "ollama"}
            for w, on in vis.items():
                try:
                    self.f1.setRowVisible(w, on)
                except Exception:  # Qt أقدم من 6.4
                    w.setVisible(on)
            self.prov_desc.setText(sp.get("desc", ""))
            self.get_key_btn.setText("🔗 احصل على مفتاح" if sp["key"] else ("🔗 الموقع" if sp.get("url") else ""))
            self.get_key_btn.setVisible(bool(sp.get("url")))
            self._loading = False
            self.save_settings()

        def on_prov_changed(self, *_):
            if self.prov.currentData() is None:  # عنوان مجموعة
                self.prov.setCurrentIndex(self.prov.currentIndex() + 1)
                return
            self.load_provider_fields()
            self.test_lbl.setText("")
            if self.cur_prov() == "ollama":
                self.check_local(True)

        def save_settings(self, *_):
            if getattr(self, "_loading", False):
                return
            p = self.cur_prov()
            model = self.local_cb.currentData() if p == "ollama" else self.model_cb.currentText().strip()
            cfg.setdefault("keys", {})[p] = self.key.text().strip()
            cfg.setdefault("models", {})[p] = model
            cfg.setdefault("bases", {})[p] = self.base_e.text().strip()
            cfg.update(provider=p, api_key=self.key.text().strip(), model=model,
                       base_url=self.base_e.text().strip() if p in ("custom", "lmstudio") else "",
                       region=self.region_e.text().strip(), source_lang=self.src_lang.currentData(),
                       wrap=self.wrap.value() if hasattr(self, "wrap") else cfg.get("wrap", 0),
                       strip=self.strip.isChecked() if hasattr(self, "strip") else cfg.get("strip", False))
            save_cfg(cfg)
            self.update_prov_label()

        def update_prov_label(self):
            p = cfg.get("provider", "google")
            m = cfg.get("model")
            extra = ("  •  %s" % m) if isinstance(m, str) and m and provider_spec(p)["kind"] in ("anthropic", "oai") else ""
            self.prov_lbl.setText("الترجمة: " + provider_spec(p)["name"] + extra + "  ")

        def fetch_models(self):
            p, key, base = self.cur_prov(), self.key.text().strip(), self.base_e.text().strip()
            self.fetch_btn.setEnabled(False)
            self.test_lbl.setText("⏳ جاري جلب النماذج...")

            def job():
                try:
                    ids = sorted(list_models(p, key, base))
                    err = None
                except Exception as e:  # noqa
                    ids, err = [], str(e)

                def done():
                    self.fetch_btn.setEnabled(True)
                    if err or not ids:
                        self.test_lbl.setText("✘ تعذر جلب النماذج: " + (err or "لا توجد نماذج")[:120])
                        return
                    cur = self.model_cb.currentText()
                    self.model_cb.blockSignals(True)
                    self.model_cb.clear()
                    self.model_cb.addItems(ids)
                    self.model_cb.setEditText(cur if cur in ids else pick_model(ids))
                    self.model_cb.blockSignals(False)
                    self.save_settings()
                    self.test_lbl.setText("✔ %d نموذج متاح. اختيار تلقائي: %s" % (len(ids), self.model_cb.currentText()))
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        # ---------- النماذج المحلية ----------
        def check_local(self, ask=False):
            model = self.local_cb.currentData()

            def job():
                st = local_status(model)

                def done():
                    txt = {"ready": "✔ جاهز — النموذج مثبت ويعمل على جهازك.",
                           "no_model": "Ollama يعمل، والنموذج غير محمّل بعد.",
                           "installed": "Ollama مثبت لكنه غير مشغّل (سيُشغَّل تلقائياً).",
                           "missing": "غير مثبت. اضغط «تثبيت وتجهيز» وسيتولى البرنامج كل شيء."}[st]
                    self.local_lbl.setText(txt)
                    self.local_btn.setText("✔ جاهز" if st == "ready" else "⬇️ تثبيت وتجهيز")
                    self.local_btn.setEnabled(st != "ready")
                    if ask and st != "ready" and self.cur_prov() == "ollama":
                        size = dict((n, sz) for n, _, sz, _ in OLLAMA_CATALOG).get(model, 0)
                        what = ("Ollama (حوالي 100–300 ميغابايت) و" if st == "missing" else "") + \
                               "النموذج %s (حوالي %.1f غيغابايت)" % (model, size)
                        r = QtWidgets.QMessageBox.question(
                            self, "تثبيت نموذج محلي",
                            "سيحمّل البرنامج %s ويجهّزه تلقائياً.\n"
                            "بعدها تعمل الترجمة مجاناً على جهازك وبدون إنترنت.\n\nالمتابعة الآن؟" % what)
                        if r == QtWidgets.QMessageBox.StandardButton.Yes:
                            self.install_local()
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        def install_local(self):
            model = self.local_cb.currentData()
            self.local_btn.setEnabled(False)
            self.local_pb.show()
            self.local_pb.setRange(0, 0)
            last = [-1]

            def prog(d, n):
                pct = int(d * 100 / n) if n else 0
                if pct != last[0]:
                    last[0] = pct
                    self.bridge.ui.emit(lambda: (self.local_pb.setRange(0, 100), self.local_pb.setValue(pct),
                                                 self.local_lbl.setText("⬇️ جاري التحميل... %d%%" % pct)))

            def log(m):
                self.bridge.ui.emit(lambda: self.local_lbl.setText(m))

            def job():
                try:
                    ensure_local_model(model, prog, log, self.stop)
                    ok, msg = True, "✔ جاهز! الترجمة الآن تعمل على جهازك مجاناً وبدون إنترنت."
                except Exception as e:  # noqa
                    ok, msg = False, "✘ تعذر التثبيت: %s" % e

                def done():
                    self.local_pb.hide()
                    self.local_lbl.setText(msg)
                    self.local_btn.setText("✔ جاهز" if ok else "⬇️ إعادة المحاولة")
                    self.local_btn.setEnabled(not ok)
                    if ok:
                        self.statusBar().showMessage("✔ النموذج المحلي %s جاهز" % model, 8000)
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        def test_conn(self):
            self.test_lbl.setText("⏳ جاري الاختبار...")

            def job():
                try:
                    res, errs = make_translator(cfg).translate(["Start the game"])
                    msg = ("✔ يعمل: " + res["Start the game"]) if res else ("✘ " + friendly_error(errs[0][1] if errs else "فشل"))
                    if res and time.time() < _GOOGLE_BLOCK["until"] and cfg.get("provider") == "google":
                        msg = "✔ يعمل (عبر Microsoft مؤقتاً، لأن Google أوقف الطلبات لكثرتها): " + res["Start the game"]
                except Exception as e:  # noqa
                    msg = "✘ " + friendly_error(e)
                self.bridge.ui.emit(lambda: self.test_lbl.setText(msg[:160]))
            threading.Thread(target=job, daemon=True).start()

        # ================= التنقل والسمات =================
        def go(self, i):
            if self.pages.currentIndex() == 1 and i != 1 and self.dirty:
                self.ask_save()
            if i == 0 and time.time() - getattr(self, "_last_track", 0) > 30:
                self._last_track = time.time()
                self.track_moved_games()
                self.gamehub_auto_sync()
            if i != 4 and getattr(self, "game_stage", None) is not None:
                try:
                    self.game_stage.stop_video()
                except RuntimeError:
                    pass
            changed = self.pages.currentIndex() != i
            self.pages.setCurrentIndex(i)
            if changed:
                self.fade_in(self.pages.currentWidget())
            self._nav_sync = True
            try:
                self.navs[self.nav_page.index(i) if i in self.nav_page else 0].setChecked(True)
            finally:
                self._nav_sync = False
            if i == 5:
                self.ops_refresh()
            if i == 0:
                self.refresh_library()

        def fade_in(self, w, ms=220):
            """انتقال الصفحات مثل GameHub: ظهور تدريجي سريع."""
            if w is None:
                return
            try:
                fx = QtWidgets.QGraphicsOpacityEffect(w)
                fx.setOpacity(0.0)
                w.setGraphicsEffect(fx)
                an = QtCore.QPropertyAnimation(fx, b"opacity", w)
                an.setDuration(ms)
                an.setStartValue(0.0)
                an.setEndValue(1.0)
                an.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)

                def done(w=w):
                    try:
                        w.setGraphicsEffect(None)  # نزيل التأثير بعد الحركة: لا يبطئ الفيديو والتمرير
                    except RuntimeError:
                        pass
                an.finished.connect(done)
                an.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
            except RuntimeError:
                pass

        def on_page_changed(self, i):
            prev = getattr(self, "_cur_page", 0)
            if prev != i:
                if i in (4, 3):  # صفحة لعبة أو الإعدادات: نتذكر من أين جئنا
                    if not self.page_hist or self.page_hist[-1] != prev:
                        self.page_hist.append(prev)
                    self.page_hist = self.page_hist[-10:]
                elif i in self.nav_page and i != 4:
                    self.page_hist = []
            self._cur_page = i
            back = i == 4
            b = self.logo_btn
            b.setProperty("back", "true" if back else "false")
            if back:
                b.setText("")
                b.setIcon(make_icon("back", colors.get("text", "#E8EAF0"), 22))
                b.setToolTip("رجوع")
            else:
                b.setIcon(QtGui.QIcon())
                b.setText("ع")
                b.setToolTip("معرّب الألعاب — المكتبة")
            repolish(b)
            # الإعدادات لها قائمتها الجانبية الخاصة بزر «رجوع» (مثل GameHub)
            self.side_wrap.setVisible(i != 3)

        def open_spot(self):
            if getattr(self, "spot", None) is None:
                self.spot = SearchOverlay(self)
            if self.spot.isVisible():
                self.spot.close_()
            else:
                self.spot.open()

        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            sp = getattr(self, "spot", None)
            if sp is not None and sp.isVisible():
                sp.setGeometry(self.centralWidget().rect())

        def go_back(self):
            target = self.page_hist.pop() if self.page_hist else 0
            if target in (3, 4):
                target = 0
            self.go(target)

        def logo_clicked(self):
            if self.pages.currentIndex() == 4:
                self.go_back()
            else:
                self.go(0)

        def toggle_theme(self):
            nonlocal colors
            cfg["theme"] = "light" if cfg.get("theme") == "dark" else "dark"
            save_cfg(cfg)
            colors, sh = qss(cfg["theme"])
            app.setStyleSheet(sh)
            self.model.refresh()

        def focus_search(self):
            self.go(1)
            self.search.setFocus()
            self.search.selectAll()

        def toggle_log(self):
            vis = not self.logw.isVisible()
            self.logw.setVisible(vis)
            self.log_toggle.setText("إخفاء التفاصيل ▴" if vis else "عرض التفاصيل ▾")

        # ================= السحب والإفلات =================
        def dragEnterEvent(self, e):
            if e.mimeData().hasUrls():
                e.acceptProposedAction()
                self.drop.setProperty("hover", "true")
                repolish(self.drop)

        def dragLeaveEvent(self, e):
            self.drop.setProperty("hover", "false")
            repolish(self.drop)

        def dropEvent(self, e):
            self.drop.setProperty("hover", "false")
            repolish(self.drop)
            urls = e.mimeData().urls()
            if urls:
                p = urls[0].toLocalFile()
                gp = getattr(self, "game_path", None)
                if self.pages.currentIndex() == 4 and gp and (
                        (os.path.isfile(p) and p.lower().endswith(PATCH_EXTS)) or
                        (os.path.isdir(p) and os.path.abspath(p) != os.path.abspath(gp))):
                    self.install_patch_ui(gp, p)  # ملف مضغوط أو مجلد مفكوك على صفحة لعبة = باتش لها
                    return
                if os.path.isfile(p):
                    p = os.path.dirname(p)
                self.go(0)
                self.start_job(p)

        # ================= تشغيل التعريب =================
        def pick_folder(self):
            d = QtWidgets.QFileDialog.getExistingDirectory(self, "اختر مجلد اللعبة")
            if d:
                self.start_job(d)

        def pick_file(self):
            f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "اختر ملف تشغيل اللعبة", "",
                                                         "ملفات الألعاب (*.exe *.app *.x86_64 *.sh);;كل الملفات (*)")
            if f:
                self.start_job(f if f.endswith(".app") else os.path.dirname(f))

        def need_key(self):
            p = cfg.get("provider", "google")
            sp = provider_spec(p)
            if (sp["key"] and not cfg.get("api_key", "").strip()) or (p == "custom" and not cfg.get("base_url")):
                QtWidgets.QMessageBox.warning(self, "إعداد مطلوب",
                                              "أدخل مفتاح %s في الإعدادات، أو اختر خدمة مجانية مثل Google أو Microsoft." % sp["name"])
                self.show_settings("translate")
                return True
            return False

        def callbacks(self):
            b = self.bridge
            return Callbacks(log=b.log.emit, status=b.status.emit, progress=b.progress.emit, stage=b.stage.emit,
                             stop=self.stop)

        def set_busy(self, busy):
            self.busy = busy
            for w in (self.save_btn,):  # الإضافة تبقى متاحة: تدخل قائمة الانتظار
                w.setEnabled(not busy)
            self.cancel_btn.setVisible(busy)
            QtCore.QTimer.singleShot(0, self.gp_job_refresh)  # أزرار صفحة اللعبة (تعريب / قائمة الانتظار)

        def game_closed_ok(self, p):
            """إن كانت اللعبة مفتوحة من البرنامج يعرض إغلاقها أولاً. يعيد True إن أمكن المتابعة."""
            key = next((k for k in self.running if os.path.abspath(k) == os.path.abspath(p)), None)
            if not key:
                return True
            proc = self.running[key][0]
            try:
                if proc.poll() is not None:
                    return True
            except Exception:  # noqa
                return True
            box = QtWidgets.QMessageBox(self)
            box.setWindowTitle("اللعبة مفتوحة")
            box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
            box.setText("اللعبة مفتوحة الآن.")
            box.setInformativeText("اللعبة تحفظ نصوصها في الذاكرة، فلن يظهر التغيير وقد يختلط عليها. "
                                   "احفظ تقدمك داخل اللعبة ثم اضغط «أغلق اللعبة وتابع».")
            close = box.addButton("أغلق اللعبة وتابع", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
            box.addButton("إلغاء", QtWidgets.QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() is not close:
                return False
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:  # noqa
                try:
                    proc.kill()
                except Exception:  # noqa
                    pass
            return True

        # ================= تحسين ترجمة لعبة بالذكاء الاصطناعي =================
        def ai_refine_ask(self, p):
            provs = ai_providers_ready(cfg)
            if not provs:
                box = QtWidgets.QMessageBox(self)
                box.setWindowTitle("تحسين الترجمة بالذكاء الاصطناعي")
                box.setIcon(QtWidgets.QMessageBox.Icon.Information)
                box.setText("يحتاج مفتاح خدمة ذكاء اصطناعي")
                box.setInformativeText("الذكاء الاصطناعي يترجم المشهد كاملاً: يعرف المتكلم ويطابق المذكر والمؤنث "
                                       "ويثبّت الأسماء، فتطلع الجمل طبيعية أكثر من Google.\n\n"
                                       "فيه خدمات بحصة مجانية يومية: Google Gemini وCerebras وGroq وGitHub Models. "
                                       "أضف مفتاح أي منها في الإعدادات (بدون تغيير خدمة الترجمة الأساسية) ثم ارجع هنا.")
                go = box.addButton("فتح الإعدادات", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
                box.addButton("لاحقاً", QtWidgets.QMessageBox.ButtonRole.RejectRole)
                box.exec()
                if box.clickedButton() is go:
                    self.show_settings("translate")
                return
            prov = provs[0]
            if len(provs) > 1:
                names = [provider_spec(x)["name"] for x in provs]
                pick, ok = QtWidgets.QInputDialog.getItem(self, "تحسين الترجمة", "الخدمة:", names, 0, False)
                if not ok:
                    return
                prov = provs[names.index(pick)]
            quiet = Callbacks(log=lambda m: None, status=lambda m: None)
            try:
                info, proj = load_project(p, quiet)
                srcs = [s for s in dict.fromkeys(proj.sources()) if proj.memory.get(s)]
            except Exception as e:  # noqa
                QtWidgets.QMessageBox.warning(self, "تعذر", friendly_error(str(e)))
                return
            if not srcs:
                QtWidgets.QMessageBox.information(self, "تحسين الترجمة", "عرّب اللعبة أولاً، ثم حسّن ترجمتها.")
                return
            r = QtWidgets.QMessageBox.question(
                self, "تحسين الترجمة بالذكاء الاصطناعي",
                "سيعيد %s ترجمة %d نص من «%s» مشهداً مشهداً بالترتيب، في الخلفية وأنت تستخدم البرنامج أو تلعب.\n\n"
                "• الترجمة الحالية تبقى شغالة، وتُستبدل بالأحسن أولاً بأول (تظهر بعد إعادة تشغيل اللعبة).\n"
                "• تقدر توقفه وتكمله لاحقاً من نفس المكان.\n• يستهلك من حصة الخدمة اليومية.\n\nأبدأ؟"
                % (provider_spec(prov)["name"], len(srcs), game_name(p)))
            if r != QtWidgets.QMessageBox.StandardButton.Yes:
                return
            drafts_save(p, drafts_load(p) | set(srcs))
            lib_set(p, refine_provider=prov)
            if p != self.refine_root:
                if p in self.refine_queue:
                    self.refine_queue.remove(p)
                self.refine_queue.insert(0, p)
            self.statusBar().showMessage("✨ بدأ تحسين ترجمة %s في الخلفية" % game_name(p), 8000)
            self._next_refine()

        # ================= تعريب/تحديث عدة ألعاب ورا بعض =================
        def batch_ui(self):
            if self.busy:
                QtWidgets.QMessageBox.information(self, "انتظر", "هناك عملية تعمل الآن.")
                return
            games = [g for g in lib_load() if g.get("path") and os.path.isdir(g["path"])]
            if not games:
                QtWidgets.QMessageBox.information(self, "تحديث الكل", "مكتبتك فارغة.")
                return
            d = QtWidgets.QDialog(self)
            d.setWindowTitle("تحديث / تعريب عدة ألعاب")
            d.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
            d.resize(520, 560)
            lay = QtWidgets.QVBoxLayout(d)
            info = QtWidgets.QLabel("اختر الألعاب، وسيمرّ عليها البرنامج واحدة واحدة: يطبّق آخر الإصلاحات على المعرّبة "
                                    "ويكمل تعريب غير المكتملة. ما تُرجم سابقاً لا يُعاد ترجمته، فتحديث لعبة معرّبة يأخذ ثواني.")
            info.setWordWrap(True)
            lay.addWidget(info)
            lst = QtWidgets.QListWidget()
            for g in games:
                tot, done = int(g.get("total") or 0), int(g.get("done") or 0)
                state = "معرّبة" if tot and done >= tot else ("%d%%" % (done * 100 // tot) if tot else "غير معرّبة")
                it = QtWidgets.QListWidgetItem("%s   —   %s" % (g.get("name") or game_name(g["path"]), state))
                it.setData(QtCore.Qt.ItemDataRole.UserRole, g["path"])
                # النقر على أي مكان في السطر يبدّل الاختيار (نديره بأنفسنا كي لا يتبدل مرتين)
                it.setFlags(it.flags() & ~QtCore.Qt.ItemFlag.ItemIsUserCheckable)
                # افتراضياً: الألعاب المعرّبة (90% فأكثر) فقط، فالتحديث سريع ولا يبدأ ترجمات طويلة
                it.setCheckState(QtCore.Qt.CheckState.Checked if tot and done * 10 >= tot * 9
                                 else QtCore.Qt.CheckState.Unchecked)
                lst.addItem(it)

            def toggle(it):
                it.setCheckState(QtCore.Qt.CheckState.Unchecked if it.checkState() == QtCore.Qt.CheckState.Checked
                                 else QtCore.Qt.CheckState.Checked)
            lst.itemClicked.connect(toggle)
            lay.addWidget(lst, 1)
            row = QtWidgets.QHBoxLayout()

            def set_all(state):
                for i in range(lst.count()):
                    lst.item(i).setCheckState(state)
            b1 = QtWidgets.QPushButton("تحديد الكل")
            b1.clicked.connect(lambda: set_all(QtCore.Qt.CheckState.Checked))
            b2 = QtWidgets.QPushButton("إلغاء التحديد")
            b2.clicked.connect(lambda: set_all(QtCore.Qt.CheckState.Unchecked))
            row.addWidget(b1)
            row.addWidget(b2)
            row.addStretch(1)
            go = QtWidgets.QPushButton("ابدأ")
            go.setObjectName("accentPill")
            go.clicked.connect(d.accept)
            cancel = QtWidgets.QPushButton("إلغاء")
            cancel.clicked.connect(d.reject)
            row.addWidget(cancel)
            row.addWidget(go)
            lay.addLayout(row)
            if d.exec() != QtWidgets.QDialog.DialogCode.Accepted:
                return
            picked = [lst.item(i).data(QtCore.Qt.ItemDataRole.UserRole) for i in range(lst.count())
                      if lst.item(i).checkState() == QtCore.Qt.CheckState.Checked]
            if not picked:
                return
            # الألعاب المفتوحة: نسأل مرة واحدة الآن بدل التوقف في المنتصف
            picked = [p for p in picked if self.game_closed_ok(p)]
            if not picked:
                return
            if self.need_key():
                return
            self.batch = list(picked)
            self.batch_total = len(picked)
            self.batch_results = []
            self.batch_next()

        def batch_next(self):
            if not getattr(self, "batch", None):
                self.batch_done()
                return
            if self.stop.is_set() and self.batch_results:
                self.batch = []
                self.batch_done()
                return
            folder = self.batch.pop(0)
            n = self.batch_total - len(self.batch)
            self.start_job(folder, batch_label="(%d من %d) " % (n, self.batch_total))

        def batch_done(self):
            res = getattr(self, "batch_results", None)
            self.batch = None
            self.batch_results = None
            QtCore.QTimer.singleShot(1500, self.resume_refines)
            if not res:
                return
            ok = [r for r in res if r[1]]
            bad = [r for r in res if not r[1]]
            QtWidgets.QApplication.alert(self)
            lines = ["✔ " + r[0] for r in ok] + ["⚠ %s — %s" % (r[0], r[2]) for r in bad]
            box = QtWidgets.QMessageBox(self)
            box.setWindowTitle("معرّب الألعاب")
            box.setIcon(QtWidgets.QMessageBox.Icon.Information if not bad else QtWidgets.QMessageBox.Icon.Warning)
            box.setText("<h3>انتهى: %d لعبة%s</h3>" % (len(ok), (" و%d بها مشكلة" % len(bad)) if bad else ""))
            box.setInformativeText("\n".join(lines[:40]))
            box.exec()

        def game_updates_bg(self, only=None):
            """يفحص في الخلفية الألعاب المعرّبة: إن تحدّثت ملفاتها يعيد تعريبها من الذاكرة (بلا ترجمة من الصفر)."""
            if getattr(self, "_gupd_busy", False):
                return
            self._gupd_busy = True
            running = set(self.running) | set(getattr(self, "ext_running", {}) or {})
            ents = [e for e in lib_load() if e.get("path") and (only is None or e.get("path") in only)
                    and (e.get("done") or e.get("updated")) and not e.get("restored")]

            def job():
                hits = []
                try:
                    for e in ents:
                        p = e["path"]
                        if p in running or not os.path.isdir(p):
                            continue
                        if not os.path.isfile(os.path.join(p, BACKUP_DIR, FP_NAME)):
                            try:  # ألعاب عُرّبت قبل هذه الميزة: نأخذ بصمتها الآن كنقطة بداية
                                update_fp_save(p)
                            except Exception:  # noqa
                                pass
                            continue
                        r = game_update_check(p)
                        if r and not r["fresh"]:
                            hits.append((p, r))
                finally:
                    self.bridge.ui.emit(lambda: self._game_updates_found(hits))
            threading.Thread(target=job, daemon=True).start()

        def new_versions_bg(self, force=False):
            if getattr(self, "_nver_busy", False):
                return
            now = time.time()
            ents = [e for e in lib_load() if e.get("page_url") and os.path.isdir(e.get("path") or "")
                    and ("f95zone.to" in e["page_url"] or ".itch.io/" in e["page_url"])
                    and (force or now - (e.get("ver_chk") or 0) > 20 * 3600)]
            if not ents:
                return
            self._nver_busy = True

            def job():
                res = []
                for e in ents[:40]:
                    try:
                        res.append((e["path"], check_new_version(e)))
                    except Exception:  # noqa
                        res.append((e["path"], None))
                    time.sleep(1.5)

                def done():
                    self._nver_busy = False
                    changed = False
                    for p, v in res:
                        if v and v == (lib_get(p) or {}).get("ver_dismiss"):
                            v = None
                        old = (lib_get(p) or {}).get("new_ver")
                        lib_set(p, ver_chk=time.time(), new_ver=v)
                        if v and v != old:
                            changed = True
                            self.statusBar().showMessage("⬆ نسخة جديدة من «%s»: v%s" % ((lib_get(p) or {}).get("name", game_name(p)), v), 10000)
                        elif old and not v:
                            changed = True
                    if len(res) == 1 and not res[0][1]:
                        e1 = lib_get(res[0][0]) or {}
                        self.statusBar().showMessage(
                            "✔ عندك آخر نسخة (v%s)" % installed_version(e1) if installed_version(e1)
                            else "⚠ ما عرفت رقم نسختك من اسم المجلد — ما أقدر أقارن", 8000)
                    if changed:
                        self.refresh_library()
                self.bridge.ui.emit(done)
            threading.Thread(target=job, daemon=True).start()

        def _game_updates_found(self, hits):
            self._gupd_busy = False
            for p, r in hits:
                if p in self.running or p == getattr(self, "job_root", None) or p in self.jq:
                    continue
                n = game_update_adopt(p, r["files"])
                lib_set(p, outdated=time.time())
                self.statusBar().showMessage("⟳ «%s» تحدّثت — أعيد تعريبها من الذاكرة (الجديد فقط يُترجم)…"
                                             % (lib_get(p) or {}).get("name", game_name(p)), 10000)
                if cfg.get("auto_rearabize", True) is not False:
                    self.start_job(p, batch_label="⟳ تحديث: ")
            if hits:
                self.refresh_library()

        def start_job(self, folder, batch_label="", from_queue=False):
            if self.busy:
                if getattr(self, "job_root", None) and os.path.abspath(self.job_root) == os.path.abspath(folder):
                    self.statusBar().showMessage("هذه اللعبة تُعرّب الآن.", 5000)
                    return
                if folder not in self.jq:
                    self.jq.append(folder)
                self.jq_paused.discard(folder)
                self.statusBar().showMessage("📋 أُضيفت %s إلى قائمة الانتظار (رقم %d)، وتبدأ بعد العملية الحالية."
                                             % (game_name(folder), self.jq.index(folder) + 1), 8000)
                self.ops_refresh()
                self.gp_job_refresh()
                return
            if folder in self.jq:
                self.jq.remove(folder)
            self.jq_paused.discard(folder)
            self.job_from_queue = from_queue
            if not batch_label:
                if not self.game_closed_ok(folder):
                    return
                if self.need_key():
                    return
            self.pause_refine()
            self.stop.clear()
            self.job_root, self.job_stage, self.job_prog, self.job_status = folder, 0, (0, 0), ""
            self.prog_card.show()
            self.job_title.setText("⏳ " + batch_label + game_name(folder))
            self.logw.clear()
            self.on_stage(0)
            self.pbar.setRange(0, 0)
            self.eta_lbl.setText("")
            self.set_busy(True)
            self.gp_job_refresh()
            cb = self.callbacks()
            snap = dict(cfg)

            def job():
                try:
                    try:
                        tr_local_carry(folder, self.bridge.log.emit)
                    except Exception:  # noqa
                        pass
                    try:
                        tr_sync_pull(folder, snap, self.bridge.log.emit)
                    except Exception:  # noqa
                        pass
                    res = arabize_game(folder, snap, cb)
                    if not self.stop.is_set():
                        threading.Thread(target=lambda: tr_sync_push(folder, snap, self.bridge.log.emit),
                                         daemon=True).start()
                    self.bridge.finished.emit(res)
                except Exception as e:  # noqa
                    import traceback
                    self.bridge.log.emit(traceback.format_exc())
                    self.bridge.failed.emit(str(e))
            threading.Thread(target=job, daemon=True).start()

        def cancel(self):
            self.stop.set()
            self.status_lbl.setText("⏹ جاري الإيقاف بعد الدفعة الحالية... (ما تُرجم يُحفظ)")

        def on_log(self, m):
            self.logw.appendPlainText(m)

        def gp_job_refresh(self):
            """يعرض تقدم التعريب الجاري داخل صفحة اللعبة نفسها إذا كانت هي المفتوحة."""
            g = getattr(self, "gp", None)
            if not g:
                return
            try:
                mine = self.busy and getattr(self, "job_root", None) and \
                    os.path.abspath(self.job_root) == os.path.abspath(g["root"])
                bt = g.get("btns", [])
                if bt:
                    tb = bt[0]  # زر التعريب: أثناء تعريب لعبة أخرى يضيف هذه لقائمة الانتظار بدل أن يتعطل
                    root = os.path.abspath(g["root"])
                    queued = [os.path.abspath(x) for x in self.jq]
                    if mine:
                        tb.setText("جاري التعريب…")
                        tb.setEnabled(False)
                    elif root in queued:
                        tb.setText("⌛ في قائمة الانتظار (رقم %d)" % (queued.index(root) + 1))
                        tb.setEnabled(False)
                    elif self.busy:
                        tb.setText("➕ أضف لقائمة الانتظار")
                        tb.setEnabled(os.path.exists(g["root"]))
                    else:
                        tb.setText("متابعة التعريب / تحديث")
                        tb.setEnabled(os.path.exists(g["root"]))
                    for bb in bt[1:]:
                        bb.setEnabled(not mine and os.path.exists(g["root"]))
                if not mine:
                    g["box"].hide()
                    return
                g["box"].show()
                i = getattr(self, "job_stage", 0)
                g["stage"].setText("⏳ %d / %d  %s" % (i + 1, len(STAGES), STAGES[min(i, len(STAGES) - 1)]))
                g["status"].setText(getattr(self, "job_status", "") or "")
                d, n = getattr(self, "job_prog", (0, 0))
                if n > 0:
                    g["bar"].setRange(0, n)
                    g["bar"].setValue(d)
                    g["big"].setText("{:,}/{:,}".format(d, n))
                    g["pct"].setText("(%d%%)" % (d * 100 // n))
                else:
                    g["bar"].setRange(0, 0)  # شريط متحرك حتى يُعرف العدد
                    g["big"].setText(STAGES[min(i, len(STAGES) - 1)] + "…")
                    g["pct"].setText("")
            except RuntimeError:  # الصفحة أُغلقت
                self.gp = None

        def on_status(self, m):
            self.status_lbl.setText(m)
            self.job_status = m
            self.gp_job_refresh()

        def on_stage(self, i):
            self.job_stage = i
            self.job_prog = (0, 0)
            self.gp_job_refresh()
            for k, lb in enumerate(self.stage_lbls):
                lb.setProperty("state", "done" if k < i else "active" if k == i else "")
                lb.setText(("✔  " if k < i else "%d  " % (k + 1)) + STAGES[k])
                repolish(lb)
            if i == 2:
                self.t0 = time.time()

        def on_progress(self, d, n):
            if n <= 0:
                return
            self.pbar.setRange(0, n)
            self.pbar.setValue(d)
            self.job_prog = (d, n)
            self.gp_job_refresh()
            if self.pages.currentIndex() == 0 and 0 < d < n and time.time() - self.t0 > 3:
                left = (time.time() - self.t0) / d * (n - d)
                self.eta_lbl.setText("%d / %d  •  متبقٍ تقريباً %s" % (d, n, self.fmt_time(left)))
            elif n > 1:
                self.eta_lbl.setText("%d / %d" % (d, n))

        @staticmethod
        def fmt_time(sec):
            if sec < 60:
                return "%d ثانية" % sec
            if sec < 3600:
                return "%d دقيقة" % (sec // 60 + 1)
            return "%d ساعة و %d دقيقة" % (sec // 3600, (sec % 3600) // 60)

        def on_finished(self, r):
            QtCore.QTimer.singleShot(300, self._gp_reload_after_job)
            if getattr(self, "batch_results", None) is not None:
                self.set_busy(False)
                _rt = r["info"]["root"]
                self.batch_results.append(((lib_get(_rt) or {}).get("name") or game_name(_rt), bool(r.get("ok")), r.get("title", "")))
                self.job_title.setText(("✔ " if r.get("ok") else "⚠ ") + game_name(r["info"]["root"]))
                self.refresh_library()
                QtCore.QTimer.singleShot(400, self.batch_next)
                return
            self.set_busy(False)
            self.ops_done.insert(0, (r["info"]["root"], "تعريب", ("✔ " if r.get("ok") else "⚠ ") + r.get("title", ""),
                                     time.time()))
            QtCore.QTimer.singleShot(1200, self.jq_next)
            if self.job_from_queue or (self.jq and not self.stop.is_set()):
                # عملية من قائمة الانتظار: لا نوقف القائمة بنافذة، نكتفي برسالة
                self.refresh_library()
                self.job_title.setText(("✔ " if r.get("ok") else "⚠ ") + game_name(r["info"]["root"]))
                self.status_lbl.setText(r["title"])
                self.statusBar().showMessage(("✔ " if r.get("ok") else "⚠ ") + game_name(r["info"]["root"]) + ": " +
                                             r["title"], 15000)
                QtCore.QTimer.singleShot(1500, self.resume_refines)
                self.ops_refresh()
                return
            if self.stop.is_set() and r.get("ok"):
                r["title"] = "■ أُوقف التعريب وحُفظ ما تُرجم"
                r["message"] = ("طُبّق على اللعبة ما تُرجم حتى الآن، والباقي يظهر بالإنجليزي.\n"
                                "للإكمال اضغط «متابعة التعريب / تحديث»، ويكمل من حيث توقف.\n\n") + r.get("message", "")
            QtCore.QTimer.singleShot(1500, self.resume_refines)
            self.pbar.setRange(0, 1)
            self.pbar.setValue(1)
            self.job_title.setText(("✔ " if r.get("ok") else "⚠ ") + game_name(r["info"]["root"]))
            self.status_lbl.setText(r["title"])
            self.eta_lbl.setText("")
            self.refresh_library()
            if r.get("proj") is not None:
                self.load_into_editor(r["info"], r["proj"])
            QtWidgets.QApplication.alert(self)
            box = QtWidgets.QMessageBox(self)
            box.setWindowTitle("معرّب الألعاب")
            box.setText("<h3>%s</h3>" % r["title"])
            box.setInformativeText(r["message"])
            box.setIcon(QtWidgets.QMessageBox.Icon.Information if r.get("ok") else QtWidgets.QMessageBox.Icon.Warning)
            rev = None
            if r.get("ok") and r.get("total"):
                rev = box.addButton("✏️ مراجعة الترجمات", QtWidgets.QMessageBox.ButtonRole.ActionRole)
            box.addButton("حسناً", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
            box.exec()
            if rev is not None and box.clickedButton() is rev:
                self.go(1)

        def _gp_reload_after_job(self):
            g = getattr(self, "gp", None)
            root = getattr(self, "job_root", None)
            self.job_root = None
            if g and root and getattr(self, "game_path", None) == g.get("root") and self.pages.currentIndex() == 4 and \
                    os.path.abspath(root) == os.path.abspath(g["root"]):
                try:
                    self.open_game(g["root"])
                except Exception:  # noqa
                    pass
            else:
                self.gp_job_refresh()

        def on_failed(self, msg):
            QtCore.QTimer.singleShot(300, self._gp_reload_after_job)
            if getattr(self, "batch_results", None) is not None:
                self.set_busy(False)
                self.batch_results.append((self.job_title.text().lstrip("⏳ "), False, msg[:120]))
                QtCore.QTimer.singleShot(400, self.batch_next)
                return
            self.set_busy(False)
            QtCore.QTimer.singleShot(1200, self.jq_next)
            self.pbar.setRange(0, 1)
            self.pbar.setValue(0)
            self.job_title.setText("✘ حدث خطأ")
            if self.job_from_queue or self.jq:
                self.status_lbl.setText(msg)
                self.statusBar().showMessage("✘ " + game_name(getattr(self, "job_root", "") or "") + ": " + msg[:150], 15000)
                self.ops_refresh()
                return
            self.status_lbl.setText(msg)
            self.logw.show()
            QtWidgets.QMessageBox.critical(self, "خطأ", "حدث خطأ:\n%s\n\nانسخ «التفاصيل» وأرسلها لي إن تكرر." % msg)

        def on_live(self, kind, text):
            if kind == "ok":
                self.live_n += 1
                self.live_lbl.setText("🟢 الترجمة المباشرة تعمل — عُرّب %d نص أثناء اللعب" % self.live_n)
            else:
                self.live_lbl.setText("🟠 الترجمة المباشرة: " + text[:80])

        # ================= المكتبة: إجراءات =================
        def open_folder(self, p):
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(p))

        def restore(self, p, anchor=None):
            """قائمة: إزالة (مع حفظ الترجمات) / استعادة التعريب المحفوظ / إزالة كاملة بلا تعريب تلقائي."""
            e = lib_get(p) or {}
            mpath = tr_memory_path(p)
            saved = len(tr_load(mpath)) if os.path.isfile(mpath) else 0
            arabized = bool(find_backups(p) or os.path.exists(os.path.join(p, BACKUP_DIR))) and not e.get("restored")
            m = QtWidgets.QMenu(self)
            a_keep = m.addAction("↩  إزالة التعريب — وأحتفظ بالترجمات")
            a_keep.setEnabled(arabized)
            a_back = m.addAction("🔁  استعادة التعريب المحفوظ" + ("  (%d ترجمة)" % saved if saved else ""))
            a_back.setEnabled(saved > 0)
            m.addSeparator()
            a_full = m.addAction("🗑  إزالة كاملة — وحذف الترجمات المحفوظة")
            a_full.setEnabled(arabized or saved > 0)
            try:
                pos = anchor.mapToGlobal(QtCore.QPoint(0, anchor.height() + 4)) if anchor is not None else QtGui.QCursor.pos()
            except RuntimeError:
                pos = QtGui.QCursor.pos()
            pick = m.exec(pos)
            if pick is None:
                return
            if pick is a_back:
                lib_set(p, restored=False)
                self.statusBar().showMessage("🔁 أستعيد التعريب من الترجمات المحفوظة (بدون ترجمة جديدة)…", 8000)
                self.start_job(p)
                return
            if pick is a_full:
                if QtWidgets.QMessageBox.question(
                        self, "إزالة كاملة",
                        "ترجع ملفات «%s» الأصلية، وتُحذف كل ترجماتها المحفوظة (%d) من هذا الجهاز.\n\n"
                        "لن يبدأ التعريب تلقائياً، وحين تعرّبها لاحقاً تُترجم من الصفر.\n\nمتابعة؟"
                        % (game_name(p), saved)) != QtWidgets.QMessageBox.StandardButton.Yes:
                    return

            class _B:  # توافق مع بقية الدالة
                def __init__(self, full):
                    self.full = full
            box = _B(pick is a_full)
            keep, full = (None, box) if box.full else (box, None)
            box.clickedButton = lambda: full if box.full else keep
            if self.busy:
                QtWidgets.QMessageBox.information(self, "انتظر", "هناك عملية تعمل الآن.")
                return
            if not self.game_closed_ok(p):
                return
            if p in self.refine_queue:
                self.refine_queue.remove(p)
            lib_set(p, restored=True)  # يمنع التحسين في الخلفية من الكتابة فوق الأصل
            if self.refine_root == p:
                self.refine_stop.set()
                self.statusBar().showMessage("جاري إيقاف تحسين الترجمة قبل الإزالة...", 5000)
                which = "full" if box.clickedButton() is full else "keep"
                QtCore.QTimer.singleShot(500, lambda: self._restore_after_refine(p, which, 0))
                return
            self._do_restore(p, box.clickedButton() is full)

        def _restore_after_refine(self, p, which, tries):
            if self.refine_root == p and tries < 120:
                QtCore.QTimer.singleShot(500, lambda: self._restore_after_refine(p, which, tries + 1))
                return
            self._do_restore(p, which == "full")

        def _do_restore(self, p, is_full):
            n = restore_original(p) if (find_backups(p) or os.path.exists(os.path.join(p, BACKUP_DIR))) else 0
            if is_full:
                forget_translations(p)
                # لا نجلب ترجمات أجهزتك الأخرى في التعريب القادم: أردتها من الصفر
                lib_set(p, done=0, total=0, restored=True, updated=None, tr_fresh=True)
                self.statusBar().showMessage("✔ أُزيل التعريب وحُذفت الترجمات المحفوظة (%d ملف أصلي)." % n, 10000)
                self.refresh_library()
                QtWidgets.QMessageBox.information(
                    self, "إزالة كاملة", "رجعت اللعبة لأصلها (%d ملف) وحُذفت ترجماتها.\n\n"
                    "اضغط «متابعة التعريب» متى أردت لتعريبها من الصفر." % n)
                return
            lib_set(p, done=0, restored=True)
            if RESTORE_DIRTY:
                e = lib_get(p) or {}
                how = ("في Steam: كليك يمين على اللعبة ← الخصائص ← الملفات المثبتة ← «التحقق من سلامة ملفات اللعبة»."
                       if e.get("source") == "Steam" or "steamapps" in p else
                       "أعد تنزيل اللعبة أو انسخ ملفاتها الأصلية من جديد.")
                QtWidgets.QMessageBox.warning(self, "الأصل غير سليم",
                                              "أُرجعت %d ملف، لكن %d منها ما زال فيه نص عربي، لأن نسخته الاحتياطية "
                                              "حُفظت بعد التعريب.\n\nلإرجاع الأصل الإنجليزي:\n%s\n\n"
                                              "بعدها يمكنك تعريبها من جديد بأمان." % (n, len(RESTORE_DIRTY), how))
            else:
                QtWidgets.QMessageBox.information(self, "تم", "تم استرجاع اللعبة الأصلية (%d ملف).\n"
                                                  "بقيت اللعبة في مكتبتك؛ اضغط «متابعة التعريب» لإعادة تعريبها متى شئت." % n)
            self.refresh_library()

        def open_flags(self, p):
            self.open_editor(p)
            if getattr(self, "info", None) and os.path.abspath(self.info["root"]) == os.path.abspath(p):
                if not self.flags:
                    QtWidgets.QMessageBox.information(
                        self, "الجمل المُبلّغ عنها",
                        "ما فيه جمل مُبلّغ عنها في هذه اللعبة.\n\nأثناء اللعب، اضغط F8 على أي جملة ترجمتها غلط "
                        "(Ren'Py وRPG Maker)، وتظهر هنا لتعدّلها.")
                self.filter_cb.setCurrentIndex(4)

        def open_editor(self, p):
            try:
                info, proj = load_project(p, self.callbacks())
            except Exception as e:  # noqa
                QtWidgets.QMessageBox.warning(self, "خطأ", str(e))
                return
            self.load_into_editor(info, proj)
            self.go(1)

        # ================= المحرر: منطق =================
        def load_into_editor(self, info, proj):
            self.info, self.proj = info, proj
            try:
                self.flags = set(collect_flags(info["root"], info, proj)) if info else set()
            except Exception:  # noqa
                self.flags = set()
            self.fmodel.flag_set = self.flags
            self.filter_cb.setItemText(4, "🚩 المُبلّغ عنها (F8)" + ("  •  %d" % len(self.flags) if self.flags else ""))
            self.model.load(proj.sources(), proj.memory)
            self.ed_title.setText("مراجعة: " + game_name(info["root"]) if info else "مراجعة الترجمة")
            self.empty_ed.setVisible(not proj.sources())
            self.dirty = False
            self.update_stats()

        def update_stats(self):
            total, done, bad = self.model.counts()
            shown = self.fmodel.rowCount()
            t = "%d نص  •  مترجم %d (%d%%)" % (total, done, (done * 100 // total) if total else 0)
            if bad:
                t += "  •  ⚠ %d بوسوم ناقصة" % bad
            if shown != total:
                t += "  •  يُعرض %d" % shown
            self.ed_stats.setText(t)

        def mark_dirty(self):
            self.dirty = True
            self.update_stats()

        def ask_save(self):
            r = QtWidgets.QMessageBox.question(self, "تعديلات غير محفوظة", "حفظ تعديلاتك على اللعبة الآن؟")
            if r == QtWidgets.QMessageBox.StandardButton.Yes:
                self.save_to_game()
            else:
                self.dirty = False

        def selected_sources(self):
            rows = {self.fmodel.mapToSource(i).row() for i in self.table.selectionModel().selectedRows()}
            return [self.model.rows[r] for r in sorted(rows)]

        def on_row(self, cur, prev):
            if not cur.isValid():
                return
            s = self.model.rows[self.fmodel.mapToSource(cur).row()]
            self.d_src.setPlainText(s)
            self.d_tr.setPlainText(self.proj.memory.get(s, ""))
            toks = self.model.tokens(s)
            self.tok_lbl.setText(("الوسوم المطلوبة: " + "  ".join(toks)) if toks else "")
            self._cur = s

        def detail_save(self):
            s = getattr(self, "_cur", None)
            if s is None:
                return
            v = self.d_tr.toPlainText()
            if v.strip():
                self.proj.memory[s] = v
            else:
                self.proj.memory.pop(s, None)
            if s in getattr(self, "flags", ()) and self.info:
                self.flags.discard(s)
                flags_save(self.info["root"], [x for x in flags_load(self.info["root"]) if x != s])
                self.filter_cb.setItemText(4, "🚩 المُبلّغ عنها (F8)" + ("  •  %d" % len(self.flags) if self.flags else ""))
            self.model.refresh()
            self.mark_dirty()
            r = self.table.currentIndex().row()
            if r + 1 < self.fmodel.rowCount():
                self.table.setCurrentIndex(self.fmodel.index(r + 1, 2))
            self.d_tr.setFocus()

        def detail_auto(self):
            s = getattr(self, "_cur", None)
            if s is None or self.need_key():
                return
            self.d_tr.setPlainText("⏳ ...")

            def job():
                res, errs = make_translator(cfg).translate([s])
                txt = res.get(s) or ("✘ " + (errs[0][1] if errs else "فشل"))
                self.bridge.ui.emit(lambda: self.d_tr.setPlainText(txt))
            threading.Thread(target=job, daemon=True).start()

        def run_translate(self, todo):
            if not todo:
                QtWidgets.QMessageBox.information(self, "ترجمة", "لا توجد نصوص للترجمة.")
                return
            if self.busy or self.need_key():
                return
            self.set_busy(True)
            self.stop.clear()
            self.prog_card.show()
            self.job_title.setText("🌐 ترجمة %d نص" % len(todo))
            self.on_stage(2)
            cb = self.callbacks()
            proj, snap = self.proj, dict(cfg)

            def job():
                try:
                    ok, bad = translate_project(proj, snap, cb, todo)
                    self.bridge.status.emit("✔ تُرجم %d نص%s — اضغط «حفظ على اللعبة» لتطبيقها" %
                                            (ok, ("، وفشل %d" % bad) if bad else ""))
                except Exception as e:  # noqa
                    self.bridge.status.emit("✘ " + str(e))
                self.bridge.ui.emit(self._after_translate)
            threading.Thread(target=job, daemon=True).start()

        def _after_translate(self):
            self.set_busy(False)
            self.pbar.setRange(0, 1)
            self.pbar.setValue(1)
            self.model.refresh()
            self.mark_dirty()
            self.statusBar().showMessage(self.status_lbl.text(), 8000)

        def translate_selected(self):
            self.run_translate(self.selected_sources())

        def translate_missing(self):
            self.run_translate(self.proj.missing())

        def clear_selected(self):
            for s in self.selected_sources():
                self.proj.memory.pop(s, None)
            self.model.refresh()
            self.mark_dirty()

        def find_replace(self):
            d = QtWidgets.QDialog(self)
            d.setWindowTitle("بحث واستبدال في الترجمات")
            f = QtWidgets.QFormLayout(d)
            a, b = QtWidgets.QLineEdit(), QtWidgets.QLineEdit()
            f.addRow("ابحث عن:", a)
            f.addRow("استبدل بـ:", b)
            only = QtWidgets.QCheckBox("في النصوص المعروضة حالياً فقط")
            only.setChecked(True)
            f.addRow(only)
            bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                            | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
            bb.accepted.connect(d.accept)
            bb.rejected.connect(d.reject)
            f.addRow(bb)
            if d.exec() != QtWidgets.QDialog.DialogCode.Accepted or not a.text():
                return
            if only.isChecked():
                srcs = [self.model.rows[self.fmodel.mapToSource(self.fmodel.index(r, 0)).row()]
                        for r in range(self.fmodel.rowCount())]
            else:
                srcs = self.model.rows
            n = 0
            for s in srcs:
                t = self.proj.memory.get(s)
                if t and a.text() in t:
                    self.proj.memory[s] = t.replace(a.text(), b.text())
                    n += 1
            self.model.refresh()
            if n:
                self.mark_dirty()
            QtWidgets.QMessageBox.information(self, "بحث واستبدال", "تم التعديل في %d نص." % n)

        def save_to_game(self):
            if not self.info or not self.proj.sources():
                QtWidgets.QMessageBox.information(self, "حفظ", "لا توجد لعبة مفتوحة للحفظ عليها.")
                return
            if self.busy:
                return
            try:
                if self.proj.files and self.proj.files[0].get("handler") is not None and not self.proj.in_place():
                    out = QtWidgets.QFileDialog.getExistingDirectory(self, "اختر مجلد الإخراج")
                    if not out:
                        return
                    mode = ENGINE_PRESETS.get(self.info.get("engine"), (None, None))[1] or "reshape_reverse"
                    n = self.proj.export(out, mode, cfg_wrap(cfg), bool(cfg.get("strip")), log=self.on_log)
                    QtWidgets.QMessageBox.information(self, "تم", "صُدِّر %d ملف إلى:\n%s" % (n, out))
                else:
                    save_project(self.info, self.proj, cfg, self.callbacks())
                    self.statusBar().showMessage("✔ حُفظت تعديلاتك على اللعبة", 6000)
                self.dirty = False
            except Exception as e:  # noqa
                QtWidgets.QMessageBox.warning(self, "خطأ", str(e))

        def export_csv(self):
            p, _ = QtWidgets.QFileDialog.getSaveFileName(self, "تصدير CSV", "translations.csv", "CSV (*.csv)")
            if p:
                self.proj.export_csv(p)
                self.statusBar().showMessage("✔ صُدِّرت النصوص", 5000)

        def import_csv(self):
            p, _ = QtWidgets.QFileDialog.getOpenFileName(self, "استيراد CSV", "", "CSV (*.csv)")
            if p:
                n = self.proj.import_csv(p)
                self.model.refresh()
                self.mark_dirty()
                QtWidgets.QMessageBox.information(self, "استيراد", "استُورد %d ترجمة." % n)

        def open_manual(self):
            ps, _ = QtWidgets.QFileDialog.getOpenFileNames(self, "اختر ملفات النصوص", "",
                                                           "ملفات النصوص (%s)" % " ".join("*" + e for e in sorted(SUPPORTED_EXT)))
            if not ps:
                return
            proj = Project()
            proj.add(ps, log=self.on_log)
            info = {"engine": "custom", "label": "ملفات يدوية", "root": os.path.dirname(ps[0]), "files": ps}
            self.load_into_editor(info, proj)
            self.go(1)

        def closeEvent(self, e):
            if self.dirty:
                r = QtWidgets.QMessageBox.question(self, "تعديلات غير محفوظة", "حفظ تعديلاتك على اللعبة قبل الخروج؟",
                                                   QtWidgets.QMessageBox.StandardButton.Yes
                                                   | QtWidgets.QMessageBox.StandardButton.No
                                                   | QtWidgets.QMessageBox.StandardButton.Cancel)
                if r == QtWidgets.QMessageBox.StandardButton.Cancel:
                    e.ignore()
                    return
                if r == QtWidgets.QMessageBox.StandardButton.Yes:
                    self.save_to_game()
            self.stop.set()
            try:
                self.live.stop()
                ollama_stop()
            except Exception:  # noqa
                pass
            e.accept()

    # ---------------------------------------------------------------
    # يد التحكم (ستيم دك / إكس بوكس / بلايستيشن على لينكس): التنقل بالأزرار بدل الفأرة
    # نقرأ /dev/input/js* مباشرة (بدون مكتبات)، ونحوّل الأزرار إلى تنقل مكاني بين عناصر الواجهة.
    # ---------------------------------------------------------------
    class PadReader(QtCore.QObject):
        """يد التحكم على كل المنصات بأسماء موحّدة (a b x y lb rb back start، والمحاور lx ly rx ry dx dy):
        1) SDL2 (ماك/ويندوز/لينكس) من حزمة pysdl2-dll — تُثبَّت تلقائياً أول مرة.
        2) احتياط بلا مكتبات: لينكس /dev/input/js* (ستيم دك)، ويندوز XInput."""
        button = Signal(str, bool)
        axis = Signal(str, float)
        JS_BTN = {0: "a", 1: "b", 2: "x", 3: "y", 4: "lb", 5: "rb", 6: "back", 7: "start"}
        JS_AX = {0: "lx", 1: "ly", 3: "rx", 4: "ry", 6: "dx", 7: "dy"}
        SDL_BTN = {0: "a", 1: "b", 2: "x", 3: "y", 4: "back", 6: "start", 9: "lb", 10: "rb"}
        SDL_DPAD = {11: ("dy", -1), 12: ("dy", 1), 13: ("dx", -1), 14: ("dx", 1)}
        SDL_AX = {0: "lx", 1: "ly", 2: "rx", 3: "ry"}

        def __init__(self):
            super().__init__()
            self.sdl = None
            self.ctrls = {}
            self.state = {}
            self.js_open = {}
            self.xi = None
            self.poll = QtCore.QTimer(self)
            self.poll.setInterval(16)
            self.poll.timeout.connect(self._poll)
            if not self._sdl_init():
                threading.Thread(target=self._sdl_install, daemon=True).start()
                self._fallback()

        # ---------- SDL2 ----------
        def _sdl_lib(self):
            import ctypes
            try:
                import sdl2dll  # noqa
                d = sdl2dll.get_dllpath()
                for n in os.listdir(d):
                    if re.match(r"(lib)?SDL2(-2\.0)?\.(dll|dylib|so)", n) or n.startswith("libSDL2-2.0.so"):
                        return ctypes.CDLL(os.path.join(d, n))
            except Exception:  # noqa
                pass
            import ctypes.util
            for n in ("SDL2", "SDL2-2.0"):
                p = ctypes.util.find_library(n)
                if p:
                    try:
                        return ctypes.CDLL(p)
                    except OSError:
                        pass
            for p in ("libSDL2-2.0.so.0", "/usr/lib/libSDL2-2.0.so.0", "/usr/lib/x86_64-linux-gnu/libSDL2-2.0.so.0"):
                try:
                    return ctypes.CDLL(p)
                except OSError:
                    pass
            return None

        def _sdl_init(self):
            import ctypes
            lib = self._sdl_lib()
            if lib is None:
                return False
            try:
                lib.SDL_SetHint(b"SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", b"1")
                if lib.SDL_Init(0x2000 | 0x200) != 0:  # GAMECONTROLLER | JOYSTICK
                    return False
                lib.SDL_GameControllerOpen.restype = ctypes.c_void_p
                lib.SDL_GameControllerGetAxis.restype = ctypes.c_int16
                lib.SDL_GameControllerGetAxis.argtypes = [ctypes.c_void_p, ctypes.c_int]
                lib.SDL_GameControllerGetButton.restype = ctypes.c_uint8
                lib.SDL_GameControllerGetButton.argtypes = [ctypes.c_void_p, ctypes.c_int]
                lib.SDL_GameControllerGetAttached.argtypes = [ctypes.c_void_p]
                lib.SDL_GameControllerClose.argtypes = [ctypes.c_void_p]
            except Exception:  # noqa
                return False
            self.sdl = lib
            self.n_scan = 0
            self.poll.start()
            return True

        def _sdl_install(self):
            """تثبيت مكتبة يد التحكم مرة واحدة في الخلفية، ثم تفعيلها دون إعادة تشغيل."""
            import subprocess
            try:
                r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                                    "pysdl2-dll"], capture_output=True, timeout=600)
                if r.returncode == 0:
                    QtCore.QTimer.singleShot(0, self._after_install)
            except Exception:  # noqa
                pass

        def _after_install(self):
            if self.sdl is None and self._sdl_init():
                self.xi = None  # SDL أشمل من الاحتياط

        def _sdl_poll(self):
            lib = self.sdl
            self.n_scan = (self.n_scan + 1) % 60
            if self.n_scan == 0 or not self.ctrls:  # يد جديدة أو انفصلت
                lib.SDL_GameControllerUpdate()
                for k, c in list(self.ctrls.items()):
                    if not lib.SDL_GameControllerGetAttached(c):
                        lib.SDL_GameControllerClose(c)
                        del self.ctrls[k]
                if not self.ctrls:
                    for i in range(lib.SDL_NumJoysticks()):
                        if lib.SDL_IsGameController(i):
                            c = lib.SDL_GameControllerOpen(i)
                            if c:
                                self.ctrls[i] = c
            lib.SDL_GameControllerUpdate()
            btn, ax = {}, {"dx": 0.0, "dy": 0.0}
            for c in self.ctrls.values():
                for i, nm in self.SDL_BTN.items():
                    btn[nm] = btn.get(nm) or bool(lib.SDL_GameControllerGetButton(c, i))
                for i, (nm, d) in self.SDL_DPAD.items():
                    if lib.SDL_GameControllerGetButton(c, i):
                        ax[nm] = float(d)
                for i, nm in self.SDL_AX.items():
                    v = lib.SDL_GameControllerGetAxis(c, i) / 32767.0
                    if abs(v) > abs(ax.get(nm, 0.0)):
                        ax[nm] = v
            self._emit(btn, ax)

        # ---------- الاحتياط ----------
        def _fallback(self):
            if sys.platform.startswith("linux"):
                threading.Thread(target=self._js_scan, daemon=True).start()
            elif os.name == "nt":
                import ctypes
                for n in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
                    try:
                        self.xi = getattr(ctypes.windll, n)
                        break
                    except OSError:
                        pass
                if self.xi is not None:
                    self.poll.start()

        def _xi_poll(self):
            import ctypes

            class GP(ctypes.Structure):
                _fields_ = [("wButtons", ctypes.c_ushort), ("bLT", ctypes.c_ubyte), ("bRT", ctypes.c_ubyte),
                            ("lx", ctypes.c_short), ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]

            class ST(ctypes.Structure):
                _fields_ = [("dwPacketNumber", ctypes.c_uint), ("gp", GP)]
            btn, ax = {}, {"dx": 0.0, "dy": 0.0}
            for i in range(4):
                st = ST()
                if self.xi.XInputGetState(i, ctypes.byref(st)) != 0:
                    continue
                b = st.gp.wButtons
                for bit, nm in ((0x1000, "a"), (0x2000, "b"), (0x4000, "x"), (0x8000, "y"), (0x100, "lb"),
                                (0x200, "rb"), (0x20, "back"), (0x10, "start")):
                    btn[nm] = btn.get(nm) or bool(b & bit)
                if b & 0x1:
                    ax["dy"] = -1.0
                if b & 0x2:
                    ax["dy"] = 1.0
                if b & 0x4:
                    ax["dx"] = -1.0
                if b & 0x8:
                    ax["dx"] = 1.0
                for nm, v, inv in (("lx", st.gp.lx, 1), ("ly", st.gp.ly, -1), ("rx", st.gp.rx, 1), ("ry", st.gp.ry, -1)):
                    v = inv * v / 32767.0
                    if abs(v) > abs(ax.get(nm, 0.0)):
                        ax[nm] = v
            self._emit(btn, ax)

        def _js_scan(self):
            import glob
            while self.sdl is None:
                for dev in glob.glob("/dev/input/js*"):
                    if dev not in self.js_open:
                        try:
                            fd = os.open(dev, os.O_RDONLY)
                        except OSError:
                            continue
                        self.js_open[dev] = fd
                        threading.Thread(target=self._js_read, args=(dev, fd), daemon=True).start()
                time.sleep(3)

        def _js_read(self, dev, fd):
            import struct
            try:
                while self.sdl is None:
                    ev = os.read(fd, 8)
                    if len(ev) < 8:
                        break
                    _t, val, typ, num = struct.unpack("IhBB", ev)
                    if typ & 0x80:
                        continue
                    if typ & 0x01 and num in self.JS_BTN:
                        self.button.emit(self.JS_BTN[num], bool(val))
                    elif typ & 0x02 and num in self.JS_AX:
                        self.axis.emit(self.JS_AX[num], val / 32767.0)
            except OSError:
                pass
            finally:
                try:
                    os.close(fd)
                except OSError:
                    pass
                self.js_open.pop(dev, None)

        # ---------- إرسال التغييرات فقط ----------
        def _poll(self):
            try:
                if self.sdl is not None:
                    self._sdl_poll()
                elif self.xi is not None:
                    self._xi_poll()
            except Exception as ex:  # noqa
                print("pad:", ex)
                self.poll.stop()

        def _emit(self, btn, ax):
            for nm, v in btn.items():
                if self.state.get(nm, False) != v:
                    self.state[nm] = v
                    self.button.emit(nm, v)
            for nm, v in ax.items():
                old = self.state.get("ax_" + nm, 0.0)
                if abs(old - v) > 0.08 or (v == 0.0 and old != 0.0):
                    self.state["ax_" + nm] = v
                    self.axis.emit(nm, v)

    class PadNav(QtCore.QObject):
        """تنقل مكاني: الأسهم تنقل التحديد لأقرب عنصر في الاتجاه، A يفتح/يضغط، B رجوع، X قائمة اللعبة،
        Y بحث، Start تشغيل/إنهاء اللعبة، LB/RB تمرير الصفحة، والعصا اليمنى تمرير."""
        A, B, X, Y, LB, RB, BACK, START = "a", "b", "x", "y", "lb", "rb", "back", "start"

        def __init__(self, main):
            super().__init__(main)
            self.main = main
            self.cur = None
            self.ring = QtWidgets.QFrame(main)
            self.ring.setObjectName("padRing")
            self.ring.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.ring.setStyleSheet("#padRing{border:3px solid %s;border-radius:14px;background:transparent;}"
                                    % colors.get("accent", "#7FE3C9"))
            self.ring.hide()
            self.hint = QtWidgets.QLabel("Ⓐ فتح   Ⓑ رجوع   Ⓧ القائمة   Ⓨ بحث   ☰ تشغيل   LB/RB تمرير")
            self.hint.setObjectName("muted")
            self.hint.hide()
            main.statusBar().addPermanentWidget(self.hint)
            self.held = None
            self.rep = QtCore.QTimer(self)
            self.rep.timeout.connect(self._repeat)
            self.axes = {}
            self.scroll_t = QtCore.QTimer(self)
            self.scroll_t.setInterval(30)
            self.scroll_t.timeout.connect(self._scroll_tick)
            self.reader = PadReader()
            self.reader.button.connect(self.on_button)
            self.reader.axis.connect(self.on_axis)
            QtWidgets.QApplication.instance().installEventFilter(self)

        # ---------- إظهار وإخفاء مؤشر التحديد ----------
        def eventFilter(self, obj, ev):
            if ev.type() == QtCore.QEvent.Type.MouseMove and self.ring.isVisible():
                self.ring.hide()
                self.hint.hide()
            return False

        def _alive(self, w):
            try:
                return w is not None and w.isVisible() and w.window() is self.main
            except RuntimeError:
                return False

        def _place(self):
            w = self.cur
            if not self._alive(w):
                self.ring.hide()
                return
            tl = w.mapTo(self.main, QtCore.QPoint(0, 0))
            self.ring.setGeometry(tl.x() - 5, tl.y() - 5, w.width() + 10, w.height() + 10)
            self.ring.show()
            self.ring.raise_()
            self.hint.show()

        def _set(self, w):
            old = self.cur
            if old is not w and self._alive(old) and isinstance(old, Tile):
                old.leaveEvent(None)
            self.cur = w
            if w is None:
                self.ring.hide()
                return
            p = w.parentWidget()
            while p is not None:
                if isinstance(p, QtWidgets.QScrollArea):
                    p.ensureWidgetVisible(w, 40, 60)
                    break
                p = p.parentWidget()
            if isinstance(w, Tile):
                w.enterEvent(None)
            if isinstance(w, (QtWidgets.QLineEdit, QtWidgets.QAbstractSpinBox)):
                w.setFocus()
            QtCore.QTimer.singleShot(0, self._place)

        # ---------- العناصر القابلة للتحديد ----------
        def _cands(self):
            out = []
            kinds = (Tile, QtWidgets.QAbstractButton, QtWidgets.QComboBox, QtWidgets.QLineEdit,
                     QtWidgets.QAbstractSpinBox)
            for w in self.main.findChildren(QtWidgets.QWidget):
                if not isinstance(w, kinds) or w is self.ring:
                    continue
                try:
                    if not w.isVisibleTo(self.main) or not w.isEnabled() or w.width() < 8 or w.height() < 8:
                        continue
                except RuntimeError:
                    continue
                par, inside_tile = w.parentWidget(), False
                while par is not None and par is not self.main:
                    if isinstance(par, Tile) or not par.isVisible():
                        inside_tile = True
                        break
                    par = par.parentWidget()
                if inside_tile:
                    continue
                if isinstance(w, QtWidgets.QAbstractButton) and isinstance(w.parentWidget(), QtWidgets.QAbstractSpinBox):
                    continue
                out.append(w)
            return out

        def _rect(self, w):
            tl = w.mapTo(self.main, QtCore.QPoint(0, 0))
            return QtCore.QRect(tl, w.size())

        def _first(self):
            c = self._cands()
            if not c:
                return None
            tiles = [w for w in c if isinstance(w, Tile)]
            pool = tiles or c
            # المحتوى العربي يبدأ من اليمين: أعلى عنصر ثم أقصى اليمين
            return min(pool, key=lambda w: (self._rect(w).top() // 20, -self._rect(w).right()))

        def move(self, dx, dy):
            if not self._alive(self.cur):
                self._set(self._first())
                return
            c = self._rect(self.cur).center()
            best, bs = None, None
            for w in self._cands():
                if w is self.cur:
                    continue
                r = self._rect(w).center()
                ddx, ddy = r.x() - c.x(), r.y() - c.y()
                main_d = ddx * dx + ddy * dy
                if main_d <= 4:
                    continue
                side = abs(ddy) if dx else abs(ddx)
                score = main_d + side * 2.2
                if bs is None or score < bs:
                    best, bs = w, score
            if best is not None:
                self._set(best)

        # ---------- الأزرار ----------
        def _key(self, target, key, mods=Qt.KeyboardModifier.NoModifier):
            if target is None:
                return
            for t in (QtCore.QEvent.Type.KeyPress, QtCore.QEvent.Type.KeyRelease):
                QtWidgets.QApplication.sendEvent(target, QtGui.QKeyEvent(t, key, mods))

        def _overlay(self):
            """قائمة أو نافذة حوار مفتوحة فوق البرنامج: نرسل لها مفاتيح عادية."""
            app_ = QtWidgets.QApplication.instance()
            return app_.activePopupWidget() or app_.activeModalWidget() or \
                (self.main.spot if getattr(self.main, "spot", None) is not None and self.main.spot.isVisible() else None)

        def direction(self, dx, dy):
            ov = self._overlay()
            if ov is not None:
                self.ring.hide()
                tgt = QtWidgets.QApplication.focusWidget() or ov
                if isinstance(ov, QtWidgets.QMenu) or isinstance(tgt, (QtWidgets.QAbstractItemView, QtWidgets.QLineEdit)):
                    key = {(0, -1): Qt.Key.Key_Up, (0, 1): Qt.Key.Key_Down,
                           (-1, 0): Qt.Key.Key_Left, (1, 0): Qt.Key.Key_Right}[(dx, dy)]
                    self._key(ov if isinstance(ov, QtWidgets.QMenu) else tgt, key)
                else:  # نافذة حوار: التنقل بين أزرارها
                    back = dx < 0 or dy < 0
                    self._key(tgt, Qt.Key.Key_Backtab if back else Qt.Key.Key_Tab,
                              Qt.KeyboardModifier.ShiftModifier if back else Qt.KeyboardModifier.NoModifier)
                return
            self.move(dx, dy)

        def activate(self):
            ov = self._overlay()
            if ov is not None:
                fw = QtWidgets.QApplication.focusWidget()
                if isinstance(fw, QtWidgets.QAbstractButton) and fw.window() is ov.window():
                    fw.animateClick()
                else:
                    self._key(ov if isinstance(ov, QtWidgets.QMenu) else (fw or ov), Qt.Key.Key_Return)
                return
            w = self.cur
            if not self._alive(w):
                self._set(self._first())
                return
            if isinstance(w, Tile):
                self.main.open_game(w.path)
                QtCore.QTimer.singleShot(250, lambda: self._set(self._first_on_page()))
            elif isinstance(w, QtWidgets.QComboBox):
                w.showPopup()
            elif isinstance(w, QtWidgets.QAbstractButton):
                w.animateClick()
                QtCore.QTimer.singleShot(300, self._recheck)
            else:
                w.setFocus()

        def _first_on_page(self):
            """بعد فتح صفحة لعبة: التحديد على زر التشغيل."""
            pb = getattr(self.main, "game_play", None)
            if self._alive(pb):
                return pb
            return self._first()

        def _recheck(self):
            if not self._alive(self.cur):
                self._set(self._first())
            else:
                self._place()

        def back(self):
            ov = self._overlay()
            if ov is not None:
                self._key(ov if not isinstance(ov, QtWidgets.QWidget) else (QtWidgets.QApplication.focusWidget() or ov),
                          Qt.Key.Key_Escape)
                if isinstance(ov, QtWidgets.QMenu):
                    ov.close()
                return
            fw = QtWidgets.QApplication.focusWidget()
            if isinstance(fw, QtWidgets.QLineEdit) and fw.hasFocus() and fw.text():
                fw.clearFocus()
                return
            if self.main.pages.currentIndex() in (3, 4):
                self.main.go_back()
                QtCore.QTimer.singleShot(250, lambda: self._set(self._first()))

        def menu(self):
            p = None
            if isinstance(self.cur, Tile) and self._alive(self.cur):
                p, it = self.cur.path, self.cur.it
                at = self.cur.mapToGlobal(self.cur.rect().center())
            elif self.main.pages.currentIndex() == 4 and getattr(self.main, "game_path", None):
                p = self.main.game_path
                it = lib_get(p) or {"path": p}
                at = self.main.mapToGlobal(self.main.rect().center())
            if p:
                m = self.main.build_game_menu(p, it)
                m.popup(at)
                QtCore.QTimer.singleShot(50, lambda: self._key(m, Qt.Key.Key_Down))

        def start(self):
            if self.main.pages.currentIndex() == 4 and getattr(self.main, "game_path", None):
                self.main.play_or_end(self.main.game_path)
            elif isinstance(self.cur, Tile) and self._alive(self.cur):
                self.main.play(self.cur.path)

        def _active(self):
            # أثناء اللعب لا نتدخل: الأزرار للعبة، والبرنامج يستجيب فقط إذا كانت نافذته هي النشطة
            return QtWidgets.QApplication.applicationState() == Qt.ApplicationState.ApplicationActive

        def on_button(self, num, down):
            if not down or not self._active():
                return
            if num == self.A:
                self.activate()
            elif num == self.B:
                self.back()
            elif num == self.X:
                self.menu()
            elif num == self.Y:
                self.main.open_spot()
            elif num == self.START:
                self.start()
            elif num in (self.LB, self.RB):
                self._page_scroll(-1 if num == self.LB else 1)
            if self.ring.isVisible() or self.cur is not None:
                QtCore.QTimer.singleShot(60, self._recheck)

        # ---------- العصا والأسهم مع التكرار عند الإمساك ----------
        def on_axis(self, num, v):
            self.axes[num] = v
            if num in ("rx", "ry"):  # العصا اليمنى: تمرير
                if abs(v) > 0.25 and not self.scroll_t.isActive():
                    self.scroll_t.start()
                return
            if num not in ("lx", "ly", "dx", "dy"):
                return
            sx = self.axes.get("dx", 0) or self.axes.get("lx", 0)
            sy = self.axes.get("dy", 0) or self.axes.get("ly", 0)
            dx = 1 if sx > 0.6 else -1 if sx < -0.6 else 0
            dy = 1 if sy > 0.6 else -1 if sy < -0.6 else 0
            d = (dx, 0) if dx and abs(sx) >= abs(sy) else (0, dy) if dy else (dx, 0) if dx else None
            if d == self.held:
                return
            self.held = d
            self.rep.stop()
            if d and self._active():
                self.direction(*d)
                self.rep.start(380)

        def _repeat(self):
            if self.held and self._active():
                self.direction(*self.held)
                self.rep.start(130)

        def _scroll_area(self):
            w = self.cur if self._alive(self.cur) else None
            p = w.parentWidget() if w else None
            while p is not None:
                if isinstance(p, QtWidgets.QScrollArea):
                    return p
                p = p.parentWidget()
            areas = [a for a in self.main.findChildren(QtWidgets.QScrollArea) if a.isVisible()]
            return max(areas, key=lambda a: a.width() * a.height()) if areas else None

        def _scroll_tick(self):
            v = self.axes.get("ry", 0)
            if abs(v) < 0.25:
                self.scroll_t.stop()
                return
            a = self._scroll_area()
            if a is not None:
                sb = a.verticalScrollBar()
                sb.setValue(sb.value() + int(v * 28))
                self._place()

        def _page_scroll(self, d):
            a = self._scroll_area()
            if a is not None:
                sb = a.verticalScrollBar()
                sb.setValue(sb.value() + d * int(a.viewport().height() * 0.85))
                QtCore.QTimer.singleShot(30, self._place)

    class _WheelGuard(QtCore.QObject):
        """عجلة الفأرة / لوحة اللمس فوق خانة أرقام أو قائمة منسدلة لا تغيّر قيمتها إلا إن ضغطت عليها أولاً
        (كانت تتغير بالخطأ أثناء تمرير الصفحة، مثل «كسر السطر» الذي صار 3 فقطعت كل كلمة في سطر)."""
        def eventFilter(self, obj, ev):
            if ev.type() == QtCore.QEvent.Type.Wheel and isinstance(obj, (QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox)) \
                    and not obj.hasFocus():
                p = obj.parentWidget()
                while p is not None and not isinstance(p, QtWidgets.QAbstractScrollArea):
                    p = p.parentWidget()
                if p is not None:  # نمرّر العجلة للصفحة نفسها فتتحرك كالمعتاد
                    QtWidgets.QApplication.sendEvent(p.viewport(), ev)
                return True
            return False
    try:  # تصحيح قيمة كسر السطر إن تغيّرت بالخطأ (مثل 3)
        _c = load_cfg()
        if 0 < int(_c.get("wrap") or 0) < 12:
            _c["wrap"] = 0
            save_cfg(_c)
    except Exception:  # noqa
        pass
    _wg = _WheelGuard(app)
    app.installEventFilter(_wg)

    w = qt_gui.main = Main()
    try:
        w.pad = PadNav(w)
    except Exception as _ex:  # noqa — يد التحكم ميزة إضافية: لا تمنع تشغيل البرنامج
        print("pad init:", _ex)
    if os.environ.get("SteamGamepadUI") or os.environ.get("SteamDeck") == "1":
        w.showFullScreen()  # وضع الألعاب في ستيم دك
    w.show()
    if PREV_CRASH[0]:
        def _report():
            QtWidgets.QApplication.clipboard().setText(PREV_CRASH[0])
            QtWidgets.QMessageBox.information(
                w, "تقرير الإغلاق المفاجئ",
                "أُغلق البرنامج فجأة في المرة السابقة.\n\n"
                "نسخت لك تقرير الخطأ إلى الحافظة — الصقه في المحادثة لأعرف السبب بالضبط.\n"
                "(محفوظ أيضاً في: %s)" % os.path.join(os.path.dirname(CRASH_LOG), "last_crash.log"))
        QtCore.QTimer.singleShot(800, _report)
    rc = app.exec()
    _mark_clean_exit()
    return rc


def install_video_addon(prog=None, step=None):
    """يثبّت PySide6-Addons بنفس إصدار PySide6 (فيه QtMultimedia لتشغيل المقاطع)."""
    import subprocess
    import PySide6
    if step:
        step("⏳ تنزيل إضافة الفيديو وتثبيتها... (قد يستغرق دقائق)")
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q",
           "PySide6-Addons==%s" % PySide6.__version__]
    r = subprocess.run(cmd, creationflags=_NOWIN, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("تعذر تثبيت إضافة الفيديو:\n" + (r.stderr or r.stdout or "")[-600:])


def _ensure_pyside6():
    """يثبّت مكتبة الواجهة تلقائياً إن لم تكن موجودة."""
    try:
        import PySide6  # noqa
        return True
    except ImportError:
        pass
    import subprocess
    print("تثبيت مكونات الواجهة (مرة واحدة فقط)...")
    for cmd in ([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", "PySide6-Essentials"],):
        try:
            r = subprocess.run(cmd, creationflags=_NOWIN)
            if r.returncode != 0:
                subprocess.run([sys.executable, "-m", "ensurepip", "--default-pip"], creationflags=_NOWIN)
                subprocess.run(cmd, creationflags=_NOWIN)
        except Exception:  # noqa
            pass
    try:
        import importlib
        importlib.invalidate_caches()
        import PySide6  # noqa
        return True
    except ImportError:
        return False


CRASH_LOG = os.path.join(CACHE_DIR, "logs", "session.log")
PREV_CRASH = [None]


def _setup_crash_log():
    """يسجّل الانهيارات (faulthandler) وتحذيرات Qt، ويحتفظ بتقرير الانهيار السابق إن وُجد."""
    import faulthandler
    try:
        os.makedirs(os.path.dirname(CRASH_LOG), exist_ok=True)
        if os.path.exists(CRASH_LOG):
            old = open(CRASH_LOG, encoding="utf-8", errors="replace").read()
            if ("Fatal Python error" in old or "Segmentation" in old or "Traceback" in old) \
                    and "CLEAN_EXIT" not in old:
                PREV_CRASH[0] = old[-6000:]
                with open(os.path.join(os.path.dirname(CRASH_LOG), "last_crash.log"), "w", encoding="utf-8") as f:
                    f.write(old)
        f = open(CRASH_LOG, "w", encoding="utf-8", buffering=1)
        f.write("Game Arabizer %s | %s | Python %s\n" % (VERSION, sys.platform, sys.version.split()[0]))
        faulthandler.enable(f, all_threads=True)
        try:
            os.dup2(f.fileno(), 2)  # تحذيرات Qt تذهب للسجل أيضاً
        except OSError:
            pass
        sys.stderr = f
        _setup_crash_log.f = f
    except Exception:  # noqa
        pass


def _mark_clean_exit():
    try:
        _setup_crash_log.f.write("\nCLEAN_EXIT\n")
        _setup_crash_log.f.flush()
    except Exception:  # noqa
        pass


def _ver_tuple(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def _file_version(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            head = f.read(4000)
        m = re.search(r'^VERSION = "([0-9.]+)"', head, re.M)
        return m.group(1) if m else None
    except OSError:
        return None


UPDATE_REPO = "eN7eRaF/game-arabizer"
UPDATE_RAW = "https://raw.githubusercontent.com/%s/main/" % UPDATE_REPO
UPDATE_PAGE = "https://github.com/%s" % UPDATE_REPO


def github_update_fetch(manual=False):
    """تحديث من GitHub: يقرأ رقم آخر إصدار (ملف صغير)، وإن كان أحدث ينزّل البرنامج ويتحقق منه
    ثم يضعه مكان النسخة المثبتة (مع حفظ السابقة للرجوع).
    يعيد رقم الإصدار الجديد أو None؛ ومع manual=True يعيد (الحالة، تفاصيل): new / latest / error."""
    def ret(state, info=None):
        return (state, info) if manual else (info if state == "new" else None)
    if not manual and cfg_get_safe("auto_update", True) is False:
        return ret("off")
    try:
        rv = _http_raw(UPDATE_RAW + "version.txt?t=%d" % int(time.time()), timeout=15).decode("utf-8").strip()
    except Exception as ex:  # noqa
        return ret("error", "تعذّر الاتصال بـ GitHub: %s" % ex)
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)*", rv or ""):
        return ret("error", "رد غير متوقع من GitHub")
    inst = os.path.join(CACHE_DIR, "app", "arabizer.py")
    have = _file_version(inst) or VERSION
    if _ver_tuple(rv) <= max(_ver_tuple(have), _ver_tuple(VERSION)):
        return ret("ready" if _ver_tuple(have) > _ver_tuple(VERSION) else "latest", have)
    try:
        data = _http_raw(UPDATE_RAW + "arabizer.py?t=%d" % int(time.time()), timeout=120)
        txt = data.decode("utf-8")
        m = re.search(r'^VERSION = "([0-9.]+)"', txt[:4000], re.M)
        if not m or m.group(1) != rv:
            return ret("error", "الملف المحمّل غير مكتمل، أعد المحاولة")
        compile(txt, "arabizer.py", "exec")  # لا نثبّت ملفاً ناقصاً أو تالفاً
    except Exception as ex:  # noqa
        return ret("error", "تعذّر تحميل التحديث: %s" % ex)
    import shutil
    os.makedirs(os.path.dirname(inst), exist_ok=True)
    if os.path.isfile(inst):
        shutil.copyfile(inst, os.path.join(os.path.dirname(inst), "arabizer_prev.py"))
    with open(inst + ".tmp", "wb") as f:
        f.write(data)
    os.replace(inst + ".tmp", inst)
    return ret("new", rv)


REPORT_REPO = "eN7eRaF/game-arabizer-reports"  # مستودع خاص للتقارير (لا تُرفع للمستودع العام)


def github_upload_report(path, token, repo=None):
    """يرفع ملف التقرير إلى مستودع التقارير الخاص عبر GitHub API. يعيد رابط الملف هناك."""
    import base64
    import platform
    import socket
    repo = repo or REPORT_REPO
    dev = re.sub(r"[^A-Za-z0-9._-]+", "-", "%s-%s" % (socket.gethostname().split(".")[0] or "pc",
                                                      platform.system().lower()))[:60]
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(path))
    rel = "reports/%s/%s" % (dev, name)
    body = json.dumps({"message": "تقرير: %s (%s)" % (name, VERSION),
                       "content": base64.b64encode(open(path, "rb").read()).decode("ascii")}).encode("utf-8")
    req = urllib.request.Request("https://api.github.com/repos/%s/contents/%s" % (repo, rel), data=body, method="PUT",
                                 headers={"Authorization": "Bearer " + token.strip(),
                                          "Accept": "application/vnd.github+json",
                                          "User-Agent": "GameArabizer/" + VERSION,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            res = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        msg = {401: "المفتاح غير صحيح أو انتهت صلاحيته", 403: "المفتاح لا يملك صلاحية الكتابة على المستودع",
               404: "لم أجد المستودع %s (أو المفتاح لا يصل إليه)" % repo}.get(e.code, "خطأ %s" % e.code)
        raise RuntimeError(msg)
    return (res.get("content") or {}).get("html_url") or rel


# ---------- مشاركة التعريبات بين الأجهزة (ملف أو GitHub) ----------
def tr_game_key(root):
    """هوية اللعبة بين الأجهزة: رقم ستيم إن وُجد، وإلا اسمها مبسّطاً (المسارات تختلف بين الماك والدك)."""
    e = lib_get(root) or {}
    if e.get("appid"):
        return "steam-%s" % e["appid"]
    try:
        aid = gamehub_appid(root, e) if "gamehub_appid" in globals() else None
    except Exception:  # noqa
        aid = None
    if aid:
        return "steam-%s" % aid
    return _name_key(e.get("name") or game_name(root)) or "game"


def _name_key(nm, keep_ver=False):
    """اسم اللعبة مبسّطاً — بدون رقم النسخة (Son of Asia v0.70 = Son of Asia v0.71)."""
    nm = (nm or "").lower()
    if not keep_ver:
        nm = nm.replace("_", " ")
        nm = re.sub(r"[\[(【]?\b(?:ver(?:sion)?|v)?\.?\s*\d+(?:[._]\d+)+[a-z]?\b[\])】]?", " ", nm)
        nm = re.sub(r"[\[(【]?\b(?:ver(?:sion)?\.?|v)\s*\d+[a-z]?\b[\])】]?", " ", nm)
        nm = re.sub(r"\b(?:final|fixed|pc|win|mac|linux|uncensored|compressed)\b", " ", nm)
    return re.sub(r"[^a-z0-9]+", "-", nm).strip("-")[:60]


def tr_local_carry(root, log=print):
    """نسخة جديدة من لعبة عرّبتها قبل (مجلد آخر): ننقل لها ترجمات النسخة القديمة فلا يُترجم إلا الجديد."""
    root = os.path.abspath(root)
    e = lib_get(root) or {}
    if e.get("tr_fresh"):
        return 0
    path = tr_memory_path(root)
    if os.path.isfile(path) and len(tr_load(path)) >= 200:
        return 0
    mine = {k for k in (_name_key(e.get("name")), _name_key(game_name(root))) if len(k) >= 3}
    if not mine:
        return 0
    best, best_n = None, 0
    for o in lib_load():
        op = os.path.abspath(o.get("path") or "")
        if not op or op == root or not os.path.isdir(op):
            continue
        if not ({_name_key(o.get("name")), _name_key(game_name(op))} & mine):
            continue
        try:
            mp = tr_memory_path(op)
            n = len(tr_load(mp)) if os.path.isfile(mp) else 0
        except Exception:  # noqa
            n = 0
        if n > best_n:
            best, best_n = op, n
    if not best:
        return 0
    n = tr_merge_into(root, tr_load(tr_memory_path(best)))
    if n:
        log("📦 نُقلت %d ترجمة من النسخة السابقة «%s» — يُترجم الجديد فقط" % (n, game_name(best)))
    return n


def tr_memory_path(root):
    """ملف ذاكرة الترجمة الفعلي لهذه اللعبة (الموجود، أو المكان الذي سيُنشأ فيه)."""
    have = [p for p in _memory_files(root) if p.endswith("memory.json")]
    if have:
        return max(have, key=lambda p: os.path.getsize(p))
    try:
        r = detect_game(root).get("root") or root
    except Exception:  # noqa
        r = root
    return os.path.join(r, BACKUP_DIR, "memory.json")


def tr_load(path):
    try:
        d = json.loads(_read_text(path)[0])
        return d.get("memory", d) if isinstance(d, dict) else {}
    except Exception:  # noqa
        return {}


def tr_merge_into(root, mem, prefer_local=True):
    """يدمج ذاكرة واردة في ذاكرة اللعبة. يعيد عدد الترجمات الجديدة."""
    path = tr_memory_path(root)
    local = tr_load(path) if os.path.isfile(path) else {}
    new = 0
    for k, v in (mem or {}).items():
        if not isinstance(v, str) or not v:
            continue
        if k not in local or (not prefer_local and local.get(k) != v):
            local[k] = v
            new += 1
    if new:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        _write_text(path, json.dumps({"app": "GameArabizer", "version": VERSION, "memory": local},
                                     ensure_ascii=False, indent=1))
    return new


def tr_export_file(root, out):
    import zipfile
    path = tr_memory_path(root)
    mem = tr_load(path) if os.path.isfile(path) else {}
    if not mem:
        raise RuntimeError("لا توجد ترجمات محفوظة لهذه اللعبة بعد.")
    e = lib_get(root) or {}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("meta.json", json.dumps({"app": "GameArabizer", "version": VERSION, "key": tr_game_key(root),
                                            "name": e.get("name") or game_name(root), "engine": e.get("engine"),
                                            "count": len(mem)}, ensure_ascii=False, indent=1))
        z.writestr("memory.json", json.dumps({"memory": mem}, ensure_ascii=False))
        try:
            z.writestr("names.json", json.dumps(names_load(root), ensure_ascii=False))
        except Exception:  # noqa
            pass
    return len(mem)


def tr_import_file(root, src):
    import zipfile
    with zipfile.ZipFile(src) as z:
        mem = json.loads(z.read("memory.json").decode("utf-8")).get("memory", {})
        try:
            nm = json.loads(z.read("names.json").decode("utf-8"))
            if nm and not names_load(root):
                names_save(root, nm)
        except Exception:  # noqa
            pass
    return tr_merge_into(root, mem)


def _gh_api(method, url, token, body=None, raw=False):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8") if body is not None else None,
                                 method=method, headers={
                                     "Authorization": "Bearer " + token.strip(),
                                     "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
                                     "User-Agent": "GameArabizer/" + VERSION, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    return data if raw else json.loads(data.decode("utf-8") or "{}")


def tr_sync_pull(root, cfg_, log=print):
    """قبل التعريب: نجلب ما عرّبه جهاز آخر لنفس اللعبة (من مستودع التقارير الخاص) فلا نترجمه من جديد."""
    import gzip
    tok = (cfg_.get("gh_report_token") or "").strip()
    if not tok or cfg_.get("tr_sync", True) is False or (lib_get(root) or {}).get("tr_fresh"):
        return 0
    repo = cfg_.get("gh_report_repo") or REPORT_REPO
    keys = [tr_game_key(root)]
    e_ = lib_get(root) or {}
    legacy = _name_key(e_.get("name") or game_name(root), keep_ver=True)
    if legacy and legacy not in keys and not keys[0].startswith("steam-"):
        keys.append(legacy)  # مفتاح قديم (قبل حذف رقم النسخة من الاسم)
    data = None
    for key in keys:
        url = "https://api.github.com/repos/%s/contents/translations/%s.json.gz" % (repo, key)
        try:
            data = _gh_api("GET", url, tok, raw=True)
            break
        except urllib.error.HTTPError as e:
            if e.code != 404:
                log("مزامنة التعريبات: تعذّر الجلب (%s)" % e.code)
                return 0
        except Exception as ex:  # noqa
            log("مزامنة التعريبات: تعذّر الجلب (%s)" % ex)
            return 0
    if data is None:
        return 0
    try:
        mem = json.loads(gzip.decompress(data).decode("utf-8")).get("memory", {})
    except Exception:  # noqa
        return 0
    n = tr_merge_into(root, mem)
    if n:
        log("☁️ جُلبت %d ترجمة جاهزة من جهاز آخر — لن تُترجم من جديد" % n)
    return n


def tr_sync_push(root, cfg_, log=print):
    """بعد التعريب: نرفع ذاكرة الترجمة لتستفيد منها أجهزتك الأخرى."""
    import base64
    import gzip
    tok = (cfg_.get("gh_report_token") or "").strip()
    if not tok or cfg_.get("tr_sync", True) is False:
        return False
    path = tr_memory_path(root)
    mem = tr_load(path) if os.path.isfile(path) else {}
    if not mem:
        return False
    repo = cfg_.get("gh_report_repo") or REPORT_REPO
    url = "https://api.github.com/repos/%s/contents/translations/%s.json.gz" % (repo, tr_game_key(root))
    sha = None
    try:
        sha = _gh_api("GET", url, tok).get("sha")
    except Exception:  # noqa
        pass
    payload = gzip.compress(json.dumps({"name": game_name(root), "memory": mem}, ensure_ascii=False).encode("utf-8"))
    body = {"message": "تعريب %s (%d)" % (game_name(root), len(mem)),
            "content": base64.b64encode(payload).decode("ascii")}
    if sha:
        body["sha"] = sha
    try:
        _gh_api("PUT", url, tok, body)
        try:
            lib_set(root, tr_fresh=None)
        except Exception:  # noqa
            pass
        log("☁️ رُفعت ترجمات اللعبة (%d) لأجهزتك الأخرى" % len(mem))
        return True
    except Exception as ex:  # noqa
        log("مزامنة التعريبات: تعذّر الرفع (%s)" % ex)
        return False


def cfg_get_safe(key, default=None):
    try:
        return load_cfg().get(key, default)
    except Exception:  # noqa
        return default


def _use_newest_copy():
    """أي نسخة يفتحها المستخدم تشغّل أحدث نسخة موجودة على الجهاز، وتحفظ نفسها إن كانت هي الأحدث.
    هكذا لا يعلق المستخدم مع إصدار قديم إن فتح المجلد القديم بالخطأ."""
    if os.environ.pop("ARABIZER_NO_REDIRECT", None):
        return  # نحذفه حتى لا يرثه التشغيل التالي (زر إعادة التشغيل) فيفتح نسخة قديمة
    me = os.path.abspath(__file__)
    inst = os.path.join(CACHE_DIR, "app", "arabizer.py")
    if os.path.abspath(inst) == me:
        return
    iv = _file_version(inst)
    try:
        if iv and _ver_tuple(iv) > _ver_tuple(VERSION):
            os.environ["ARABIZER_NO_REDIRECT"] = "1"
            os.execv(sys.executable, [sys.executable, inst] + sys.argv[1:])
        if not iv or _ver_tuple(VERSION) > _ver_tuple(iv):
            import shutil
            os.makedirs(os.path.dirname(inst), exist_ok=True)
            if iv:  # نحتفظ بالإصدار السابق للرجوع إليه إن تعطل الجديد
                shutil.copyfile(inst, os.path.join(os.path.dirname(inst), "arabizer_prev.py"))
            shutil.copyfile(me, inst + ".tmp")
            os.replace(inst + ".tmp", inst)
    except Exception:  # noqa
        pass


def gui():
    _use_newest_copy()
    _setup_crash_log()
    if os.environ.get("ARABIZER_UI") != "tk" and _ensure_pyside6():
        try:
            return qt_gui()
        except Exception as e:  # noqa
            import traceback
            traceback.print_exc()
            from PySide6 import QtWidgets
            if QtWidgets.QApplication.instance() is not None:
                # لا نشغّل Tk بعد Qt: الجمع بينهما يسبب انهياراً على الماك
                QtWidgets.QApplication.clipboard().setText(traceback.format_exc())
                prev = os.path.join(CACHE_DIR, "app", "arabizer_prev.py")
                pv = _file_version(prev)
                box = QtWidgets.QMessageBox()
                box.setIcon(QtWidgets.QMessageBox.Icon.Critical)
                box.setWindowTitle("معرّب الألعاب")
                box.setText("حدث خطأ أثناء فتح البرنامج:\n%s\n\nنسخت تفاصيل الخطأ إلى الحافظة — الصقها في المحادثة." % e)
                back = None
                if pv and pv != VERSION:
                    back = box.addButton("تشغيل الإصدار السابق (%s)" % pv, QtWidgets.QMessageBox.ButtonRole.AcceptRole)
                box.addButton("إغلاق", QtWidgets.QMessageBox.ButtonRole.RejectRole)
                box.exec()
                if back is not None and box.clickedButton() is back:
                    os.environ["ARABIZER_NO_REDIRECT"] = "1"
                    _mark_clean_exit()
                    os.execv(sys.executable, [sys.executable, prev])
                return 1
    return tk_gui()


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]) if len(sys.argv) > 1 else gui())
