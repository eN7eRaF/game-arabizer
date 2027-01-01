# @arabizer-part indent=0
# ================= التخزين: النسخ المكررة والمحفوظة التي يقررها اللاعب، وإلى أين تذهب (السلة، أو مجلد على القرص نفسه) =================
KEPT_DAYS = 30
KEPT_LIST = os.path.join(CACHE_DIR, "kept_trash.json")
KEPT_DIR = "Game Arabizer Trash"  # على بطاقة أو قرص بلا سلة؛ اسم ظاهر يجده اللاعب ويسترجع منه
DUP_LEAST = 50 << 20  # نسخة أصغر من هذا لا تستحق قراراً


# ---------- قرص خارجي أو بطاقة ذاكرة بلا سلة ----------
def volume_top(path):
    """أعلى مجلد على القرص الذي فيه المسار."""
    p = os.path.realpath(path)
    while not os.path.ismount(p) and os.path.dirname(p) != p:
        p = os.path.dirname(p)
    return p


def kept_load():
    try:
        with open(KEPT_LIST, encoding="utf-8") as f:
            return [x for x in json.load(f) if isinstance(x, dict) and x.get("path")]
    except (OSError, ValueError, TypeError):
        return []


def kept_save(items):
    _write_text(KEPT_LIST + ".tmp", json.dumps(items, ensure_ascii=False))
    os.replace(KEPT_LIST + ".tmp", KEPT_LIST)


def storage_put_away(path, name):
    """ينقل إلى سلة المحذوفات، وإن لم تكن للقرص الخارجي سلة فإلى مجلد عليه نفسه (ولا ننسخه إلى قرص الجهاز).
    يعيد "trash"، أو مسار المجلد الذي حُفظ فيه، أو None إن تعذر الاثنان فبقي مكانه."""
    if not move_to_trash(path) and not os.path.exists(path):
        return "trash"
    top = volume_top(path)
    if not os.path.exists(path) or top == volume_top(os.path.expanduser("~")):
        return None
    d = os.path.join(top, KEPT_DIR, time.strftime("%Y-%m-%d %H%M%S"))
    try:
        os.makedirs(d, exist_ok=True)
        to = os.path.join(d, os.path.basename(path))
        kept_save(kept_load() + [{"path": to, "from": path, "name": name, "t": time.time()}])  # السجل أولاً: لا يُنسى ما نُقل
        os.replace(path, to)
    except OSError as ex:
        _diag("put away %s: %r" % (path, ex))
        return None
    return d


def kept_old():
    """ما مضى على حفظه 30 يوماً: يُعرض على اللاعب ليحذفه نهائياً. وما استرجعه يخرج من السجل. قرص غير موصول ينتظر."""
    items = kept_load()
    keep = [x for x in items if os.path.exists(x["path"]) or not os.path.isdir(os.path.dirname(os.path.dirname(x["path"])))]
    if len(keep) != len(items):
        kept_save(keep)
    return [x for x in keep if os.path.exists(x["path"]) and time.time() - float(x.get("t") or 0) > KEPT_DAYS * 86400]


# ---------- ملفات الألعاب المضغوطة ----------
def archives_done():
    """{مجلد الملف المضغوط: (اسم اللعبة، لماذا يُعرض)}: لعبة ثُبّتت منه، أو متروك لا يعرفه سجل التنزيلات."""
    jobs = dl_jobs()
    open_ = {dl_archive_dir(j["store"], j["title"]) for j in jobs if j.get("status") != "done"}
    out = {}
    for j in jobs:
        d = dl_archive_dir(j["store"], j["title"])
        if d not in open_ and j.get("status") == "done":
            out[d] = (j["title"], STORAGE_CLEAN["archives"][1])
    for store in ("gog", "epic", "itch", "amazon", "f95", "steam", "patch"):
        root = os.path.join(store_games_dir(store), "_archives")
        for n in sorted(os.listdir(root)) if os.path.isdir(root) else []:
            d = os.path.join(root, n)
            if d in out or d in open_ or not os.path.isdir(d) or any(f.lower().endswith(_PARTIAL) for f in _disk_files(d)):
                continue  # فيه جزء لم يكتمل: قد يُستأنف
            out[d] = (n, "متروك: لا تنزيل بهذا الاسم في البرنامج. بعد حذفه تحتاجه إعادة التثبيت تنزيلاً جديداً")
    return out


