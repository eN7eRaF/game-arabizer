# @arabizer-part indent=0
# =====================================================================
# محركات إضافية: Construct 2/3، Love2D (Lua)، RPG Maker 2000/2003 (عبر EasyRPG Player)
# =====================================================================

def _prose(s):
    """نص قصة/حوار لا معرّف: ثلاث كلمات فأكثر أو جملة منتهية بعلامة ترقيم، وفيه حروف صغيرة.
    (اسم حركة «Walk Left» أو طبقة «Layer 0» تقارن بها أحداث اللعبة: ترجمتها تعطّلها.)"""
    if not looks_translatable(s):
        return False
    t = s.strip()
    if not re.search(r"[a-z]", t) or re.search(r"[\\/]|\.(png|jpe?g|ogg|wav|mp3|webm|json|lua|ttf|otf)\b", t, re.I):
        return False
    words = re.findall(r"[A-Za-z']+", t)
    return len(words) >= 3 or (len(words) >= 1 and re.search(r"[.!?…:]\s*$", t) is not None and len(t) >= 4)


# ------------------------- Construct 2 / 3 -------------------------
def _construct_bases(f, names):
    bases = [f, os.path.join(f, "www"), os.path.join(f, "resources", "app"), os.path.join(f, "package.nw"),
             os.path.join(f, "Contents", "Resources", "app.nw")]
    for n in names:
        if n.endswith(".app"):
            bases += [os.path.join(f, n, "Contents", "Resources", "app.nw"),
                      os.path.join(f, n, "Contents", "Resources", "app")]
    return bases


def detect_construct(f, names):
    """Construct 3: data.json + scripts/c3runtime.js، Construct 2: data.js + c2runtime.js (المتصفح يشكّل العربية)."""
    files = []
    for b in _construct_bases(f, names):
        c3 = os.path.join(b, "scripts", "c3runtime.js")
        if os.path.isfile(os.path.join(b, "data.json")) and (os.path.isfile(c3) or os.path.isfile(os.path.join(b, "c3runtime.js"))):
            files.append(os.path.join(b, "data.json"))
            files += [p for p in (c3, os.path.join(b, "c3runtime.js")) if os.path.isfile(p)]
        elif os.path.isfile(os.path.join(b, "data.js")) and os.path.isfile(os.path.join(b, "c2runtime.js")):
            files.append(os.path.join(b, "data.js"))
    if not files:
        return None
    return {"engine": "construct", "label": ENGINE_PRESETS["construct"][0], "root": f, "files": files, "note": ""}


