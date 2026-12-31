# @arabizer-part indent=0
# ================= بطاقة حساب ستيم: الصورة والمستوى والأصدقاء والأرقام، وحالة الظهور =================
# الأرقام من Web API الرسمي بدخول اللاعب نفسه. حالة الظهور تطبقها نافذة الدردشة (update/steam_chat.py).
# ما تقبله واجهة ستيم الحالية (steamui: friends/status/…). «مشغول» (busy) أُلغي منها: الأمر يُهمل بلا أثر
STEAM_PERSONA = {"online": (1, "متصل"), "away": (3, "بعيد"), "invisible": (7, "غير مرئي")}
STEAM_FRIEND_STATES = {0: "غير متصل", 1: "متصل", 2: "مشغول", 3: "بعيد", 4: "غفوة", 5: "متصل", 6: "متصل"}
STEAM_PROFILE_AGE = 600  # ثوانٍ: أقدم منها تُجلب من جديد عند فتح المكتبة


def _steam_profile_file():
    return os.path.join(CACHE_DIR, "steam_profile.json")


def steam_profile_cached():
    """آخر بيانات محفوظة للحساب المرتبط الآن، أو {}."""
    try:
        with open(_steam_profile_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def steam_profile_forget():
    try:
        os.remove(_steam_profile_file())
    except OSError:
        pass


def _steam_profile_auth():
    """(رقم الحساب، معامل الدخول): من دخول QR، أو من مفتاح Web API إن رُبط الحساب به."""
    acc = store_account("steam") or {}
    if acc.get("key") and acc.get("via") != "agent":
        return str(acc.get("id") or ""), {"key": acc["key"]}
    sid = str(_steam_agent_acc().get("sid") or "")
    return sid, {"access_token": steam_agent_access_token()}


def _steam_people(ids, auth):
    """بيانات حسابات ستيم: {الرقم: {name, avatar, created, state, game}}. بدخول QR من GetPlayerLinkDetails (واجهات
    ISteamUser ترد 400 على رمز الوصول: تريد مفتاح API)، وبالمفتاح من GetPlayerSummaries."""
    import base64
    out, playing = {}, {}
    for i in range(0, len(ids), 100):
        part = ids[i:i + 100]
        if "key" in auth:
            d = _sreq(STEAM_API + "/ISteamUser/GetPlayerSummaries/v2/?" + urllib.parse.urlencode(
                dict(auth, steamids=",".join(part))))
            for p in ((d or {}).get("response") or {}).get("players") or []:
                out[str(p.get("steamid"))] = {
                    "name": p.get("personaname") or "", "avatar": p.get("avatarfull") or "",
                    "created": int(p.get("timecreated") or 0), "state": int(p.get("personastate") or 0),
                    "game": p.get("gameextrainfo") or ""}
            continue
        d = _sreq(STEAM_API + "/IPlayerService/GetPlayerLinkDetails/v1/?" + urllib.parse.urlencode(
            dict(auth, **{"steamids[%d]" % n: x for n, x in enumerate(part)})))
        for a in ((d or {}).get("response") or {}).get("accounts") or []:
            pub, prv = a.get("public_data") or {}, a.get("private_data") or {}
            sid, sha = str(pub.get("steamid") or ""), base64.b64decode(pub.get("sha_digest_avatar") or "").hex()
            out[sid] = {"name": pub.get("persona_name") or "",
                        "avatar": "https://avatars.steamstatic.com/%s_full.jpg" % sha if sha.strip("0") else "",
                        "created": int(prv.get("time_created") or 0), "state": int(prv.get("persona_state") or 0),
                        "game": prv.get("game_extra_info") or ""}
            app = int(prv.get("game_id") or 0)
            if app and not out[sid]["game"]:
                playing[sid] = str(app)
    names = steam_store_items(set(playing.values())) if playing else {}
    for sid, app in playing.items():
        out[sid]["game"] = (names.get(app) or {}).get("name") or "لعبة"
    return out


def steam_profile_fetch():
    """يجلب بيانات الحساب ويحفظها. كل جزء مستقل: ما تعذّر يبقى من آخر مرة، وسببه في accounts.log.
    StoreError إن انتهى الدخول."""
    sid, auth = _steam_profile_auth()
    if not sid:
        raise StoreError("LOGIN")
    old = steam_profile_cached()
    p = dict(old if old.get("sid") == sid else {}, sid=sid)

    def ask(path, **kw):
        d = _sreq(STEAM_API + path + "?" + urllib.parse.urlencode(dict(auth, steamid=sid, **kw)))
        return (d or {}).get("response") or (d or {})

    def me():
        m = _steam_people([sid], auth)[sid]
        p.update({k: m[k] for k in ("name", "avatar", "created") if m[k]})

    def level():
        p["level"] = int(ask("/IPlayerService/GetSteamLevel/v1/")["player_level"])

    def games():
        g = ask("/IPlayerService/GetOwnedGames/v1/", include_played_free_games=1, skip_unvetted_apps=0)
        p.update(games=int(g["game_count"]), minutes=sum(int(x.get("playtime_forever") or 0) for x in g.get("games") or []))

    def friends():
        if "key" in auth:
            ids = [str(f["steamid"]) for f in
                   ask("/ISteamUser/GetFriendList/v1/", relationship="friend")["friendslist"]["friends"]]
        else:  # efriendrelationship 3 = صديق (غيره طلبات ومحظورون). والقائمة تضم مجموعات ستيم أيضاً: GameHub يعدّها
            # أصدقاء (40 بدل 26 عند المستخدم)، ونوعها في الرقم 7 لا 1
            ids = [str(f["ulfriendid"]) for f in ask("/IFriendsListService/GetFriendsList/v1/")["friendslist"]["friends"]
                   if f.get("efriendrelationship") == 3 and (int(f["ulfriendid"]) >> 52) & 15 in (0, 1)]
        who = _steam_people(ids, auth)
        p["friends"] = steam_friends_sorted([{
            "sid": i, "name": w["name"] or i, "state": w["state"], "game": w["game"],
            "avatar": w["avatar"]} for i, w in who.items()])
    fails = 0
    for part in (me, level, games, friends):
        try:
            part()
        except Exception as ex:  # noqa — جزء واحد لا يخفي بقية البطاقة
            fails += 1
            _diag("steam profile %s: %s" % (part.__name__, re.sub(r"(access_token|key)=[^&\s'\"]+", r"\1=…", repr(ex))))
    if fails == 4:
        raise StoreError("تعذر جلب بيانات الحساب من Steam")
    p["t"] = time.time()
    with open(_steam_profile_file(), "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False)
    return p


def steam_friends_sorted(fr):
    """من يلعب أولاً، ثم المتصلون، ثم غير المتصلين؛ وبالاسم داخل كل مجموعة."""
    return sorted(fr, key=lambda f: (0 if f["game"] else 1 if f["state"] else 2, f["name"].lower()))


def steam_friends_online(p):
    return [f for f in p.get("friends") or [] if f["state"] or f["game"]]


def steam_profile_numbers(p, now=None):
    """أرقام البطاقة نصوصاً: {"age", "games", "hours", "friends"}، و«—» لما لم يصل."""
    fr = p.get("friends")
    years = ((now or time.time()) - p["created"]) / 31556952 if p.get("created") else None
    return {"age": "%.1f سنة" % years if years else "—",
            "games": "{:,}".format(p["games"]) if "games" in p else "—",
            "hours": "{:,} س".format(round(p["minutes"] / 60)) if "minutes" in p else "—",
            "friends": "%d / %d" % (len(steam_friends_online(p)), len(fr)) if fr is not None else "—"}


# ---------- حالة الظهور ----------
def _steam_persona_rx():
    acc = os.path.basename(os.path.dirname(os.path.dirname(_steamwin_localconfig())))
    return re.compile(r'("FriendStoreLocalPrefs_%s"\s+"[^\n]*?\\"ePersonaState\\":)(\d+)' % re.escape(acc))


def steam_persona_here():
    """هل يملك البرنامج حالة الظهور؟ نعم لكل حساب مربوط: الدردشة نافذة من البرنامج على كل الأنظمة."""
    return bool(store_account("steam"))


def steam_persona():
    """الحالة التي سيظهر بها حسابك في الدردشة: online / away / invisible، أو "" إن لم تُعرف."""
    want = load_cfg().get("steam_persona")
    if want in STEAM_PERSONA:
        return want
    try:
        with open(_steamwin_localconfig(), encoding="utf-8", errors="replace") as f:
            m = _steam_persona_rx().search(f.read())
    except OSError:
        return ""
    return next((k for k, (n, _t) in STEAM_PERSONA.items() if m and n == int(m.group(2))), "")


def steam_url_result(console, url):
    """ماذا فعل ستيم بأمرنا الأخير (من console_log): "" لم يصله، «refused» لا يعرفه، «ok» استلمه. المقبول يترك سطر
    ExecCommandLine وحده (تنفذه واجهته)، والمرفوض يتبعه «Assertion Failed: … should be supported»."""
    i = max((m.start() for m in re.finditer(r"ExecCommandLine: .*%s\b" % re.escape(url), console)), default=-1)
    if i < 0:
        return ""
    return "refused" if "Assertion Failed: %s should" % url in console[i:] else "ok"


def steam_persona_set(key):
    """يحفظ حالة الظهور. تطبقها نافذة الدردشة الآن إن كانت مفتوحة، وإلا حين تُفتح: ستيم المخفي خارج الدردشة دائماً."""
    if key not in STEAM_PERSONA:
        raise ValueError(key)
    c = load_cfg()
    c["steam_persona"] = key
    save_cfg(c)
