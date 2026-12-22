# @arabizer-part indent=0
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
    h = java_tr_handler(path)  # نصوص لعبة libGDX المستخرجة من ‎.jar‎ (لها صيغها الخاصة)
    if h:
        return h
    base = os.path.basename(path)
    ext = os.path.splitext(base)[1].lower()
    if ext in (".tscn", ".tres", ".dtl", ".dialogue"):
        return GodotTextHandler()
    if ext == ".locres":
        return LocresHandler()
    if ext == ".mps" or base in ("CommonEvent.dat",) + WOLF_DB_FILES:
        try:
            with open(path, "rb") as fh:
                head = fh.read(16)
        except OSError:
            return None
        if head[:6] == WOLF_MAGIC or head[10:16] == b"WOLFM\0":
            return WolfHandler()
        return None
    if ext == ".json" and is_cocos_json(path):
        return CocosJsonHandler()
    if ext == ".json" and _vnjson_root(path):
        return VnJsonHandler(names=base in ("characters.json", "items.json") or
                             os.path.basename(os.path.dirname(path)) in ("characters", "items"))
    if base == "project.json" and is_pgm_project(path):
        return PgmmvHandler()
    if base in ("data.json", "data.js") and _construct_data(path):
        return ConstructDataHandler()
    if base == "c3runtime.js":
        return ConstructJsHandler()
    if ext in (".love", ".exe") and _love_archive(path):
        return LoveHandler()
    if ext == ".lua":
        return LuaHandler()
    if ext == ".ain":
        return System4Handler()
    if base.lower() in GM_NAMES:
        try:
            with open(path, "rb") as fh:
                if fh.read(4) == b"FORM":
                    return GameMakerHandler()
        except OSError:
            return None
    if ext in (".json", ".js") and is_ink_file(path):
        return InkHandler()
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
        if _is_lamb_html(path):
            return LambHandler()
        return TwineHandler() if is_twine_html(path) else None
    if ext in (".js", ".cjs") and os.path.basename(path) not in ELECTRON_SKIP and (
            "/resources/app/js/" in path.replace(os.sep, "/") or
            ("/resources/app/game/" in path.replace(os.sep, "/") and os.path.basename(path) in ELECTRON_GAME_TEXT)):
        return ElectronJsHandler()  # نصوص لعبة Electron
    if ext == ".js" and (os.path.basename(path).startswith("merged_") or "/chapters/" in path.replace(os.sep, "/")):
        return LambHandler()
    if ext == ".ks":
        return TyranoHandler()
    if ext == ".artemis":
        return ArtemisHandler()
    if ext in (".qsp", ".gam"):
        return QspHandler()
    if ext in (".ini", ".properties", ".cfg", ".lang"):
        return KvHandler()
    if ext == ".txt" and os.path.basename(os.path.dirname(path)) == "scenes" and \
            cs_scenes_dir(os.path.dirname(os.path.dirname(path))):  # ChoiceScript: scenes/startup.txt فيه *create
        return ChoiceScriptHandler()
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


