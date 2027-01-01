# @arabizer-part indent=0
# ================= ألعاب ستيم الخاصة بويندوز على الماك: SteamCMD =================
# برنامج ستيم على الماك يرفض تثبيت لعبة بلا نسخة ماك. SteamCMD (أداة Valve الرسمية) يحمّل نسخة ويندوز
# بخيار SteamCmdForcePlatformType، ثم تعمل بالمشغّل المدمج (Wine). دخول ستيم الموحّد (اختيار المستخدم 2026-12-24):
# نافذة واحدة في البرنامج تقود SteamCMD عبر طرفية (pty): كلمة المرور تُمرَّر له مباشرة ولا تُحفظ ولا تُسجَّل، ثم
# موافقة الجوال أو رمز Steam Guard. SteamCMD يحتفظ بالدخول، ورقم الحساب منه يربط قائمة الألعاب بالحساب نفسه.
STEAMCMD_URL = "https://steamcdn-a.akamaihd.net/client/installer/steamcmd_osx.tar.gz"
_SCMD_PROGRESS = re.compile(r"Update state \(0x[0-9a-f]+\) (\w[\w ]*?), progress: [\d.]+ \((\d+) / (\d+)\)", re.I)
_SCMD_LOGIN_BAD = re.compile(r"FAILED \((Invalid Password|InvalidPassword|Two-factor|Account Logon Denied|"
                             r"Rate Limit|Invalid Login)|Cached credentials not found|password:|Steam Guard code", re.I)
_SCMD_ERRORS = (("No subscription", "حسابك لا تملك هذه اللعبة في Steam (أو أنها تجربة لا تُنزَّل بـ SteamCMD)."),
                ("Disk write failure", "تعذرت الكتابة على القرص: تأكد من المساحة الفارغة ثم استأنف التنزيل."),
                ("Not enough disk space", "لا توجد مساحة كافية على القرص لهذه اللعبة."),
                ("Missing configuration", "Steam لا يوفّر نسخة Windows من هذه اللعبة للتنزيل."),
                ("Invalid platform", "Steam لا يوفّر نسخة Windows من هذه اللعبة للتنزيل."),
                ("No connection", "لا يوجد اتصال بخوادم Steam: تأكد من الإنترنت ثم استأنف."))


def steamcmd_dir():
    return os.path.join(CACHE_DIR, "steamcmd")


def steamcmd_path():
    p = os.path.join(steamcmd_dir(), "steamcmd.sh")
    return p if os.path.isfile(p) else None


