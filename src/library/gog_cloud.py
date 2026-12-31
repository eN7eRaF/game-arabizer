# @arabizer-part indent=0
# ================= الحفظ السحابي لألعاب GOG =================
# GOG يصف مجلدات الحفظ لكل لعبة (remote-config)، ويحفظ كل ملف مضغوطاً بـ gzip باسم «المجلد/المسار»، وبصمته بصمة المضغوط لا
# بصمة الحفظ. فلا نقارن البصمتين مباشرة: نحفظ بعد كل مزامنة سجلاً بما كان هنا وهناك، ونسأل: ما الذي تغيّر منذئذ؟
#   هنا فقط ← يُرفع. هناك فقط ← ينزل. في الجهتين ← يُقارن المحتوى نفسه، فإن اختلف يختار اللاعب.
# الحفظ مجموعة واحدة: لا نخلط ملفات من جهتين. وقبل أي استبدال أو حذف تُنسخ النسخة التي ستذهب، هنا كانت أو في السحابة.
# انقطاع في الوسط آمن بلا علامات: ما وصل يصير متطابقاً فلا يُحسب تغييراً في المرة التالية.
# واجهة غير رسمية: إن تعطلت تعمل اللعبة بحفظ الجهاز كما هو.
GOG_CLOUD = "https://cloudstorage.gog.com/v1"
GOG_REMOTE = "https://remote-config.gog.com/components/galaxy_client/clients/%s?component_version=2.0.45"
# الخدمة لا تقبل إلا اسم برنامج GOG، و‎dont_sync_marker‎ كي لا يعدّ جهاز آخر ما رفعناه ملفاً رفعه هو
GOG_CLOUD_UA = "GOGGalaxyCommunicationService/2.0.13.27 (Windows_32bit) dont_sync_marker/true installation_source/gog"
GOG_CLOUD_GONE = "aadd86936a80ee8a369579c3926f1b3c"  # بصمة يضعها GOG مكان ملف حُذف
GOG_CLOUD_INFO_AGE = 7 * 86400
GOG_CLOUD_REV = 2  # يُرفع حين نعرف أماكن حفظ جديدة، فيُسأل من جديد عن ألعاب لم نعرف مكانها
GOG_CLOUD_MAX = (5000, 512 << 20)  # ملفات وحجم: أكثر من هذا ليس مجلد حفظ
GOG_CLOUD_KEEP = 10  # نسخ احتياطية تلقائية تبقى لكل لعبة. ما نُسخ عند اختيار اللاعب بين حفظين لا يُحذف أبداً
_CLOUD_JUNK = {".ds_store", "thumbs.db", "desktop.ini"}
_cloud_lock, _cloud_locks, _cloud_secret = threading.Lock(), {}, {}


def gog_cloud_on():
    return load_cfg().get("gog_cloud", True) is not False


# ---------- السجل ----------
def _cloud_state_path(gid):
    return os.path.join(CACHE_DIR, "gog_cloud", "%s.json" % gid)


def gog_cloud_state(gid):
    """سجل اللعبة: info (مجلدات الحفظ من GOG)، files (آخر مزامنة)، t (وقتها)، need (ما ينتظر: conflict أو retry)،
    ok (هل لها حفظ سحابي نعرف مكانه؟)."""
    try:
        with open(_cloud_state_path(gid), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict):
        return {}
    if d.get("ok") is False and d.get("rev") != GOG_CLOUD_REV:
        del d["ok"]
    return d


def _cloud_state_set(gid, **kw):
    with _cloud_lock:
        d = dict(gog_cloud_state(gid), rev=GOG_CLOUD_REV, **kw)
        p = _cloud_state_path(gid)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(p + ".tmp", p)
    return d


