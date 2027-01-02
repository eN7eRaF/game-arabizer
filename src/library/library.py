# @arabizer-part indent=0
# ---------------- مكتبة الألعاب ----------------
def _lib_key(path):
    """مفتاح المجلد الحقيقي: ستيم دك يصل للمجلد نفسه بمسارين (‎~/.steam/steam‎ رابط إلى ‎~/.local/share/Steam‎،
    وبطاقة الذاكرة ‎/run/media/mmcblk0p1‎ و ‎/run/media/deck/<الاسم>‎)."""
    try:
        return os.path.normcase(os.path.realpath(path))
    except (OSError, ValueError):
        return os.path.normcase(os.path.abspath(path))


def _lib_merge(cur, e):
    """نُبقي الأقدم (فيه تاريخ التعريب ومساره) ونكمل ناقصه من الأحدث."""
    a, b = (cur, e) if (cur.get("added") or 0) <= (e.get("added") or 0) else (e, cur)
    m = dict(b)
    m.update({x: y for x, y in a.items() if y not in (None, "", 0) or x not in m})
    for f in ("total", "done"):
        m[f] = max(a.get(f) or 0, b.get(f) or 0)
    if a.get("installed_at") or b.get("installed_at"):
        m["installed_at"] = max(a.get("installed_at") or 0, b.get("installed_at") or 0)
    if a.get("moved_from") and a.get("name") == os.path.basename(a["moved_from"]) and b.get("name"):
        m["name"] = b["name"]  # الاسم القديم كان اسم المجلد القديم: نأخذ الجديد
    return m


def _lib_dedupe(items):
    """يدمج المدخلات المكررة لنفس اللعبة: نفس المجلد بمسارين أو أكثر (نقل اللعبة، روابط ستيم دك)، ومجلد Data
    الذي أضافته إصدارات قديمة لألعاب WOLF مع مجلد اللعبة نفسها (نفس appid) ← لعبة واحدة بمسار مجلدها."""
    seen, out = {}, []
    for e in items:
        k = _lib_key(e["path"]) if e.get("path") else None
        if not k or k not in seen:
            if k:
                seen[k] = len(out)
            out.append(e)
            continue
        out[seen[k]] = _lib_merge(out[seen[k]], e)
    drop = set()
    for i, e in enumerate(out):
        if not e.get("path"):
            continue
        j = seen.get(os.path.dirname(_lib_key(e["path"])))
        if j is None or j == i or j in drop:
            continue
        up = out[j]
        same = (e.get("appid") and str(e.get("appid")) == str(up.get("appid") or "")) or \
            (not e.get("appid") and not up.get("appid") and e.get("name") and e.get("name") == up.get("name"))
        if same:
            m = _lib_merge(up, e)
            m["path"] = up["path"]
            out[j] = m
            drop.add(i)
    return [e for i, e in enumerate(out) if i not in drop]


_LIB_CACHE = [None, None]  # (mtime_ns، الحجم) ← المكتبة المقروءة


def lib_load():
    """المكتبة من library.json. تُقرأ مرة لكل تعديل للملف: الواجهة تطلبها مع كل تقدّم في التعريب
    (Futa Concoction: الواجهة توقفت 7 ثوانٍ في lib_load أثناء التعريب)."""
    import copy
    try:
        st = os.stat(LIB_PATH)
        if _LIB_CACHE[0] != (st.st_mtime_ns, st.st_size):
            with _LIB_LOCK:  # لا قراءة أثناء الحفظ: ويندوز يرفض استبدال ملف مفتوح، والذاكرة قد تأخذ نسخة قديمة بتوقيع جديد
                st = os.stat(LIB_PATH)
                sig = (st.st_mtime_ns, st.st_size)
                if _LIB_CACHE[0] != sig:
                    with open(LIB_PATH, encoding="utf-8") as f:
                        _LIB_CACHE[1] = _lib_dedupe(json.load(f))
                    _LIB_CACHE[0] = sig
        return copy.deepcopy(_LIB_CACHE[1])
    except Exception:  # noqa
        _LIB_CACHE[0] = None
        return []


_LIB_LOCK = threading.RLock()  # خيوط الخلفية (الصور، التعريب، الفك) تعدّل المكتبة مع الواجهة في الوقت نفسه


def _lib_step(f):
    """قراءة المكتبة ثم تعديلها ثم حفظها خطوة واحدة: بلا هذا يكتب خيط خلفية نسخة قديمة فوق تعديل وصل بينهما."""
    import functools

    @functools.wraps(f)
    def locked(*a, **k):
        with _LIB_LOCK:
            return f(*a, **k)
    return locked


def lib_save(items):
    with _LIB_LOCK:
        _lib_save(items)


def replace_busy(tmp, path):
    """os.replace، ويعيد المحاولة نصف ثانية: ويندوز يرفض استبدال ملف مفتوح لحظتها (خيط يقرؤه، الحماية، المزامنة)،
    وكان ما يُحفظ يضيع."""
    for i in range(12):
        try:
            return os.replace(tmp, path)
        except PermissionError:
            if i == 11:
                raise
            time.sleep(0.05)


def _lib_save(items):
    _LIB_CACHE[0] = None
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        data = json.dumps(items, ensure_ascii=False, indent=1)
        with open(LIB_PATH + ".tmp", "w", encoding="utf-8") as f:
            f.write(data)
        replace_busy(LIB_PATH + ".tmp", LIB_PATH)
    except Exception as ex:  # noqa
        print("lib_save: لم تُحفظ المكتبة: %r" % (ex,))


# ---------------- تتبّع الألعاب التي تُنقل يدوياً ----------------
GAME_MARK = ".arabizer_id"


def game_mark(root, gid=None):
    """يقرأ بصمة اللعبة المخفية في مجلدها، أو يكتبها إن أُعطيت."""
    fp = os.path.join(root, GAME_MARK)
    if gid:
        try:
            with open(fp, "w", encoding="utf-8") as f:
                f.write(gid)
            return gid
        except OSError:
            return None
    try:
        return open(fp, encoding="utf-8").read().strip() or None
    except OSError:
        return None


def lib_repair_content_roots():
    """إصلاح لمرة: ألعاب عُرّبت في مجلد محتوى أعمق (مثل Tales of Androgyny قبل 5.77) وبقيت في المكتبة «غير
    معرّبة»: إن وُجدت ذاكرة ترجمة عربية في مجلد المحتوى نسجّل العدد على اللعبة الأصلية. يرجع عدد المُصلَح."""
    fixed = 0
    for e in lib_load():
        p = e.get("path")
        if (e.get("total") or 0) or e.get("restored") or not p or not os.path.isdir(p):
            continue
        try:
            info = detect_game(p)
            root = os.path.abspath(info.get("root") or p)
            if root == os.path.abspath(p) or not info.get("engine"):
                continue
            mf = tr_memory_path(root)
            if not mf or not os.path.isfile(mf):
                continue
            mem = tr_load(mf)
            n = sum(1 for v in mem.values() if isinstance(v, str) and has_arabic(v))
            if n:
                lib_update(info, len(mem), n, at=os.path.getmtime(mf))
                fixed += 1
        except Exception:  # noqa
            continue
    return fixed