def _scmd_account():
    try:
        with open(os.path.join(steamcmd_dir(), "account.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def steamcmd_user():
    """اسم الدخول (لا كلمة المرور) الذي دخل به اللاعب في SteamCMD."""
    return (_scmd_account().get("user") or "").strip()


def steamcmd_sid():
    """رقم حساب ستيم (64 بت) الذي دخل به SteamCMD."""
    return str(_scmd_account().get("sid") or "")


def steamcmd_save_account(user, sid):
    os.makedirs(steamcmd_dir(), exist_ok=True)
    with open(os.path.join(steamcmd_dir(), "account.json"), "w", encoding="utf-8") as f:
        json.dump({"user": user, "sid": str(sid or "")}, f)


def steamcmd_logout():
    """تسجيل الخروج من SteamCMD: يُنسى الحساب ودخوله المحفوظ (config.vdf)، وتبقى الألعاب المحمّلة."""
    for f in ("account.json", "user.txt", os.path.join("config", "config.vdf")):
        try:
            os.remove(os.path.join(steamcmd_dir(), f))
        except OSError:
            pass


def steam_needs_windows_copy(g):
    """لعبة ستيم بلا نسخة ماك على الماك: برنامج ستيم يرفض تثبيتها، فتُحمَّل نسخة ويندوز بـ SteamCMD."""
    w = g.get("works") or []
    return sys.platform == "darwin" and g.get("store") == "steam" and "windows" in w and "mac" not in w


_STEAMWORKS_FOUND = set()


def steam_wrapped(path):
    """هل ملف التشغيل مغلّف بحماية Steam؟ يبدأ تنفيذه من قسم ‎.bind‎ الذي تضيفه، فيُغلق نفسه بلا Steam ولو لم تكن معه steam_api.dll."""
    import struct
    try:
        with open(path, "rb") as f:
            d = f.read(8192)
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        if d[:2] != b"MZ" or d[pe:pe + 4] != b"PE\0\0":
            return False
        at, start = pe + 24 + struct.unpack_from("<H", d, pe + 20)[0], struct.unpack_from("<I", d, pe + 40)[0]
        for i in range(struct.unpack_from("<H", d, pe + 6)[0]):
            size, va = struct.unpack_from("<II", d, at + 40 * i + 8)
            if d[at + 40 * i:at + 40 * i + 8].rstrip(b"\0") == b".bind" and va <= start < va + size:
                return True
    except (OSError, struct.error):
        pass
    return False


def uses_steamworks(root):
    """هل تحتاج اللعبة برنامج Steam: فيها steam_api.dll أو steam_api64.dll، أو ملفها مغلّف بحمايته (steam_wrapped)؟ كثير منها يُغلق نفسه بلا برنامج ستيم.
    البحث في المجلد كله: Unreal يضعها على عمق ستة مجلدات (Engine/Binaries/ThirdParty/Steamworks/Steamv151/Win64)،
    وحدّ العمق القديم (أربعة) جعل DRAGON QUEST III تُشغَّل بلا ستيم فتتوقف."""
    root = os.path.abspath(root)
    if root in _STEAMWORKS_FOUND:
        return True
    for _dp, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if not d.startswith("_arabizer_")]  # نسخنا الاحتياطية ليست من اللعبة
        if any(f.lower() in ("steam_api.dll", "steam_api64.dll") for f in fs) \
                or any(f.lower().endswith(".exe") and steam_wrapped(os.path.join(_dp, f)) for f in fs):
            _STEAMWORKS_FOUND.add(root)
            return True
    return False


def install_steamcmd(progress=None, step=print):
    """ينزّل SteamCMD للماك (حوالي 4 ميغابايت، مرة واحدة)، ثم يشغّله مرة ليحدّث نفسه."""
    step("⏳ تنزيل SteamCMD من Valve...")
    arc = download(STEAMCMD_URL, os.path.join(CACHE_DIR, "downloads", "steamcmd_osx.tar.gz"), progress)
    d = steamcmd_dir()
    safe_extract(arc, d)
    try:
        os.remove(arc)
    except OSError:
        pass
    sh = os.path.join(d, "steamcmd.sh")
    if not os.path.isfile(sh):
        raise RuntimeError("لم يكتمل تثبيت SteamCMD")
    for n in ("steamcmd.sh", "steamcmd"):
        try:
            os.chmod(os.path.join(d, n), 0o755)
        except OSError:
            pass
    _run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", d], 120)
    step("⏳ SteamCMD يحدّث نفسه (أول مرة فقط)...")
    _run([sh, "+quit"], 900)


_SCMD_SID = re.compile(r"\[U:1:(\d+)\]")
_SCMD_FAIL_MSG = (("Invalid Password", "اسم الحساب أو كلمة المرور غير صحيحة."),
                  ("InvalidPassword", "اسم الحساب أو كلمة المرور غير صحيحة."),
                  ("Auth Code", "رمز Steam Guard غير صحيح، أو انتهت مدته."),
                  ("Two-factor", "رمز Steam Guard غير صحيح، أو انتهت مدته."),
                  ("Rate Limit", "محاولات دخول كثيرة. انتظر نصف ساعة ثم حاول مرة أخرى."),
                  ("Logon Denied", "رفض Steam الدخول. تأكد من الحساب ثم حاول مرة أخرى."),
                  ("No Connection", "لا يوجد اتصال بخوادم Steam."))


def steamcmd_login_event(text):
    """ما يطلبه SteamCMD الآن من آخر ما كتبه: password / guard / email / mobile، أو ok (رقم الحساب) / fail (السبب)."""
    t = text or ""
    m = re.search(r"FAILED \(([^)]*)\)|Login Failure: ?(.*)", t)
    if m:
        why = m.group(1) or m.group(2) or ""
        return "fail", next((v for k, v in _SCMD_FAIL_MSG if k.lower() in why.lower()), "تعذر الدخول إلى Steam: %s" % why)
    if re.search(r"Logging in user .*\.\.\.OK|Waiting for user info\.\.\.OK|Logged in OK", t):
        m = _SCMD_SID.search(t)
        return "ok", str(76561197960265728 + int(m.group(1))) if m else ""
    tail = t.rstrip()
    if re.search(r"password:$", tail, re.I):
        return "password", None
    if re.search(r"(Steam Guard code|Two[- ]factor code)\s*:$", tail, re.I):
        return ("email", None) if re.search(r"check your email", t, re.I) else ("guard", None)
    if re.search(r"confirm the login in the Steam Mobile app", t, re.I):
        return "mobile", None
    return None, None


class SteamCmdLogin:
    """يقود دخول SteamCMD عبر طرفية (pty) كما لو كتب اللاعب فيه. on_event(kind, value) من خيط آخر:
    password / guard / email / mobile ← send()، ثم ok (رقم الحساب) أو fail (السبب) أو exit. ما يكتبه SteamCMD لا يُسجَّل،
    وما يُرسَل (كلمة المرور والرمز) لا يُحفظ في أي مكان."""

    def __init__(self, user, on_event):
        self.user, self.on_event = user, on_event
        self.fd = self.proc = None
        self.finished = False

    def start(self):
        import pty
        import subprocess
        sh = steamcmd_path()
        if not sh:
            raise RuntimeError("SteamCMD غير مثبّت")
        self.fd, slave = pty.openpty()
        self.proc = subprocess.Popen([sh, "+login", self.user, "+quit"], stdin=slave, stdout=slave, stderr=slave,
                                     close_fds=True, start_new_session=True)
        os.close(slave)
        threading.Thread(target=self._read, daemon=True).start()

    def send(self, text):
        try:
            os.write(self.fd, (text + "\n").encode("utf-8"))
        except (OSError, TypeError):
            pass

    def stop(self):
        try:
            if self.proc and self.proc.poll() is None:
                self.proc.terminate()
        except Exception:  # noqa
            pass

    def _emit(self, kind, val):
        if self.finished:
            return
        if kind in ("ok", "fail", "exit"):
            self.finished = True
        try:
            self.on_event(kind, val)
        except Exception:  # noqa
            pass

    def _read(self):
        buf, pos = "", 0
        while True:
            try:
                data = os.read(self.fd, 4096)
            except OSError:
                data = b""
            if not data:
                break
            buf += data.decode("utf-8", "replace")
            kind, val = steamcmd_login_event(buf[pos:])
            if kind:
                pos = len(buf)
                self._emit(kind, val)
                if kind in ("ok", "fail"):
                    self.stop()
        try:
            os.close(self.fd)
        except OSError:
            pass
        self._emit("exit", None)


def _scmd_popen(cmd, **kw):
    import subprocess
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, errors="replace", bufsize=1, **kw)


