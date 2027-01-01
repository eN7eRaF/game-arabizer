# @arabizer-part indent=0
# =====================================================================
# إرسال التقارير إلى خادم التقارير (server/reports): مشاكل الألعاب تلقائياً بعد الموافقة، وما يكتبه اللاعب بزر «إرسال التقرير»
# =====================================================================
# لا مفتاح كتابة في البرنامج: الخادم يستقبل من الجميع ويحدّ كل جهاز. رقم الجهاز عشوائي وسري، به وحده تُحذف تقاريره.
# ما يُرسل: الملخص (report_digest)، وسجلات أطول من القائمة نفسها حين يطلبها الخادم، وما أرفقه اللاعب بنفسه. لا ملف لعبة.
# كله يمر من صندوق الإرسال (outbox.py)، والأخطاء داخل البرنامج نفسه تبقى إلى Sentry.
REPORT_SERVER = "https://arabizer-reports.game-arabizer.workers.dev"
REPORT_BODY_MAX, REPORT_LOG_MAX, REPORT_IMAGE_MAX = 63000, 290000, 1450000  # دون حدود الخادم بقليل
_REPORT_TITLES = {"unknown_engine": "محرك غير معروف", "no_texts": "لا نصوص قابلة للتعريب",
                  "live_plugin": "إضافة الترجمة أثناء اللعب لم تعمل",
                  "letter_dialogue": "حوار يُرسم حرفاً حرفاً (نظام لا ندعمه بعد)", "arabize_failed": "التعريب لم يكتمل"}


def report_key(create=True):
    """رقم هذا الجهاز السري عند خادم التقارير. يُنشأ عند أول إرسال، ولا يدخل أي تقرير."""
    p = os.path.join(CACHE_DIR, "app", "report_key")
    try:
        with open(p, encoding="utf-8") as f:
            k = f.read().strip()
        if re.fullmatch(r"[0-9a-f]{32}", k):
            return k
    except OSError:
        pass
    if not create:
        return ""
    import secrets
    k = secrets.token_hex(16)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(k)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    return k