@_lib_step
def lib_ensure_marks():
    """يعطي كل لعبة موجودة في المكتبة بصمة (إن لم تكن لها)، كي نجدها إن نُقلت."""
    import uuid
    items, changed = lib_load(), False
    for e in items:
        r = e.get("path")
        if not r or not os.path.isdir(r):
            continue
        have = game_mark(r)
        if have and e.get("gid") == have:
            continue
        if have and not e.get("gid"):
            e["gid"] = have
        else:
            gid = e.get("gid") or uuid.uuid4().hex[:16]
            if game_mark(r, gid):
                e["gid"] = gid
        changed = True
    if changed:
        lib_save(items)


def _hash12(path):
    import hashlib
    return hashlib.md5(os.path.abspath(path).encode("utf-8")).hexdigest()[:12]


_KEYED_FILES = re.compile(r"(?i)\.(qsp|gam|exe|nw|love|zip|pck|pak|asar|dat)$")  # ملف لعبة تُسمّى بيانات البرنامج بمساره


def _moved_pairs(old, new, depth=4):
    """مجلدات اللعبة وملفات تشغيلها بمكانيها القديم والجديد: [(قديم، جديد، مجلد؟)]. بيانات البرنامج مسمّاة بمسار مجلد
    اللعبة، أو مجلد فرعي فيها (www، game…)، أو ملف تشغيل منها. الصور والأصوات لا تُجمع: هي بالآلاف ولا بيانات باسمها."""
    pairs, queue = [(old, new, True)], [(old, new, 1)]
    for o, n, lv in queue:
        try:
            with os.scandir(n) as it:
                ents = list(it)
        except OSError:
            continue
        for x in ents:
            isd = x.is_dir(follow_symlinks=False)
            if x.name.startswith(".") or x.name in (BACKUP_DIR, "_arabizer_work") or not (isd or _KEYED_FILES.search(x.name)):
                continue
            pairs.append((os.path.join(o, x.name), x.path, isd))
            if isd and lv < depth:
                queue.append((os.path.join(o, x.name), x.path, lv + 1))
    return pairs


# مجلدات البيانات المسمّاة بمسار اللعبة: بصمة المسار (ومعها لاحقة، أو قبلها qnav_)، أو «اسم المجلد-بصمة»
GAME_KEYED_DIRS = ("memories", "drafts", "flags", "refused", "split", "names", "manual", "nwjs_profiles", "qnav_saves", "patches",
                   "wine-games", "proton", "renpyweb", "love_games", "nw_apps")


def _keyed_renamer(old, new):
    """دالة: اسم بيانات اللعبة في مجلد البرنامج وهي في old ← اسمها وهي في new، أو None لما ليس لها."""
    import hashlib
    md5, sha = {}, {}
    for a, b, isd in _moved_pairs(old, new):
        md5[_hash12(a)] = _hash12(b)
        base = os.path.basename((b if isd else os.path.dirname(b)).rstrip("/"))
        sha[hashlib.sha1(a.encode("utf-8")).hexdigest()[:8]] = "%s-%s" % (
            re.sub(r"[^\w.-]+", "_", base)[:40] or "game", hashlib.sha1(b.encode("utf-8")).hexdigest()[:8])

    def to(n):
        m = re.match(r"(?s)(qnav_)?([0-9a-f]{12})(.*)$", n)
        s = re.match(r"(?s).+-([0-9a-f]{8})(\.\w+)?$", n)
        if m and m.group(2) in md5:
            return (m.group(1) or "") + md5[m.group(2)] + m.group(3)
        return sha[s.group(1)] + (s.group(2) or "") if s and s.group(1) in sha else None
    return to


def move_game_data(old, new):
    """يعيد تسمية بيانات اللعبة في مجلد البرنامج بعد نقلها: الترجمات، وبيئة Windows وحفظها، وملف المتصفح، وأصول الباتش.
    ما كان للمكان الجديد من قبل لا يُستبدل. يعيد عدد ما انتقل."""
    name, moved = _keyed_renamer(old, new), 0
    for sub in GAME_KEYED_DIRS:
        d = os.path.join(CACHE_DIR, sub)
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            to = name(n)
            if to and to != n and not os.path.exists(os.path.join(d, to)):
                try:
                    os.replace(os.path.join(d, n), os.path.join(d, to))
                    moved += 1
                except OSError:
                    pass
    return moved


# بيانات في مجلد البرنامج قد يكون فيها حفظ اللعبة: تُنسخ للنسخة الجديدة، وتبقى للقديمة ما دامت موجودة
GAME_SAVE_KEYED = ("wine-games", "proton", "qnav_saves", "nwjs_profiles")


def copy_game_envs(old, new, log=print):
    """ينسخ بيئة Windows وملف المتصفح للنسخة الجديدة: كثير من الألعاب تحفظ فيها (AppData والسجل) لا في مجلدها.
    بيئة للنسخة الجديدة فيها شيء لا تُمس. يعيد (كم نُسخ، أسباب ما تعذر)."""
    import shutil
    name, n, bad = _keyed_renamer(os.path.abspath(old), os.path.abspath(new)), 0, []
    for sub in GAME_SAVE_KEYED:
        d = os.path.join(CACHE_DIR, sub)
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for x in names:
            src, to = os.path.join(d, x), name(x)
            if not to or to == x or x.endswith((".copy", ".seed")) or not os.path.isdir(src) or not os.listdir(src):  # الأخيران بقايا نسخ انقطع
                continue
            dst = os.path.join(d, to)
            tmp = dst + ".copy"
            try:
                if os.path.isdir(dst) and os.listdir(dst):
                    raise OSError(17, "للنسخة الجديدة بيئة مستعملة من قبل")
                tree_clone(src, tmp)
                if os.path.isdir(dst):  # مجلد فارغ
                    os.rmdir(dst)
                os.replace(tmp, dst)
                n += 1
            except (OSError, shutil.Error) as ex:
                shutil.rmtree(tmp, True)
                bad.append(str(ex.strerror or ex)[:200])
                log("تعذر نسخ بيئة اللعبة %s: %s" % (x, ex))
    return n, bad