# ---------- ما يقوله GOG عن اللعبة ----------
def gog_cloud_info(gid, os_, full=True):
    """{client, locs: [[الاسم، المكان]]} لنسخة اللعبة على هذا النظام (windows أو osx)، وlocs فارغة إن لم يكن لها حفظ سحابي.
    full: للمزامنة نفسها، فيلزم سر اللعبة في الذاكرة."""
    old = (gog_cloud_state(gid).get("info") or {}).get(os_)
    if old and time.time() - old["t"] < GOG_CLOUD_INFO_AGE and (not full or not old["locs"] or old["client"] in _cloud_secret):
        return old
    b = gog_build(gid, os_)
    meta = gog_json(b["link"]) if b else {}
    client, locs = str(meta.get("clientId") or ""), []
    if client and meta.get("clientSecret"):
        _cloud_secret[client] = meta["clientSecret"]  # علني في وصف اللعبة، ولا حاجة لحفظه
        try:
            d = gog_json(GOG_REMOTE % urllib.parse.quote(client, safe=""))
        except DlLinkExpired:  # 404: لا إعداد لهذه اللعبة
            d = {}
        c = ((d.get("content") or {}).get("Windows" if os_ == "windows" else "MacOS") or {}).get("cloudStorage") or {}
        if c.get("enabled"):
            locs = [[str(x.get("name") or ""), str(x.get("location") or "")] for x in c.get("locations") or []]
            if not locs and os_ == "windows":  # المكان الذي تحفظ فيه مكتبة GOG نفسها. مكانه على الماك غير مؤكد فلا نخمّنه
                locs = [["__default", "<?APPLICATION_DATA_LOCAL?>/GOG.com/Galaxy/Applications/%s/Storage/Shared/Files" % client]]
    info = {"client": client, "locs": locs, "t": time.time()}
    _cloud_state_set(gid, info=dict(gog_cloud_state(gid).get("info") or {}, **{os_: info}))
    return info


def _cloud_token(client):
    """(رمز اللعبة، رقم الحساب). رمز خاص باللعبة وحدها يبقى في الذاكرة، ولا يمس جلسة الحساب ولا رمزه (without_new_session)."""
    _gog_token()  # يجدد رمز الحساب إن انتهى، أو يقول إن الجلسة انتهت
    with _STORE_LOCK["gog"]:
        a = store_account("gog") or {}
        ref = a.get("refresh") or secret_load("gog")
        if not ref:
            raise StoreError("انتهت جلسة GOG. ادخل من جديد.")
        try:
            r = _sreq("https://auth.gog.com/token?" + urllib.parse.urlencode({
                "client_id": client, "client_secret": _cloud_secret[client], "grant_type": "refresh_token", "refresh_token": ref,
                "without_new_session": "1"}))
        except StoreError as ex:
            _diag("gog cloud token: HTTP %s" % ex.http)
            r = {}
    user = str(r.get("user_id") or a.get("id") or "")
    if not r.get("access_token") or not user:
        raise StoreError("لم يقبل GOG الدخول إلى حفظ هذه اللعبة الآن.")
    return r["access_token"], user


# ---------- مكان الحفظ على الجهاز ----------
def _win_known_dir(guid, fallback):
    """مجلد ويندوز المعروف كما نقله صاحبه (المستندات في OneDrive مثلاً)."""
    try:
        import ctypes
        import uuid
        buf = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.c_char_p(uuid.UUID(guid).bytes_le), 0, None, ctypes.byref(buf)) == 0:
            p = buf.value
            ctypes.windll.ole32.CoTaskMemFree(buf)
            return p or fallback
    except (AttributeError, OSError, ValueError):
        pass
    return fallback


def _cloud_user_dirs(home):
    """متغيرات GOG داخل مجلد مستخدم ويندوز (في Wine أو Proton)."""
    j = lambda *x: os.path.join(home, *x)  # noqa: E731
    return {"SAVED_GAMES": j("Saved Games"), "DOCUMENTS": j("Documents"), "APPLICATION_DATA_LOCAL": j("AppData", "Local"),
            "APPLICATION_DATA_LOCAL_LOW": j("AppData", "LocalLow"), "APPLICATION_DATA_ROAMING": j("AppData", "Roaming")}


def _cloud_wine_home(prefix):
    """مجلد المستخدم في بيئة Wine، أو None إن لم تُنشأ بعد."""
    import getpass
    users = os.path.join(prefix, "drive_c", "users")
    try:
        names = sorted(n for n in os.listdir(users) if n.lower() != "public" and os.path.isdir(os.path.join(users, n)))
        me = getpass.getuser()
    except (OSError, KeyError, ImportError):
        return None
    return os.path.join(users, me if me in names else names[0]) if names else None