def report_http(method, path, data=None, timeout=15):
    """طلب إلى خادم التقارير. يعيد (رمز الجواب، محتواه)، و(0، {}) إن لم يصل. الفحوص لا ترسل شيئاً."""
    import urllib.error
    import urllib.request
    if any(os.environ.get(k) for k in ("ARABIZER_NO_TELEMETRY", "CI", "GITHUB_ACTIONS")):
        return 0, {}
    try:
        req = urllib.request.Request(REPORT_SERVER + "/v1/" + path, data=data, method=method, headers={
            "User-Agent": "GameArabizer/" + VERSION, "X-Device-Key": report_key(),
            "Content-Type": "application/octet-stream"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code, body = r.status, r.read(100000)
    except urllib.error.HTTPError as e:
        code, body = e.code, b""
    except Exception:  # noqa — بلا إنترنت، أو لا يُكتب رقم الجهاز
        return 0, {}
    try:
        v = json.loads(body)
        return code, v if isinstance(v, dict) else {}
    except ValueError:
        return code, {}


def _report_gzip(o):
    import gzip
    return gzip.compress(json.dumps(o, ensure_ascii=False).encode("utf-8", "replace"))


def report_sig(*parts):
    """بصمة السبب: بها تُجمع تقارير المشكلة الواحدة من كل الأجهزة."""
    import hashlib
    return hashlib.sha256("|".join(str(p or "").strip().lower() for p in parts).encode("utf-8", "replace")).hexdigest()[:16]


def report_cause(tp, val, tb):
    """(ما يعرّف سبب الخطأ، سطره المقروء): نوعه ومكانه في src/ ونصه بلا أرقام ولا أسماء ملفات، فلا يتغير بين لعبة وأخرى."""
    fr = _tel_frames(tb)
    top = next((f for f in reversed(fr) if f.get("in_app")), fr[-1] if fr else {})
    msg = re.sub(r"'[^']*'|\"[^\"]*\"|«[^»]*»|\S*[/\\]\S*|0x[0-9a-fA-F]+|\d+", "#", str(val))[:120]
    return (tp.__name__, top.get("filename"), top.get("function"), msg), \
        "%s في %s (%s)" % (tp.__name__, top.get("filename") or "?", top.get("function") or "?")


def tel_game_problem(kind, game, engine=None, detail="", extra=None, path="", exc=None, wait=False):
    """مشكلة في لعبة لاحظها البرنامج: تدخل صندوق الإرسال مرة لكل لعبة وإصدار. التقرير نفسه يُبنى بعد إغلاق اللعبة.
    سبب معروف (exc، أو عيب محرك بعينه) يجمع كل الألعاب في بند واحد، وغيره بند لكل لعبة. لا يرمي استثناءً أبداً."""
    try:
        import traceback
        import uuid
        if not telemetry_enabled():
            return False
        cause, err = (), ""
        if exc:
            cause, detail = report_cause(*exc)
            err = "".join(traceback.format_exception(*exc))[-3000:]
        elif kind == "letter_dialogue":
            cause = (engine,)
        ev = {"event_id": uuid.uuid4().hex, "problem": {
            "sig": report_sig("auto", kind, *(cause or ("game", game))), "kind": "game_" + kind, "game": game or "",
            "title": "%s: %s%s" % (_REPORT_TITLES.get(kind, kind), game, (" — " + detail) if detail else ""),
            "engine": engine or "", "path": path, "error": err, "extra": {k: str(v)[:300] for k, v in (extra or {}).items() if v}}}
        if not outbox_put(ev, "game:%s:%s:%s:%s" % (kind, engine or "", game, "|".join(str(c) for c in cause))):
            return False
        if wait:
            outbox_flush()
        else:
            threading.Thread(target=outbox_flush, daemon=True).start()
        return True
    except Exception:  # noqa
        return False


def _report_size(o):
    return len(json.dumps(o, ensure_ascii=False).encode("utf-8", "replace"))


def _report_clean(o, cl):
    """(نسخة نظيفة، ما بقي فيها من أثر): كل نص داخل التقرير يُنظَّف ثم يُفحص بالفحص المستقل."""
    if isinstance(o, str):
        s = cl.text(o)
        return s, set(cl.leaks(s))
    if isinstance(o, (list, tuple)):
        got = [_report_clean(x, cl) for x in o]
        return [v for v, _l in got], set().union(*[x for _v, x in got])
    if isinstance(o, dict):
        got = {k: _report_clean(v, cl) for k, v in o.items()}
        names = {cl.text(k): v for k, (v, _l) in got.items()}
        return names, set().union(*[x for _v, x in got.values()], *[cl.leaks(k) for k in names if "." in k])
    return o, set()


def report_logs(read, names, digest, kind=""):
    """السجلات الأطول: القائمة نفسها التي يأخذ منها الملخص، بأول السجل وآخره. لا ملف لعبة ولا نصوصها."""
    g = digest.get("game") or {}
    game = (g.get("name") or "", g.get("folder") or "", str(g.get("appid") or ""))
    out = {}
    for n in _digest_logs(names, game[:2], kind, str(g.get("engine") or "")) + [x for x in ("game/launch.txt",) if x in names]:
        left = REPORT_LOG_MAX - _report_size(out) - 500
        if left < 2000:
            break
        body = _digest_private(_digest_mine_only(n, read(n).decode("utf-8", "replace"), game))
        while body and _report_size(body) > left:  # JSON يطيل النص: يُقاس بعد الترميز
            keep = min(len(body) * 3 // 4, left)
            head = body[:min(8000, keep // 4)].rpartition("\n")[0]
            body = head + "\n…\n" + body[-(keep - len(head)):].partition("\n")[2]
        if body.strip():
            out[n] = body
    return out


def report_build(zpath, level, head, entry=None, note=None):
    """ما يخرج من الجهاز من ملف تقرير جاهز: {"report", "log"}. جزء بقي فيه أثر شخصي يُحذف، فإن بقي في غير السجلات
    فلا تقرير (ValueError). head: sig وkind وtitle وgame وengine، وerror وextra للتلقائي."""
    import platform
    cl = ReportCleaner(report_keep(entry) + tuple(x for x in (head.get("game"),) if x))
    with zipfile.ZipFile(zpath) as z:
        names = set(z.namelist())
        dg = json.loads(z.read("digest.json"))
        log = report_logs(z.read, names, dg, (note or {}).get("kind") or "")
    if head.get("error"):
        dg["error"] = head["error"]
    if head.get("extra"):
        dg["detect"] = dict(head["extra"], **(dg.get("detect") or {}))
    rep = {"v": 1, "level": level, "sig": head["sig"], "kind": head["kind"][:40], "title": head["title"][:200],
           "os": {"darwin": "macOS", "win32": "Windows"}.get(sys.platform, platform.system() or sys.platform)[:40],
           "app": VERSION[:20], "game": str(head.get("game") or "")[:120], "engine": str(head.get("engine") or "")[:40]}
    if level == "user":
        rep["note"] = ((note or {}).get("text") or "").strip()

    def clean_logs(src):
        got = [_report_clean({n: t}, cl) for n, t in src.items()]
        return {n: t for v, left in got if not left for n, t in v.items()}
    logs, log = clean_logs(dg.pop("logs", None) or {}), clean_logs(log)
    rep, left = _report_clean(rep, cl)
    dg, left2 = _report_clean(dg, cl)
    if left | left2:
        raise ValueError("بقي في التقرير أثر شخصي (%s)، فلم يُرسل" % "، ".join(sorted(left | left2)))
    rep["title"], rep["note"] = rep["title"][:200], rep.get("note", "")[:1000]
    if level != "user":
        del rep["note"]
    rep["digest"] = dict(dg, logs=logs)
    while _report_size(rep) > REPORT_BODY_MAX and logs:
        logs.popitem()
    return {"report": rep, "log": log}


def report_fill(ev):
    """يبني تقرير مشكلة سجّلها البرنامج، بعد أن تُغلق اللعبة. يعيد False إن لم يمكن أن يُرسل."""
    pr = ev["problem"]
    entry = (lib_get(pr["path"]) or {"path": pr["path"], "name": pr["game"], "engine": pr["engine"]}) if pr.get("path") else None
    out = None
    try:
        out = make_report(entry, preview="auto", brief=True)
        ev.update(report_build(out, "auto", pr, entry))
        return True
    except Exception as ex:  # noqa — تقرير لم يُبنَ لا يوقف ما بعده
        sys.stderr.write("outbox: لم يُبنَ التقرير: %r\n" % (ex,))
        return False
    finally:
        if out:
            try:
                os.remove(out)
            except OSError:
                pass


def report_post(ev, save, timeout=15):
    """يرسل تقريراً جاهزاً إلى الخادم ثم ما طلبه من سجل وما أرفقه اللاعب. يعيد رمزاً كرمز Sentry: 200 اكتمل، 0 بلا اتصال.
    save تحفظ ما وصل إليه، فانقطاع في الوسط يكمل من مكانه ولا يكرر التقرير."""
    if "id" not in ev:
        code, got = report_http("POST", "report", _report_gzip(ev["report"]), timeout)
        if code not in (200, 201):
            return code
        ev["id"], ev["parts"] = str(got.get("id") or ""), []
        if ev["id"]:
            ev["parts"] = (["log"] if got.get("want") == "log" and ev.get("log") else []) + \
                ["img%d" % (i + 1) for i in range(len(ev.get("images") or []))]
        if "log" not in ev["parts"]:
            ev["log"] = {}  # لم يطلبه الخادم: «ما أُرسل» لا يعرض ما لم يُرسل
        save()
    while ev["parts"]:
        part = ev["parts"][0]
        try:
            if part == "log":
                data = _report_gzip(ev["log"])
            else:
                with open(os.path.join(outbox_dir("img"), ev["images"][int(part[3:]) - 1]), "rb") as f:
                    data = f.read()
            code, _got = report_http("PUT", "report/%s/%s" % (ev["id"], part), data, timeout * 2)
        except OSError:
            code = 404
        if code == 0 or code == 429 or code >= 500 and code != 507:
            return code
        ev["parts"].pop(0)  # وصل، أو رفضه الخادم لحجمه أو لانتهاء الساعة: إعادته لا تفيد
        save()
    return 200


def report_image(b):
    """صورة يقبلها الخادم (JPEG حتى 1.5 ميغابايت) بلا بياناتها المخفية، أو None."""
    try:
        from PySide6 import QtCore, QtGui
        im = QtGui.QImage.fromData(b)
        for side, q in ((2560, 88), (1920, 82), (1280, 75)):
            if im.isNull():
                break
            s = im if max(im.width(), im.height()) <= side else im.scaled(
                side, side, QtCore.Qt.AspectRatioMode.KeepAspectRatio, QtCore.Qt.TransformationMode.SmoothTransformation)
            buf = QtCore.QBuffer()
            buf.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
            if s.convertToFormat(QtGui.QImage.Format.Format_RGB888).save(buf, "JPEG", q) and buf.size() <= REPORT_IMAGE_MAX:
                return bytes(buf.data())
    except ImportError:
        pass
    return None


def report_user_item(zpath, entry, note):
    """(التقرير الذي كتبه اللاعب كما سيخرج، صوره). يُجمع باللعبة ونوع المشكلة."""
    kind, game = (note or {}).get("kind") or "other", (entry or {}).get("name") or ""
    head = {"sig": report_sig("user", kind, game), "kind": kind, "game": game, "engine": (entry or {}).get("engine") or "",
            "title": "%s: %s" % (dict(REPORT_KINDS).get(kind, kind), game or "البرنامج نفسه")}
    with zipfile.ZipFile(zpath) as z:
        imgs = [report_image(z.read(n)) for n in sorted(z.namelist()) if n.startswith("user/")]
    return report_build(zpath, "user", head, entry, note), [b for b in imgs if b]


def report_shown(ev, images=()):
    """[(اسم، نص)] لعرض تقرير كما يخرج: ما كتبه اللاعب والملخص، ثم كل سجل، ثم الصور بأحجامها."""
    if "report" not in ev:  # Sentry، أو مشكلة ينتظر بناء تقريرها إغلاق اللعبة
        pr = ev.get("problem")
        return [("التقرير", "يُجهَّز بعد إغلاق اللعبة: %s" % pr["title"] if pr else json.dumps(ev, ensure_ascii=False, indent=1))]
    return [("التقرير", json.dumps(ev["report"], ensure_ascii=False, indent=1))] + list((ev.get("log") or {}).items()) + \
        [("صورة %d" % (i + 1), "صورة أرفقتها أنت، %s" % fmt_size(len(b))) for i, b in enumerate(images)]


def report_user_send(zpath, entry, note):
    """زر «إرسال التقرير»: موافقة على هذا التقرير وحده، فيُرسل الآن مهما كان جواب الإرسال التلقائي.
    يعيد ("sent"، رقمه) أو ("wait"، السبب: "limit" أو "") ويبقى في الصندوق، أو ("bad"، السبب)."""
    import uuid
    try:
        item, imgs = report_user_item(zpath, entry, note)
    except ValueError as ex:
        return "bad", str(ex)
    ev = dict(item, event_id=uuid.uuid4().hex)
    p = outbox_put(ev, None, imgs, hold=True)
    try:
        code = outbox_send(p, ev, 20)
    finally:
        _OUTBOX["held"].discard(p)
    if code == 200:
        return "sent", ev.get("id") or ""
    return ("bad", "رفضه الخادم (%d)" % code) if outbox_refused(code) else ("wait", "limit" if code == 429 else "")


def report_forget():
    """«حذف تقاريري»: يحذف من الخادم كل ما أرسله هذا الجهاز، ثم نسخه هنا. يعيد العدد، أو None إن تعذر الوصول."""
    n = 0
    if report_key(create=False):
        code, got = report_http("DELETE", "reports")
        if code != 200:
            return None
        n = int(got.get("deleted") or 0)
        os.remove(os.path.join(CACHE_DIR, "app", "report_key"))  # الجديد برقم آخر لا يُربط بما مضى
    outbox_forget()
    return n
