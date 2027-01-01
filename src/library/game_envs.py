# @arabizer-part indent=0
# ================= بيئات ألعاب محذوفة: حفظها يُنقل أولاً ويُطابق، ثم تذهب البيئة. وحين تعود اللعبة يرجع حفظها =================
# القاعدة: كل ملف زائد خارج مجلد Windows، وكل مفتاح لعبة في السجل، حفظٌ ما لم يثبت أنه مؤقت أو من النظام. والاختصارات لا تُتبع
# أبداً: داخل البيئة تشير إلى Documents وDownloads الحقيقيين.
SAVED_GAMES = os.path.join(CACHE_DIR, "saved-games")
ENV_OLD_STEAM = "_steam"  # بيئة Steam الأولى، لا يستعملها الكود. الحالية _steam-cx لا تُعرض أبداً
ENV_REGS = ("user.reg", "system.reg")
_ENV_TEMP = re.compile(
    r"users/[^/]+/(temp|appdata/local/temp|local settings/(temp|temporary internet files|history)"
    r"|appdata/local/(crashdumps|d3dscache|microsoft/windows)|appdata/roaming/microsoft/windows|start menu|recent|templates)/"
    r"|programdata/(microsoft|package cache)/|windows/[^/]+/|(.*/)?(desktop\.ini|thumbs\.db)$|\.windows-serial$")
_ENV_SYSTEM = re.compile(r"program files( \(x86\))?/(common files|internet explorer|windows [^/]+)/.*\.(exe|dll|ocx|tlb|inf|msi|mui|ax|txt)$")
_ENV_STEAM = re.compile(r"program files( \(x86\))?/steam/(?!userdata/|config/|steamapps/)")  # Steam نفسه يعود بالتنزيل
_REG_VENDORS = {"microsoft", "wine", "classes", "policies", "clients", "khronos", "odbc", "registeredapplications", "gnu", "mozilla",
                "intel", "nvidia corporation", "ati technologies", "amd"}
_REG_SYSTEM = {"software", "control panel", "environment", "volatile environment", "printers", "console", "appevents", "keyboard layout",
               "network", "identities", "eudc", "system", "hardware", "security", "sam", "uninstall", "sessioninformation"}


class SaveError(RuntimeError):
    """حفظ لم يُنقل فلا تُحذف بيئته، أو لم يرجع فلا تُشغَّل لعبته: وإلا بدأت من الصفر فوقه."""


def env_roots():
    return [os.path.join(CACHE_DIR, "wine-games"), os.path.join(CACHE_DIR, "proton")]


# ---------- ما هو الحفظ؟ ----------
def env_prefix(env):
    """مجلد بيئة Wine نفسه: في Proton داخل pfx."""
    p = os.path.join(env, "pfx")
    return p if os.path.isdir(p) else env


def _env_walk(top):
    """المسارات النسبية (بـ /) لكل ملف حقيقي. مجلد لا يُقرأ = خطأ، لا سكوت: قد يكون فيه حفظ."""
    def bad(ex):
        raise ex
    for dp, ds, fs in os.walk(top, onerror=bad):
        ds[:] = [d for d in ds if not os.path.islink(os.path.join(dp, d))]
        for f in fs:
            p = os.path.join(dp, f)
            if os.path.isfile(p) and not os.path.islink(p):
                yield os.path.relpath(p, top).replace(os.sep, "/")


