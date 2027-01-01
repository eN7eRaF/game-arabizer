# @arabizer-part indent=0
# ---------- مشاركة التعريبات بين الأجهزة (ملف أو GitHub) ----------
def tr_game_key(root):
    """هوية اللعبة بين الأجهزة: رقم ستيم إن وُجد، وإلا اسمها مبسّطاً (المسارات تختلف بين الماك والدك)."""
    e = lib_get(root) or {}
    if e.get("appid"):
        return "steam-%s" % e["appid"]
    try:
        aid = gamehub_appid(root, e) if "gamehub_appid" in globals() else None
    except Exception:  # noqa
        aid = None
    if aid:
        return "steam-%s" % aid
    return _name_key(e.get("name") or game_name(root)) or "game"


def _name_key(nm, keep_ver=False):
    """اسم اللعبة مبسّطاً — بدون رقم النسخة (Son of Asia v0.70 = Son of Asia v0.71)."""
    nm = (nm or "").lower()
    if not keep_ver:
        nm = nm.replace("_", " ")
        nm = re.sub(r"[\[(【]?\b(?:ver(?:sion)?|v)?\.?\s*\d+(?:[._]\d+)+[a-z]?\b[\])】]?", " ", nm)
        nm = re.sub(r"[\[(【]?\b(?:ver(?:sion)?\.?|v)\s*\d+[a-z]?\b[\])】]?", " ", nm)
        nm = re.sub(r"\b(?:final|fixed|pc|win|mac|linux|uncensored|compressed)\b", " ", nm)
    return re.sub(r"[^a-z0-9]+", "-", nm).strip("-")[:60]


def tr_local_carry(root, log=print):
    """نسخة جديدة من لعبة عرّبتها قبل (مجلد آخر): ننقل لها ترجمات النسخة القديمة فلا يُترجم إلا الجديد."""
    root = os.path.abspath(root)
    e = lib_get(root) or {}
    if e.get("tr_fresh"):
        return 0
    path = tr_memory_path(root)
    if os.path.isfile(path) and len(tr_load(path)) >= 200:
        return 0
    mine = {k for k in (_name_key(e.get("name")), _name_key(game_name(root))) if len(k) >= 3}
    if not mine:
        return 0
    best, best_n = None, 0
    for o in lib_load():
        op = os.path.abspath(o.get("path") or "")
        if not op or op == root or not os.path.isdir(op):
            continue
        if not ({_name_key(o.get("name")), _name_key(game_name(op))} & mine):
            continue
        try:
            mp = tr_memory_path(op)
            n = len(tr_load(mp)) if os.path.isfile(mp) else 0
        except Exception:  # noqa
            n = 0
        if n > best_n:
            best, best_n = op, n
    if not best:
        return 0
    n = tr_merge_into(root, tr_load(tr_memory_path(best)))
    if n:
        log("📦 نُقلت %d ترجمة من النسخة السابقة «%s» — يُترجم الجديد فقط" % (n, game_name(best)))
    return n


def tr_memory_path(root):
    """ملف ذاكرة الترجمة الفعلي لهذه اللعبة (الموجود، أو المكان الذي سيُنشأ فيه)."""
    have = [p for p in _memory_files(root) if p.endswith("memory.json")]
    if have:
        return max(have, key=lambda p: os.path.getsize(p))
    try:
        r = detect_game(root).get("root") or root
    except Exception:  # noqa
        r = root
    return os.path.join(r, BACKUP_DIR, "memory.json")


def tr_load(path):
    try:
        d = json.loads(_read_text(path)[0])
        return s4_clean_memory(d.get("memory", d)) if isinstance(d, dict) else {}
    except Exception:  # noqa
        return {}


def lib_text_find(root, q):
    """أول ترجمة في اللعبة فيها النص q (في العربي أو الأصل)، أو ""."""
    have = [p for p in _memory_files(root) if p.endswith("memory.json")]
    if not have:
        return ""
    return next((t for s, t in tr_load(max(have, key=os.path.getsize)).items()
                 if isinstance(t, str) and (q in t.lower() or q in s.lower())), "")


def tr_merge_into(root, mem, prefer_local=True):
    """يدمج ذاكرة واردة في ذاكرة اللعبة. يعيد عدد الترجمات الجديدة."""
    path = tr_memory_path(root)
    local = tr_load(path) if os.path.isfile(path) else {}
    new = 0
    for k, v in s4_clean_memory(mem or {}).items():
        if not isinstance(v, str) or not v:
            continue
        if k not in local or (not prefer_local and local.get(k) != v):
            local[k] = v
            new += 1
    if new:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        _write_text(path, json.dumps({"app": "GameArabizer", "version": VERSION, "memory": local},
                                     ensure_ascii=False, indent=1))
    return new