def _cloud_wine_ready(prefix, wine):
    """بيئة لعبة لم تُشغَّل بعد: تُجهَّز الآن كما يجهزها أول تشغيل، ليجد الحفظ النازل مكانه."""
    if not os.path.isfile(os.path.join(prefix, "system.reg")):
        os.makedirs(os.path.dirname(prefix), exist_ok=True)
        if not wine_seed_prefix(prefix, wine):
            env = dict(os.environ, WINEPREFIX=prefix, WINEDEBUG="-all")
            _run([wine, "wineboot", "-i"], 300, env)
            _run([os.path.join(os.path.dirname(wine), "wineserver"), "-w"], 120, env)
    return _cloud_wine_home(prefix)


def gog_cloud_where(entry, root, make=False):
    """(النظام، متغيرات GOG ومجلداتها) للعبة كما تُشغَّل على هذا الجهاز، أو None إن كانت تُشغَّل بطريقة لا نعرف أين تحفظ فيها.
    make: يجهز بيئة Wine إن لم تُنشأ؛ بلاه يعيد المكان المتوقع. root: مجلد تثبيت اللعبة."""
    plan = plan_launch(entry)
    k = plan["kind"]
    if plan["error"] or plan["needs"] or not k:
        return None
    path = entry.get("path") or root

    def guess(pfx):
        return _cloud_wine_home(pfx) or os.path.join(pfx, "drive_c", "users", "user")
    if k == "app":
        h = os.path.expanduser("~")
        return "osx", {"INSTALL": root, "HOME": h, "DOCUMENTS": os.path.join(h, "Documents"),
                       "APPLICATION_SUPPORT": os.path.join(h, "Library", "Application Support")}
    if k == "exe" and os.name == "nt":
        h = os.path.expanduser("~")
        d = _cloud_user_dirs(h)
        d.update(APPLICATION_DATA_LOCAL=os.environ.get("LOCALAPPDATA") or d["APPLICATION_DATA_LOCAL"],
                 APPLICATION_DATA_ROAMING=os.environ.get("APPDATA") or d["APPLICATION_DATA_ROAMING"])
        for n, g in (("DOCUMENTS", "FDD39AD0-238F-46AF-ADB4-6C85480369C7"), ("SAVED_GAMES", "4C5C32FF-BB9D-43B0-B5B4-2D72E54EAAA4"),
                     ("APPLICATION_DATA_LOCAL_LOW", "A520A1A4-1780-4FF6-BD18-167343C5AF16")):
            d[n] = _win_known_dir(g, d[n])
        return "windows", dict(d, INSTALL=root)
    if k == "win":
        rk = plan["runner"]
        if rk == "proton":  # مستخدم Proton اسمه ثابت، والبيئة تُكمَل حول ما فيها
            home = os.path.join(proton_game_prefix(path), "pfx", "drive_c", "users", "steamuser")
        elif rk == "builtin":
            wine = (builtin_ready() or (None,))[0]
            wine = builtin_wine_for(entry, wine) or wine
            pfx = builtin_game_prefix(path)
            home = _cloud_wine_ready(pfx, wine) if make and wine else guess(pfx)
        elif rk == "wine":
            pfx = os.environ.get("WINEPREFIX") or wine_prefix()
            home = _cloud_wine_ready(pfx, plan["tool"]) if make else guess(pfx)
        else:  # برنامج آخر (GameHub، CrossOver) ببيئة لا نديرها
            return None
        return ("windows", dict(_cloud_user_dirs(home), INSTALL=root)) if home else None
    if k in ("nwjs", "mkxpz", "easyrpg") and not plan["how"].get("nw_pack"):  # نسخة ويندوز بمشغّل أصلي: مجلد اللعبة وحده كما هو
        return "windows", {"INSTALL": root}
    return None


def _ci_join(base, parts):
    """مسار داخل base، بأسماء ما هو موجود منه وإن اختلفت حالة حروفها (لينكس يفرّق وألعاب ويندوز لا)."""
    for x in parts:
        p = os.path.join(base, x)
        if not os.path.lexists(p):
            try:
                x = next((n for n in os.listdir(base) if n.casefold() == x.casefold()), x)
            except OSError:
                pass
            p = os.path.join(base, x)
        base = p
    return base