def env_save_files(prefix, base=None):
    """ملفات الحفظ داخل drive_c. base: البيئة الأساسية، وما يطابقها منها ليس حفظاً."""
    import filecmp
    drive, out = os.path.join(prefix, "drive_c"), []
    if os.path.islink(drive) or not os.path.isdir(drive):
        return out
    for rel in _env_walk(drive):
        low = rel.lower()
        if low.startswith("windows/") and low.count("/") == 1:  # ألعاب قديمة تحفظ في C:\Windows مباشرة
            if low in ("windows/win.ini", "windows/system.ini") or not low.endswith((".ini", ".sav", ".dat", ".cfg")):
                continue
        elif _ENV_TEMP.match(low) or _ENV_SYSTEM.match(low) or _ENV_STEAM.match(low):
            continue
        b = os.path.join(base, "drive_c", rel) if base else ""
        if b and os.path.isfile(b) and filecmp.cmp(b, os.path.join(drive, rel), shallow=False):
            continue
        out.append(rel)
    return out


def reg_parse(path):
    """({المفتاح بحروف صغيرة: (سطر العنوان، محتواه)}، ما قبل أول مفتاح) من ملف سجل Wine. latin-1: بلا فقد أي بايت."""
    out, head, cur = {}, [], None
    with open(path, encoding="latin-1", newline="") as f:
        for ln in f:
            m = re.match(r"\[(.+)\]( \d+)?\s*$", ln)
            if m:
                cur = (ln, [])
                out[m.group(1).lower()] = cur
            else:
                (head if cur is None else cur[1]).append(ln)
    return out, head


def _reg_is_game(key, system):
    parts = key.split("\\\\")
    if parts[0] != "software":
        return not system and parts[0] not in _REG_SYSTEM
    parts = parts[2:] if len(parts) > 1 and parts[1] == "wow6432node" else parts[1:]
    if parts[:2] == ["microsoft", "microsoft games"]:
        return True
    return bool(parts) and parts[0] not in _REG_VENDORS


def env_save_keys(prefix, name, base=None):
    """مفاتيح الألعاب في ملف سجل: {المفتاح: (العنوان، المحتوى)}. ألعاب Unity كثيرة حفظها هنا وحده."""
    p = os.path.join(prefix, name)
    if not os.path.isfile(p):
        return {}
    b = os.path.join(base, name) if base else ""
    old = reg_parse(b)[0] if b and os.path.isfile(b) else {}
    return {k: v for k, v in reg_parse(p)[0].items()
            if _reg_is_game(k, name == "system.reg") and any(x.strip() and not x.startswith("#time=") for x in v[1])
            and old.get(k, (0, None))[1] != v[1]}


def _env_base():
    d = wine_base_dir()
    return d if os.path.isfile(os.path.join(d, "system.reg")) else None


# ---------- بيئات لا لعبة لها ----------
def path_offline(p):
    """هل المسار على قرص أو بطاقة غير موصولة الآن؟"""
    m = re.match(r"(/Volumes/[^/]+|/run/media/[^/]+/[^/]+|/media/[^/]+/[^/]+|/mnt/[^/]+|[A-Za-z]:[\\/])", p or "")
    return bool(m) and not os.path.isdir(m.group(1))


def _env_keys(path, name=None):
    """أسماء اللعبة المبسّطة، لبيئة لا تُعرف إلا باسم مجلدها."""
    return {k for k in (_name_key(name or ""), _name_key(os.path.basename(path.rstrip("/\\")))) if k}


def env_slug(name):
    return re.sub(r"-[0-9a-f]{8}( \d+)?$", "", name)