# ---------- نسخة باتش مركّب ----------
def patch_copies_spare():
    """{ملف نسخة الباتش: (اللعبة، اسم الباتش)} لباتش مركّب الآن في لعبة موجودة. غير المركّب يلزم لإعادة تركيبه، فلا يُعرض."""
    out = {}
    for e in lib_load():
        p = e.get("path") or ""
        if p and os.path.isdir(p) and os.path.isdir(patch_copy_dir(p)):
            for m, on in patch_copies(p):
                if on and m.get("sample"):
                    out[os.path.join(patch_copy_dir(p), m["zip"])] = (e.get("name") or m.get("game") or "", m.get("name") or "")
                else:
                    out.pop(os.path.join(patch_copy_dir(p), m["zip"]), None)
    return out


# ---------- نسخة ثانية من اللعبة داخل بيئتها (تركها مثبّتها) ----------
def _game_rows(root):
    """{المسار داخل المجلد: حجمه}."""
    out = {}
    for f in _disk_files(root):
        try:
            out[os.path.relpath(f, root)] = os.path.getsize(f)
        except OSError:
            pass
    return out


def _dup_roots(drive, rows):
    """مجلدات داخل القرص C الوهمي فيها أكبر ملفات اللعبة بمساراتها نفسها."""
    big = sorted(rows, key=lambda r: -rows[r])[:5]
    want, out = {os.path.basename(r).lower() for r in big}, set()
    for dp, ds, fs in os.walk(drive):
        if dp == drive:
            ds[:] = [d for d in ds if d.lower() != "windows"]
        ds[:] = [d for d in ds if not os.path.islink(os.path.join(dp, d))]
        for f in fs:
            if f.lower() in want:
                p = os.path.join(dp, f)
                for r in big:
                    if p.endswith(os.sep + r) and os.path.getsize(p) == rows[r]:
                        out.add(p[:-len(r) - 1])
    return sorted(out)


def _dup_pieces(d, rel, rows):
    """أكبر مجلدات وملفات كل ما فيها موجود في مجلد اللعبة بالحجم نفسه: (هل كله مكرر، القطع)."""
    parts, whole = [], True
    for n in sorted(os.listdir(d)):
        p, r = os.path.join(d, n), os.path.join(rel, n) if rel else n
        if os.path.islink(p):
            whole = False
        elif os.path.isdir(p):
            all_, got = _dup_pieces(p, r, rows)
            whole, parts = whole and all_, parts + ([p] if all_ else got)
        elif rows.get(r) == os.path.getsize(p):
            parts.append(p)
        else:
            whole = False
    return whole and bool(parts), parts


def env_duplicates(stop=None):
    """[(اسم اللعبة، مجلد اللعبة، جذر النسخة، [قطعها المطابقة])]. ما ليس في مجلد اللعبة أو يختلف عنه (حفظ، إعدادات) يبقى مكانه."""
    lib, out = [e for e in lib_load() if e.get("path")], []
    used = [os.path.realpath(x) for e in lib for x in (e["path"], e.get("exe")) if x]
    for e in lib:
        storage_breathe(stop)
        if stop is not None and stop():
            break
        root = e["path"]
        drives = [os.path.join(builtin_game_prefix(root), "drive_c"),
                  os.path.join(CACHE_DIR, "proton", os.path.basename(builtin_game_prefix(root)), "pfx", "drive_c")]
        drives = [d for d in drives if os.path.isdir(d) and not any(u.startswith(os.path.realpath(d) + os.sep) for u in used)]
        if not drives or not os.path.isdir(root):  # لعبة تعمل من داخل البيئة: هي الأصل لا نسخة
            continue
        rows = _game_rows(root)
        for drive in drives:
            for d in _dup_roots(drive, rows):
                if os.path.realpath(d) == os.path.realpath(drive):
                    continue
                _all, parts = _dup_pieces(d, "", rows)
                parts = [p for p in parts if sum(os.path.getsize(f) for f in _disk_files(p)) >= 1 << 20]  # الصغير لا يستحق نقلاً
                if disk_freed([r for p in parts for r in disk_rows(p, stop)]) >= DUP_LEAST:
                    out.append((e.get("name") or os.path.basename(root), root, d, parts))
    return out