def _construct_data(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            return '"project"' in fh.read(64)
    except OSError:
        return False


class ConstructDataHandler(JsonHandler):
    """data.json / data.js: نصوص كائنات Text والعبارات المكتوبة في أحداث Construct 2."""
    name = "Construct"

    def want(self, parent, key, value, path):
        if isinstance(key, str) and re.search(r"(name|file|font|url|effect|anim|layer|sid)$", key, re.I):
            return False
        return _prose(value)


_JS_STR = re.compile(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'')


def _c3_js_unescape(raw, q='"'):
    if q == "'":
        raw = re.sub(r'(?<!\\)"', '\\"', raw.replace("\\'", "'"))
    try:
        return json.loads('"' + raw + '"')
    except ValueError:
        return None


class ConstructJsHandler(Handler):
    """c3runtime.js: العبارات النصية في أحداث Construct 3 مترجمة إلى دوال (self.C3_ExpressionFuncs)."""
    name = "Construct 3"

    @staticmethod
    def _span(txt):
        i = txt.find("C3_ExpressionFuncs")
        if i < 0:
            return None
        j = txt.find("[", i)
        if j < 0:
            return None
        depth, k, n = 0, j, len(txt)
        q = None
        while k < n:
            c = txt[k]
            if q:
                if c == "\\":
                    k += 2
                    continue
                if c == q:
                    q = None
            elif c in "\"'`":
                q = c
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    return j, k
            k += 1
        return None

    def _items(self, txt):
        sp = self._span(txt)
        if not sp:
            return []
        out = []
        for m in _JS_STR.finditer(txt, sp[0], sp[1]):
            dq = m.group(1) is not None
            s = _c3_js_unescape(m.group(1) if dq else m.group(2), '"' if dq else "'")
            if s and _prose(s):
                out.append((m.start(), m.end(), s))
        return out

    def extract(self, path):
        txt, _ = _read_text(path)
        return [("%d" % a, s) for a, _b, s in self._items(txt)]

    def write(self, path, out_path, tr):
        txt, bom = _read_text(path)
        parts, last = [], 0
        for a, b, _s in self._items(txt):
            k = "%d" % a
            if k in tr:
                parts.append(txt[last:a])
                parts.append(json.dumps(tr[k], ensure_ascii=False))
                last = b
        parts.append(txt[last:])
        _write_text(out_path, "".join(parts), bom)


# ------------------------- Love2D / Lua -------------------------
LOVE_FONT_FILE = "arabizer_ar.ttf"
LOVE_FONT_LUA = r'''-- أضافه معرّب الألعاب: خط عربي احتياطي لكل خطوط اللعبة (LÖVE لا يحوي حروفاً عربية)
local ok_g = love and love.graphics
if ok_g then
  local _new = love.graphics.newFont
  local function fb(f, size)
    if f and f.setFallbacks then
      local ok, ar = pcall(_new, "arabizer_ar.ttf", tonumber(size) or 12)
      if ok and ar then pcall(f.setFallbacks, f, ar) end
    end
    return f
  end
  love.graphics.newFont = function(a, b, ...)
    local f = _new(a, b, ...)
    return fb(f, type(a) == "number" and a or b)
  end
  love.graphics.setNewFont = function(...)
    local f = love.graphics.newFont(...)
    love.graphics.setFont(f)
    return f
  end
  pcall(function() love.graphics.setFont(love.graphics.newFont(12)) end)
end
'''


def _love_archive(path):
    """ملف ‎.love‎ أو تطبيق مدمج (love.exe + zip) فيه main.lua؟"""
    import zipfile
    try:
        if not zipfile.is_zipfile(path):
            return False
        with zipfile.ZipFile(path) as z:
            return "main.lua" in z.namelist()
    except Exception:  # noqa
        return False


def detect_love(f, names):
    files = []
    for n in names:
        p = os.path.join(f, n)
        if n.lower().endswith(".love") and _love_archive(p):
            files.append(p)
        elif n.endswith(".app"):
            res_ = os.path.join(p, "Contents", "Resources")
            try:
                files += [os.path.join(res_, x) for x in os.listdir(res_) if x.lower().endswith(".love")
                          and _love_archive(os.path.join(res_, x))]
            except OSError:
                pass
    if not files:
        for n in names:  # ويندوز: اللعبة مدمجة داخل love.exe (أرشيف zip ملصق بآخر الملف)
            p = os.path.join(f, n)
            if n.lower().endswith(".exe") and os.path.isfile(os.path.join(f, "love.dll")) and _love_archive(p):
                files.append(p)
    if not files and os.path.isfile(os.path.join(f, "main.lua")) and os.path.isfile(os.path.join(f, "conf.lua")):
        files = _walk_files(f, {".lua"}, skip=(BACKUP_DIR,))
    if not files:
        return None
    return {"engine": "love", "label": ENGINE_PRESETS["love"][0], "root": f, "files": sorted(files), "note": ""}


_LUA_TOKEN = re.compile(r'--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[(.*?)\]\2\]|"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'',
                        re.S)
_LUA_SKIP_BEFORE = re.compile(r"(require|newImage|newSource|newFont|newImageFont|newShader|newVideo|load|read|"
                              r"getInfo|exists|dofile|loadfile|setIdentity|newSpriteBatch|newQuad)\s*\(\s*$")


def _lua_unescape(s):
    out, i = [], 0
    esc = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'", "a": "\a", "b": "\b", "f": "\f", "v": "\v"}
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            d = s[i + 1]
            if d in esc:
                out.append(esc[d])
                i += 2
                continue
            m = re.match(r"\d{1,3}", s[i + 1:])
            if m:
                out.append(chr(int(m.group(0)) & 0xFF))
                i += 1 + len(m.group(0))
                continue
            return None  # \x \u \z…: نتركها كما هي
        out.append(c)
        i += 1
    return "".join(out)


def _lua_quote(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "") + '"'


def lua_strings(src):
    """[(بداية، نهاية، النص)] لنصوص Lua الصالحة للترجمة (بلا التعليقات ومسارات الملفات ومفاتيح الجداول)."""
    out = []
    for m in _LUA_TOKEN.finditer(src):
        if m.group(0).startswith("--"):
            continue
        if m.group(3) is not None:
            s = m.group(3)
        else:
            raw = m.group(4) if m.group(4) is not None else m.group(5)
            s = _lua_unescape(raw)
        if not s or not _prose(s):
            continue
        before = src[max(0, m.start() - 40):m.start()]
        if _LUA_SKIP_BEFORE.search(before) or re.search(r"\[\s*$", before) and re.match(r"\s*\]\s*=", src[m.end():]):
            continue
        out.append((m.start(), m.end(), s))
    return out


class LuaHandler(Handler):
    name = "Lua"

    def extract(self, path):
        txt, _ = _read_text(path)
        return [("%d" % a, s) for a, _b, s in lua_strings(txt)]

    def write(self, path, out_path, tr):
        txt, bom = _read_text(path)
        txt = _lua_apply(txt, tr)
        d = os.path.dirname(out_path)
        if os.path.basename(out_path) == "main.lua" and os.path.isfile(os.path.join(d, "conf.lua")):
            try:  # لعبة LÖVE مفكوكة: الخط العربي الاحتياطي بجانب main.lua
                font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, lambda *_: None)
                import shutil
                shutil.copy2(font, os.path.join(d, LOVE_FONT_FILE))
                _write_text(os.path.join(d, "arabizer_font.lua"), LOVE_FONT_LUA)
                _record_installed(d, [LOVE_FONT_FILE, "arabizer_font.lua"])
                txt = 'pcall(require, "arabizer_font")\n' + txt
            except Exception:  # noqa
                pass
        _write_text(out_path, txt, bom)


