# @arabizer-part indent=0
# ---------------- تشغيل ألعاب Ren'Py الخاصة بالويندوز أصلياً عبر Ren'Py SDK المطابق ----------------
def renpy_game_version(base):
    """يقرأ إصدار Ren'Py الذي بُنيت به اللعبة (مثل 8.3.7). يعيد None إن تعذر."""
    if not base:
        return None
    rd = os.path.join(base, "renpy")
    # 1) vc_version.py في الإصدارات الحديثة: version = '8.3.7.25031702'
    try:
        t = open(os.path.join(rd, "vc_version.py"), encoding="utf-8", errors="replace").read()
        m = re.search(r"""version\s*=\s*['"](\d+\.\d+\.\d+)""", t)
        if m:
            return m.group(1)
    except OSError:
        pass
    # 2) __init__.py: version_tuple = (7, 4, 8, vc_version)
    try:
        t = open(os.path.join(rd, "__init__.py"), encoding="utf-8", errors="replace").read()
        m = re.search(r"version_tuple\s*=\s*\w*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", t)
        if m:
            return ".".join(m.groups())
    except OSError:
        pass
    # 3) ملفات مترجمة فقط (.pyc/.pyo) أو سجلات تشغيل سابقة
    cands = []
    for n in ("vc_version.pyo", "vc_version.pyc", "__init__.pyo", "__init__.pyc"):
        cands.append(os.path.join(rd, n))
    try:
        pc = os.path.join(rd, "__pycache__")
        cands += [os.path.join(pc, n) for n in os.listdir(pc) if n.startswith("vc_version")]
    except OSError:
        pass
    for p in cands:
        try:
            m = re.search(rb"(\d+\.\d+\.\d+)\.\d{3,}", open(p, "rb").read())
            if m:
                return m.group(1).decode()
        except OSError:
            pass
    for n in ("log.txt", "traceback.txt", os.path.join("game", "arabizer_debug.txt")):
        try:
            m = re.search(r"Ren'Py (\d+\.\d+\.\d+)", open(os.path.join(base, n), encoding="utf-8", errors="replace").read(4000))
            if m:
                return m.group(1)
        except OSError:
            pass
    return None


def _renpy_sdk_home(ver):
    return os.path.join(CACHE_DIR, "renpy_sdk", ver)


def find_renpy_sdk(ver):
    """مسار renpy.sh داخل SDK المحمّل لهذا الإصدار، أو None."""
    if not ver:
        return None
    base = _renpy_sdk_home(ver)
    for p in (os.path.join(base, "renpy-%s-sdk" % ver, "renpy.sh"), os.path.join(base, "renpy.sh")):
        if os.path.isfile(p):
            return p
    try:
        for n in os.listdir(base):
            p = os.path.join(base, n, "renpy.sh")
            if os.path.isfile(p):
                return p
    except OSError:
        pass
    return None


def install_renpy_sdk(ver, progress=None, step=print):
    """يحمّل Ren'Py SDK الرسمي لهذا الإصدار (مرة واحدة لكل إصدار، 110 إلى 150 ميغابايت)."""
    import subprocess
    import shutil
    exts = ["zip", "tar.bz2"] if sys.platform == "darwin" else ["tar.bz2", "zip"]
    err = None
    for ext in exts:
        url = "https://www.renpy.org/dl/%s/renpy-%s-sdk.%s" % (ver, ver, ext)
        try:
            step("⏳ تحميل Ren'Py %s (مرة واحدة لكل الألعاب المبنية بهذا الإصدار)..." % ver)
            arc = download(url, os.path.join(CACHE_DIR, "downloads", os.path.basename(url)), progress)
            dest = _renpy_sdk_home(ver)
            tmp = dest + ".tmp"
            shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp, exist_ok=True)
            step("⏳ فك الضغط...")
            if ext == "zip":
                if sys.platform == "darwin":
                    r = subprocess.run(["/usr/bin/ditto", "-x", "-k", arc, tmp], capture_output=True, timeout=900)
                    if r.returncode != 0:
                        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
                else:
                    safe_extract(arc, tmp)
            else:
                safe_extract(arc, tmp)
            if sys.platform == "darwin":
                subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", tmp], capture_output=True, timeout=300)
            shutil.rmtree(dest, ignore_errors=True)
            os.replace(tmp, dest)
            try:
                os.remove(arc)  # الملف المضغوط كبير ولم نعد نحتاجه
            except OSError:
                pass
            sh = find_renpy_sdk(ver)
            if sh:
                for d, _dirs, files in os.walk(os.path.dirname(sh)):
                    if os.sep + "lib" + os.sep in d + os.sep or d == os.path.dirname(sh):
                        for f in files:
                            if f.endswith(".sh") or "." not in f:
                                try:
                                    p = os.path.join(d, f)
                                    os.chmod(p, os.stat(p).st_mode | 0o111)
                                except OSError:
                                    pass
                return sh
            err = "لم أجد renpy.sh بعد فك الضغط"
        except Exception as e:  # noqa
            err = str(e)
    raise RuntimeError("تعذر تحميل Ren'Py %s: %s" % (ver, err))


