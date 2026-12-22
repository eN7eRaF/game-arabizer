# @arabizer-part indent=0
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
# مفاتيح قيمها أسماء أصول أو معرّفات، لا نصوص تُعرض
JSON_ASSET_KEY = re.compile(r"(^|_)(id|key|path|file|image|icon|sprite|sound|audio|font|url|guid|type|bg\d*|bgm|bgs|se|"
                            r"voice|music|anim|animation|frames?|scene|label|jump|face|pose|expr|expression|emotion|"
                            r"chara?|character)s?$", re.I)


def json_id_keys(data, min_count=4, many=False):
    """مفاتيح تتكرر قيمها القصيرة بلا مسافات (معرّفات: الشخصية، تعبير الوجه، المتحدث…): ترجمتها تُفقد اللعبة صورها
    (تقرير My Shrine Maiden Sister: «f»: «innocence» ← «البراءة»، و«c»: «s» ← «د»، فظهرت عينا الشخصية وحدهما)."""
    vals = {}

    def walk(n):
        if isinstance(n, dict):
            for k, v in n.items():
                if isinstance(v, str):
                    if not has_arabic(v):  # ترجمة سابقة في ملف مُعرَّب لا تحكم على المفتاح («في حيرة»)
                        vals.setdefault(k, []).append(v)
                else:
                    walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    for d in (data if many else [data]):
        walk(d)
    out = set()
    for k, vs in vals.items():
        if len(vs) < min_count:
            continue
        if all(v and len(v) <= 32 and not re.search(r"\s", v) for v in vs) and len(set(vs)) <= len(vs) * 0.5:
            out.add(k)
    return frozenset(out)

_JSON_DIR_IDS = {}
# في مفتاح معرّفات: «Saya» اسم يظهر للاعب فيُترجم، و«user» و«innocence» و«s» رموز تبقى كما هي
_JSON_SHOWN_NAME = re.compile(r"[A-Z][a-z'.\-]{2,}$")  # «Saya» لا «BGM» ولا «LoopSound»


def json_story_names(data, many=False):
    """الكلمات التي تبدأ بحرف كبير داخل جمل القصة: قيمة مفتاح رموز منها («Saya») اسم يظهر للاعب فيُترجم،
    وما لا تذكره القصة («Voice» اسم قناة صوت) رمز يبقى كما هو."""
    out = set()

    def walk(n):
        if isinstance(n, str):
            if " " in n:
                out.update(re.findall(r"\b[A-Z][a-z'\-]{2,}\b", n))
        elif isinstance(n, dict):
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    for d in (data if many else [data]):
        walk(d)
    return out


def json_dir_id_keys(path, data):
    """المعرّفات من كل ملفات JSON في المجلد معاً: ملف واحد قد لا يكفي (تقرير My Shrine Maiden Sister الثاني:
    «f» و«c» اكتُشفا في ملف دون آخر، فتُرجما هناك وظهرت شخصيتان متداخلتان)."""
    d = os.path.dirname(os.path.abspath(path))
    try:
        names = sorted(n for n in os.listdir(d) if n.lower().endswith(".json"))[:400]
    except OSError:
        names = []
    sig = []
    for n in names:
        try:
            st = os.stat(os.path.join(d, n))
            sig.append((n, st.st_size, st.st_mtime_ns))
        except OSError:
            pass
    sig = tuple(sig)  # ملفات المجلد تغيّرت (ملف جديد، أو استرجاع الأصل): الحكم يُعاد
    if _JSON_DIR_IDS.get(d, (None,))[0] != sig:
        sets = []
        for n in names:
            f = os.path.join(d, n)
            try:
                if os.path.getsize(f) > 4 << 20:
                    continue
                sets.append(json.loads(_read_text(f)[0]))
            except Exception:  # noqa
                continue
        _JSON_DIR_IDS[d] = (sig, json_id_keys(sets, many=True) if sets else frozenset(),
                            json_story_names(sets, many=True))
    return _JSON_DIR_IDS[d][1] | json_id_keys(data), _JSON_DIR_IDS[d][2] | json_story_names(data)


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

    _id_keys = frozenset()
    _story_names = frozenset()

    def want(self, parent, key, value, path):
        if isinstance(key, str) and JSON_ASSET_KEY.search(key):
            return False
        if key in self._id_keys and not (_JSON_SHOWN_NAME.match(value) and value in self._story_names):
            return False
        return looks_translatable(value)

    def _load(self, path):
        txt, bom = _read_text(path)
        data = json.loads(txt)
        if type(self) is JsonHandler:  # المشتقة (RPG Maker…) لها قواعدها
            self._id_keys, self._story_names = json_dir_id_keys(path, data)
        return data, txt, bom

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