def gog_cloud_dirs(locs, where):
    """{اسم المجلد في السحابة: مكانه على الجهاز}، أو None إن لم نعرف مكان واحد منها: لا نزامن نصف حفظ."""
    out = {}
    for name, loc in locs:
        m = re.match(r"^\s*<\?(\w+)\?>[\\/]*(.*)$", loc)
        rel = gog_rel(m.group(2)) if m else None
        base = where.get(m.group(1).upper()) if m else None
        if not name or "/" in name or name in out or not rel or not base or re.search(r'[*?<>|"%]', rel):  # مجلد اللعبة كله ليس مجلد حفظ
            _diag("gog cloud: unknown save place %r" % loc)
            return None
        parts = rel.split("/")
        if m.group(1).upper() == "INSTALL" and parts[0].lower() == "contents" and not os.path.isdir(os.path.join(base, parts[0])):
            apps = [n for n in (os.listdir(base) if os.path.isdir(base) else []) if n.endswith(".app")]
            if len(apps) != 1:
                return None
            parts.insert(0, apps[0])
        p = _ci_join(base, parts)
        if os.path.lexists(p) and not os.path.isdir(p):
            return None
        out[name] = p
    return out or None


def _cloud_key(n):
    """اسم واحد لما يختلف بحالة الحروف أو بطريقة كتابة الحرف المركب وحدها."""
    import unicodedata
    return unicodedata.normalize("NFC", n).casefold()


def _cloud_local(dirs):
    """ملفات الحفظ على الجهاز: {«المجلد/المسار»: (المكان، الحجم، وقت التعديل)}."""
    out, total = {}, 0
    for name, d in dirs.items():
        def fail(ex):
            if not isinstance(ex, (FileNotFoundError, NotADirectoryError)):  # مجلد لا يُقرأ ليس مجلداً فارغاً
                raise StoreError("لا يستطيع البرنامج قراءة مجلد الحفظ: " + friendly_error(ex))
        for dp, dns, fns in os.walk(d, onerror=fail):
            dns.sort()
            for n in fns:
                p = os.path.join(dp, n)
                if n.lower() in _CLOUD_JUNK or n.startswith("._") or n.endswith(".arabizer-part") or os.path.islink(p):
                    continue
                try:
                    st = os.stat(p)
                except OSError:  # حُذف بين القراءتين
                    continue
                out[name + "/" + os.path.relpath(p, d).replace(os.sep, "/")] = (p, st.st_size, st.st_mtime)
                total += st.st_size
                if len(out) > GOG_CLOUD_MAX[0] or total > GOG_CLOUD_MAX[1]:
                    raise StoreError("مجلد حفظ هذه اللعبة أكبر من أن يُزامن.")
    return out


# ---------- الخادم ----------
def _cloud_time(s):
    """وقت ISO من GOG ← ثوانٍ، أو 0."""
    import datetime
    try:
        d = datetime.datetime.fromisoformat(re.sub(r"\.\d+", "", str(s or "").strip().replace("Z", "+00:00")))
        return (d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)).timestamp()
    except ValueError:
        return 0


def _cloud_http(method, url, headers, data=None):
    """(المحتوى كما هو محفوظ، ترويسات الرد). الأعطال العابرة تُعاد، وغيرها StoreError ومعه رمزه."""
    import http.client
    for wait in (1, 3, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers, method=method), timeout=30) as r:
                return r.read(), r.headers
        except urllib.error.HTTPError as ex:
            code = ex.code
            if code not in (408, 429, 500, 502, 503, 504) or wait is None:
                if code in (413, 507):
                    raise StoreError("حفظ هذه اللعبة أكبر من المساحة التي يعطيها GOG لها في السحابة.", http=code)
                raise StoreError("رفض GOG الطلب (%d)." % code, http=code)
        except (OSError, http.client.HTTPException) as ex:
            if wait is None:
                _diag("gog cloud: %r" % ex)
                raise StoreError("تعذر الوصول إلى سحابة GOG الآن.")
        time.sleep(wait)


