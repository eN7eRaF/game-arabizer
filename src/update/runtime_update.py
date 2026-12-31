# @arabizer-part indent=0
def install_web_engine(prog=None, step=None):
    """يثبّت المتصفح المدمج (QtWebEngine من PySide6-Addons) ويتحقق أنه يعمل فعلاً قبل إعادة التشغيل.
    كانت «pip install» ترجع نجاحاً لأن الحزمة مسجلة مثبتة بينما ملفات QtWebEngine ناقصة، فيدور البرنامج:
    تثبيت ← إعادة تشغيل ← تثبيت. الآن: إعادة تثبيت قسرية للحزمة نفسها، ثم فحص الاستيراد في عملية منفصلة،
    وكل المخرجات في logs/webengine_install.log."""
    import subprocess
    import PySide6
    ver = PySide6.__version__
    logp = os.path.join(CACHE_DIR, "logs", "webengine_install.log")
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    out = ["Python %s | PySide6 %s | %s" % (sys.version.split()[0], ver, sys.executable)]
    try:
        pdir = os.path.dirname(PySide6.__file__)
        out.append("PySide6 dir: %s" % pdir)
        out.append("QtWeb*: %s" % sorted(n for n in os.listdir(pdir) if n.startswith("QtWeb"))[:20])
    except Exception as ex:  # noqa
        out.append("listdir: %s" % ex)

    def check():
        r = subprocess.run([sys.executable, "-c", "from PySide6 import QtWebEngineWidgets, QtWebEngineCore; print('ok')"],
                           creationflags=_NOWIN, capture_output=True, text=True, timeout=120)
        out.append("import check rc=%s: %s" % (r.returncode, ((r.stdout or "") + (r.stderr or ""))[-1500:]))
        return r.returncode == 0 and "ok" in (r.stdout or "")
    ok = False
    if check():
        ok = True
    # من PySide6 6.12 صار QtWebEngine حزمة مستقلة: PySide6-WebEngine (إصدارها 6.12.0.140 = PySide6 + Chromium)؛
    # وقبلها كان داخل PySide6-Addons
    base = ".".join(ver.split(".")[:3])
    plans = []
    try:
        new = tuple(int(x) for x in base.split(".")[:2]) >= (6, 12)
    except ValueError:
        new = True
    if new:
        plans += [["PySide6-WebEngine==%s.*" % base], ["PySide6-WebEngine==%s.*" % base, "--no-cache-dir", "--force-reinstall",
                                                       "--no-deps"]]
    plans += [["PySide6-Addons==%s" % ver], ["PySide6-Addons==%s" % ver, "--force-reinstall", "--no-deps", "--no-cache-dir"]]
    for i, extra in enumerate(plans):
        if ok:
            break
        if step:
            step("⏳ تنزيل المتصفح المدمج وتثبيته... (قد يستغرق دقائق)" if i == 0 else
                 "⏳ محاولة أخرى لتثبيت المتصفح المدمج (%d)..." % (i + 1))
        cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check"] + extra
        r = subprocess.run(cmd, creationflags=_NOWIN, capture_output=True, text=True)
        out.append("$ %s\nrc=%s\n%s" % (" ".join(cmd[2:]), r.returncode, ((r.stdout or "") + (r.stderr or ""))[-3000:]))
        if r.returncode == 0 and check():
            ok = True
    try:
        with open(logp, "w", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")
    except OSError:
        pass
    if not ok:
        tail = out[-1].splitlines()[-1] if out else ""
        raise RuntimeError("تعذر تشغيل المتصفح المدمج بعد تثبيته.\n%s\n(التفاصيل في logs/webengine_install.log — استخدم «الإبلاغ عن مشكلة»)"
                           % tail[:300])


def _ensure_pyside6():
    """يثبّت مكتبة الواجهة تلقائياً إن لم تكن موجودة."""
    try:
        import PySide6  # noqa
        return True
    except ImportError:
        pass
    import subprocess
    print("تثبيت مكونات الواجهة (مرة واحدة فقط)...")
    for cmd in ([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", "PySide6-Essentials"],):
        try:
            r = subprocess.run(cmd, creationflags=_NOWIN)
            if r.returncode != 0:
                subprocess.run([sys.executable, "-m", "ensurepip", "--default-pip"], creationflags=_NOWIN)
                subprocess.run(cmd, creationflags=_NOWIN)
        except Exception:  # noqa
            pass
    try:
        import importlib
        importlib.invalidate_caches()
        import PySide6  # noqa
        return True
    except ImportError:
        return False


CRASH_LOG = os.path.join(CACHE_DIR, "logs", "session.log")
PREV_CRASH = [None]


def _setup_crash_log():
    """يسجّل الانهيارات (faulthandler) وتحذيرات Qt، ويحتفظ بتقرير الانهيار السابق إن وُجد."""
    import faulthandler
    try:
        os.makedirs(os.path.dirname(CRASH_LOG), exist_ok=True)
        if os.path.exists(CRASH_LOG):
            old = open(CRASH_LOG, encoding="utf-8", errors="replace").read()
            if ("Fatal Python error" in old or "Segmentation" in old or "Traceback" in old) \
                    and "CLEAN_EXIT" not in old:
                PREV_CRASH[0] = old[-6000:]
                tel_report_prev_crash(old[-20000:])  # في الخلفية: لا يؤخر الفتح
                with open(os.path.join(os.path.dirname(CRASH_LOG), "last_crash.log"), "w", encoding="utf-8") as f:
                    f.write(old)
            elif log_hung(old):  # تجمّد ولم يرجع حتى أُغلق إجبارياً
                tel_report_prev_crash(old[-20000:])
                with open(os.path.join(os.path.dirname(CRASH_LOG), "last_crash.log"), "w", encoding="utf-8") as f:
                    f.write(old[:200] + "\n…\n" + old[-60000:])
        f = open(CRASH_LOG, "w", encoding="utf-8", buffering=1)
        f.write("Game Arabizer %s | %s | Python %s\n" % (VERSION, sys.platform, sys.version.split()[0]))
        faulthandler.enable(f, all_threads=True)
        try:
            os.dup2(f.fileno(), 2)  # تحذيرات Qt تذهب للسجل أيضاً
        except OSError:
            pass
        sys.stderr = f
        _setup_crash_log.f = f
        tel_install_thread_hook()
    except Exception:  # noqa
        pass


_HANG_END = "HANG_END"
_hang_t = [0.0]


def ui_hang_arm(after=8.0):
    """تجمّد كامل: خيط علق وهو يمسك قفل بايثون، فلا يعمل أي خيط بايثون آخر (ومنها مراقب التجمّد). faulthandler يعدّ
    بخيط C بلا القفل: إن لم تُجدَّد المهلة يكتب في سجل الجلسة أين يقف كل خيط. تُجدَّد مع نبضة الواجهة."""
    import faulthandler
    now = time.monotonic()
    f = getattr(_setup_crash_log, "f", None)
    if f is None or now - _hang_t[0] < min(2.0, after / 4):
        return
    if _hang_t[0] and now - _hang_t[0] > after:  # كُتب ثم رجعت الواجهة (أو نام الجهاز): ليس تجمّداً دائماً
        f.write("\n%s\n" % _HANG_END)
    _hang_t[0] = now
    faulthandler.dump_traceback_later(after, file=f)


def _mark_clean_exit():
    try:
        _setup_crash_log.f.write("\nCLEAN_EXIT\n")
        _setup_crash_log.f.flush()
    except Exception:  # noqa
        pass


def mac_open_again():
    """يفتح نسخة التطبيق التي تعمل الآن نفسها من جديد (لا أي نسخة قديمة أخرى على الجهاز)."""
    import subprocess
    if sys.platform != "darwin":
        return
    bundle = None
    for pid in (os.getpid(), os.getppid()):
        try:
            r = subprocess.run(["/usr/bin/lsappinfo", "info", "-only", "bundlepath", "-app", "pid=%d" % pid],
                               capture_output=True, text=True, timeout=5)
            m = re.search(r'"LSBundlePath"\s*=\s*"([^"]+\.app)"', r.stdout or "")
            if m:
                bundle = m.group(1)
                break
        except Exception:  # noqa
            pass
    try:
        with open(os.path.join(CACHE_DIR, "restart.flag"), "w") as f:
            f.write(str(time.time()))
    except OSError:
        pass
    cmd = ["/usr/bin/open", "-n", "-a", bundle] if bundle else ["/usr/bin/open", "-n", "-b", "app.gamearabizer"]
    env = {k: v for k, v in os.environ.items() if k != "ARABIZER_NO_REDIRECT"}
    try:  # ننتظر الأمر: ما يبدأه البرنامج يُقتل معه حين ينتهي
        subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        pass


def _end_process(rc=0):
    """ينهي العملية الآن. ويندوز: os._exit يفكك مكتبات Qt (DllMain) وخيوطها أُوقفت في منتصف عملها، فتنهار العملية أحياناً
    بـ access violation بعد أن أغلق اللاعب البرنامج بسلام (ثبت في فحص الواجهة). TerminateProcess ينهيها بلا تفكيك."""
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:  # noqa
        pass
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.WinDLL("kernel32")
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            k.TerminateProcess(k.GetCurrentProcess(), rc)
        except Exception:  # noqa
            pass
    os._exit(rc)


def _quit_fast(rc=0, grace=4.0):
    """بعد إغلاق النافذة: لا ننتظر أعمالاً لم تبدأ. بايثون عند الخروج ينهي كل ما في طوابير ThreadPoolExecutor
    (أغلفة مئات ألعاب المتاجر)، فبقي البرنامج «يعمل في الخلفية» دقائق بعد التحديث. نلغي ما لم يبدأ،
    ونمهل الباقي قليلاً ثم تُنهى العملية."""
    from concurrent.futures import ThreadPoolExecutor
    for o in gc.get_objects():
        if issubclass(type(o), ThreadPoolExecutor):  # لا isinstance: وكيل ضعيف مات صاحبه يرفع خطأ
            try:
                o.shutdown(wait=False, cancel_futures=True)
            except Exception:  # noqa
                pass

    t = threading.Timer(grace, _end_process, (rc,))
    t.daemon = True
    t.start()
    return rc


def _exit_after_gui(rc=0, grace=4.0):
    """آخر ما يفعله البرنامج بعد إغلاق واجهته: يمهل الأعمال الجارية (حفظ ملف) ثم ينهي العملية نفسه، بلا تفكيك بايثون.
    في التفكيك تُهدم كائنات Qt والوسائط، وإن علق واحد منها بقيت العملية (ونافذتها على الماك) بلا شيء يوقفها:
    مهلة _quit_fast خيط خفي، وبايثون يوقف الخيوط الخفية حين يبدأ التفكيك."""
    end = time.monotonic() + grace
    for t in threading.enumerate():
        if t is not threading.current_thread() and not t.daemon:
            t.join(max(0.0, end - time.monotonic()))
    _end_process(rc or 0)


def _ver_tuple(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def _file_version(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            head = f.read(4000)
        m = re.search(r'^VERSION = "([0-9.]+)"', head, re.M)
        return m.group(1) if m else None
    except OSError:
        return None


UPDATE_REPO = "eN7eRaF/game-arabizer"
UPDATE_RAW = "https://raw.githubusercontent.com/%s/main/" % UPDATE_REPO
# ما يُنزَّل هو النسخة المنشورة: يكتبها النشر مع version.txt في التزام واحد. arabizer.py في جذر main يتغيّر لحظة الدمج،
# قبل الفحوص والنشر بدقائق، فكان رقمه يخالف version.txt ويفشل التحديث
UPDATE_FILE = "Game Arabizer.app/Contents/Resources/arabizer.py"


def github_update_fetch(manual=False):
    """تحديث من GitHub: يقرأ رقم آخر إصدار (ملف صغير)، وإن كان أحدث ينزّل البرنامج ويتحقق منه
    ثم يضعه مكان النسخة المثبتة (مع حفظ السابقة للرجوع).
    يعيد رقم الإصدار الجديد أو None؛ ومع manual=True يعيد (الحالة، تفاصيل): new / latest / error."""
    def ret(state, info=None):
        return (state, info) if manual else (info if state == "new" else None)
    if not manual and cfg_get_safe("auto_update", True) is False:
        return ret("off")
    try:
        rv = _http_raw(UPDATE_RAW + "version.txt?t=%d" % int(time.time()), timeout=15).decode("utf-8").strip()
    except Exception as ex:  # noqa
        return ret("error", "تعذر الاتصال بـ GitHub: %s" % ex)
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)*", rv or ""):
        return ret("error", "رد غير متوقع من GitHub")
    inst = os.path.join(CACHE_DIR, "app", "arabizer.py")
    have = _file_version(inst) or VERSION
    if _guard_is_bad(rv):  # هذا الإصدار توقف عند التشغيل على هذا الجهاز ورجعنا عنه: ننتظر الذي بعده
        return ret("latest", have)
    if _ver_tuple(rv) <= max(_ver_tuple(have), _ver_tuple(VERSION)):
        return ret("ready" if _ver_tuple(have) > _ver_tuple(VERSION) else "latest", have)
    try:
        data = _http_raw(UPDATE_RAW + urllib.parse.quote(UPDATE_FILE) + "?t=%d" % int(time.time()), timeout=120)
        txt = data.decode("utf-8")
        m = re.search(r'^VERSION = "([0-9.]+)"', txt[:4000], re.M)
        if not m or m.group(1) != rv:
            return ret("error", "الملف المنزّل غير مكتمل، أعد المحاولة")
        compile(txt, "arabizer.py", "exec")  # لا نثبّت ملفاً ناقصاً أو تالفاً
    except Exception as ex:  # noqa
        return ret("error", "تعذر تنزيل التحديث: %s" % ex)
    import shutil
    os.makedirs(os.path.dirname(inst), exist_ok=True)
    if os.path.isfile(inst):
        shutil.copyfile(inst, os.path.join(os.path.dirname(inst), "arabizer_prev.py"))
    with open(inst + ".tmp", "wb") as f:
        f.write(data)
    os.replace(inst + ".tmp", inst)
    return ret("new", rv)


REPORT_REPO = "eN7eRaF/game-arabizer-reports"  # مستودع خاص للتقارير (لا تُرفع للمستودع العام)


def report_device():
    """مجلد تقارير هذا الجهاز: نظامه ورقم قصير ثابت، بلا اسمه (اسم الجهاز فيه غالباً اسم صاحبه)."""
    import hashlib
    here = {"darwin": "macos", "win32": "windows"}.get(sys.platform, "linux")
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            here = "steamdeck" if re.search(r'(?m)^ID="?steamos', f.read()) else here
    except OSError:
        pass
    return "%s-%s" % (here, hashlib.sha256(("report:" + _tel_install_id()).encode()).hexdigest()[:6])


def github_upload_report(path, token, repo=None):
    """يرفع ملف التقرير إلى مستودع التقارير الخاص عبر GitHub API. يعيد رابط الملف هناك.
    يُفحص الملف الجاهز قبل الرفع، وما فيه أثر شخصي لا يُرفع."""
    import base64
    repo = repo or REPORT_REPO
    dev = report_device()
    left = report_check(path)
    if left:
        raise RuntimeError("بقيت في التقرير بيانات شخصية (%s)" % "، ".join(sorted({n for n, _k in left})[:3]))
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(path))
    rel = "reports/%s/%s" % (dev, name)
    body = json.dumps({"message": "تقرير: %s (%s)" % (name, VERSION),
                       "content": base64.b64encode(open(path, "rb").read()).decode("ascii")}).encode("utf-8")
    req = urllib.request.Request("https://api.github.com/repos/%s/contents/%s" % (repo, rel), data=body, method="PUT",
                                 headers={"Authorization": "Bearer " + token.strip(),
                                          "Accept": "application/vnd.github+json",
                                          "User-Agent": "GameArabizer/" + VERSION,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            res = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        msg = {401: "المفتاح غير صحيح أو انتهت صلاحيته", 403: "المفتاح لا يملك صلاحية الكتابة على المستودع",
               404: "لم أجد المستودع %s (أو المفتاح لا يصل إليه)" % repo}.get(e.code, "خطأ %s" % e.code)
        raise RuntimeError(msg)
    return (res.get("content") or {}).get("html_url") or rel