@_lib_step
def lib_heal_moved():
    """ألعاب نُقلت بإصدار سابق لم ينقل بيئتها وأصول باتشها: تُنقل الآن مرة واحدة. يعيد عدد ما انتقل."""
    items, n, changed = lib_load(), 0, False
    paths = {os.path.abspath(e.get("path") or "") for e in items}
    for e in items:
        old, new = e.get("moved_from"), e.get("path")
        if not old or not new or e.get("moved_done") == old or not os.path.isdir(new):
            continue
        if os.path.exists(old) or os.path.abspath(old) in paths:
            continue  # في المكان القديم لعبة الآن: بياناته لها. يُعاد الفحص إن خلا
        n += move_game_data(os.path.abspath(old), os.path.abspath(new))
        e["moved_done"] = old
        changed = True
    if changed:
        lib_save(items)
    return n


def migrate_game_path(old, new):
    """ينقل كل ما يرتبط بمسار اللعبة القديم إلى الجديد: المكتبة، وبياناتها في مجلد البرنامج (move_game_data)، والأغلفة.
    (النسخة الاحتياطية للأصل داخل مجلد اللعبة فتنتقل معها.)"""
    old, new = os.path.abspath(old), os.path.abspath(new)
    moved = move_game_data(old, new)
    ho, hn = _hash12(old), _hash12(new)
    try:
        for n in os.listdir(COVER_DIR):
            if n.startswith(ho):
                try:
                    os.replace(os.path.join(COVER_DIR, n), os.path.join(COVER_DIR, hn + n[len(ho):]))
                except OSError:
                    pass
    except OSError:
        pass

    def fix(v):
        if isinstance(v, str) and (v == old or v.startswith(old + os.sep)):
            return new + v[len(old):]
        if isinstance(v, list):
            return [fix(x) for x in v]
        if isinstance(v, dict):
            return {k: fix(x) for k, x in v.items()}
        return v
    with _LIB_LOCK:  # المكتبة وحدها، لا نقل الملفات فوقها
        items = lib_load()
        for i, e in enumerate(items):
            if os.path.abspath(e.get("path", "")) == old:
                items[i] = fix(e)
                items[i]["path"] = new
                items[i]["moved_from"] = items[i]["moved_done"] = old
        lib_save(items)
    return moved


def _search_roots(old):
    """أماكن البحث عن لعبة نُقلت: ما فوق مكانها القديم، ثم مجلدات الألعاب المعتادة."""
    roots, home = [], os.path.expanduser("~")
    p = os.path.dirname(os.path.abspath(old))
    for _i in range(3):
        if os.path.isdir(p) and p not in roots and p != home and len(p) > 1:
            roots.append(p)
        p = os.path.dirname(p)
    # (لا نفتش Downloads/Desktop/Documents إلا إن كانت اللعبة فيها: الماك يطلب إذناً لها)
    for d in ("Games", "Applications", "Library/Application Support/itch/apps"):
        q = os.path.join(home, d)
        if os.path.isdir(q) and q not in roots:
            roots.append(q)
    return roots


def find_moved_games(stop=None):
    """يبحث عن ألعاب المكتبة المفقودة ببصمتها (أو باسم مجلدها). يعيد [(القديم، الجديد)]."""
    lost = [e for e in lib_load() if e.get("path") and not os.path.exists(e["path"]) and not e.get("restored_gone")]
    if not lost:
        return []
    want_id = {e["gid"]: e["path"] for e in lost if e.get("gid")}
    want_name = {}
    for e in lost:
        want_name.setdefault(os.path.basename(os.path.abspath(e["path"])), []).append(e["path"])
    found, roots = {}, []
    for e in lost:
        for r in _search_roots(e["path"]):
            if r not in roots:
                roots.append(r)
    skip = {"node_modules", ".git", "Contents", "www", "game", "data", "Data", "img", "audio", "pic", "mp3",
            "movies", "Graphics", "Audio", "js", "css", "fonts", "renpy", "lib"}
    for r in roots:
        base_depth = r.rstrip(os.sep).count(os.sep)
        for dp, dns, fns in os.walk(r):
            if stop and stop.is_set():
                return []
            depth = dp.count(os.sep) - base_depth
            if GAME_MARK in fns:
                gid = game_mark(dp)
                if gid in want_id and want_id[gid] not in found:
                    found[want_id[gid]] = dp
            nm = os.path.basename(dp)
            if nm in want_name and dp not in found.values():
                for o in want_name[nm]:
                    # بالاسم فقط إن لم تكن لها بصمة، وكان المجلد لعبة فعلاً
                    if o not in found and not next((x for x in lost if x["path"] == o and x.get("gid")), None):
                        found[o] = dp
                        break
            dns[:] = [d for d in dns if not d.startswith((".", "_")) and d not in skip
                      and not d.endswith(".app")] if depth < 4 else []
            if len(found) == len(lost):
                break
    return list(found.items())


def game_name(root):
    n = os.path.basename(os.path.abspath(root).rstrip("/\\"))
    return clean_game_name(n[:-4] if n.endswith(".app") else n)


def _lib_owner(root, items):
    """اللعبة في المكتبة التي يقع «root» داخلها (مجلد المحتوى أعمق من مجلد اللعبة، مثل
    «Tales of Androgyny/Tales Of Androgyny Win64»): مسارها، أو None. لا نأخذ مجلداً أعلى إلا إذا كان
    فحصه يدلّ على نفس المجلد، فلا تختلط لعبة داخل مجلد حزمة بالحزمة نفسها."""
    best = None
    for x in items:
        xp = os.path.abspath(x.get("path", "") or "")
        if not xp or xp == root or not root.startswith(xp.rstrip(os.sep) + os.sep):
            continue
        if root[len(xp):].strip(os.sep).count(os.sep) > 2:
            continue
        try:
            if os.path.abspath(detect_game(xp).get("root") or xp) != root:
                continue
        except Exception:  # noqa
            continue
        if best is None or len(xp) > len(best):
            best = xp
    return best


def same_dir(a, b):
    """نفس المجلد ولو بمسارين (رابط رمزي؛ بطاقة ذاكرة ستيم دك: ‎/run/media/mmcblk0p1‎ و ‎/run/media/deck/<الاسم>‎)."""
    if not a or not b:
        return False
    if os.path.abspath(a) == os.path.abspath(b):
        return True
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except OSError:
        return False


