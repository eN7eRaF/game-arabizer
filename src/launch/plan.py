# @arabizer-part indent=0
# ---------------- خطة التشغيل: ماذا يُشغَّل وبماذا (بلا أي أثر)، ثم التنفيذ ----------------
# plan_launch تقرر فقط: نوع التشغيل، وما ينقص قبل التشغيل (needs)، أو خطأ يُعرض للاعب. لا تشغّل عملية ولا
# تثبّت ولا تكتب ملفاً. start_plan تنفّذ الخطة. launch_game غلاف للتوافق مع الاستدعاءات القديمة.

LAUNCH_NO_TARGET = "لم أجد ملف تشغيل لهذه اللعبة. اختر «تغيير ملف التشغيل» من قائمة ⋯ وحدده يدوياً."
# أنواع لا نتابع عمليتها نحن: يشغّلها برنامج آخر (Steam، GameHub، المتصفح، المشغّل المرتبط بالملف)
LAUNCH_EXTERNAL_KINDS = ("gamehub", "steam", "open", "web")
LAUNCH_KINDS = LAUNCH_EXTERNAL_KINDS + ("app", "exe", "renpy_sdk", "qnav", "qspider", "mkxpz", "java", "godot", "love",
                                        "electron", "easyrpg", "nwjs", "win", "sh", "bin")


def _plan(how, entry, needs=None, error=None, **extra):
    plan = {"kind": (how or {}).get("kind"), "target": (how or {}).get("target"), "how": how or {},
            "needs": list(needs or []), "error": error, "runner": None, "tool": None,
            "track": "external" if (how or {}).get("kind") in LAUNCH_EXTERNAL_KINDS else "proc"}
    plan.update(extra)
    return plan


def _plan_windows(how, entry):
    """لعبة ويندوز: أي أداة تشغيل، وما ينقص قبلها (المشغّل المدمج، Wine الثاني، ستيم لويندوز، مكونات ويندوز)."""
    t = how["target"]
    cwd = os.path.dirname(t)
    c = load_cfg()
    pref = entry.get("runner") or c.get("win_runner", "")
    if pref == "auto":  # إعداد قديم
        pref = ""
    if pref == "builtin" and sys.platform == "darwin":
        if not builtin_ready():
            return _plan(how, entry, [NEED_BUILTIN])
        if entry.get("wine_alt") and not find_wine_alt():
            return _plan(how, entry, [NEED_WINE_ALT])
        if entry.get("steamcmd") and entry.get("appid") and uses_steamworks(entry.get("path") or cwd):
            return _plan(how, entry, [NEED_STEAMWIN])  # محمية بستيم: تُشغَّل من ستيم لويندوز داخل المشغّل المدمج
        try:  # مكتبات Microsoft تنقص اللعبة (أو أصوات MIDI لـ WOLF): تُثبَّت مرة في بيئتها قبل التشغيل
            _w = builtin_wine_for(entry, builtin_ready()[0]) or builtin_ready()[0]
            if builtin_package_needs(entry, _w, builtin_game_prefix(entry.get("path") or cwd)):
                return _plan(how, entry, [NEED_WINE_PACKAGES])
        except Exception as ex:  # noqa — الفحص لا يمنع التشغيل أبداً
            print("wine packages:", ex)
        dx = game_dx_api(entry.get("path") or cwd, t)
        prof = launch_profile(entry)
        g = graphics_pick(prof, dx)
        if graphics_ready(g) is None and "graphics" in prof.get("_user", ()) and not graphics_installable(g):
            return _plan(how, entry, error="اخترت %s لهذه اللعبة وتعذر تجهيزه: %s\nاختر «تلقائي» في «خصائص التشغيل»، "
                                           "أو حاول لاحقاً." % (GRAPHICS_STACKS[g]["title"],
                                                                 _graphics_failed(g) or "يحتاج استيراداً"))
        if graphics_ready(g) is None:
            if GRAPHICS_STACKS[g]["import"]:
                return _plan(how, entry, error="اخترت D3DMetal لهذه اللعبة ولم يُستورد بعد: استورده من ملف Game Porting "
                                               "Toolkit في «خصائص التشغيل»، أو اختر «تلقائي».")
            return _plan(how, entry, ["NEED_GRAPHICS:" + g])
        if dx == "12" and g == "wined3d":
            return _plan(how, entry, error="هذه اللعبة تعمل بـ DirectX 12، ولم تتوفر لها طريقة رسوميات على جهازك.\n"
                                           "استورد D3DMetal من «خصائص التشغيل»، أو شغّلها عبر GameHub أو CrossOver.")
    rk, tool = pick_runner(pref, entry.get("runner_app") or c.get("win_runner_app"),
                           entry.get("proton") or c.get("win_proton"))
    if not rk:
        return _plan(how, entry, [NEED_RUNNER])
    return _plan(how, entry, runner=rk, tool=tool)


