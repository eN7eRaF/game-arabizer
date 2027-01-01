# @arabizer-part indent=0
# ================= ألعاب Epic Games: تثبيتها وتشغيلها بلا مشغّل Epic، بأداة Legendary =================
# Legendary برنامج مستقل (GPL-3.0، https://github.com/derrod/legendary): يُنزَّل من PyPI عند أول تثبيت، ويعمل عملية وحده،
# ولا شيء من كوده هنا. مجلده خاص بنا (EPIC_HOME) فلا يمس Legendary أو Heroic عند اللاعب.
# الدخول: يُعطى رمز وصول حسابنا وحده لوقت العملية ثم يُحذف. رمز التجديد لا يصله، فلا تتبدل جلسة اللاعب ولا تنتهي.
# لا يُستعمل ‎auth --import‎ أبداً: يُخرج اللاعب من مشغّل Epic.
LEGENDARY_VER = "0.21.1"
EPIC_OTHERS = {"ubisoftconnect": "Ubisoft Connect", "origin": "EA app", "the ea app": "EA app"}
EPIC_HOME = os.path.join(CACHE_DIR, "epic")
_EPIC_TOOL_LOCK, _EPIC_SES_LOCK = threading.Lock(), threading.Lock()
_epic_runs = {}  # {مجلد الأداة: عمليات تعمل فيه الآن}: رمز الوصول يُحذف بعد آخرها

# الأب يغلق أنبوب الإدخال (إيقاف، أو أُغلق البرنامج) فتتوقف العملية وأبناؤها: وإلا بقي التنزيل يعمل وحده
_EPIC_BOOT = """
import os, sys, threading, time
def gone():
    while os.read(0, 1):
        pass
    if os.name == "nt":
        import subprocess
        subprocess.call(["taskkill", "/T", "/F", "/PID", str(os.getpid())], creationflags=0x08000000)
    else:
        import signal
        os.killpg(0, signal.SIGINT)
        time.sleep(10)
        os.killpg(0, signal.SIGKILL)
threading.Thread(target=gone, daemon=True).start()
sys.argv = ["legendary"] + sys.argv[1:]
from legendary.cli import main
main()
"""


def _epic_cfg(*parts):
    return os.path.join(EPIC_HOME, "config", *parts)


def epic_tool(say=None):
    """مجلد أداة Legendary، ويُنزّلها أول مرة."""
    import shutil
    import subprocess
    d = os.path.join(EPIC_HOME, "legendary-" + LEGENDARY_VER)
    with _EPIC_TOOL_LOCK:
        if os.path.isfile(os.path.join(d, "legendary", "cli.py")):
            return d
        if sys.version_info < (3, 10):
            raise StoreError("هذه النسخة من البرنامج أقدم من أن تثبّت ألعاب Epic. نزّل «معرّب الألعاب» من جديد.")
        say and say("يجهّز أداة Epic، أول مرة فقط")
        new = d + ".new"
        shutil.rmtree(new, ignore_errors=True)
        os.makedirs(EPIC_HOME, exist_ok=True)
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-input",
                            "--only-binary", ":all:", "--target", new, "legendary-gl==" + LEGENDARY_VER],
                           capture_output=True, text=True, errors="replace", creationflags=_NOWIN)
        if r.returncode or not os.path.isfile(os.path.join(new, "legendary", "cli.py")):
            _diag("legendary install: %s" % (r.stderr or r.stdout)[-600:])
            shutil.rmtree(new, ignore_errors=True)
            raise StoreError("تعذر تنزيل أداة Epic. تأكد من الإنترنت ثم أعد المحاولة.")
        for n in os.listdir(EPIC_HOME):  # نسخة سابقة من الأداة
            if n.startswith("legendary-") and n != os.path.basename(new):
                shutil.rmtree(os.path.join(EPIC_HOME, n), ignore_errors=True)
        os.replace(new, d)
        return d


