# @arabizer-part indent=0
# =====================================================================
# تنظيف التقرير من البيانات الشخصية: كل ما يدخل ملف التقرير يمر من هنا (CleanZip)، ثم فحص ثانٍ مستقل
# =====================================================================
# ما يعرفه البرنامج عن صاحب الجهاز (اسم المستخدم والجهاز والحسابات والمفاتيح المحفوظة) يُحذف حرفياً أينما ظهر، وما لا
# يعرفه يُحذف بشكله (مسار مستخدم، بريد، رقم Steam، مفتاح، كوكي، عنوان شبكة). ما بقي فيه شيء بعد ذلك لا يُكتب أصلاً.
import zipfile

_CFG_SECRET = re.compile(r"key|token|secret|password|auth|cookie", re.I)
_CFG_NOT_SECRET = ("screen_hotkey", "shot_hotkey")
_CFG_PERSONAL = ("itch_user", "f95_user", "shared_gh_login", "search_hist")  # حسابات اللاعب وما بحث عنه
_CLEAN_GENERIC = {"user", "users", "admin", "administrator", "root", "deck", "steamdeck", "steamos", "runner", "home",
                  "owner", "guest", "player", "gamer", "game", "games", "steam", "epic", "itch", "windows", "linux",
                  "macos", "apple", "localhost", "local", "default", "public", "shared", "test", "tester", "none",
                  "null", "true", "false", "desktop", "macbook", "arabizer", "python", "wine", "crossover", "nobody"}
_CLEAN_SID = "76561190000000000"  # أرقام مكان الرقم: يبقى JSON سليماً ولو كُتب بلا علامات تنصيص
_CLEAN_KEY_NAMES = (r"token|secret|password|passwd|cookies?|api[_-]?key|authorization|credentials?|session_?id|"
                    r"access[_-]?key|private[_-]?key|csrf|xf_user|xf_session|steamloginsecure")
_CLEAN_TOKEN = (r"(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|(?:sk|csk|xai|pk)-[\w-]{16,}|"
                r"(?:gsk|hf|r8)_[A-Za-z0-9]{16,}|AIza[\w-]{30,}|AKIA[A-Z0-9]{16}|xox[abpr]-[\w-]{10,}|glpat-[\w-]{16,}|"
                r"eyJ[\w-]{8,}\.[\w-]{8,}(?:\.[\w-]*)?)")
_CLEAN_NOT_MAIL = r"(?!png|jpe?g|gif|webp|svg|js|mjs|css|json|html?|dll|exe|so|py|cs|ttf|otf|woff2?|ogg|mp[34]|webm|txt|xml)"
_CLEAN_MAIL = r"(?<![\w.%+-])[\w.%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.){1,4}" + _CLEAN_NOT_MAIL + r"[A-Za-z]{2,12}(?![\w-])"


def _clean_ip(m):
    """عنوان شبكة لا رقم إصدار: 5.4.5.0 و«version 1.2.3.4» و127.0.0.1 تبقى، فالإصدارات أهم ما في السجل."""
    n = [int(x) for x in m.group(0).split(".")]
    if max(n) > 255 or n[0] in (0, 127, 255) or n[3] == 0:
        return m.group(0)
    if n[0] < 10 and n[1] < 10 and m.string[m.end():m.end() + 1] != ":":  # «BepInEx 5.4.23.2»
        return m.group(0)
    private = n[0] == 10 or n[:2] == [192, 168] or n[:2] == [169, 254] or (n[0] == 172 and 16 <= n[1] <= 31)
    if not private and re.search(r"(?i)(?:\bv|ver(?:sion)?|build|release)[\"'\s:=]*$",
                                 m.string[max(0, m.start() - 24):m.start()]):
        return m.group(0)
    return "<ip>"