def _lua_apply(txt, tr):
    parts, last = [], 0
    for a, b, _s in lua_strings(txt):
        k = "%d" % a
        if k in tr:
            parts += [txt[last:a], _lua_quote(tr[k])]
            last = b
    parts.append(txt[last:])
    return "".join(parts)


class LoveHandler(Handler):
    """أرشيف ‎.love‎ (أو love.exe مدمج): نصوص ملفات Lua داخله، ويُضاف خط عربي احتياطي لكل خطوط اللعبة."""
    name = "Love2D"

    def extract(self, path):
        import zipfile
        out = []
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.lower().endswith(".lua") and not n.startswith("arabizer_"):
                    try:
                        txt = z.read(n).decode("utf-8")
                    except UnicodeDecodeError:
                        continue
                    out += [("%s|%d" % (n, a), s) for a, _b, s in lua_strings(txt)]
        return out

    def write(self, path, out_path, tr):
        import zipfile
        with open(path, "rb") as f:
            data = f.read()
        by = {}
        for k, v in tr.items():
            n, a = k.rsplit("|", 1)
            by.setdefault(n, {})[a] = v
        font = None
        try:
            font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, lambda *_: None)
        except Exception:  # noqa
            font = None
        buf = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
            stub = data[:min((i.header_offset for i in infos), default=0)]  # love.exe قبل الأرشيف (ويندوز)
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as o:
                for i in infos:
                    if i.filename.startswith("arabizer_"):
                        continue
                    raw = z.read(i.filename)
                    if i.filename in by or (i.filename == "main.lua" and font):
                        txt = raw.decode("utf-8")
                        if i.filename in by:
                            txt = _lua_apply(txt, by[i.filename])
                        if i.filename == "main.lua" and font:
                            txt = 'pcall(require, "arabizer_font")\n' + txt
                        raw = txt.encode("utf-8")
                    o.writestr(i, raw)
                if font:
                    o.writestr("arabizer_font.lua", LOVE_FONT_LUA)
                    with open(font, "rb") as ff:
                        o.writestr(LOVE_FONT_FILE, ff.read())
        with open(out_path, "wb") as f:
            f.write(stub + buf.getvalue())