def steamcmd_logged_in(user, popen=None, timeout=90):
    """هل يحتفظ SteamCMD بدخول هذا الحساب؟ يُجرَّب بلا كلمة مرور (الإدخال مغلق فلا ينتظر شيئاً)."""
    sh = steamcmd_path()
    if not user or not sh:
        return False
    p = (popen or _scmd_popen)([sh, "+login", user, "+quit"])
    ok = False
    t0 = time.time()
    for line in p.stdout:
        if _SCMD_LOGIN_BAD.search(line):
            ok = False
            break
        if re.search(r"Logging in user .*\.\.\.OK|Waiting for user info\.\.\.OK", line):
            ok = True
        if time.time() - t0 > timeout:
            break
    try:
        p.terminate()
    except Exception:  # noqa
        pass
    return ok


def steamcmd_parse_licenses(text):
    """أرقام الألعاب من سطور «- Apps : 7, 760, (2 in total)» في ناتج licenses_print، بلا تكرار ومرتبة."""
    ids = set()
    for m in re.finditer(r"-\s*Apps\s*:\s*([\d,\s]*)\(\d+ in total\)", text or ""):
        ids.update(x.strip() for x in m.group(1).split(",") if x.strip().isdigit())
    return sorted(ids, key=int)


def steamcmd_licenses(user, popen=None, timeout=180):
    """الألعاب التي يملكها حساب SteamCMD المحفوظ (licenses_print). StoreError("LOGIN") إن انتهى الدخول."""
    sh = steamcmd_path()
    if not sh or not user:
        raise StoreError("LOGIN")
    p = (popen or _scmd_popen)([sh, "+login", user, "+licenses_print", "+quit"])
    buf, t0 = [], time.time()
    for line in p.stdout:
        if _SCMD_LOGIN_BAD.search(line):
            p.terminate()
            raise StoreError("LOGIN")
        buf.append(line)
        if time.time() - t0 > timeout:
            p.terminate()
            break
    p.wait()
    ids = steamcmd_parse_licenses("".join(buf))
    if not ids:  # صيغة لم نتوقعها: أول السطور التي فيها Apps أو License للتشخيص (أرقام فقط، بلا بيانات الدخول)
        _diag("licenses_print: %d سطر، لا ألعاب. عينة: %r" % (len(buf), [x.strip()[:80] for x in buf
                                                                if re.search(r"Apps|License", x)][:6]))
    return ids