def envs_unused():
    """[مجلد بيئة لعبتها لم تعد على الجهاز]. لعبة في المكتبة، أو أُزيلت منها وملفاتها باقية، أو على قرص غير موصول، أو تُنزَّل الآن: لها بيئتها.
    مكتبة فارغة أو لا تُقرأ: لا نقترح شيئاً."""
    lib = lib_load()
    if not lib:
        return []
    envs = []
    for d in env_roots():
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            p = os.path.join(d, n)
            if os.path.isdir(p) and not os.path.islink(p) and not n.endswith((".copy", ".seed", ".tmp")):
                envs.append((n, p))
    if not envs:
        return []
    cfg = load_cfg()
    removed = set(cfg.get("lib_removed") or []) | set(cfg.get("lib_removed_keys") or {})
    known = {e["path"]: e.get("name") for e in lib if e.get("path")}
    known.update({p: known.get(p) for p in removed | set(store_installed_map().values())
                  if p and (os.path.exists(p) or path_offline(p))})
    here, keys = [], set()
    for p, name in known.items():
        here.append(_keyed_renamer(os.path.abspath(p), os.path.abspath(p)))
        if not os.path.isdir(p):  # لا نقرأ مجلداتها الفرعية: اسمها يكفي لتبقى
            keys |= _env_keys(p, name)
    keys |= {_name_key(j.get("title") or "") for j in dl_jobs() if j.get("status") != "done"}
    out = []
    for n, p in envs:
        m = save_owner(p)
        if n == ENV_OLD_STEAM:
            out.append(p)
        elif n.startswith("_") or not re.search(r"-[0-9a-f]{8}$", n) or any(to(n) for to in here) or _name_key(env_slug(n)) in keys \
                or m and (os.path.exists(m["path"]) or path_offline(m["path"])):
            continue
        else:
            out.append(p)
    return out


def env_title(env):
    if os.path.basename(env) == ENV_OLD_STEAM:
        return "Steam القديم"
    return (save_owner(env) or {}).get("name") or env_slug(os.path.basename(env)).replace("_", " ")


def storage_env_items(stop=None):
    """بنود «يحتاج قرارك»: بيئة كل لعبة محذوفة، وهل فيها حفظ، وكم يتحرر بعد أن يُستثنى حفظها."""
    out, base = [], _env_base()
    for p in envs_unused():
        storage_breathe(stop)
        if stop is not None and stop():
            break
        pfx = env_prefix(p)
        try:
            files = [os.path.join(pfx, "drive_c", r) for r in env_save_files(pfx, base)]
            keys = any(env_save_keys(pfx, n, base) for n in ENV_REGS)
        except OSError as ex:  # لا يُقرأ كله: قد يكون فيه حفظ لا نراه
            _diag("env %s: %r" % (p, ex))
            continue
        rows = [r for r in map(disk_row, files) if r]
        size = disk_freed(disk_rows(p, stop)) - sum(r[0] for r in rows)
        why = ("لعبتها لم تعد على جهازك. " if os.path.basename(p) != ENV_OLD_STEAM else "حلّت مكانها بيئة Steam الحالية. ") + (
            "فيها ما قد يكون حفظاً: يُنقل أولاً إلى محفوظات البرنامج، ويرجع وحده إن ثبّتّ اللعبة" if files or keys else
            "لم نجد فيها حفظاً، وتُبنى من جديد إن ثبّتّ اللعبة")
        out.append({"kind": "envs", "path": p, "name": "\u2068%s\u2069: بيئة Windows" % env_title(p), "why": why, "size": size})
    return [x for x in out if x["size"] > 0]


