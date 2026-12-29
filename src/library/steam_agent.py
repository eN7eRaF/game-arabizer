# @arabizer-part indent=0
# ================= وكيلنا لحساب ستيم (بلا SteamCMD ولا كلمة مرور ولا مفتاح API) =================
# طلب المستخدم (2026-12-24): مثل GameHub «تسجّل دخولك مرة وتجيك ألعابك ومكتبتك ووقت اللعب» لكن بطريقة رسمية. وكيل
# GameHub مغلق ومقفل (SteamAgent.vmp.exe)؛ نحن نستعمل نظام الدخول الرسمي نفسه الذي تستعمله صفحة ستيم في المتصفح:
# IAuthenticationService عبر HTTPS (رمز QR يُمسح من تطبيق ستيم في الجوال)، ثم Web API برمز الوصول (GetOwnedGames).
# رمز التجديد (refresh token) سرّ مثل كلمة المرور: في سلسلة مفاتيح الماك (Keychain)، لا في ملف ولا في السجلات.
STEAM_API = "https://api.steampowered.com"
STEAM_AGENT_DEVICE = "Game Arabizer"
_STEAM_KEYCHAIN = ("app.gamearabizer.steam", "refresh")  # بلا مسافات: يُكتب في ‎security -i‎ بلا علامات تنصيص
_steam_access = {}  # رمز الوصول في الذاكرة فقط (يعيش يوماً تقريباً)


def _steam_agent_file():
    return os.path.join(CACHE_DIR, "steam_agent.json")


def _steam_secret_file():
    return os.path.join(CACHE_DIR, "steam_agent.token")


