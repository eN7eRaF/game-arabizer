# @arabizer-part indent=0
# =====================================================================
# ألعابي في المنصات: ربط حسابات Steam وEpic وGOG وitch.io وAmazon Games، عرض كل ألعابك، وتثبيتها بضغطة
# =====================================================================
# الدخول دائماً من صفحة المنصة الرسمية في متصفحك؛ البرنامج لا يرى كلمة المرور ولا يحفظها.
# رمز الدخول (refresh) في سلسلة المفاتيح أو ملف خاص (store_secret.py)، ورمز الوصول في الذاكرة فقط. وفي stores.json اسم الحساب ورقمه.
STORES_FILE = os.path.join(CACHE_DIR, "stores.json")
STORE_ORDER = ("steam", "epic", "gog", "itch", "amazon")
STORE_NAMES = {"steam": "Steam", "epic": "Epic Games", "gog": "GOG", "itch": "itch.io", "amazon": "Amazon Games", "f95": "F95zone"}
STORE_ART_DIR = os.path.join(CACHE_DIR, "store_art")
STORE_OS = {"windows": "Windows", "mac": "macOS", "linux": "Linux"}


def store_runs_on(g, os_="all"):
    """هل تعمل اللعبة على النظام المختار؟ os_: all/windows/mac/linux/deck/here."""
    w = g.get("works") or []
    if os_ == "deck":
        return (g.get("deck") or 0) >= 2
    if os_ == "here":  # نسخة لنظامك، أو ويندوز عبر مشغّل (GameHub / Proton). بلا نظام معروف: لا نخفيها
        here = "mac" if sys.platform == "darwin" else "windows" if os.name == "nt" else "linux"
        return not w or here in w or here != "windows" and "windows" in w
    return os_ not in STORE_OS or os_ in w


def store_new_games(games, lib, ignored=()):
    """ألعاب ثبّتها متجرها على هذا الجهاز ولم تدخل المكتبة، الأكثر لعباً أولاً. ignored: ما أزاله المستخدم بنفسه."""
    ab = os.path.abspath
    inside = lambda p, paths: any(x == p or x.startswith(p + os.sep) for x in paths)  # noqa: E731
    known = [ab(e["path"]) for e in lib if e.get("path")] + [ab(p) for p in ignored]
    out = [g for g in games if g.get("path") and not g.get("in_lib") and not inside(ab(g["path"]), known)]
    return sorted(out, key=lambda g: (-(g.get("playtime") or 0), g["title"].lower()))


EPIC_CLIENT = ("34a02cf8f4414e29b15921876da36f9a", "daafbccc737745039dffe53d94fc76cf")  # عميل Epic Launcher العام
EPIC_UA = "UELauncher/11.0.1-14907503+++Portal+Release-Live Windows/10.0.19041.1.256.64bit"
EPIC_OAUTH = "https://account-public-service-prod03.ol.epicgames.com/account/api/oauth/token"
EPIC_LOGIN_URL = ("https://www.epicgames.com/id/login?redirectUrl=" + urllib.parse.quote(
    "https://www.epicgames.com/id/api/redirect?clientId=%s&responseType=code" % EPIC_CLIENT[0], safe=""))
GOG_CLIENT = ("46899977096215655", "9d85c43b1482497dbbce61f6e4aa173a433796eeae2ca8c5f6129f2dc4de46d9")  # عميل GOG Galaxy العام
GOG_REDIRECT = "https://embed.gog.com/on_login_success?origin=client"
GOG_LOGIN_URL = ("https://auth.gog.com/auth?client_id=%s&redirect_uri=%s&response_type=code&layout=client2"
                 % (GOG_CLIENT[0], urllib.parse.quote(GOG_REDIRECT, safe="")))
STEAM_KEY_URL = "https://steamcommunity.com/dev/apikey"


class StoreError(RuntimeError):
    """http: رمز رد المنصة (0 = لم يصل رد). code: اسم الخطأ عندها. url: صفحة تطلب من اللاعب إكمالها."""

    def __init__(self, msg="", http=0, code="", url=""):
        super().__init__(msg)
        self.http, self.code, self.url = http, code, url


_STORES_LOCK = threading.RLock()  # قراءة stores.json ثم كتابته خطوة واحدة: خيطان معاً كانا يمحوان تعديل أحدهما