def _epic_session_file(offline, cfg):
    """يكتب دخول الأداة في مجلدها cfg: رمز وصول صالح نصف ساعة على الأقل، بلا رمز تجديد. offline: الاسم والرقم وحدهما."""
    import datetime
    tok, exp = "", 0
    if not offline:
        tok = _store_token("epic", 1800)
        exp = _store_access["epic"][1]
    acc = store_account("epic") or {}
    when = datetime.datetime.fromtimestamp(exp, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    os.makedirs(cfg, exist_ok=True)
    ini = os.path.join(cfg, "config.ini")
    if not os.path.isfile(ini):
        _write_text(ini, "[Legendary]\ndisable_update_check = true\ndisable_update_notice = true\n")
    tmp = os.path.join(cfg, "user.json.new")
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump({"access_token": tok, "refresh_token": "", "expires_at": when, "account_id": acc.get("id") or "",
                   "displayName": acc.get("name") or ""}, f)
    os.replace(tmp, os.path.join(cfg, "user.json"))


def epic_run(args, on_line=None, stop=None, offline=False, timeout=None, on_out=None, cfg=None):
    """يشغّل الأداة حتى تنتهي. يعيد (رمز الخروج، الناتج، السجل). on_line: كل سطر من السجل، وon_out: من الناتج.
    cfg: مجلد آخر للأداة غير مجلد التثبيت. DlStopped إن أوقفه اللاعب."""
    import subprocess
    tool, tz = epic_tool(), {"TZ": "UTC0"} if cfg else {}  # أسماء نسخ الحفظ أوقات بتوقيت غرينتش
    cfg = cfg or _epic_cfg()
    env = dict(os.environ, PYTHONPATH=tool, PYTHONUNBUFFERED="1", PYTHONUTF8="1", LEGENDARY_CONFIG_PATH=cfg, **tz)
    out, err, t0 = [], [], time.time()
    with _EPIC_SES_LOCK:
        _epic_session_file(offline, cfg)
        _epic_runs[cfg] = _epic_runs.get(cfg, 0) + 1
    try:
        p = subprocess.Popen([sys.executable, "-c", _EPIC_BOOT] + args, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", creationflags=_NOWIN,
                             start_new_session=os.name != "nt")

        def read(pipe, into, tell):
            for line in pipe:
                into.append(line.rstrip())
                del into[:-2000]
                try:
                    tell and tell(line)
                except Exception as ex:  # noqa — خطأ في العرض لا يوقف القراءة، وإلا امتلأ الأنبوب وعلق التنزيل
                    _diag("epic line: %r" % ex)
        ts = [threading.Thread(target=read, args=x, daemon=True) for x in ((p.stdout, out, on_out), (p.stderr, err, on_line))]
        for t in ts:
            t.start()
        why = None
        while p.poll() is None:
            why = DlStopped() if stop and stop() else \
                StoreError("لم يرد Epic في الوقت المناسب.") if timeout and time.time() - t0 > timeout else None
            if why:
                break
            time.sleep(0.2)
        try:
            p.stdin.close()
        except OSError:
            pass
        try:
            p.wait(15)
        except subprocess.TimeoutExpired:
            p.kill()
        for t, pipe in zip(ts, (p.stdout, p.stderr)):
            t.join(5)
            if not t.is_alive():
                pipe.close()
        if why:
            raise why
        return p.returncode, out, err
    finally:
        with _EPIC_SES_LOCK:
            _epic_runs[cfg] -= 1
            if not _epic_runs[cfg]:
                try:
                    os.remove(os.path.join(cfg, "user.json"))
                except OSError:
                    pass


# ---------- ما ثبّتته الأداة ----------
def epic_ours():
    """{اسم اللعبة عند Epic: سجلها} لما ثبّته البرنامج، من ملف الأداة نفسه."""
    try:
        with open(_epic_cfg("installed.json"), encoding="utf-8") as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(v, dict) and v.get("install_path")}
    except (OSError, ValueError, AttributeError):
        return {}


def epic_game_for(path):
    """(اسمها عند Epic، سجلها) للعبة ثبّتها البرنامج في هذا المجلد، أو (None, None)."""
    p = os.path.abspath(path or "/")
    for k, v in epic_ours().items():
        d = os.path.abspath(v["install_path"])
        if not v.get("is_dlc") and (p == d or p.startswith(d + os.sep)):
            return k, v
    return None, None


def epic_forget_gone(app=None):
    """ألعاب حُذفت مجلداتها تخرج من سجل الأداة، وإلا ظنتها مثبتة ولم تنزّلها ثانية. app: ويُنسى تنزيلها الناقص."""
    d = epic_ours()
    keep = {k: v for k, v in d.items() if os.path.isdir(v["install_path"])}
    if len(keep) != len(d):
        _write_text(_epic_cfg("installed.json"), json.dumps(keep, indent=2))
    if app and app not in keep:
        try:
            os.remove(_epic_cfg("tmp", app + ".resume"))
        except OSError:
            pass