class _GogCloud:
    """ملفات لعبة واحدة في سحابة GOG."""

    def __init__(self, token, user, client):
        self.url = "/".join((GOG_CLOUD, urllib.parse.quote(user, safe=""), urllib.parse.quote(client, safe="")))
        self.hd = {"Authorization": "Bearer " + token, "User-Agent": GOG_CLOUD_UA, "X-Object-Meta-User-Agent": GOG_CLOUD_UA}
        self.blank = False  # GOG يقول 404 لا قائمة فارغة

    def _at(self, name):
        return self.url + "/" + urllib.parse.quote(name, safe="/")

    def files(self, dirs):
        """{«المجلد/المسار»: (البصمة، وقت التعديل)} لمجلدات هذه اللعبة وحدها."""
        try:
            d = json.loads(_cloud_http("GET", self.url, dict(self.hd, Accept="application/json"))[0].decode("utf-8") or "[]")
        except StoreError as ex:
            if ex.http != 404:
                raise
            d = []
        except ValueError:
            d = None
        if not isinstance(d, list):
            raise StoreError("لم أفهم قائمة الحفظ من GOG.")
        self.blank = not d
        out = {}
        for x in d:
            name = str(x.get("name") or "")
            loc, _, rel = name.partition("/")
            if loc in dirs and x.get("hash") != GOG_CLOUD_GONE:
                if gog_rel(rel) != rel:
                    raise StoreError("في سحابة هذه اللعبة ملف باسم لا يصلح على هذا الجهاز.")
                out[name] = (str(x.get("hash") or ""), _cloud_time(x.get("last_modified")))
        return out

    def raw(self, name):
        return _cloud_http("GET", self._at(name), dict(self.hd, **{"Accept-Encoding": "gzip"}))

    def get(self, name, want):
        """(محتوى الحفظ، وقت تعديله). لا يُقبل ملف لا تطابق بصمته."""
        import gzip
        import hashlib
        import zlib
        b, hd = self.raw(name)
        try:
            if hashlib.md5(b).hexdigest() != want.lower():
                raise ValueError("hash")
            return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b, _cloud_time(hd.get("X-Object-Meta-LocalLastModified"))
        except (OSError, EOFError, ValueError, zlib.error):
            ex = StoreError("وصل ملف حفظ ناقصاً من GOG. لم يتغير شيء على جهازك.")
            ex.bad_file = True
            raise ex

    def put(self, name, data, mtime):
        import datetime
        import gzip
        import hashlib
        z = gzip.compress(data, 6, mtime=0)
        h = hashlib.md5(z).hexdigest()
        _cloud_http("PUT", self._at(name), dict(self.hd, **{
            "Content-Type": "application/octet-stream", "Content-Encoding": "gzip", "Etag": h, "X-Object-Meta-LocalLastModified":
            datetime.datetime.fromtimestamp(int(mtime), datetime.timezone.utc).isoformat()}), z)
        return h

    def delete(self, name):
        try:
            _cloud_http("DELETE", self._at(name), self.hd)
        except StoreError as ex:
            if ex.http != 404:
                raise


# ---------- النسخ الاحتياطية ----------
def gog_cloud_backups(gid):
    """مجلد النسخ الاحتياطية لحفظ اللعبة، أو None إن لم تكن نسخة."""
    d = os.path.join(CACHE_DIR, "save-backups", "gog-%s" % gid)
    return d if os.path.isdir(d) and os.listdir(d) else None


def _cloud_backup_dir(gid, chosen):
    """مجلد جديد لنسخة اليوم. chosen: اختار اللاعب بين حفظين، فلا تُحذف هذه النسخة أبداً."""
    import shutil
    base = os.path.join(CACHE_DIR, "save-backups", "gog-%s" % gid)
    os.makedirs(base, exist_ok=True)
    auto = sorted(n for n in os.listdir(base) if n.endswith(" auto"))
    for n in auto[:max(0, len(auto) - GOG_CLOUD_KEEP + 1)]:
        shutil.rmtree(os.path.join(base, n), True)
    stamp, i = time.strftime("%Y-%m-%d %H.%M.%S"), 0
    while True:
        out = os.path.join(base, stamp + (".%d" % i if i else "") + (" chosen" if chosen else " auto"))
        try:
            os.mkdir(out)
            return out
        except FileExistsError:
            i += 1


def _cloud_write(p, data, mtime=0):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".arabizer-part"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if mtime:
        os.utime(tmp, (mtime, mtime))
    os.replace(tmp, p)


# ---------- المزامنة ----------
def _cloud_read(p):
    """(المحتوى، بصمته) لملف حفظ."""
    import hashlib
    try:
        with open(p, "rb") as f:
            b = f.read()
    except OSError as ex:
        raise StoreError("لا يستطيع البرنامج قراءة ملف الحفظ: " + friendly_error(ex))
    return b, hashlib.md5(b).hexdigest()


