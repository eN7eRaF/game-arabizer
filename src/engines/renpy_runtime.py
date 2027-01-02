# @arabizer-part indent=0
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


_CODE_LIT = re.compile(r"""\#[^\n]*|([uUbBrR]{0,2})(\"{3}|'{3}|"|')((?:\\.|(?!\2).)*)\2""", re.S)
_CODE_JOIN = re.compile(r"(?:\s|\\\n)*")


def _code_text_ok(s):
    """نص داخل كود اللعبة يراه اللاعب («Standard Curved Dagger»)، لا معرّف ولا ملف ولا اسم صورة («loren happy»)؟
    الاستبدال عند العرض فقط، فالزائد يكلّف ترجمته ولا يغيّر منطق اللعبة."""
    t = s.strip()
    if not looks_translatable(s) or re.search(r"==|\w\(\)|://|\.[a-z][a-z0-9]{1,3}$", t) or "/" in t and " " not in t.split("/")[0]:
        return False
    first = next(c for c in t if c.isalpha())
    return not first.islower() or bool(re.search(r"[.!?:%\n]", t)) or len(t.split()) > 2


def renpy_code_texts(code, add):
    """نصوص العرض من كود بايثون في اللعبة: Item("Dagger", "Damage")، والقوائم والقواميس، والأجزاء المتجاورة نصاً واحداً."""
    lits = []  # (بداية، نهاية، النص)
    for m in _CODE_LIT.finditer(code):
        if m.group(2) is None or "b" in m.group(1).lower():
            continue
        body = m.group(3)
        if "r" not in m.group(1).lower():
            try:
                q = m.group(2)
                body = _ast.literal_eval(q + body + q)
            except (SyntaxError, ValueError):
                body = body.replace("\\n", "\n").replace('\\"', '"').replace("\\'", "'")
        if lits and _CODE_JOIN.fullmatch(code, lits[-1][1], m.start()):
            lits[-1] = (lits[-1][0], m.end(), lits[-1][2] + body)
        else:
            lits.append((m.start(), m.end(), body))
    for a, b, text in lits:
        before = code[max(0, a - 80):a].rstrip(" \t")
        if re.search(r"[=!]=$|[\w\])]\[$", before) or re.match(r"\s*[=!]=", code[b:b + 8]):
            continue  # مقارنة، أو مفتاح قاموس: stats["Damage"]
        if code[a:a + 3] in ('"""', "'''") and (not before or before[-1] in "\n:"):
            continue  # شرح الدالة أو الصنف
        if _code_text_ok(text):
            add(text)


def _renpy_scan_text(txt, add):
    in_python, block = 0, []
    for line in txt.splitlines():
        s = line.strip()
        ind = len(line) - len(line.lstrip())
        if in_python and s and ind <= in_python - 1:
            in_python = 0
        if in_python or re.match(r"(?:\$|define\b|default\b)|(?:textbutton|text|label|tooltip)\s+[^\"\s]", s):
            block.append(line)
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
        if words and " " not in text.strip() and text.strip().islower() and not m.group(4).strip().endswith(":") \
                and not (len(words) == 1 and re.search(r"[A-Za-z][.!?~\u2026]+$", text.strip())):
            continue  # كلمة صغيرة وحدها قيمة خاصية، إلا جملة متحدث بعلامة ترقيم: ‎t "wait..."‎
        add(text)
    renpy_code_texts("\n".join(block), add)


def renpy_extract(game_dir, log=None, names=None, said=None):
    """يستخرج نصوص الحوار والخيارات والواجهة من .rpy و .rpyc وأرشيفات .rpa — دون تعديل أي ملف.
    names: قائمة تُضاف إليها أسماء المتحدثين (RenpySpeakers) من الملفات نفسها. said: قائمة تُضاف إليها أسطر الحوار وأصحابها."""
    who = RenpySpeakers()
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
        who.feed(txt)
        who.script(p, txt)
        stats["rpy"] += 1
    for p in _walk_files(game_dir, {".rpyc"}, skip=skipdirs):
        rel = os.path.relpath(p, game_dir).replace("\\", "/")
        if rel[:-1] in loose_rpy or os.path.basename(p).startswith(("zz_arabizer", "zz_arabic_rtl")):
            continue
        try:
            rpyc_strings(rpyc_load(open(p, "rb").read()), add_exact, who.feed, lambda *a, _p=p: who.lines.append((_p,) + a))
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
        packed = set(idx)
        for name, ent in idx.items():
            low = name.lower()
            try:
                if low.endswith(".rpy") and not low.startswith(("renpy/", "tl/")):
                    txt = rpa_read(p, ent).decode("utf-8", "replace")
                    _renpy_scan_text(txt, add_raw)
                    who.feed(txt)
                    who.script(name, txt)
                    stats["rpy"] += 1
                elif low.endswith(".rpyc") and name[:-1] not in packed and name[:-1] not in loose_rpy \
                        and not low.startswith(("renpy/", "tl/")):
                    rpyc_strings(rpyc_load(rpa_read(p, ent)), add_exact, who.feed, lambda *a, _p=name: who.lines.append((_p,) + a))
                    stats["rpyc"] += 1
            except Exception:  # noqa
                stats["fail"] += 1
    if names is not None:
        names += who.names()
    if said is not None:
        said += who.said()
    out = list(dict.fromkeys(f for s in out for f in (renpy_gender_forms(s, who.values) or [s])))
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


import ast as _ast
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


