# @arabizer-part indent=0
# ---------------- خيارات تثبيت اللعبة: المكان والمساحة، وفروع ستيم وإضافاتها، واختصار سطح المكتب ----------------
# نافذتها في ui/install_dialog.py. الخيارات تُحفظ مع التنزيل نفسه (dl_enqueue) فيبقى أثرها بعد الإيقاف والاستئناف.

def disk_free(path):
    """المساحة المتاحة في قرص هذا المسار (وإن لم يُنشأ المجلد بعد)، أو None."""
    import shutil
    while path and not os.path.isdir(path) and os.path.dirname(path) != path:
        path = os.path.dirname(path)
    try:
        return shutil.disk_usage(path).free
    except OSError:
        return None


def same_disk(a, b):
    def dev(p):
        while p and not os.path.isdir(p) and os.path.dirname(p) != p:
            p = os.path.dirname(p)
        return os.stat(p).st_dev
    try:
        return dev(a) == dev(b)
    except OSError:
        return True


def install_root_name(path):
    """اسم مفهوم للمكان: المسار بلا مجلد المستخدم، واسم القرص الخارجي."""
    home = os.path.expanduser("~")
    if path.startswith(home + os.sep):
        return path[len(home) + 1:]
    m = re.match(r"^/(?:Volumes|media/[^/]+|run/media/[^/]+|mnt)/([^/]+)/?(.*)$", path)
    return (m.group(1) + (" / " + m.group(2) if m.group(2) else "")) if m else path


# ---------- ستيم: الفروع والإضافات ----------
_steam_owned_memo = {}


def steam_owned_apps():
    """كل ما يملكه الحساب في ستيم (ألعاب وإضافات) من تراخيصه المحفوظة في ستيم لويندوز. مجموعة فارغة إن لم تُقرأ."""
    import struct
    p = _steam_cache("packageinfo.vdf")
    try:
        stamp = (p, os.path.getmtime(p))
        if _steam_owned_memo.get("stamp") == stamp:
            return _steam_owned_memo["apps"]
        with open(p, "rb") as f:
            b = f.read()
        if b[1:4] != b"\x55\x56\x06" or b[0] != 0x28:  # الصيغة 40: لا نخمّن غيرها
            return set()
        apps, i = set(), 8
        while True:
            pid = struct.unpack_from("<I", b, i)[0]
            if pid == 0xFFFFFFFF:
                break
            d, i = _steam_bin_kv(b, i + 4 + 20 + 4 + 8)  # الرقم، بصمة SHA-1، رقم التغيير، الرمز
            pk = d.get(str(pid)) or {}
            apps.update(int(a) for a in (pk.get("appids") or {}).values())
    except (OSError, struct.error, ValueError, IndexError) as ex:
        _diag("steam packageinfo: %r" % ex)
        return set()
    _steam_owned_memo.update(stamp=stamp, apps=apps)
    return apps


def steam_branches(info):
    """فروع اللعبة المفتوحة للجميع: [(الاسم، الوصف، وقت آخر تحديث)]، المعتاد أولاً ثم الأحدث."""
    out = []
    for k, b in ((info.get("depots") or {}).get("branches") or {}).items():
        if isinstance(b, dict) and not int(b.get("pwdrequired") or 0) and not int(b.get("lcsrequired") or 0) and (
                k == "public" or steam_download_size(0, info, k)[1]):  # فرع بلا ملفات (Chained Echoes): لا يُعرض
            out.append((k, str(b.get("description") or ""), int(b.get("timebuildupdated") or b.get("timeupdated") or 0)))
    return sorted(out, key=lambda x: (x[0] != "public", -x[2]))


def steam_dlcs(info, owned=None, infos=None):
    """(الإضافات التي تملكها [{id, name, down, disk}]، عدد التي لا تملكها). التي بلا ملفات تنزيل تفتحها اللعبة وحدها."""
    ids = [x for x in str((info.get("extended") or {}).get("listofdlc") or "").replace(" ", "").split(",") if x.isdigit()]
    owned = steam_owned_apps() if owned is None else owned
    mine = [x for x in ids if int(x) in owned]
    infos = steam_appinfos(mine) if infos is None else infos
    out = []
    for x in mine:
        nm = ((infos.get(x) or {}).get("common") or {}).get("name")
        if not nm:
            continue
        # ملفاتها في بيانات اللعبة، أو في بيانات الإضافة نفسها ‎(hasdepotsindlc)‎
        depots = {k: y for src in (infos[x], info) for k, y in (src.get("depots") or {}).items()}
        down, disk = _steam_depots_size({"depots": depots}, "public", lambda d, x=x: str(d.get("dlcappid") or "") == x)
        game = str((info.get("common") or {}).get("name") or "")
        short = re.sub(r"^[\s:\-–—]+", "", nm[len(game):]) if game and nm.startswith(game) else ""
        out.append({"id": x, "name": short or nm, "down": down, "disk": disk})
    return out, len(ids) - len(mine)


def steam_install_info(appid):
    """ما تعرضه نافذة التثبيت للعبة ستيم، أو None إن لم يحفظ ستيم بياناتها بعد."""
    info = steam_appinfo(appid)
    if not info.get("depots"):
        return None
    dlc, more = steam_dlcs(info)
    return {"info": info, "branches": steam_branches(info), "dlc": dlc, "more": more}