def gog_cloud_sync(gid, entry, root, keep=None, busy=None, stop=None, say=None):
    """يزامن حفظ لعبة. يعيد {"state": ...}:
      none: لا حفظ سحابي لها أو لا نعرف مكانه. ok: لا جديد. up / down: رُفع أو نزل، ومعه n عدد الملفات.
      conflict: تغيّر في الجهتين ولم يُمس شيء، ومعه here وcloud (وقت أحدث ملف في كل جهة).
    backup في الرد: مجلد نسخة ما استُبدل. keep: جواب اللاعب عند الاختلاف، «here» أو «cloud». busy(): هل تعمل اللعبة الآن؟ لا
    يُستبدل حفظها وهي تعمل. say(نص): بدأ نقل الملفات. StoreError إن تعذرت، وحينها لا يضيع شيء."""
    with _cloud_lock:
        lock = _cloud_locks.setdefault(gid, threading.Lock())
    with lock:
        try:
            r = _cloud_sync(gid, entry, root, keep, busy or (lambda: False), stop or (lambda: False), say or (lambda t: None))
        except Exception as ex:  # noqa — أي عطل هنا لا يمنع اللعب
            _diag("gog cloud %s: %r" % (gid, ex))
            if gog_cloud_state(gid).get("need") != "conflict":
                _cloud_state_set(gid, need="retry")
            raise ex if isinstance(ex, StoreError) else StoreError("تعذرت مزامنة الحفظ: " + friendly_error(ex))
        _cloud_state_set(gid, ok=r["state"] != "none", need="conflict" if r["state"] == "conflict" else None)
        return r


def gog_cloud_probe(gid, entry, root):
    """هل للعبة حفظ سحابي نعرف مكانه؟ يُسأل قبل أول مزامنة، ولا يقرأ الحفظ."""
    where = gog_cloud_where(entry, root)
    if where:  # وإلا لم يكتمل تجهيز تشغيلها بعد، فلا جواب يُحفظ
        info = gog_cloud_info(gid, where[0], full=False)
        _cloud_state_set(gid, ok=bool(info["locs"] and gog_cloud_dirs(info["locs"], where[1])))