def _steam_secret_save(token):
    import subprocess
    if sys.platform == "darwin":  # ‎security -i‎ يقرأ الأمر من stdin: الرمز لا يظهر في قائمة العمليات
        cmd = "add-generic-password -U -a %s -s %s -w %s\n" % (_STEAM_KEYCHAIN[1], _STEAM_KEYCHAIN[0], token)
        try:
            subprocess.run(["/usr/bin/security", "-i"], input=cmd.encode(), capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            pass
        if _steam_keychain_read() == token:  # تأكدنا أنه حُفظ فعلاً، وإلا ملف خاص بالمستخدم وحده
            try:
                os.remove(_steam_secret_file())
            except OSError:
                pass
            return
    fd = os.open(_steam_secret_file(), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(token)


def _steam_keychain_read():
    import subprocess
    try:
        r = subprocess.run(["/usr/bin/security", "find-generic-password", "-a", _STEAM_KEYCHAIN[1], "-s",
                            _STEAM_KEYCHAIN[0], "-w"], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.decode().strip() if r.returncode == 0 else ""


def _steam_secret_load():
    if sys.platform == "darwin":
        t = _steam_keychain_read()
        if t:
            return t
    try:
        with open(_steam_secret_file(), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _steam_secret_delete():
    import subprocess
    if sys.platform == "darwin":
        try:
            subprocess.run(["/usr/bin/security", "delete-generic-password", "-a", _STEAM_KEYCHAIN[1], "-s",
                            _STEAM_KEYCHAIN[0]], capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        os.remove(_steam_secret_file())
    except OSError:
        pass


def _jwt_claims(tok):
    import base64
    try:
        p = tok.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    except (IndexError, ValueError):
        return {}


def _steam_agent_acc():
    try:
        with open(_steam_agent_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def steam_agent_known():
    """هل دخل وكيلنا بحساب؟ بلا قراءة سلسلة المفاتيح (بطيئة على خيط الواجهة)."""
    return bool(_steam_agent_acc().get("sid"))


def steam_agent_sid():
    """رقم حسابك إن كان وكيلنا داخلاً، وإلا ""."""
    return str(_steam_agent_acc().get("sid") or "") if _steam_secret_load() else ""


def steam_qr_begin():
    """جلسة دخول جديدة: {"url": رابط رمز QR، "client_id"، "request_id"، "interval"}."""
    r = (_sreq(STEAM_API + "/IAuthenticationService/BeginAuthSessionViaQR/v1/",
               form={"device_friendly_name": STEAM_AGENT_DEVICE, "platform_type": 2}) or {}).get("response") or {}
    if not r.get("client_id") or not r.get("challenge_url"):
        raise StoreError("لم يبدأ ستيم جلسة الدخول. حاول بعد قليل.")
    return {"url": r["challenge_url"], "client_id": str(r["client_id"]), "request_id": r["request_id"],
            "interval": float(r.get("interval") or 5)}


def steam_qr_poll(sess):
    """None ما دام الجوال لم يوافق. بعد الموافقة: يحفظ الدخول ويعيد {"sid", "name"}. يتجدد الرمز كل فترة:
    sess["url"] يتغير حينها ويجب إعادة رسمه."""
    r = (_sreq(STEAM_API + "/IAuthenticationService/PollAuthSessionStatus/v1/",
               form={"client_id": sess["client_id"], "request_id": sess["request_id"]}) or {}).get("response") or {}
    if r.get("new_challenge_url"):
        sess["url"] = r["new_challenge_url"]
        if r.get("new_client_id"):
            sess["client_id"] = str(r["new_client_id"])
    if not r.get("refresh_token"):
        return None
    sid = str(_jwt_claims(r["refresh_token"]).get("sub") or "")
    if not sid:
        raise StoreError("رد ستيم بعد الموافقة غير مفهوم. حاول من جديد.")
    _steam_secret_save(r["refresh_token"])
    acc = {"sid": sid, "name": r.get("account_name") or ""}
    with open(_steam_agent_file(), "w", encoding="utf-8") as f:
        json.dump(acc, f, ensure_ascii=False)
    _steam_access.clear()  # رمز حساب سابق
    if r.get("access_token"):
        _steam_access.update(tok=r["access_token"], exp=float(_jwt_claims(r["access_token"]).get("exp") or 0))
    return acc


def _steam_login_post(url, form, cookie=""):
    """طلب إلى خادم دخول ستيم أو متجره: (الرد JSON، كعكات Set-Cookie). فيه رمز الدخول: عند مشكلة شهادات بايثون الماك يُستعمل
    curl بمعاملاته من stdin (‎--config -‎) كي لا يظهر الرمز في قائمة العمليات."""
    import subprocess
    body = urllib.parse.urlencode(form)
    hd = {"User-Agent": BROWSER_UA, "Accept": "application/json", "Origin": "https://steamcommunity.com",
          "Referer": "https://steamcommunity.com/"}
    if cookie:  # صفحة في المتجر باسم الحساب
        hd.update({"Cookie": cookie, "Origin": "https://store.steampowered.com", "Referer": "https://store.steampowered.com/account/registerkey"})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body.encode(), headers=hd), timeout=40) as r:
            raw, cookies = r.read().decode("utf-8", "replace"), r.headers.get_all("Set-Cookie") or []
    except urllib.error.HTTPError as e:
        raise StoreError("خادم دخول ستيم: HTTP %d" % e.code)
    except OSError as e:
        if not re.search(r"SSL|CERTIFICATE", str(e), re.I):
            raise StoreError(friendly_error(e))
        conf = ['url = "%s"' % url, 'data = "%s"' % body] + ['header = "%s: %s"' % kv for kv in hd.items()]
        r = subprocess.run(["curl", "-sS", "--fail", "-i", "--config", "-"], input="\n".join(conf).encode(),
                           capture_output=True, timeout=60, creationflags=_NOWIN)
        if r.returncode != 0:
            raise StoreError("خادم دخول ستيم: %s" % r.stderr.decode("utf-8", "replace").strip()[-200:])
        head, _, raw = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n").partition("\n\n")
        cookies = re.findall(r"(?im)^set-cookie:\s*(.+)$", head)
    try:
        return json.loads(raw or "{}"), cookies
    except ValueError:
        return {}, cookies


def _steam_agent_site_token(host):
    """(رمز وصول، انتهاؤه) لموقع من مواقع ستيم. رمزنا من نوع «متصفح» (platform_type 2)، وستيم يرفض تجديد هذا النوع بـ GenerateAccessTokenForApp
    (AccessDenied، موثّق في node-steam-session)؛ المتصفح نفسه يجدده بتبادل صفحة الدخول: finalizelogin يعطي رمزاً
    لكل موقع، وsettoken يعيده في كعكة steamLoginSecure = «رقم الحساب||رمز الوصول». قبل 5.158.0 كان الدخول ينتهي
    بعد يوم (عمر أول رمز وصول) مع أن رمز التجديد صالح شهوراً."""
    import secrets
    ref, sid = _steam_secret_load(), str(_steam_agent_acc().get("sid") or "")
    if not ref or not sid:
        raise StoreError("LOGIN")
    d, _ = _steam_login_post("https://login.steampowered.com/jwt/finalizelogin", {
        "nonce": ref, "sessionid": secrets.token_hex(12), "redir": "https://steamcommunity.com/login/home/?goto="})
    moves = d.get("transfer_info") or []
    if not moves:
        err = d.get("error")  # EResult: 5 كلمة مرور، 8 رمز غير صالح، 15 مرفوض، 27 منتهٍ؛ غيرها عطل مؤقت
        raise StoreError("LOGIN" if err in (5, 8, 15, 27) else "خادم دخول ستيم رد بالخطأ %s" % err)
    why = ""
    for t in sorted(moves, key=lambda t: host not in t.get("url", "")):
        if not re.match(r"https://[\w.-]+\.(?:steampowered|steamcommunity)\.com/|https://steamcommunity\.com/", t.get("url", "")):
            continue  # الرمز لا يُرسل إلا لمواقع ستيم
        try:
            _r, cookies = _steam_login_post(t["url"], dict({"steamID": d.get("steamID") or sid}, **(t.get("params") or {})))
        except StoreError as e:
            why = str(e)
            continue
        for c in cookies:
            if c.startswith("steamLoginSecure="):
                tok = urllib.parse.unquote(c.split(";")[0].split("=", 1)[1]).split("||")[-1]
                exp = float(_jwt_claims(tok).get("exp") or 0)
                if exp > time.time():
                    return tok, exp
    raise StoreError(why or "لم يُرجع ستيم رمز الوصول. حاول «حدّث القوائم» بعد قليل.")


def steam_agent_access_token():
    """رمز وصول صالح لخدمات ستيم، في الذاكرة حتى ينتهي."""
    if not _steam_access.get("tok") or time.time() > _steam_access.get("exp", 0) - 120:
        tok, exp = _steam_agent_site_token("store.steampowered.com")
        _steam_access.update(tok=tok, exp=exp)
    return _steam_access["tok"]


def steam_agent_web_cookie():
    """كعكة دخولك لموقع مجتمع ستيم (نافذة الدردشة): لكل موقع رمزه، ورمز المتجر لا يقبله المجتمع."""
    if not _steam_access.get("web") or time.time() > _steam_access.get("web_exp", 0) - 120:
        tok, exp = _steam_agent_site_token("steamcommunity.com")
        _steam_access.update(web=tok, web_exp=exp)
    return "%s||%s" % (steam_agent_sid(), _steam_access["web"])


def steam_agent_owned():
    """كل ألعاب حسابك (حتى التي لم تلعبها) مع وقت اللعب وآخر تشغيل، بصيغة قائمة «المنصات»."""
    tok, sid = steam_agent_access_token(), str(_steam_agent_acc().get("sid") or "")
    d = _sreq(STEAM_API + "/IPlayerService/GetOwnedGames/v1/?" + urllib.parse.urlencode(
        {"access_token": tok, "steamid": sid, "include_appinfo": 1, "include_played_free_games": 1,
         "skip_unvetted_apps": 0}))  # بدونه يُخفي ستيم الألعاب «محدودة الميزات» (991 بدل 1010 عند المستخدم)
    games = ((d or {}).get("response") or {}).get("games")
    if games is None:
        raise StoreError("لم يُرجع ستيم ألعاب حسابك. حاول «حدّث القوائم» بعد قليل.")
    out = []
    for g in games:
        a = str(g.get("appid") or "")
        if a and g.get("name"):
            out.append({"key": "steam:" + a, "store": "steam", "id": a, "title": g["name"],
                        "image": "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/header.jpg" % a,
                        "url": "https://store.steampowered.com/app/%s" % a,
                        "playtime": int(g.get("playtime_forever") or 0) * 60,
                        "last_played": int(g.get("rtime_last_played") or 0)})
    return out


# ---------- تفعيل مفتاح لعبة ----------
_STEAM_KEY_RE = re.compile(r"(?<![A-Z0-9])([A-Z0-9]{5}(?:[-\s]+[A-Z0-9]{5}){2,4})(?![A-Z0-9])")
_STEAM_KEY_WHY = {9: "حسابك يملك هذه اللعبة من قبل.", 13: "هذا المفتاح لا يعمل في منطقتك.",
                  14: "المفتاح غير صحيح. راجع الحروف المتشابهة: O و0، وI و1، وB و8.",
                  15: "المفتاح مستعمل في حساب آخر.", 24: "هذه إضافة، وحسابك لا يملك لعبتها الأساسية.",
                  36: "يجب أن تُفعَّل اللعبة على PlayStation أولاً.", 50: "هذا رمز رصيد لمحفظة ستيم وليس مفتاح لعبة.",
                  53: "محاولات كثيرة. ستيم يوقف التفعيل نحو ساعة، ثم أعد المحاولة."}


def steam_key_clean(text):
    """المفتاح بصيغته من نص لُصق (بمسافات، أو داخل رابط). StoreError إن لم يكن فيه مفتاح."""
    m = _STEAM_KEY_RE.search((text or "").upper())
    if not m:
        raise StoreError("اكتب المفتاح كاملاً، مثل AAAAA-BBBBB-CCCCC.")
    return "-".join(re.split(r"[-\s]+", m.group(1)))


def steam_key_activate(key):
    """يفعّل المفتاح على حسابك بالطلب نفسه الذي ترسله صفحة المتجر. يعيد أسماء ما أُضيف. لا يُكتب المفتاح في أي سجل."""
    import secrets
    tok, ses = steam_agent_access_token(), secrets.token_hex(12)
    d, _c = _steam_login_post(
        "https://store.steampowered.com/account/ajaxregisterkey/", {"product_key": steam_key_clean(key), "sessionid": ses},
        "sessionid=%s; steamLoginSecure=%s" % (ses, urllib.parse.quote("%s||%s" % (_steam_agent_acc().get("sid"), tok), safe="")))
    info = d.get("purchase_receipt_info") or {}
    if d.get("success") == 1:
        return [x.get("line_item_description") or "" for x in info.get("line_items") or []]
    if not d:
        raise StoreError("لم يرد متجر ستيم كما يجب. لم يُفعَّل شيء؛ حاول بعد قليل.")
    code = d.get("purchase_result_details") or info.get("result_detail")
    raise StoreError(_STEAM_KEY_WHY.get(code) or "لم يقبل ستيم المفتاح (الرمز %s)." % code)


def steam_agent_logout():
    _steam_secret_delete()
    _steam_access.clear()
    try:
        os.remove(_steam_agent_file())
    except OSError:
        pass
