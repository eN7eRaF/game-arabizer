# @arabizer-part indent=0
# ================= مقاطع يوتيوب داخل معرض صفحة اللعبة =================
# بعض الألعاب (itch.io و F95 وغيرها) مقاطعها على يوتيوب. نستخرج رابطَي الصورة والصوت المباشرين بأداة yt-dlp
# (نسخة zipapp تعمل ببايثون البرنامج نفسه، تُنزَّل مرة من إصداراتها الرسمية على GitHub وتتحدّث تلقائياً)،
# ثم يشغّلهما المعرض كمقاطع Steam: الحواف الذائبة وتلوّن الخلفية وكل شيء. إن تعذّر ذلك يُفتح المقطع في المتصفح.
YTDLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp"
YTDLP_MAX_AGE = 14 * 86400  # يوتيوب يتغير كثيراً: نسخة أقدم من أسبوعين تُحدَّث قبل الاستخدام
_YT_STREAMS = {}
_YT_REFRESHED = []


def ytdlp_path():
    return os.path.join(CACHE_DIR, "tools", "yt-dlp")


def _ytdlp_ok(p):
    try:
        return os.path.getsize(p) > 200000
    except OSError:
        return False


def ytdlp_fetch(force=False):
    """أداة yt-dlp جاهزة (تُنزَّل أو تُحدَّث عند الحاجة). يرجع مسارها أو None."""
    p = ytdlp_path()
    old = _ytdlp_ok(p)
    if old and not force and time.time() - os.path.getmtime(p) < YTDLP_MAX_AGE:
        return p
    tmp = p + ".new"
    try:
        download(YTDLP_URL, tmp, timeout=30, curl_timeout=300)
        if _ytdlp_ok(tmp):
            os.replace(tmp, p)
    except Exception as ex:  # noqa — بلا إنترنت: نكمل بالنسخة الموجودة إن وُجدت
        print("yt-dlp:", ex)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    if old and not force:
        try:
            os.utime(p)  # لا نعيد المحاولة مع كل مقطع إن تعذّر التحديث
        except OSError:
            pass
    return p if _ytdlp_ok(p) else None


def _deno_asset():
    import platform
    arm = platform.machine().lower() in ("arm64", "aarch64")
    if sys.platform == "darwin":
        return "deno-%s-apple-darwin.zip" % ("aarch64" if arm else "x86_64")
    if os.name == "nt":
        return "deno-x86_64-pc-windows-msvc.zip"
    return "deno-%s-unknown-linux-gnu.zip" % ("aarch64" if arm else "x86_64")


def deno_path():
    return os.path.join(CACHE_DIR, "tools", "deno.exe" if os.name == "nt" else "deno")


def deno_fetch():
    """Deno: محرك JavaScript يحتاجه yt-dlp لقراءة يوتيوب (نحو 45 ميغا، مرة واحدة) إن لم يوجد Node."""
    import shutil
    import zipfile
    p = deno_path()
    if os.path.isfile(p):
        return p
    z = p + ".zip"
    try:
        download("https://github.com/denoland/deno/releases/latest/download/" + _deno_asset(), z,
                 timeout=30, curl_timeout=900)
        with zipfile.ZipFile(z) as zf:
            nm = next(n for n in zf.namelist() if os.path.basename(n) in ("deno", "deno.exe"))
            with zf.open(nm) as src, open(p + ".part", "wb") as dst:
                shutil.copyfileobj(src, dst)
        os.chmod(p + ".part", 0o755)
        os.replace(p + ".part", p)
    except Exception as ex:  # noqa
        print("deno:", ex)
    finally:
        for f in (z, p + ".part"):
            if os.path.exists(f):
                try:
                    os.remove(f)
                except OSError:
                    pass
    return p if os.path.isfile(p) else None


def _yt_run(tool, vid, timeout, deno=None):
    import shutil
    import subprocess
    fmt = "bv*[vcodec^=avc1][height<=1080][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b"
    kw = {"creationflags": 0x08000000} if os.name == "nt" else {}  # بلا نافذة سطر أوامر على ويندوز
    js = ["--remote-components", "ejs:github"]  # مكوّنات JavaScript الرسمية لـ yt-dlp (من GitHub)
    deno = deno or (deno_path() if os.path.isfile(deno_path()) else shutil.which("deno"))
    if deno:
        js += ["--js-runtimes", "deno:" + deno]
    elif shutil.which("node"):
        js += ["--no-js-runtimes", "--js-runtimes", "node"]
    r = subprocess.run([sys.executable, tool, "--no-playlist", "--no-warnings", "-q", "-f", fmt, "-g"] + js +
                       ["https://www.youtube.com/watch?v=" + vid],
                       capture_output=True, text=True, timeout=timeout, **kw)
    urls = [x for x in (r.stdout or "").split() if x.startswith("http")]
    return urls if r.returncode == 0 else [], (r.stderr or "").strip()[-300:]


def yt_streams(url, timeout=45):
    """{"video": رابط مباشر، "audio": رابط الصوت أو None} لمقطع يوتيوب، أو None إن تعذّر."""
    import shutil
    vid = _yt_id(url)
    if not vid or sys.version_info < (3, 10):  # yt-dlp يحتاج بايثون 3.10 أو أحدث
        return None
    c = _YT_STREAMS.get(vid)
    if c and c["exp"] > time.time() + 600:
        return c
    tool = ytdlp_fetch()
    if not tool:
        return None
    try:
        urls, err = _yt_run(tool, vid, timeout)
        if not urls and not os.path.isfile(deno_path()) and not shutil.which("deno") \
                and ("JavaScript" in err or "js" in err.lower() or not shutil.which("node")):
            d = deno_fetch()  # بلا محرك JavaScript لا يقرأ yt-dlp مقاطع يوتيوب
            if d:
                urls, err = _yt_run(tool, vid, timeout, d)
        if not urls and not _YT_REFRESHED:  # يوتيوب غيّر شيئاً: نحدّث الأداة مرة في الجلسة ونعيد
            _YT_REFRESHED.append(1)
            tool = ytdlp_fetch(force=True) or tool
            urls, err = _yt_run(tool, vid, timeout)
    except Exception as ex:  # noqa
        urls, err = [], str(ex)
    if not urls:
        print("yt-dlp: %s" % err)
        return None
    m = re.search(r"[?&/]expire[=/](\d+)", urls[0])
    c = {"video": urls[0], "audio": urls[1] if len(urls) > 1 else None,
         "exp": int(m.group(1)) if m else time.time() + 3600}
    _YT_STREAMS[vid] = c
    return c
