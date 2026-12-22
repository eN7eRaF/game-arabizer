# @arabizer-part indent=0
# ---------------- قصص الويب التفاعلية: ChoiceScript و ink (inkle) ----------------
# كلاهما يُعرض في المتصفح (NW.js / Electron) فيشكّل العربية بنفسه: النص يُكتب منطقياً (mode "none")
# ويُضاف للصفحة اتجاه من اليمين لليسار.

WEB_RTL_STYLE = ('<style id="arabizer-rtl">body{direction:rtl}#text,#main,#story,.story,p,li,label,button'
                 '{direction:rtl;text-align:right}</style>')


def web_rtl_inject(index_html, root, log=print):
    """يضيف اتجاه اليمين لليسار لصفحة اللعبة (مع نسخة احتياطية من الأصل). يعيد True إن عدّلها."""
    try:
        txt, bom = _read_text(index_html)
    except OSError:
        return False
    if 'id="arabizer-rtl"' in txt:
        return False
    i = txt.lower().find("</head>")
    if i < 0:
        i = txt.lower().find("<body")
    if i < 0:
        return False
    _backup_once(root, index_html)
    _write_text(index_html, txt[:i] + WEB_RTL_STYLE + txt[i:], bom)
    log("اتجاه الصفحة من اليمين لليسار: %s" % os.path.relpath(index_html, root))
    return True


# ---------- ChoiceScript (Choice of Games / Hosted Games) ----------
CS_CANDS = (("mygame",), ("web", "mygame"), (), ("resources", "app", "mygame"), ("resources", "app"),
            ("www", "mygame"))
# أوامر يتبعها نص يظهر للاعب
CS_TEXT_CMDS = ("page_break", "finish", "title", "link_button")
# أوامر يأتي بعد شرطها خيار «#نص»
CS_OPT_RE = re.compile(r"^(\s*\*(?:if|elseif|elsif|else|selectable_if|disable_reuse|hide_reuse|allow_reuse)\b[^#\n]*?#)(.*)$")
# كتل أسطرها المزاحة ليست نصاً للعرض (أسماء المشاهد، جدول الإحصاءات، الإنجازات)
CS_SKIP_BLOCKS = ("scene_list", "stat_chart", "achievement", "comment", "create_array", "params")


def cs_scenes_dir(f):
    for c in CS_CANDS:
        d = os.path.join(f, *(c + ("scenes",)))
        st = os.path.join(d, "startup.txt")
        if os.path.isfile(st):
            try:
                with open(st, encoding="utf-8", errors="replace") as fh:
                    head = fh.read(200000)
            except OSError:
                continue
            if re.search(r"(?m)^\s*\*(create|scene_list)\b", head):
                return d
    return None


def detect_choicescript(f, names):
    d = cs_scenes_dir(f)
    if not d:
        return None
    files = sorted(os.path.join(d, n) for n in os.listdir(d) if n.lower().endswith(".txt"))
    return {"engine": "choicescript", "label": ENGINE_PRESETS["choicescript"][0], "root": f, "files": files,
            "note": "", "scenes_dir": d}


def _cs_index(info):
    """صفحة اللعبة: index.html بجانب مجلد mygame أو داخله."""
    d = info.get("scenes_dir") or cs_scenes_dir(info["root"])
    if not d:
        return None
    for c in (os.path.dirname(os.path.dirname(d)), os.path.dirname(d)):
        p = os.path.join(c, "index.html")
        if os.path.isfile(p):
            return p
    return None


class ChoiceScriptHandler(Handler):
    """مشاهد ChoiceScript: كل سطر نثر نصٌّ، و«#» خيار، و«*» أمر (يُترك إلا ما يعرض نصاً).
    الإزاحة في أول السطر جزء من منطق اللعبة فتبقى كما هي حرفياً."""
    name = "ChoiceScript"

    def _items(self, txt):
        block = None  # (إزاحة أمر الكتلة) لتجاوز أسطرها المزاحة
        for i, line in enumerate(txt.splitlines()):
            s = line.strip()
            ind = len(line) - len(line.lstrip())
            if not s:
                continue
            if block is not None:
                if ind > block:
                    continue
                block = None
            if s.startswith("*"):
                cmd = re.match(r"\*(\w+)\s*(.*)$", s)
                if not cmd:
                    continue
                name, rest = cmd.group(1).lower(), cmd.group(2)
                if name in CS_SKIP_BLOCKS:
                    block = ind
                    continue
                if name in CS_TEXT_CMDS and rest.strip():
                    k = line.index(rest)
                    yield i, line[:k], rest, ""
                    continue
                m = CS_OPT_RE.match(line)
                if m and m.group(2).strip():
                    yield i, m.group(1), m.group(2), ""
                continue
            if s.startswith("#"):
                k = line.index("#") + 1
                yield i, line[:k], line[k:], ""
                continue
            yield i, line[:ind], s, ""

    def extract(self, path):
        txt, _ = _read_text(path)
        out = []
        for i, _pre, text, _ in self._items(txt):
            if looks_translatable(text.strip()) or (len(text.split()) > 1 and _has_words(text)):
                out.append((str(i), text.strip()))
        return out

    def write(self, path, out_path, tr):
        txt, bom = _read_text(path)
        nl = "\r\n" if "\r\n" in txt else "\n"
        lines = txt.splitlines()
        for i, pre, text, _ in list(self._items(txt)):
            t = tr.get(str(i))
            if t is None:
                continue
            lead = text[:len(text) - len(text.lstrip())]
            lines[i] = pre + lead + re.sub(r"\s*\n\s*", " ", t).strip()
        _write_text(out_path, nl.join(lines) + (nl if txt.endswith(("\n", "\r")) else ""), bom)


