# @arabizer-part indent=0
# ---------------- «نسخة جديدة متوفرة»: F95zone و itch.io ----------------
_VER_RX = re.compile(r"(?i)(?:\b(?:ver(?:sion)?\.?|v)\s*)?(\d+(?:\.\d+)+[a-z]?)\b")


def _gver_tuple(v):
    m = re.match(r"(\d+(?:\.\d+)*)([a-z]?)", re.sub(r"^[^\d]*", "", (v or "").strip().lower()))
    if not m:
        return None
    return tuple(int(x) for x in m.group(1).split(".")) + ((ord(m.group(2)) - 96,) if m.group(2) else ())


def _ver_newer(a, b):
    """هل النسخة a أحدث من b؟ (نقارن فقط صيغاً متشابهة: 0.71 مقابل 0.70، لا Ver.70 مقابل 0.71)."""
    ta, tb = _gver_tuple(a), _gver_tuple(b)
    if not ta or not tb:
        return False
    if (len(ta) == 1) != (len(tb) == 1):
        return False
    n = max(len(ta), len(tb))
    return ta + (0,) * (n - len(ta)) > tb + (0,) * (n - len(tb))


def installed_version(entry):
    """رقم النسخة المثبتة: يدوي ← من اسم المجلد ومجلداته الأعلى ← من اسم اللعبة."""
    if entry.get("inst_ver"):
        return entry["inst_ver"]
    p = os.path.abspath(entry.get("path") or "")
    parts = [x for x in p.split(os.sep)[-3:] if x] + [entry.get("name") or ""]
    for part in reversed(parts):
        if part == BACKUP_DIR:
            continue
        m = re.search(r"(?i)\b(?:ver(?:sion)?\.?|v)\s*(\d+(?:\.\d+)+[a-z]?)\b", part.replace("_", " "))
        if not m:
            m = re.search(r"(?<![\d.])(\d+\.\d+(?:\.\d+)*[a-z]?)(?![\d.])", part.replace("_", " "))
        if m:
            return m.group(1)
    return None


def latest_version(entry):
    """آخر نسخة منشورة في صفحة اللعبة (F95zone: عنوان الموضوع، itch.io: أسماء ملفات التحميل)."""
    url = (entry.get("page_url") or "").strip()
    if not url:
        return None
    if "f95zone.to" in url:
        html_ = _http_page(url, timeout=25).decode("utf-8", "replace")
        t = re.search(r"(?is)<title>(.*?)</title>", html_)
        t = t.group(1) if t else ""
        m = re.search(r"\[\s*v?\s*(\d+(?:\.\d+)*[a-z]?)[^\]]*\]", t, re.I) or \
            re.search(r"(?i)<b>\s*Version\s*</b>\s*:\s*v?(\d+(?:\.\d+)*[a-z]?)", html_)
        return m.group(1) if m else None
    if ".itch.io/" in url:
        html_ = _http_text(url.split("#")[0], timeout=25)
        names = re.findall(r'class="name"[^>]*title="([^"]+)"', html_) + re.findall(r'class="upload_name".*?<strong[^>]*>([^<]+)<', html_, re.S)
        best = None
        for n in names:
            for v in _VER_RX.findall(n.replace("_", " ")):
                if best is None or _ver_newer(v, best):
                    best = v
        return best
    return None


def game_newer_version(entry):
    """يعيد رقم النسخة الأحدث إن وُجدت، وإلا None."""
    cur = installed_version(entry)
    if not cur:
        return None
    try:
        lat = latest_version(entry)
    except Exception:  # noqa
        return None
    return lat if lat and _ver_newer(lat, cur) else None


# ---------------- اكتشاف الألعاب المثبتة (Steam / itch.io / GOG / Epic / Heroic / مجلدات الألعاب) ----------------
def _vdf_values(text, key):
    return re.findall(r'"%s"\s+"([^"]*)"' % re.escape(key), text, re.I)


def gamehub_libs():
    """مكتبات GameHub: يثبّت ألعاب Steam بنفس ترتيب Steam داخل ~/GameHub (وفي مكتبات إضافية يختارها المستخدم)."""
    h = os.path.join(os.path.expanduser("~"), "GameHub")
    libs = []
    for lib in (h, os.path.join(h, "SteamLibrary")):
        if os.path.isdir(os.path.join(lib, "steamapps")):
            libs.append(lib)
        for vf in ("libraryfolder.vdf", "libraryfolders.vdf"):
            try:
                libs += [p.replace("\\\\", "\\") for p in
                         _vdf_values(open(os.path.join(lib, vf), encoding="utf-8", errors="replace").read(), "path")]
            except OSError:
                pass
    return libs