# ------------------------- RPG Maker 2000 / 2003 (EasyRPG) -------------------------
RM2K_LANG_DIR = "Arabic"
RM2K_TERMS = [("encounter", 1), ("special_combat", 2), ("escape_success", 3), ("escape_failure", 4), ("victory", 5),
              ("defeat", 6), ("exp_received", 7), ("gold_recieved_a", 8), ("gold_recieved_b", 9),
              ("item_recieved", 10), ("attacking", 11), ("enemy_critical", 12), ("actor_critical", 13),
              ("defending", 14), ("observing", 15), ("focus", 16), ("autodestruction", 17), ("enemy_escape", 18),
              ("enemy_transform", 19), ("enemy_damaged", 20), ("enemy_undamaged", 21), ("actor_damaged", 22),
              ("actor_undamaged", 23), ("skill_failure_a", 24), ("skill_failure_b", 25), ("skill_failure_c", 26),
              ("dodge", 27), ("use_item", 28), ("hp_recovery", 29), ("parameter_increase", 30),
              ("parameter_decrease", 31), ("enemy_hp_absorbed", 32), ("actor_hp_absorbed", 33),
              ("resistance_increase", 34), ("resistance_decrease", 35), ("level_up", 36), ("skill_learned", 37),
              ("battle_start", 38), ("miss", 39), ("shop_greeting1", 41), ("shop_regreeting1", 42),
              ("shop_buy1", 43), ("shop_sell1", 44), ("shop_leave1", 45), ("shop_buy_select1", 46),
              ("shop_buy_number1", 47), ("shop_purchased1", 48), ("shop_sell_select1", 49),
              ("shop_sell_number1", 50), ("shop_sold1", 51), ("shop_greeting2", 54), ("shop_regreeting2", 55),
              ("shop_buy2", 56), ("shop_sell2", 57), ("shop_leave2", 58), ("shop_buy_select2", 59),
              ("shop_buy_number2", 60), ("shop_purchased2", 61), ("shop_sell_select2", 62),
              ("shop_sell_number2", 63), ("shop_sold2", 64), ("shop_greeting3", 67), ("shop_regreeting3", 68),
              ("shop_buy3", 69), ("shop_sell3", 70), ("shop_leave3", 71), ("shop_buy_select3", 72),
              ("shop_buy_number3", 73), ("shop_purchased3", 74), ("shop_sell_select3", 75),
              ("shop_sell_number3", 76), ("shop_sold3", 77), ("inn_a_greeting_1", 80), ("inn_a_greeting_2", 81),
              ("inn_a_greeting_3", 82), ("inn_a_accept", 83), ("inn_a_cancel", 84), ("inn_b_greeting_1", 85),
              ("inn_b_greeting_2", 86), ("inn_b_greeting_3", 87), ("inn_b_accept", 88), ("inn_b_cancel", 89),
              ("possessed_items", 92), ("equipped_items", 93), ("gold", 95), ("battle_fight", 101),
              ("battle_auto", 102), ("battle_escape", 103), ("command_attack", 104), ("command_defend", 105),
              ("command_item", 106), ("command_skill", 107), ("menu_equipment", 108), ("menu_save", 110),
              ("menu_quit", 112), ("new_game", 114), ("load_game", 115), ("exit_game", 117), ("status", 118),
              ("row", 119), ("order", 120), ("wait_on", 121), ("wait_off", 122), ("level", 123),
              ("health_points", 124), ("spirit_points", 125), ("normal_status", 126), ("exp_short", 127),
              ("lvl_short", 128), ("hp_short", 129), ("sp_short", 130), ("sp_cost", 131), ("attack", 132),
              ("defense", 133), ("spirit", 134), ("agility", 135), ("weapon", 136), ("shield", 137),
              ("armor", 138), ("helmet", 139), ("accessory", 140), ("save_game_message", 146),
              ("load_game_message", 147), ("file", 148), ("exit_game_message", 151), ("yes", 152), ("no", 153)]
# جداول قاعدة البيانات التي تُعرض نصوصها: (رقم الجدول، اسمه، {رقم الحقل: اسمه})
RM2K_DB = [(0x0B, "actors", {1: "name", 2: "title", 0x43: "skill_name"}),
           (0x0C, "skills", {1: "name", 2: "description", 3: "using_message1", 4: "using_message2"}),
           (0x0D, "items", {1: "name", 2: "description"}),
           (0x0E, "enemies", {1: "name"}),
           (0x11, "attributes", {1: "name"}),
           (0x12, "states", {1: "name", 0x33: "message_actor", 0x34: "message_enemy", 0x35: "message_already",
                             0x36: "message_affected", 0x37: "message_recovery"}),
           (0x1E, "classes", {1: "name"})]
RM2K_MSG, RM2K_MSG2, RM2K_CHOICE, RM2K_HERO_NAME, RM2K_HERO_TITLE = 10110, 20110, 10140, 10610, 10620


