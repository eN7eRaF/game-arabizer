# @arabizer-part indent=0
# ---------------- ستيم: التحقق من ملفات اللعبة وإصلاحها ----------------
# ستيم لويندوز المخفي يفحص اللعبة عند بدئه إن طلب ذلك سجلها (appmanifest): StateFlags=6 (مثبتة وتحتاج تحديثاً) مع
# FullValidateBeforeNextUpdate=1. قيس على الماك: «Verifying Installed» ثم «Fully Installed» بلا نافذة.
# أما steam://validate فيفتح نافذة ستيم الكاملة، فلا يُستعمل إلا مع تطبيق ستيم الذي ثبّت اللعبة بنفسه.

STEAM_VERIFY_FLAGS = "6"  # UpdateRequired (2) + FullyInstalled (4)
STEAM_VERIFY_STALL = 600


def steam_verify_kind(entry, path):
    """من يفحص ملفات اللعبة: "win" (ستيم لويندوز المخفي) أو "app" (تطبيق ستيم) أو None (ليست من ستيم)."""
    e = entry or {}
    if not e.get("appid"):
        return None
    if e.get("steamcmd"):
        return "win" if sys.platform == "darwin" and steamwin_installed() else None
    return "app" if "steamapps" in os.path.abspath(path).split(os.sep) and steam_info(path)[0] else None


def _steamwin_request(appid, change):
    """يكتب في سجل اللعبة أن ستيم يراجعها عند بدئه، مع التغيير change(st). ستيم يجب أن يكون مغلقاً: وهو مفتوح يكتب سجله
    من ذاكرته فوق الطلب."""
    st = _steamwin_manifest(appid)
    if not st:
        raise RuntimeError("اللعبة ليست في مكتبة Steam لنظام Windows. شغّلها مرة من البرنامج ثم أعد المحاولة.")
    st.update(StateFlags=STEAM_VERIFY_FLAGS, BytesToDownload="0", BytesDownloaded="0", BytesToStage="0", BytesStaged="0")
    change(st)
    mp = os.path.join(steamwin_library(), "steamapps", "appmanifest_%s.acf" % appid)
    with open(mp + ".part", "w", encoding="utf-8") as f:
        f.write(vdf_dump({"AppState": st}))
    os.replace(mp + ".part", mp)


def _steamwin_review(path, appid, change, doing, progress, step, sleep):
    """يغلق ستيم، ويكتب الطلب، ويشغّله، وينتظر حتى تعود اللعبة «مثبتة كاملة». يعيد حجم ما نُزّل بالبايت."""
    if not steamwin_logged_in():
        raise RuntimeError("ادخل في Steam أولاً من «%s»." % settings_path("steam"))
    step("⏳ أعيد تشغيل Steam في الخلفية…")
    steamwin_shutdown()
    steamwin_adopt(path, appid)
    _steamwin_request(appid, change)
    steamwin_start(["-silent"], os.path.join(CACHE_DIR, "logs", "steamwin.log"))
    step("⏳ " + doing)
    t0, last, need = time.time(), None, 0
    while True:
        sleep(2)
        st = _steamwin_manifest(appid)
        a, b = steamwin_progress(st, steamwin_staged(appid))
        need = max(need, b)
        if st.get("StateFlags") == "4":
            return need
        if (a, b, st.get("StateFlags")) != last:
            last, t0 = (a, b, st.get("StateFlags")), time.time()
            if progress and b:
                progress(a, b)
        elif time.time() - t0 > STEAM_VERIFY_STALL:
            raise RuntimeError("لم يكمل Steam العمل خلال عشر دقائق. تأكد من الاتصال بالإنترنت ثم أعد المحاولة.")


def steamwin_verify(path, appid, progress=None, step=print, sleep=time.sleep):
    """يفحص ملفات اللعبة وينزّل التالف والناقص. يعيد حجم ما أُعيد تنزيله بالبايت (0 = كل الملفات سليمة)."""
    return _steamwin_review(path, appid, lambda st: st.update(FullValidateBeforeNextUpdate="1"),
                            "Steam يفحص ملفات اللعبة…", progress, step, sleep)


def steamwin_dlc_set(path, appid, off, progress=None, step=print, sleep=time.sleep):
    """يستبعد إضافات off من لعبة مثبتة ويرجع غيرها: ستيم يحذف ملفات المستبعدة وينزّل الراجعة. بلا فحص كامل للملفات،
    فلا ترجع ملفات التعريب إلى أصلها. RuntimeError إن أنهى ستيم عمله والمستبعدة ما زالت مثبتة."""
    def change(st):
        steamwin_choice(st, (st.get("UserConfig") or {}).get("BetaKey") or "", off)
    got = _steamwin_review(path, appid, change, "Steam يطبّق اختيارك…", progress, step, sleep)
    here = {str(x.get("dlcappid")) for x in (_steamwin_manifest(appid).get("InstalledDepots") or {}).values()
            if isinstance(x, dict)}
    if here & set(off):
        raise RuntimeError("أنهى Steam عمله ولم يُزل الإضافة. أعد المحاولة، وإن تكرر فأرسل تقريراً.")
    return got