def tr_export_file(root, out):
    import zipfile
    path = tr_memory_path(root)
    mem = tr_load(path) if os.path.isfile(path) else {}
    if not mem:
        raise RuntimeError("لا توجد ترجمات محفوظة لهذه اللعبة بعد.")
    e = lib_get(root) or {}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("meta.json", json.dumps({"app": "GameArabizer", "version": VERSION, "key": tr_game_key(root),
                                            "name": e.get("name") or game_name(root), "engine": e.get("engine"),
                                            "count": len(mem)}, ensure_ascii=False, indent=1))
        z.writestr("memory.json", json.dumps({"memory": mem}, ensure_ascii=False))
        try:
            z.writestr("names.json", json.dumps(names_load(root), ensure_ascii=False))
        except Exception:  # noqa
            pass
    return len(mem)


def tr_import_file(root, src):
    import zipfile
    with zipfile.ZipFile(src) as z:
        mem = json.loads(z.read("memory.json").decode("utf-8")).get("memory", {})
        try:
            nm = json.loads(z.read("names.json").decode("utf-8"))
            if nm and not names_load(root):
                names_save(root, nm)
        except Exception:  # noqa
            pass
    return tr_merge_into(root, mem)


def _gh_api(method, url, token, body=None, raw=False):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8") if body is not None else None,
                                 method=method, headers={
                                     "Authorization": "Bearer " + token.strip(),
                                     "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
                                     "User-Agent": "GameArabizer/" + VERSION, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    return data if raw else json.loads(data.decode("utf-8") or "{}")


def tr_sync_pull(root, cfg_, log=print):
    """قبل التعريب: نجلب ما عرّبه جهاز آخر لنفس اللعبة (من مستودع التقارير الخاص) فلا نترجمه من جديد."""
    import gzip
    tok = (cfg_.get("gh_report_token") or "").strip()
    if not tok or cfg_.get("tr_sync", True) is False or (lib_get(root) or {}).get("tr_fresh"):
        return 0
    repo = cfg_.get("gh_report_repo") or REPORT_REPO
    keys = [tr_game_key(root)]
    e_ = lib_get(root) or {}
    legacy = _name_key(e_.get("name") or game_name(root), keep_ver=True)
    if legacy and legacy not in keys and not keys[0].startswith("steam-"):
        keys.append(legacy)  # مفتاح قديم (قبل حذف رقم النسخة من الاسم)
    data = None
    for key in keys:
        url = "https://api.github.com/repos/%s/contents/translations/%s.json.gz" % (repo, key)
        try:
            data = _gh_api("GET", url, tok, raw=True)
            break
        except urllib.error.HTTPError as e:
            if e.code != 404:
                log("مزامنة التعريبات: تعذر الجلب (%s)" % e.code)
                return 0
        except Exception as ex:  # noqa
            log("مزامنة التعريبات: تعذر الجلب (%s)" % ex)
            return 0
    if data is None:
        return 0
    try:
        mem = json.loads(gzip.decompress(data).decode("utf-8")).get("memory", {})
    except Exception:  # noqa
        return 0
    n = tr_merge_into(root, mem)
    if n:
        log("☁️ جُلبت %d ترجمة جاهزة من جهاز آخر — لن تُترجم من جديد" % n)
    return n


def tr_sync_push(root, cfg_, log=print):
    """بعد التعريب: نرفع ذاكرة الترجمة لتستفيد منها أجهزتك الأخرى."""
    import base64
    import gzip
    tok = (cfg_.get("gh_report_token") or "").strip()
    if not tok or cfg_.get("tr_sync", True) is False:
        return False
    path = tr_memory_path(root)
    mem = tr_load(path) if os.path.isfile(path) else {}
    if not mem:
        return False
    repo = cfg_.get("gh_report_repo") or REPORT_REPO
    url = "https://api.github.com/repos/%s/contents/translations/%s.json.gz" % (repo, tr_game_key(root))
    sha = None
    try:
        sha = _gh_api("GET", url, tok).get("sha")
    except Exception:  # noqa
        pass
    payload = gzip.compress(json.dumps({"name": game_name(root), "memory": mem}, ensure_ascii=False).encode("utf-8"))
    body = {"message": "تعريب %s (%d)" % (game_name(root), len(mem)),
            "content": base64.b64encode(payload).decode("ascii")}
    if sha:
        body["sha"] = sha
    try:
        _gh_api("PUT", url, tok, body)
        try:
            lib_set(root, tr_fresh=None)
        except Exception:  # noqa
            pass
        log("☁️ رُفعت ترجمات اللعبة (%d) لأجهزتك الأخرى" % len(mem))
        return True
    except Exception as ex:  # noqa
        log("مزامنة التعريبات: تعذر الرفع (%s)" % ex)
        return False


def cfg_get_safe(key, default=None):
    try:
        return load_cfg().get(key, default)
    except Exception:  # noqa
        return default


