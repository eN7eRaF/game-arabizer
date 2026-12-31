# @arabizer-part indent=8
# ================= وقت اللعب والإنجازات من GOG في صفحة اللعبة =================
# البيانات في src/library/gog_play.py. تُعرض من المحفوظ فوراً، ويُسأل GOG في الخلفية حين تُفتح الصفحة.
# لا رسالة إن تعذر: يبقى آخر ما عُرف، وما لا يعطيه GOG لا يظهر.


def store_play(self, p):
    """{gid, secs, ach} للعبة من GOG بحساب مرتبط، أو {}. ويجدد المحفوظ إن قدم."""
    gid = gog_id_for(p) if store_account("gog") else ""
    if not gid:
        return {}
    d = gog_play(gid)
    busy = self.__dict__.setdefault("_gog_play_busy", {})
    if time.time() - max(d.get("t") or 0, busy.get(gid, 0)) > GOG_PLAY_AGE:
        busy[gid] = time.time()  # حتى مع العطل: لا يُسأل مع كل فتح للصفحة
        threading.Thread(target=self.store_play_job, args=(p, gid), daemon=True).start()
    return dict(d, gid=gid)


def store_play_job(self, p, gid):
    try:
        new = gog_play_fetch(gid)
        for a in gog_play(gid).get("ach", ())[:self.ACH_PAGE]:  # أيقونات الصفحة قبل ظهورها
            if a["url"] and not os.path.isfile(a["icon"]):
                new = bool(fetch_media_file(a["url"])) or new
    except Exception as ex:  # noqa — يُسأل ثانية لاحقاً
        _diag("gog play %s: %r" % (gid, ex))
        return
    if new:
        self.bridge.ui.emit(lambda: self.game_path == p and self.pages.currentIndex() == 4 and self.open_game(p))
