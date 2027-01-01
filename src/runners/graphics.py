# @arabizer-part indent=0
# ---------------- طرق الرسوميات لألعاب ويندوز على الماك ----------------
# كل طريقة: المكتبات التي تحل محل DirectX في بيئة اللعبة، ومن أين تُنزَّل (ملف رسمي ببصمة ثابتة)، ونسخ DirectX
# التي تدعمها. المصادر والتراخيص: docs/superpowers/specs/2026-12-25-launch-sources.md.
# D3DMetal (من Apple) لا يُوزَّع: يُستورد من Game Porting Toolkit (الاستيراد معطّل حتى يُتحقق من محتوى الحزمة).

GRAPHICS_STACKS = {
    "dxmt": {"title": "DXMT (Metal)", "dx": {"11"}, "dlls": ("dxgi", "d3d11", "d3d10core"),
             "url": "https://github.com/3Shain/dxmt/releases/download/v0.81/dxmt-v0.81.tar.gz",
             "sha256": "476e59eccd974c3dc74510ea8a9d8d923684414ff1a67c3c76d919cc05eccbe3", "ver": "0.81",
             "layout": {"x64": "x86_64-windows", "x32": "i386-windows", "unix": "x86_64-unix"},
             "hud": {"MTL_HUD_ENABLED": "1"}, "import": False},
    # لألعاب Unity ذات الفيديو في Wine ستيم وحده (steamwin_pick). لا تُستبدل بـ 0.81 للجميع: DRAGON QUEST عليها.
    "dxmt_video": {"title": "DXMT 0.71 (Metal، لفيديو Unity)", "dx": {"11"}, "dlls": ("dxgi", "d3d11", "d3d10core"),
                   "url": "https://github.com/3Shain/dxmt/releases/download/v0.71/dxmt-v0.71-builtin.tar.gz",
                   "sha256": "72e00ce7bc28ff3980b7ad8efa7209e66fe2cfbba8aa4eb6c263d5c88ec16e3e", "ver": "0.71",
                   "layout": {"x64": "x86_64-windows", "x32": "i386-windows", "unix": "x86_64-unix"},
                   "hud": {"MTL_HUD_ENABLED": "1"}, "import": False, "steam_only": True},
    "dxvk": {"title": "DXVK (Vulkan)", "dx": {"11"}, "dlls": DXVK_DLLS, "url": None, "sha256": None, "ver": DXVK_TAG,
             "env": {"DXVK_ASYNC": "1"}, "hud": {"DXVK_HUD": "fps"}, "fps": "DXVK_FRAME_RATE", "import": False},
    "vkd3d": {"title": "VKD3D-Proton (DirectX 12، تجريبي)", "dx": {"12"}, "dlls": ("d3d12", "d3d12core"),
              "url": "https://github.com/HansKristian-Work/vkd3d-proton/releases/download/v3.2/vkd3d-proton-3.2.tar.zst",
              "sha256": "48c7bec7ce0846d045d97998a66a9d1a34bc7643ef6dae75a3cb81e810d08d9b", "ver": "3.2",
              "layout": {"x64": "x64", "x32": "x86"}, "hud": {"MTL_HUD_ENABLED": "1"}, "import": False},
    "d3dmetal": {"title": "D3DMetal (من Apple)", "dx": {"11", "12"}, "dlls": (), "url": None, "sha256": None,
                 "ver": "", "hud": {"MTL_HUD_ENABLED": "1"}, "import": True},
    "wined3d": {"title": "WineD3D (مكتبات Wine)", "dx": {"9", "11", "12", ""}, "dlls": (), "url": None, "sha256": None,
                "ver": "", "hud": {"MTL_HUD_ENABLED": "1"}, "import": False},
}
GRAPHICS_FAIL_HOURS = 24


def graphics_auto_order(dx):
    """ترتيب التجربة التلقائية حسب DirectX اللعبة (الأسرع أولاً)."""
    if dx == "12":
        return ["d3dmetal", "vkd3d"]
    if dx == "11":  # DXVK أولاً حتى يُجرَّب DXMT على أجهزة اللاعبين (مراجعة 5.141.0)؛ DXMT البديل الأول
        return ["dxvk", "dxmt", "d3dmetal", "wined3d"]
    return ["wined3d"]  # DirectX 9 وما قبله: d3d9 من Wine (DXVK فوق MoltenVK ضعيف مع DirectX 9)


def graphics_dir(stack):
    st = GRAPHICS_STACKS[stack]
    return os.path.join(CACHE_DIR, "graphics", "%s-%s" % (stack, st["ver"] or "imported"))


def graphics_ready(stack):
    """مجلد مكتبات الطريقة إن كانت جاهزة، و"" لـ WineD3D (مكتبات Wine نفسه)، وإلا None."""
    if stack == "wined3d":
        return ""
    if stack == "dxvk":
        r = builtin_ready()
        return r[1] if r else None
    d = graphics_dir(stack)
    if stack == "d3dmetal":
        return d if os.path.isfile(os.path.join(d, "wine", "bin", "wine")) else None
    st = GRAPHICS_STACKS[stack]
    ok = all(os.path.isfile(os.path.join(d, "x64", n + ".dll")) for n in st["dlls"])
    return d if ok else None