def find_easyrpg():
    """EasyRPG Player على الجهاز (ماك: التطبيق، لينكس وستيم دك: easyrpg-player)."""
    import shutil
    for p in ("/Applications/EasyRPG Player.app/Contents/MacOS/EasyRPG Player",
              os.path.expanduser("~/Applications/EasyRPG Player.app/Contents/MacOS/EasyRPG Player")):
        if os.path.isfile(p):
            return p
    return shutil.which("easyrpg-player") or shutil.which("EasyRPG Player")


def detect_rm2k(f, names):
    """RPG Maker 2000/2003: RPG_RT.ldb + RPG_RT.lmt + MapXXXX.lmu (يُعرّب عبر ملفات ترجمة EasyRPG Player)."""
    low = {n.lower(): n for n in names}
    if "rpg_rt.ldb" not in low or "rpg_rt.lmt" not in low:
        return None
    files = [os.path.join(f, low["rpg_rt.ldb"])] + sorted(os.path.join(f, n) for n in names
                                                           if re.match(r"^map\d{4}\.lmu$", n, re.I))
    return {"engine": "rm2k", "label": ENGINE_PRESETS["rm2k"][0], "root": f, "files": files,
            "note": "تُكتب الترجمة في Language/%s (تعمل مع EasyRPG Player، لا مع RPG_RT.exe الأصلي)." % RM2K_LANG_DIR}


def _ber(b, i):
    v = 0
    while True:
        c = b[i]
        i += 1
        v = (v << 7) | (c & 0x7F)
        if not c & 0x80:
            return v, i


def _lcf_chunks(b, i, end, stop_zero=True):
    """{رقم: (بداية، نهاية)} لقطع بنية LCF حتى نهايتها (رقم 0 ينهي البنية داخل المصفوفات)."""
    out = {}
    while i < end:
        cid, i = _ber(b, i)
        if cid == 0 and stop_zero:
            return out, i
        size, i = _ber(b, i)
        out[cid] = (i, i + size)
        i += size
    return out, i


def _lcf_array(b, span):
    """مصفوفة بنى: [(الرقم، القطع)]."""
    i, end = span
    if i >= end:
        return []
    n, i = _ber(b, i)
    out = []
    for _ in range(n):
        if i >= end:
            break
        idx, i = _ber(b, i)
        ch, i = _lcf_chunks(b, i, end)
        out.append((idx, ch))
    return out


def _lcf_commands(b, span):
    """أوامر الأحداث: [(الرمز، المسافة، النص بايتات، المعاملات)]."""
    i, end = span
    out = []
    while i < end:
        code, i = _ber(b, i)
        indent, i = _ber(b, i)
        ln, i = _ber(b, i)
        s = b[i:i + ln]
        i += ln
        np_, i = _ber(b, i)
        params = []
        for _ in range(np_):
            v, i = _ber(b, i)
            params.append(v)
        out.append((code, indent, s, params))
    return out


def _rm2k_encoding(root):
    try:
        txt = open(os.path.join(root, "RPG_RT.ini"), encoding="latin-1").read()
        m = re.search(r"^\s*Encoding\s*=\s*(\d+)", txt, re.M | re.I)
        if m:
            return "utf-8" if m.group(1) == "65001" else "cp" + m.group(1)
    except OSError:
        pass
    return None


def _rm2k_dec(raw, enc):
    if enc:
        return raw.decode(enc, "replace")
    try:
        raw.decode("ascii")
        return raw.decode("ascii")
    except UnicodeDecodeError:
        pass
    try:  # لعبة يابانية؟
        s = raw.decode("cp932")
        if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", s):
            return s
    except UnicodeDecodeError:
        pass
    return raw.decode("cp1252", "replace")


def _rm2k_clean(s):
    return "".join(c for c in s if ord(c) >= 0x20)


