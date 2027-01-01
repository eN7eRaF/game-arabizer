# @arabizer-part indent=0
# =====================================================================
# 0ج) صندوق الإرسال: لا يخرج تقرير قبل موافقة اللاعب، ولا أثناء اللعب، ولا يضيع بلا إنترنت
# =====================================================================
# كل تقرير يُكتب أولاً في ~/.game_arabizer/outbox، ومنه وحده يُرسل. فما يراه اللاعب في «اعرض ما سيُرسل» هو الملف الذي
# يُرسل نفسه. الجواب «لا» يحذف المنتظر. المُرسل تبقى نسخته في outbox/sent شهراً ليراه صاحبه.
# الموافقة في الإعدادات: telemetry (False = رفض، وتفهمه الإصدارات الأقدم) وtelemetry_ok = {"terms", "at", "app"}.
TEL_TERMS = 2  # نص الموافقة: يزيد حين يتغير ما يُرسل أو من يستقبله، فيُسأل اللاعب من جديد
OUTBOX_MAX, OUTBOX_DAYS, OUTBOX_SENT_MAX, OUTBOX_SENT_DAYS = 20, 14, 60, 30
# lock للملفات وحدها، وsending يمسكه خيط الإرسال طوال انتظاره الشبكة: الواجهة لا تنتظره أبداً
_OUTBOX = {"lock": threading.Lock(), "sending": threading.Lock(), "held": set()}


def outbox_dir(sub=""):
    return os.path.join(os.path.expanduser("~"), ".game_arabizer", "outbox", sub)


def tel_answer():
    """جواب اللاعب عن إرسال التقارير: "yes" أو "no"، أو "" إن لم يُسأل بعد (أو تغيّر النص بعد موافقته)."""
    try:
        with open(os.path.join(os.path.expanduser("~"), ".game_arabizer.json"), encoding="utf-8") as f:
            c = json.load(f)
        if c.get("telemetry") is False:
            return "no"
        return "yes" if (c.get("telemetry_ok") or {}).get("terms") == TEL_TERMS else ""
    except Exception:  # noqa — لا إعدادات بعد: لم يُسأل
        return ""


def _outbox_list(sub=""):
    """ملفات التقارير، الأقدم أولاً."""
    try:
        return sorted(os.path.join(outbox_dir(sub), n) for n in os.listdir(outbox_dir(sub)) if re.match(r"\d+-\w+\.json$", n))
    except OSError:
        return []


def _outbox_user(ev):
    """تقرير ضغط اللاعب «إرسال» له: موافقته عليه وحده، فلا ينتظر جواب الإرسال التلقائي ولا يحذفه «لا»."""
    return (ev.get("report") or {}).get("level") == "user"


def outbox_asks():
    """هل تنتظر مشكلة جاهزة جواب اللاعب؟"""
    return telemetry_enabled() and not tel_answer() and any(
        not _outbox_user(ev) and ("problem" not in ev or "report" in ev) for _p, _t, ev in outbox_read())


def outbox_waiting():
    return len(_outbox_list())


def outbox_read(sub=""):
    """[(المسار، وقته، محتواه)] للعرض."""
    out = []
    for p in _outbox_list(sub):
        try:
            with open(p, encoding="utf-8") as f:
                out.append((p, int(os.path.basename(p).split("-")[0]) / 1000, json.load(f)))
        except (OSError, ValueError):
            pass
    return out


def _outbox_trim(sub, most, days):
    fs = _outbox_list(sub)
    old = (time.time() - days * 86400) * 1000
    for i, p in enumerate(fs):
        if i < len(fs) - most or int(os.path.basename(p).split("-")[0]) < old:
            try:
                os.remove(p)
            except OSError:
                pass


def _outbox_seen(sig, add=True):
    """هل سُجّلت هذه المشكلة من هذا الإصدار من قبل؟ المشكلة نفسها مرة واحدة لكل إصدار."""
    p = os.path.join(outbox_dir(), "seen.json")
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    if d.get(sig, [""])[0] == VERSION:
        return True
    if add:
        d[sig] = [VERSION, int(time.time())]
        d = dict(sorted(d.items(), key=lambda kv: kv[1][1])[-300:])
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(p + ".tmp", p)
    return False


def _outbox_save(p, ev):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(ev, f, ensure_ascii=False, indent=1, default=str)
    os.replace(p + ".tmp", p)


def _outbox_tidy():
    """الحدود، ثم صور التقارير التي أُرسلت أو انتهت مدتها."""
    _outbox_trim("", OUTBOX_MAX, OUTBOX_DAYS)
    _outbox_trim("sent", OUTBOX_SENT_MAX, OUTBOX_SENT_DAYS)
    left = {os.path.basename(p).split("-")[1][:8] for p in _outbox_list()}
    try:
        for n in os.listdir(outbox_dir("img")):
            if n[:8] not in left:
                os.remove(os.path.join(outbox_dir("img"), n))
    except OSError:
        pass