# ---------- نقل الحفظ قبل حذف البيئة ----------
def env_save_out(env):
    """ينسخ حفظ البيئة إلى saved-games ويطابق كل نسخة بأصلها. يعيد مجلدها، أو None إن لم يكن فيها حفظ. أي خطأ يُرفع: البيئة تبقى."""
    import filecmp
    import shutil
    pfx, base, name = env_prefix(env), _env_base(), os.path.basename(env)
    files = env_save_files(pfx, base)
    keys = {n: env_save_keys(pfx, n, base) for n in ENV_REGS}
    if not files and not any(keys.values()):
        return None
    dst, i = os.path.join(SAVED_GAMES, name), 2
    while os.path.exists(dst):  # حفظ سابق للعبة نفسها لا يُستبدل
        dst, i = os.path.join(SAVED_GAMES, "%s %d" % (name, i)), i + 1
    tmp = dst + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        os.makedirs(tmp)
        for rel in files:
            a, b = os.path.join(pfx, "drive_c", rel), os.path.join(tmp, "drive_c", rel)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copy2(a, b)
        for n, got in keys.items():
            if got:
                with open(os.path.join(tmp, n), "w", encoding="latin-1", newline="") as f:
                    f.write("WINE REGISTRY Version 2\n\n" + "".join(h + "".join(body) for h, body in got.values()))
        bad = [r for r in files if not filecmp.cmp(os.path.join(pfx, "drive_c", r), os.path.join(tmp, "drive_c", r), shallow=False)]
        bad += [n for n, got in keys.items() if got and {k: v[1] for k, v in reg_parse(os.path.join(tmp, n))[0].items()}
                != {k: v[1] for k, v in got.items()}]
        if bad or env_save_files(pfx, base) != files:
            raise OSError("تغيّر أثناء نسخه: %s" % (bad or ["ملفات جديدة"])[0])
        m = save_owner(env) or {"path": "", "name": env_title(env), "key": _name_key(env_slug(name)) or "game"}
        _write_text(os.path.join(tmp, SAVE_OWNER), json.dumps(
            dict(m, env=name, root=os.path.basename(os.path.dirname(env)), t=time.time(), files=len(files)), ensure_ascii=False))
        os.replace(tmp, dst)
    except (OSError, shutil.Error, ValueError) as ex:
        shutil.rmtree(tmp, ignore_errors=True)
        raise SaveError("تعذر نقل الحفظ الذي فيها، فلم تُحذف: %s" % (getattr(ex, "strerror", None) or ex))
    return dst


def env_put_away(env, title):
    """الحفظ أولاً، ثم البيئة إلى السلة. يعيد ما تعيده storage_put_away."""
    import shutil
    saved = env_save_out(env)
    to = storage_put_away(env, title)
    if not to and saved and all(os.path.isfile(os.path.join(env_prefix(env), r)) for r in _env_walk(saved) if r != SAVE_OWNER):  # بقيت وحفظها فيها
        shutil.rmtree(saved, ignore_errors=True)
    return to