class RenpySpeakers:
    """أسماء المتحدثين كما تعرّفها اللعبة: Character("Mark")، أو متغير (Character("[hero]") و default hero = "Mark")، أو دالة
    من اللعبة تلف Character (Lust in suburbs). feed لكل قطعة كود، ثم names()."""
    _DEF = re.compile(r"\bdef\s+(\w+)\s*\(([^)]*)\)\s*:")
    _RET = re.compile(r"\breturn\s+(?:\w+\.)*\w*Character\s*\(")
    _CALL = re.compile(r"(?m)^[ \t]*(?:define[ \t]+|default[ \t]+|\$[ \t]*)?[\w.]+[ \t]*=[ \t]*(\w+)\(")
    _CHAR = re.compile(r"Character\(")
    _VAR = re.compile(r"(?m)^[ \t]*(?:define[ \t]+|default[ \t]+|\$[ \t]*)?(?:-?\d+[ \t]+)?(\w+)[ \t]*=[ \t]*(?:\w+\.)*\w*Character\(")
    _SAY = re.compile(r"""^[ \t]*(?:([A-Za-z_]\w*)(?:[ \t]+[\w@-]+)*[ \t]+)?("(?:\\.|[^"\\])+")[ \t]*(?:with[ \t]+\w+|\(.*\)|nointeract)?[ \t]*(?:\#.*)?$""")
    _SET = re.compile(r"""(?m)^[ \t]*(?:define[ \t]+|default[ \t]+|\$[ \t]*)?(?:store\.|persistent\.)?(\w+)[ \t]*=[ \t]*"""
                      r"""(?:[^"'=\n]*\bor[ \t]+)?(?:_\([ \t]*)?u?(["'])([^"'\[\]{}\n]{1,30})\2[ \t]*\)?[ \t]*(?:\#.*)?$""")
    _STR = re.compile(r"""(["'])((?:\\.|(?!\1).)*)\1""")

    def __init__(self):
        self.args, self.calls, self.values, self.wrappers = [], [], {}, set()
        self.vars, self.lines = {}, []   # {متغير الشخصية: أول معامل}، و(الملف، السطر، المتغير، النص)

    def feed(self, code):
        defs = list(self._DEF.finditer(code))
        for i, m in enumerate(defs):
            if self._RET.search(code, m.end(), defs[i + 1].start() if i + 1 < len(defs) else len(code)):
                self.wrappers.add(m.group(1))
        for m in self._CHAR.finditer(code):
            inside = [d for d in defs if d.start() < m.start()]
            params = set(re.findall(r"\w+", inside[-1].group(2))) if inside else set()
            self.args.append((self._first_arg(code, m.end()), params))
        for m in self._VAR.finditer(code):
            self.vars.setdefault(m.group(1), self._first_arg(code, m.end()))
        for m in self._CALL.finditer(code):
            if m.group(1) != "Character":
                self.calls.append((m.group(1), code[m.end():m.end() + 300]))
        for m in self._SET.finditer(code):
            self.values.setdefault(m.group(1), []).append(m.group(3))

    def script(self, path, txt):
        """أسطر الحوار في ‎.rpy: ‎l happy "I'm ready!"‎، والراوي بلا متغير."""
        for n, line in enumerate(txt.splitlines()):
            m = self._SAY.match(line)
            if m and m.group(1) not in RENPY_SKIP:
                self.lines.append((path, n, m.group(1), _renpy_unescape(m.group(2)[1:-1])))

    def said(self):
        """[(النص، اسم صاحبه أو None للراوي)] بترتيب اللعبة، لمعرفة جنس المتكلم والمخاطَب (talk_gender.py)."""
        who = {}
        for var, arg in self.vars.items():
            lit = self._STR.search(arg)
            name = lit.group(2) if lit else arg.strip()
            name = re.sub(r"\{[^{}]*\}", "", name).strip("[] ")
            known = self.values.get(name)
            who[var] = known[0] if known else name[:1].upper() + name[1:] if lit else None   # «[claire]» بلا قيمة معروفة: Claire
        return [(text, who.get(var) or (var if var in self.vars else None)) for _, _, var, text in sorted(self.lines, key=lambda x: (x[0], x[1]))]

    @staticmethod
    def _first_arg(code, start):
        depth, quote, i = 0, "", start
        end = min(len(code), start + 300)
        while i < end:
            c = code[i]
            if quote:
                if c == "\\":
                    i += 1
                elif c == quote:
                    quote = ""
            elif c in "\"'":
                quote = c
            elif c in "([{":
                depth += 1
            elif c in ")]}":
                if not depth:
                    break
                depth -= 1
            elif c == "," and not depth:
                break
            i += 1
        return code[start:i]

    def names(self):
        out = []
        for arg, params in self.args + [(self._first_arg(a, 0), set()) for f, a in self.calls if f in self.wrappers]:
            used = []
            for m in self._STR.finditer(arg):
                v = m.group(2)
                var = re.fullmatch(r"\[(\w+)\]", v)
                if var:
                    used.append(var.group(1))
                elif v in self.values and v[:1].islower():  # DynamicCharacter("pname"): اسم المتغير لا الاسم
                    used.append(v)
                elif "[" not in v and "{" not in v:
                    out.append(v)
            used += [w for w in re.findall(r"\b[A-Za-z_]\w*", self._STR.sub(" ", arg)) if w not in params]
            for w in used:
                out += self.values.get(w, [])
        return list(dict.fromkeys(n.strip() for n in out if n.strip()))


# كلمات تتبع جنس الشخصية: (مذكر، مؤنث، جمع). «‎%(He)s ran» لا تُترجم صحيحة والضمير متغير، فالعربية تغيّر الفعل معه
_GENDER = (("he", "she", "they"), ("him", "her", "them"), ("his", "her", "their"), ("his", "hers", "theirs"),
           ("himself", "herself", "themself"), ("he's", "she's", "they're"), ("man", "woman"), ("boy", "girl"),
           ("guy", "girl"), ("sir", "madam"), ("mister", "miss"), ("lord", "lady"))
_GENDER_WORDS = frozenset(w for row in _GENDER for w in row)
_GENDER_VAR = re.compile(r"(?<!\[)\[(\w+)\]|(?<!%)%\((\w+)\)s")


def renpy_gender_forms(text, values):
    """الجملة بصيغة كل جنس مكان متغيرات الضمائر: «‎%(He)s hit %(him)s» ← «He hit him» و«She hit her». values قيم المتغيرات
    كما في كود اللعبة. [] إن لم يكن فيها ضمير متغير، أو لم تُعرف صيغتاه."""
    def words(name):
        vals = [v for v in values.get(name, ()) if v.lower() in _GENDER_WORDS]
        if values.get(name) and not vals:
            return None  # المتغير لشيء آخر
        low = name.rsplit("_", 1)[-1].lower()
        for row in _GENDER:
            if vals and {v.lower() for v in vals} <= set(row) and (len(set(vals)) > 1 or low in row) or not vals and low == row[0] and row in _GENDER[:5]:
                cap = (vals or [name.rsplit("_", 1)[-1]])[0]
                put = str.upper if cap.isupper() and len(cap) > 1 else str.capitalize if cap[:1].isupper() else str
                return tuple(put(w) for w in row)
        return None
    found = {m.group(0): words(m.group(1) or m.group(2)) for m in _GENDER_VAR.finditer(text)}
    found = {k: v for k, v in found.items() if v}
    out = []
    for g in range(2 if found else 0):
        out.append(_GENDER_VAR.sub(lambda m: found[m.group(0)][g] if m.group(0) in found else m.group(0), text))
    return out