def _epic_dlc(app, plat):
    """إضافات اللعبة التي يملكها الحساب ولها ملفات تنزيل لهذا النظام: [(اسمها عند Epic، عنوانها)]."""
    out = []
    try:
        with open(_epic_cfg("metadata", app + ".json"), encoding="utf-8") as f:
            main = json.load(f)["metadata"]["id"]
        for p in glob.glob(os.path.join(glob.escape(_epic_cfg("metadata")), "*.json")):
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            m = d.get("metadata") or {}
            if (m.get("mainGameItem") or {}).get("id") == main and plat in (d.get("asset_infos") or {}) and \
                    not ((m.get("customAttributes") or {}).get("ThirdPartyManagedApp") or {}).get("value"):
                out.append((d["app_name"], d.get("app_title") or m.get("title") or ""))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as ex:
        _diag("epic dlc: %r" % ex)
    return sorted(out)


def _epic_ask(args, **k):
    """ما تقوله الأداة بصيغة JSON، أو None."""
    _rc, out, err = epic_run(args, timeout=180, **k)
    for t in out:
        if t[:1] in "[{":
            try:
                return json.loads(t)
            except ValueError:
                pass
    _diag("epic %s: %s" % (args[0], "\n".join(err[-5:])))
    return None


def epic_parts(app, plat):
    """ما للعبة وإضافاتها التي يملكها الحساب: {base: [ما ينزل، ما يشغل]، parts: {إضافة لها ملفات: مثلها}، names، keys: إضافات بلا ملفات}.
    السؤال عن اللعبة يجدّد ما تعرفه الأداة عن مشتريات الحساب. ما هو مثبت حجمه في سجله، فلا يُسأل عنه."""
    def size(d):
        m = (d or {}).get("manifest") or {}
        return [int(m.get("download_size") or 0), int(m.get("disk_size") or 0)]
    d = _epic_ask(["info", app, "--json", "--platform", plat])
    if not d:
        raise StoreError("تعذر الوصول إلى Epic الآن. أعد المحاولة بعد قليل.")
    ours, out = epic_ours(), {"base": size(d), "parts": {}, "names": {}, "keys": []}
    for n, title in _epic_dlc(app, plat):
        out["names"][n] = title
        out["parts"][n] = [0, int(ours[n].get("install_size") or 0)] if n in ours else size(_epic_ask(["info", n, "--json", "--platform", plat]))
    for x in (d.get("game") or {}).get("owned_dlc") or []:
        if x.get("id") and x.get("title") and not x.get("app_name"):
            out["names"][x["id"]] = x["title"]
            out["keys"].append(x["id"])
    return out


def _epic_why(log, title):
    """سبب توقف الأداة بكلام اللاعب."""
    t = "\n".join(log[-200:])
    m = re.search(r"third-party store: (.+)", t)
    if m:
        return "«%s» لا تُثبَّت من Epic نفسه: يشغّلها برنامج %s." % (title, EPIC_OTHERS.get(m.group(1).strip().lower(), m.group(1).strip()))
    if "installation via Uplay" in t:
        return "«%s» لا تُثبَّت من Epic نفسه: يشغّلها برنامج Ubisoft Connect." % title
    m = re.search(r"Not enough available disk space! ([\d.]+) GiB < ([\d.]+) GiB", t)
    if m:
        return "المساحة لا تكفي: تحتاج %s أخرى." % fmt_size(int((float(m.group(2)) - float(m.group(1))) * 1024 ** 3) + 1)
    if "No write access" in t or "PermissionError" in t:
        return "لا يستطيع البرنامج الكتابة في مجلد التثبيت. اختر مكاناً آخر من %s." % settings_path("epic")
    if "in list of available games" in t:
        return "لم أجد «%s» في حسابك في Epic، أو ليس لها نسخة لهذا النظام." % title
    _diag("legendary: " + "\n".join(log[-25:]))
    return "انقطع التنزيل من Epic. أعد المحاولة: ما اكتمل من الملفات لا يُنزَّل ثانية."


# ---------- النسخة الأحدث ----------
_epic_vers = {}  # {النظام: (الوقت، {اسم اللعبة: نسختها عند Epic})}: طلب واحد لكل ألعاب الحساب