# ---------- ink (inkle) بنسخة الويب: القصة JSON داخل ملف js ----------
INK_MARK = '"inkVersion"'


def ink_story_files(f):
    """ملفات القصة المترجمة: ‎.js‎ أو ‎.json‎ فيها «inkVersion» (قالب Inky: <اسم>.js بجانب ink.js وmain.js)."""
    out = []
    for c in ((), ("resources", "app"), ("www",)):
        d = os.path.join(f, *c)
        if not os.path.isfile(os.path.join(d, "index.html")):
            continue
        for dp, ds, fs in os.walk(d):
            ds[:] = [x for x in ds if x not in ("node_modules", BACKUP_DIR) and not x.startswith(".")]
            if dp.count(os.sep) - d.count(os.sep) > 2:
                ds[:] = []
            for n in fs:
                if not n.lower().endswith((".js", ".json")) or n.lower() in ("ink.js", "ink-full.js", "main.js") \
                        or n.lower().endswith(".min.js"):
                    continue
                p = os.path.join(dp, n)
                try:
                    if os.path.getsize(p) > 60_000_000:
                        continue
                    with open(p, encoding="utf-8", errors="replace") as fh:
                        if INK_MARK in fh.read(4096):
                            out.append(p)
                except OSError:
                    pass
        if out:
            return d, sorted(out)
    return None, []


def detect_inkweb(f, names):
    d, files = ink_story_files(f)
    if not files:
        return None
    return {"engine": "inkweb", "label": ENGINE_PRESETS["inkweb"][0], "root": f, "files": files, "note": "",
            "web_dir": d}


def is_ink_file(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return INK_MARK in fh.read(4096)
    except OSError:
        return False


class InkHandler(Handler):
    """نصوص ink المترجمة: كل نص يُعرض يبدأ بـ «^» داخل قوائم المحتوى. ما حولها (الكود والمتغيرات) لا يُلمس."""
    name = "ink (inkle)"

    def _load(self, path):
        txt, bom = _read_text(path)
        a = txt.find("{")
        k = txt.find(INK_MARK)
        a = txt.rfind("{", 0, k + 1) if k >= 0 else a
        data, b = json.JSONDecoder().raw_decode(txt, a)
        return txt, bom, a, b, data

    def _walk(self, node, path):
        if isinstance(node, list):
            for i, v in enumerate(node):
                if isinstance(v, str):
                    if v.startswith("^") and v[1:].strip():
                        yield path + [i], v[1:]
                else:
                    yield from self._walk(v, path + [i])
        elif isinstance(node, dict):
            for k, v in node.items():
                if not isinstance(v, str):
                    yield from self._walk(v, path + [k])

    def extract(self, path):
        _, _, _, _, data = self._load(path)
        return [(json.dumps(p, ensure_ascii=False), v.strip()) for p, v in self._walk(data, [])
                if looks_translatable(v.strip()) or _has_words(v)]

    def write(self, path, out_path, tr):
        txt, bom, a, b, data = self._load(path)
        for p, v in list(self._walk(data, [])):
            t = tr.get(json.dumps(p, ensure_ascii=False))
            if t is None:
                continue
            node = data
            for k in p[:-1]:
                node = node[k]
            lead, trail = v[:len(v) - len(v.lstrip())], v[len(v.rstrip()):]
            node[p[-1]] = "^" + lead + re.sub(r"\s*\n\s*", " ", t).strip() + trail
        out = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        _write_text(out_path, txt[:a] + out + txt[b:], bom)