def rpyc_strings(tree, add, code_seen=None, say_seen=None):
    """يجمع نصوص العرض من شجرة Ren'Py: الحوارات، الخيارات، أسماء الشخصيات، نصوص الشاشات. code_seen لكل قطعة كود."""
    seen, stack, n = set(), [tree], 0

    def code_of(o):
        if isinstance(o, str):
            return o
        if isinstance(o, _PDummy):
            if o._args and isinstance(o._args[0], str):
                return o._args[0]
            st = o.__dict__.get("_state")  # PyCode: (إصدار، الكود، المكان، …)
            if isinstance(st, tuple) and len(st) > 1 and isinstance(st[1], (str, _PDummy)):
                return code_of(st[1])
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
            if say_seen:
                line = d.get("linenumber")
                say_seen(line if isinstance(line, int) else 0, code_of(d.get("who")), d["what"])
        elif cls == "Menu":
            for it in d.get("items") or []:
                if isinstance(it, (list, tuple)) and it and isinstance(it[0], str):
                    add(it[0])
        if cls in ("PyExpr", "PyCode"):
            code = code_of(o)
            if code:
                m = _LIT_RE.match(code)
                if m:  # النص كما تراه اللعبة: ‎\\n سطر جديد لا حرفان
                    add(re.sub(r"\\(.)", lambda e: {"n": "\n", "t": "\t"}.get(e.group(1), e.group(1)), m.group(2), flags=re.S))
                else:
                    renpy_code_texts(code, add)
                for m in _CHAR_RE.finditer(code):
                    add(m.group(2))
                if code_seen:
                    code_seen(code)
        elif code_seen and cls in ("Define", "Default") and isinstance(d.get("varname"), str):
            code_seen("%s = %s" % (d["varname"], code_of(d.get("code")) or ""))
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
    # نسخة الويب (المتصفح): لا شبكة محلية ولا خيوط — الترجمات من الملف فقط
    _ar_web = bool(getattr(renpy, "emscripten", False))
    if _ar_web:
        _ar_req = None

    def _ar_spawn(fn, *args):
        if _ar_web:
            return
        try:
            _t = _ar_th.Thread(target=fn, args=args)
            _t.daemon = True  # Python 2 لا يقبل daemon= في الإنشاء
            _t.start()
        except Exception:
            _ar_pending.discard(args[0] if args else None)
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
                    getattr(renpy, "invoke_in_main_thread", lambda _f: _f())(renpy.restart_interaction)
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

    def _ar_name_live(v):
        if _ar_req is None or _ar_time.time() < _ar_state["down"]:
            return None
        try:
            u = "http://127.0.0.1:@PORT@/name?text=%s&dir=%s" % (_ar_quote(v.encode("utf-8")),
                                                                    _ar_quote(config.gamedir.encode("utf-8")))
            return _ar_req.urlopen(u, timeout=4).read().decode("utf-8") or None
        except Exception:
            return None

    # التشكيل يُرسم في غير مكانه مع RTL في Ren'Py، والرموز الخفية (U+200B…) تظهر مربعات أو فراغاً واسعاً في القديم
    _AR_MARKS = _ar_re.compile(u"[\u064B-\u0652\u0670\u200B-\u200F\u2060\uFEFF]")

    def _ar_clean(t):
        return _AR_MARKS.sub(u"", t)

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
            t = _ar_clean(t)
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

    _ar_wrap_auto = [False]  # يقسم Ren'Py الأسطر بعرض الصندوق الحقيقي
    _ar_wrap_n = [0]  # عدد الأحرف في السطر (تقدير احتياطي)
    _ar_wrap_w = [0]  # عرض صندوق الحوار بالبكسل (للقياس الفعلي)

    def _ar_measure(t):
        # قياس عرض السطر فعلياً بخط اللعبة دون تقسيم. min_width=0: نمط الحوار صار بعرض الصندوق كاملاً
        # (_ar_rtl_layout)، وبدونه يُقاس كل سطر بعرض الصندوق فتنزل كل كلمة في سطر وحدها
        try:
            _t = renpy.text.text.Text(t, style="say_dialogue", layout="nobreak", min_width=0, xminimum=0)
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
            if u"[" in tok or u"%(" in tok or not tok:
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
        _t = renpy.text.text.Text(u"\u0627 " + u"\u0640" * 14, style=style_name, layout="nobreak", color="#ffffff",
                                  min_width=0, xminimum=0)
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
            if _res is None:
                # الفحص بالرسم غير متاح (renpy.render_to_surface أُضيفت في Ren'Py 8.3): Ren'Py يرتّب الكلمات العربية
                # بنفسه متى كان config.rtl مفعّلاً، فعكسها نحن أيضاً يقلب الجملة (Unveiling the Unknown 8.2.2، Loren 6.99)
                _res = not bool(getattr(config, "rtl", False))
                _info += " fallback(config.rtl=%r)" % getattr(config, "rtl", None)
            _ar_need_rev[0] = _res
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

    import re as _ar_re
    _AR_STYLE = _ar_re.compile(u"\\{/?(?:i|b|u|s|plain)\\}")
    _ar_old_bidi = getattr(renpy, "version_tuple", (8,))[:1] < (8,)

    # <names>
    # الجملة تُترجم وفيها [ava] كما هو، ثم يضع Ren'Py قيمة المتغير («Ava»، أو ما كتبه اللاعب) بحروفها اللاتينية
    # وسط العربية (تقرير Best Mom: «أسماء الشخصيات لا تتعرب بالحوار»). نضع نحن ترجمة القيمة مكان المتغير.
    # والقديم %(pname)s: يضع قيمته Ren'Py حتى مع النمط الجديد [ava] (config.old_substitutions)
    _AR_VAR = _ar_re.compile(u"(?<!\\[)\\[([A-Za-z_][A-Za-z0-9_]*(?:\\.[A-Za-z_][A-Za-z0-9_]*)*)\\]"
                             u"|(?<!%)%\\(([A-Za-z_][A-Za-z0-9_]*)\\)s")
    _AR_GENDER = frozenset(u"@GENDER@".split(u"|"))

    def _ar_var_text(path):
        try:
            o = renpy.store
            for p in path.split(u"."):
                o = getattr(o, p)
            if not isinstance(o, _ar_text):
                o = getattr(o, "name", None)  # Character: اسمه
        except Exception:
            return None
        if not isinstance(o, _ar_text) or len(o) > 40 or not _ar_ui_ok(o):
            return None
        return None if (u"[" in o or u"{" in o or u"\n" in o) else o

    _ar_name_no = set()

    def _ar_names(r):
        # الاسم من خدمة الأسماء في البرنامج فقط، ويُحفظ بمفتاح خاص (\x02 + الاسم). لا نأخذه من الترجمات العامة:
        # فيها «ترجمات» للأسماء ليست أسماء (Jasper ← «أمي»)، وبها صارت كل الشخصيات «أمي» في 5.150.2
        def _one(m):
            v = _ar_var_text(m.group(1) or m.group(2))
            if v is None or v.lower() in _AR_GENDER:
                return m.group(0)
            t = _ar_map.get(u"\x02" + v)
            if t is None and v not in _ar_name_no:
                t = _ar_name_live(v)
                if t and _ar_is_ar(t) and u"[" not in t and u"{" not in t:
                    with _ar_lock:
                        _ar_map[u"\x02" + v] = t
                        _ar_map[v] = t  # لوحة الاسم تعرضه من هنا
                    _ar_save()
                else:
                    _ar_name_no.add(v)  # مرة في الجلسة: لا ننتظر البرنامج عند كل سطر
                    t = None
            if not t or not _ar_is_ar(t) or u"[" in t or u"{" in t:
                return m.group(0)
            return _ar_re.sub(u"[\u064B-\u0652\u0670]", u"", t)
        return _AR_VAR.sub(_one, r) if u"[" in r or u"%(" in r else r

    def _ar_gender(s):
        # الضمير المتغير (%(he)s، [his]) يُكتب بقيمته قبل البحث: «She hit her» لها ترجمتها بصيغة المؤنث
        def _one(m):
            v = _ar_var_text(m.group(1) or m.group(2))
            return v if v is not None and v.lower() in _AR_GENDER else m.group(0)
        return _AR_VAR.sub(_one, s) if u"[" in s or u"%(" in s else s

    _AR_PCT = _ar_re.compile(u"%%|%\\([A-Za-z_][A-Za-z0-9_]*\\)[-+0#]*[0-9]*(?:\\.[0-9]+)?[sdifr]")

    def _ar_percent(src, r):
        # Ren'Py يحسب «النص % المتغيرات» بعدنا، فترجمة فيها %(هو) أو % مفردة توقف اللعبة (تقرير Loren). المفردة تُضاعف،
        # وما فيه متغير ليس في الأصل يُرفض (None) ويبقى الأصل
        if u"%" not in r or not getattr(config, "old_substitutions", False):
            return r
        known = _AR_PCT.findall(src)
        if u"%(" in _AR_PCT.sub(u"", r) or any(x != u"%%" and x not in known for x in _AR_PCT.findall(r)):
            return None
        out, at = u"", 0
        for m in _AR_PCT.finditer(r):
            out += r[at:m.start()].replace(u"%", u"%%") + m.group(0)
            at = m.end()
        return out + r[at:].replace(u"%", u"%%")
    # </names>

    def _ar_say(s):
        if _ar_old_say is not None:
            s = _ar_old_say(s)
        try:
            q = _ar_gender(s)
            r = _ar_tr(q, True)
            if r is q:  # بلا ترجمة بصيغتها: القديمة إن وُجدت، وإلا الأصل
                r = _ar_tr(s, False)
            if r is not s:
                r = _ar_percent(s, _ar_names(r))
                if r is None:
                    _ar_map.pop(s, None)
                    _ar_map.pop(q, None)
                    r = s
            if r is not s and _ar_old_bidi and _AR_STYLE.search(r):
                # Ren'Py 7: كل مقطع بنمط مختلف ({i}…{/i}) يُرتَّب وحده، فتنقلب الجملة حوله وتضيع المسافات (Summertime Saga)
                r = _AR_STYLE.sub(u"", r)
            if r is not s and not _ar_in_menu():
                _ar_last_src[0] = s
            if r is not s and (_ar_wrap_w[0] > 0 or _ar_wrap_n[0] > 10) and len(r) > 20 \
                    and (not _ar_wrap_auto[0] or _ar_need_reorder()):
                r = _ar_wrap(r, _ar_wrap_n[0] or 9999)
            if r is not s and not _ar_in_menu() and _ar_need_reorder():
                r = u"\n".join(_ar_vis(_l) for _l in r.split(u"\n"))
            return r
        except Exception as _e:
            _ar_fail("say", _e)
            return s
    config.say_menu_text_filter = _ar_say

    # <screens>
    # نصوص الشاشات (القوائم والأسماء) تصل عبر config.replace_text: كل قطعة بين الوسوم والأسطر وحدها، وبعد وضع قيم
    # المتغيرات. Ren'Py حتى 6.99.12.2 لا يستدعيها إلا إن كان في اللعبة وسم نص خاص (تقرير Loren)
    try:
        if not config.custom_text_tags:
            config.custom_text_tags["arabizer_none"] = lambda tag, value, contents: contents
    except Exception as _e:
        _ar_fail("text tags", _e)

    _AR_CUT = _ar_re.compile(r"(\{[^{}]*\}|\n)")
    _AR_SLOT = _ar_re.compile(r"\[[^\[\]]+\]|%(?:\(\w+\))?[-+0-9.]*[sdif]")
    _AR_NUM = _ar_re.compile(r"([-+]?\d+(?:[.,:/]\d+)*%?)")
    _ar_seg = {}    # قطعة من نص فيه وسوم أو أسطر -> ترجمتها
    _ar_forms = []  # (أحرف القالب، تعبيره، ترجمته): «Price: [price]»
    _ar_form_of = {}

    def _ar_letters(s):
        return sum(1 for ch in s if ch.isalpha())

    def _ar_add_form(k, v):
        lit = _ar_letters(_AR_SLOT.sub("", k))
        if len(k) > 120 or lit < 2 or sorted(_AR_SLOT.findall(k)) != sorted(_AR_SLOT.findall(v)):
            return
        out, at = "", 0
        for m in _AR_SLOT.finditer(k):
            out += _ar_re.escape(k[at:m.start()]) + "(.+?)"
            at = m.end()
        # قالب قصير («[a] of [b]») للأرقام وحدها: وإلا طابق كل جملة فيها of
        _ar_forms.append((lit, _ar_re.compile("^" + out + _ar_re.escape(k[at:]) + "$"), k, v))

    def _ar_index():
        for k, v in list(_ar_map.items()):
            if not isinstance(v, _ar_text) or k[:1] in (u"\x01", u"\x02") or "{{" in k or "%%" in k:
                continue
            a, b = _AR_CUT.split(k), _AR_CUT.split(v)
            if a[1::2] != b[1::2]:
                continue
            for x, y in zip(a[0::2], b[0::2]):
                x, y = x.strip(), y.strip()
                if not y or not _ar_letters(x):
                    continue
                if x != k:
                    _ar_seg.setdefault(x, y)
                if "[" in x or "%" in x:
                    _ar_add_form(x, y)
        _ar_forms.sort(key=lambda f: -f[0])
    try:
        _ar_index()
    except Exception as _e:
        _ar_fail("index", _e)

    def _ar_look(s):
        # ترجمة محفوظة لهذه القطعة نفسها، وتبقى المسافات حولها كما هي
        core = s.strip()
        if not core:
            return None
        t = _ar_tr(core, False)
        if t is core or t == core:
            t = _ar_seg.get(core)
        if not t:
            return None
        i = s.index(core)
        return s[:i] + _ar_clean(t).strip() + s[i + len(core):]

    def _ar_ask(s):
        if isinstance(s, _ar_text) and s not in _ar_pending and _ar_ui_ok(s) \
                and _ar_req is not None and _ar_time.time() >= _ar_state["down"]:
            _ar_pending.add(s)
            _ar_spawn(_ar_bg, s)

    def _ar_form(s):
        if s not in _ar_form_of:
            if len(_ar_form_of) > 4000:
                _ar_form_of.clear()
            _ar_form_of[s] = None
            for lit, rx, k, v in _ar_forms:
                m = rx.match(s)
                if m and (lit > 3 or not any(_ar_letters(x) for x in m.groups())):
                    _ar_form_of[s] = (k, v, m.groups())
                    break
        hit = _ar_form_of[s]
        if hit is None:
            return None
        k, v, vals = hit
        left = list(zip(_AR_SLOT.findall(k), vals))

        def _put(m):
            i = [x[0] for x in left].index(m.group(0))
            x = left.pop(i)[1]
            t = _ar_look(x)
            if t is None and _ar_letters(x):
                _ar_ask(x)
            return t or x
        return _ar_clean(_AR_SLOT.sub(_put, v))

    def _ar_screen(s):
        t = _ar_look(s)
        if t is None and _ar_forms:
            core = s.strip()
            t = _ar_form(core)
            if t is not None:
                i = s.index(core)
                t = s[:i] + t + s[i + len(core):]
        if t is None and _AR_NUM.search(s):  # «Discount: 3» وفي الكود "Discount: " + str(n)
            parts = [x if i % 2 or not _ar_letters(x) else _ar_look(x) for i, x in enumerate(_AR_NUM.split(s))]
            if None not in parts:
                t = "".join(parts)
        return t

    _ar_old_rep = config.replace_text
    def _ar_rep(s):
        # ما لا ترجمة له يُترجم في الخلفية ثم تُحدَّث الشاشة
        if _ar_old_rep is not None:
            s = _ar_old_rep(s)
        try:
            if not isinstance(s, _ar_text) or not _ar_letters(s):
                return s
            t = _ar_screen(s)
            if t is not None:
                return t
            _ar_ask(s)
        except Exception as _e:
            _ar_fail("replace", _e)
        return s
    config.replace_text = _ar_rep
    # </screens>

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

    # <laam_alef>
    # ترتيب العربية في Ren'Py 7 والأقدم يضع بعد كل لام-ألف (لا، إلا، الأب) الرمز U+FEFF، ولا يوجد في الخطوط: مربع (Loren)
    try:
        import renpy.text.text as _ar_tt
        _ar_old_vis = getattr(_ar_tt, "log2vis", None)

        def _ar_log2vis(*a, **k):
            r = _ar_old_vis(*a, **k)
            if isinstance(r, tuple) and r and isinstance(r[0], _ar_text):
                r = (r[0].replace(u"\ufeff", u""),) + r[1:]
            return r
        if _ar_old_vis is not None:
            _ar_tt.log2vis = _ar_log2vis
    except Exception as _e:
        _ar_diag("log2vis: %r" % (_e,))
    # </laam_alef>

    # <segments>
    # Ren'Py يرتّب كل مقطع بين الوسوم وحده ثم يرصّ المقاطع من اليسار، ولا يعكسها في الفقرة العربية (وإن قال تعليقه ذلك):
    # «الكمية: {color}2{/color}» ظهرت «2الكمية:» في متجر Loren. أُصلح في 7.8 و8.3، لكنهما يعكسان الإنجليزي أيضاً.
    # نرتّب المقاطع نحن، وما ليس عربياً متجاوراً يبقى بترتيبه
    def _ar_segments(p, log2vis, rtl, unmap=None):  # unmap: ما تفعله 7.8 بعد log2vis حين يشكّل harfbuzz الحروف
        runs = []
        for ts, s in p:
            ar = _ar_is_ar(s)
            if runs and not ar and not runs[-1][0]:
                runs[-1][1].append((ts, s))
            else:
                runs.append((ar, [(ts, s)]))
        out = []
        for ar, segs in reversed(runs):
            if len(segs) == 1:
                ts, s = segs[0]
                s = log2vis(s, rtl)[0]
                if unmap and getattr(ts, "shaper", "") == "harfbuzz":
                    s = unmap(s)
                segs = [(ts, s)]
            out.extend(segs)
        return out

    try:
        _ar_old_par = _ar_tt.Layout.rtl_paragraph
        _ar_unmap = getattr(getattr(renpy.text, "extras", None), "unmap_arabic_presentation_forms", None)

        def _ar_par(self, p):
            try:  # {w} و{p}: مكان التوقف يُحسب بترتيب المقاطع، فتبقى كما هي
                if len(p) > 1 and any(_ar_is_ar(s) for _ts, s in p) and self.start_segment is None \
                        and self.end_segment is None and all(isinstance(s, _ar_text) for _ts, s in p):
                    return _ar_segments(p, _ar_tt.log2vis, _ar_tt.RTL, _ar_unmap), True
            except Exception as _e:
                _ar_diag("segments: %r" % (_e,))
            return _ar_old_par(self, p)
        _ar_tt.Layout.rtl_paragraph = _ar_par

        # ونص عربي من أسطر (بطاقة سلاح، وصف) تبدأ أسطره كلها من يمينه، ومكانه على الشاشة لا يتغير
        _ar_old_align = _ar_tt.textsupport.align_and_justify

        def _ar_align(lines, width, text_align, justify):
            try:
                if text_align == 0.0 and len(lines) > 1 and any(
                        _AR_AR.match(u"%c" % g.character) for _l in lines for g in _l.glyphs):
                    text_align = 1.0
            except Exception as _e:
                _ar_diag("align: %r" % (_e,))
            return _ar_old_align(lines, width, text_align, justify)
        _ar_tt.textsupport.align_and_justify = _ar_align
    except Exception as _e:
        _ar_diag("segments: %r" % (_e,))
    # </segments>

    # <fontgroup>
    # خط الحوار في بعض الألعاب «مجموعة خطوط» (FontGroup): خط للحروف اللاتينية والمسافة وخط لغيرها. Ren'Py يقطّع
    # الجملة عند كل تغيّر خط ثم يرتّب العربية داخل كل قطعة وحدها، فتصير كل كلمة قطعة: الكلمات بترتيب مقلوب
    # والمسافات تضيع (تقرير My Futa Family). النص الذي فيه عربية يأخذ خطنا قطعةً واحدة.
    def _ar_fontgroup_whole():
        try:
            import renpy.text.font as _ar_fm
            _fg = _ar_fm.FontGroup
            if getattr(_fg, "_ar_whole", False):
                return
            _old_seg = _fg.segment

            def _seg(self, s):
                if _AR_AR.search(s):
                    yield _AR_FONT, s
                    return
                for _x in _old_seg(self, s):
                    yield _x
            _fg.segment = _seg
            _fg._ar_whole = True
        except Exception as _e:
            _ar_diag("font group: %r" % (_e,))
    _ar_fontgroup_whole()
    # </fontgroup>

    class _ArFontMap(dict):
        _skip = ("icon", "awesome", "symbol", "emoji", "material", "glyph", "dingbat", "webding", "wingding")

        def _low(self, fn):
            try:
                return (fn if isinstance(fn, _ar_text) else repr(fn)).lower()
            except Exception:
                return None

        def _map(self, key):
            game = dict.__getitem__(self, key) if dict.__contains__(self, key) else None
            try:
                fn, bold, italics = key
            except Exception:
                return game
            low = self._low(fn)
            if low is None or "arabizer_font" in low or any(x in low for x in self._skip):
                return game
            if game is not None:
                # اللعبة تربط {i} أو {b} بملف خط آخر (مثل SourceHanSans-Italic) بلا حروف عربية: مربعات مكان
                # الكلمات المائلة (Summertime Saga). نبقي ربطها للأيقونات فقط، وغيرها بخطنا مائلاً أو عريضاً
                try:
                    gfn, gbold, gital = game
                except Exception:
                    return game
                glow = self._low(gfn)
                if glow is None or "arabizer_font" in glow or any(x in glow for x in self._skip):
                    return game
                bold, italics = bool(bold or gbold), bool(italics or gital)
            elif "dejavu" in low and _AR_FONT.startswith("DejaVu"):
                return None
            _ar_diag("font: %r bold=%r italic=%r -> %s" % (fn, bold, italics, _AR_FONT_B if bold else _AR_FONT))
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
    def _ar_plate_drawn():
        # لوحة الاسم مرسومة داخل صورة الصندوق (Shackles of Ellswyn)؟ نقارن مكان الاسم بالجهة المقابلة:
        # إن اختلفا فالصندوق غير متماثل، ونقل الاسم وحده يخرجه من لوحته
        try:
            _g = globals().get("gui")
            _nx, _ny = getattr(_g, "name_xpos", None), getattr(_g, "name_ypos", 0)
            _th = getattr(_g, "textbox_height", None)
            if not (isinstance(_nx, int) and isinstance(_ny, int) and isinstance(_th, int)):
                return False
            try:
                import pygame_sdl2 as _pg
            except ImportError:
                import pygame as _pg
            _f = renpy.file("gui/textbox.png")
            try:
                _im = _pg.image.load(_f, "textbox.png")
            finally:
                _f.close()
            _w, _h = _im.get_size()
            if _w != config.screen_width:
                return False
            _al = float(getattr(_g, "name_xalign", 0.0) or 0.0)
            _x0 = int(_nx - _al * 200)
            _y0 = _h - _th + _ny  # الصندوق ملتصق بأسفل صورته
            _sz = getattr(_g, "name_text_size", 30)
            _all = _dif = 0
            for _y in range(max(0, _y0), min(_h, _y0 + int(_sz * 1.2)), 4):
                for _x in range(max(0, _x0), min(_w, _x0 + 200), 8):
                    _a, _b = _im.get_at((_x, _y)), _im.get_at((_w - 1 - _x, _y))
                    _all += 1
                    _ca = [_a[_i] * _a[3] // 255 for _i in range(3)] + [_a[3]]
                    _cb = [_b[_i] * _b[3] // 255 for _i in range(3)] + [_b[3]]
                    if _a[3] > 100 and max(abs(_ca[_i] - _cb[_i]) for _i in range(4)) > 60:
                        _dif += 1
            _ar_diag("name plate: %d/%d differ" % (_dif, _all))
            return _all > 0 and _dif * 2 > _all
        except Exception as _e:
            _ar_diag("name plate: %r" % (_e,))
            return False
    _ar_plate = _ar_plate_drawn()

    def _ar_say_view():
        # شاشة الحوار تضع النص داخل viewport (Lust in suburbs)؟ يعيد عرض النص المرئي فيه، وإلا None.
        # فرض gui.dialogue_width هناك أعرض من المرئي بشريط التمرير، فيُقص أول حرف من كل سطر
        _g = globals()
        try:
            _root = renpy.display.screen.get_screen_variant("say").ast
        except Exception:
            _root = None
        if _root is None:
            return None

        def _kw(_node):
            try:
                return dict(_it[:2] for _it in getattr(_node, "keyword", None) or [])
            except Exception:
                return {}

        def _value(_v):
            try:
                return eval(_v, _g) if hasattr(_v, "strip") else _v
            except Exception:  # متغير داخل الشاشة نفسها
                return None

        def _find(_node, _vp, _deep):
            if _node is None or _deep > 60:
                return None
            _k = _kw(_node)
            if "id" in _k and _value(_k["id"]) == "what":
                return (_k, _vp)
            _nm = getattr(_node, "name", None) or getattr(getattr(_node, "displayable", None), "__name__", "")
            if _nm in ("viewport", "sl2viewport"):
                _vp = _k
            _kids = list(getattr(_node, "children", None) or [])
            for _en in getattr(_node, "entries", None) or []:  # if / showif
                _kids.append(_en[1])
            for _c in _kids:
                _r = _find(_c, _vp, _deep + 1)
                if _r is not None:
                    return _r
            return None

        def _width(_k):
            for _p in ("xsize", "xmaximum"):
                _v = _value(_k[_p]) if _p in _k else None
                if isinstance(_v, int) and _v > 0:
                    return _v
            return None
        _hit = _find(_root, None, 0)
        if _hit is None or _hit[1] is None:
            return None
        _gui = _g.get("gui")
        _bar = getattr(_gui, "scrollbar_size", None)
        _bar = _bar if isinstance(_bar, int) and _bar > 0 else 12
        _seen = _width(_hit[1])
        if _seen is not None and "scrollbars" in _hit[1]:
            _seen -= _bar
        _own = _width(_hit[0])
        if _own is None and _seen is None:
            _dw = getattr(_gui, "dialogue_width", None)
            return _dw - _bar if isinstance(_dw, int) and _dw > _bar else None
        return min(_v for _v in (_own, _seen) if _v is not None)

    def _ar_box():
        # صندوق نص الحوار: (مكانه، عرضه)، وNone لما لا يُعرف. داخل viewport لا مكان له: يحدده الـ viewport
        _gui = globals().get("gui")
        _dx, _dw = getattr(_gui, "dialogue_xpos", None), getattr(_gui, "dialogue_width", None)
        try:
            _vw = _ar_say_view()
        except Exception as _e:
            _ar_diag("say view: %r" % (_e,))
            _vw = None
        if _vw and _vw <= config.screen_width:
            return None, _vw
        if isinstance(_dx, int) and isinstance(_dw, int) and _dw > 0 and 0 <= _dx and _dx + _dw <= config.screen_width:
            return _dx, _dw
        return None, None
    _ar_box_x, _ar_box_w = _ar_box()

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
            if _ar_box_w:
                _st.min_width = _ar_box_w  # المحاذاة داخل النص نفسه تعتمد على هذه لا على xminimum
                _st.xminimum = _ar_box_w  # عرض الصندوق كاملاً ليظهر النص من اليمين دون أن يتحرك الصندوق
        except Exception:
            pass
        for _n in ("nvl_dialogue", "history_text"):
            try:
                getattr(style, _n).text_align = 1.0
            except Exception:
                pass
    def _ar_name_right():
        # شاشة حوار بلا «id "namebox"» (كثير من ألعاب Ren'Py 7): مكان الاسم لا يُمرَّر مع الجملة، فنضعه في النمط
        try:
            _g = globals().get("gui")
            _nx, _sw = getattr(_g, "name_xpos", None), config.screen_width
            if isinstance(_nx, int) and 0 <= _nx < _sw and not _ar_plate \
                    and "namebox" not in (getattr(config, "character_id_prefixes", None) or []):
                style.namebox.xpos = _sw - _nx
                style.namebox.xanchor = 1.0 - float(getattr(_g, "name_xalign", 0.0) or 0.0)
        except Exception as _e:
            _ar_diag("name right: %r" % (_e,))
    try:  # جمل «style namebox:» في اللعبة تُطبَّق بعد كل init، فما نضعه الآن تمحوه. هذه تُستدعى بعدها
        config.change_language_callbacks.append(_ar_name_right)
    except Exception:
        pass
    def _ar_rtl_chars():
        # خصائص النص تُمرَّر لكل شخصية مباشرة: تعمل حتى لو حدّدت شاشة الحوار موضع النص بنفسها
        _g = globals()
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
                if _ar_box_w and getattr(_c, "mode", None) != "nvl" and type(_c).__name__ != "NVLCharacter":
                    _c.what_args["xminimum"] = _ar_box_w
                    _c.what_args["min_width"] = _ar_box_w
                    _c.what_args["xmaximum"] = _ar_box_w
                _n += 1
            except Exception:
                pass
        _ar_diag("rtl layout: %d characters, dialogue_xpos=%r width=%r name_xpos=%r screen=%r" % (
            _n, _ar_box_x, _ar_box_w, getattr(globals().get("gui"), "name_xpos", None), config.screen_width))
    try:
        _ar_rtl_layout()
    except Exception:
        pass
    def _ar_takes_kwargs(f):
        try:
            import inspect
            f = getattr(f, "__call__", f) if not (inspect.isfunction(f) or inspect.ismethod(f)) else f
            try:
                return inspect.getfullargspec(f).varkw is not None
            except AttributeError:  # Python 2 (Ren'Py 7 وما قبله)
                return inspect.getargspec(f).keywords is not None
        except Exception:
            return False
    def _ar_fill_box():
        # الحوار واسم المتحدث يملآن العرض المتاح لهما داخل صندوق اللعبة عند الرسم، فتبدأ العربية من حافته اليمنى مهما كان تصميمه
        import renpy.text.text as _tt
        _old = _tt.Text.render

        def _render(self, width, height, st, at):
            try:
                _par = self.style.parent or ("",)
                _x = self.style.xpos
                _mid = _par[0] == "say_label" and (self.style.text_align or (type(_x) is float and _x))  # اسم وسّطته اللعبة في لوحته
                if _par[0] in ("say_dialogue", "say_thought", "say_label") and (not _mid or hasattr(self, "_ar_w")):
                    # نص بمكان ثابت: يبقى مثل بُعده عن اليسار فراغاً في اليمين
                    _w = width - 2 * _x if type(_x) is int and _x > 0 else width
                    _m = self.style.xmaximum
                    _w = min(_w, _m) if type(_m) is int and _m > 0 else _w
                    if 0 < _w <= config.screen_width and getattr(self, "_ar_w", None) != int(_w):
                        self._ar_w = int(_w)
                        _st = self.style.copy()  # النمط بعد أول قراءة لا يقبل قيمة جديدة
                        _st.min_width = int(_w)
                        _st.text_align = 1.0
                        try:  # 8.1+
                            _st.textalign = 1.0
                        except Exception:
                            pass
                        _st.set_prefix(self.style.prefix)
                        self.style = _st
                        self.kill_layout()
            except Exception as _e:
                _ar_diag("fill box: %r" % (_e,))
            return _old(self, width, height, st, at)
        _tt.Text.render = _render
    def _ar_install_say_cb():
        # عند كل جملة حوار: نمرر خصائص الاتجاه مع الجملة نفسها (تعمل مهما كانت طريقة تعريف الشخصيات)
        _sw = config.screen_width
        try:
            _gui = gui
        except NameError:  # Ren'Py قبل 6.99.12 (مثل Loren) بلا كائن gui: نحسب عرض الحوار من النمط نفسه
            _gui = None
        _nx = getattr(_gui, "name_xpos", None)
        _extra = {"what_text_align": 1.0}
        try:  # Ren'Py 8.1+ سمّاها textalign (والاسم القديم قد لا يغلب نمط اللعبة)
            style.default.textalign
            _extra["what_textalign"] = 1.0
            del _extra["what_text_align"]
        except Exception:
            pass
        if _ar_box_w:
            # نبقي صندوق النص في مكانه الأصلي بعرضه كاملاً، ونحاذي النص لليمين داخله:
            # لا يخرج النص عن الشاشة مهما كان تصميم نافذة الحوار
            if _ar_box_x is not None:
                _extra["what_xpos"] = _ar_box_x
                _extra["what_xanchor"] = 0.0
            _extra["what_xminimum"] = _ar_box_w
            _extra["what_min_width"] = _ar_box_w  # Ren'Py يحاذي أسطر النص ضمنها؛ بدونها تبقى الجملة القصيرة يساراً
            _extra["what_xmaximum"] = _ar_box_w
        if isinstance(_nx, int) and 0 <= _nx < _sw and not _ar_plate and "namebox" in (getattr(config, "character_id_prefixes", None) or []):
            _extra["namebox_xpos"] = _sw - _nx
            _extra["namebox_xanchor"] = 1.0 - float(getattr(_gui, "name_xalign", 0.0) or 0.0)
        _by_call, _prev = True, None
        try:
            _prev = config.say_arguments_callback
        except Exception:  # Ren'Py القديم (6.99.10) بلا هذا المتغير: كان الخطأ يوقف بقية الإعداد فتخرج الجملة عن الشاشة
            _by_call = False

        def _ar_say_args(who, *args, **kwargs):
            if _prev is not None:
                args, kwargs = _prev(who, *args, **kwargs)
                args = tuple(args)
            if who is not None and getattr(who, "name", None) in ("centered", "vcentered"):
                return args, kwargs
            if who is not None and not hasattr(who, "what_args") and not _ar_takes_kwargs(who):
                # «شخصية» هي دالة من اللعبة بلا **kwargs (تقرير Seeds of Chaos: sv() got an unexpected keyword
                # argument 'what_text_align' فتوقفت اللعبة عند أول جملة): لا نمرر لها شيئاً
                return args, kwargs
            _nvl = False
            try:  # شخصيات NVL (ومنها رسائل الهاتف في إطار Nighten PhoneTexting): موضع صندوق الحوار وعرضه
                # لا يخصّانها — كانا يدفعان النص خارج فقاعة الرسالة فتظهر فارغة
                _nvl = getattr(who, "mode", None) == "nvl" or getattr(who, "screen", "say") not in ("say", None) or \
                    type(who).__name__ == "NVLCharacter"
            except Exception:
                pass
            for _kk, _vv in _extra.items():
                if _nvl and _kk in ("what_xpos", "what_xanchor", "what_xminimum", "what_min_width", "what_xmaximum"):
                    continue
                kwargs.setdefault(_kk, _vv)
            return args, kwargs
        if _by_call:
            config.say_arguments_callback = _ar_say_args
        try:
            _sz = None
            try:
                _sz = style.say_dialogue.size
            except Exception:
                pass
            if not isinstance(_sz, int):
                _sz = getattr(_gui, "text_size", 22)
            _ww = _ar_box_w or getattr(_gui, "dialogue_width", None)
            if not (isinstance(_ww, int) and _ww > 0):
                # بلا gui: أقصى عرض للحوار من النمط، وإلا 80% من الشاشة (التقسيم المبكر قليلاً لا يضر،
                # أما ترك Ren'Py يقسم النص العربي فيقلب ترتيب الأسطر)
                _xm = None
                try:
                    _xm = style.say_dialogue.xmaximum
                except Exception:
                    pass
                _ww = _xm if isinstance(_xm, int) and 0 < _xm <= _sw else int(_sw * 0.8)
            if isinstance(_sz, int) and _sz > 0:
                _ar_wrap_n[0] = int(_ww / (_sz * 0.6))
            _ar_wrap_w[0] = _ww
            if not _ar_box_w:
                # لعبة بلا gui (Loren، وما بُني مثلها على نسخ أحدث): لا نعرف عرض صندوقها إلا عند الرسم. وRen'Py يقسم الأسطر
                # العربية بذلك العرض وبترتيبها الصحيح (6.99 إلى 8.3)، فلا نقسمها بتقدير إلا إن كنا نحن من يعكس الحروف
                _ar_fill_box()
                _ar_wrap_auto[0] = True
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


def renpy_script_text(font="DejaVuSans.ttf", bold="DejaVuSans-Bold.ttf"):
    return (RENPY_SCRIPT.replace("@PORT@", str(LIVE_PORT)).replace("@FONTB@", bold).replace("@FONT@", font)
            .replace("@GENDER@", "|".join(sorted(_GENDER_WORDS))).replace("@VER@", VERSION).replace("@FONTS@", ""))


def live_tr_on(root):
    """الترجمة الاحتياطية أثناء اللعب مفعّلة لهذه اللعبة؟ (تُطفأ من قائمة اللعبة)."""
    return (lib_get(root) or {}).get("live_tr", True) is not False


def live_apply_flag(root, log=print):
    """يطبّق تشغيل/إيقاف الترجمة أثناء اللعب على ملفات الربط داخل اللعبة (Unity / Ren'Py / RPG Maker MV-MZ):
    الإيقاف = توجيهها لمنفذ مغلق فتبقى الترجمات المحفوظة وتُعرض النصوص الجديدة كما هي."""
    port = LIVE_PORT if live_tr_on(root) else 1
    root = os.path.abspath(root)
    n = 0
    targets = {"Arabizer_Live.js": r"(var PORT = )\d+", "zz_arabizer.rpy": r"(127\.0\.0\.1:)\d+",
               "AutoTranslatorConfig.ini": r"(127\.0\.0\.1:)\d+", "arabizer_live.gd": r"(const PORT = )\d+",
               "main.lua": r"(local PORT = )\d+", WOLF_LIVE_INI: r"(port=)\d+"}
    for dp, dns, fns in os.walk(root):
        if os.path.relpath(dp, root).count(os.sep) >= 8:
            dns[:] = []
        dns[:] = [d for d in dns if d not in (BACKUP_DIR, "__pycache__", "saves", "cache", "Translation")]
        for fn in fns:
            rx = targets.get(fn)
            if not rx or (fn == "main.lua" and os.path.basename(os.path.dirname(dp)) != "ArabizerLive"):
                continue
            fp = os.path.join(dp, fn)
            try:
                t = open(fp, encoding="utf-8", errors="replace").read()
                t2 = re.sub(rx, lambda m: m.group(1) + str(port), t)
                if t2 != t:
                    with open(fp, "w", encoding="utf-8") as f:
                        f.write(t2)
                    n += 1
                if fn == WOLF_LIVE_INI:
                    wolf_live_reset(dp)
            except OSError as ex:
                log("تعذر تعديل %s: %s" % (fn, ex))
    return n


def renpy_upgrade_all(log=print):
    """يحدّث ملف التفعيل داخل كل ألعاب Ren'Py في المكتبة إن كان قديماً."""
    n = 0
    for e in sorted(lib_load(), key=lambda x: -(x.get("last_played") or 0)):  # ما تلعبه الآن أولاً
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
            files_fixed_mark([_game_cache_path(g), os.path.join(g, "arabizer_ar.json")])
            if not live_tr_on(e["path"]):
                live_apply_flag(e["path"], log)
            n += 1
        except Exception as ex:  # noqa
            log("تعذر تحديث %s: %s" % (e.get("name"), ex))
    return n


_RPY_INTERP = re.compile(r"(?<!\[)\[(?!\[)[^\[\]\n]+\]")  # [[ حرفية في Ren'Py وليست كوداً
_RPY_TAG = re.compile(r"(?<!\{)\{(?!\{)[^{}\n]*\}")