# ---------------- وقت التثبيت ووقت اكتمال التعريب ----------------
# installed_at: حين انتهى تثبيتها. 0 = لا نعرفه (لا نخمّن). غير «added»، وهو وقت دخولها المكتبة: لعبة قديمة يجدها
# البرنامج اليوم لم تُثبَّت اليوم. arabized_at: أول اكتمال لتعريبها. غير «updated»، وهو يتغير مع كل تعريب ولو كان ناقصاً.
def lib_arabized(e):
    """اكتمل تعريبها، بالحد نفسه الذي تكتب به بطاقتها «معرّبة»."""
    total = e.get("total") or 0
    return bool(total and (e.get("done") or 0) * 100 // total >= 99 and not e.get("restored"))


def folder_birth(path):
    """وقت إنشاء المجلد، أو None إن كان النظام لا يعطيه (لينكس)."""
    try:
        st = os.stat(path)
    except (OSError, ValueError):
        return None
    t = getattr(st, "st_birthtime", None) or (st.st_ctime if os.name == "nt" else None)
    return t if t and 1e9 < t <= time.time() + 60 else None


def _install_guess(path, added):
    """وقت تثبيت لعبة لم يثبّتها البرنامج أمامنا: إنشاء مجلدها. مجلد أحدث من دخولها المكتبة نُسخ أو نُقل: لا نعرف."""
    t = folder_birth(path)
    return t if t and t <= added + 86400 else 0


def lib_installed(path):
    """انتهى تثبيت اللعبة الآن: وقته، وزر «عرّب الآن» على بطاقتها."""
    lib_set(path, dl_fresh=True, installed_at=time.time())


@_lib_step
def lib_fill_times():
    """يكمل الوقتين لألعاب أُضيفت قبل حفظهما. ما على قرص غير موصول ينتظر عودته. يعيد True إن غيّر شيئاً."""
    items, ch = lib_load(), False
    for e in items:
        if "installed_at" not in e and os.path.isdir(e.get("path") or ""):
            e["installed_at"] = _install_guess(e["path"], e.get("added") or 0)
            ch = True
        if not e.get("arabized_at") and e.get("updated") and lib_arabized(e):
            e["arabized_at"] = e["updated"]  # أقرب ما حُفظ
            ch = True
    if ch:
        lib_save(items)
    return ch


@_lib_step
def lib_update(info, total, done, at=None):
    """نتيجة تعريب اللعبة. at: وقت التعريب إن لم يكن الآن (إصلاح سجل قديم)."""
    root = croot = os.path.abspath(info["root"])  # croot: مجلد المحتوى الذي عُرّب فعلاً
    old = {}
    items = []
    loaded = lib_load()
    owner = _lib_owner(root, loaded)  # المكتبة فيها مجلد اللعبة الأعلى: نحدّثه هو بدل إنشاء لعبة ثانية
    child = {}
    for x in loaded:
        xp = os.path.abspath(x.get("path", ""))
        if owner and xp == owner:
            old = x
        elif xp == root or same_dir(xp, root):
            if owner:
                child = x  # نسخة قديمة أُنشئت لمجلد المحتوى: تُدمج في اللعبة الأصلية
            else:
                old = dict(x, **old) if old else x  # نسختان لنفس المجلد بمسارين: تُدمجان في لعبة واحدة
        else:
            items.append(x)
    if owner:
        old = dict(child, **old)
        root = owner
    ent = dict(old)  # نحافظ على الغلاف وملف التشغيل ووقت اللعب
    if old.get("restored"):  # أُزيل تعريبها: اكتماله من جديد وقت جديد
        ent.pop("arabized_at", None)
    elif not old.get("arabized_at") and lib_arabized(old):
        ent["arabized_at"] = old.get("updated")
    if not ent.get("name"):
        appid, sname = steam_info(root)
        ent["name"] = sname or game_name(root)
        if appid:
            ent["appid"] = appid
    ent.update({"path": root, "engine": info["engine"], "label": info["label"], "total": total, "done": done,
                "date": time.strftime("%Y-%m-%d %H:%M"), "updated": time.time()})
    ent.setdefault("added", time.time())
    ent.setdefault("installed_at", _install_guess(root, ent["added"]))
    if not old and info["engine"] == "rpgmaker":  # لعبة جديدة: تُرجمت بكلمات القرابة من البداية
        try:
            ent["actor_words"] = {str(k): v for k, v in actor_words(root).items()}
        except Exception:  # noqa
            pass
    ent.pop("restored", None)  # عُرّبت من جديد
    if not ent.get("arabized_at") and lib_arabized(ent):
        ent["arabized_at"] = at or ent["updated"]
    if not ent.get("gid"):
        import uuid
        ent["gid"] = game_mark(root) or uuid.uuid4().hex[:16]
    if game_mark(root) != ent["gid"]:
        game_mark(root, ent["gid"])
    ent.pop("outdated", None)
    items.insert(0, ent)
    lib_save(items)
    if ent.get("live_tr") is False:
        try:
            live_apply_flag(croot)
        except Exception:  # noqa
            pass
    try:
        update_fp_save(croot)
    except Exception:  # noqa
        pass


# ---------------- اكتشاف تحديث اللعبة بعد تعريبها ----------------
# بعد كل تعريب نحفظ «بصمة» الملفات التي كتبناها + أكبر ملفات اللعبة. إن تغيّرت لاحقاً فقد حدّثها Steam / itch / المستخدم:
# الملفات الجديدة تصير هي «الأصل» (بدل النسخة الاحتياطية القديمة) ويُعاد التعريب من الذاكرة.
FP_NAME = "fingerprint.json"


def _fp_stat(path):
    try:
        st = os.stat(path)
        return [st.st_size, int(st.st_mtime)]
    except OSError:
        return None


def _fp_ours(rel):
    """ملف وضعناه نحن: إضافة تكتب وهي تعمل مع اللعبة (BepInEx، ArabizerLive)، أو ملف نحدّثه مع كل إصدار من البرنامج
    (zz_arabizer.rpy، arabizer_ar.json، الخطوط). ليس من ملفات اللعبة، وتغيّره ليس تحديثاً لها."""
    parts = rel.replace("\\", "/").split("/")
    return parts[0] == "BepInEx" or UE_LIVE_MOD in parts or "arabizer" in parts[-1].lower()


def update_fp_save(root):
    root = os.path.abspath(root)
    b = os.path.join(root, BACKUP_DIR)
    if not os.path.isdir(b):
        return
    files = {}
    for dp, dns, fns in os.walk(b):
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), b)
            st = _fp_stat(os.path.join(root, rel))
            if st and len(files) < 3000:
                files[rel] = st
    try:
        for rel in json.load(open(os.path.join(b, "installed.json"), encoding="utf-8")):
            st = _fp_stat(os.path.join(root, rel))
            if st and os.path.isfile(os.path.join(root, rel)):
                files[rel] = st
    except Exception:  # noqa
        pass
    files = {rel: st for rel, st in files.items() if not _fp_ours(rel)}
    big, n = [], 0
    skip_dirs = {BACKUP_DIR, "BepInEx", "_arabizer_qnav", ".git", "__MACOSX", "cache", "saves", "save", "logs",
                 "Logs", "__pycache__", "Saves", "tmp", "temp", "screenshots"}
    skip_ext = (".log", ".txt", ".rpyb", ".rpyc", ".sav", ".save", ".rvdata2.bak", ".bak", ".tmp", ".ini", ".cfg",
                ".json", ".dat", ".rmmzsave", ".rpgsave", ".lock", ".qsp.ver", ".ver")
    for dp, dns, fns in os.walk(root):
        depth = os.path.relpath(dp, root).count(os.sep)
        dns[:] = [d for d in dns if d not in skip_dirs and not d.startswith("_arabizer") and depth < 4]
        for fn in fns:
            n += 1
            rel = os.path.relpath(os.path.join(dp, fn), root)
            if rel in files or _fp_ours(rel) or fn.lower().endswith(skip_ext) or fn == "package.json" \
                    or fn.lower().startswith(("persistent", "output_log", "player")):
                continue
            st = _fp_stat(os.path.join(dp, fn))
            if st:
                big.append((st[0], rel, st))
        if n > 40000:
            break
    big.sort(reverse=True)
    sig = {rel: st for _, rel, st in big[:10]}
    try:
        _write_text(os.path.join(b, FP_NAME), json.dumps({"t": time.time(), "files": files, "sig": sig}))
    except Exception:  # noqa
        pass