def steam_dlc_state(appid):
    """إضافات لعبة مثبتة: مثل steam_install_info، ومع كل إضافة on: مختارة الآن أم مستبعدة."""
    data = steam_install_info(appid)
    if data:
        off = str((_steamwin_manifest(appid).get("UserConfig") or {}).get("DisabledDLC") or "").split(",")
        for x in data["dlc"]:
            x["on"] = x["id"] not in off
    return data


def steam_install_size(data, branch="public", off=()):
    """(ما ينزل، ما تشغله) للفرع المختار مع الإضافات المختارة."""
    down, disk = steam_download_size(0, data["info"], branch)
    for x in data["dlc"]:
        if x["id"] not in off:
            down, disk = down + x["down"], disk + x["disk"]
    return down, disk


def steamwin_choice(st, branch="", off=()):
    """يكتب الفرع والإضافات المستبعدة في سجل اللعبة (appmanifest) كما يكتبها ستيم نفسه."""
    uc = st.get("UserConfig") if isinstance(st.get("UserConfig"), dict) else {}
    for k, x in (("BetaKey", "" if branch == "public" else branch), ("DisabledDLC", ",".join(off or ()))):
        if x:
            uc[k] = x
        else:
            uc.pop(k, None)
    st["UserConfig"] = uc
    return st


# ---------- اختصار سطح المكتب ----------
def desktop_dir():
    if IS_LINUX:
        import subprocess
        try:
            d = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=5).stdout.strip()
            if d:
                return d
        except Exception:  # noqa
            pass
    return os.path.join(os.path.expanduser("~"), "Desktop")


def game_shortcut_create(path, name, launcher, icons=None, desk=None):
    """اختصار على سطح المكتب يشغّل اللعبة عبر البرنامج (فتعمل الترجمة أثناء اللعب). icons: ‎{المقاس: PNG}‎.
    يعيد مسار الاختصار."""
    import hashlib
    import subprocess
    desk = desk or desktop_dir()
    nm = re.sub(r'[\\/:*?"<>|]+', " ", name).strip()[:80] or "game"
    os.makedirs(desk, exist_ok=True)
    if sys.platform == "darwin":
        import plistlib
        import shlex
        app = os.path.join(desk, nm + ".app")
        c = os.path.join(app, "Contents")
        os.makedirs(os.path.join(c, "MacOS"), exist_ok=True)
        os.makedirs(os.path.join(c, "Resources"), exist_ok=True)
        run = os.path.join(c, "MacOS", "play")
        with open(run, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\nexec %s\n" % " ".join(shlex.quote(x) for x in (sys.executable, launcher, "play", path)))
        os.chmod(run, 0o755)
        pl = {"CFBundleName": nm, "CFBundleDisplayName": nm, "CFBundleExecutable": "play", "CFBundlePackageType": "APPL",
              "CFBundleIdentifier": "app.gamearabizer.play." + hashlib.md5(path.encode("utf-8")).hexdigest()[:12]}
        if icons:
            with open(os.path.join(c, "Resources", "AppIcon.icns"), "wb") as f:
                f.write(_icns_from_pngs(icons))
            pl["CFBundleIconFile"] = "AppIcon"
        with open(os.path.join(c, "Info.plist"), "wb") as f:
            plistlib.dump(pl, f)
        return app
    d = os.path.join(CACHE_DIR, "shortcut-icons")
    os.makedirs(d, exist_ok=True)
    ic = os.path.join(d, hashlib.md5(path.encode("utf-8")).hexdigest()[:12])
    if os.name == "nt":
        if icons:
            with open(ic + ".ico", "wb") as f:
                f.write(_ico_from_pngs({k: v for k, v in icons.items() if k <= 256}))
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        lnk = os.path.join(desk, nm + ".lnk")
        q = lambda x: x.replace("'", "''")  # noqa: E731
        ps = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut('%s'); $s.TargetPath = '%s'; "
              "$s.Arguments = '\"%s\" play \"%s\"'; %s$s.Save()") % (
            q(lnk), q(pyw if os.path.isfile(pyw) else sys.executable), q(launcher), q(path),
            "$s.IconLocation = '%s'; " % q(ic + ".ico") if icons else "")
        import base64
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand",
                        base64.b64encode(ps.encode("utf-16-le")).decode()], capture_output=True, timeout=60,
                       check=True, creationflags=0x08000000)
        return lnk
    fp = os.path.join(desk, nm + ".desktop")
    if icons:
        with open(ic + ".png", "wb") as f:
            f.write(icons[256])
    q = lambda x: '"%s"' % re.sub(r'(["`$\\])', r"\\\1", x).replace("%", "%%")  # noqa: E731
    with open(fp, "w", encoding="utf-8") as f:
        f.write("[Desktop Entry]\nType=Application\nName=%s\nExec=%s\n%sTerminal=false\nCategories=Game;\n" % (
            nm, " ".join(q(x) for x in (sys.executable, launcher)) + " play " + q(path),
            "Icon=%s.png\n" % ic if icons else ""))
    os.chmod(fp, 0o755)
    return fp


def game_shortcut_remove(entry):
    """يزيل اختصار سطح المكتب الذي أنشأه البرنامج لهذه اللعبة، مع إلغاء تثبيتها."""
    import shutil
    p = entry.get("shortcut") or ""
    try:
        run = os.path.join(p, "Contents", "MacOS", "play")
        if p.endswith(".app") and os.path.isfile(run):  # صنعناه نحن: فيه ملف التشغيل هذا وحده
            shutil.rmtree(p)
        elif p.endswith((".lnk", ".desktop")) and os.path.isfile(p):
            os.remove(p)
    except OSError as ex:
        _diag("shortcut remove: %r" % ex)
