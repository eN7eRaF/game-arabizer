# @arabizer-part indent=0
# ================= وقت اللعب والإنجازات كما يسجلها GOG =================
# قراءة فقط: لا نرسل إلى GOG وقتاً ولا إنجازاً. واجهة غير رسمية: إن تعطلت بقي آخر ما عُرف.
# الطلب برقم اللعبة في خدمات GOG (clientId) لا برقم المنتج: به ترد قائمة الإنجازات فارغة كأن لا إنجازات لها.
GOG_PLAY = "https://gameplay.gog.com/clients/%s/users/%s/%s"
GOG_PLAY_AGE = 600  # ثوانٍ قبل أن يُسأل GOG ثانية عند فتح صفحة اللعبة


def _gog_play_path(gid):
    return os.path.join(CACHE_DIR, "gog_play", "%s.json" % gid)


def gog_id_for(path):
    """رقم اللعبة في GOG إن كانت من ألعابه (ثبّتها البرنامج أو Heroic)، أو ""."""
    j = gog_job_for(path)
    if j:
        return str(j["id"])
    p = os.path.abspath(path)
    inst = {k[4:]: d for k, d in (stores_load().get("installs") or {}).items() if k.startswith("gog:")}
    for gid, d in dict(_gog_installed(), **inst).items():
        d = os.path.abspath(d)
        if p == d or p.startswith(d + os.sep):
            return str(gid)
    return ""


def _gog_play_load(gid):
    """المحفوظ للحساب المرتبط الآن، أو {}."""
    user = (store_account("gog") or {}).get("id")
    try:
        with open(_gog_play_path(gid), encoding="utf-8") as f:
            d = json.load(f)
        return d if user and d.get("user") == user else {}
    except (OSError, ValueError, AttributeError):
        return {}


def gog_play(gid):
    """{t, secs: وقت اللعب في GOG، ach: الإنجازات} من المحفوظ، بلا إنترنت. {} إن لم يُسأل بعد لهذا الحساب.
    الإنجازات بشكل steam_achievements، ومعها url أيقونتها."""
    d = _gog_play_load(gid)
    if d:
        d["ach"] = [dict(a, icon=media_file(a["url"]) if a["url"] else "") for a in d["ach"]]
    return d


def gog_play_fetch(gid):
    """يسأل GOG ويحفظ الجواب. True إن تغيّر ما يُعرض. StoreError إن تعذر، ويبقى المحفوظ كما هو."""
    user = (store_account("gog") or {}).get("id")
    client = gog_cloud_info(gid, "windows", full=False)["client"] or gog_cloud_info(gid, "osx", full=False)["client"]
    secs, ach = 0, []
    if not user:
        return False
    if client:
        hd = {"Authorization": "Bearer " + _gog_token()}

        def ask(what):
            try:
                return _sreq(GOG_PLAY % (urllib.parse.quote(client, safe=""), user, what), headers=hd)
            except StoreError as ex:
                if ex.http == 404:  # لم يلعبها عبر GOG، أو لا إنجازات لها
                    return {}
                raise
        secs = int(ask("sessions").get("time_sum") or 0) * 60  # بالدقائق
        for a in ask("achievements").get("items") or []:
            done = bool(a.get("date_unlocked"))
            ach.append({"name": str(a.get("name") or ""), "desc": str(a.get("description") or ""), "done": done,
                        "hidden": a.get("visible") is False, "t": int(_cloud_time(a.get("date_unlocked"))) if done else 0,
                        "url": str(a.get("image_url_unlocked" if done else "image_url_locked") or "")})
        ach.sort(key=lambda a: (not a["done"], -a["t"]))
    if (store_account("gog") or {}).get("id") != user:  # تبدّل الحساب أثناء الطلب
        return False
    old = _gog_play_load(gid)
    p = _gog_play_path(gid)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"user": user, "t": time.time(), "secs": secs, "ach": ach}, f, ensure_ascii=False)
    os.replace(p + ".tmp", p)
    return (secs, ach) != (old.get("secs") or 0, old.get("ach") or [])