GAMEHUB_BUNDLE = "com.gamemac.www"


def gamehub_app():
    for p in ("/Applications/GameHub.app", os.path.expanduser("~/Applications/GameHub.app")):
        if os.path.isdir(p):
            return p
    return _find_app(["GameHub"]) if sys.platform == "darwin" else None


def gamehub_appid(root, entry=None):
    """رقم اللعبة في GameHub إن كانت مثبتة من مكتبته (~/GameHub/.../steamapps/common/اللعبة)، وإلا None."""
    root = os.path.abspath(root or "")
    for lib in gamehub_libs():
        sa = os.path.abspath(os.path.join(lib, "steamapps"))
        common = os.path.join(sa, "common") + os.sep
        if not root.startswith(common):
            continue
        inst = root[len(common):].split(os.sep)[0]
        try:
            for n in os.listdir(sa):
                if n.startswith("appmanifest_") and n.endswith(".acf"):
                    t = open(os.path.join(sa, n), encoding="utf-8", errors="replace").read()
                    if (_vdf_values(t, "installdir") or [""])[0] == inst:
                        return (_vdf_values(t, "appid") or [n[12:-4]])[0]
        except OSError:
            pass
        return (entry or {}).get("appid")
    return None


def gamehub_native_ok(entry, root):
    """هل يستطيع البرنامج تشغيل هذه اللعبة بنفسه بدون Wine؟ (RPG Maker و Ren'Py و QSP)"""
    try:
        if rpgm_app_dir(root):
            return True
        if entry.get("engine") in ("rgss", "renpy", "qsp"):
            return True
        return is_rgss_folder(root, os.listdir(root))
    except Exception:  # noqa
        return False


def gamehub_prefers(entry, root):
    """لعبة من GameHub: تُشغَّل عبره أم من البرنامج؟ اختيار المستخدم أولاً، وإلا: البرنامج للألعاب التي يشغّلها أصلياً."""
    pref = entry.get("gh_launch")
    if pref is not None:
        return bool(pref)
    return not gamehub_native_ok(entry, root)


def gamehub_launch(appid):
    """يشغّل اللعبة داخل GameHub مباشرة، بنفس طريقة الاختصارات في إصدار GameHub الحالي:
    الرابط يمر عبر macOS (LaunchServices) فيصل GameHub كرابط تشغيل. تمريره للبرنامج كوسيط يجعله يظنه
    ملفاً جديداً ويفتح نافذة «Add Game»."""
    import subprocess
    link = "gamehub://launch/steam/%s" % appid
    try:
        r = subprocess.run(["/usr/bin/open", link], capture_output=True, text=True, timeout=20)
        _diag("gamehub open %s -> %s %s" % (link, r.returncode, (r.stderr or r.stdout or "").strip()[:300]))
        if r.returncode == 0:
            return
    except Exception as ex:  # noqa
        _diag("gamehub open failed: %r" % ex)
    app = gamehub_app()
    try:  # بديل: نطلب من GameHub نفسه فتح الرابط
        r = subprocess.run(["/usr/bin/open", "-a", app or "GameHub", link], capture_output=True, text=True, timeout=20)
        _diag("gamehub open -a -> %s %s" % (r.returncode, (r.stderr or "").strip()[:300]))
        if r.returncode == 0:
            return
    except Exception as ex:  # noqa
        _diag("gamehub open -a failed: %r" % ex)
    subprocess.Popen(["/usr/bin/open", "-b", GAMEHUB_BUNDLE, "--args", link])


