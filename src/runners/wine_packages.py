# @arabizer-part indent=0
# ================= حزم ويندوز للمشغّل المدمج (كما يفعل winetricks وCrossOver) =================
# بعض الألعاب تحتاج مكتبات من Microsoft ليست في Wine (mfc140u، xactengine…)، وألعاب WOLF تعزف MIDI بمجموعة أصوات
# gm.dls التي لا يشحنها Wine فتبقى صامتة. نعرف الناقص من ملفات اللعبة نفسها (جدول الاستيراد في exe/dll) أو من سجل Wine،
# ونثبّته في بيئة Wine الخاصة باللعبة فقط. المصادر ملفات Microsoft الرسمية ببصماتها كما في winetricks، وتُفك بأدوات
# Wine نفسه (extrac32) فلا يحتاج الماك أي برنامج إضافي.

WINE_REDIST = {
    "jun2010": {"title": "DirectX (يونيو 2010)", "size": "95 ميغابايت", "file": "directx_Jun2010_redist.exe",
                "url": "https://download.microsoft.com/download/8/4/A/84A35BF1-DAFE-4AE8-82AF-AD2AE20B6B14/"
                       "directx_Jun2010_redist.exe",
                "sha256": "053f76dcbb28802e23341b6a787e3b0791c0fa5c8d4d011b1044172dbf89c73b"},
    "feb2010": {"title": "DirectX (فبراير 2010)", "size": "95 ميغابايت", "file": "directx_feb2010_redist.exe",
                "url": "https://web.archive.org/web/20100205000000id_/https://download.microsoft.com/download/E/E/1/"
                       "EE17FF74-6C45-4575-9CF4-7FC2597ACD18/directx_feb2010_redist.exe",
                "sha256": "f6d191e89a963d7cca34f169d30f49eab99c1ed3bb92da73ec43617caaa1e93f"},
    "apr2006": {"title": "DirectX (أبريل 2006)", "size": "55 ميغابايت", "file": "directx_apr2006_redist.exe",
                "url": "https://web.archive.org/web/20100920035904id_/https://download.microsoft.com/download/3/9/7/"
                       "3972f80c-5711-4e14-9483-959d48a2d03b/directx_apr2006_redist.exe",
                "sha256": "dd8c3d401efe4561b67bd88475201b2f62f43cd23e4acc947bb34a659fa74952"},
    "vcrun2022": {"title": "Visual C++ 2015–2022", "size": "40 ميغابايت", "file": "vc_redist",
                  "url": "https://aka.ms/vs/17/release/vc_redist.%s.exe", "sha256": ""},
}

# الحزمة: مصدرها، والملفات داخل أرشيفاته (cab) ثم المكتبات منها، والمكتبات التي تدل عليها في جدول الاستيراد
WINE_PACKAGES = {
    "d3dx9": {"title": "DirectX 9 (d3dx9)", "src": "jun2010", "cab": "*d3dx9*", "dll": "d3dx9_*.dll",
              "re": r"d3dx9_\d+"},
    "d3dx10": {"title": "DirectX 10 (d3dx10)", "src": "jun2010", "cab": "*d3dx10*", "dll": "d3dx10*.dll",
               "re": r"d3dx10(_\d+)?"},
    "d3dx11": {"title": "DirectX 11 (d3dx11)", "src": "jun2010", "cab": "*d3dx11*", "dll": "d3dx11*.dll",
               "re": r"d3dx11_\d+"},
    "d3dcompiler_43": {"title": "DirectX (d3dcompiler_43)", "src": "jun2010", "cab": "*d3dcompiler_43*",
                       "dll": "d3dcompiler_43.dll", "re": r"d3dcompiler_43"},
    "xinput": {"title": "يد التحكم (XInput)", "src": "jun2010", "cab": "*_xinput_*", "dll": "xinput*.dll",
               "re": r"xinput(1_[1-3]|9_1_0)"},
    "xact": {"title": "الصوت (XAudio / XACT)", "src": "jun2010", "cab": "*_x[a3][cud]*_*", "dll": "x[a3]*.dll",
             "re": r"xaudio2_[0-7]|x3daudio1_\d|xactengine[23]_\d+|xapofx1_\d", "x86_only": True},
    "directmusic": {"title": "DirectMusic", "src": "feb2010", "cab": "dxnt.cab",
                    "dll": "dm*.dll|dswave.dll", "re": r"dm(usic|ime|band|compos|loader|script|style|synth|usic32)|dswave",
                    "x86_only": True, "regsvr": True},
    "gmdls": {"title": "أصوات MIDI (General MIDI)", "src": "apr2006", "cab": "directx.cab", "dll": "gm16.dls",
              "re": r"(?!)"},
    "vcrun2022": {"title": "Visual C++ 2015–2022", "src": "vcrun2022",
                  "re": r"msvcp140(_\d|_atomic_wait|_codecvt_ids)?|vcruntime140(_1)?|concrt140|vcomp140|mfc140u?|"
                        r"vcamp140|vccorlib140"},
}
_WINE_PKG_OVERRIDES = {
    "d3dx9": "native", "d3dx10": "native", "d3dx11": "native", "d3dcompiler_43": "native", "xinput": "native,builtin",
    "xact": "native,builtin", "directmusic": "native", "vcrun2022": "native,builtin"}