_CLEAN_RULES = [(re.compile(a), b) for a, b in (
    # الكوكي كلها إلى آخر السطر، ثم «اسم سري = قيمة»، ثم المفاتيح المعروفة بشكلها
    (r"(?i)\b((?:set-)?cookies?\\?[\"']?\s{0,3}[:=]\s{0,3}\\?[\"']?)[^\r\n\"'=]{1,200}=[^\r\n\"']{4,}", r"\1<secret>"),
    (r"(?i)(?<![A-Za-z0-9])([\w-]{0,40}(?:" + _CLEAN_KEY_NAMES + r")\\?[\"']?\s{0,3}[:=]\s{0,3}\\?[\"']?"
     r"(?:(?:bearer|basic)\s+)?)(?!<|\*\*\*|(?:bearer|basic)\s|true\b|false\b|null\b|none\b|undefined\b)[^\s\"',;&<>\\]{6,}", r"\1<secret>"),
    (r"(?i)\b(bearer\s+)[\w.~+/=-]{12,}", r"\1<secret>"),
    (r"(?i)([?&](?:key|code|sig|signature|auth|ticket|t|password)=)[^&\s\"'<>\\]{6,}", r"\1<secret>"),
    (r"(://)[^/\s:@\"'<>]{1,64}:[^/\s@\"'<>]{1,128}@", r"\1<secret>@"),
    (_CLEAN_TOKEN, "<secret>"),
    # مسار بيت أي مستخدم (سجل قديم، أو جهاز آخر)، بالشرطتين وبشرطة JSON المضاعفة
    (r"(?i)([a-z]:(?:\\{1,4}|/)users(?:\\{1,4}|/))(?!public\b|default\b|all users\b|<|crossover\b|steamuser\b)"
     r"[^\\/\"'<>|:*?\r\n]{1,64}(?=[\\/\"'\s]|$)", r"\1<user>"),
    (r"(/Users/)(?!Shared\b|Guest\b|<)[^/\\\s\"'<>:|,;)]{1,64}", r"\1<user>"),
    (r"((?<![\w.])/home/|/run/media/)(?!<)[^/\\\s\"'<>:|,;)]{1,64}", r"\1<user>"),
    (_CLEAN_MAIL, "<email>"),
    # أرقام حسابات Steam: الطويل، والقصير بصيغه
    (r"(?<!\d)7656119\d{10}(?!\d)", _CLEAN_SID),
    (r"(\[U:1:)\d+", r"\g<1>0"),
    (r"(?i)(STEAM_[01]:[01]:)\d+", r"\g<1>0"),
    (r"(?i)(userdata(?:\\{1,4}|/))\d{3,}", r"\g<1>0"),
    (r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])", _clean_ip),
    (r"(?i)(?<![0-9a-f:.-])(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}(?![0-9a-f:-])", "<mac>"),
    (r"(?i)(?<![\w:.])(?:fe80|f[cd][0-9a-f]{2}|2[0-9a-f]{3}):(?:[0-9a-f]{0,4}:){2,6}[0-9a-f]{1,4}(?![\w:])", "<ip>"),
)]


def _scrub_cfg(c):
    """الإعدادات بلا مفاتيح سرية ولا حسابات: نذكر وجودها فقط."""
    if isinstance(c, dict):
        out = {}
        for k, v in c.items():
            if str(k) == "keys" and isinstance(v, dict):  # مفاتيح الخدمات
                out[k] = {p: ("***" if x else x) for p, x in v.items()}
            elif k in _CFG_PERSONAL or _CFG_SECRET.search(str(k)) and k not in _CFG_NOT_SECRET:
                out[k] = "***" if v else v
            else:
                out[k] = _scrub_cfg(v)
        return out
    if isinstance(c, list):
        return [_scrub_cfg(x) for x in c]
    return c


def _clean_secret_values(o, inside=False):
    """قيم الحقول السرية في الإعدادات (وكل قيمة داخل كوكي)، لتُحذف حرفياً أينما كُتبت."""
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _clean_secret_values(v, inside or str(k) == "keys" or bool(_CFG_SECRET.search(str(k)))
                                            and k not in _CFG_NOT_SECRET)
    elif isinstance(o, list):
        for x in o:
            yield from _clean_secret_values(x, inside)
    elif inside and isinstance(o, str):
        yield o.strip()
        if "=" in o:
            yield from (p.split("=", 1)[1].strip() for p in o.split(";") if "=" in p)