def epic_versions(plat):
    t, d = _epic_vers.get(plat, (0, None))
    if d is None or time.time() - t > 60:
        tok = _store_token("epic")
        try:
            r = _sreq("https://launcher-public-service-prod06.ol.epicgames.com/launcher/api/public/assets/%s?label=Live" % plat,
                      headers={"Authorization": "bearer " + tok}, ua=EPIC_UA)
        except Exception as ex:  # noqa
            _diag("epic versions: %r" % ex)
            raise StoreError("تعذر الوصول إلى Epic الآن. أعد المحاولة بعد قليل.")
        d = {x["appName"]: x["buildVersion"] for x in r if x.get("appName") and x.get("buildVersion")}
        _epic_vers[plat] = (time.time(), d)
    return d


def epic_latest_ver(j):
    """نسخة Epic الآن إن كانت أحدث من المثبتة (اللعبة أو إضافة مثبتة معها)، وإلا المثبتة كما هي في السجل."""
    ours, app = epic_ours(), str(j["id"])
    rec = ours.get(app)
    if not rec:
        return j.get("installed_ver")
    plat = rec.get("platform") or "Windows"
    vers = epic_versions(plat)
    if vers.get(app, rec.get("version")) != rec.get("version"):
        return vers[app]
    for n, _t in _epic_dlc(app, plat):
        if n in ours and vers.get(n, ours[n].get("version")) != ours[n].get("version"):
            return "%s+%s" % (rec.get("version"), vers[n])
    return j.get("installed_ver")


def epic_job_for(path):
    """سجل تنزيل لعبة Epic التي ثبّتها البرنامج في هذا المجلد، أو None."""
    app = epic_game_for(path)[0]
    return next((j for j in dl_load().values() if j.get("store") == "epic" and str(j.get("id")) == app
                 and j.get("installed_ver")), None) if app else None


# ---------- التعريب أثناء التحديث ----------
# الأداة تبني الملف الجديد من أجزاء الملف القديم في مكانه، ولا تنظر فيه: لو كان معرّباً خرج الجديد تالفاً. فترجع الملفات
# الأصلية أولاً («العب بدون تعريب» نفسها)، ثم يرجع التعريب لما لم يتبدل، وما تبدل يصير هو الأصل ويُعاد تعريبه من الذاكرة.
def _epic_swap_path(app):
    return os.path.join(EPIC_HOME, "swap-%s.json" % app)


def _epic_mark(path):
    try:
        st = os.stat(path)
        return [st.st_size, st.st_mtime_ns, st.st_ino]
    except OSError:
        return None