def game_update_check(root):
    """هل تغيّرت ملفات اللعبة منذ آخر تعريب؟ يعيد None أو {"files": [...], "sig": bool, "fresh": bool, "newest": وقت آخر تغيير}."""
    root = os.path.abspath(root)
    try:
        fp = json.load(open(os.path.join(root, BACKUP_DIR, FP_NAME), encoding="utf-8"))
    except Exception:  # noqa
        return None
    changed, newest = [], 0
    for rel, old in (fp.get("files") or {}).items():
        if _fp_ours(rel):
            continue  # ملفات إضافتنا: تكتبها اللعبة كل تشغيل (الإعدادات والحالة)، وليست تحديثاً لها (Chained Echoes)
        st = _fp_stat(os.path.join(root, rel))
        if st and st != old:
            changed.append(rel)
            newest = max(newest, st[1])
    sig = False
    for rel, old in (fp.get("sig") or {}).items():
        if _fp_ours(rel):  # بصمة من إصدار سابق فيها tables.tsv وar.tsv (DRAGON QUEST III، 5.156.0)
            continue
        st = _fp_stat(os.path.join(root, rel))
        if st != old:
            sig = True
            newest = max(newest, (st or [0, 0])[1])
    if not changed and not sig:
        return None
    # ملفات تغيّرت للتو: ربما التحديث ما زال جارياً — ننتظر
    return {"files": changed, "sig": sig, "fresh": time.time() - newest < 120, "newest": newest}


def game_update_adopt(root, changed, log=print):
    """الملفات التي حدّثتها اللعبة تصير هي الأصل الجديد في النسخة الاحتياطية."""
    import shutil
    root = os.path.abspath(root)
    b = os.path.join(root, BACKUP_DIR)
    n = 0
    for rel in changed:
        g, bk = os.path.join(root, rel), os.path.join(b, rel)
        if not os.path.isfile(g) or not os.path.exists(bk):
            continue
        try:
            if _has_arabic_file(g):
                continue  # ما زال ملفنا المعرّب (تغيّر وقته فقط)
            shutil.copy2(g, bk)
            n += 1
        except Exception as ex:  # noqa
            log("تعذر تحديث النسخة الاحتياطية لـ %s: %s" % (rel, ex))
    return n


@_lib_step
def lib_remove(path):
    ap = os.path.abspath(path)
    try:  # هويتها تُعرف من اسمها في المكتبة: نحفظها قبل إزالتها، فلا تُعد نسخ باتشاتها لعبة محذوفة وهي على القرص
        c = load_cfg()
        keys = {p: k for p, k in (c.get("lib_removed_keys") or {}).items() if p != ap}
        keys[ap] = tr_game_key(ap)
        c["lib_removed_keys"] = dict(list(keys.items())[-300:])
        save_cfg(c)
    except Exception:  # noqa
        pass
    lib_save([x for x in lib_load() if os.path.abspath(x.get("path", "")) != ap])
    try:  # أزالها المستخدم وملفاتها باقية: لا تُعرض عليه من جديد بين «مثبتة وليست في مكتبتك»
        if os.path.isdir(ap):
            c = load_cfg()
            c["lib_removed"] = ([p for p in c.get("lib_removed") or [] if p != ap] + [ap])[-200:]
            save_cfg(c)
    except Exception:  # noqa
        pass
    try:  # لعبة GameHub أزالها المستخدم بنفسه: لا نعيد إضافتها تلقائياً
        if gamehub_appid(ap):
            c = load_cfg()
            ig = c.get("gh_ignore") or []
            if ap not in ig:
                c["gh_ignore"] = (ig + [ap])[-200:]
                save_cfg(c)
    except Exception:  # noqa
        pass


# ---------------- مكتبة الألعاب: الأغلفة + التشغيل المباشر + وقت اللعب ----------------
COVER_DIR = os.path.join(CACHE_DIR, "covers")
STEAM_CDN = ["https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/%s/library_600x900.jpg",
             "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/library_600x900.jpg",
             "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/header.jpg"]
SKIP_EXE = re.compile(r"(unitycrashhandler|unins\d*|uninstall|crashpad|crash_?report|notification_helper|^python|"
                      r"zsync|dxsetup|vc_?redist|dotnet|setup|prereq|easyanticheat|start_protected|launcherhelper|"
                      r"\bdx\b|redist|helper|updater)", re.I)


def lib_set(path, **kw):
    """قراءة ← تعديل ← حفظ في خطوة واحدة: خيطان معاً كان آخرهما يكتب نسخة قديمة فوق تعديل الأول
    (فحص الواجهة على ويندوز: «فك الضغط هنا» عرّف اللعبة RPG Maker ثم رجعت «مخصص» بكتابة خيط صور الغلاف)."""
    with _LIB_LOCK:
        items = lib_load()
        for it in items:
            if os.path.abspath(it.get("path", "")) == os.path.abspath(path):
                it.update(kw)
        lib_save(items)


def lib_get(path):
    for it in lib_load():
        if os.path.abspath(it.get("path", "")) == os.path.abspath(path):
            return it
    return None