def steamcmd_download(j, stop, progress=None, log=print, popen=None):
    """يحمّل نسخة ويندوز من لعبة ستيم إلى j["dest"]. يرفع DlStopped عند الإيقاف (SteamCMD يكمل لاحقاً من حيث
    توقف)، وStoreError برسالة للاعب، ورسالة StoreError("LOGIN") حين يحتاج الدخول من جديد."""
    sh, user = steamcmd_path(), steamcmd_user()
    if not sh or not user:
        raise StoreError("LOGIN")
    dest = j["dest"]
    os.makedirs(dest, exist_ok=True)
    cmd = [sh, "+@sSteamCmdForcePlatformType", "windows", "+force_install_dir", dest,
           "+login", user, "+app_update", str(j["id"]), "+quit"]
    p = (popen or _scmd_popen)(cmd)
    err = None
    ok = False
    last_t = 0.0
    try:
        for line in p.stdout:
            if stop():
                raise DlStopped()
            line = line.strip()
            m = _SCMD_PROGRESS.search(line)
            if m:
                a, b = int(m.group(2)), int(m.group(3))
                if progress and b:
                    progress(a, b)
                if time.time() - last_t > 5:
                    last_t = time.time()
                    log("SteamCMD: %s %d%%" % (m.group(1), a * 100 // max(b, 1)))
                continue
            if _SCMD_LOGIN_BAD.search(line):
                err = "LOGIN"
                break
            if line.startswith("Success!") and "fully installed" in line:
                ok = True
            elif line.startswith("ERROR!"):
                err = next((t for k, t in _SCMD_ERRORS if k.lower() in line.lower()),
                           "SteamCMD لم يكمل التنزيل: %s" % line[:160])
    except DlStopped:
        try:
            p.terminate()
            p.wait(timeout=10)
        except Exception:  # noqa
            try:
                p.kill()
            except Exception:  # noqa
                pass
        raise
    rc = p.wait()
    if err == "LOGIN":
        try:
            p.terminate()
        except Exception:  # noqa
            pass
        raise StoreError("LOGIN")
    if err or not ok:
        raise StoreError(err or "SteamCMD توقف قبل اكتمال التنزيل (الرمز %s). استأنف التنزيل." % rc)
    return dest
