# @arabizer-part indent=0
# =====================================================================
# 0b) تقارير الأخطاء التلقائية (Sentry) — بلا مكتبات خارجية
# =====================================================================
# كل خطأ غير معالج، أو انهيار في الجلسة السابقة، أو رجوع تلقائي لإصدار سابق، أو تعريب فشل، يُرسل إلى Sentry
# مع رقم الإصدار والنظام ومحركات اللعبة، فتصل أخطاء كل المستخدمين لا من يرفع تقريراً فقط.
# بلا أسماء ملفات شخصية: مسار البيت ← ~ واسم المستخدم يُحذف، والمفاتيح والكوكيز تُمسح قبل الإرسال.
# لا يُرسل شيء قبل موافقة اللاعب (outbox.py). ARABIZER_NO_TELEMETRY=1 يعطّل التسجيل نفسه، ولا يعمل في الفحوص.
SENTRY_DSN = "https://27613ebfbb6b2e1a1cb4b0ab26016c64@o4512595589726208.ingest.de.sentry.io/4512595592675408"
_TEL = {"sent": 0, "seen": set(), "max": 25}
_TEL_SECRET_RE = re.compile(
    r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{30,}|"
    r"(?i:(?:token|key|password|passwd|secret|cookie|authorization|session|xf_user|xf_session)[\"']?\s*[:=]\s*)"
    r"[\"']?[^\s\"',;]{6,})")


def telemetry_enabled():
    """هل تُسجَّل المشاكل؟ من لم يُسأل بعد تُسجَّل عنده وتنتظر جوابه، ومن رفض لا يُسجَّل شيء."""
    if os.environ.get("ARABIZER_NO_TELEMETRY") or os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        return False
    return tel_answer() != "no"