def _rm2k_events(b, cmds_span, enc):
    """رسائل وخيارات وأسماء من قائمة أوامر: [(السياق، [الأسطر]، نوع)]."""
    out = []
    cur, prev = None, None
    for n, (code, indent, s, params) in enumerate(_lcf_commands(b, cmds_span)):
        if code == RM2K_MSG2 and cur is not None and prev is not None and prev[1] == indent:
            cur[1].append(_rm2k_clean(_rm2k_dec(s, enc)))
            prev = (n, indent)
            continue
        if cur is not None:
            out.append(cur)
            cur = None
        if code == RM2K_MSG:
            cur = ("", [_rm2k_clean(_rm2k_dec(s, enc))], "msg")
            prev = (n, indent)
        elif code == RM2K_CHOICE:
            opts = [_rm2k_clean(x) for x in _rm2k_dec(s, enc).split("/")]
            out.append(("", opts, "choice"))
        elif code == RM2K_HERO_NAME and s:
            out.append(("actors.name", [_rm2k_clean(_rm2k_dec(s, enc))], "db"))
        elif code == RM2K_HERO_TITLE and s:
            out.append(("actors.title", [_rm2k_clean(_rm2k_dec(s, enc))], "db"))
    if cur is not None:
        out.append(cur)
    return out


def rm2k_extract(root):
    """{اسم ملف ‎.po: [(السياق، [الأسطر]، نوع)]} من قاعدة البيانات والخرائط."""
    enc = _rm2k_encoding(root)
    out = {}
    names = os.listdir(root)
    low = {n.lower(): n for n in names}
    ldb = os.path.join(root, low.get("rpg_rt.ldb", "RPG_RT.ldb"))
    with open(ldb, "rb") as fh:
        b = fh.read()
    n0, i = _ber(b, 0)
    if b[i:i + n0] != b"LcfDataBase":
        raise ValueError("ليس ملف قاعدة بيانات RPG Maker 2000/2003")
    root_ch, _ = _lcf_chunks(b, i + n0, len(b), stop_zero=False)
    db = []
    for cid, table, fields in RM2K_DB:
        if cid not in root_ch:
            continue
        for _idx, ch in _lcf_array(b, root_ch[cid]):
            for fid, fname in fields.items():
                if fid in ch:
                    s = _rm2k_clean(_rm2k_dec(b[ch[fid][0]:ch[fid][1]], enc))
                    if s.strip():
                        db.append(("%s.%s" % (table, fname), [s], "db"))
    if 0x15 in root_ch:
        tch, _ = _lcf_chunks(b, root_ch[0x15][0], root_ch[0x15][1])
        for fname, fid in RM2K_TERMS:
            if fid in tch:
                s = _rm2k_clean(_rm2k_dec(b[tch[fid][0]:tch[fid][1]], enc))
                if s.strip():
                    db.append(("terms." + fname, [s], "db"))
    out["RPG_RT.ldb.po"] = db
    common = []
    for _idx, ch in _lcf_array(b, root_ch.get(0x19, (0, 0))):
        if 0x16 in ch:
            common += _rm2k_events(b, ch[0x16], enc)
    out["RPG_RT.ldb.common.po"] = common
    battle = []
    for _idx, ch in _lcf_array(b, root_ch.get(0x0F, (0, 0))):
        for _pi, pch in _lcf_array(b, ch.get(0x0B, (0, 0))):
            if 0x0C in pch:
                battle += _rm2k_events(b, pch[0x0C], enc)
    out["RPG_RT.ldb.battle.po"] = battle
    for n in sorted(names):
        if not re.match(r"^map\d{4}\.lmu$", n, re.I):
            continue
        with open(os.path.join(root, n), "rb") as fh:
            m = fh.read()
        try:
            l0, j = _ber(m, 0)
            if m[j:j + l0] != b"LcfMapUnit":
                continue
            mch, _ = _lcf_chunks(m, j + l0, len(m), stop_zero=False)
            ev = []
            for _idx, ech in _lcf_array(m, mch.get(0x51, (0, 0))):
                for _pi, pch in _lcf_array(m, ech.get(0x05, (0, 0))):
                    if 0x34 in pch:
                        ev += _rm2k_events(m, pch[0x34], enc)
        except (IndexError, ValueError):
            continue
        out[os.path.splitext(n)[0].capitalize() + ".po"] = ev
    return out


def rm2k_keys(items):
    """نصوص الترجمة: الرسالة كاملة (أسطرها معاً) نصاً واحداً، وكل خيار وحده، وكل حقل وحده."""
    keys = []
    for _ctx, lines, kind in items:
        if kind == "choice":
            keys += [x for x in lines if looks_translatable(x)]
        else:
            t = "\n".join(lines).strip("\n")
            if looks_translatable(t):
                keys.append(t)
    return keys


