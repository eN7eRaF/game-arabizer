# @arabizer-part indent=0
# =====================================================================
# 0ج) صندوق الإرسال: لا يخرج تقرير قبل موافقة اللاعب، ولا أثناء اللعب، ولا يضيع بلا إنترنت
# =====================================================================
# كل تقرير تلقائي يُكتب أولاً في ~/.game_arabizer/outbox، ومنه وحده يُرسل. فما يراه اللاعب في «اعرض ما سيُرسل» هو الملف الذي
# يُرسل نفسه. الجواب «لا» يحذف المنتظر. المُرسل تبقى نسخته في outbox/sent شهراً ليراه صاحبه.
# الموافقة في الإعدادات: telemetry (False = رفض، وتفهمه الإصدارات الأقدم) وtelemetry_ok = {"terms", "at", "app"}.
TEL_TERMS = 1  # نص الموافقة: يزيد حين يتغير ما يُرسل أو من يستقبله، فيُسأل اللاعب من جديد
OUTBOX_MAX, OUTBOX_DAYS, OUTBOX_SENT_MAX, OUTBOX_SENT_DAYS = 20, 14, 60, 30
# lock للملفات وحدها، وsending يمسكه خيط الإرسال طوال انتظاره الشبكة: الواجهة لا تنتظره أبداً. playing: تضعها الواجهة
_OUTBOX = {"lock": threading.Lock(), "sending": threading.Lock(), "playing": lambda: False}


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


def outbox_put(event, sig):
    """يحفظ تقريراً نظيفاً لينتظر دوره. False إن كان مسجلاً من هذا الإصدار."""
    import hashlib
    with _OUTBOX["lock"]:
        os.makedirs(outbox_dir("sent"), exist_ok=True)
        if _outbox_seen(hashlib.sha256(sig.encode("utf-8", "replace")).hexdigest()[:20]):
            return False
        p = os.path.join(outbox_dir(), "%d-%s.json" % (time.time() * 1000, event["event_id"][:8]))
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(event, f, ensure_ascii=False, indent=1, default=str)
        os.replace(p + ".tmp", p)
        _outbox_trim("", OUTBOX_MAX, OUTBOX_DAYS)
    return True


def outbox_flush(timeout=4):
    """يرسل المنتظر إن وافق اللاعب ولا لعبة تعمل. يعيد عدد ما أُرسل. الفشل لا يظهر للاعب: سطر في السجل، ويبقى لمرة أخرى."""
    n = 0
    if not telemetry_enabled() or not _OUTBOX["sending"].acquire(blocking=False):
        return 0  # خيط آخر يرسل الآن
    try:
        _outbox_trim("", OUTBOX_MAX, OUTBOX_DAYS)
        _outbox_trim("sent", OUTBOX_SENT_MAX, OUTBOX_SENT_DAYS)
        for p, _at, ev in outbox_read():
            if tel_answer() != "yes" or _OUTBOX["playing"]():  # قد يرفض اللاعب أو يبدأ لعبة بين تقرير وآخر
                break
            code = _tel_post(ev, timeout)
            if code == 200:
                os.replace(p, os.path.join(outbox_dir("sent"), os.path.basename(p)))
                n += 1
            elif 400 <= code < 500 and code not in (401, 403, 407, 408, 429):
                os.remove(p)  # مرفوض لشكله أو حجمه: إعادته لا تفيد
            else:
                sys.stderr.write("outbox: لم يُرسل التقرير (%s)، يبقى لمرة أخرى\n" % (code or "بلا اتصال"))
                break
    except OSError as e:
        sys.stderr.write("outbox: %r\n" % (e,))
    finally:
        _OUTBOX["sending"].release()
    return n


def outbox_drop():
    """رفض اللاعب: يُحذف كل ما كان ينتظر، ويُنسى ما سُجّل منه."""
    with _OUTBOX["lock"]:
        for p in _outbox_list() + [os.path.join(outbox_dir(), "seen.json")]:
            try:
                os.remove(p)
            except OSError:
                pass