def _clean_known():
    """ما يعرفه البرنامج عن صاحب الجهاز: (مسارات البيت، الأسماء، أرقام الحسابات، الأسرار). فشل مصدر لا يوقف غيره."""
    import socket
    homes, names, ids, secrets = set(), set(), set(), set()

    def add(fn):
        try:
            fn()
        except Exception:  # noqa — مصدر غير موجود على هذا النظام
            pass

    def account():
        import getpass
        names.add(getpass.getuser())

    def full_name():
        import pwd
        names.add(pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0])

    def machine():
        h = socket.gethostname()
        names.update((h, h.split(".")[0], os.environ.get("COMPUTERNAME") or ""))
        if sys.platform == "darwin":  # الاسم كما كتبه صاحبه: «Ali's MacBook Pro»
            import subprocess
            names.add(subprocess.run(["/usr/sbin/scutil", "--get", "ComputerName"], capture_output=True, text=True,
                                     timeout=5).stdout.strip())

    def config():
        c = load_cfg()
        secrets.update(_clean_secret_values(c))
        names.update(str(c.get(k) or "") for k in ("itch_user", "f95_user", "shared_gh_login"))

    def stores():
        for kind, a in stores_load().items():
            if kind != "installs" and isinstance(a, dict):
                secrets.update(_clean_secret_values(a))
                for k, v in a.items():
                    if isinstance(v, (str, int)) and re.search(r"(?i)name|user|email|(^|_)id$|sid", str(k)):
                        (ids if str(v).isdigit() else names).add(str(v))

    def steam():
        for sr in steam_roots():
            with open(os.path.join(sr, "config", "loginusers.vdf"), encoding="utf-8", errors="replace") as f:
                for sid, v in _vdf_blocks(f.read()).items():
                    ids.add(sid)
                    names.update((v.get("AccountName") or "", v.get("PersonaName") or ""))

    def in_memory():  # رمز في سلسلة المفاتيح ليس له ملف
        secrets.update(str(t[0]) for t in list(_store_access.values()) if t[0])

    def token_files():
        for f in glob.glob(os.path.join(glob.escape(CACHE_DIR), "*.token")):
            with open(f, encoding="utf-8", errors="replace") as fh:
                secrets.add(fh.read().strip())
        secrets.add(report_key(create=False))
    home = os.path.expanduser("~")
    homes.update((home, os.path.realpath(home)))
    for fn in (account, full_name, machine, config, stores, steam, in_memory, token_files):
        add(fn)
    names.add(os.path.basename(home.rstrip("/\\")))
    ids.update(str(int(x) & 0xFFFFFFFF) for x in list(ids) if re.fullmatch(r"7656119\d{10}", x))
    return ({h for h in homes if len(h) > 3},
            {n.strip() for n in names if len(n.strip()) >= 3 and n.strip().lower() not in _CLEAN_GENERIC},
            {i for i in ids if len(i) >= 6 and i != _CLEAN_SID}, {s for s in secrets if len(s) >= 6})