def plan_launch(entry):
    """dict: kind وtarget وhow، وneeds (رموز NEED_… لما ينقص قبل التشغيل)، وerror (رسالة للاعب)، وrunner وtool
    لألعاب ويندوز، وtrack (proc: نتابع عمليتها، external: يشغّلها برنامج آخر)."""
    try:
        how = find_launch(entry)
    except Exception as e:  # noqa
        return _plan(None, entry, error="تعذر تشغيل اللعبة: %s" % e)
    if not how:
        return _plan(None, entry, error=LAUNCH_NO_TARGET)
    k = how["kind"]
    if k == "renpy_sdk":
        if not find_renpy_sdk(how.get("ver")):
            return _plan(how, entry, ["NEED_RENPY_SDK:" + how.get("ver", "")])
        if _ver_tuple(how.get("ver", "8"))[0] < 8 and not rosetta_ok():
            return _plan(how, entry, ["NEED_ROSETTA"])  # Ren'Py 7 على الماك مبني لمعالجات Intel
    elif k in ("qnav", "nwjs") and not find_nwjs():
        return _plan(how, entry, ["NEED_NWJS"])
    elif k == "qspider" and not find_qspider():
        return _plan(how, entry, ["NEED_QSPIDER"])
    elif k == "mkxpz":
        if not find_mkxpz():
            return _plan(how, entry, ["NEED_MKXPZ"])
        v = how.get("ver") or 3
        if rgss_needs_rtp(how["target"], v) and not find_rtp(v):
            return _plan(how, entry, ["NEED_RTP"])
    elif k == "java":
        pk = packr_config(how["target"])
        if not pk:
            return _plan(how, entry, error="تعذر قراءة إعداد تشغيل لعبة Java")
        if not java_binary(pk[0]):
            return _plan(how, entry, ["NEED_JAVA"])
    elif k == "godot" and not find_godot(how["ver"]):
        return _plan(how, entry, ["NEED_GODOT:" + how["ver"]])
    elif k == "love" and not find_love(how["ver"]):
        return _plan(how, entry, ["NEED_LOVE:" + how["ver"]])
    elif k == "electron" and not find_electron(how["ver"]):
        return _plan(how, entry, ["NEED_ELECTRON:" + how["ver"]])
    elif k == "win":
        return _plan_windows(how, entry)
    elif k not in LAUNCH_KINDS:
        return _plan(how, entry, error="طريقة تشغيل غير معروفة")
    return _plan(how, entry)