def pe_imports(path):
    """(المعمارية x86/x64، أسماء المكتبات التي يستوردها الملف بأحرف صغيرة). يرفع ValueError إن لم يكن PE."""
    import mmap
    with open(path, "rb") as f:
        if os.fstat(f.fileno()).st_size < 64:
            raise ValueError("ليس ملف PE")
        b = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)  # يُقرأ الجزء المطلوب فقط (UnityPlayer.dll ‏26 ميغابايت)
        try:
            return _pe_imports(b)
        finally:
            b.close()


def _pe_imports(b):
    if b[:2] != b"MZ":
        raise ValueError("ليس ملف PE")
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    if b[pe:pe + 4] != b"PE\0\0":
        raise ValueError("ليس ملف PE")
    nsec, osz = struct.unpack_from("<H", b, pe + 6)[0], struct.unpack_from("<H", b, pe + 20)[0]
    magic = struct.unpack_from("<H", b, pe + 24)[0]
    dd = pe + 24 + (112 if magic == 0x20B else 96)
    rva = struct.unpack_from("<I", b, dd + 8)[0]
    secs = [struct.unpack_from("<8sIIII", b, pe + 24 + osz + 40 * i) for i in range(nsec)]

    def off(r):
        for _n, vs, va, rs, ro in secs:
            if va <= r < va + max(vs, rs):
                return r - va + ro
        return None
    out, o = [], off(rva) if rva else None
    while o is not None and o + 20 <= len(b):
        nm = struct.unpack_from("<I", b, o + 12)[0]
        if not nm:
            break
        q = off(nm)
        if q is None:
            break
        out.append(b[q:b.find(b"\0", q)].decode("ascii", "replace").lower())
        o += 20
    return ("x64" if magic == 0x20B else "x86"), out


def _pkg_for_dll(dll):
    n = dll.lower()
    n = n[:-4] if n.endswith(".dll") else n
    return next((k for k, pk in WINE_PACKAGES.items() if re.fullmatch(pk["re"], n)), None)


def wine_builtin_dlls(wine):
    """أسماء المكتبات التي يوفّرها Wine نفسه (lib/wine/*-windows)."""
    if not wine:
        return set()
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(wine))), "lib", "wine")
    out = set()
    for sub in ("x86_64-windows", "i386-windows"):
        try:
            out.update(n.lower() for n in os.listdir(os.path.join(base, sub)))
        except OSError:
            pass
    return out


# مجموعة أصوات General MIDI المرفقة مع macOS (صيغة DLS، ما يقرؤه DirectMusic في Wine باسم gm.dls)
MAC_GM_DLS = "/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls"


def wine_gm_dls_seed(prefix):
    """يضع أصوات MIDI من النظام في بيئة Wine (drivers/gm.dls للمعماريتين) بلا تنزيل. True إن وُضعت.
    بلاها DirectMusic بلا أصوات: موسيقى WOLF صامتة، و Blazing Aries تعلق على شاشة سوداء."""
    import shutil
    win = os.path.join(prefix, "drive_c", "windows")
    if not os.path.isfile(MAC_GM_DLS) or not os.path.isdir(os.path.join(win, "system32")):
        return False
    try:
        for a in ("system32", "syswow64"):
            if os.path.isdir(os.path.join(win, a)):
                os.makedirs(os.path.join(win, a, "drivers"), exist_ok=True)
                shutil.copyfile(MAC_GM_DLS, os.path.join(win, a, "drivers", "gm.dls"))
    except OSError:
        return False
    return True