class ReportCleaner:
    """ينظف نصاً أو ملفاً. keep: اسم اللعبة، يبقى كما هو ولو كان فيه كلمة تشبه اسم المستخدم."""

    def __init__(self, keep=(), known=None):
        homes, names, ids, self.secrets = known or _clean_known()
        self.homes = {v for h in homes for v in (h, h.replace("\\", "\\\\"), h.replace("\\", "/"), h.replace("/", "\\"),
                                                 h.replace("/", "\\\\"), urllib.parse.quote(h))}
        self.names, self.ids = names, ids
        self.keep = [k for k in keep if k and len(k) >= 3 and k.lower() not in {n.lower() for n in names}]
        self.home_rx = self._any(self.homes, r"(?![\w-])")
        self.secret_rx = self._any(self.secrets, "")
        words = self._words(names)
        self.name_rx = re.compile("(%s)|%s" % ("|".join(re.escape(k) for k in self.keep) or r"(?!)", words), re.I) if words else None
        self.id_rx = re.compile(r"(?<!\d)(?:%s)(?!\d)" % "|".join(sorted(ids, key=len, reverse=True))) if ids else None

    @staticmethod
    def _any(items, end):
        return re.compile("(?:%s)%s" % ("|".join(re.escape(x) for x in sorted(items, key=len, reverse=True)), end)) \
            if items else None

    @staticmethod
    def _words(names):
        return r"(?<![^\W_])(?:%s)(?![^\W_])" % "|".join(
            re.escape(n) for n in sorted(names, key=len, reverse=True)) if names else ""

    def text(self, s):
        if self.secret_rx:
            s = self.secret_rx.sub("<secret>", s)
        if self.home_rx:
            s = self.home_rx.sub("~", s)
        for rx, to in _CLEAN_RULES:
            s = rx.sub(to, s)
        if self.id_rx:
            s = self.id_rx.sub(lambda m: "1".ljust(len(m.group(0)), "0") if len(m.group(0)) != 17 else _CLEAN_SID, s)
        if self.name_rx:
            s = self.name_rx.sub(lambda m: m.group(1) or "<user>", s)
        return s

    def leaks(self, s):
        """الفحص الثاني: يبحث في الناتج بطريقة أبسط لا تعتمد على قواعد التنظيف. يعيد أنواع ما وجده."""
        low = s.lower()
        out = {"home"} if any(h.lower() in low and self.home_rx.search(s) for h in self.homes) else set()
        out |= {"secret"} if any(x in s for x in self.secrets) else set()
        out |= {"account"} if any(x in s and re.search(r"(?<!\d)%s(?!\d)" % x, s) for x in self.ids) else set()
        for k in self.keep:
            low = low.replace(k.lower(), " ")
        for n in self.names:
            i = low.find(n.lower())
            while i >= 0:
                j = i + len(n)
                if not (i and low[i - 1].isalnum()) and not (j < len(low) and low[j].isalnum()):
                    out.add("name")
                    break
                i = low.find(n.lower(), j)
        for kind, rx in _CLEAN_CHECKS:
            if rx.search(s):
                out.add(kind)
        return sorted(out)

    def data(self, name, b):
        """(بايتات نظيفة، ما بقي فيها). ملف لعبة ثنائي يبقى كما هو ويُفحص حرفياً: تغييره يفسد صيغته."""
        if name.startswith("user/"):
            return image_strip_meta(b), []
        if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
            enc, err = "utf-16", "replace"
        elif b"\0" in b and name.startswith("game/"):
            return b, sorted({"binary"} if any(x.encode(e) in b for x in self.homes | self.secrets
                                               for e in ("utf-8", "utf-16-le")) else ())
        else:
            enc, err = "utf-8", "surrogateescape"
        s = self.text(b.decode(enc, err))
        return s.encode(enc, err), self.leaks(s)

    def check(self, name, b):
        """ما في ملف جاهز من أثر، بلا تنظيف."""
        if name.startswith("user/"):
            return self.leaks(name)
        if b"\0" in b and name.startswith("game/"):
            return self.data(name, b)[1]
        return self.leaks(name) + self.leaks(b.decode("utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace"))


_CLEAN_CHECKS = [(k, re.compile(rx)) for k, rx in (
    ("steam", r"7656119(?!0000000000)\d{10}(?!\d)"),
    ("token", r"\b(?:gh[pousr]_|github_pat_|AIza)\w{20,}|(?<![A-Za-z0-9])sk-[A-Za-z0-9]{20,}|eyJ[\w-]{10,}\.eyJ"),
    ("cookie", r"(?i)\b(?:xf_user|xf_session|steamLoginSecure|refresh_token|access_token)[\"']?\s?[:=]\s?[\"']?[A-Za-z0-9%]{8,}"),
    ("path", r"/Users/(?!Shared\b|Guest\b|<)\w|[A-Za-z]:\\{1,2}[Uu]sers\\{1,2}(?![Pp]ublic|[Dd]efault|[Aa]ll |<|crossover|steamuser)\w"),
    ("email", r"(?i)[a-z0-9]@(?:gmail|hotmail|outlook|yahoo|icloud|live|proton|protonmail)\.[a-z]"),
)]