# ---------- التخزين ----------
def stores_load():
    try:
        with open(STORES_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def stores_save(d):
    os.makedirs(CACHE_DIR, exist_ok=True)
    tmp = STORES_FILE + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    replace_busy(tmp, STORES_FILE)


def store_account(kind):
    """حساب منصة مرتبط: {"name": ...} أو None. F95zone في ملف الإعدادات، ومثله itch.io لمن دخل بإصدار سابق حتى يُنقل."""
    if kind == "f95":
        c = load_cfg()
        return {"name": c.get("f95_user") or ""} if c.get("f95_cookie") else None
    a = stores_load().get(kind)
    a = a if isinstance(a, dict) and a else None
    if kind == "itch" and not a:
        c = load_cfg()
        a = {"name": c.get("itch_user") or ""} if c.get("itch_key") else None
    return a


def _store_set(kind, acc):
    with _STORES_LOCK:
        d = stores_load()
        if acc is None:
            d.pop(kind, None)
        else:
            d[kind] = acc
        stores_save(d)


def store_install_set(keys, dest):
    """يسجّل مجلد لعبة ثبّتها البرنامج. أول مفتاح يُستبدل، والبقية تُكتب إن لم تكن مسجّلة."""
    with _STORES_LOCK:
        d = stores_load()
        inst = d.setdefault("installs", {})
        inst[keys[0]] = dest
        for k in keys[1:]:
            inst.setdefault(k, dest)
        stores_save(d)


def store_logout_list_only(kind):
    """يفك ربط قائمة الألعاب فقط (لا دخول SteamCMD): حين يتغير الحساب أثناء الدخول الموحّد."""
    _store_set(kind, None)
    try:
        os.remove(_owned_cache(kind))
    except OSError:
        pass


def store_logout(kind):
    if kind == "f95":
        f95_logout()
    elif kind in STORE_LOGINS:
        ses = _amazon_session() if kind == "amazon" and store_account(kind) else None
        with _STORES_LOCK:
            _store_gen[kind] = _store_gen.get(kind, 0) + 1  # تجديد جارٍ الآن لا يعيد الحساب بعد الخروج
            _store_access.pop(kind, None)
            _store_set(kind, None)
            kind == "itch" and _itch_cfg_forget()
        secret_delete(kind)
        if ses:
            threading.Thread(target=amazon_release, args=ses, daemon=True).start()
    else:
        _store_set(kind, None)
    if kind == "steam":  # خروج واحد: قائمة الألعاب ودخول SteamCMD (تحميل ألعاب ويندوز على الماك) معاً
        steamcmd_logout()
        steam_agent_logout()
        steam_profile_forget()
    _owned_forget(kind)


def _owned_forget(kind):
    """يحذف قائمة ألعاب الحساب المحفوظة: خرج، أو دخل حساب آخر."""
    for f in (_owned_cache(kind), kind == "itch" and os.path.join(CACHE_DIR, "itch_owned.json")):
        try:
            f and os.remove(f)
        except OSError:
            pass


def _owned_cache(kind):
    return os.path.join(CACHE_DIR, "store_owned_%s.v3.json" % kind)  # v3: أنظمة itch من traits


# ---------- الاتصال ----------
def _sreq(url, form=None, headers=None, auth=None, ua=None, timeout=40, text=False, body=None):
    """طلب HTTP للمنصات (نموذج form، أو JSON في body، أو GET) مع curl بديلاً عند مشاكل شهادات SSL في بايثون الماك."""
    import base64
    import urllib.error
    hd = {"User-Agent": ua or ("GameArabizer/" + VERSION), "Accept": "application/json, text/html;q=0.8"}
    hd.update(headers or {})
    if auth:
        hd["Authorization"] = "Basic " + base64.b64encode(("%s:%s" % auth).encode()).decode()
    data = urllib.parse.urlencode(form).encode() if form is not None else None
    if data is not None:
        hd["Content-Type"] = "application/x-www-form-urlencoded"
    elif body is not None:
        data, hd["Content-Type"] = json.dumps(body).encode(), "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=hd), timeout=timeout) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise _sreq_error(e.code, e.read(), e.reason)
    except urllib.error.URLError as e:
        if not re.search(r"SSL|CERTIFICATE|certificate", str(e)):
            raise StoreError(friendly_error(e))
        args = []
        for k, v in hd.items():
            args += ["-H", "%s: %s" % (k, v)]
        if data is not None:
            args += ["--data-binary", data.decode()]
        # ‎--no-fail‎ مع رمز الرد في آخر سطر: سبب الرفض يصل كما في الطلب العادي (‎--fail‎ يخفيه)
        raw, _, code = _curl(args + ["--no-fail", "-w", "\n%{http_code}", url], timeout).rpartition(b"\n")
        if int(code or 0) >= 400:
            raise _sreq_error(int(code), raw, "")
    s = raw.decode("utf-8", "replace")
    return s if text else json.loads(s)


def _sreq_error(http, body, reason):
    msg = code = url = ""
    try:
        j = json.loads(body.decode("utf-8", "replace"))
        in_ = j.get("response")  # Amazon: {"response": {"error": {code, message}}}
        j = in_["error"] if isinstance(in_, dict) and isinstance(in_.get("error"), dict) else j
        msg = j.get("errorMessage") or j.get("error_description") or j.get("message") or j.get("error") or ""
        code, url = str(j.get("errorCode") or j.get("code") or j.get("error") or ""), str(j.get("continuationUrl") or "")
    except (ValueError, AttributeError):
        pass
    return StoreError("HTTP %d %s" % (http, msg or reason), http=http, code=code, url=url)


def store_code_from(text, kind):
    """يستخرج رمز الدخول مما لصقه المستخدم: صفحة JSON من Epic، أو رابط صفحة النجاح من GOG، أو الرمز وحده."""
    t = (text or "").strip()
    if kind == "epic":
        m = re.search(r'"authorizationCode"\s*:\s*"([0-9a-fA-F]{32})"', t) or re.fullmatch(r"\s*([0-9a-fA-F]{32})\s*", t)
        return m.group(1) if m else None
    if kind == "gog":
        m = re.search(r"[?&]code=([\w\-.~]+)", t)
        if m:
            return m.group(1)
        return t if re.fullmatch(r"[\w\-.~]{20,}", t) else None
    return None


# ---------- Steam ----------
def _st_text(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def _st_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _vdf_blocks(text):
    """كتل المستوى الثاني في VDF نصي: {"76561...": {"AccountName": ..., ...}}."""
    out, cur, depth = {}, None, 0
    key = None
    for tok in re.findall(r'"((?:[^"\\]|\\.)*)"|([{}])', text):
        s, br = tok
        if br == "{":
            depth += 1
            if depth == 2 and key is not None:
                cur = out.setdefault(key, {})
            key = None
        elif br == "}":
            depth -= 1
            if depth < 2:
                cur = None
        elif key is None:
            key = s
        else:
            if cur is not None and depth == 2:
                cur[key] = s
            key = None
    return out


def steam_local_users():
    """حسابات Steam المسجّلة في برنامج Steam على هذا الجهاز: [(steamid64, الاسم)] الأحدث أولاً."""
    out = []
    for sr in steam_roots():
        try:
            t = _st_text(os.path.join(sr, "config", "loginusers.vdf"))
        except OSError:
            continue
        for sid, v in _vdf_blocks(t).items():
            if re.fullmatch(r"7656\d{13}", sid) and all(sid != x[0] for x in out):
                out.append((sid, v.get("PersonaName") or v.get("AccountName") or sid, v.get("MostRecent") == "1"))
    out.sort(key=lambda x: not x[2])
    return [(a, b) for a, b, _ in out]


def steam_resolve(text):
    """SteamID64 من رابط الملف الشخصي أو الرقم نفسه أو الاسم المخصص (steamcommunity.com/id/xxx)."""
    t = (text or "").strip()
    m = re.search(r"(7656\d{13})", t)
    if m:
        return m.group(1)
    m = re.search(r"steamcommunity\.com/id/([\w\-]+)", t) or re.fullmatch(r"([\w\-]{2,32})", t)
    if not m:
        return None
    x = _sreq("https://steamcommunity.com/id/%s/?xml=1" % m.group(1), text=True)
    m2 = re.search(r"<steamID64>(\d+)</steamID64>", x)
    return m2.group(1) if m2 else None


def steam_parse_games_page(html_text):
    """ألعاب ملف Steam العام من صفحة games (بلا مفتاح): [{appid, name}]."""
    import html as _h
    m = re.search(r'data-profile-gameslist="([^"]+)"', html_text)
    if m:
        try:
            return [{"appid": g.get("appid"), "name": g.get("name")} for g in json.loads(_h.unescape(m.group(1))).get("rgGames") or []]
        except ValueError:
            pass
    xs = re.findall(r"<appID>(\d+)</appID>\s*<name>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</name>", html_text, re.S)
    if xs:  # صيغة ?xml=1
        return [{"appid": int(a), "name": _h.unescape(n)} for a, n in xs]
    m = re.search(r"var\s+rgGames\s*=\s*(\[.*?\]);\s*\n", html_text, re.S)
    if m:
        try:
            return [{"appid": g.get("appid"), "name": g.get("name")} for g in json.loads(m.group(1))]
        except ValueError:
            pass
    return None


def steam_link(steamid, key="", cookie=None, via=None):
    """cookie: جلسة الدخول من صفحة Steam الرسمية (فتظهر ألعابك حتى لو كانت قائمتك خاصة)."""
    sid = steam_resolve(steamid) if not str(steamid).isdigit() or len(str(steamid)) != 17 else str(steamid)
    if not sid:
        raise StoreError("لم أتعرف على حساب Steam هذا. الصق رابط ملفك الشخصي في Steam.")
    acc = {"id": sid, "key": (key or "").strip(), "name": ""}
    if via:
        acc["via"] = via
    if cookie:
        acc["cookie"] = cookie
    for s, n in steam_local_users():
        if s == sid:
            acc["name"] = n
    _store_set("steam", acc)
    try:
        games = store_owned("steam", refresh=True)
    except StoreError:
        _store_set("steam", None)
        raise
    if not acc["name"]:
        try:
            x = _sreq("https://steamcommunity.com/profiles/%s/?xml=1" % sid, text=True)
            m = re.search(r"<steamID><!\[CDATA\[(.*?)\]\]></steamID>", x)
            if m:
                acc["name"] = m.group(1)
                _store_set("steam", acc)
        except Exception:  # noqa
            pass
    return acc, len(games)


def steam_store_items(appids):
    """معلومات ألعاب Steam دفعة واحدة (IStoreBrowseService، بلا مفتاح): {appid: {name, type, works, deck}}.
    type: ‏0 لعبة، ‏4 محتوى إضافي، ‏6 برنامج…؛ deck: ‏3 موثّقة، ‏2 تعمل، ‏1 لا تعمل، ‏0 غير معروفة."""
    out = {}
    ids = [int(a) for a in appids if str(a).isdigit()]
    for i in range(0, len(ids), 200):
        q = {"ids": [{"appid": a} for a in ids[i:i + 200]], "context": {"language": "english", "country_code": "US"},
             "data_request": {"include_platforms": True, "include_basic_info": True}}
        try:
            d = _sreq("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json=" +
                      urllib.parse.quote(json.dumps(q, separators=(",", ":"))))
        except Exception as ex:  # noqa
            _diag("steam store items: %r" % ex)
            break
        for it in (d.get("response") or {}).get("store_items") or []:
            pl = it.get("platforms") or {}
            works = [w for w in ("windows", "mac", "linux") if pl.get(w) or (w == "linux" and pl.get("steamos_linux"))]
            parent = (it.get("related_items") or {}).get("parent_appid")
            out[str(it.get("appid"))] = {"name": it.get("name") or "", "type": int(it.get("type") or (4 if parent else 0)),
                                         "works": works, "deck": int(pl.get("steam_deck_compat_category") or 0)}
    return out


def steam_platforms(appids):
    """{appid: (الأنظمة، توافق Steam Deck)}."""
    return {a: (v["works"], v["deck"]) for a, v in steam_store_items(appids).items()}


def _steam_owned_cmd():
    """ألعابك من دخول SteamCMD نفسه (licenses_print) ومعلوماتها من متجر ستيم: لا تحتاج قائمة عامة ولا مفتاح API."""
    try:
        ids = steamcmd_licenses(steamcmd_user())
    except StoreError as e:
        if str(e) == "LOGIN":
            raise StoreError("انتهى دخول Steam. اخرج من Steam ثم ادخل من جديد.")
        raise
    info = steam_store_items(ids)
    out = []
    for a in ids:
        it = info.get(a)
        if it and it["type"] == 0 and it["name"]:
            out.append({"key": "steam:" + a, "store": "steam", "id": a, "title": it["name"],
                        "image": "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/header.jpg" % a,
                        "url": "https://store.steampowered.com/app/%s" % a, "playtime": 0,
                        "works": it["works"], "deck": it["deck"]})
    if not out:
        raise StoreError("لم يُرجع Steam ألعاب حسابك. حاول «تحديث القوائم» بعد قليل.")
    return out


def _steam_owned(acc):
    if acc.get("via") == "agent":  # وكيلنا (دخول QR): كل الألعاب مع وقت اللعب وآخر تشغيل
        try:
            out = steam_agent_owned()
        except StoreError as e:
            if str(e) == "LOGIN":
                raise StoreError("انتهى دخول Steam. اخرج من Steam ثم ادخل من جديد.")
            raise
        pl = steam_platforms([g["id"] for g in out])
        for g in out:
            g["works"], g["deck"] = pl.get(g["id"], ([], 0))
        return out
    if acc.get("via") == "steamcmd":  # الدخول الموحّد على الماك
        try:
            return _steam_owned_cmd()
        except StoreError as e:
            if "انتهى دخول" in str(e):
                raise
            _diag("steam owned via steamcmd: %s — القائمة العامة بدلها" % e)
    sid = acc["id"]
    if acc.get("key"):
        d = _sreq("https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/?" + urllib.parse.urlencode(
            {"key": acc["key"], "steamid": sid, "include_appinfo": 1, "include_played_free_games": 1}))
        games = (d.get("response") or {}).get("games")
        if games is None:
            raise StoreError("Steam لم يُرجع ألعابك: تأكد أن المفتاح صحيح.")
    else:
        games = None
        for u in ("https://steamcommunity.com/profiles/%s/games/?tab=all&xml=1", "https://steamcommunity.com/profiles/%s/games/?tab=all"):
            try:
                games = steam_parse_games_page(_sreq(u % sid, text=True, ua=BROWSER_UA,
                                                     headers={"Cookie": acc["cookie"]} if acc.get("cookie") else None))
            except StoreError:
                games = None
            if games:
                break
        if not games:
            raise StoreError("قائمة ألعابك في Steam خاصة. اجعل «تفاصيل الألعاب» عامة في إعدادات الخصوصية، "
                             "أو أضف مفتاح Steam Web API المجاني.")
    out = []
    for g in games:
        a = str(g.get("appid") or "")
        if a and g.get("name"):
            out.append({"key": "steam:" + a, "store": "steam", "id": a, "title": g["name"],
                        "image": "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/header.jpg" % a,
                        "url": "https://store.steampowered.com/app/%s" % a,
                        "playtime": int(g.get("playtime_forever") or 0) * 60})
    pl = steam_platforms([g["id"] for g in out])
    for g in out:
        g["works"], g["deck"] = pl.get(g["id"], ([], 0))
    return out


# ---------- رموز GOG وEpic وAmazon ----------
_store_access = {}  # {المنصة: (رمز الوصول، وقت انتهائه)} في الذاكرة فقط
_store_gen = {}  # يزيد مع كل دخول وخروج: رد تجديد بدأ قبله يُهمل
_STORE_LOCK = {k: threading.Lock() for k in ("epic", "gog", "itch", "amazon")}  # تجديد واحد في الوقت نفسه: الرمز القديم يبطل بعده


def _epic_oauth(form):
    return _sreq(EPIC_OAUTH, form=dict(form, token_type="eg1"), auth=EPIC_CLIENT, ua=EPIC_UA)


def _gog_oauth(form):
    return _sreq("https://auth.gog.com/token?" + urllib.parse.urlencode(
        dict(form, client_id=GOG_CLIENT[0], client_secret=GOG_CLIENT[1])))


STORE_TOKENS = {"epic": _epic_oauth, "gog": _gog_oauth, "amazon": lambda form: _amazon_oauth(form)}  # amazon_api.py
STORE_CLOUDS = ("gog", "epic")  # لها حفظ سحابي
STORE_LOGINS = tuple(STORE_TOKENS) + ("itch",)  # منصات يدخلها اللاعب بنافذة store_login، وسرّها في store_secret.py


def _store_keep(kind, r, old=None, gen=None):
    """يحفظ رد الدخول أو التجديد، ويعيد بيانات الحساب بلا رموز. old: الحساب قبل التجديد (None = دخول جديد)."""
    exp = time.time() + int(r.get("expires_in") or 3600) - 120
    with _STORES_LOCK:
        if old is None:
            _store_gen[kind] = _store_gen.get(kind, 0) + 1
            was, now = (store_account(kind) or {}).get("id"), r.get("account_id") or r.get("user_id")
            if was and str(was) != str(now):  # حساب آخر: قائمة السابق لا تظهر له
                _owned_forget(kind)
        elif gen != _store_gen.get(kind, 0):
            raise StoreError("لم تدخل بحسابك في %s بعد." % STORE_NAMES[kind])  # خرج أثناء التجديد
        acc = dict(old or {})
        ref = r.get("refresh_token") or acc.get("refresh")
        acc.update(name=r.get("displayName") or acc.get("name") or "",
                   id=r.get("account_id") or r.get("user_id") or acc.get("id"))
        if r.get("device"):  # Amazon: رقم هذا الجهاز عنده، ويُطلب مع القائمة
            acc["device"] = r["device"]
        _store_access[kind] = (r["access_token"], exp)
        if ref and "refresh" not in acc:
            try:
                secret_save(kind, ref)
                ref = None
            except OSError as ex:
                _diag("%s secret save: %r" % (kind, ex))
        if ref:  # دخول من إصدار سابق لم يُنقل بعد (store_secrets_move): يبقى حيث كان
            acc.update(refresh=ref, access=r["access_token"], expires=exp)
        _store_set(kind, acc)
    return {k: v for k, v in acc.items() if k not in ("access", "refresh", "expires")}


def _store_login(kind, code, **extra):
    with _STORE_LOCK[kind]:
        return _store_keep(kind, STORE_TOKENS[kind](dict(extra, grant_type="authorization_code", code=code)))


def _store_token(kind, left=0):
    """رمز وصول صالح (left: ثوانٍ تبقى له على الأقل). لا يقول «انتهت الجلسة» إلا إن رفضت المنصة الرمز نفسه (400 أو 401)؛ ما عداه عطل مؤقت."""
    nm = STORE_NAMES[kind]
    with _STORE_LOCK[kind]:
        with _STORES_LOCK:
            gen, a = _store_gen.get(kind, 0), store_account(kind)
        if not a:
            raise StoreError("لم تدخل بحسابك في %s بعد." % nm)
        tok, exp = _store_access.get(kind) or (a.get("access"), float(a.get("expires") or 0))
        if tok and time.time() + left < exp:
            return tok
        ref = a.get("refresh") or secret_load(kind)
        ended = "انتهت جلسة %s. ادخل من جديد." % nm
        if not ref:
            raise StoreError(ended)
        try:
            r = STORE_TOKENS[kind]({"grant_type": "refresh_token", "refresh_token": ref})
        except StoreError as e:
            _diag("%s token: %s %s" % (kind, e, e.code))
            if e.http in (400, 401):
                raise StoreError(ended)
            raise StoreError("تعذر الوصول إلى %s الآن." % nm)
        _store_keep(kind, r, a, gen)
        return _store_access[kind][0]


def store_secrets_move():
    """ينقل رموز من دخل بإصدار سابق من stores.json إلى سلسلة المفاتيح، بلا خروج: النسخة القديمة لا تُحذف إلا بعد
    قراءة الجديدة كما هي. يعمل بعد أن يثبت أن الإصدار سليم، فالإصدار السابق (إن رجع إليه الحارس) يجد دخوله."""
    for kind in STORE_TOKENS:
        if not (store_account(kind) or {}).get("refresh"):
            continue
        with _STORE_LOCK[kind], _STORES_LOCK:
            a = store_account(kind) or {}
            ref = a.get("refresh")
            if not ref:
                continue
            try:
                secret_save(kind, ref)
                if secret_load(kind) != ref:
                    raise OSError("القراءة لا تطابق")
            except (OSError, StoreError) as ex:
                _diag("%s secret move: %r" % (kind, ex))
                continue
            if a.get("access"):
                _store_access.setdefault(kind, (a["access"], float(a.get("expires") or 0)))
            _store_set(kind, {k: v for k, v in a.items() if k not in ("access", "refresh", "expires")})
    _itch_secret_move()


# ---------- حساب itch.io ----------
def _itch_cfg_forget():
    c = load_cfg()
    if "itch_key" in c or "itch_user" in c:
        c.pop("itch_key", None)
        c.pop("itch_user", None)
        save_cfg(c)


def itch_profile(key=None):
    """صاحب المفتاح، بلا غير ما تعرضه البطاقة (في الرد أكثر منه)."""
    d = itch_api("profile", key) or {}
    u = d.get("user") or {}
    if not u.get("id"):
        raise StoreError("انتهت جلسة itch.io. ادخل من جديد." if d.get("errors") else "رد itch.io ناقص.", http=401 if d.get("errors") else 0)
    pic = str(u.get("still_cover_url") or u.get("cover_url") or "")
    return {"name": u.get("display_name") or u.get("username") or "", "username": u.get("username") or "", "id": u["id"],
            "avatar": pic if pic.startswith("https://") else "", "url": u.get("url") or ""}


def itch_login(key):
    """يدخل بمفتاح الحساب بعد أن يقبله itch.io. الحساب السابق يبقى إن رُفض."""
    key = (key or "").strip()
    if not key:
        raise StoreError("الصق المفتاح أولاً.")
    acc = itch_profile(key)
    with _STORE_LOCK["itch"], _STORES_LOCK:
        was = store_account("itch")
        if was and was.get("id") != acc["id"]:
            _owned_forget("itch")
        try:
            secret_save("itch", key)
        except OSError as ex:
            _diag("itch secret save: %r" % ex)
            raise StoreError("تعذر حفظ الدخول على جهازك. تأكد من المساحة الفارغة ثم حاول من جديد.")
        _store_set("itch", acc)
        _store_access["itch"] = (key, float("inf"))
        _itch_cfg_forget()
    return acc


def _itch_secret_move():
    """مفتاح من دخل بإصدار سابق: من ملف الإعدادات إلى سلسلة المفاتيح، بشروط store_secrets_move نفسها."""
    with _STORE_LOCK["itch"], _STORES_LOCK:
        key = (load_cfg().get("itch_key") or "").strip()
        if not key:
            return
        try:
            secret_save("itch", key)
            if secret_load("itch") != key:
                raise OSError("القراءة لا تطابق")
        except (OSError, StoreError) as ex:
            _diag("itch secret move: %r" % ex)
            return
        _store_set("itch", store_account("itch"))
        _store_access["itch"] = (key, float("inf"))
        _itch_cfg_forget()


# ---------- Epic ----------
def epic_step_url(ex):
    """الصفحة التي يطلب Epic إكمالها قبل الدخول (شروط جديدة، تأكيد البريد)، أو None إن كان الخطأ غير ذلك."""
    if not str(getattr(ex, "code", "")).endswith("corrective_action_required"):
        return None
    u = urllib.parse.urlparse(ex.url)
    ours = u.scheme == "https" and re.search(r"(^|\.)epicgames\.com$", u.hostname or "")
    return ex.url if ours else "https://www.epicgames.com/account/personal"


def epic_login(pasted):
    code = store_code_from(pasted, "epic")
    if not code:
        raise StoreError("الصق كل ما ظهر في الصفحة بعد الدخول (فيه authorizationCode).")
    return _store_login("epic", code)


def _epic_token():
    return _store_token("epic")


EPIC_CATALOG = os.path.join(CACHE_DIR, "epic_catalog.json")
EPIC_CATALOG_AGE = 14 * 86400  # Epic يُسأل عن كل لعبة بطلب: ما عُرف اسمه وصورته لا يُسأل عنه مع كل تحديث للقائمة


def _epic_catalog_load():
    """{رقم العنصر: {t, g: بيانات اللعبة، أو None لمحتوى إضافي}} كما عُرفت آخر مرة."""
    try:
        with open(EPIC_CATALOG, encoding="utf-8") as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if "t" in v and "g" in v}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def _epic_catalog_save(d):
    try:
        with open(EPIC_CATALOG + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        replace_busy(EPIC_CATALOG + ".tmp", EPIC_CATALOG)
    except OSError:
        pass


def _epic_owned(acc, progress=None):
    tok = _epic_token()
    hd = {"Authorization": "bearer " + tok}
    recs, cursor = [], None
    for _ in range(60):
        u = "https://library-service.live.use1a.on.epicgames.com/library/api/public/items?includeMetadata=true"
        d = _sreq(u + ("&cursor=" + urllib.parse.quote(cursor) if cursor else ""), headers=hd, ua=EPIC_UA)
        recs += d.get("records") or []
        cursor = (d.get("responseMetadata") or {}).get("nextCursor")
        if not cursor:
            break
    recs = [r for r in recs if r.get("appName") and r.get("namespace") not in ("ue", None)
            and r.get("sandboxType") != "PRIVATE"]

    known, now = _epic_catalog_load(), time.time()

    def one(r):
        was = known.get(r["catalogItemId"])
        if was and now - was["t"] < EPIC_CATALOG_AGE and (was["g"] or {"id": r["appName"]})["id"] == r["appName"]:
            return was["g"]
        try:
            d = _sreq("https://catalog-public-service-prod06.ol.epicgames.com/catalog/api/shared/namespace/%s/bulk/items?"
                      "id=%s&includeDLCDetails=true&includeMainGameDetails=true&country=US&locale=en"
                      % (r["namespace"], r["catalogItemId"]), headers=hd, ua=EPIC_UA)
            it = d.get(r["catalogItemId"]) or {}
        except Exception:  # noqa
            it = {}
        if not it and was:  # تعذر الآن: ما عرفناه من قبل أصدق من اسم داخلي
            return was["g"]
        g = game(r, it)
        if it:
            known[r["catalogItemId"]] = {"t": now, "g": g}
        return g

    def game(r, it):
        if it.get("mainGameItem") or any((c.get("path") or "").startswith("addons") for c in it.get("categories") or []):
            return None  # محتوى إضافي (DLC) لا لعبة
        imgs = {k.get("type"): k.get("url") for k in it.get("keyImages") or []}
        plats = {x.lower() for ri in it.get("releaseInfo") or [] for x in ri.get("platform") or []}
        return {"key": "epic:" + r["appName"], "store": "epic", "id": r["appName"], "title": it.get("title") or r["appName"],
                "image": imgs.get("DieselGameBox") or imgs.get("OfferImageWide") or imgs.get("DieselGameBoxTall") or "",
                "tall": imgs.get("DieselGameBoxTall") or "", "ns": r["namespace"], "catalog": r["catalogItemId"],
                "works": [w for w in ("windows", "mac", "linux") if w in plats or (w == "windows" and "win32" in plats)],
                "url": "https://store.epicgames.com/browse?q=" + urllib.parse.quote(it.get("title") or r["appName"])}
    from concurrent.futures import ThreadPoolExecutor
    out = []
    with ThreadPoolExecutor(8) as ex:
        for i, g in enumerate(ex.map(one, recs), 1):
            if g:
                out.append(g)
            if progress and (i % 10 == 0 or i == len(recs)):
                progress(i, len(recs))
    here = {r["catalogItemId"] for r in recs}
    _epic_catalog_save({k: v for k, v in known.items() if k in here})
    return out


# ---------- GOG ----------
def gog_login(pasted):
    code = store_code_from(pasted, "gog")
    if not code:
        raise StoreError("الصق رابط الصفحة التي وصلت إليها بعد الدخول (فيه code=).")
    acc = _store_login("gog", code, redirect_uri=GOG_REDIRECT)
    try:
        store_profile_fetch("gog")
        acc["name"] = (store_account("gog") or acc).get("name") or ""
    except Exception as ex:  # noqa — دخل فعلاً: الاسم والصورة تجلبهما البطاقة لاحقاً
        _diag("gog profile after login: %r" % ex)
    return acc


def _gog_token():
    return _store_token("gog")


def _gog_owned(acc, progress=None):
    hd = {"Authorization": "Bearer " + _gog_token()}
    out, page, pages = [], 1, 1
    while page <= pages and page <= 100:
        d = _sreq("https://embed.gog.com/account/getFilteredProducts?mediaType=1&page=%d" % page, headers=hd)
        pages = int(d.get("totalPages") or 1)
        for p in d.get("products") or []:
            img = p.get("image") or ""
            out.append({"key": "gog:%s" % p.get("id"), "store": "gog", "id": str(p.get("id")), "title": p.get("title") or "",
                        "image": ("https:" + img + "_392.jpg") if img.startswith("//") else img,
                        "url": "https://www.gog.com" + (p.get("url") or ""),
                        "works": [k.lower() for k, v in (p.get("worksOn") or {}).items() if v]})
        if progress:
            progress(len(out), int(d.get("totalProducts") or len(out)))
        page += 1
    return out


def gog_pick_installer(installers, plat=None, lang="en"):
    """أنسب مثبّت للعبة GOG: نسخة النظام نفسه أولاً، ثم ويندوز. يعيد (المثبّت، نظامه) أو (None, None)."""
    plat = plat or ("mac" if sys.platform == "darwin" else "windows" if os.name == "nt" else "linux")
    for want in (plat, "windows"):
        cand = [i for i in installers or [] if i.get("os") == want and i.get("files")]
        if cand:
            cand.sort(key=lambda i: (i.get("language") != lang, i.get("language") != "en"))
            return cand[0], want
    return None, None


# ---------- itch.io ----------
def _itch_plats(o):
    """أنظمة لعبة أو ملف في itch.io بأي صيغة يرجعها: traits (‏api.itch.io: "p_windows")، أو p_windows: true
    (الصيغة القديمة)، أو platforms: {"windows": "all"}."""
    o = o or {}
    tr = set(o.get("traits") or [])
    pl = o.get("platforms") or {}
    out = set()
    for name, keys in (("windows", ("p_windows", "windows")), ("mac", ("p_osx", "osx", "macos")),
                       ("linux", ("p_linux", "linux")), ("android", ("p_android", "android"))):
        if any(o.get(k) for k in keys if k.startswith("p_")) or any(k in tr for k in keys) or \
                (isinstance(pl, dict) and any(pl.get(k) for k in keys)):
            out.add(name)
    return out


def _itch_game(g, dl_key=None):
    return {"key": "itch:%s" % g["id"], "store": "itch", "id": str(g["id"]), "title": g.get("title") or "",
            "image": g.get("cover_url") or g.get("still_cover_url") or "", "url": g.get("url") or "",
            "dl_key": dl_key, "works": [n for n in ("windows", "mac", "linux") if n in _itch_plats(g)]}


def _itch_pages(path, field, per=200, limit=50):
    out, page = [], 1
    while page <= limit:
        d = itch_api("%s%spage=%d&per_page=%d" % (path, "&" if "?" in path else "?", page, per)) or {}
        if d.get("errors"):  # مفتاح مرفوض برد 200: ليس قائمة فارغة
            raise StoreError("itch.io: %s" % d["errors"])
        xs = d.get(field) or []
        out += xs
        if len(xs) < int(d.get("per_page") or per) or not xs:
            break
        page += 1
    return out


def itch_app_dirs():
    """مجلدات برنامج itch الرسمي (ما ثبّته منه)."""
    h = os.path.expanduser("~")
    return [d for d in (os.path.join(h, "Library", "Application Support", "itch", "apps"),
                        os.path.join(h, ".config", "itch", "apps"),
                        os.path.join(os.environ.get("APPDATA") or os.path.join(h, "AppData", "Roaming"), "itch", "apps"))
            if os.path.isdir(d)]


def itch_app_installed():
    """ألعاب ثبّتها برنامج itch: {game_id: (مجلدها، بيانات اللعبة)} من .itch/receipt.json.gz."""
    import gzip
    out = {}
    for base in itch_app_dirs():
        try:
            names = os.listdir(base)
        except OSError:
            continue
        for n in names:
            d = os.path.join(base, n)
            rc = os.path.join(d, ".itch", "receipt.json.gz")
            try:
                with gzip.open(rc, "rt", encoding="utf-8") as f:
                    g = (json.load(f) or {}).get("game") or {}
            except (OSError, ValueError):
                continue
            if g.get("id"):
                out[str(g["id"])] = (d, g)
    return out


def _itch_owned(acc):
    """كل مكتبتك في itch.io: المشتراة والمجانية التي أخذتها (owned-keys)، وألعاب مجموعاتك (Collections)،
    وما ثبّته برنامج itch على هذا الجهاز."""
    out, seen = [], set()

    def add(g, dl_key=None):
        if g and g.get("id") and g["id"] not in seen:
            seen.add(g["id"])
            out.append(_itch_game(g, dl_key))
    for k in _itch_pages("profile/owned-keys", "owned_keys"):
        add(k.get("game"), k.get("id"))
    try:  # المجموعات: ألعاب مجانية أضفتها لمكتبتك دون «شراء»
        for c in _itch_pages("profile/collections", "collections", 50, 10):
            for cg in _itch_pages("collections/%s/collection-games" % c.get("id"), "collection_games", 200, 20):
                add(cg.get("game") or cg)
    except Exception as ex:  # noqa — مفتاح بلا صلاحية المجموعات: نكمل بالمشتراة
        _diag("itch collections: %r" % ex)
    for gid, (d, g) in itch_app_installed().items():
        add(dict(g, id=int(gid) if gid.isdigit() else gid))
    return out


def itch_pick_upload(uploads, plat=None):
    """أنسب ملف للتحميل: نسخة نظامك، ثم ويندوز، ثم أي ملف لعبة بلا نظام محدد (ألعاب HTML أو ملف غير موسوم).
    نتجاهل الموسيقى والكتب وملفات المطوّرين، والملفات المستضافة خارج itch (storage=external)."""
    plat = plat or ("mac" if sys.platform == "darwin" else "windows" if os.name == "nt" else "linux")
    ups = [u for u in uploads or [] if (u.get("type") or "default") in ("default", "executable", "html")
           and u.get("storage", "hosted") != "external" and not u.get("demo") and "demo" not in (u.get("traits") or [])]
    big = lambda c: sorted(c, key=lambda u: -(u.get("size") or 0))  # noqa: E731
    for want in (plat, "windows"):
        c = [u for u in ups if want in _itch_plats(u)]
        if c:
            return big(c)[0], want
    c = [u for u in ups if not (_itch_plats(u) - {"android"}) and not (u.get("filename") or "").lower().endswith(".apk")]
    if c:
        return big(c)[0], plat
    return None, None


# ---------- مكتبة كل المنصات ----------
def store_owned(kind, refresh=False, progress=None):
    """ألعابك في منصة (تُحفظ 12 ساعة): [{key, store, id, title, image, url, ...}]. progress(وصل، الكل) لـ GOG وEpic وAmazon."""
    acc = store_account(kind)
    if not acc:
        return []
    cache = _owned_cache(kind)
    if not refresh:
        try:
            if time.time() - os.path.getmtime(cache) < 12 * 3600:
                with open(cache, encoding="utf-8") as f:
                    return json.load(f)
        except (OSError, ValueError):
            pass
    games = {"steam": _steam_owned, "epic": _epic_owned, "gog": _gog_owned, "itch": _itch_owned, "amazon": _amazon_owned}[kind](
        acc, *((progress,) if progress and kind in STORE_TOKENS else ()))
    games.sort(key=lambda g: g["title"].lower())
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(cache, "w", encoding="utf-8") as f:
            json.dump(games, f, ensure_ascii=False)
    except OSError:
        pass
    return games


def store_check_state(ex, kind=""):
    """خطأ التحقق من حساب منصة: «bad» = انتهى الدخول (ادخل من جديد)، «net» = تعذر الوصول الآن. الخطأ يُكتب في
    accounts.log (كان يُبتلع: Steam بقي «لا يمكن الوصول» يومين على جهاز المستخدم بلا أثر للسبب)."""
    if kind:
        _diag("%s: %r" % (kind, ex))
    return "bad" if re.search(r"انته[ىت]|LOGIN|401|403|invalid", str(ex), re.I) else "net"


def store_owned_cached(kind):
    try:
        with open(_owned_cache(kind), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _epic_installed():
    """تطبيقات Epic المثبتة: {appName: مجلدها} (مشغّل Epic على ويندوز والماك، وLegendary/Heroic)."""
    import glob
    h = os.path.expanduser("~")
    out = {}
    for m in glob.glob(r"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests\*.item") + glob.glob(
            os.path.join(h, "Library", "Application Support", "Epic", "EpicGamesLauncher", "Data", "Manifests", "*.item")):
        try:
            j = _st_json(m)
            if j.get("AppName") and os.path.isdir(j.get("InstallLocation") or ""):
                out[j["AppName"]] = j["InstallLocation"]
        except Exception:  # noqa
            pass
    for cfgdir in (os.path.join(h, ".config"), os.path.join(h, "Library", "Application Support")):
        for f in (os.path.join(cfgdir, "legendary", "installed.json"),
                  os.path.join(cfgdir, "heroic", "legendaryConfig", "legendary", "installed.json")):
            try:
                for k, v in _st_json(f).items():
                    if os.path.isdir((v or {}).get("install_path") or ""):
                        out[k] = v["install_path"]
            except Exception:  # noqa
                pass
    return out


def _gog_installed():
    h = os.path.expanduser("~")
    out = {}
    for cfgdir in (os.path.join(h, ".config"), os.path.join(h, "Library", "Application Support")):
        try:
            d = _st_json(os.path.join(cfgdir, "heroic", "gog_store", "installed.json"))
            for v in d.get("installed") or []:
                if os.path.isdir(v.get("install_path") or ""):
                    out[str(v.get("appName"))] = v["install_path"]
        except Exception:  # noqa
            pass
    return out


def _amazon_installed():
    """ألعاب Amazon المثبتة بغير البرنامج: {رقمها: مجلدها} (برنامج Amazon Games على ويندوز، وNile/Heroic)."""
    h, out = os.path.expanduser("~"), {}
    for d in [os.path.join(b, *x) for b in (os.path.join(h, ".config"), os.path.join(h, "Library", "Application Support"))
              for x in (("nile",), ("heroic", "nile_config", "nile"))]:
        try:
            out.update({str(v["id"]): v["path"] for v in _st_json(os.path.join(d, "installed.json")) if os.path.isdir(v.get("path") or "")})
        except Exception:  # noqa
            pass
    db = os.path.join(os.environ.get("LOCALAPPDATA") or "", "Amazon Games", "Data", "Games", "Sql", "GameInstallInfo.sqlite")
    if os.path.isfile(db):
        try:
            import sqlite3
            c = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(db.replace("\\", "/")), uri=True, timeout=2)
            try:
                for i, d in c.execute("SELECT Id, InstallDirectory FROM DbSet WHERE Installed = 1"):
                    if os.path.isdir(d or ""):
                        out[str(i)] = d
            finally:
                c.close()
        except Exception as ex:  # noqa
            _diag("amazon installed: %r" % ex)
    return out


def store_installed_map():
    """مفتاح اللعبة (steam:appid / epic:app / gog:id / itch:id / amazon:id) ← مجلدها على هذا الجهاز."""
    out = {}
    try:
        for g in _steam_games():
            if g.get("appid"):
                out["steam:%s" % g["appid"]] = g["path"]
    except Exception:  # noqa
        pass
    for k, p in _epic_installed().items():
        out["epic:" + k] = p
    for k, p in _gog_installed().items():
        out["gog:" + k] = p
    for k, (p, _) in itch_app_installed().items():
        out["itch:" + k] = p
    for k, p in _amazon_installed().items():
        out["amazon:" + k] = p
    for k, p in (stores_load().get("installs") or {}).items():  # ما ثبّته البرنامج بنفسه
        if os.path.isdir(p):
            out.setdefault(k, p)
    for e in lib_load():
        if e.get("appid") and os.path.isdir(e.get("path") or ""):
            out.setdefault("steam:%s" % e["appid"], e["path"])
    return out


def store_all(kinds=None):
    """كل ألعابك من المنصات المرتبطة (من الذاكرة المحفوظة) مع حالتها على هذا الجهاز."""
    inst = store_installed_map()
    lib = {os.path.abspath(e.get("path") or ""): e for e in lib_load()}
    lib_names = {re.sub(r"[^a-z0-9]", "", (e.get("name") or "").lower()): e for e in lib.values()}
    out = []
    for kind in kinds or STORE_ORDER:
        if not store_account(kind):
            continue
        hide = steam_hidden_ids() if kind == "steam" and load_cfg().get("steam_hide", True) is not False else ()
        for g in store_owned_cached(kind):
            g = dict(g)
            p = inst.get(g["key"])
            if not p and kind in ("gog", "itch"):  # بلا ملف تثبيت معروف: نطابق بالاسم مع مكتبتك
                e = lib_names.get(re.sub(r"[^a-z0-9]", "", g["title"].lower()))
                p = e.get("path") if e else None
            g["path"] = p
            le = None
            if p:
                ap = os.path.abspath(p)
                le = lib.get(ap) or next((e for x, e in lib.items() if x.startswith(ap + os.sep)), None)
            if str(g["id"]) in hide and not p:  # أخفاها في ستيم. المثبتة تظهر دائماً
                continue
            g["in_lib"] = bool(le)
            g["entry"] = le
            g["arabized"] = bool(le and le.get("done"))
            g.setdefault("works", [])
            out.append(g)
    return out


def store_lib_path(g):
    """مسار اللعبة في المكتبة (قد يكون مجلداً داخل مجلد التثبيت)."""
    p = os.path.abspath(g.get("path") or "")
    for e in lib_load():
        q = os.path.abspath(e.get("path") or "")
        if q == p or q.startswith(p + os.sep):
            return e["path"]
    return None


def store_add_to_library(g):
    """يضيف لعبة مثبتة من منصة إلى المكتبة (دون تعديل ملفاتها). يعيد مسارها في المكتبة أو None."""
    p = g.get("path")
    if not p or not os.path.isdir(p):
        return None
    have = store_lib_path(g)
    if have:
        return have
    info = detect_game(p)
    if info.get("engine") == "custom":
        try:  # المجلد الرئيسي فيه مجلد اللعبة الحقيقي (تثبيت itch/GOG)
            for d in sorted(os.listdir(p)):
                q = os.path.join(p, d)
                if os.path.isdir(q) and not d.startswith((".", "_")):
                    i2 = detect_game(q)
                    if i2.get("engine") != "custom":
                        info, p = i2, q
                        break
        except OSError:
            pass
    root = os.path.abspath(info.get("root") or p)
    src = {"steam": "Steam", "epic": "Epic", "gog": "GOG", "itch": "itch.io", "amazon": "Amazon Games", "f95": "F95zone"}.get(g.get("store"), g.get("store"))
    ent = {"name": g.get("title") or game_name(root), "path": root, "engine": info.get("engine"),
           "label": info.get("label", ""), "source": src}
    if g.get("store") == "steam":
        ent["appid"] = g["id"]
    lib_add_discovered(ent)
    if g.get("store") in ("itch", "f95") and g.get("url"):
        lib_set(root, page_url=g["url"])
    return root


def store_install_uri(g):
    """رابط يفتح نافذة تثبيت اللعبة في ستيم."""
    return "steam://install/%s" % g["id"] if g["store"] == "steam" else None


def store_games_dir(kind):
    return os.path.join(os.path.expanduser("~"), "Games", {"gog": "GOG", "epic": "Epic", "itch": "itch", "amazon": "Amazon", "f95": "F95zone", "steam": "Steam", "patch": "Patches"}.get(kind, kind))


def _safe_dirname(t):
    return re.sub(r"[^\w .\-]+", "", t or "game").strip()[:80] or "game"


def _dl_no_redirect_location(url, headers):
    """طلب بلا متابعة التحويل: يعيد عنوان الملف الحقيقي (لا نرسل مفتاحك إلى خادم الملفات)."""
    class _NoRedir(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    op = urllib.request.build_opener(_NoRedir)
    try:
        with op.open(urllib.request.Request(url, headers=headers), timeout=40) as r:
            body = r.read().decode("utf-8", "replace")
            try:
                j = json.loads(body)
                return j.get("downlink") or j.get("url")
            except ValueError:
                return r.geturl()
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308):
            return e.headers.get("Location")
        raise StoreError("HTTP %d" % e.code)


def _store_rm_empty(dest):
    """تحميل فشل قبل أن يبدأ: لا نترك مجلداً فارغاً (فيه _download فقط) في ~/Games."""
    try:
        dl = os.path.join(dest, "_download")
        if os.path.isdir(dl) and not os.listdir(dl):
            os.rmdir(dl)
        if os.path.isdir(dest) and not os.listdir(dest):
            os.rmdir(dest)
    except OSError:
        pass


def unzip_keep_modes(zpath, dest):
    """يفك zip مع صلاحيات التشغيل والروابط الرمزية: zipfile.extractall يسقطها، فكانت ألعاب الماك ولينكس
    المنزّلة من itch لا تعمل (Launch failed: الملف التنفيذي داخل ‎.app‎ بلا صلاحية تشغيل، وأطر العمل بلا روابطها).
    safe_extract يحفظهما ويرفض الأرشيف إن خرج مسار أو رابط من مجلد اللعبة."""
    safe_extract(zpath, dest)
    fix_exec_bits(dest)


_EXEC_MAGIC = (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\x7fELF", b"#!")


def fix_exec_bits(root, limit=30000):
    """يعطي صلاحية التشغيل لملفات الماك/لينكس التنفيذية التي فقدتها (برامج Mach-O / ELF وسكربتات #!).
    يعيد عدد الملفات التي أُصلحت."""
    import stat
    if os.name == "nt" or not os.path.isdir(root):
        return 0
    fixed, seen = 0, 0
    for d, dns, fns in os.walk(root):
        dns[:] = [x for x in dns if x not in (BACKUP_DIR, "_download", ".git", "__pycache__")]
        for n in fns:
            seen += 1
            if seen > limit:
                return fixed
            ext = os.path.splitext(n)[1].lower()
            in_macos = os.path.basename(d) == "MacOS"
            if not in_macos and ext not in ("", ".sh", ".x86_64", ".x86", ".bin", ".so", ".dylib", ".command", ".run"):
                continue
            p = os.path.join(d, n)
            try:
                st = os.lstat(p)
                if not stat.S_ISREG(st.st_mode) or st.st_mode & stat.S_IXUSR or st.st_size < 4:
                    continue
                with open(p, "rb") as fh:
                    head = fh.read(4)
                if in_macos or head.startswith(_EXEC_MAGIC):
                    os.chmod(p, stat.S_IMODE(st.st_mode) | 0o755)
                    fixed += 1
            except OSError:
                continue
    return fixed


def store_unpack(files, dest, plat, log=print):
    """يفك المحمّل: zip/7z/tar مباشرة، مثبّت لينكس (GOG .sh) بصمت، وغيرها يُفتح للمستخدم."""
    import subprocess
    native = plat == ("mac" if sys.platform == "darwin" else "windows" if os.name == "nt" else "linux")
    for f in files:
        low = f.lower()
        _pn = re.search(r"\.part(\d+)\.rar$|\.7z\.(\d+)$", low)
        if not os.path.exists(f) or (_pn and int(_pn.group(1) or _pn.group(2)) != 1):
            continue  # جزء ثانٍ من أرشيف مقسّم: يُفك مع الجزء الأول
        if low.endswith(".zip"):
            unzip_keep_modes(f, dest)
            os.remove(f)
        elif low.endswith((".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar")):
            safe_extract(f, dest)  # يحفظ الصلاحيات ويرفض المسارات والروابط الخارجة
            os.remove(f)
        elif low.endswith((".rar", ".7z")) or re.search(r"\.7z\.0*1$", low):
            # RAR و 7z: tar في الماك وويندوز 10+ (libarchive) يفكها؛ وإلا unar / 7z / unrar إن وُجدت
            if _extract_rar_7z(f, dest):
                for x in _archive_parts(f):
                    os.remove(x)
            else:
                raise StoreError("تعذر فك %s: لا توجد أداة لفك هذا النوع على جهازك. ثبّت The Unarchiver (Mac) "
                                 "أو 7-Zip ثم اضغط «إعادة التثبيت» في التنزيلات — الملف محفوظ فلا يُنزَّل من جديد."
                                 % os.path.basename(f))
        elif low.endswith(".sh") and sys.platform.startswith("linux"):
            os.chmod(f, 0o755)
            subprocess.run(["sh", f, "--", "--i-agree-to-all-licenses", "--noreadme", "--nooptions", "--noprompt",
                            "--destination", dest], timeout=3600, capture_output=True)
        elif low.endswith(".exe") and os.name == "nt" and "setup" in os.path.basename(low):
            subprocess.run([f, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/DIR=" + dest], timeout=7200)
    left = [f for f in files if os.path.exists(f) and not f.lower().endswith(".bin")]
    if any(f.lower().endswith((".pkg", ".dmg")) for f in left):
        return "اكتمل التنزيل. سيفتح مثبّت macOS: أكمل التثبيت، ثم تظهر اللعبة في مكتبتك."
    if left and not native:
        return ("اكتمل التنزيل. هذه نسخة Windows: شغّل المثبّت الموجود في مجلدها عبر GameHub أو CrossOver، "
                "ثم أضف مجلد اللعبة إلى المكتبة.")
    if left:
        return "اكتمل التنزيل. شغّل المثبّت الموجود في مجلد اللعبة لإكمال التثبيت."
    return "✔ ثُبّتت اللعبة وأضيفت إلى مكتبتك."


def game_unpack(root, arc):
    """يفك أرشيف لعبة داخل مجلدها (زر «فك الضغط هنا»). الأرشيف يبقى؛ حذفه يسأل عنه المستخدم."""
    low = arc.lower()
    if low.endswith(".zip"):
        unzip_keep_modes(arc, root)
    elif low.endswith((".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar")):
        safe_extract(arc, root)
    elif low.endswith(".exe"):
        installer_unpack(root, arc)
    elif not _extract_rar_7z(arc, root):
        raise StoreError("تعذر فك %s: لا توجد أداة لفك هذا النوع على جهازك. ثبّت The Unarchiver (Mac) أو 7-Zip "
                         "ثم حاول مرة أخرى." % os.path.basename(arc))
    fix_exec_bits(root)


def _pe_is_x64(path):
    try:
        with open(path, "rb") as f:
            head = f.read(4096)
        at = int.from_bytes(head[0x3C:0x40], "little")
        return head[:2] == b"MZ" and head[at:at + 4] == b"PE\0\0" and head[at + 4:at + 6] == b"\x64\x86"
    except (OSError, ValueError):
        return False


def installer_unpack(root, exe, log=print):
    """يستخرج اللعبة من مثبّت electron-builder (NSIS) إلى مجلدها بلا تشغيله: أرشيف 7z المضمّن يُقتطع ويُفك.
    مثبّت للمعماريتين: تُؤخذ نسخة 64 بت. StoreError إن لم يكن في الملف أرشيف لعبة."""
    import shutil
    packs = nsis_app_packages(exe)
    if not packs:
        raise StoreError("لم أجد اللعبة داخل %s: ليس مثبّتاً أعرف استخراجه بلا تشغيله. شغّله من مشغّل ألعاب Windows "
                         "وثبّت اللعبة، ثم أضف مجلدها." % os.path.basename(exe))
    part = os.path.join(root, "_arabizer_unpack.7z")  # بجانب اللعبة لا في مجلد النظام المؤقت: قد يكون بالجيجابايت
    stages = []
    try:
        for n, (off, size) in enumerate(packs):
            with open(exe, "rb") as f, open(part, "wb") as o:
                f.seek(off)
                left = size
                while left > 0:
                    buf = f.read(min(left, 4 << 20))
                    if not buf:
                        break
                    o.write(buf)
                    left -= len(buf)
            st = os.path.join(root, "_arabizer_unpack_%d" % n)
            shutil.rmtree(st, ignore_errors=True)
            os.makedirs(st)
            stages.append(st)
            _extract_7z(part, st, log)
            if len(packs) == 1 or any(_pe_is_x64(os.path.join(st, x)) for x in os.listdir(st) if x.lower().endswith(".exe")):
                break
        pick = stages[-1]
        if not os.listdir(pick):
            raise StoreError("تعذر فك اللعبة من %s." % os.path.basename(exe))
        for x in os.listdir(pick):
            dst = os.path.join(root, x)
            if not os.path.exists(dst):
                os.replace(os.path.join(pick, x), dst)
    finally:
        for st in stages:
            shutil.rmtree(st, ignore_errors=True)
        try:
            os.remove(part)
        except OSError:
            pass


def _archive_parts(f):
    """الأرشيف وأجزاؤه (name.part2.rar / name.7z.002) الموجودة بجانبه."""
    d, n = os.path.split(f)
    m = re.match(r"(?i)(.*)\.part0*1\.rar$", n) or re.match(r"(?i)(.*\.7z)\.0*1$", n)
    if not m:
        return [f]
    base = m.group(1).lower()
    return [os.path.join(d, x) for x in os.listdir(d) if x.lower().startswith(base + (".part" if n.lower().endswith(".rar") else "."))]


def _extract_rar_7z(f, dest):
    """يفك RAR / 7z بأول أداة متاحة. يعيد True إن نجح."""
    import shutil
    import subprocess
    os.makedirs(dest, exist_ok=True)
    cands = []
    for t in ("bsdtar", "tar"):
        p = shutil.which(t)
        if p:
            cands.append([p, "-xf", f, "-C", dest])
    for t, args in (("unar", ["-q", "-f", "-o", dest, f]), ("7z", ["x", "-y", "-o" + dest, f]),
                    ("7zz", ["x", "-y", "-o" + dest, f]), ("unrar", ["x", "-o+", "-y", f, dest + os.sep])):
        p = shutil.which(t)
        if p:
            cands.append([p] + args)
    if sys.platform == "darwin":
        for app in ("/Applications/The Unarchiver.app/Contents/MacOS/unar", "/opt/homebrew/bin/unar",
                    "/opt/homebrew/bin/7zz", "/opt/homebrew/bin/unrar"):
            if os.path.isfile(app):
                cands.append([app] + (["-q", "-f", "-o", dest, f] if app.endswith("unar") else
                                      ["x", "-y", "-o" + dest, f] if app.endswith("7zz") else
                                      ["x", "-o+", "-y", f, dest + os.sep]))
    before = set(os.listdir(dest))
    for cmd in cands:
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=7200)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0 and set(os.listdir(dest)) - before - {"_download"}:
            fix_exec_bits(dest)
            return True
    return False


def store_art_path(g):
    return os.path.join(STORE_ART_DIR, re.sub(r"[^\w\-]", "_", g["key"]) + ".jpg")


def store_tall_url(g):
    """رابط الغلاف الطولي (2:3) إن كانت المنصة تعطيه: Steam وEpic. غيرهما يُركَّب من الصورة العريضة."""
    if g.get("store") == "steam":
        return "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/library_600x900.jpg" % g["id"]
    return g.get("tall") or ""


def steam_capsule_url(appid):
    """رابط الغلاف الطولي من بيانات متجر ستيم. ألعاب السنوات الأخيرة غلافها في مسار خاص بكل نسخة، فالرابط الثابت
    لا يجده (DRAGON QUEST VII Reimagined: 404)."""
    q = {"ids": [{"appid": int(appid)}], "context": {"language": "english", "country_code": "US"},
         "data_request": {"include_assets": True}}
    d = _sreq("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json=" +
              urllib.parse.quote(json.dumps(q, separators=(",", ":"))))
    for it in (d.get("response") or {}).get("store_items") or []:
        a = it.get("assets") or {}
        if a.get("asset_url_format") and a.get("library_capsule"):
            return "https://shared.cloudflare.steamstatic.com/store_item_assets/" + \
                a["asset_url_format"].replace("${FILENAME}", a["library_capsule"])
    return ""


def _store_tall_path(g):
    return store_art_path(g)[:-4] + "_tall.jpg"


def _store_tall_known(g):
    """المسار إن كان الغلاف الطولي محفوظاً، و"" إن عُرف أن اللعبة بلا غلاف طولي (ملف بحرف واحد)، وNone إن لم يُسأل عنه.
    الملف الفارغ من إصدارات قبل steam_capsule_url: يُسأل عنه من جديد."""
    p = _store_tall_path(g)
    n = os.path.getsize(p) if os.path.exists(p) else 0
    return p if n > 1 else "" if n == 1 or not store_tall_url(g) else None


def store_cover_fetch(g):
    """أفضل صورة لغلاف اللعبة: الطولي، وإلا العريضة. ما ليس له غلاف طولي يُعلَّم فلا يُطلب كل مرة."""
    tall = _store_tall_known(g)
    if tall:
        return tall
    if tall is None:
        p = _store_tall_path(g)

        def get(url):
            try:
                download(url, p, timeout=20, curl_timeout=40)
            except urllib.error.HTTPError:
                return False
            with open(p, "rb") as f:
                return f.read(3) in (b"\xff\xd8\xff", b"\x89PN", b"RIF")  # JPEG / PNG / WebP لا صفحة خطأ
        try:
            if get(store_tall_url(g)):
                return p
            url = steam_capsule_url(g["id"]) if g.get("store") == "steam" else ""
            if url and get(url):
                return p
            with open(p, "wb") as f:
                f.write(b"-")
        except Exception as ex:  # noqa — بلا إنترنت: نحاول في المرة القادمة
            _diag("store cover %s: %r" % (g["key"], ex))
    return store_art_fetch(g)


def store_cover_cached(g):
    """الغلاف المحفوظ على الجهاز بلا إنترنت، أو None: (المسار، هل البحث عنه انتهى)."""
    tall = _store_tall_known(g)
    if tall:
        return tall, True
    p = store_art_path(g)
    done = tall is not None
    return (p, done) if os.path.exists(p) else (None, done and not g.get("image"))


def store_art_fetch(g):
    p = store_art_path(g)
    if os.path.exists(p) or not g.get("image"):
        return p if os.path.exists(p) else None
    try:
        download(g["image"], p, timeout=20, curl_timeout=40)
        return p
    except Exception:  # noqa
        return None


# ---------- إلغاء تثبيت لعبة ----------
def uninstall_target(entry):
    """المجلد الذي يُحذف عند إلغاء تثبيت اللعبة، أو (None, السبب) إن كان حذفه غير آمن."""
    p = os.path.abspath(entry.get("path") or "")
    if not os.path.isdir(p) and not (p.endswith(".app") and os.path.exists(p)):
        return None, "مجلد اللعبة غير موجود (ربما حُذف من قبل)."
    for k, d in (stores_load().get("installs") or {}).items():  # ثبّته البرنامج: نحذف مجلد التثبيت كله
        d = os.path.abspath(d)
        if p == d or p.startswith(d + os.sep):
            p = d
            break
    h = os.path.abspath(os.path.expanduser("~"))
    protected = {os.path.abspath(x) for x in (
        "/", h, CACHE_DIR, os.path.join(h, "Games"), os.path.join(h, "Games", "itch"), os.path.join(h, "Games", "GOG"),
        os.path.join(h, "Desktop"), os.path.join(h, "Documents"), os.path.join(h, "Downloads"), os.path.join(h, "Library"),
        os.path.join(h, "Applications"), "/Applications", os.path.dirname(os.path.abspath(sys.argv[0] or ".")))}
    if p in protected or len([x for x in p.split(os.sep) if x]) < 3 or os.path.basename(p).lower() in (
            "common", "steamapps", "games", "gamehub", "steam"):
        return None, "لن أحذف هذا المجلد لأنه ليس مجلد لعبة واحدة:\n%s" % p
    if os.path.abspath(CACHE_DIR).startswith(p + os.sep):
        return None, "هذا المجلد فيه بيانات البرنامج نفسه."
    for e in lib_load():  # ألعاب أخرى داخل هذا المجلد: لا نحذفها معه
        q = os.path.abspath(e.get("path") or "")
        if q != os.path.abspath(entry.get("path") or "") and (q == p or q.startswith(p + os.sep)):
            return None, "في هذا المجلد لعبة أخرى من مكتبتك (%s)، فلن أحذفه." % (e.get("name") or q)
    return p, None


def move_to_trash(path):
    """ينقل المجلد أو الملف إلى سلة المهملات (يمكن استرجاعه). يعيد None أو رسالة الخطأ. لا يحذف نهائياً أبداً."""
    import subprocess
    try:
        if sys.platform == "darwin":
            s = path.replace("\\", "\\\\").replace('"', '\\"')
            r = subprocess.run(["/usr/bin/osascript", "-e", 'tell application "Finder" to delete (POSIX file "%s")' % s],
                               capture_output=True, text=True, timeout=600)
        elif os.name == "nt":
            ps = ("Add-Type -AssemblyName Microsoft.VisualBasic; "
                  "[Microsoft.VisualBasic.FileIO.FileSystem]::%s($env:ARABIZER_TRASH, 'OnlyErrorDialogs', 'SendToRecycleBin')") % ("DeleteDirectory" if os.path.isdir(path) else "DeleteFile")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=600,
                               env=dict(os.environ, ARABIZER_TRASH=path))
        else:
            r = subprocess.run(["gio", "trash", path], capture_output=True, text=True, timeout=600)
    except Exception as ex:  # noqa
        return str(ex)
    if os.path.exists(path):
        return (r.stderr or r.stdout or "تعذر النقل إلى سلة المهملات").strip()[:300]
    return None


def uninstall_game(entry, keep_files=False):
    """إلغاء تثبيت لعبة: تُزال من المكتبة دائماً، ومع حذف الملفات يُنقل مجلدها إلى سلة المهملات (وألعاب تطبيق ستيم يُزال
    سجلها منه أيضاً). يعيد (الحالة، رسالة): removed / trashed / error، أو steam: رابط يكمله ستيم (لينكس وستيم دك)."""
    p = os.path.abspath(entry.get("path") or "")
    if keep_files:
        lib_remove(p)
        return "removed", None
    appid = entry.get("appid") or steam_info(p)[0]
    if appid and "steamapps" in p.split(os.sep) and not gamehub_appid(p):
        err = steam_app_uninstall(p, appid)
        if err not in (None, "STEAM"):
            return "error", err
        game_shortcut_remove(entry)
        lib_remove(p)
        return ("steam", "steam://uninstall/%s" % appid) if err else ("trashed", p)
    target, why = uninstall_target(entry)
    if not target:
        return "error", why
    err = move_to_trash(target)
    if err:
        return "error", "تعذر نقل ملفات اللعبة إلى سلة المهملات:\n%s" % err
    game_shortcut_remove(entry)
    lib_remove(p)
    if entry.get("steamcmd") and appid:  # وإلا بقي سجلها في ستيم «مثبتة»: لا تنزل ثانية، أو ينزّلها ستيم من نفسه
        steamwin_library_change(appid, "forget")
    with _STORES_LOCK:
        d = stores_load()
        if any(os.path.abspath(v) == target for v in (d.get("installs") or {}).values()):
            d["installs"] = {k: v for k, v in d["installs"].items() if os.path.abspath(v) != target}
            stores_save(d)
    epic_forget_gone()
    return "trashed", target