def steam_info(root):
    """إن كانت اللعبة مثبتة عبر Steam: يعيد (appid, الاسم الرسمي)."""
    p = os.path.abspath(root).replace("\\", "/")
    m = re.search(r"^(.*/steamapps)/common/([^/]+)", p, re.I)
    if not m:
        return None, None
    import glob
    sa, inst = m.group(1), m.group(2)
    for acf in glob.glob(os.path.join(sa, "appmanifest_*.acf")):
        try:
            t = open(acf, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        im = re.search(r'"installdir"\s+"([^"]*)"', t)
        if im and im.group(1).lower() == inst.lower():
            a = re.search(r'"appid"\s+"(\d+)"', t)
            n = re.search(r'"name"\s+"([^"]*)"', t)
            return (a.group(1) if a else None), (n.group(1) if n else None)
    return None, None


def steam_roots():
    h = os.path.expanduser("~")
    c = [os.path.join(h, ".steam", "steam"), os.path.join(h, ".local", "share", "Steam"),
         os.path.join(h, ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam"),
         os.path.join(h, "Library", "Application Support", "Steam"),
         r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    return [x for x in c if os.path.isdir(x)]


# ---------------- صور البرنامج نفسه في مكتبة Steam (إن أُضيف كلعبة خارجية) ----------------
SELF_ART_URL = "https://raw.githubusercontent.com/%s/main/steam-art/" % "eN7eRaF/game-arabizer"
SELF_ART_FILES = {"p.png": "grid_portrait_600x900.png", ".png": "grid_wide_920x430.png",
                  "_hero.png": "hero_1920x620.png", "_logo.png": "logo_transparent.png"}


SELF_ART_DIR = "steam-art-2"  # يتغير مع كل تصميم جديد لصور البرنامج (القديمة كانت في steam-art)


def _same_file(a, b):
    try:
        with open(a, "rb") as x, open(b, "rb") as y:
            return x.read() == y.read()
    except OSError:
        return False


def steam_shortcuts(vdf_path):
    """يقرأ shortcuts.vdf (صيغة ستيم الثنائية): قائمة {appid, AppName, Exe, icon}."""
    import struct
    with open(vdf_path, "rb") as fh:
        data = fh.read()
    out, i, n = [], 0, len(data)

    def cstr(j):
        e = data.index(b"\x00", j)
        return data[j:e].decode("utf-8", "replace"), e + 1
    cur, depth = None, 0
    while i < n:
        t = data[i]
        i += 1
        if t == 0x08:
            depth -= 1
            if depth == 1 and cur is not None:
                out.append(cur)
                cur = None
            if depth <= 0:
                break
            continue
        key, i = cstr(i)
        if t == 0x00:
            depth += 1
            if depth == 2:
                cur = {}
        elif t == 0x01:
            val, i = cstr(i)
            if cur is not None and depth == 2:
                cur[key.lower()] = val
        elif t == 0x02:
            val = struct.unpack("<I", data[i:i + 4])[0]
            i += 4
            if cur is not None and depth == 2:
                cur[key.lower()] = val
        else:
            break
    return out


def _shortcut_appid(sc):
    import zlib
    if sc.get("appid"):
        return sc["appid"] & 0xFFFFFFFF
    key = ((sc.get("exe") or "") + (sc.get("appname") or "")).encode("utf-8")
    return (zlib.crc32(key) & 0xFFFFFFFF) | 0x80000000


def _vdf_entry(idx, fields):
    """سجل اختصار بصيغة ستيم الثنائية: 00 مفتاح (خريطة)، 01 نص، 02 عدد، 08 نهاية الخريطة."""
    import struct
    out = bytearray(b"\x00" + str(idx).encode() + b"\x00")
    for k, v in fields:
        if isinstance(v, int):
            out += b"\x02" + k.encode() + b"\x00" + struct.pack("<i", v - (1 << 32) if v >= 1 << 31 else v)
        elif isinstance(v, dict):
            out += b"\x00" + k.encode() + b"\x00" + b"".join(
                b"\x01" + str(i).encode() + b"\x00" + t.encode("utf-8") + b"\x00" for i, t in enumerate(v.values())) + b"\x08"
        else:
            out += b"\x01" + k.encode() + b"\x00" + str(v).encode("utf-8") + b"\x00"
    return bytes(out + b"\x08")


def steam_add_shortcut(name, exe, start_dir, options, art=None, log=print):
    """يضيف لعبة إلى مكتبة Steam كلعبة خارجية (كل حساب في هذا الجهاز). يعيد عدد الحسابات التي أُضيفت لها.
    لا يلمس الاختصارات الموجودة: السجل الجديد يُضاف قبل نهاية الملف، والملف القديم يُحفظ بجانبه.
    Steam يقرأ الملف عند تشغيله، فيظهر الاختصار بعد إعادة تشغيل Steam."""
    import shutil
    qexe = '"%s"' % exe
    sc = {"exe": qexe, "appname": name}
    aid = _shortcut_appid(sc)
    added = 0
    for root in steam_roots():
        ud = os.path.join(root, "userdata")
        try:
            users = [u for u in os.listdir(ud) if u.isdigit() and u != "0"]
        except OSError:
            continue
        for u in users:
            cfgd = os.path.join(ud, u, "config")
            if not os.path.isdir(cfgd):
                continue
            vdf = os.path.join(cfgd, "shortcuts.vdf")
            data = b"\x00shortcuts\x00\x08\x08"
            n = 0
            if os.path.isfile(vdf):
                with open(vdf, "rb") as fh:
                    data = fh.read()
                try:
                    have = steam_shortcuts(vdf)
                except Exception as ex:  # noqa
                    log("shortcuts.vdf غير مقروء، لم أعدّله: %s" % ex)
                    continue
                if any((h.get("launchoptions") or "") == options for h in have):
                    added += 1
                    continue
                n = len(have)
                if not data.endswith(b"\x08\x08"):
                    log("shortcuts.vdf بصيغة غير متوقعة، لم أعدّله")
                    continue
                shutil.copyfile(vdf, vdf + ".arabizer_bak")
            entry = _vdf_entry(n, [
                ("appid", aid), ("AppName", name), ("Exe", qexe), ("StartDir", '"%s"' % start_dir),
                ("icon", (art or {}).get("icon", "")), ("ShortcutPath", ""), ("LaunchOptions", options),
                ("IsHidden", 0), ("AllowDesktopConfig", 1), ("AllowOverlay", 1), ("OpenVR", 0), ("Devkit", 0),
                ("DevkitGameID", ""), ("DevkitOverrideAppID", 0), ("LastPlayTime", 0), ("FlatpakAppID", ""),
                ("tags", {"0": "معرّبة"})])
            tmp = vdf + ".arabizer_tmp"
            with open(tmp, "wb") as fh:
                fh.write(data[:-2] + entry + b"\x08\x08")  # قبل نهاية خريطة shortcuts ونهاية الملف
            os.replace(tmp, vdf)
            for suf, src in ((art or {}).get("grid") or {}).items():
                try:
                    if src and os.path.isfile(src):
                        os.makedirs(os.path.join(cfgd, "grid"), exist_ok=True)
                        shutil.copyfile(src, os.path.join(cfgd, "grid", "%d%s%s" % (aid, suf, os.path.splitext(src)[1])))
                except OSError:
                    pass
            added += 1
    return added


def steam_self_art(log=print):
    """إن أُضيف «معرّب الألعاب» إلى Steam كلعبة خارجية: نضع له غلافه وبانره وشعاره (مرة واحدة)."""
    done = 0
    for root in steam_roots():
        ud = os.path.join(root, "userdata")
        try:
            users = [u for u in os.listdir(ud) if u.isdigit()]
        except OSError:
            continue
        for u in users:
            vdf = os.path.join(ud, u, "config", "shortcuts.vdf")
            if not os.path.isfile(vdf):
                continue
            try:
                scs = steam_shortcuts(vdf)
            except Exception as ex:  # noqa
                log("shortcuts.vdf: %s" % ex)
                continue
            for sc in scs:
                hay = ((sc.get("appname") or "") + " " + (sc.get("exe") or "")).lower()
                if not ("arabizer" in hay or "معرّب" in hay or "معرب" in hay):
                    continue
                aid = _shortcut_appid(sc)
                grid = os.path.join(ud, u, "config", "grid")
                os.makedirs(grid, exist_ok=True)
                for suf, name in list(SELF_ART_FILES.items()) + [(None, "icon_256.png")]:
                    dst = os.path.join(grid, "%d%s" % (aid, suf)) if suf else None
                    if dst and os.path.isfile(dst) and not _same_file(dst, os.path.join(CACHE_DIR, "steam-art", name)):
                        continue  # صورة وضعها المستخدم أو الجديدة نفسها: لا نغيّرها (صورنا القديمة تُستبدل)
                    src = os.path.join(CACHE_DIR, SELF_ART_DIR, name)
                    try:
                        if not os.path.isfile(src):
                            os.makedirs(os.path.dirname(src), exist_ok=True)
                            raw = _http_raw(SELF_ART_URL + name, timeout=30)
                            if not raw or raw[:4] != b"\x89PNG":
                                raise RuntimeError("ملف غير صالح")
                            with open(src, "wb") as f:
                                f.write(raw)
                        if dst:  # الأيقونة تبقى في مجلد البرنامج ليختارها المستخدم من خصائص ستيم
                            import shutil
                            shutil.copyfile(src, dst)
                            done += 1
                    except Exception as ex:  # noqa
                        log("صور Steam: تعذر %s (%s)" % (name, ex))
    return done


def _norm_name(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def game_art(root):
    """صور موجودة داخل اللعبة نفسها تصلح كغلاف."""
    cands = []
    g = find_renpy_game_dir(root)
    if g:
        for n in ("main_menu.png", "main_menu.jpg", "main_menu.webp", "game_menu.png", "window_icon.png"):
            cands.append(os.path.join(g, "gui", n))
    for base in (os.path.join(root, "www"), root, os.path.join(root, "Contents", "Resources", "app.nw", "www")):
        tdir = os.path.join(base, "img", "titles1")
        if os.path.isdir(tdir):
            first = None
            try:
                sysj = json.load(open(os.path.join(base, "data", "System.json"), encoding="utf-8-sig"))
                first = sysj.get("title1Name")
            except Exception:  # noqa
                pass
            names = sorted(n for n in os.listdir(tdir) if n.lower().endswith((".png", ".jpg")))
            if first and first + ".png" in names:
                names.insert(0, first + ".png")
            cands += [os.path.join(tdir, n) for n in names[:3]]
        cands += [os.path.join(base, "icon", "icon.png")]
    try:
        for n in os.listdir(root):
            if n.endswith("_Data"):
                cands.append(os.path.join(root, n, "Resources", "UnityPlayer.png"))
    except OSError:
        pass
    cands += [os.path.join(root, "icon.png")]
    for c in cands:
        if os.path.isfile(c) and os.path.getsize(c) > 1500:
            return c
    return None


@_lib_step
def lib_prune_missing():
    """يزيل تلقائياً ألعاباً حُذفت من مكانها ولم تُعرَّب قط (أضافها الاكتشاف التلقائي من itch و Steam و GameHub).
    لا يمس ما عُرّب، ولا ما على قرص خارجي غير موصول (مجلدها الأب غير موجود). يعيد عدد المحذوفات."""
    items = lib_load()
    keep = []
    for x in items:
        p = x.get("path") or ""
        gone = p and not os.path.exists(p) and os.path.isdir(os.path.dirname(os.path.abspath(p)))
        if gone and not (x.get("total") or x.get("done") or x.get("updated") or x.get("playtime")):
            continue
        keep.append(x)
    if len(keep) != len(items):
        lib_save(keep)
    return len(items) - len(keep)


_NAME_TAGS = (r"VN|Ren'?Py|RPGM|RPG Maker|Unity|Unreal Engine|HTML|Others|Completed|Onhold|On hold|Abandoned|Godot|Flash|"
              r"QSP|Java|Wolf RPG|ADRIFT|Tads|WebGL|RAGS|Collection|Mod|Cheat Mod|Tool")
_NAME_JUNK = r"v?\d+(?:[._]\d+)+[a-z]?|v\d+[a-z]?|mac|macos|osx|win(?:dows)?|win64|pc|linux|x64|x86|eng(?:lish)?|full|public|final"


def _clean_part(base, part):
    """اسم جزء من لعبة بأجزاء: «Part III - Futa Quest 2.15» ← «Part III 2.15»، «FutaQuest(3) 2.25 Eng» ← «v2.25»."""
    t = part
    for w in (base, base.replace(" ", "")):
        if len(w) > 2:
            t = re.sub(r"(?i)" + re.escape(w), " ", t)
    t = re.sub(r"(?i)\(\d+\)|(?<![a-z])(eng(lish)?|mac|win(dows)?|pc)(?![a-z])", " ", t)
    t = re.sub(r"\s*[-_]\s*(?=\d)|\s{2,}", " ", t).strip(" -_.")
    t = re.sub(r"\s{2,}", " ", t)
    if re.fullmatch(r"\d+(\.\d+)+[a-z]?", t):
        t = "v" + t
    return t or part


def clean_game_name(n, keep_part=False):
    """اسم معروض نظيف من عنوان F95 أو اسم مجلد أو ملف: يحذف عدد التنبيهات «(7)»، وبادئات F95
    («Wolf RPG - Completed - »)، والوسوم [18+] [v1.2]، وما بعد « | »، واسم الملف بعد « — »، والإصدار والنظام في آخره."""
    s = (n or "").strip()
    if not s:
        return s
    orig = s
    s = re.sub(r"^\(?\d{1,3}\)?\s+(?=(%s)\s*-)" % _NAME_TAGS, "", s, flags=re.I)  # «(7) RPGM - …» أو «7 QSP - …»
    s = re.sub(r"^\(\d{1,3}\)\s+", "", s)
    s = re.sub(r"^(\s*(%s)\s+-\s+)+" % _NAME_TAGS, "", s, flags=re.I)
    s = re.sub(r"(?i)\s*\[(18\+|v?\d[^\]]*|pc|mac|win[^\]]*|completed|final|eng[^\]]*|[^\]]*update[^\]]*)\]", "", s).strip()
    s = re.sub(r"(?i)\s{2,}\S+\.(zip|rar|7z|exe|dmg|pkg|apk|tar\.gz|tgz)$", "", s)  # «Game  game-mac.zip» (اسم مجلد)
    part = ""
    if " — " in s:
        s, part = [x.strip() for x in s.split(" — ", 1)]
    if " | " in s:
        s = s.split(" | ")[0].strip()
    if "_" in s or (" " not in s and "-" in s):  # اسم ملف/مجلد: ntr_isekai-006-windows
        for _ in range(4):
            s2 = re.sub(r"(?i)[\s_-]+(%s|\d+)$" % _NAME_JUNK, "", s)
            if s2 == s or len(s2) < 2:
                break
            s = s2
        s = re.sub(r"[_]+|(?<=[a-z])-(?=[a-z])", " ", s, flags=re.I).strip()
    else:
        for _ in range(3):
            s2 = re.sub(r"(?i)[\s_-]+(%s)$" % _NAME_JUNK, "", s)
            if s2 == s or len(s2) < 2:
                break
            s = s2
    s = s.strip(" -_|")
    if s.islower() and orig.islower():  # ntr isekai ← Ntr Isekai
        s = s.title()
    if len(s) < 2:
        return orig
    if keep_part and part:
        return s + " — " + _clean_part(s, part)
    if part:  # جزء له معنى (Part II، Scene test) يبقى؛ اسم ملف أو نسخة أو اختصار الاسم (RnM 4_4 MAC) يُحذف
        lbl = _clean_part(s, re.sub(r"(?i)\.(zip|rar|7z|exe|dmg|pkg|apk|tar\.gz|tgz)$", "", part))
        rest = re.sub(r"(?i)(?<![a-z])(%s|\d+)(?![a-z])" % _NAME_JUNK, " ", lbl)
        words = re.findall(r"[A-Za-z]{2,}", rest)
        ini = "".join(w[0] for w in re.findall(r"[A-Za-z]+", s)).upper()

        def abbrev(w):  # RnM ← Rick and Morty
            caps = re.sub(r"[^A-Z]", "", w)
            it = iter(ini)
            return len(caps) >= 2 and len(w) - len(caps) <= 1 and all(c in it for c in caps)
        if words and not all(abbrev(w) for w in words):
            return s + " — " + lbl
    return s


@_lib_step
def lib_fix_names():
    """أسماء أُعطيت للألعاب من عنوان صفحة أو اسم ملف أو مجلد («(7) Wolf RPG - Completed - Game»،
    «Honey Kingdom — HoneyKingdom-0.2.5b-mac»، «Futa Family | free | Update»): نعرضها باسمها النظيف.
    الاسم الذي كتبه المستخدم بنفسه (إعادة التسمية) لا يُمس."""
    items = lib_load()
    ch = 0
    for x in items:
        if x.get("name_user"):
            continue
        n = x.get("name") or ""
        new = clean_game_name(n, keep_part=bool(x.get("group")))
        if new and new != n:
            x["name"] = new
            ch += 1
        gn = x.get("group_name")
        if gn and clean_game_name(gn) != gn:
            x["group_name"] = clean_game_name(gn)
            ch += 1
    if ch:
        lib_save(items)
    try:  # وفي سجل التنزيلات أيضاً
        jobs, dch = dl_load(), 0
        for j in jobs.values():
            t = j.get("title") or ""
            nt = clean_game_name(t, keep_part=True)
            if nt and nt != t:
                j["title"] = nt
                dch += 1
        if dch:
            dl_save(jobs)
    except Exception:  # noqa
        pass
    return ch


# ---------- ألعاب بأجزاء (Futa Quest: Part I / II / III من صفحة itch واحدة) ----------
@_lib_step
def lib_groups_sync():
    """يربط أجزاء اللعبة الواحدة (تنزيلات «itch:123#456» من صفحة واحدة) بحقل group، فتظهر في المكتبة لعبةً واحدة
    ويُختار الجزء عند التشغيل. يعيد عدد ما تغيّر."""
    try:
        jobs = dl_load()
    except Exception:  # noqa
        return 0
    by_dest = {}
    bases = {k.split("#")[0] for k in jobs if "#" in k}
    for k, j in jobs.items():
        if ("#" in k or k in bases) and j.get("dest"):
            by_dest[os.path.abspath(j["dest"])] = (j.get("base_key") or k.split("#")[0], j.get("title") or "")
    items = lib_load()
    ch = 0
    for x in items:
        p = os.path.abspath(x.get("path") or "")
        hit = None
        for d, v in by_dest.items():
            if p == d or p.startswith(d + os.sep):
                hit = v
                break
        if hit and x.get("group") != hit[0]:
            x["group"] = hit[0]
            if " — " in (hit[1] or "") and not x.get("group_name"):
                x["group_name"] = hit[1].split(" — ")[0].strip()
            ch += 1
    if ch:
        lib_save(items)
    return ch


def lib_group_members(e, items=None):
    """أجزاء نفس اللعبة (بما فيها e نفسها) مرتبة بالاسم."""
    g = (e or {}).get("group")
    if not g:
        return [e] if e else []
    items = items if items is not None else lib_load()
    mem = [x for x in items if x.get("group") == g]
    if (e or {}).get("group_kind") == "versions":  # إصدارات لعبة واحدة: الأحدث أولاً
        return sorted(mem, key=lambda x: _gver_tuple(x.get("ver_label") or "0") or (), reverse=True)
    return sorted(mem, key=lambda x: (x.get("name") or "").lower())


def lib_part_label(e):
    """اسم الجزء وحده: «[18+] Futa Quest — Part I» ← «Part I». ولإصدارات لعبة واحدة: رقم الإصدار."""
    if (e or {}).get("group_kind") == "versions":
        return "v" + (e.get("ver_label") or "?")
    n = (e or {}).get("name") or ""
    return n.split(" — ", 1)[1] if " — " in n else n


def lib_collapse_groups(items):
    """للعرض: جزء واحد لكل مجموعة (آخر ما لُعب، وإلا آخر ما أضيف) يحمل _parts = عدد الأجزاء."""
    out, seen = [], {}
    for x in items:
        g = x.get("group")
        if not g:
            out.append(x)
            continue
        if g in seen:
            cur = out[seen[g]]
            cur["_parts"] = cur.get("_parts", 1) + 1
            if x.get("group_kind") == "versions":  # إصدارات لعبة واحدة: البطاقة للإصدار المختار للعب
                newer = bool(x.get("ver_current")) and not cur.get("ver_current")
            else:
                newer = (x.get("last_played") or x.get("added") or 0) > (cur.get("last_played") or cur.get("added") or 0)
            if newer:
                y = dict(x, _parts=cur["_parts"])
                out[seen[g]] = y
            continue
        seen[g] = len(out)
        out.append(dict(x, _parts=1))
    for x in out:
        if x.get("_parts", 1) > 1 and x.get("group_name"):
            x["_display"] = x["group_name"]
    return out