def wine_packages_installed(prefix):
    try:
        with open(os.path.join(prefix, "arabizer_packages.json"), encoding="utf-8") as f:
            return set(json.load(f))
    except (OSError, ValueError):
        return set()


def wine_mark_package(prefix, name):
    os.makedirs(prefix, exist_ok=True)
    s = wine_packages_installed(prefix) | {name}
    with open(os.path.join(prefix, "arabizer_packages.json"), "w", encoding="utf-8") as f:
        json.dump(sorted(s), f)


def wine_package_needs(root, wine=None, prefix=None, builtins=None, engine=None):
    """الحزم التي تنقص اللعبة: مكتبة يستوردها exe/dll فيها، ليست بجانبها ولا في Wine، ولها حزمة نعرفها.
    وأصوات MIDI لألعاب WOLF أو التي فيها ملفات ‎.mid‎."""
    builtins = wine_builtin_dlls(wine) if builtins is None else builtins
    local, pes, mids = set(), [], False
    for dp, ds, fs in os.walk(root):
        depth = dp[len(root):].count(os.sep)
        if depth >= 3:
            ds[:] = []
        for f in fs:
            fl = f.lower()
            if fl.endswith(".dll"):
                local.add(fl)
            if fl.endswith((".exe", ".dll")) and depth <= 2 and len(pes) < 80:
                pes.append(os.path.join(dp, f))
            elif fl.endswith((".mid", ".midi")):
                mids = True
    need = set()
    for f in pes:
        try:
            if os.path.getsize(f) > 300 * 1024 * 1024:
                continue
            _arch, imps = pe_imports(f)
        except (OSError, ValueError, struct.error):
            continue
        for d in imps:
            if d in local or d in builtins:
                continue
            k = _pkg_for_dll(d)
            if k:
                need.add(k)
    if engine == "wolf" or mids:
        need.add("gmdls")
    need -= wine_packages_installed(prefix) if prefix else set()
    return sorted(need)


_WINE_MISSING = re.compile(r"err:module:import_dll Library ([\w.-]+?) \(which is needed by", re.I)


def wine_log_package_needs(text):
    """الحزم التي يقول سجل Wine إن مكتباتها ناقصة («Library X.dll … not found»)."""
    return sorted({k for d in _WINE_MISSING.findall(text or "") for k in [_pkg_for_dll(d)] if k})


def game_redist(root):
    """ملفات Microsoft المرفقة مع اللعبة (ألعاب ستيم: _CommonRedist): مجلد أرشيفات DirectX (cab)، ومثبّتات Visual C++
    2015–2022. تُستعمل بدل التحميل، في بيئة اللعبة نفسها فقط (لا تدخل المخزن المشترك بين الألعاب)."""
    out = {"dx": None, "vc": {}}
    if not root or not os.path.isdir(root):
        return out
    for dp, ds, fs in os.walk(root):
        if dp[len(root):].count(os.sep) >= 4:
            ds[:] = []
        low = [f.lower() for f in fs]
        if not out["dx"] and any(re.match(r"^[a-z]{3}20\d\d_.+\.cab$", f) for f in low):
            out["dx"] = dp
        for f, fl in zip(fs, low):
            m = re.match(r"^vc_?redist[._-]?(x86|x64)\.exe$", fl)
            if not m:
                continue
            modern = fl.startswith("vc_redist") or re.search(r"201[579]|2022|14\.\d", dp)
            if modern and m.group(1) not in out["vc"]:
                out["vc"][m.group(1)] = os.path.join(dp, f)
    return out


def _winpath(p):
    return "Z:" + os.path.abspath(p).replace("/", "\\")


def _sha256_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def _redist_urls(url):
    """المصدر ثم نسخة أرشيف الإنترنت الخام (id_): بلاها قد يعطي الأرشيف نسخة غير البايتات الأصلية."""
    out = [url]
    m = re.match(r"(https://web\.archive\.org/web/\d+)(?:id_)?(/.+)$", url)
    if m:
        raw = m.group(1) + "id_" + m.group(2)
        out = [raw]  # بلا id_ أعطى الأرشيف ملفاً لا يطابق (جُرّب على الماك): الخام وحده
    return out