def _epic_stash_state(root):
    try:
        with open(os.path.join(root, ORIG_STASH, ORIG_STATE), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def epic_arabic_off(app, dest):
    """يرجع الملفات الأصلية قبل أن تكتب الأداة، ويحفظ علامة كل ملف ليُعرف ما تبدل."""
    epic_arabic_on(app, dest)
    marks = {}
    for r in gog_backup_roots(dest):
        if _epic_stash_state(r) is None:
            _orig_off_one(r)
        st = _epic_stash_state(r) or {}
        marks[r] = {"t": st.get("t"), "files": {x: _epic_mark(os.path.join(r, x)) for x in st.get("rels") or []}}
    _write_text(_epic_swap_path(app), json.dumps(marks, ensure_ascii=False))


def epic_arabic_on(app, dest):
    """يعيد التعريب بعد الأداة، ولو انقطعت في منتصفها. قابل للتكرار."""
    import shutil
    p = _epic_swap_path(app)
    try:
        with open(p, encoding="utf-8") as f:
            marks = json.load(f)
    except (OSError, ValueError):
        marks = {}
    for r in gog_backup_roots(dest) if os.path.isdir(dest) else []:
        st, m = _epic_stash_state(r), marks.get(r)
        if st is None:
            continue
        rels = st.get("rels") or []
        if m and m.get("t") == st.get("t"):  # التبديل الذي بدأناه نحن، لا ضغطة اللاعب
            new = [x for x in rels if _epic_mark(os.path.join(r, x)) != m["files"].get(x)]
            for x in new:
                here = os.path.join(r, x)
                if os.path.isfile(here):
                    b = os.path.join(r, BACKUP_DIR, x)
                    os.makedirs(os.path.dirname(b), exist_ok=True)
                    shutil.copy2(here, b)
                elif os.path.isfile(os.path.join(r, BACKUP_DIR, x)):  # حُذف مع إضافته: لا يعود مع «استرجاع الأصل»
                    os.remove(os.path.join(r, BACKUP_DIR, x))
                for y in (x, x + "c") if x.endswith(".rpy") else (x,):
                    old = os.path.join(r, ORIG_STASH, "files", y)
                    if os.path.isfile(old):
                        os.remove(old)
            for x in st.get("installed") or []:  # أضافه التعريب، وصار في النسخة الجديدة ملف بمكانه
                old = os.path.join(r, ORIG_STASH, "added", x)
                if os.path.isfile(old) and os.path.isfile(os.path.join(r, x)):
                    os.remove(old)
            st["rels"] = [x for x in rels if x not in set(new)]
            _write_text(os.path.join(r, ORIG_STASH, ORIG_STATE), json.dumps(st, ensure_ascii=False))
            marks.pop(r)
            _write_text(p, json.dumps(marks, ensure_ascii=False))
            _orig_on_one(r)
            if new:
                _orig_resign(r, rels)
        else:
            _orig_on_one(r)
        lib_set(dest, original=None)
    if os.path.isfile(p):
        os.remove(p)


# ---------- التثبيت والتحديث والتحقق ----------
def _epic_plat(works):
    return "Mac" if sys.platform == "darwin" and "mac" in (works or []) else "Windows"


def _epic_drop(j, app, names, stop):
    """يزيل إضافات. يعيد هل استبدلت ملفات من اللعبة أو إضافة أخرى: الأداة تحذفها معها، فتُصلح اللعبة بعدها."""
    def files(n):
        r = ours[n]  # اسم القائمة عند الأداة. ‎list-files‎ باسم اللعبة يدخل إلى Epic وينزّل قائمة النسخة الجديدة
        p = _epic_cfg("manifests", re.sub(r'[<>:"/\\|?*]', "", "%s_%s_%s" % (n, r.get("platform") or "Windows", r.get("version"))) + ".manifest")
        d = _epic_ask(["list-files", "--manifest", p, "--json"], stop=stop, offline=True) if os.path.isfile(p) else None
        return None if d is None else {x["filename"].lower() for x in d}
    ours, hit = epic_ours(), False
    gone = [files(n) for n in names]
    rest = [files(n) for n in [app] + [n for n, _t in _epic_dlc(app, ours[app].get("platform") or "Windows") if n in ours and n not in names]]
    if None in gone + rest or set().union(*gone) & set().union(*rest):
        hit = True
        j["part"] = "dlc"  # إن انقطع هنا: المرة التالية تفحص كل الملفات
        dl_update(j["key"], part="dlc")
    for n in names:
        _rc, _out, err = epic_run(["-y", "uninstall", n, "--skip-uninstaller"], stop=stop, offline=True)
        if n in epic_ours():
            _diag("epic uninstall: " + "\n".join(err[-10:]))
            raise StoreError("تعذرت إزالة الإضافة. أعد المحاولة.")
    return hit


def _epic_get(j, name, dest, plat, stop, progress, say, how, total=0):
    """يشغّل الأداة على لعبة أو إضافة. how: install (تثبيت، أو تحديث المثبت)، أو repair (يقرأ كل الملفات وينزّل ما اختلف).
    total: حجمها كاملة من محاولة سابقة: الأداة تحسب بعد الاستئناف ما بقي وحده. يعيد (سجلها، كم ملفاً ناقصاً أو تالفاً، نُزّل شيء؟)."""
    app, title = str(j["id"]), j["title"]
    size, bad, end, pc = [0, total], [0], set(), [None]

    def line(t):
        m = re.search(r"Download size: ([\d.]+) MiB", t)
        if m:
            end.add("get")
            size[0] = int(float(m.group(1)) * 1048576)
            size[1] = max(size[1], size[0])
            if name == app:
                dl_update(j["key"], size=size[1], full=size[1])
            say(None)
        m = re.search(r"- Downloaded: ([\d.]+) MiB", t)
        if m and size[1]:
            progress(min(size[1], size[1] - size[0] + int(float(m.group(1)) * 1048576)), size[1])
        m = re.search(r"Verification failed, (\d+) file\(s\) corrupted, (\d+) file", t)
        if m:
            bad[0] = int(m.group(1)) + int(m.group(2))
        if "Download size is 0" in t:
            end.add("same")
        elif "All done! Download manager quitting" in t:
            end.add("done")
        elif re.search(r"Writing for .* failed!", t):
            end.add("bad")

    def out(t):
        m = re.search(r"Verification progress: \d+/\d+ \((\d+)", t)
        if m and m.group(1) != pc[0]:
            pc[0] = m.group(1)
            say("يتحقق من الملفات %s٪" % pc[0])
    say("يقرأ قائمة الملفات")
    _rc, _out, err = epic_run(["-y", how, name] + (["--repair-and-update"] if how == "repair" else
                              ["--base-path", os.path.dirname(dest), "--game-folder", os.path.basename(dest), "--platform", plat]) +
                              ["--skip-sdl", "--skip-dlcs"], line, stop, on_out=out)
    if stop():
        raise DlStopped()
    got = epic_ours().get(name)
    # الأداة ترجع 0 حتى لما ترفضه، وتسجل اللعبة مثبتة وإن فشلت كتابة ملف أو انهار التنزيل
    if not got or not os.path.isdir(got["install_path"]) or "bad" in end or not end & {"same", "done"}:
        if got and "get" in end:
            dl_update(j["key"], repair=True)
        raise StoreError(_epic_why(_out + err, title))
    return got, bad[0], "done" in end


def epic_files_run(j, stop, progress=None, log=print, say=None):
    """يثبّت لعبة Epic وإضافاتها، أو يحدّثها، أو يتحقق منها (j["verify"]). يعيد (المجلد، رسالة، تغييرات السجل).
    الإيقاف يحفظ ما نُزّل، والاستئناف يكمله. التحديث يكتب في مكانه: j["part"] = (الطريقة: النسخة) لما بدأ ولم يكتمل."""
    say = say or (lambda t: None)
    progress = progress or (lambda a, b: None)
    app, dest, title = str(j["id"]), os.path.abspath(j["dest"]), j["title"]
    epic_tool(say)
    if stop():
        raise DlStopped()
    epic_forget_gone(app)
    rec = epic_ours().get(app)
    had, verify = bool(rec and j.get("installed_ver")), bool(j.get("verify"))
    if rec:
        dest = os.path.abspath(rec["install_path"])
    elif not j.get("fresh"):
        if os.path.isdir(dest) and os.listdir(dest):  # مجلد لعبة أخرى بالاسم نفسه: لا يُخلط بها
            dest += " (Epic)"
        if not os.path.isdir(dest) or not os.listdir(dest):
            dl_update(j["key"], dest=dest, fresh=True)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    plat = (rec or {}).get("platform") or _epic_plat(j.get("works"))
    skip, picked = set(j.get("dlc_off") or []), j.get("dlc_was") is not None
    how = "install"

    def recheck():  # نتيجة فحص قديم: الملفات قد تغيرت بعده
        try:
            os.remove(_epic_cfg("tmp", app + ".repair"))
        except OSError:
            pass
    if had:
        why = dl_game_busy[0](dest) if dl_game_busy[0] else None
        if why:
            raise StoreError(why)
        say("يقرأ قائمة الملفات")
        to = epic_versions(plat).get(app) or rec.get("version")
        # تطبيق ماك معرّب: توقيعه أُعيد فاختلف ملفه عن الأصل. ونسخة ثالثة صدرت قبل أن يكتمل التحديث: ما على الجهاز خليط
        signed = plat == "Mac" and any(".app" in os.path.relpath(x, dest) or any(".app" + os.sep in y for y in _orig_backup_rels(x))
                                       for x in gog_backup_roots(dest))
        if verify or signed or j.get("repair") or j.get("part") not in (None, "install:" + to):
            how = "repair"
        if how == "repair" and j.get("part") != "repair:" + to:
            recheck()
        epic_arabic_off(app, dest)
    elif j.get("repair") and rec:
        how = "repair"

    def moved(a, b):  # بدأ يكتب في ملفات اللعبة
        if had and j.get("part") != how + ":" + to:
            j["part"] = how + ":" + to
            dl_update(j["key"], part=j["part"])
        progress(a, b)
    bad, changed = 0, False
    try:
        drop = [n for n, _t in _epic_dlc(app, plat) if n in skip and n in epic_ours()] if had else []
        if drop:
            say("يزيل الإضافة")
            if _epic_drop(j, app, drop, stop):
                how = "repair"
                recheck()
        got, bad, changed = _epic_get(j, app, dest, plat, stop, moved, say, how, j.get("full") or 0)
        plat = got.get("platform") or plat
        for name, sub in _epic_dlc(app, plat):
            if name in skip:
                continue
            mine = epic_ours().get(name)
            if mine and not verify and how != "repair" and epic_versions(plat).get(name) == mine.get("version"):
                continue
            log("الإضافة: " + sub)
            try:
                _g, n, c = _epic_get(j, name, dest, plat, stop, moved, say, "repair" if mine and how == "repair" else "install")
                bad, changed = bad + n, changed or c
            except StoreError as ex:  # اللعبة نفسها سليمة: إضافة تعذرت لا تمنع لعبها. وما اختاره اللاعب الآن يُقال له
                if picked:
                    raise
                _diag("epic dlc %s: %s" % (name, ex))
        if had:
            dl_update(j["key"], status="installing", net=None)
    finally:
        if had:
            epic_arabic_on(app, dest)
    dest = os.path.abspath(got["install_path"])
    dl_update(j["key"], status="installing", net=None, dest=dest)
    fix_exec_bits(dest)
    if not had:
        _epic_prereq(got)
    store_install_set([k for k in (j["key"], j.get("base_key")) if k], dest)
    say(None)
    ver = got.get("version") or "1"
    if not had:
        msg = "✔ ثُبّتت اللعبة وأضيفت إلى مكتبتك."
    elif picked and ver == rec.get("version"):
        msg = "✔ طُبّق اختيارك للإضافات."
    elif not verify:
        msg = "✔ حُدّثت اللعبة."
    elif ver != rec.get("version"):
        msg = "✔ حُدّثت اللعبة إلى آخر نسخة، وفُحصت ملفاتها."
    else:
        msg = "أُصلح %s." % ar_n(bad, "ملف واحد", "ملفان", "ملفات", "ملفاً") if bad else "كل ملفات اللعبة سليمة."
    return dest, msg, {
        "installed_ver": ver, "ver": ver, "ver_name": ver, "epic_files": True, "files": [], "verify": None, "update_ver": None,
        "part": None, "repair": None, "did": ("verify" if verify else "update") if had else "install",
        "os": "mac" if got.get("platform") == "Mac" else "windows", "full": None, "fresh": None, "dlc_was": None,
        "changed": max(bad, 1) if had and changed else 0}


def _epic_prereq(rec):
    """ويندوز: مكونات ترفقها اللعبة (Visual C++ وغيرها) يثبّتها مثبّتها هو، ويسأل ويندوز عن الإذن."""
    import subprocess
    q = rec.get("prereq_info") or {}
    rel = gog_rel(q.get("path"))
    if os.name != "nt" or not rel:
        return
    exe = os.path.join(rec["install_path"], *rel.split("/"))
    if not os.path.isfile(exe):
        return
    try:
        subprocess.run('"%s" %s' % (exe, q.get("args") or ""), cwd=os.path.dirname(exe), shell=True, timeout=1800,
                       creationflags=_NOWIN)
    except (OSError, subprocess.SubprocessError) as ex:
        _diag("epic prereq: %r" % ex)


# ---------- التشغيل ----------
def epic_launch_exe(entry):
    """ملف تشغيل لعبة ويندوز كما حدده Epic، أو None."""
    if entry.get("source") != "Epic":
        return None
    _k, v = epic_game_for(entry.get("path"))
    rel = gog_rel((v or {}).get("executable"))
    exe = os.path.join(v["install_path"], *rel.split("/")) if rel and rel.lower().endswith(".exe") else ""
    return exe if exe and os.path.isfile(exe) else None


def epic_launch_args(app, stop=None):
    """(وسائط تشغيل اللعبة وفيها دخول اللاعب إلى Epic، ملاحظة له أو ""). بلا اتصال: تُشغَّل بلا دخول."""
    note = ""
    for offline in (False, True):
        try:
            rc, out, err = epic_run(["launch", app, "--json", "--skip-version-check", "--no-wine"] +
                                    (["--offline"] if offline else []), None, stop, offline, 40)
            d = json.loads(next(x for x in reversed(out) if x.startswith("{")))
            args = [str(x) for k in ("game_parameters", "user_parameters", "egl_parameters") for x in d.get(k) or []]
            return [x[1:-1] if len(x) > 1 and x[0] == x[-1] == '"' else x for x in args], note
        except DlStopped:
            raise
        except StoreError as ex:
            note = str(ex)
        except (StopIteration, ValueError):
            _diag("legendary launch: " + "\n".join(err[-15:]))
            note = "تعذر الوصول إلى Epic الآن."
    return [], note