def gamehub_sync():
    """يضيف ألعاب GameHub المثبتة إلى المكتبة تلقائياً. يعيد أسماء الألعاب المضافة."""
    added = []
    have = {os.path.abspath(x.get("path", "")) for x in lib_load()}
    ignored = set(load_cfg().get("gh_ignore") or [])
    for g in _steam_games():
        if g.get("via") != "GameHub" or os.path.abspath(g["path"]) in ignored:
            continue
        p = os.path.abspath(g["path"])
        if p in have or any(h.startswith(p + os.sep) or p.startswith(h + os.sep) for h in have):
            continue
        try:
            info = detect_game(p)
        except Exception:  # noqa
            continue
        eng = info.get("engine")
        if not eng or eng == "custom":
            continue
        root = os.path.abspath(info.get("root") or p)
        if lib_add_discovered({"name": g.get("name") or game_name(root), "path": root, "engine": eng,
                               "label": info.get("label", ""), "source": "GameHub", "appid": g.get("appid")}):
            added.append(g.get("name") or game_name(root))
            have.add(root)
    return added


def _steam_games():
    out = []
    seen = set()
    groups = []
    for sr in steam_roots():
        libs = [sr]
        for vf in (os.path.join(sr, "steamapps", "libraryfolders.vdf"), os.path.join(sr, "config", "libraryfolders.vdf")):
            try:
                libs += [p.replace("\\\\", "\\") for p in _vdf_values(open(vf, encoding="utf-8", errors="replace").read(), "path")]
            except OSError:
                pass
        groups.append(("Steam", libs))
    groups.append(("GameHub", gamehub_libs()))
    for src, libs in groups:
        for lib in libs:
            sa = os.path.join(lib, "steamapps")
            try:
                mans = [n for n in os.listdir(sa) if n.startswith("appmanifest_") and n.endswith(".acf")]
            except OSError:
                continue
            for n in mans:
                try:
                    t = open(os.path.join(sa, n), encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                appid = (_vdf_values(t, "appid") or [""])[0]
                name = (_vdf_values(t, "name") or [""])[0]
                inst = (_vdf_values(t, "installdir") or [""])[0]
                if not inst or re.search(r"steamworks|redistributable|proton|steam linux runtime|sdk", name, re.I):
                    continue
                try:  # لعبة لم يكتمل تنزيلها بعد (4 = مثبتة بالكامل)
                    if not int((_vdf_values(t, "StateFlags") or ["4"])[0]) & 4:
                        continue
                except ValueError:
                    pass
                p = os.path.join(sa, "common", inst)
                if os.path.isdir(p) and os.path.abspath(p) not in seen:
                    seen.add(os.path.abspath(p))
                    g = {"path": p, "name": name or inst, "source": "Steam", "appid": appid}
                    if src != "Steam":
                        g["via"] = src
                    out.append(g)
    return out


def _itch_games():
    import gzip
    h = os.path.expanduser("~")
    bases = [os.path.join(h, "Library", "Application Support", "itch", "apps"), os.path.join(h, ".config", "itch", "apps"),
             os.path.join(os.environ.get("APPDATA", ""), "itch", "apps") if os.environ.get("APPDATA") else ""]
    out = []
    for b in bases:
        try:
            dirs = sorted(os.listdir(b))
        except OSError:
            continue
        for d in dirs:
            p = os.path.join(b, d)
            if not os.path.isdir(p):
                continue
            title = None
            try:
                with gzip.open(os.path.join(p, ".itch", "receipt.json.gz"), "rt", encoding="utf-8") as f:
                    title = (json.load(f).get("game") or {}).get("title")
            except Exception:  # noqa
                pass
            out.append({"path": p, "name": title, "source": "itch.io"})
    return out


def _json_install_paths(path, keys=("install_path", "installPath", "InstallLocation")):
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:  # noqa
        return []
    found = []

    def walk(x):
        if isinstance(x, dict):
            p = next((x.get(k) for k in keys if x.get(k)), None)
            if p:
                found.append((p, x.get("title") or x.get("DisplayName") or x.get("app_name")))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return found


def _other_games():
    import glob
    h = os.path.expanduser("~")
    out = []
    # Epic (ويندوز) + Heroic/Legendary (Epic وGOG على ماك ولينكس)
    mans = glob.glob(r"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests\*.item")
    for cfgdir in (os.path.join(h, ".config"), os.path.join(h, "Library", "Application Support")):
        mans += [os.path.join(cfgdir, "legendary", "installed.json"), os.path.join(cfgdir, "heroic", "gog_store", "installed.json"),
                 os.path.join(cfgdir, "heroic", "legendaryConfig", "legendary", "installed.json")]
    for m in mans:
        src = "Epic" if ("Epic" in m or "legendary" in m) else "GOG"
        for p, t in _json_install_paths(m):
            if os.path.isdir(p):
                out.append({"path": p, "name": t, "source": src})
    # مجلدات الألعاب المعتادة
    folders = [(os.path.join(h, "Games"), "مجلد الألعاب"), (os.path.join(h, "GOG Games"), "GOG"),
               (os.path.join(h, "GameHub"), "GameHub"), (os.path.join(h, "Games", "Heroic"), "Heroic"),
               (r"C:\GOG Games", "GOG"), (r"C:\Program Files (x86)\GOG Galaxy\Games", "GOG"), (r"C:\Games", "مجلد الألعاب")]
    for base, src in folders:
        try:
            for d in sorted(os.listdir(base)):
                p = os.path.join(base, d)
                if os.path.isdir(p) and not d.startswith("."):
                    out.append({"path": p, "name": None, "source": src})
        except OSError:
            pass
    if sys.platform == "darwin":  # ألعاب ماك الأصلية (Ren'Py/Unity) المثبتة كتطبيقات
        for base in ("/Applications", os.path.join(h, "Applications")):
            try:
                for d in sorted(os.listdir(base)):
                    if d.endswith(".app"):
                        out.append({"path": os.path.join(base, d), "name": d[:-4], "source": "تطبيقات الماك",
                                    "only": ("renpy", "unity", "rpgmaker", "tyrano")})
            except OSError:
                pass
    return out


def discover_games(progress=None):
    """يبحث عن الألعاب المثبتة القابلة للتعريب. يعيد قائمة مرتبة: name, path, source, engine, label, appid, in_lib."""
    cands = []
    for fn in (_steam_games, _itch_games, _other_games):
        try:
            cands += fn()
        except Exception:  # noqa
            pass
    have = {os.path.abspath(x.get("path", "")) for x in lib_load()}
    out, seen = [], set()
    for n, c in enumerate(cands):
        if progress:
            progress(n + 1, len(cands), c.get("name") or os.path.basename(c["path"]))
        tries = [c["path"]]
        try:  # لعبة itch أو مجلد عام قد تكون داخل مجلد فرعي (مثل «Game 1.0»)
            kids = [os.path.join(c["path"], d) for d in sorted(os.listdir(c["path"]))
                    if os.path.isdir(os.path.join(c["path"], d)) and not d.startswith((".", "_"))]
            if c.get("source") == "مجلد الألعاب":
                # مجلدات تصنيف يرتبها المستخدم (مثل Games/Adults/QSP/لعبة): نفحص مستويين
                tries += kids[:40]
                for k in kids[:40]:
                    try:
                        tries += [os.path.join(k, d) for d in sorted(os.listdir(k))
                                  if os.path.isdir(os.path.join(k, d)) and not d.startswith((".", "_"))][:40]
                    except OSError:
                        pass
            else:
                tries += kids[:6]
        except OSError:
            pass
        many = c.get("source") == "مجلد الألعاب"  # مجلد قد يضم عدة ألعاب مصنفة
        for p in tries:
            if many and any(p == r or p.startswith(r + os.sep) for r in seen):
                continue
            try:
                info = detect_game(p)
            except Exception:  # noqa
                continue
            eng = info.get("engine")
            if eng == "custom" or (c.get("only") and eng not in c["only"]):
                continue
            root = os.path.abspath(info.get("root") or p)
            if root in seen:
                if many:
                    continue
                break
            seen.add(root)
            appid, sname = steam_info(root)
            out.append({"name": (None if many else c.get("name")) or sname or game_name(root), "path": root,
                        "source": c.get("via") or c["source"], "engine": eng, "label": info.get("label", ""),
                        "appid": c.get("appid") or appid, "in_lib": root in have})
            if not many:
                break
    out.sort(key=lambda x: (x["in_lib"], x["source"], x["name"].lower()))
    return out


@_lib_step
def lib_add_discovered(g):
    """يضيف لعبة مكتشفة إلى المكتبة دون تعديل أي ملف فيها."""
    items = lib_load()
    root = os.path.abspath(g["path"])
    if any(same_dir(x.get("path", ""), root) for x in items):
        return False
    ent = {"name": g["name"], "path": root, "engine": g["engine"], "label": g["label"], "total": 0, "done": 0,
           "added": time.time(), "installed_at": _install_guess(root, time.time()), "source": g.get("source")}
    if g.get("appid"):
        ent["appid"] = str(g["appid"])
    items.insert(0, ent)
    lib_save(items)
    return True

def _exe_score(path, root):
    n = os.path.splitext(os.path.basename(path))[0].lower()
    folder = _norm_name(game_name(root))
    s = 0
    try:
        names = os.listdir(os.path.dirname(path))
    except OSError:
        names = []
    if any(x.lower() == n + "_data" for x in names):
        s += 20  # Unity
    if _norm_name(n) == folder:
        s += 10
    if n in ("game", "nw"):
        s += 6  # RPG Maker
    if n.endswith("-32") or n.endswith("32"):
        s -= 2
    try:
        s += min(os.path.getsize(path) / 50e6, 5)
    except OSError:
        pass
    return s


NATIVE_LAUNCH_KINDS = ("nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav", "java", "godot", "electron", "love")


def _mac_steam_owns(root):
    """هل اللعبة في مكتبة برنامج ستيم للماك؟ ألعاب ويندوز (SteamCMD أو ستيم لويندوز في ~/Games/Steam) ليست فيها:
    فتحها بـ steam://rungameid كان يشغّل ستيم الماك بلا فائدة (Bloodstained، 5.139.0) بدل ستيم لويندوز."""
    mac = os.path.realpath(os.path.expanduser("~/Library/Application Support/Steam")) + os.sep
    return os.path.realpath(root).startswith(mac)


def unity_webgl_dir(root):
    """لعبة Unity بنسخة المتصفح (itch.io): index.html ومجلد Build فيه مشغّل Unity (‎*.loader.js‎ أو UnityLoader.js) أو ‎.wasm‎."""
    if not os.path.isfile(os.path.join(root, "index.html")):
        return False
    try:
        names = [n.lower() for n in os.listdir(os.path.join(root, "Build"))]
    except OSError:
        return False
    return any(n.endswith((".loader.js", ".wasm", ".wasm.gz", ".wasm.br", ".wasm.unityweb")) or n == "unityloader.js"
               for n in names)


def find_launch(entry):
    """يحدد طريقة تشغيل اللعبة: dict(kind=steam|app|exe|sh|bin|wine, target=...) أو None."""
    root = os.path.abspath(entry.get("path", ""))
    custom = entry.get("exe")
    if custom and os.path.exists(custom) and custom.lower().endswith(".exe") and os.name != "nt" \
            and entry.get("native") is not False:
        # ملف ويندوز مختار يدوياً للعبة لها تشغيل أصلي (RPG Maker MV/MZ، Ren'Py، RGSS، QSP): الأصلي أولاً بلا Wine.
        # من يريد Wine فعلاً يطفئ «التشغيل الأصلي» من قائمة اللعبة (native=False) فيُحترم اختياره.
        nat = find_launch(dict(entry, exe=None))
        if nat and nat.get("kind") in NATIVE_LAUNCH_KINDS:
            return nat
    if custom and os.path.exists(custom):
        if custom.endswith(".app"):
            return {"kind": "app", "target": custom}
        if custom.lower().endswith(".exe") and os.name != "nt":
            return {"kind": "win", "target": custom}
        if custom.endswith(".sh"):
            return {"kind": "sh", "target": custom}
        return {"kind": "exe" if os.name == "nt" else "bin", "target": custom}
    # Unity مع إضافة الترجمة (BepInEx) على ماك/لينكس: لا تعمل الإضافة إلا عبر run_bepinex.sh — لا عبر Steam ولا بفتح التطبيق
    bep_sh = os.path.join(root, "run_bepinex.sh")
    if os.name != "nt" and os.path.isfile(bep_sh) and os.path.isdir(os.path.join(root, "BepInEx", "core")) \
            and entry.get("launch") != "steam_only":
        appid0 = entry.get("appid") or steam_info(root)[0]
        if appid0:  # حتى لا تعيد اللعبة تشغيل نفسها عبر Steam (فتضيع الإضافة)
            try:
                sa = os.path.join(root, "steam_appid.txt")
                if not os.path.isfile(sa):
                    with open(sa, "w") as f:
                        f.write(str(appid0))
            except OSError:
                pass
        return {"kind": "sh", "target": bep_sh}
    ez = find_easyrpg() if os.path.isdir(os.path.join(root, "Language", RM2K_LANG_DIR)) else None
    if ez and entry.get("native") is not False:  # لعبة RPG Maker 2000/2003 معرّبة: RPG_RT.exe لا يعرض العربية
        return {"kind": "easyrpg", "target": root, "player": ez}
    gid = gamehub_appid(root, entry) if sys.platform == "darwin" else None
    if gid:  # لعبة مثبتة من GameHub
        if gamehub_prefers(entry, root):
            # تشغيلها كلعبة ويندوز عبر GameHub يجعله يطلب «Add Game» من جديد، فنشغلها برابطه
            return {"kind": "gamehub", "target": gid}
        entry = dict(entry, launch="direct")  # يشغّلها البرنامج بنفسه (لا عبر Steam ولا GameHub)
        if entry.get("runner") == "gamehub":  # اختيار قديم «لعبة ويندوز عبر GameHub»: نعود للتشغيل الأصلي
            entry["runner"], entry["native"] = None, None
    appid = entry.get("appid") or steam_info(root)[0]
    if appid and entry.get("launch") != "direct" and (sys.platform != "darwin" or _mac_steam_owns(root)):
        return {"kind": "steam", "target": appid}
    if not os.path.isdir(root):
        return None
    if is_renpy_web(root):  # Ren'Py نسخة الويب: خادم محلي + المتصفح
        return {"kind": "web", "target": root}
    names = os.listdir(root)
    if os.name != "nt" and entry.get("native") is not False:
        # ألعاب RPG Maker تعمل دائماً بمحرك NW.js الحديث، حتى لو جاءت بنسخة ماك أو لينكس:
        # المحركات القديمة المرفقة بها تعكس النص العربي ولا تعمل على الأنظمة الحديثة
        rd = rpgm_app_dir(root) or next((x for x in map(rpgm_app_dir, game_subdirs(root)) if x), None)
        if rd:
            return {"kind": "nwjs", "target": rd}
        if sys.platform == "darwin" and (entry.get("engine") == "rgss" or is_rgss_folder(root, names)):
            return {"kind": "mkxpz", "target": root, "ver": rgss_version(root)}
    if sys.platform == "darwin":
        apps = [root] if root.endswith(".app") else [os.path.join(root, n) for n in names if n.endswith(".app")]
        # اختار المستخدم تطبيق ويندوز لهذه اللعبة: نحترم اختياره بدل نسخة الماك
        if entry.get("runner") and any(n.lower().endswith(".exe") and not SKIP_EXE.search(n) for n in names):
            apps = []
        if apps:
            return {"kind": "app", "target": apps[0]}
    if os.name != "nt" and entry.get("native") is not False:
        ep = electron_plan(root)  # لعبة Electron بنسخة ويندوز: كودها JavaScript يعمل بـ Electron الرسمي للنظام
        if ep:
            return {"kind": "electron", "target": ep[0], "ver": ep[1]}
    if os.name != "nt" and "run_bepinex.sh" in names:
        return {"kind": "sh", "target": os.path.join(root, "run_bepinex.sh")}
    if os.name != "nt" and entry.get("native") is not False:
        pk = packr_config(root)  # لعبة Java (libGDX) بنسخة ويندوز: تعمل بـ Java مباشرة بلا Wine
        if pk:
            return {"kind": "java", "target": pk[0]}
    exes = [os.path.join(root, n) for n in names if n.lower().endswith(".exe") and not SKIP_EXE.search(n)]
    if entry.get("engine") == "vnjson" or _vnjson_root(os.path.join(root, "data", "x.json")):
        if os.path.isfile(os.path.join(root, "index.html")) and entry.get("native") is not False:
            return {"kind": "nwjs", "target": root, "html_app": True}
    if entry.get("native") is not False and not exes and unity_webgl_dir(root):
        return {"kind": "nwjs", "target": root, "html_app": True}  # Unity بنسخة المتصفح: تعمل كتطبيق HTML
    if entry.get("engine") in ("choicescript", "inkweb") and entry.get("native") is not False:
        try:
            _wi = detect_game(root)
        except Exception:  # noqa
            _wi = {}
        _ix = _cs_index(_wi) if _wi.get("engine") == "choicescript" else \
            os.path.join(_wi.get("web_dir") or root, "index.html") if _wi.get("engine") == "inkweb" else None
        if _ix and os.path.isfile(_ix):
            return {"kind": "nwjs", "target": os.path.dirname(_ix), "html_app": True}
    if entry.get("engine") == "twine":
        h = [os.path.join(root, n) for n in names if n.lower().endswith((".html", ".htm"))]
        h = [x for x in h if is_twine_html(x)]
        if h:
            return {"kind": "open", "target": h[0]}
    if entry.get("engine") == "qsp":
        q = qsp_files(root)
        if sys.platform == "darwin" and q and entry.get("native") is not False:
            mf = qsp_main_file(q)
            sk = qnav_skin_html(mf)
            if sk:  # لعبة بواجهة Quest Navigator خاصة: نشغّلها بواجهتها الأصلية
                return {"kind": "qnav", "target": sk, "qsp": mf}
            return {"kind": "qspider", "target": mf}
        players = [p for p in exes if re.search(r"(qsp|quest|player|navigator|spider)", os.path.basename(p), re.I)]
        if os.name == "nt" and players:
            return {"kind": "exe", "target": players[0]}
        if q:
            return {"kind": "open", "target": q[0]}
    ge = epic_launch_exe(entry) or amazon_launch_exe(entry)
    if os.name == "nt":
        if ge:
            return {"kind": "exe", "target": ge}
        if exes:
            return {"kind": "exe", "target": max(exes, key=lambda p: _exe_score(p, root))}
        return None
    native = []
    mac_ok = True
    if sys.platform == "darwin":
        # ملفات .sh في نسخ الويندوز/لينكس من ألعاب Ren'Py لا تعمل على الماك إلا إن وُجدت مكتبات ماك
        try:
            libs = os.listdir(os.path.join(root, "lib"))
        except OSError:
            libs = []
        mac_ok = any("mac" in l or "darwin" in l for l in libs)
    for n in names:
        p = os.path.join(root, n)
        if not os.path.isfile(p) or SKIP_EXE.search(n):
            continue
        if sys.platform == "darwin":
            if n.endswith(".sh") and mac_ok:
                native.append(p)
            continue
        if n.endswith((".x86_64", ".x86", ".sh")) or (n in ("Game", "nw") and os.access(p, os.X_OK)):
            native.append(p)
    if native:
        best = max(native, key=lambda p: _exe_score(p, root) + (3 if p.endswith(".sh") else 0))
        return {"kind": "sh" if best.endswith(".sh") else "bin", "target": best}
    # التشغيل الأصلي مقدَّم حتى لو اختير تطبيق ويندوز سابقاً؛ يُلغى فقط إن أوقفه المستخدم لهذه اللعبة
    if exes and entry.get("native") is not False:
        gp = godot_native_plan(root, exes)  # لعبة Godot بنسخة ويندوز: محرك Godot الرسمي للماك/لينكس يشغّل أرشيفها
        if gp:
            return {"kind": "godot", "target": gp[0], "ver": gp[1]}
        if sys.platform == "darwin":  # LÖVE بنسخة ويندوز: LÖVE الرسمي للماك يشغّل أرشيفها
            lp = love_native_plan(root, exes)
            if lp:
                return {"kind": "love", "target": lp[0], "ver": lp[1]}
        nwa = nw_native_plan(root, exes, unpack=False)  # Construct / Tyrano / HTML5 بـ NW.js لويندوز: NW.js للنظام
        if nwa:  # أرشيف (package.nw أو ملصق بملف التشغيل): يُفك عند التشغيل فقط، لا عند عرض المكتبة
            return {"kind": "nwjs", "target": nwa, "nw_pack": os.path.isfile(nwa)}
        rp = renpy_native_plan(root)
        if rp:
            return {"kind": "renpy_sdk", "target": rp[0], "ver": rp[1],
                    "exe": max(exes, key=lambda p: _exe_score(p, root))}
    gt = gog_launch_task(root)[0] if entry.get("source") == "GOG" else ge  # كما حدده GOG: قد يكون داخل مجلد (DOSBOX)
    if gt:
        return {"kind": "win", "target": gt}
    if exes:
        return {"kind": "win", "target": max(exes, key=lambda p: _exe_score(p, root))}
    return None


