# @arabizer-part indent=0
# ================= تطبيق ستيم الرسمي (ماك وويندوز ولينكس): المحادثات وتثبيت الألعاب =================
# البرنامج هو الواجهة، وتطبيق ستيم ينفّذ: يفتح محادثة الصديق، وينزّل اللعبة ويثبّتها. الروابط steam:// واحدة على كل الأنظمة.
# التقدم يُقرأ من سجل اللعبة في مكتبته (appmanifest)، فلا يعتمد على بقاء البرنامج مفتوحاً. ستيم ويندوز المخفي على الماك شيء آخر.
STEAM_APP_GET = "https://store.steampowered.com/about/"


def steam_app_here():
    """هل تطبيق ستيم مثبت؟ مجلد بياناته يبقى بعد حذف التطبيق على الماك، فلا يكفي هناك."""
    if sys.platform == "darwin":
        return any(os.path.isdir(os.path.join(d, "Steam.app")) for d in ("/Applications", os.path.expanduser("~/Applications")))
    return bool(steam_roots())


def steam_chat_urls(sid):
    """روابط محادثة صديق بالترتيب: تطبيق ستيم نفسه (ويُفتح إن كان مغلقاً)، ثم المتصفح لمن ليس عنده التطبيق."""
    web = "https://steamcommunity.com/chat/friend/%d" % (int(sid) - 76561197960265728)
    return (["steam://friends/message/%s" % sid] if steam_app_here() else []) + [web]


def steam_app_install_state(appid):
    """(الحالة، المحمّل، الكل، مجلد اللعبة) من مكتبات تطبيق ستيم: "wait" لم يوافق اللاعب بعد في نافذة ستيم، و"get" ينزّلها،
    و"done" مثبتة."""
    for root in steam_roots():
        for lib in dict.fromkeys(p.replace("\\\\", "\\") for p in _steam_libraries(root)):
            apps = os.path.join(lib, "steamapps")
            try:
                with open(os.path.join(apps, "appmanifest_%s.acf" % appid), encoding="utf-8", errors="replace") as f:
                    st = vdf_load(f.read()).get("AppState") or {}
            except OSError:
                continue
            flags = str(st.get("StateFlags") or "0")
            path = os.path.join(apps, "common", st.get("installdir") or "")
            if flags.isdigit() and int(flags) & 4 and st.get("installdir") and os.path.isdir(path):
                return "done", 0, 0, path
            a, b = steamwin_progress(st, steamwin_staged(appid, lib))
            return "get", a, b, None
    return "wait", 0, 0, None


def dl_app_add(g):
    """يسجّل في التنزيلات لعبة ينزّلها تطبيق ستيم (status: app). لا تدخل طابور البرنامج ولا تُوقف منه."""
    with DL_LOCK:
        d = dl_load()
        d[g["key"]] = {"key": g["key"], "base_key": g["key"], "store": g["store"], "id": g["id"], "title": g["title"],
                       "url": g.get("url"), "image": g.get("image"), "dest": None, "status": "app", "via": "app", "err": None,
                       "files": [], "t": time.time()}
        dl_save(d)