# ---------- عودة اللعبة ----------
def env_saved_for(env):
    """مجلد حفظ ينتظر هذه البيئة الجديدة، أو None: لاسمها نفسه، أو للعبة نفسها وكانت في مجلد لم يعد موجوداً."""
    name, kind = os.path.basename(env), os.path.basename(os.path.dirname(env))
    if name.startswith("_") or not os.path.isdir(SAVED_GAMES):
        return None
    root = next((e["path"] for e in lib_load() if e.get("path") and os.path.basename(builtin_game_prefix(e["path"])) == name), None)
    keys = (_env_keys(root, (lib_get(root) or {}).get("name")) | {tr_game_key(root)}) - {"game"} if root else set()
    got = []
    for n in os.listdir(SAVED_GAMES):
        d = os.path.join(SAVED_GAMES, n)
        try:
            with open(os.path.join(d, SAVE_OWNER), encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue
        same = m.get("env") == name
        mine = {m.get("key"), _name_key(m.get("name") or ""), _name_key(env_slug(m.get("env") or ""))}
        if m.get("root") == kind and not m.get("returned") and (same or keys & mine and not os.path.exists(m.get("path") or "")):
            got.append((same, m.get("t") or 0, d))
    return max(got)[2] if got else None


def env_save_in(prefix, saved):
    """يرجع الحفظ إلى بيئة جديدة لم تُشغَّل فيها اللعبة بعد. ملف موجود فيها يبقى (أنزلته المزامنة مثلاً). والمحفوظ لا يُحذف."""
    import filecmp
    import shutil
    src = os.path.join(saved, "drive_c")
    try:
        for rel in _env_walk(src) if os.path.isdir(src) else []:
            a, b = os.path.join(src, rel), os.path.join(prefix, "drive_c", rel)
            if os.path.lexists(b):
                continue
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copy2(a, b + ".arabizer")
            if not filecmp.cmp(a, b + ".arabizer", shallow=False):
                raise OSError("نسخة لا تطابق أصلها: %s" % rel)
            os.replace(b + ".arabizer", b)
        for n in ENV_REGS:
            r, t = os.path.join(saved, n), os.path.join(prefix, n)
            if not os.path.isfile(r):
                continue
            have, head = reg_parse(t)
            have_new = {k: v for k, v in reg_parse(r)[0].items() if k not in have}
            with open(t + ".arabizer", "w", encoding="latin-1", newline="") as f:
                f.write("".join(head) + "".join(h + "".join(body) for h, body in list(have.values()) + list(have_new.values())))
            os.replace(t + ".arabizer", t)
    except (OSError, shutil.Error, ValueError) as ex:
        raise SaveError("تعذر إرجاع حفظ اللعبة السابق، فلم تُشغَّل حتى لا تبدأ من الصفر. حفظها سليم في \u2068%s\u2069. السبب: %s" % (
            saved, getattr(ex, "strerror", None) or ex))


def env_saved_done(saved, env):
    """رجع الحفظ: لا يُعاد مرة ثانية، وتبقى نسخته."""
    p = os.path.join(saved, SAVE_OWNER)
    with open(p, encoding="utf-8") as f:
        m = json.load(f)
    _write_text(p, json.dumps(dict(m, returned=os.path.basename(env)), ensure_ascii=False))


def env_return_waits(root):
    """هل للعبة حفظ محفوظ ينتظر أول تشغيل؟ سؤال سريع: يُسأل قبل كل تشغيل."""
    wine, proton = [os.path.join(d, os.path.basename(builtin_game_prefix(root))) for d in env_roots()]
    return not os.path.isfile(os.path.join(wine, "system.reg")) and env_saved_for(wine) is not None or (
        not os.path.isfile(os.path.join(proton, "pfx", "user.reg")) or os.path.isfile(os.path.join(proton, "arabizer-return"))
    ) and env_saved_for(proton) is not None


def env_return_now(entry):
    """يجهّز بيئة اللعبة ويرجع حفظها قبل أول تشغيل. قد يأخذ دقيقة: يُستدعى في الخلفية. SaveError إن تعذر."""
    plan = plan_launch(entry)
    if plan["kind"] != "win" or plan["error"] or plan["needs"]:  # تعمل بطريقة أخرى، أو ينقصها ما يُثبَّت أولاً
        return
    if plan["runner"] == "proton":
        proton_ready(plan["tool"], entry["path"])
    elif plan["runner"] == "builtin":
        wine = (builtin_ready() or (None,))[0]
        wine_seed_prefix(builtin_game_prefix(entry["path"]), builtin_wine_for(entry, wine) or wine)


def proton_seed_prefix(env, run):
    """لعبة عادت ولها حفظ محفوظ: تُجهَّز بيئة Proton أولاً (run تشغّل أمراً داخلها)، ثم يرجع الحفظ، ثم يأتي أول تشغيل.
    العلامة: تجهيز انقطع في منتصفه يُكمل في المرة القادمة ولا يُعد بيئة مستعملة."""
    mark, pfx = os.path.join(env, "arabizer-return"), os.path.join(env, "pfx")
    if os.path.isfile(os.path.join(pfx, "user.reg")) and not os.path.isfile(mark):
        return False
    saved = env_saved_for(env)
    if not saved:
        return False
    _write_text(mark, os.path.basename(saved))
    run("wineboot")
    if not os.path.isfile(os.path.join(pfx, "user.reg")):
        raise SaveError("تعذر تجهيز بيئة اللعبة لإرجاع حفظها السابق، فلم تُشغَّل حتى لا تبدأ من الصفر. حفظها سليم في \u2068%s\u2069" % saved)
    env_save_in(pfx, saved)
    env_saved_done(saved, env)
    os.remove(mark)
    return True