def renpy_native_plan(root):
    """إن كانت لعبة Ren'Py بلا نسخة لهذا النظام، يعيد (مجلد اللعبة الأساسي، الإصدار)."""
    if os.name == "nt":
        return None
    g = find_renpy_game_dir(root)
    if not g:
        return None
    base = os.path.dirname(g)
    if ".app" + os.sep in base + os.sep:
        return None  # نسخة ماك أصلية
    ver = renpy_game_version(base)
    return (base, ver) if ver else None


def rosetta_ok():
    import platform
    if sys.platform != "darwin" or platform.machine() != "arm64":
        return True
    return _run(["/usr/bin/arch", "-x86_64", "/usr/bin/true"], 20)[0] == 0


def install_rosetta(progress=None, step=print):
    step("⏳ تثبيت Rosetta 2 من Apple (سيطلب النظام كلمة المرور)...")
    _admin_sh("/usr/sbin/softwareupdate --install-rosetta --agree-to-license")
    if not rosetta_ok():
        raise RuntimeError("تعذر تثبيت Rosetta 2")
    return True


def run_renpy_sdk(base, sh):
    import subprocess
    logp = os.path.join(CACHE_DIR, "logs", "renpysdk_%s.log" % re.sub(r"\W+", "_", os.path.basename(base))[:60])
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    lf.write("$ bash %s %s\n" % (sh, base))
    lf.flush()
    p = subprocess.Popen(["bash", sh, base], cwd=os.path.dirname(sh), stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p


def bepinex_launch(sh, entry):
    """تشغيل لعبة Unity مع BepInEx على ماك/لينكس: إزالة حماية التوقيع، ووضع Intel على معالجات Apple
    (BepInEx 5 يعمل بثبات تحت Rosetta)، وحفظ مخرجات المشغّل في سجل يُرفق بالتقارير."""
    import subprocess
    root = os.path.dirname(sh)
    try:
        t = open(sh, encoding="utf-8").read()
    except OSError:
        t = ""
    if sys.platform == "darwin":
        m = re.search(r'(?m)^executable_name="([^"]*)"', t)
        app = os.path.join(root, m.group(1)) if m and m.group(1) else None
        if app and app.endswith(".app"):
            _mac_unharden(app, lambda x: None)
            exe = None
            try:
                import plistlib
                with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
                    exe = os.path.join(app, "Contents", "MacOS", plistlib.load(f).get("CFBundleExecutable", ""))
            except Exception:  # noqa
                pass
            want = "arm64,x86_64"
            import platform as _pf
            head = open(exe, "rb").read(4096) if exe and os.path.isfile(exe) else b""
            has_x64 = b"\x01\x00\x00\x07" in head[:200] or head[4:8] == b"\x07\x00\x00\x01"  # عام (fat) أو Intel فقط
            if has_x64 and _pf.machine() == "arm64" and rosetta_ok():
                want = "x86_64,arm64"
            t2 = re.sub(r'export ARCHPREFERENCE="[^"]*"', 'export ARCHPREFERENCE="%s"' % want, t)
            if t2 != t:
                try:
                    with open(sh, "w", encoding="utf-8") as f:
                        f.write(t2)
                except OSError:
                    pass
    logp = os.path.join(CACHE_DIR, "logs", "bepinex_%s.log" % re.sub(r"[^\w]+", "_", game_name(root))[:40])
    try:
        os.makedirs(os.path.dirname(logp), exist_ok=True)
        lf = open(logp, "w", encoding="utf-8", errors="replace")
        lf.write("# %s\n" % sh)
        lf.flush()
    except OSError:
        lf = None
    return subprocess.Popen(["bash", sh], cwd=root, stdout=lf or subprocess.DEVNULL, stderr=subprocess.STDOUT)


def mac_unquarantine_app(app):
    """لعبة نزّلها المستخدم من المتصفح: macOS يضع عليها «الحجر» فيشغّلها من مسار مؤقت للقراءة فقط
    (App Translocation)، فلا تجد ألعاب Ren'Py مجلد game وتُغلق فوراً دون أي سجل (Unveiling the Unknown).
    نزيل الحجر عن تطبيق اللعبة نفسه فقط قبل تشغيله."""
    if sys.platform != "darwin" or not str(app).endswith(".app") or not os.path.isdir(app):
        return False
    import subprocess
    try:
        if subprocess.run(["/usr/bin/xattr", "-p", "com.apple.quarantine", app], capture_output=True,
                          timeout=10).returncode != 0:
            return False
        subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", app], capture_output=True, timeout=120)
        return True
    except Exception:  # noqa
        return False


def launch_game(entry):
    """يشغّل اللعبة. يعيد (Popen أو None, رسالة خطأ أو None)."""
    import subprocess
    how = find_launch(entry)
    if not how:
        return None, "لم أجد ملف تشغيل لهذه اللعبة. اختر «تغيير ملف التشغيل» من قائمة ⋯ وحدده يدوياً."
    k, t = how["kind"], how["target"]
    try:
        if k == "gamehub":
            gamehub_launch(t)
            return None, None
        if k == "steam":
            url = "steam://rungameid/%s" % t
            if os.name == "nt":
                os.startfile(url)  # noqa
            elif sys.platform == "darwin":
                subprocess.Popen(["open", url])
            else:
                subprocess.Popen(["xdg-open", url])
            return None, None
        cwd = os.path.dirname(t)
        if k == "open":  # يُفتح بالمشغّل المرتبط بالملف (QSP Player / Quest Navigator / qSpider)
            if os.name == "nt":
                os.startfile(t)  # noqa
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", t])
            return None, None
        if k == "app":
            fix_exec_bits(os.path.join(t, "Contents"))  # ألعاب نُزّلت قبل 5.84.1 فقدت صلاحية التشغيل
            mac_unquarantine_app(t)
            return subprocess.Popen(["open", "-W", t]), None
        if k == "exe":
            return subprocess.Popen([t], cwd=cwd), None
        if k == "renpy_sdk":
            sh = find_renpy_sdk(how.get("ver"))
            if not sh:
                return None, "NEED_RENPY_SDK:" + how.get("ver", "")
            if _ver_tuple(how.get("ver", "8"))[0] < 8 and not rosetta_ok():
                return None, "NEED_ROSETTA"  # Ren'Py 7 على الماك مبني لمعالجات Intel
            return run_renpy_sdk(t, sh), None
        if k == "qnav":
            nw = find_nwjs()
            if not nw:
                return None, "NEED_NWJS"
            try:
                return run_qnav(t, how["qsp"], nw), None
            except Exception as e:  # noqa
                return None, "تعذر تجهيز مشغّل Quest Navigator: %s" % friendly_error(e)
        if k == "qspider":
            exe = find_qspider()
            if not exe:
                return None, "NEED_QSPIDER"
            return run_qspider(t, exe), None
        if k == "mkxpz":
            exe = find_mkxpz()
            if not exe:
                return None, "NEED_MKXPZ"
            v = how.get("ver") or 3
            if rgss_needs_rtp(t, v) and not find_rtp(v):
                return None, "NEED_RTP"
            return run_mkxpz(t, v, exe), None
        if k == "java":
            pk = packr_config(t)
            java = java_binary(pk[0] if pk else t)
            if not pk:
                return None, "تعذر قراءة إعداد تشغيل لعبة Java"
            if not java:
                return None, "NEED_JAVA"
            logp = os.path.join(CACHE_DIR, "logs", "java_%s.log" % re.sub(r"\W+", "_", os.path.basename(pk[0]))[:60])
            os.makedirs(os.path.dirname(logp), exist_ok=True)
            lf = open(logp, "w", encoding="utf-8", errors="replace")
            cmd = java_launch_cmd(pk[0], pk[1], java)
            lf.write("$ %s\n" % " ".join(cmd))
            lf.flush()
            p = subprocess.Popen(cmd, cwd=pk[0], stdout=lf, stderr=subprocess.STDOUT)
            p.arabizer_log = logp
            p.arabizer_native = True
            return p, None
        if k == "godot":
            exe = find_godot(how["ver"])
            if not exe:
                return None, "NEED_GODOT:" + how["ver"]
            return run_godot(t, exe), None
        if k == "love":
            exe = find_love(how["ver"])
            if not exe:
                return None, "NEED_LOVE:" + how["ver"]
            return run_love(t, exe), None
        if k == "electron":
            exe = find_electron(how["ver"])
            if not exe:
                return None, "NEED_ELECTRON:" + how["ver"]
            return run_electron(t, exe), None
        if k == "easyrpg":  # RPG Maker 2000/2003 بالعربية: EasyRPG Player مع ملفات الترجمة
            return subprocess.Popen([how["player"], "--project-path", t, "--language", RM2K_LANG_DIR], cwd=t), None
        if k == "nwjs":
            nw = find_nwjs()
            if not nw:
                return None, "NEED_NWJS"
            if how.get("nw_pack"):  # تطبيق NW.js مضغوط في أرشيف: نسخة مفكوكة في ~/.game_arabizer/nw_apps
                t = nw_unpacked(t)
            if how.get("html_app"):  # لعبة HTML بلا package.json: NW.js يشغّلها كتطبيق (يسمح بالوحدات وقراءة ملفات data)
                pj = os.path.join(t, "package.json")
                if not os.path.isfile(pj):
                    _write_text(pj, json.dumps({"name": "arabizer-" + re.sub(r"[^a-z0-9]+", "-", os.path.basename(t).lower())
                                                .strip("-")[:40], "main": "index.html",
                                                "window": {"width": 1280, "height": 720, "title": os.path.basename(t)}}))
                    try:
                        _record_installed(t, ["package.json"])
                    except Exception:  # noqa
                        pass
            return run_nwjs(t, nw), None
        if k == "win":
            c = load_cfg()
            pref = entry.get("runner") or c.get("win_runner", "")
            if pref == "auto":  # إعداد قديم
                pref = ""
            if pref == "builtin" and sys.platform == "darwin":
                if not builtin_ready():
                    return None, NEED_BUILTIN
                if entry.get("wine_alt") and not find_wine_alt():
                    return None, NEED_WINE_ALT
                if entry.get("steamcmd") and entry.get("appid") and uses_steamworks(entry.get("path") or cwd):
                    return None, NEED_STEAMWIN  # محمية بستيم: تُشغَّل من ستيم لويندوز داخل المشغّل المدمج
                try:  # مكتبات Microsoft تنقص اللعبة (أو أصوات MIDI لـ WOLF): تُثبَّت مرة في بيئتها قبل التشغيل
                    _w = builtin_wine_for(entry, builtin_ready()[0]) or builtin_ready()[0]
                    if builtin_package_needs(entry, _w, builtin_game_prefix(entry.get("path") or cwd)):
                        return None, NEED_WINE_PACKAGES
                except Exception as ex:  # noqa — الفحص لا يمنع التشغيل أبداً
                    print("wine packages:", ex)
                if game_dx_api(entry.get("path") or cwd, t) == "12":
                    return None, "هذه اللعبة تعمل بـ DirectX 12، والمشغّل المدمج يدعم حتى DirectX 11.\n" \
                                 "شغّلها عبر GameHub أو CrossOver (من «طريقة التشغيل» في صفحة اللعبة)."
            rk, tool = pick_runner(pref, entry.get("runner_app") or c.get("win_runner_app"),
                                   entry.get("proton") or c.get("win_proton"))
            if not rk:
                return None, NEED_RUNNER
            return run_windows_exe(t, rk, tool, entry.get("path")), None
        if k == "web":
            import webbrowser
            webbrowser.open(renpy_web_serve(t))
            return None, None
        if k in ("sh", "bin"):
            try:
                os.chmod(t, os.stat(t).st_mode | 0o111)
            except OSError:
                pass
            fix_exec_bits(entry.get("path") or cwd)  # المحرك الذي يشغّله السكربت (Ren'Py lib/…) أيضاً
            if k == "sh" and os.path.basename(t) == "run_bepinex.sh":
                return bepinex_launch(t, entry), None
            return subprocess.Popen(["bash", t] if k == "sh" else [t], cwd=cwd), None
    except OSError as e:
        if getattr(e, "errno", None) == 86 or "bad cpu" in str(e).lower():
            return None, "WINE_ROSETTA"
        return None, "تعذر تشغيل اللعبة: %s" % e
    except Exception as e:  # noqa
        return None, "تعذر تشغيل اللعبة: %s" % e
    return None, "طريقة تشغيل غير معروفة"


def fmt_playtime(sec):
    sec = int(sec or 0)
    if sec < 60:
        return ""
    if sec < 3600:
        return ar_n(sec // 60, "دقيقة", "دقيقتان", "دقائق", "دقيقة")
    return ar_n(int(round(sec / 3600.0)), "ساعة", "ساعتان", "ساعات", "ساعة")


# ---------------- Unity: قراءة/حفظ ترجمات XUnity من المحرر ----------------
def _xunity_files(root):
    tdir = os.path.join(root, "BepInEx", "Translation")
    if not os.path.isdir(tdir):
        return []
    return [p for p in _walk_files(tdir, {".txt"}) if os.sep + "Text" + os.sep in p or "/Text/" in p]


_LIVE_LOCK = threading.RLock()


def _live_memory():
    try:
        with _LIVE_LOCK, open(os.path.join(CACHE_DIR, "live_memory.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa
        return {}


def live_memory_add(new):
    """يضيف ترجمات إلى الذاكرة المشتركة live_memory.json دون أن يمحو ما فيها. الكتابة في ملف مؤقت ثم استبدال:
    توقف في منتصفها لا يُتلف الذاكرة."""
    if not new:
        return
    p = os.path.join(CACHE_DIR, "live_memory.json")
    with _LIVE_LOCK:
        d = _live_memory()
        if not d and os.path.isfile(p) and os.path.getsize(p) > 2:  # تالفة: نحتفظ بها جانباً بدل الكتابة فوقها
            os.replace(p, p + ".bad")
        d.update(new)
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        for i in range(12):
            try:
                os.replace(p + ".tmp", p)
                break
            except PermissionError:  # ويندوز: برنامج آخر يفتح الملف لحظة
                if i == 11:
                    raise
                time.sleep(0.05)


def unarabize(shown):
    """النص كما كُتب للعبة (حروف متصلة ومعكوسة) ← العربية العادية، أو None إن لم يرجع مطابقاً تماماً."""
    import unicodedata
    out = []
    for ln in shown.split("\n"):
        s = unicodedata.normalize("NFKC", _visual_line(ln)) if has_arabic(ln) else ln
        if arabize(s, "reshape_reverse", 0) != ln:
            return None
        out.append(s)
    return "\n".join(out)


def unity_prefill_recover(root, have):
    """ترجمات ملف الترجمة المسبقة التي ضاعت من الذاكرة: {الأصل: الترجمة}. نأخذ ما يرجع مطابقاً فقط."""
    out = {}
    try:
        txt, _ = _read_text(os.path.join(root, "BepInEx", "Translation", "ar", "Text", XUNITY_PREFILL))
    except OSError:
        return out
    for line in txt.splitlines():
        kv = KvHandler._split(line)
        if not kv:
            continue
        k = kv[0].replace("\\=", "=").replace("\\n", "\n")
        if k in have:
            continue
        v = unarabize(kv[1].replace("\\n", "\n"))
        if v and has_arabic(v):
            out[k] = v if "\n" in k else v.replace("\n", " ")  # أسطر أضافها طول السطر، لا الكاتب
    return out


def unity_load(info):
    keys, seen = [], set()
    for p in _xunity_files(info["root"]):
        txt, _ = _read_text(p)
        for line in txt.splitlines():
            kv = KvHandler._split(line)
            if kv:
                k = kv[0].replace("\\=", "=").replace("\\n", "\n")
                if looks_translatable(k) and k not in seen:
                    seen.add(k)
                    keys.append(k)
    idx = unity_assets_index(info["root"])  # نصوص داخل ملفات اللعبة نفسها (التعريب بدون BepInEx)
    for k in (idx or {}).get("texts", []):
        if k not in seen:
            seen.add(k)
            keys.append(k)
    live = _live_memory()
    mem = {k: live[k] for k in keys if live.get(k)}
    try:
        d = json.load(open(os.path.join(info["root"], BACKUP_DIR, "memory.json"), encoding="utf-8"))
        mem.update({k: v for k, v in d.get("memory", d).items() if v and k in seen})
    except Exception:  # noqa
        pass
    if len(mem) < len(keys):
        try:
            back = {k: v for k, v in unity_prefill_recover(info["root"], mem).items() if k in seen}
            mem.update(back)
            live_memory_add(back)  # تُسترجع مرة واحدة (نحو 5 ثوانٍ لـ 29 ألف نص)
        except Exception as ex:  # noqa
            print("unity_prefill_recover:", ex)
    return keys, mem


XUNITY_PREFILL = "_ArabizerPrefill.txt"


def unity_prefill_write(root, texts, mem, wrap=0, log=print):
    """الترجمة المباشرة (XUnity) تترجم النص أول مرة يظهر فقط. نكتب ترجمة نصوص ملفات اللعبة كلها مقدماً
    في ملف تقرؤه الإضافة، فتظهر القصة معرّبة من أول سطر بلا تعديل ملفات اللعبة."""
    tdir = os.path.join(root, "BepInEx", "Translation", "ar", "Text")
    lines, n = [], 0
    for k in texts:
        v = mem.get(k)
        if not v or not has_arabic(v) or k.lstrip().startswith("//") or "\\" in k or "\r" in k:
            continue
        key = k.replace("\n", "\\n").replace("=", "\\=")
        val = arabize(match_lines(k, v), "reshape_reverse", wrap).replace("\n", "\\n")
        lines.append(key + "=" + val)
        n += 1
    p = os.path.join(tdir, XUNITY_PREFILL)
    if not lines:
        if os.path.isfile(p):
            os.remove(p)
        return 0
    os.makedirs(tdir, exist_ok=True)
    _write_text(p, "// Game Arabizer: ترجمة مسبقة لنصوص ملفات اللعبة\n" + "\n".join(lines) + "\n")
    try:
        _record_installed(root, [os.path.relpath(p, root)])
    except Exception:  # noqa
        pass
    log("ترجمة مسبقة: %d نص جاهز قبل أن يظهر في اللعبة" % n)
    return n


def unity_save(info, mem, wrap=0, log=print):
    n = 0
    for p in _xunity_files(info["root"]):
        txt, bom = _read_text(p)
        lines = txt.splitlines()
        for i, line in enumerate(lines):
            kv = KvHandler._split(line)
            if not kv:
                continue
            k = kv[0].replace("\\=", "=").replace("\\n", "\n")
            if mem.get(k):
                lines[i] = kv[0] + "=" + arabize(match_lines(k, mem[k]), "reshape_reverse", wrap).replace("\n", "\\n")
                n += 1
        _write_text(p, "\n".join(lines) + "\n", bom)
    try:
        live_memory_add({k: v for k, v in mem.items() if v})
    except Exception as ex:  # noqa
        log("تعذر حفظ ذاكرة الترجمة: %s" % ex)
    if n:
        log("حُفظت %d ترجمة في ملفات XUnity (اضغط Alt+R داخل اللعبة لإعادة تحميلها)" % n)
    if any(mem.values()):  # نسخة في مجلد اللعبة نفسها: تبقى لها مهما حدث للذاكرة المشتركة
        _write_text(os.path.join(info["root"], BACKUP_DIR, "memory.json"),
                    json.dumps({"app": "GameArabizer", "version": VERSION,
                                "memory": {k: v for k, v in mem.items() if v}}, ensure_ascii=False, indent=1))
    if unity_assets_index(info["root"]):
        # الطبقة الأساسية: الترجمة مكتوبة داخل ملفات اللعبة نفسها
        n += unity_assets_apply(info["root"], mem, game_mode(info), wrap, log)
    return n


def _unity_tips(u, offline=False, live=True):
    if not live:
        msg = ("كُتبت الترجمة العربية داخل ملفات اللعبة نفسها، وأضيفت الحروف العربية إلى خطوطها.\n"
               "شغّل اللعبة بشكل عادي (من Steam أو من مكتبة البرنامج) — لا تحتاج هذا البرنامج مفتوحاً.\n\n"
               "ملاحظة: الترجمة أثناء اللعب (BepInEx) غير مدعومة لهذه النسخة من اللعبة، فقد تبقى بعض\n"
               "النصوص المبنية داخل كود اللعبة بالإنجليزي.")
        if u.get("platform") == "mac":
            msg += "\n\nأعيد توقيع تطبيق اللعبة محلياً بعد تعديله (ضروري ليقبل الماك تشغيله)."
        return msg + "\n\nللتراجع اضغط «استرجاع الأصل» (أو «تحقق من سلامة الملفات» في Steam)."
    how = "شغّل اللعبة بشكل عادي"
    if u["platform"] in ("mac", "linux"):
        how = "شغّل اللعبة عبر الملف run_bepinex.sh الموجود في مجلدها"
    msg = ("1) %s.\n2) اترك هذا البرنامج مفتوحاً أثناء اللعب.\n\n"
           "ستتحول النصوص إلى العربية تلقائياً عند ظهورها، مع خط عربي.\n"
           "النصوص المترجمة تُحفظ داخل اللعبة، فلن تحتاج البرنامج لها مرة أخرى." % how)
    if offline:
        msg += "\n\nوكُتبت أيضاً الترجمة الموجودة في ملفات اللعبة داخلها مباشرة، مع خط عربي مدمج في خطوطها."
    if u["il2cpp"]:
        msg += "\n\nأول تشغيل للعبة سيكون أبطأ من المعتاد (دقيقة أو أكثر) لأن الإضافة تجهّز نفسها."
    if sys.platform == "darwin" and u["platform"] == "win":
        msg += ("\n\nهذه نسخة ويندوز: عند ضغط «تشغيل» في المكتبة ستختار التطبيق الذي يشغّلها (GameHub أو CrossOver أو Wine...).\n"
                "مع CrossOver وWine يضبط البرنامج تشغيل إضافة التعريب تلقائياً. أما GameHub فإن لم يظهر التعريب فيه،\n"
                "فعّل في إعدادات اللعبة داخل GameHub خيار DLL override لـ winhttp (n,b) أو جرّب CrossOver/Wine.")
    if IS_LINUX and u["platform"] == "win":
        msg += ("\n\nلينكس / Steam Deck (Proton): البرنامج يضبط تحميل الإضافة داخل إعدادات Proton للعبة تلقائياً.\n"
                "إن كانت اللعبة لم تُشغَّل من قبل: شغّلها مرة من البرنامج (أو Steam) ثم مرة ثانية ليظهر التعريب.")
    return msg


LIVE_ENGINES = ("godot3", "godot4", "unreal")


def live_tips(info):
    """تعليمات الترجمة أثناء اللعب لـ Godot / Unreal."""
    msg = ("🪄 الترجمة الاحتياطية أثناء اللعب مفعّلة:\n"
           "شغّل اللعبة واترك هذا البرنامج مفتوحاً؛ كل نص يظهر بالإنجليزي يتحول للعربية خلال لحظات ويُحفظ،\n"
           "فيظهر عربياً مباشرة في المرات القادمة حتى والبرنامج مغلق. (تُطفأ من قائمة اللعبة في المكتبة)")
    if info.get("engine") == "unreal":
        msg += "\n\nUnreal: تعمل مع نسخة ويندوز من اللعبة عبر UE4SS."
        if IS_LINUX:
            msg += ("\nعلى Steam Deck / لينكس (Proton): البرنامج يضبط تحميل UE4SS داخل إعدادات Proton للعبة تلقائياً.\n"
                    "إن كانت اللعبة لم تُشغَّل من قبل: شغّلها مرة ثم مرة ثانية ليبدأ التعريب.")
        elif sys.platform == "darwin":
            msg += "\nعلى الماك: شغّلها من المكتبة عبر CrossOver أو Wine ويُضبط التشغيل تلقائياً."
    return msg