def image_strip_meta(b):
    """صورة أرفقها اللاعب بلا بياناتها المخفية (المكان، الجهاز، الاسم). الصورة نفسها لا تُعاد كتابتها."""
    try:
        if b[:8] == b"\x89PNG\r\n\x1a\n":
            out, i = [b[:8]], 8
            while i + 12 <= len(b):
                n = struct.unpack(">I", b[i:i + 4])[0] + 12
                if b[i + 4:i + 8] not in (b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME"):
                    out.append(b[i:i + n])
                i += n
            return b"".join(out) + b[i:] if i < len(b) else b"".join(out)
        if b[:2] == b"\xff\xd8":
            out, i = [b[:2]], 2
            while i + 4 <= len(b) and b[i] == 0xFF and b[i + 1] != 0xDA:
                n = struct.unpack(">H", b[i + 2:i + 4])[0] + 2
                if b[i + 1] not in (0xE1, 0xED, 0xFE):  # EXIF/XMP وIPTC والتعليق
                    out.append(b[i:i + n])
                i += n
            return b"".join(out) + b[i:]
        if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
            d, i = bytearray(b), 12
            while i + 8 <= len(d):
                n = struct.unpack("<I", d[i + 4:i + 8])[0]
                if bytes(d[i:i + 4]) in (b"EXIF", b"XMP "):
                    d[i + 8:i + 8 + n] = bytes(len(d[i + 8:i + 8 + n]))
                i += 8 + n + (n & 1)
            return bytes(d)
    except (struct.error, IndexError):
        pass
    return b


class CleanZip(zipfile.ZipFile):
    """ملف التقرير: كل كتابة فيه تُنظَّف ثم تُفحص، فلا يعتمد التنظيف على أن يتذكره كاتب كل قسم. ما بقي فيه أثر يُحجب."""

    def __init__(self, path, cleaner):
        super().__init__(path, "w", zipfile.ZIP_DEFLATED)
        self.cleaner, self.withheld = cleaner, []

    def writestr(self, name, data, *a, **k):
        name = self.cleaner.text(name)
        try:
            data, left = self.cleaner.data(name, data.encode("utf-8", "surrogateescape") if isinstance(data, str) else data)
        except Exception as ex:  # noqa — لم يُنظَّف = لا يُكتب
            left = ["error %s" % type(ex).__name__]
        if left or self.cleaner.leaks(name):
            self.withheld.append("%s: %s" % ("?" if self.cleaner.leaks(name) else name, ", ".join(left) or "name"))
            return
        super().writestr(name, data, *a, **k)

    def write(self, path, arcname=None, *a, **k):
        with open(path, "rb") as f:
            self.writestr(arcname or os.path.basename(path), f.read())


def report_keep(entry):
    """اسم اللعبة ومجلدها: لا يُحذف منهما جزء يشبه اسم المستخدم."""
    e = entry or {}
    return tuple(x for x in (e.get("name"), os.path.basename((e.get("path") or "").rstrip("/\\"))) if x)


def report_check(path):
    """آخر فحص قبل أن يخرج الملف من الجهاز: يفتح التقرير الجاهز نفسه. يعيد [(الملف، ما وُجد)]، وفارغة = نظيف."""
    with zipfile.ZipFile(path) as z:
        try:
            entry = json.loads(z.read("game/library_entry.json"))
        except (KeyError, ValueError):
            entry = None
        c = ReportCleaner(report_keep(entry))
        found = [(n, c.check(n, z.read(n))) for n in z.namelist()]
    return [(n, left) for n, left in found if left]