def outbox_put(event, sig=None, images=(), hold=False):
    """يحفظ تقريراً لينتظر دوره، ويعيد مساره. False إن كانت المشكلة (sig) مسجلة من هذا الإصدار.
    images: صور أرفقها اللاعب، بجانب التقرير. hold: من حفظه يرسله بنفسه الآن، فلا يأخذه خيط آخر."""
    import hashlib
    with _OUTBOX["lock"]:
        os.makedirs(outbox_dir("sent"), exist_ok=True)
        if sig and _outbox_seen(hashlib.sha256(sig.encode("utf-8", "replace")).hexdigest()[:20]):
            return False
        p = os.path.join(outbox_dir(), "%d-%s.json" % (time.time() * 1000, event["event_id"][:8]))
        if images:
            os.makedirs(outbox_dir("img"), exist_ok=True)
            event["images"] = ["%s-%d.jpg" % (event["event_id"][:8], i + 1) for i in range(len(images))]
            for n, b in zip(event["images"], images):
                with open(os.path.join(outbox_dir("img"), n), "wb") as f:
                    f.write(b)
        if hold:
            _OUTBOX["held"].add(p)
        _outbox_save(p, event)
        _outbox_tidy()
    return p


def outbox_refused(code):
    """مرفوض لشكله أو حجمه: إعادته لا تفيد. غيره (بلا اتصال، زحام، حد اليوم) يُعاد لاحقاً."""
    return 400 <= code < 500 and code not in (401, 403, 407, 408, 429)


def outbox_send(p, ev, timeout=4):
    """يرسل تقريراً واحداً إلى وجهته، وينقله إلى «المُرسل» أو يحذفه إن رُفض. يعيد رمز الجواب."""
    code = report_post(ev, lambda: _outbox_save(p, ev), max(timeout, 10)) if "report" in ev else _tel_post(ev, timeout)
    with _OUTBOX["lock"]:
        if code == 200 and os.path.exists(p):  # قد يحذفه «لا» أثناء الإرسال
            os.makedirs(outbox_dir("sent"), exist_ok=True)
            os.replace(p, os.path.join(outbox_dir("sent"), os.path.basename(p)))
        elif outbox_refused(code):
            os.remove(p)
        if code == 200:
            _outbox_tidy()
    if code != 200:
        sys.stderr.write("outbox: لم يُرسل التقرير (%s)\n" % (code or "بلا اتصال"))
    return code


def outbox_flush(timeout=4):
    """يبني تقارير المشاكل المسجلة، ثم يرسل المنتظر إن وافق اللاعب ولا لعبة تعمل. يعيد عدد ما أُرسل.
    الفشل لا يظهر للاعب: سطر في السجل، ويبقى لمرة أخرى. خادم لا يجيب لا يوقف ما يذهب إلى غيره."""
    n, down = 0, set()
    if not _OUTBOX["sending"].acquire(blocking=False):
        return 0  # خيط آخر يرسل الآن
    try:
        with _OUTBOX["lock"]:
            _outbox_tidy()
        for p, _at, ev in outbox_read():
            if PLAYING[0]():  # قد يبدأ لعبة بين تقرير وآخر
                break
            user = _outbox_user(ev)
            if p in _OUTBOX["held"] or not user and not telemetry_enabled():
                continue
            if "problem" in ev and "report" not in ev:
                if not report_fill(ev):
                    os.remove(p)
                    continue
                with _OUTBOX["lock"]:
                    if not os.path.exists(p):
                        continue
                    _outbox_save(p, ev)
            to = "report" in ev
            if to in down or PLAYING[0]() or not user and tel_answer() != "yes":  # وقد يرفض أو يلعب أثناء البناء
                continue
            code = outbox_send(p, ev, timeout)
            n += code == 200
            if code != 200 and not outbox_refused(code):
                down.add(to)
    except OSError as e:
        sys.stderr.write("outbox: %r\n" % (e,))
    finally:
        _OUTBOX["sending"].release()
    return n


def outbox_drop():
    """رفض اللاعب: يُحذف كل ما كان ينتظر جوابه، ويُنسى ما سُجّل منه. ما ضغط «إرسال» له بنفسه يبقى."""
    with _OUTBOX["lock"]:
        for p in [p for p, _t, ev in outbox_read() if not _outbox_user(ev)] + [os.path.join(outbox_dir(), "seen.json")]:
            try:
                os.remove(p)
            except OSError:
                pass


def outbox_forget():
    """نسخ ما حُذف من خادم التقارير، وما كان ينتظر الذهاب إليه."""
    with _OUTBOX["lock"]:
        for sub in ("", "sent"):
            for p, _t, ev in outbox_read(sub):
                if "report" in ev or "problem" in ev:
                    os.remove(p)
        _outbox_tidy()
