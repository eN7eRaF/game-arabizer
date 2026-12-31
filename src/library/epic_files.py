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
_epic_runs = [0]  # عمليات تعمل الآن: رمز الوصول يُحذف بعد آخرها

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


def _epic_session_file(offline):
    """يكتب دخول الأداة: رمز وصول صالح نصف ساعة على الأقل، بلا رمز تجديد. offline: الاسم والرقم وحدهما."""
    import datetime
    tok, exp = "", 0
    if not offline:
        tok = _store_token("epic", 1800)
        exp = _store_access["epic"][1]
    acc = store_account("epic") or {}
    when = datetime.datetime.fromtimestamp(exp, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    os.makedirs(_epic_cfg(), exist_ok=True)
    ini = _epic_cfg("config.ini")
    if not os.path.isfile(ini):
        _write_text(ini, "[Legendary]\ndisable_update_check = true\ndisable_update_notice = true\n")
    tmp = _epic_cfg("user.json.new")
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump({"access_token": tok, "refresh_token": "", "expires_at": when, "account_id": acc.get("id") or "",
                   "displayName": acc.get("name") or ""}, f)
    os.replace(tmp, _epic_cfg("user.json"))


def epic_run(args, on_line=None, stop=None, offline=False, timeout=None):
    """يشغّل الأداة حتى تنتهي. يعيد (رمز الخروج، الناتج، السجل). on_line: كل سطر من السجل. DlStopped إن أوقفه اللاعب."""
    import subprocess
    tool = epic_tool()
    env = dict(os.environ, PYTHONPATH=tool, PYTHONUNBUFFERED="1", PYTHONUTF8="1", LEGENDARY_CONFIG_PATH=_epic_cfg())
    out, err, t0 = [], [], time.time()
    with _EPIC_SES_LOCK:
        _epic_session_file(offline)
        _epic_runs[0] += 1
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
        ts = [threading.Thread(target=read, args=x, daemon=True) for x in ((p.stdout, out, None), (p.stderr, err, on_line))]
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
            _epic_runs[0] -= 1
            if not _epic_runs[0]:
                try:
                    os.remove(_epic_cfg("user.json"))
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
        return "لا يستطيع البرنامج الكتابة في مجلد التثبيت. اختر مكاناً آخر من الإعدادات، قسم Epic Games."
    if "in list of available games" in t:
        return "لم أجد «%s» في حسابك في Epic، أو ليس لها نسخة لهذا النظام." % title
    _diag("legendary: " + "\n".join(log[-25:]))
    return "انقطع التنزيل من Epic. أعد المحاولة: ما اكتمل من الملفات لا يُنزَّل ثانية."


def epic_files_run(j, stop, progress=None, log=print, say=None):
    """يثبّت لعبة Epic وإضافاتها. يعيد (المجلد، رسالة، تغييرات السجل). الإيقاف يحفظ ما نُزّل، والاستئناف يكمله."""
    say = say or (lambda t: None)
    progress = progress or (lambda a, b: None)
    app, dest, title = str(j["id"]), os.path.abspath(j["dest"]), j["title"]
    epic_tool(say)
    if stop():
        raise DlStopped()
    epic_forget_gone(app)
    had = epic_ours().get(app)
    if not had and not j.get("fresh"):
        if os.path.isdir(dest) and os.listdir(dest):  # مجلد لعبة أخرى بالاسم نفسه: لا يُخلط بها
            dest += " (Epic)"
        if not os.path.isdir(dest) or not os.listdir(dest):
            dl_update(j["key"], dest=dest, fresh=True)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    plat = "Mac" if sys.platform == "darwin" and "mac" in (j.get("works") or []) else "Windows"

    def get(name, plat, total=0):
        """total: حجمها كاملة من محاولة سابقة. الأداة تحسب بعد الاستئناف ما بقي وحده."""
        size = [0, total]

        def line(t):
            m = re.search(r"Download size: ([\d.]+) MiB", t)
            if m:
                size[0] = int(float(m.group(1)) * 1048576)
                size[1] = max(size[1], size[0])
                if name == app:
                    dl_update(j["key"], size=size[1], full=size[1])
                say(None)
            m = re.search(r"- Downloaded: ([\d.]+) MiB", t)
            if m and size[1]:
                progress(min(size[1], size[1] - size[0] + int(float(m.group(1)) * 1048576)), size[1])
        say("يقرأ قائمة الملفات")
        rc, _out, err = epic_run(["-y", "install", name, "--base-path", os.path.dirname(dest), "--game-folder",
                                  os.path.basename(dest), "--platform", plat, "--skip-sdl", "--skip-dlcs"], line, stop)
        got = epic_ours().get(name)
        if not got or not os.path.isdir(got["install_path"]):  # رمز الخروج 0 حتى لما ترفضه الأداة
            raise StoreError(_epic_why(_out + err, title))
        return got
    got = get(app, plat, j.get("full") or 0)
    if stop():
        raise DlStopped()
    for name, sub in _epic_dlc(app, got.get("platform") or plat):
        if name in epic_ours():
            continue
        log("الإضافة: " + sub)
        try:
            get(name, got.get("platform") or plat)
        except StoreError as ex:  # اللعبة نفسها مثبتة: إضافة تعذرت لا تمنع لعبها
            _diag("epic dlc %s: %s" % (name, ex))
    dest = os.path.abspath(got["install_path"])
    dl_update(j["key"], status="installing", net=None, dest=dest)
    fix_exec_bits(dest)
    if not had:
        _epic_prereq(got)
    store_install_set([k for k in (j["key"], j.get("base_key")) if k], dest)
    say(None)
    ver = got.get("version") or "1"
    return dest, "✔ ثُبّتت اللعبة وأضيفت إلى مكتبتك.", {
        "installed_ver": ver, "ver": ver, "ver_name": ver, "epic_files": True, "files": [], "did": "install",
        "os": "mac" if got.get("platform") == "Mac" else "windows", "full": None, "fresh": None, "changed": 0}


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