def _cloud_sync(gid, entry, root, keep, busy, stop, say):
    where = gog_cloud_where(entry, root, make=True)
    info = gog_cloud_info(gid, where[0]) if where else {}
    dirs = gog_cloud_dirs(info["locs"], where[1]) if info.get("locs") else None
    if not dirs:
        return {"state": "none"}
    token, user = _cloud_token(info["client"])
    cloud = _GogCloud(token, user, info["client"])
    there = cloud.files(dirs)
    st = gog_cloud_state(gid)
    rec = st.get("files") or {} if st.get("user") == user and st.get("dirs") == dirs else {}  # حساب آخر أو مكان آخر: كأنها أول مرة

    def scan(there):
        names = {_cloud_key(n): n for n in list(rec) + list(there)}
        return {names.get(_cloud_key(n), n): v for n, v in _cloud_local(dirs).items()}
    here = scan(there)
    md5, got = {}, {}

    def same(n):  # لم يتغير هنا منذ آخر مزامنة؟
        p, size, mt = here[n]
        r = rec.get(n)
        md5[n] = r["md5"] if r and r["size"] == size and abs(r["mtime"] - mt) < 0.001 else _cloud_read(p)[1]
        return bool(r) and r["md5"] == md5[n]

    def halt():
        if stop():
            raise StoreError("أُوقفت المزامنة.")

    def fetch(n):
        if n not in got:
            halt()
            say("ينزّل حفظك من GOG")
            got[n] = cloud.get(n, there[n][0])
        return got[n]
    mine = {n for n in here if not same(n)}
    theirs = {n for n in there if (rec.get(n) or {}).get("hash") != there[n][0]}
    if here and there:  # حُذف من جهة وبقي غيره فيها: حذفه اللاعب. أما جهة فارغة كلها فلعبة ثُبّتت من جديد، لا حذف
        mine |= {n for n in rec if n not in here and n in there}
        theirs |= {n for n in rec if n not in there and n in here}
    else:
        mine, theirs = set(here), set(there)
    if mine and theirs:
        for n in sorted(theirs):  # المحتوى نفسه في الجهتين ليس اختلافاً
            if n in here and n in there and _cloud_md5(fetch(n)[0]) == md5[n]:
                mine.discard(n)
                theirs.discard(n)
    if mine and theirs and not keep:
        def newest(ns, side, i):
            return max([side[n][i] for n in ns if n in side] or [v[i] for v in side.values()] or [0])
        return {"state": "conflict", "here": newest(mine, here, 2), "cloud": newest(theirs, there, 1)}
    if keep and not (here if keep == "here" else there):
        raise StoreError("الحفظ الذي اخترته لم يعد موجوداً. لم يتغير شيء.")
    out = {"state": "ok", "n": 0, "backup": None}
    halt()
    if keep == "here" or (mine and keep != "cloud"):
        if keep:  # يصير ما في السحابة مثل هذا الجهاز تماماً
            mine = {n for n in here if n not in there or n in mine or (n in theirs and _cloud_md5(fetch(n)[0]) != md5[n])}
            mine |= set(there) - set(here)
        if mine:
            say("يرفع حفظك إلى GOG")
            back, sent, now5 = _cloud_push(gid, cloud, here, there, mine, bool(keep), halt)
            there = cloud.files(dirs)
            for n, h in sent.items():
                got.pop(n, None)
                if there.get(n, ("",))[0] != h and (n not in there or _cloud_md5(cloud.get(n, there[n][0])[0]) != now5[n]):
                    raise StoreError("تغيّر الحفظ في السحابة أثناء الرفع. أعد المزامنة.")
            md5.update(now5)
            out.update(state="up", n=len(mine), backup=back)
    elif theirs or (mine and keep):
        gone = {n for n in (here if keep else theirs) if n in here and n not in there}
        data = {n: fetch(n) for n in sorted(there) if n in theirs or n in mine or n not in here}
        back = _cloud_backup_dir(gid, bool(keep)) if here else None
        for n, v in here.items():
            _cloud_write(os.path.join(back, "device", *n.split("/")), _cloud_read(v[0])[0], v[2])
        halt()
        if busy():
            raise StoreError("اللعبة تعمل الآن. ينزل حفظ السحابة بعد أن تغلقها.")
        if set(_cloud_local(dirs).values()) != set(here.values()):
            raise StoreError("تغيّر الحفظ على جهازك أثناء المزامنة. أعد المزامنة.")
        for n, (b, mt) in data.items():
            loc, rel = n.split("/", 1)
            _cloud_write(here[n][0] if n in here else _ci_join(dirs[loc], rel.split("/")), b, mt or there[n][1])
            md5[n] = _cloud_md5(b)
        for n in gone:
            os.remove(here[n][0])
        out.update(state="down", n=len(data) + len(gone), backup=back)
        here = {}
    files = {}
    for n, v in scan(there).items():
        if n in there and n in md5:  # تغيّر بعد أن قرأناه: وقته صفر فيُقرأ محتواه في المرة التالية
            files[n] = {"md5": md5[n], "size": v[1], "mtime": v[2] if here.get(n, v)[1:] == v[1:] else 0, "hash": there[n][0]}
    _cloud_state_set(gid, user=user, dirs=dirs, files=files, t=time.time())
    return out


def _cloud_md5(b):
    import hashlib
    return hashlib.md5(b).hexdigest()


def _cloud_push(gid, cloud, here, there, names, chosen, halt):
    """يرفع ملفات الجهاز ويحذف من السحابة ما حُذف هنا. يعيد (مجلد النسخة، بصمات ما رُفع، بصمات محتواه)."""
    out, sent, md5 = None, {}, {}
    if cloud.blank:  # تقول السحابة إنها فارغة: نتأكد قبل أن نكتب فوق حفظ لم نره
        try:
            cloud.raw(min(names))
        except StoreError as ex:
            if ex.http != 404:
                raise
        else:
            raise StoreError("لم تصل قائمة الحفظ من GOG كاملة. أعد المزامنة.")
    data = {n: _cloud_read(here[n][0]) for n in sorted(names) if n in here}
    for n in sorted(set(names) & set(there)):  # النسخة التي ستُستبدل في السحابة، مفكوكة، أو كما هي إن كانت تالفة
        halt()
        out = out or _cloud_backup_dir(gid, chosen)
        p = os.path.join(out, "cloud", *n.split("/"))
        try:
            _cloud_write(p, *cloud.get(n, there[n][0]))
        except StoreError as ex:
            if ex.http or not getattr(ex, "bad_file", False):
                raise
            _cloud_write(p + ".gz", cloud.raw(n)[0])
    for n in sorted(data):
        halt()
        sent[n], md5[n] = cloud.put(n, data[n][0], here[n][2]), data[n][1]
    for n in sorted(set(names) - set(here)):  # الحذف آخراً: انقطاع قبله يترك ملفاً زائداً لا ناقصاً
        cloud.delete(n)
    return out, sent, md5