def _start_java(t):
    import subprocess
    pk = packr_config(t)
    java = java_binary(pk[0])
    logp = os.path.join(CACHE_DIR, "logs", "java_%s.log" % re.sub(r"\W+", "_", os.path.basename(pk[0]))[:60])
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    cmd = java_launch_cmd(pk[0], pk[1], java)
    lf.write("$ %s\n" % " ".join(cmd))
    lf.flush()
    p = subprocess.Popen(cmd, cwd=pk[0], stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p


def _start_html_app(t):
    """لعبة HTML بلا package.json: NW.js يشغّلها كتطبيق (يسمح بالوحدات وقراءة ملفات data)."""
    pj = os.path.join(t, "package.json")
    if os.path.isfile(pj):
        return
    _write_text(pj, json.dumps({"name": "arabizer-" + re.sub(r"[^a-z0-9]+", "-", os.path.basename(t).lower())
                                .strip("-")[:40], "main": "index.html",
                                "window": {"width": 1280, "height": 720, "title": os.path.basename(t)}}))
    try:
        _record_installed(t, ["package.json"])
    except Exception:  # noqa
        pass


def start_plan(plan, entry):
    """ينفّذ خطة بلا needs ولا error. يعيد Popen، أو None حين يشغّلها برنامج آخر.
    entry["store_args"]: وسائط من المتجر لهذه المرة وحدها، فيها دخول اللاعب: لا تُكتب في سجل."""
    import subprocess
    more = list(entry.get("store_args") or [])
    how, k, t = plan["how"], plan["kind"], plan["target"]
    cwd, env = os.path.dirname(t) if t else None, {}
    if k in ("exe", "win"):  # Amazon Games: وسائط اللعبة ومجلد عملها من fuel.json، وتعريف الملكية في البيئة
        args, at, env = amazon_launch(entry, t)
        more, cwd = args + more, at or cwd
    if k == "gamehub":
        gamehub_launch(t)
        return None
    if k == "steam":
        url = "steam://rungameid/%s" % t
        if os.name == "nt":
            os.startfile(url)  # noqa
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", url])
        return None
    if k == "open":  # يُفتح بالمشغّل المرتبط بالملف (QSP Player / Quest Navigator / qSpider)
        if os.name == "nt":
            os.startfile(t)  # noqa
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", t])
        return None
    if k == "web":
        import webbrowser
        webbrowser.open(renpy_web_serve(t))
        return None
    if k == "app":
        fix_exec_bits(os.path.join(t, "Contents"))  # ألعاب نُزّلت قبل 5.84.1 فقدت صلاحية التشغيل
        mac_unquarantine_app(t)
        return subprocess.Popen(["open", "-W", t] + (["--args"] + more if more else []))
    if k == "exe":
        return subprocess.Popen([t] + more, cwd=cwd, env=dict(os.environ, **env) if env else None)
    if k == "renpy_sdk":
        return run_renpy_sdk(t, find_renpy_sdk(how.get("ver")))
    if k == "qnav":
        try:
            return run_qnav(t, how["qsp"], find_nwjs())
        except Exception as e:  # noqa
            raise RuntimeError("تعذر تجهيز مشغّل Quest Navigator: %s" % friendly_error(e))
    if k == "qspider":
        return run_qspider(t, find_qspider())
    if k == "mkxpz":
        return run_mkxpz(t, how.get("ver") or 3, find_mkxpz())
    if k == "java":
        return _start_java(t)
    if k == "godot":
        return run_godot(t, find_godot(how["ver"]))
    if k == "love":
        return run_love(t, find_love(how["ver"]))
    if k == "electron":
        return run_electron(t, find_electron(how["ver"]))
    if k == "easyrpg":  # RPG Maker 2000/2003 بالعربية: EasyRPG Player مع ملفات الترجمة
        return subprocess.Popen([how["player"], "--project-path", t, "--language", RM2K_LANG_DIR], cwd=t)
    if k == "nwjs":
        if how.get("nw_pack"):  # تطبيق NW.js مضغوط في أرشيف: نسخة مفكوكة في ~/.game_arabizer/nw_apps
            t = nw_unpacked(t)
        if how.get("html_app"):
            _start_html_app(t)
        return run_nwjs(t, find_nwjs())
    if k == "win":
        return run_windows_exe(t, plan["runner"], plan["tool"], entry.get("path"), more, cwd, env)
    if k in ("sh", "bin"):
        try:
            os.chmod(t, os.stat(t).st_mode | 0o111)
        except OSError:
            pass
        fix_exec_bits(entry.get("path") or cwd)  # المحرك الذي يشغّله السكربت (Ren'Py lib/…) أيضاً
        if k == "sh" and os.path.basename(t) == "run_bepinex.sh":
            return bepinex_launch(t, entry)
        return subprocess.Popen((["bash", t] if k == "sh" else [t]) + more, cwd=cwd)
    raise RuntimeError("طريقة تشغيل غير معروفة")


def launch_game(entry):
    """يشغّل اللعبة. يعيد (Popen أو None, رسالة خطأ أو رمز NEED_… أو None)."""
    plan = plan_launch(entry)
    if plan["error"]:
        return None, plan["error"]
    if plan["needs"]:
        return None, plan["needs"][0]
    try:
        return start_plan(plan, entry), None
    except OSError as e:
        if getattr(e, "errno", None) == 86 or "bad cpu" in str(e).lower():
            return None, "WINE_ROSETTA"
        return None, "تعذر تشغيل اللعبة: %s" % e
    except Exception as e:  # noqa
        msg = str(e)
        return None, msg if msg.startswith("تعذر") else "تعذر تشغيل اللعبة: %s" % e
