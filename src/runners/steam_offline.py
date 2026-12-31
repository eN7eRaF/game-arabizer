# @arabizer-part indent=0
# ================= اللعب بلا اتصال: وضع ستيم الرسمي «Offline Mode» =================
# ستيم يقرأ الوضع عند بدئه من سطر حسابه في loginusers.vdf ‎(WantsOfflineMode)‎، وهو ما تكتبه قائمته «Go Offline» نفسها.
# نكتبه قبل بدئه فقط: ستيم المفتوح يكتب الملف عند إغلاقه فيضيع تعديلنا. واللعبة يجب أن تكون شُغّلت مرة متصلة.
# الوضع يخص التشغيلة المطلوبة وحدها (steam_mode): أي بدء آخر لستيم (تنزيل، حساب، فحص ملفات) يكون متصلاً.
_STEAM_WANT = {"offline": False}
STEAM_NET_HOSTS = ("api.steampowered.com", "store.steampowered.com")


@contextlib.contextmanager
def steam_mode(offline):
    """ما يبدأ من ستيم داخلها يبدأ بهذا الوضع."""
    old, _STEAM_WANT["offline"] = _STEAM_WANT["offline"], bool(offline)
    try:
        yield
    finally:
        _STEAM_WANT["offline"] = old


def _steam_users():
    """(ملف الحسابات كله، سطر الحساب المحفوظ فيه أو None)."""
    try:
        with open(os.path.join(steamwin_dir(), "config", "loginusers.vdf"), encoding="utf-8", errors="replace") as f:
            d = vdf_load(f.read())
    except OSError:
        return {}, None
    return d, (d.get("users") or {}).get(steamwin_logged_in())


def steamwin_offline_now():
    """وضع ستيم المحفوظ، وهو وضع النسخة المفتوحة إن كانت مفتوحة."""
    return (_steam_users()[1] or {}).get("WantsOfflineMode") == "1"


def steamwin_mode_settle():
    """قبل بدء ستيم وهو مغلق: يكتب الوضع المطلوب له."""
    want, (d, me) = _STEAM_WANT["offline"], _steam_users()
    if me is None or (me.get("WantsOfflineMode") == "1") == want or steamwin_running():
        return
    # بلا الثاني يسأل ستيم «ابدأ بلا اتصال؟» في نافذة لا يراها اللاعب
    me.update(WantsOfflineMode="1" if want else "0", SkipOfflineModeWarning="1" if want else "0")
    p = os.path.join(steamwin_dir(), "config", "loginusers.vdf")
    with open(p + ".part", "w", encoding="utf-8") as f:
        f.write(vdf_dump(d))
    os.replace(p + ".part", p)


def steamwin_switch(offline, step=None):
    """ستيم مفتوح بالوضع الآخر يُغلق ليبدأ بالمطلوب. يعيد True إن أُغلق. لا يُغلق ولعبة تعمل عبره.
    step: تشغيل لعبة ينتظره اللاعب، فيكفي أن يخرج ستيم نفسه (ثوانٍ). وبلاه ينتظر كل بيئة Wine (حتى 90 ثانية)."""
    if not steamwin_running() or steamwin_offline_now() == bool(offline) or steamwin_game_open():
        return False
    if step:
        step("Steam يبدأ بلا اتصال" if offline else "Steam يعود متصلاً")
        steamwin_stop_client()
    else:
        steamwin_shutdown()
    return True


def steam_net_down():
    """لا طريق إلى خوادم ستيم الآن؟"""
    import socket
    for h in STEAM_NET_HOSTS:
        try:
            socket.create_connection((h, 443), timeout=4).close()
            return False
        except OSError:
            continue
    return True


def steam_offline_reason(e):
    """لماذا تُشغَّل هذه اللعبة بلا اتصال: «choice» اختاره اللاعب لها، «no-internet» الإنترنت مقطوع، أو "" (متصلة)."""
    if (e or {}).get("steam_offline"):
        return "choice"
    return "no-internet" if steamwin_session()[0] != "ready" and steam_net_down() else ""