def _graphics_failed(stack, msg=None):
    p = os.path.join(CACHE_DIR, "graphics", "failed.json")
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:  # noqa
        d = {}
    if msg is None:
        x = d.get(stack) or {}
        return x.get("msg") if time.time() - float(x.get("t") or 0) < GRAPHICS_FAIL_HOURS * 3600 else None
    d[stack] = {"t": time.time(), "msg": msg}
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass
    return msg


def graphics_installable(stack):
    """جاهزة، أو تُنزَّل (لها مصدر ولم يفشل تنزيلها اليوم). D3DMetal لا يُنزَّل أبداً."""
    st = GRAPHICS_STACKS.get(stack)
    if not st:
        return False
    return graphics_ready(stack) is not None or bool(st["url"] and not _graphics_failed(stack))


def graphics_pick(profile, dx):
    """الطريقة لهذه اللعبة: اختيار اللاعب، أو ما اختاره البرنامج لها من قبل وما زال ممكناً، وإلا أول طريقة ممكنة
    في الترتيب. لا فحص للشبكة: طريقة تُنزَّل تصير NEED_GRAPHICS، وفشل تنزيلها يُتذكّر يوماً فتُتخطّى."""
    g = (profile or {}).get("graphics") or "auto"
    if g in GRAPHICS_STACKS and ("graphics" in (profile or {}).get("_user", ()) or graphics_installable(g)):
        return g
    return next((st for st in graphics_auto_order(dx) if graphics_installable(st)), "wined3d")


def graphics_install(stack, progress=None, step=print):
    """تنزيل الطريقة من مصدرها الرسمي، والتحقق من بصمتها، وترتيب مكتباتها في x64 وx32 وunix."""
    import hashlib
    import shutil
    import tarfile
    st = GRAPHICS_STACKS[stack]
    if st["import"]:
        raise RuntimeError("D3DMetal لا يُنزَّل: استورده من ملف Game Porting Toolkit في «خصائص التشغيل»")
    if not st["url"]:
        return graphics_ready(stack)
    step("⏳ تنزيل %s (مرة واحدة)..." % st["title"])
    arc = os.path.join(CACHE_DIR, "downloads", os.path.basename(st["url"]))
    try:
        download(st["url"], arc, progress)
        h = hashlib.sha256()
        with open(arc, "rb") as f:
            for blk in iter(lambda: f.read(1 << 20), b""):
                h.update(blk)
        if h.hexdigest() != st["sha256"]:
            raise RuntimeError("ملف %s المنزّل لا يطابق النسخة الرسمية؛ لم يُستخدم" % st["title"])
        tmp = graphics_dir(stack) + ".tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        if arc.endswith(".zst"):
            zstd = _ensure_module("zstandard", "zstandard")
            if zstd is None:
                raise RuntimeError("تعذر تجهيز فك ضغط zstd")
            with open(arc, "rb") as fh, zstd.ZstdDecompressor().stream_reader(fh) as rd, \
                    tarfile.open(fileobj=rd, mode="r|") as t:
                safe_extract(t, tmp)
        else:
            safe_extract(arc, tmp)
        out = graphics_dir(stack)
        shutil.rmtree(out, ignore_errors=True)
        for key, sub in st["layout"].items():
            src = next((os.path.join(r, d) for r, ds, _ in os.walk(tmp) for d in ds if d == sub), None)
            if src:
                shutil.copytree(src, os.path.join(out, key))
        shutil.rmtree(tmp, ignore_errors=True)
        if graphics_ready(stack) is None:
            shutil.rmtree(out, ignore_errors=True)
            raise RuntimeError("لم أجد مكتبات %s بعد فك الضغط" % st["title"])
        tool_updated("graphics")
        return out
    except Exception as e:
        _graphics_failed(stack, str(e))
        raise
    finally:
        try:
            os.remove(arc)
        except OSError:
            pass


def graphics_prepare_safe(stack, wine):
    """graphics_prepare_wine بلا أن يمنع اللعبة: Wine للقراءة فقط أو نسخ فشل ← DXVK (كما كان قبل 5.141.0)."""
    try:
        graphics_prepare_wine(stack, wine)
        return stack
    except Exception as e:  # noqa
        print("graphics prepare:", e)
        return "dxvk" if stack == "dxmt" else stack


def graphics_prepare_wine(stack, wine):
    """DXMT: winemetal (جسره إلى Metal) يجب أن يُحمَّل من مكتبات Wine نفسه. يُنسخ مرة؛ لا تستعمله غير DXMT."""
    import shutil
    if stack != "dxmt":
        return
    d = graphics_ready("dxmt")
    libw = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(wine))), "lib", "wine")
    for src, sub in ((os.path.join(d, "x64", "winemetal.dll"), "x86_64-windows"),
                     (os.path.join(d, "x32", "winemetal.dll"), "i386-windows"),
                     (os.path.join(d, "unix", "winemetal.so"), "x86_64-unix")):
        dst = os.path.join(libw, sub, os.path.basename(src))
        if os.path.isfile(src) and os.path.isdir(os.path.dirname(dst)) and (
                not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(src)):
            tmp = "%s.%d.tmp" % (dst, os.getpid())  # لعبتان معاً لا تتركان ملفاً نصف منسوخ
            shutil.copy2(src, tmp)
            os.replace(tmp, dst)