def _ezpo_q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _po_field(name, lines):
    if len(lines) <= 1:
        return "%s %s\n" % (name, _ezpo_q(lines[0] if lines else ""))
    out = '%s ""\n' % name
    for k, ln in enumerate(lines):
        esc = ln.replace("\\", "\\\\").replace('"', '\\"')
        out += '"' + esc + ("\\n" if k < len(lines) - 1 else "") + '"\n'
    return out


def _rm2k_lines(tr, wrap):
    """أسطر الرسالة بالعربية (مقلوبة ومشكّلة)، وصفحة جديدة كل 4 أسطر."""
    lines = arabize(tr, "reshape_reverse", wrap).split("\n")
    out = []
    for k, ln in enumerate(lines):
        if k and k % 4 == 0:
            out.append("<easyrpg:new_page>")
        out.append(ln)
    return out


def rm2k_write(root, extracted, mem, wrap=36, log=print):
    """يكتب ملفات ترجمة EasyRPG في Language/Arabic مع خط عربي. يعيد عدد النصوص المكتوبة."""
    ldir = os.path.join(root, "Language", RM2K_LANG_DIR)
    os.makedirs(ldir, exist_ok=True)
    written, n = [], 0
    meta = ("[Language]\nName=العربية\nDescription=معرّب الألعاب\nCode=ar\nTerm=اللغة\n")
    _write_text(os.path.join(ldir, "Meta.ini"), meta)
    written.append(os.path.join("Language", RM2K_LANG_DIR, "Meta.ini"))
    for fname, items in extracted.items():
        body, seen = [], set()
        for ctx, lines, kind in items:
            if kind == "choice":
                trs = [mem.get(x) for x in lines]
                if not any(trs):
                    continue
                dst = [arabize(t, "reshape_reverse", 0).replace("\n", " ") if t else x for x, t in zip(lines, trs)]
            else:
                t = mem.get("\n".join(lines).strip("\n"))
                if not t:
                    continue
                dst = _rm2k_lines(t, wrap if kind == "msg" else 0) if kind == "msg" else \
                    [arabize(t, "reshape_reverse", 0).replace("\n", " ")]
            key = (ctx, tuple(lines))
            if key in seen:
                continue
            seen.add(key)
            ent = ("msgctxt %s\n" % ctx) if ctx else ""
            ent += _po_field("msgid", lines) + _po_field("msgstr", dst)
            body.append(ent)
            n += 1
        if not body:
            continue
        head = 'msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n\n'
        _write_text(os.path.join(ldir, fname), head + "\n".join(body))
        written.append(os.path.join("Language", RM2K_LANG_DIR, fname))
    try:
        font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
        fdir = os.path.join(ldir, "Font")
        os.makedirs(fdir, exist_ok=True)
        import shutil
        for nm in ("Font.ttf", "Font2.ttf"):
            shutil.copy2(font, os.path.join(fdir, nm))
            written.append(os.path.join("Language", RM2K_LANG_DIR, "Font", nm))
    except Exception as e:  # noqa
        log("تعذر تجهيز الخط العربي لـ EasyRPG: %s" % e)
    _record_installed(root, written)
    log("RPG Maker 2000/2003: كُتبت %d ترجمة في Language/%s (اختر «العربية» من شاشة البداية في EasyRPG Player)"
        % (n, RM2K_LANG_DIR))
    return n


def rm2k_load(info):
    """النصوص وذاكرة الترجمة المحفوظة."""
    ext = rm2k_extract(info["root"])
    keys, seen = [], set()
    for items in ext.values():
        for k in rm2k_keys(items):
            if k not in seen:
                seen.add(k)
                keys.append(k)
    mem = {}
    try:
        d = json.load(open(os.path.join(info["root"], BACKUP_DIR, "memory.json"), encoding="utf-8"))
        mem = {k: v for k, v in d.get("memory", d).items() if v and k in seen}
    except Exception:  # noqa
        pass
    return ext, keys, mem


def rm2k_save(info, mem, wrap=36, log=print, ext=None):
    root = info["root"]
    ext = ext if ext is not None else rm2k_extract(root)
    os.makedirs(os.path.join(root, BACKUP_DIR), exist_ok=True)
    _write_text(os.path.join(root, BACKUP_DIR, "memory.json"),
                json.dumps({"app": "GameArabizer", "version": VERSION, "memory": {k: v for k, v in mem.items() if v}},
                           ensure_ascii=False, indent=1))
    return rm2k_write(root, ext, mem, wrap or 36, log)


