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
    if r.get("access_token"):
        _steam_access.update(tok=r["access_token"], exp=float(_jwt_claims(r["access_token"]).get("exp") or 0))
    return acc


def steam_agent_access_token():
    """رمز وصول صالح (يُجدَّد من رمز التجديد عند انتهائه)."""
    if _steam_access.get("tok") and time.time() < _steam_access.get("exp", 0) - 120:
        return _steam_access["tok"]
    ref, sid = _steam_secret_load(), str(_steam_agent_acc().get("sid") or "")
    if not ref or not sid:
        raise StoreError("LOGIN")
    try:
        r = (_sreq(STEAM_API + "/IAuthenticationService/GenerateAccessTokenForApp/v1/",
                   form={"refresh_token": ref, "steamid": sid, "renewal_type": 1}) or {}).get("response") or {}
    except StoreError as e:
        if "401" in str(e) or "403" in str(e):
            raise StoreError("LOGIN")
        raise
    if not r.get("access_token"):
        raise StoreError("LOGIN")
    if r.get("refresh_token"):  # ستيم جدّد رمز التجديد نفسه (قبل انتهائه)
        _steam_secret_save(r["refresh_token"])
    _steam_access.update(tok=r["access_token"], exp=float(_jwt_claims(r["access_token"]).get("exp") or 0))
    return _steam_access["tok"]


def steam_agent_owned():
    """كل ألعاب حسابك (حتى التي لم تلعبها) مع وقت اللعب وآخر تشغيل، بصيغة قائمة «المنصات»."""
    tok, sid = steam_agent_access_token(), str(_steam_agent_acc().get("sid") or "")
    d = _sreq(STEAM_API + "/IPlayerService/GetOwnedGames/v1/?" + urllib.parse.urlencode(
        {"access_token": tok, "steamid": sid, "include_appinfo": 1, "include_played_free_games": 1}))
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


def steam_agent_logout():
    _steam_secret_delete()
    _steam_access.clear()
    try:
        os.remove(_steam_agent_file())
    except OSError:
        pass