def _redist_log(src, url, path, why):
    try:
        size = os.path.getsize(path) if os.path.isfile(path) else -1
        head = open(path, "rb").read(64) if size > 0 else b""
        with open(os.path.join(CACHE_DIR, "logs", "wine_redist.log"), "a", encoding="utf-8") as f:
            f.write("%s %s %s size=%d head=%r %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), src, why, size, head[:64], url))
    except Exception:  # noqa
        pass


def _redist_failed(src, msg=None, hours=24):
    """فشل ملف Microsoft من كل مصادره: يُذكر يوماً فلا يُعاد تحميله لكل لعبة."""
    p = os.path.join(CACHE_DIR, "downloads", "wine-redist", "failed.json")
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:  # noqa
        d = {}
    if msg is None:
        x = d.get(src) or {}
        return x.get("msg") if time.time() - float(x.get("t") or 0) < hours * 3600 else None
    d[src] = {"t": time.time(), "msg": msg}
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass
    return msg


def _wine_redist_file(src, progress=None, step=print, arch="x86"):
    """يحمّل ملف Microsoft مرة واحدة (مخزّن) ويتحقق من بصمته."""
    r = WINE_REDIST[src]
    if src == "vcrun2022":
        url, name = r["url"] % arch, "vc_redist.%s.exe" % arch
    else:
        url, name = r["url"], r["file"]
    dest = os.path.join(CACHE_DIR, "downloads", "wine-redist", name)
    if r["sha256"]:
        if os.path.isfile(dest) and _sha256_file(dest) == r["sha256"]:
            return dest
        fail = _redist_failed(src)
        if fail:  # فشل قريباً من كل المصادر: لا نعيد تحميل 55 ميغابايت مع كل لعبة
            raise RuntimeError(fail)
        for u in _redist_urls(url):
            step("⏳ تنزيل %s من Microsoft (%s، مرة واحدة)..." % (r["title"], r["size"]))
            try:
                if os.path.isfile(dest):
                    os.remove(dest)
                download(u, dest, progress)
            except Exception as ex:  # noqa
                _redist_log(src, u, dest, "download: %s" % ex)
                continue
            got = _sha256_file(dest)
            if got == r["sha256"]:
                return dest
            _redist_log(src, u, dest, "sha %s" % got)  # دليل للتقرير: الحجم وأول البايتات
            try:
                os.replace(dest, dest + ".bad")
            except OSError:
                pass
        msg = "ملف %s المنزّل لا يطابق نسخة Microsoft الرسمية؛ لم يُستخدم" % r["title"]
        _redist_failed(src, msg)
        raise RuntimeError(msg)
    if not os.path.isfile(dest):
        step("⏳ تنزيل %s من Microsoft (%s، مرة واحدة)..." % (r["title"], r["size"]))
        download(url, dest, progress)
    with open(dest, "rb") as f:
        if f.read(2) != b"MZ" or os.path.getsize(dest) < 5 * 1024 * 1024:
            os.remove(dest)
            raise RuntimeError("ملف %s المنزّل غير صالح" % r["title"])
    return dest


def _wine_env_for(prefix):
    if os.path.abspath(prefix) == os.path.abspath(steamwin_prefix()):  # بيئة ستيم: Wine الخاص بها ومكتباته
        return wine_no_debugger(steamwin_env())
    env = os.environ.copy()
    env["WINEPREFIX"] = prefix
    env["WINEDEBUG"] = "-all"
    return wine_no_debugger(env)


def _wine_redist_dir(wine, prefix, src, progress, step):
    """يفك ملف DirectX (مُستخرِج ذاتي) مرة واحدة إلى مجلد مشترك."""
    d = os.path.join(CACHE_DIR, "wine-redist", src)
    if os.path.isdir(d) and any(n.lower().endswith(".cab") for n in os.listdir(d)):
        return d
    exe = _wine_redist_file(src, progress, step)
    os.makedirs(d, exist_ok=True)
    step("⏳ فك %s..." % WINE_REDIST[src]["title"])
    _run([wine, exe, "/Q", "/T:" + _winpath(d)], 900, _wine_env_for(prefix))
    if not any(n.lower().endswith(".cab") for n in os.listdir(d)):
        raise RuntimeError("تعذر فك %s" % WINE_REDIST[src]["title"])
    return d


def _wine_extract_cab(wine, prefix, cab, out):
    import shutil
    shutil.rmtree(out, True)
    os.makedirs(out, exist_ok=True)
    _run([wine, "extrac32", "/e", "/l", _winpath(out), _winpath(cab)], 300, _wine_env_for(prefix))
    return [os.path.join(out, n) for n in os.listdir(out)]


def _wine_install_package(wine, prefix, name, progress=None, step=print, root=None):
    import fnmatch
    import shutil
    pk = WINE_PACKAGES[name]
    if name == "gmdls" and wine_gm_dls_seed(prefix):  # من النظام نفسه: لا تنزيل ولا أرشيف
        return
    env = _wine_env_for(prefix)
    win = os.path.join(prefix, "drive_c", "windows")
    wow = os.path.isdir(os.path.join(win, "syswow64"))
    dirs = {"x86": os.path.join(win, "syswow64" if wow else "system32"), "x64": os.path.join(win, "system32")}
    local = game_redist(root)
    if pk["src"] == "vcrun2022":
        for arch in (("x86", "x64") if wow else ("x86",)):
            exe = local["vc"].get(arch)
            if exe:
                step("⏳ Visual C++ (%s) من ملفات اللعبة نفسها..." % arch)
            else:
                exe = _wine_redist_file("vcrun2022", progress, step, arch)
            step("⏳ تثبيت Visual C++ (%s)..." % arch)
            _run([wine, exe, "/quiet", "/norestart"], 1200, env)
    else:
        tmp = os.path.join(CACHE_DIR, "wine-redist", "_tmp")
        rd = local["dx"] if local["dx"] and pk["src"] == "jun2010" else None
        cabs = [n for n in sorted(os.listdir(rd)) if fnmatch.fnmatch(n.lower(), pk["cab"].lower())] if rd else []
        if cabs:
            step("⏳ %s من ملفات اللعبة نفسها..." % pk["title"])
        else:  # اللعبة بلا هذه الملفات: من Microsoft (مرة واحدة، مخزّنة)
            rd = _wine_redist_dir(wine, prefix, pk["src"], progress, step)
            cabs = [n for n in sorted(os.listdir(rd)) if fnmatch.fnmatch(n.lower(), pk["cab"].lower())]
        if not cabs:
            raise RuntimeError("لم أجد %s في %s" % (pk["title"], WINE_REDIST[pk["src"]]["title"]))
        got = 0
        for c in cabs:
            low = c.lower()
            arch = "x64" if "x64" in low or "amd64" in low else "x86"
            if arch == "x64" and (pk.get("x86_only") or not wow):
                continue
            files = _wine_extract_cab(wine, prefix, os.path.join(rd, c), tmp)
            if name == "gmdls":  # DirectX.cab ← gm16.dls ← drivers/gm.dls (للمعماريتين)
                src = next((f for f in files if os.path.basename(f).lower() == "gm16.dls"), None)
                if src:
                    for a in set(dirs.values()):
                        os.makedirs(os.path.join(a, "drivers"), exist_ok=True)
                        shutil.copyfile(src, os.path.join(a, "drivers", "gm.dls"))
                    got += 1
                continue
            for f in files:
                if any(fnmatch.fnmatch(os.path.basename(f).lower(), pat) for pat in pk["dll"].split("|")):
                    shutil.copyfile(f, os.path.join(dirs[arch], os.path.basename(f).lower()))
                    got += 1
        if not got:
            raise RuntimeError("لم يُستخرج شيء من %s" % pk["title"])
        if pk.get("regsvr"):
            rs = os.path.join(dirs["x86"], "regsvr32.exe")
            for n in sorted(os.listdir(dirs["x86"])):
                if any(fnmatch.fnmatch(n, pat) for pat in pk["dll"].split("|")):
                    _run([wine, _winpath(rs) if os.path.isfile(rs) else "regsvr32", "/s", n], 120, env)
    ov = _WINE_PKG_OVERRIDES.get(name)
    if ov:
        dlls = set()
        for a in set(dirs.values()):
            try:
                dlls.update(n[:-4] for n in os.listdir(a) if n.lower().endswith(".dll")
                            and re.fullmatch(pk["re"], n[:-4].lower()))
            except OSError:
                pass
        for d in sorted(dlls):
            _run([wine, "reg", "add", r"HKCU\Software\Wine\DllOverrides", "/v", d, "/d", ov, "/f"], 60, env)


def wine_install_packages(wine, prefix, names, progress=None, step=print, root=None):
    """يثبّت الحزم في بيئة Wine الخاصة باللعبة (يجهّزها أولاً إن لم توجد). يعيد الحزم التي ثُبّتت."""
    env = _wine_env_for(prefix)
    try:
        if os.path.abspath(prefix) != os.path.abspath(wine_base_dir() + ".tmp"):
            wine_seed_prefix(prefix, wine)
    except SaveError:
        raise
    except Exception as ex:  # noqa
        print("wine base seed:", ex)
    if not os.path.isfile(os.path.join(prefix, "system.reg")):
        step("⏳ تجهيز بيئة Wine للعبة...")
        os.makedirs(prefix, exist_ok=True)
        _run([wine, "wineboot", "-i"], 900, env)
    done = []
    for n in names:
        if n in wine_packages_installed(prefix) or n not in WINE_PACKAGES:
            continue
        step("⏳ تثبيت %s..." % WINE_PACKAGES[n]["title"])
        _wine_install_package(wine, prefix, n, progress, step, root)
        wine_mark_package(prefix, n)
        done.append(n)
    _run([os.path.join(os.path.dirname(wine), "wineserver"), "-w"], 300, env)
    return done


NEED_WINE_PACKAGES = "NEED_WINE_PACKAGES"
WINE_PKGS_SCAN = 1  # يُرفع حين تتغير قواعد الاكتشاف فتُفحص الألعاب من جديد


def builtin_package_needs(entry, wine, prefix):
    """الحزم الناقصة للعبة في المشغّل المدمج. فحص ملفاتها مرة واحدة ويُحفظ في المكتبة؛ ما فشل تثبيته لا يُطلب ثانية."""
    root = (entry or {}).get("path")
    if not root or not os.path.isdir(root):
        return []
    try:  # لعبة جديدة: تبدأ من البيئة الأساسية، فما فيها لا يُطلب
        if os.path.abspath(prefix) != os.path.abspath(steamwin_prefix()) and wine_base_ready(wine) and wine_seed_prefix(prefix, wine):
            lib_set(root, wine_base=WINE_BASE_VER)
    except Exception as ex:  # noqa — بلاها تُجهَّز البيئة كالعادة
        print("wine base seed:", ex)
    if entry.get("wine_pkgs_scan") != WINE_PKGS_SCAN:
        needs = wine_package_needs(root, wine, engine=entry.get("engine"))
        lib_set(root, wine_pkgs_scan=WINE_PKGS_SCAN, wine_pkgs=needs)
    else:
        needs = entry.get("wine_pkgs") or []
    have, skip = wine_packages_installed(prefix), set(entry.get("wine_pkgs_skip") or [])
    if "gmdls" in needs and "gmdls" not in have and wine_gm_dls_seed(prefix):
        wine_mark_package(prefix, "gmdls")  # نسخ ملف من النظام: بلا حوار، وحتى إن تُخطّيت الحزمة حين فشل تنزيلها
        have.add("gmdls")
    return [n for n in needs if n not in have and n not in skip]


def steamwin_install_for(root, wine, names, progress=None, step=print):
    """حزم لعبة ستيم في بيئة ستيم. ما فشل لا يُطلب ثانية لهذه اللعبة، فلا تُحجب في كل تشغيل."""
    try:
        return wine_install_packages(wine, steamwin_prefix(), names, progress, step, root)
    except Exception:
        e = lib_get(root) or {}
        lib_set(root, wine_pkgs_skip=sorted(set(e.get("wine_pkgs_skip") or []) | set(names)))
        raise


def builtin_install_for(root, names, progress=None, step=print):
    """تثبيت حزم لعبة في بيئتها (من الواجهة). إن فشل التثبيت لا تُطلب الحزم ثانية قبل التشغيل، فلا تُحجب اللعبة."""
    ready = builtin_ready()
    if not ready:
        raise RuntimeError("المشغّل المدمج غير مجهّز")
    wine = builtin_wine_for(lib_get(root), ready[0]) or ready[0]
    try:
        return wine_install_packages(wine, builtin_game_prefix(root), names, progress, step, root)
    except Exception:
        e = lib_get(root) or {}
        lib_set(root, wine_pkgs_skip=sorted(set(e.get("wine_pkgs_skip") or []) | set(names)))
        raise