# ---------- محرك قصص HTML بملفات JSON (index.html فيه <meta name="vn-project">، مثل Project Ville) ----------
VNJSON_KEYS = {"text", "prompt", "hint", "description", "waiting_hint", "ask", "credits", "tagline", "caption",
               "placeholder", "button_text", "subtitle"}
_VNJSON_ROOTS = {}


def _vnjson_root(path):
    """مجلد اللعبة إن كان الملف من لعبة «vn-project» (يُحفظ الجواب لكل مجلد)."""
    d = os.path.dirname(os.path.abspath(path))
    for _ in range(4):
        if d in _VNJSON_ROOTS:
            return _VNJSON_ROOTS[d]
        ix = os.path.join(d, "index.html")
        if os.path.isfile(ix):
            try:
                with open(ix, encoding="utf-8", errors="replace") as fh:
                    ok = 'name="vn-project"' in fh.read(4000)
            except OSError:
                ok = False
            _VNJSON_ROOTS[d] = d if ok else None
            return _VNJSON_ROOTS[d]
        d2 = os.path.dirname(d)
        if d2 == d:
            break
        d = d2
    return None


def detect_vnjson(f, names):
    ix = os.path.join(f, "index.html")
    if "index.html" not in names or not os.path.isdir(os.path.join(f, "data")):
        return None
    try:
        with open(ix, encoding="utf-8", errors="replace") as fh:
            if 'name="vn-project"' not in fh.read(4000):
                return None
    except OSError:
        return None
    files = []
    for dp, ds, fs in os.walk(os.path.join(f, "data")):
        ds[:] = [x for x in ds if x not in ("backgrounds", "spine")]
        files += [os.path.join(dp, x) for x in sorted(fs) if x.endswith(".json") and x not in (
            "audio.json", "fonts.json", "videos.json", "variables.json")]
    return {"engine": "vnjson", "label": ENGINE_PRESETS["vnjson"][0], "root": f, "files": sorted(files), "note": ""}


# الأسماء التي يراها اللاعب: اسم الشخصية أو العنصر نفسه (جذر الملف)، وأسماء الفصول والخطوات والأنشطة.
# ما عداها ("views" و"outfits" و"expressions" و"spine_objects"…) أسماء تطلبها اللعبة بنصها.
VNJSON_NAME_HOLDERS = {"chapters", "steps", "activities", "repeatables"}
_VNJSON_REFS = {}


def vnjson_ref_values(root):
    """كل نص في بيانات اللعبة ليس نصاً معروضاً: معرّفات وقيم تُطلب بها الأشياء ("outfit": "Clothes"، expressions.names).
    اسم يساوي واحداً منها هو معرّف يُستعمل في مكان آخر، فلا يُترجم."""
    if root in _VNJSON_REFS:
        return _VNJSON_REFS[root]
    refs = set()

    def walk(o, key):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v, key)
        elif isinstance(o, str) and key != "name" and key not in VNJSON_KEYS and len(o) <= 80:
            refs.add(o)
    for dp, _ds, fs in os.walk(os.path.join(root, "data")):
        for fn in fs:
            if fn.endswith(".json"):
                try:
                    walk(json.loads(_read_text(os.path.join(dp, fn))[0]), None)
                except (OSError, ValueError):
                    pass
    _VNJSON_REFS[root] = refs
    return refs


class VnJsonHandler(JsonHandler):
    """نصوص الحوار والخيارات والتلميحات في ملفات data/*.json؛ أسماء الشخصيات والعناصر من characters/items."""
    name = "HTML VN (JSON)"

    def __init__(self, names=False):
        self.names = names
        self._refs = set()

    def _load(self, path):
        if self.names:
            self._refs = vnjson_ref_values(_vnjson_root(path) or os.path.dirname(path))
        return JsonHandler._load(self, path)

    def want(self, parent, key, value, path):
        if not isinstance(key, str) or not isinstance(value, str) or not value.strip():
            return False
        if key == "name":
            holder = next((x for x in reversed(path) if isinstance(x, str)), None)
            if not self.names or (holder is not None and holder not in VNJSON_NAME_HOLDERS) or value in self._refs:
                return False
        elif key not in VNJSON_KEYS:
            return False
        return bool(re.search(r"[A-Za-z]{2,}", value)) and not re.match(r"^[\w-]+:[\w-]", value)