def dup_same(piece, d, root):
    """هل كل ملف في القطعة مطابق لملف اللعبة بايتاً ببايت؟ يُسأل لحظة الحذف."""
    import filecmp
    try:
        return all(filecmp.cmp(f, os.path.join(root, os.path.relpath(f, d)), shallow=False) for f in _disk_files(piece))
    except OSError:
        return False


def dup_clean(paths, info):
    """ينقل القطع المطابقة فعلاً إلى السلة. يعيد حجم ما نُقل."""
    done = 0
    for name, root, d, parts in env_duplicates():
        for p in parts if d in paths else []:
            if not dup_same(p, d, root):
                continue
            n = disk_freed(disk_rows(p))
            to = storage_put_away(p, name)
            if to:
                done += n
                if to != "trash":
                    info["kept"] = to
    return done


# ---------- بنود «يحتاج قرارك» ----------
def storage_ask_items(stop=None, kinds=None):
    """كل ما لا يعود وحده، بنداً بنداً: [{"kind"، "path"، "name"، "why"، "size"}]. kinds: هذه الأنواع وحدها."""
    got, iso = [], "\u2068%s\u2069"
    want = lambda k: (kinds is None or k in kinds) and not (stop is not None and stop())  # noqa: E731
    if want("archives"):
        got += [("archives", d, iso % name + ": ملف اللعبة المضغوط", why, [d]) for d, (name, why) in archives_done().items()]
    if want("orphans"):
        got += [("orphans", d, iso % (patch_copies_game(d) or os.path.basename(d)) + ": نسخة الباتش", STORAGE_CLEAN["orphans"][1], [d])
                for d in storage_orphan_patch_copies()]
    if want("patches"):
        got += [("patches", f, "%s: نسخة الباتش %s" % (iso % game, iso % patch), STORAGE_CLEAN["patches"][1], [f])
                for f, (game, patch) in patch_copies_spare().items()]
    if want("dupes"):
        got += [("dupes", d, iso % name + ": نسخة ثانية داخل بيئتها", STORAGE_CLEAN["dupes"][1], parts)
                for name, _root, d, parts in env_duplicates(stop)]
    if want("kept"):
        got += [("kept", x["path"], "%s: محفوظ في %s" % (iso % x.get("name"), iso % KEPT_DIR),
                 "نُقل إلى هنا قبل أكثر من %d يوماً لأن القرص بلا سلة. الحذف الآن نهائي" % KEPT_DAYS, [x["path"]]) for x in kept_old()]
    envs = storage_env_items(stop) if want("envs") else []
    out = envs + [{"kind": k, "path": p, "name": name, "why": why, "size": disk_freed([r for x in ps for r in disk_rows(x, stop)])}
           for k, p, name, why, ps in got]
    return [x for x in out if x["size"]]


def storage_clean_ask(x, info):
    """ينقل بنداً واحداً اختاره اللاعب إلى السلة (أو يحذف المحفوظ القديم نهائياً). يعيد حجم ما ذهب."""
    import shutil
    p = x["path"]
    if x["kind"] == "dupes":
        return dup_clean([p], info)
    if x["kind"] == "kept":
        shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else os.remove(p)
        kept_old()  # يُخرجه من السجل
        for d in (os.path.dirname(p), os.path.dirname(os.path.dirname(p))):
            try:
                os.rmdir(d)  # الفارغ فقط
            except OSError:
                break
        return 0 if os.path.exists(p) else x["size"]
    to = (env_put_away if x["kind"] == "envs" else storage_put_away)(p, x["name"])
    if to and to != "trash":
        info["kept"] = to
    return x["size"] if to else 0