def _tel_scrub(s):
    """نص أو قائمة أو قاموس بلا بيانات شخصية: منظّف التقارير نفسه، وما تحته لخطأ وقع قبل اكتمال تحميل البرنامج."""
    if isinstance(s, dict):
        return {k: _tel_scrub(v) for k, v in s.items()}
    if isinstance(s, (list, tuple)):
        return [_tel_scrub(v) for v in s]
    if not isinstance(s, str):
        return s
    try:
        if time.monotonic() - _TEL.get("clean_at", -1e9) > 600:  # الحسابات والمفاتيح قد تتغير أثناء الجلسة
            _TEL["clean"], _TEL["clean_at"] = ReportCleaner(), time.monotonic()
        s = _TEL["clean"].text(s)
    except Exception:  # noqa
        pass
    home = os.path.expanduser("~")
    if home and len(home) > 3:
        s = s.replace(home, "~")
    try:
        import getpass
        u = getpass.getuser()
        if u and len(u) > 2:
            s = re.sub(r"(?i)(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(u), "<user>", s)
    except Exception:  # noqa
        pass
    return _TEL_SECRET_RE.sub(lambda m: m.group(0)[:4] + "…[مخفي]", s)


def _tel_install_id():
    p = os.path.join(os.path.expanduser("~"), ".game_arabizer", "app", "install_id")
    try:
        with open(p, encoding="utf-8") as f:
            v = f.read().strip()
            if v:
                return v
    except OSError:
        pass
    import uuid
    v = uuid.uuid4().hex
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(v)
    except OSError:
        pass
    return v


def _tel_src(lineno):
    """سطر في arabizer.py ← (الوحدة في src/، رقم السطر فيها)، من الجدول الذي يكتبه tools/build.py في آخر الملف."""
    parts = globals().get("_SRC_PARTS") or []
    best = None
    for name, start in parts:
        if start <= lineno:
            best = (name, start)
        else:
            break
    if not best:
        return None, lineno
    return "src/" + best[0], lineno - best[1] + 2  # +2: سطر الترويسة «@arabizer-part» لا يُنسخ


def _tel_frames(tb):
    import traceback
    me = os.path.abspath(__file__)
    frames = []
    for fs in traceback.extract_tb(tb) if tb else []:
        mine = os.path.abspath(fs.filename) == me
        fr = {"function": fs.name, "lineno": fs.lineno, "context_line": _tel_scrub(fs.line or ""),
              "in_app": mine, "filename": _tel_scrub(fs.filename)}
        if mine:
            mod, ln = _tel_src(fs.lineno)
            if mod:
                fr.update(filename=mod, abs_path=mod, module=mod[4:-3].replace("/", "."), lineno=ln)
        frames.append(fr)
    return frames


def _tel_log_tail(n=60):
    for name in ("session.log",):
        try:
            with open(os.path.join(os.path.expanduser("~"), ".game_arabizer", "logs", name),
                      encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()[-n:]
            return [{"category": "log", "message": _tel_scrub(x)[:400], "level": "info"} for x in lines if x.strip()]
        except OSError:
            pass
    return []


def _tel_post(event, timeout=4):
    """يرسل تقريراً إلى Sentry كما هو. يعيد رمز الجواب، و0 إن لم يصل."""
    import urllib.error
    import urllib.request
    m = re.match(r"https://([^@]+)@([^/]+)/(\d+)", SENTRY_DSN)
    key, host, pid = m.groups()
    env = json.dumps({"event_id": event["event_id"], "dsn": SENTRY_DSN}) + "\n" + \
        json.dumps({"type": "event"}) + "\n" + json.dumps(event, ensure_ascii=False, default=str) + "\n"
    req = urllib.request.Request(
        "https://%s/api/%s/envelope/" % (host, pid), data=env.encode("utf-8"), method="POST",
        headers={"Content-Type": "application/x-sentry-envelope",
                 "X-Sentry-Auth": "Sentry sentry_version=7, sentry_client=game-arabizer/%s, sentry_key=%s"
                                  % (VERSION, key)})
    try:
        urllib.request.urlopen(req, timeout=timeout).read()
        return 200
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:  # noqa — بلا إنترنت
        return 0


def _tel_sig(event):
    """ما يعرّف المشكلة نفسها: بصمتها، أو نوع الخطأ ومكانه بلا رقم السطر."""
    if event.get("fingerprint"):
        return event["fingerprint"][0]
    ex = ((event.get("exception") or {}).get("values") or [{}])[0]
    fr = (ex.get("stacktrace") or {}).get("frames") or [{}]
    top = next((f for f in reversed(fr) if f.get("in_app")), fr[-1])
    return "%s:%s:%s:%s" % (ex.get("type"), top.get("filename"), top.get("function"), (event.get("message") or {}).get("formatted"))


def _tel_send(event, wait=False, timeout=4):
    """التقرير يدخل صندوق الإرسال، ويخرج منه الآن إن وافق اللاعب من قبل ولا لعبة تعمل."""
    import uuid
    event.setdefault("event_id", uuid.uuid4().hex)
    if not outbox_put(event, _tel_sig(event)):
        return False
    if wait:
        outbox_flush(timeout)
    else:
        threading.Thread(target=outbox_flush, daemon=True).start()
    return True


def _tel_base(level, tags, extra):
    import hashlib
    import platform
    osname = {"darwin": "macOS", "win32": "Windows"}.get(sys.platform, platform.system() or sys.platform)
    osver = platform.mac_ver()[0] if sys.platform == "darwin" else platform.release()
    t = {"os": osname, "arch": platform.machine(), "python": sys.version.split()[0]}
    t.update({k: _tel_scrub(str(v))[:190] for k, v in (tags or {}).items() if v is not None})
    return {"platform": "python", "level": level, "timestamp": time.time(), "logger": "arabizer",
            "release": "game-arabizer@%s" % VERSION, "environment": "production",
            "user": {"id": hashlib.sha256(("sentry:" + _tel_install_id()).encode()).hexdigest()[:16]}, "tags": t,
            "contexts": {"os": {"name": osname, "version": osver},
                         "runtime": {"name": "CPython", "version": sys.version.split()[0]}},
            "extra": _tel_scrub(extra or {}),
            "breadcrumbs": {"values": _tel_log_tail()}}


def tel_capture_exc(tp, val, tb, level="error", tags=None, extra=None, wait=False):
    """يرسل خطأً (نوعه ورسالته ومكانه في src/) إلى Sentry. لا يرمي استثناءً أبداً."""
    try:
        if not telemetry_enabled() or _TEL["sent"] >= _TEL["max"] or tp is None:
            return False
        if issubclass(tp, (KeyboardInterrupt, SystemExit)):
            return False
        frames = _tel_frames(tb)
        top = next((f for f in reversed(frames) if f.get("in_app")), frames[-1] if frames else {})
        sig = (tp.__name__, top.get("filename"), top.get("lineno"))
        if sig in _TEL["seen"]:
            return False
        _TEL["seen"].add(sig)
        _TEL["sent"] += 1
        ev = _tel_base(level, tags, extra)
        ev["exception"] = {"values": [{"type": tp.__name__, "value": _tel_scrub(str(val))[:2000],
                                       "module": getattr(tp, "__module__", None),
                                       "stacktrace": {"frames": frames}}]}
        return _tel_send(ev, wait=wait)
    except Exception:  # noqa
        return False


def tel_capture_msg(msg, level="error", tags=None, extra=None, wait=False, fingerprint=None):
    """رسالة بلا استثناء (انهيار الجلسة السابقة، رجوع لإصدار سابق، انهيار المتصفح المدمج)."""
    try:
        if not telemetry_enabled() or _TEL["sent"] >= _TEL["max"]:
            return False
        key = ("msg", fingerprint or msg)
        if key in _TEL["seen"]:
            return False
        _TEL["seen"].add(key)
        _TEL["sent"] += 1
        ev = _tel_base(level, tags, extra)
        ev["message"] = {"formatted": _tel_scrub(msg)[:4000]}
        if fingerprint:
            ev["fingerprint"] = [fingerprint]
        return _tel_send(ev, wait=wait)
    except Exception:  # noqa
        return False


def tel_folder_shape(root, limit=40):
    """شكل مجلد اللعبة بلا مسارات: أسماء أعلى المجلد (والمجلد الفرعي الوحيد) وأكثر الامتدادات، لمعرفة المحرك."""
    import collections
    out = {}
    try:
        names = sorted(os.listdir(root))[:limit]
        out["top"] = names
        exts = collections.Counter()
        n = 0
        for dp, ds, fs in os.walk(root):
            ds[:] = [d for d in ds if not d.startswith(".")]
            for f_ in fs:
                exts[os.path.splitext(f_)[1].lower() or f_.lower()] += 1
                n += 1
            if n > 20000:
                break
        out["exts"] = dict(exts.most_common(15))
    except OSError:
        pass
    return out


def tel_game_problem(kind, game, engine=None, detail="", extra=None):
    """مشكلة في لعبة لم يرسل عنها اللاعب تقريراً (محرك غير معروف، لا نصوص، إضافة لم تعمل): تصل للمطوّر مرة لكل لعبة.
    بلا مسارات ولا نصوص اللعبة: الاسم والمحرك ونوع المشكلة وشكل المجلد فقط."""
    titles = {"unknown_engine": "محرك غير معروف", "no_texts": "لا نصوص قابلة للتعريب",
              "live_plugin": "إضافة الترجمة أثناء اللعب لم تعمل", "letter_dialogue": "حوار يُرسم حرفاً حرفاً (نظام لا ندعمه بعد)", "arabize_failed": "التعريب لم يكتمل"}
    return tel_capture_msg("%s: %s%s" % (titles.get(kind, kind), game, (" — " + detail) if detail else ""),
                           level="warning", tags={"kind": "game_" + kind, "engine": engine or "", "game": game},
                           extra=extra or {}, fingerprint="game:%s:%s:%s" % (kind, engine or "", game))


def log_hung(log_text):
    """هل انتهت الجلسة والواجهة متجمّدة؟ (ui_hang_arm كتب مكان التوقف ولم ترجع الواجهة بعده ولم يُغلق البرنامج طبيعياً)."""
    i = log_text.rfind("Timeout (")
    return i >= 0 and "HANG_END" not in log_text[i:] and "CLEAN_EXIT" not in log_text


def tel_hang_title(log_text):
    """خيط الواجهة آخر خيط يكتبه faulthandler، وأول سطر فيه مكان توقفه."""
    main = log_text[log_text.rfind("Timeout ("):].rsplit("\nThread 0x", 1)[-1]
    fn = re.search(r'File "[^"]*", line \d+ in ([^\n]+)', main)
    return "تجمّد في الجلسة السابقة%s" % ((" (في %s)" % fn.group(1).strip()) if fn else "")


def tel_report_prev_crash(log_text):
    """session.log من جلسة انتهت بانهيار (Fatal Python error / Segmentation / خطأ) أو بتجمّد دائم: نرسل أهم سطر منه."""
    if log_text and "Fatal Python error" not in log_text and log_hung(log_text):
        head = tel_hang_title(log_text)
        return tel_capture_msg(head, level="fatal", tags={"kind": "hang"},
                               extra={"session_log": log_text[log_text.rfind("Timeout ("):][:6000]}, fingerprint=head)
    if not log_text or "Fatal Python error" not in log_text:
        # خطأ عادي (Traceback) في جلسة أُغلقت بلا CLEAN_EXIT وصلنا وقت حدوثه: لا نعيده كانهيار (Sentry APP-2)
        return False
    first = log_text.splitlines()[0] if log_text else ""
    ver = re.search(r"Game Arabizer ([0-9.]+)", first)
    m = re.search(r"Fatal Python error: ([^\n]+)", log_text) or \
        re.search(r"\n(\w+(?:Error|Exception)[^\n]*)\n(?!.*\n\w+(?:Error|Exception))", log_text, re.S)
    head = m.group(1).strip() if m else "انهيار بلا رسالة"
    # الخيط المنهار «Current thread» يُكتب بعد الخيوط السليمة: مكان الانهيار أول سطر فيه، لا أول سطر في السجل
    where = re.findall(r'File "[^"]*", line (\d+) in (\w+)', log_text[max(0, log_text.rfind("\nCurrent thread 0x")):])
    fn = where[0][1] if where else ""
    return tel_capture_msg("انهيار في الجلسة السابقة: %s%s" % (head, (" (في %s)" % fn) if fn else ""), level="fatal",
                           tags={"kind": "crash", "crashed_version": ver.group(1) if ver else None},
                           extra={"session_log": log_text[-6000:]},
                           fingerprint="crash:%s:%s" % (re.sub(r"0x[0-9a-f]+|\d+", "N", head)[:80], fn))


def tel_install_thread_hook():
    """أخطاء الخيوط الخلفية (التعريب، التنزيلات، الجلب) لا تمر على sys.excepthook."""
    import threading
    old = getattr(threading, "excepthook", None)
    if old is None or getattr(old, "_arabizer", False):
        return

    def hook(a):
        if _qt_deleted_error(a.exc_type, a.exc_value):
            return  # خيط أنهى عمله بعد إغلاق النافذة: لا خطأ يُطبع ولا يُبلَّغ (كان يوقف فحص النشر)
        try:
            tel_capture_exc(a.exc_type, a.exc_value, a.exc_traceback, tags={"kind": "thread",
                                                                            "thread": getattr(a.thread, "name", "")})
        finally:
            old(a)
    hook._arabizer = True
    threading.excepthook = hook
