# @arabizer-part indent=0
# ================= ألعاب GOG بالملفات: تثبيت وتحديث وتحقق =================
# GOG يصف كل نسخة (build) بقائمة ملفاتها، وكل ملف أجزاء مضغوطة لكل جزء بصمته. نقارن القائمة بما على الجهاز وننزّل
# الناقص والمختلف وحده في ‎_download/gog‎ داخل مجلد اللعبة، ولا تُمس اللعبة حتى يكتمل كله.
# التعريب: الملف الذي عرّبناه تُقارن نسخته الأصلية المحفوظة (BACKUP_DIR) لا نسخته المعرّبة. إن بقي أصله كما هو لا يُلمس،
# وإن تغيّر حلّ الجديد مكان الاثنين، ثم تعيد الواجهة تعريبه من الذاكرة.
# التنزيل والنقل والسجل مشتركة مع Amazon Games (store_files_apply): لكل متجر صنف يعطي روابط أجزائه ويفحصها.
# واجهة غير رسمية: إن تغيّرت بقي تنزيل المثبّت (dl_resolve) لما لم يُثبَّت بعد، وعملت الألعاب المثبتة كما هي.
GOG_CONTENT = "https://content-system.gog.com"
GOG_CONN = 6
GOG_BAD_MAX = 4  # مرات متتالية يصل فيها الجزء نفسه تالفاً أو يُرفض رابطه قبل أن نتوقف
GOG_TOOLS = "tools"  # أدوات GOG المشتركة (DOSBox وأخواتها) مكان رقم المنتج: روابطها عامة بلا حساب
GOG_LANG_ALT = {"br": "pt-br", "jp": "ja", "cn": "zh"}
dl_game_busy = [None]  # الواجهة تضع هنا دالة: مجلد اللعبة ← سبب يمنع تبديل ملفاتها الآن أو None


def store_fetch(url, who, headers=None):
    """ملف صغير من خادم المتجر (وصف نسخة أو قائمة ملفات)، ويعيد المحاولة عند الانقطاع."""
    hd = {"User-Agent": "GameArabizer/" + VERSION}
    hd.update(headers or {})
    for wait in (1, 4, None):
        try:
            with _dl_open(url, hd) as r:
                return r.read()
        except _DlRetry as e:
            if wait is None:
                raise StoreError("تعذر الوصول إلى %s الآن. تأكد من الإنترنت ثم أعد المحاولة." % who)
            print("%s retry:" % who, e)
            time.sleep(wait)


def gog_json(url, headers=None):
    """وصف نسخة أو قائمة ملفات: JSON مضغوط بـ zlib، أو كما هو."""
    import zlib
    b = store_fetch(url, "GOG", headers)
    if b[:1] == b"\x78" or b[:2] == b"\x1f\x8b":
        b = zlib.decompress(b, 47)
    return json.loads(b.decode("utf-8"))


def gog_hash_path(h):
    return "%s/%s/%s" % (h[:2], h[2:4], h)


def gog_build(pid, os_):
    """أحدث نسخة منشورة للجميع بالصيغة الثانية، أو None."""
    try:
        d = gog_json("%s/products/%s/os/%s/builds?generation=2" % (GOG_CONTENT, pid, os_))
    except DlLinkExpired:  # 404: لا نسخة لهذا النظام
        return None
    c = [b for b in d.get("items") or [] if int(b.get("generation") or 0) == 2 and not b.get("branch")
         and b.get("public") is not False and b.get("link")]
    return max(c, key=lambda b: str(b.get("date_published") or "")) if c else None


def gog_files_mode(j):
    """هل تُدار ملفات اللعبة هنا؟ ما ثبّته مثبّت GOG يبقى عليه حتى يطلب اللاعب التحقق من ملفاته. وعلى ويندوز يثبّت
    مثبّت GOG نفسه: يضع مكونات ويندوز وسجل النظام التي تحتاجها اللعبة."""
    if j.get("store") != "gog":
        return False
    if j.get("gog_files") or j.get("verify"):
        return True
    return not j.get("installed_ver") and os.name != "nt"


def gog_pick_build(j):
    """(النظام، النسخة) التي تناسب الجهاز، أو None إن كان مثبّت GOG هو الطريق."""
    if j.get("os"):
        want = (j["os"],)
    elif sys.platform == "darwin":
        want = ("osx",) if "mac" in (j.get("works") or []) else ("osx", "windows")
    elif os.name == "nt":
        want = ("windows",)
    else:  # نسخ لينكس تأتي بمثبّت فقط
        want = () if "linux" in (j.get("works") or []) else ("windows",)
    for o in want:
        b = gog_build(j["id"], o)
        if b:
            return o, b
    return None


def gog_owned_ids():
    d = _sreq("https://embed.gog.com/user/data/games", headers={"Authorization": "Bearer " + _gog_token()})
    return {str(x) for x in d.get("owned") or []}


def gog_products(meta, pid, owned, off=None):
    """اللعبة نفسها وما يملكه اللاعب من إضافاتها، بلا ما أزاله (off)."""
    ids = [str(p.get("productId")) for p in meta.get("products") or []]
    return [str(pid)] + sorted(x for x in dict.fromkeys(ids) if x != str(pid) and x in owned and x not in (off or ()))


def gog_ver(build, prods):
    return "build:%s|%s" % (build.get("build_id"), ",".join(prods[1:]))


def gog_latest_ver(j):
    """رقم آخر نسخة كما يُحفظ في installed_ver، أو None إن لم تعد للعبة نسخة بالملفات."""
    got = gog_pick_build(j)
    return gog_ver(got[1], gog_products(gog_json(got[1]["link"]), j["id"], gog_owned_ids(), j.get("dlc_off"))) if got else None


def gog_lang_match(langs, code):
    """هل قائمة لغات الجزء (en-US، de-DE، ‎*‎) فيها لغة اللاعب؟"""
    code = GOG_LANG_ALT.get(code, code).lower()
    low = [str(x).lower() for x in langs or ["*"]]
    return "*" in low or any(x == code or x.split("-")[0] == code.split("-")[0] for x in low)


def gog_depots(meta, prods, lang):
    """أجزاء اللعبة المطلوبة: ما يملكه اللاعب، بلغته (وإلا الإنجليزية)، وبنسخة 64 بت إن وُجدت."""
    ds = [d for d in meta.get("depots") or [] if str(d.get("productId")) in prods and d.get("manifest")]
    spoken = [d for d in ds if not gog_lang_match(d.get("languages"), "\0")]
    if spoken and not any(gog_lang_match(d.get("languages"), lang) for d in spoken):
        lang = "en" if any(gog_lang_match(d.get("languages"), "en") for d in spoken) else str(spoken[0]["languages"][0])
    ds = [d for d in ds if gog_lang_match(d.get("languages"), lang)]
    if any("64" in [str(b) for b in d.get("osBitness") or []] for d in ds):
        ds = [d for d in ds if not d.get("osBitness") or "64" in [str(b) for b in d["osBitness"]]]
    return ds


def gog_rel(path):
    """مسار ملف من القائمة نسبةً إلى مجلد اللعبة، أو None إن خرج منه."""
    parts = [x for x in str(path or "").replace("\\", "/").split("/") if x not in ("", ".")]
    if not parts or ".." in parts or ":" in parts[0] or "\0" in str(path) or parts[0] in (BACKUP_DIR, "_download"):
        return None
    return "/".join(parts)


def _one_case(cases, rel):
    """أسماء ويندوز لا تفرّق بين الحروف: ‎Data‎ و‎data‎ مجلد واحد. cases: ما مرّ من الأسماء (None = كما هي)."""
    if cases is None:
        return rel
    done = ""
    for x in rel.split("/"):
        x = cases.setdefault(done.lower() + "/" + x.lower(), x)
        done = done + "/" + x if done else x
    return done


def gog_read_depot(items, pid, out, prefix, cases):
    """يضيف ملفات قائمة واحدة إلى out: files وlinks وparts (بصمة الجزء ← أين يُنزَّل)."""
    d = items.get("depot") or {}
    box, off = [], 0
    for c in (d.get("smallFilesContainer") or {}).get("chunks") or []:
        box.append((off, int(c["size"]), c))
        off += int(c["size"])
    for it in d.get("items") or []:
        kind, rel = it.get("type"), gog_rel(it.get("path"))
        if not rel or kind not in ("DepotFile", "DepotLink"):
            continue
        extra = "support" in (it.get("flags") or [])
        if extra:  # ملفات المثبّت: يُنسخ منها إلى اللعبة ما تحت app وحده، ولا يحل محل ملف فيها
            if not rel.startswith("app/"):
                continue
            rel = rel[4:]
        rel = _one_case(cases, rel)
        rel = prefix + rel
        if kind == "DepotLink":
            tgt = str(it.get("target") or "").replace("\\", "/")
            if tgt and not tgt.startswith("/") and not os.path.normpath(
                    os.path.join(os.path.dirname(rel), tgt)).startswith(".."):
                out["links"][rel] = tgt
            continue
        if (extra or pid == GOG_TOOLS) and rel in out["files"]:
            continue
        cs = it.get("chunks") or []
        f = {"size": sum(int(c["size"]) for c in cs), "chunks": [[c["md5"], int(c["size"])] for c in cs]}
        if "executable" in (it.get("flags") or []):
            f["x"] = 1
        if extra:
            f["extra"] = 1
        ref = it.get("sfcRef")
        if ref and box:
            f["_box"] = (pid, id(box), int(ref["offset"]))
            out["boxes"][(pid, id(box))] = box
        out["files"][rel] = f
        for c in cs:
            out["parts"].setdefault(c["md5"], (c["compressedMd5"], int(c.get("compressedSize") or c["size"]), pid))


def gog_tools(meta, lang):
    """قوائم ملفات الأدوات التي تعمل بها اللعبة من داخل مجلدها (DOSBox وScummVM وnGlide)، أو []. مكونات ويندوز التي لها
    مثبّت (‎__redist‎) ليست منها: بيئة ألعاب ويندوز في البرنامج فيها مثلها."""
    want = set(meta.get("dependencies") or [])
    if not want:
        return []
    link = gog_json(GOG_CONTENT + "/dependencies/repository?generation=2")["repository_manifest"]
    ds = [d for d in gog_json(link).get("depots") or [] if d.get("dependencyId") in want
          and not (d.get("executable") or {}).get("path") and gog_lang_match(d.get("languages"), lang)]
    return [(gog_json(link.split("/meta/")[0] + "/meta/" + gog_hash_path(d["manifest"])), GOG_TOOLS) for d in ds]


def gog_plan(j, picked=None):
    """وصف آخر نسخة: {ver, os, files, links, parts, boxes}، أو None إن لم تكن لها نسخة بالملفات."""
    got = picked or gog_pick_build(j)
    if not got:
        return None
    os_, b = got
    meta = gog_json(b["link"])
    prods = gog_products(meta, j["id"], gog_owned_ids(), j.get("dlc_off"))
    base = b["link"].split("/meta/")[0] + "/meta/"
    lists = [(gog_json(base + gog_hash_path(d["manifest"])), str(d["productId"]))
             for d in gog_depots(meta, prods, j.get("lang") or "en")]
    prefix = ""
    if os_ == "windows":
        lists += gog_tools(meta, j.get("lang") or "en")
    if os_ == "osx" and str(meta.get("installDirectory") or "").endswith(".app"):  # المجلد نفسه تطبيق، وإلا فالتطبيق داخله
        prefix = _safe_dirname(str(meta["installDirectory"]).replace("\\", "/").rsplit("/", 1)[-1]) + "/"
    out = {"ver": gog_ver(b, prods), "os": os_, "name": str(b.get("version_name") or ""), "files": {}, "links": {},
           "parts": {}, "boxes": {}, "_keep": lists}
    cases = {} if os_ == "windows" and os.name != "nt" else None
    for x, pid in lists:
        gog_read_depot(x, pid, out, prefix, cases)
    if not out["files"]:
        raise StoreError("لم أستطع قراءة قائمة ملفات اللعبة من GOG.")
    if j.get("dlc_off") and j.get("installed_ver") and not gog_record(j):  # ثبّتها مثبّت GOG: ملفات المزالة من قائمتها هي
        drop = {"files": {}, "links": {}, "parts": {}, "boxes": {}}
        for d in gog_depots(meta, [str(x) for x in j["dlc_off"]], j.get("lang") or "en"):
            gog_read_depot(gog_json(base + gog_hash_path(d["manifest"])), str(d["productId"]), drop, prefix, cases)
        out["drop"] = drop["files"]
    return out


# ---------- ما على الجهاز ----------
def _gog_record_path(j):
    return os.path.join(CACHE_DIR, j["store"] + "_files", "%s.json" % j["id"])


def gog_record(j):
    """قائمة ملفات النسخة المثبتة كما حُفظت بعد تثبيتها، أو None."""
    try:
        with open(_gog_record_path(j), encoding="utf-8") as f:
            d = json.load(f)
        return d if d.get("dest") == j["dest"] and d.get("files") else None
    except (OSError, ValueError, AttributeError):
        return None


def gog_record_save(j, plan):
    p = _gog_record_path(j)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    files = {r: {k: v for k, v in f.items() if k[0] != "_"} for r, f in plan["files"].items()}
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(dict(plan.get("keep") or {}, dest=j["dest"], ver=plan["ver"], files=files, links=plan["links"]), f, ensure_ascii=False)
    os.replace(p + ".tmp", p)


def gog_backup_roots(dest):
    """المجلدات التي فيها نسخة احتياطية من التعريب داخل اللعبة."""
    out = []
    for dp, dns, _f in os.walk(dest):
        if BACKUP_DIR in dns:
            out.append(dp)
        dns[:] = [d for d in dns if d not in (BACKUP_DIR, "_download") and not d.startswith(".arabizer")]
        if os.path.relpath(dp, dest).count(os.sep) >= 5:
            dns[:] = []
    return out


def gog_backup_of(dest, rel, roots):
    """النسخة الأصلية المحفوظة لهذا الملف، أو None إن لم يعدّله التعريب."""
    p = os.path.join(dest, *rel.split("/"))
    for r in roots:
        if p.startswith(r + os.sep):
            b = os.path.join(r, BACKUP_DIR, os.path.relpath(p, r))
            if os.path.isfile(b):
                return b
    return None


def _part_ok(f, h, size, stop=None, tick=None):
    """هل الجزء التالي من الملف المفتوح سليم؟ بصمته MD5 (‏GOG) أو SHA-256 (‏Amazon) بحسب طولها، ويُقرأ على دفعات."""
    import hashlib
    m, left = hashlib.md5() if len(h) == 32 else hashlib.sha256(), size
    while left:
        if stop and stop():
            raise DlStopped()
        b = f.read(min(left, 1 << 22))
        if not b:
            break
        m.update(b)
        left -= len(b)
        if tick:
            tick(len(b))
    return not left and m.hexdigest() == h


def _gog_parts_ok(path, chunks, stop=None, tick=None):
    """بصمات أجزاء الملف السليمة في مكانها: [True/False لكل جزء]."""
    out = []
    try:
        with open(path, "rb") as f:
            for h, size in chunks:
                out.append(_part_ok(f, h, size, stop, tick))
            if f.read(1):  # أطول من الأصل
                out = [False] * len(chunks) if not chunks else out[:-1] + [False]
    except OSError:
        return [False] * len(chunks)
    return out


def gog_diff(j, plan, full, stop=None, say=None):
    """الملفات التي تُكتب: {المسار: [سليم محلياً؟ لكل جزء]}، وقائمة ما حُذف في النسخة الجديدة. full: يقرأ كل الملفات
    ويقارن بصماتها (التحقق)، وإلا يقارن القائمتين ويكفيه وجود الملف: لا يعيد ما عدّلته اللعبة من إعداداتها."""
    dest, rec = j["dest"], gog_record(j)
    old = (rec or {}).get("files") or {}
    roots = gog_backup_roots(dest) if os.path.isdir(dest) else []
    full = full or not old and bool(j.get("installed_ver"))
    old = old or plan.get("drop") or {}
    need, seen = {}, [0, -1]
    total = sum(f["size"] for f in plan["files"].values()) or 1

    def tick(n):
        seen[0] += n
        pc = seen[0] * 100 // total
        if say and pc != seen[1]:
            seen[1] = pc
            say("يتحقق من الملفات %d٪" % min(pc, 100))
    for rel, f in plan["files"].items():
        p = gog_backup_of(dest, rel, roots) or os.path.join(dest, *rel.split("/"))
        here = os.path.isfile(p)
        if f.get("extra"):
            if not here:
                need[rel] = [False] * len(f["chunks"])
            continue
        if not here:
            need[rel] = [False] * len(f["chunks"])
        elif full:
            ok = _gog_parts_ok(p, f["chunks"], stop, tick)
            if not all(ok) or not f["chunks"] and os.path.getsize(p):
                need[rel] = ok
        elif (old.get(rel) or {}).get("chunks") != f["chunks"]:
            need[rel] = [False] * len(f["chunks"])
    gone = [rel for rel, f in old.items() if rel not in plan["files"] and not f.get("extra") and gog_rel(rel)]
    return need, gone


# ---------- التنزيل ----------
class _GogLinks:
    """أجزاء GOG: روابطها المؤقتة لكل منتج (اللعبة وكل إضافة) تُجدَّد حين يرفضها الخادم، وكل جزء مضغوط له بصمتان."""
    kind, headers = "gog", None

    def __init__(self):
        self.lock, self.got = threading.Lock(), {}

    def jobs(self, plan, need):
        return gog_jobs(plan, need)

    def reuse(self, *a):
        return _gog_reuse(*a)

    def take(self, x, z):
        """محتوى الجزء بعد فكه، أو None إن وصل تالفاً."""
        import hashlib
        import zlib
        try:
            raw = zlib.decompress(z) if hashlib.md5(z).hexdigest() == x["z"] else b""
        except zlib.error:
            raw = b""
        return raw if hashlib.md5(raw).hexdigest() == x["md5"] else None

    def recheck(self, plan, need, stage, jobs, stop):
        return []  # كل جزء فُحص حين وصل

    def url(self, x, turn=0, dead=None):
        """(رابط الجزء، رقم الدفعة). dead: رقم الدفعة التي رفضها الخادم، فتُطلب غيرها."""
        pid, h = x["pid"], x["z"]
        with self.lock:
            n, urls = self.got.get(pid, (0, None))
            if urls is None or dead == n:
                if pid == GOG_TOOLS:
                    d = gog_json(GOG_CONTENT + "/open_link?generation=2&_version=2&path=/dependencies/store/")
                else:
                    d = _sreq("%s/products/%s/secure_link?_version=2&generation=2&path=/" % (GOG_CONTENT, pid),
                              headers={"Authorization": "Bearer " + _gog_token()})
                urls = sorted((u for u in d.get("urls") or [] if u.get("url_format")), key=lambda u: bool(u.get("fallback_only")))
                if not urls:
                    raise StoreError("GOG لم يُرجع رابط تنزيل اللعبة.")
                n += 1
                self.got[pid] = (n, urls)
        u = urls[turn % len(urls)]
        out, ps = u["url_format"], dict(u.get("parameters") or {})
        if "{path}" not in out:
            out = out.rstrip("/") + "{path}"
        ps["path"] = str(ps.get("path") or "").rstrip("/") + "/" + gog_hash_path(h)
        for k, v in ps.items():
            out = out.replace("{%s}" % k, str(v))
        return out, n


def gog_jobs(plan, need):
    """أعمال التنزيل: كل جزء مرة واحدة ولو تكرر في ملفات. الملفات الصغيرة تُؤخذ من حزمتها إن كان أكثرها مطلوباً.
    [{id, z: بصمة المضغوط, zsize, md5, size, pid, to: [(الملف، مكانه فيه، بدايته في الجزء، طوله)]}]"""
    import hashlib
    jobs, boxed = {}, {}
    for rel, ok in need.items():
        b = plan["files"][rel].get("_box")
        if b and not any(ok):
            boxed.setdefault(b[:2], []).append((rel, b[2]))

    def add(md5, size, z, zsize, pid, to):
        jobs.setdefault((pid, z), {"z": z, "zsize": zsize, "md5": md5, "size": size, "pid": pid, "to": []})["to"].append(to)
    taken = set()
    for k, rels in boxed.items():
        box = plan["boxes"][k]
        if len(rels) < 3 or 2 * sum(plan["files"][r]["size"] for r, _o in rels) < sum(n for _o, n, _c in box):
            continue
        for rel, off in rels:
            end = off + plan["files"][rel]["size"]
            for o, n, c in box:
                a, z_ = max(o, off), min(o + n, end)
                if a < z_:
                    add(c["md5"], n, c["compressedMd5"], int(c.get("compressedSize") or n), k[0], (rel, a - off, a - o, z_ - a))
            taken.add(rel)
    for rel, ok in need.items():
        if rel in taken:
            continue
        off = 0
        for good, (md5, size) in zip(ok, plan["files"][rel]["chunks"]):
            if not good:
                z, zsize, pid = plan["parts"][md5]
                add(md5, size, z, zsize, pid, (rel, off, 0, size))
            off += size
    for x in jobs.values():
        x["id"] = x["z"] + ":" + hashlib.md5(json.dumps(sorted(x["to"])).encode("utf-8")).hexdigest()[:12]
    return list(jobs.values())


def _gog_staged(stage, rel):
    return os.path.join(stage, "files", *rel.split("/"))


def _gog_write(stage, to, data):
    for rel, off, at, n in to:
        with open(_gog_staged(stage, rel), "r+b") as f:
            f.seek(off)
            f.write(data[at:at + n])


def _gog_reuse(j, plan, need, stage, jobs, done, stop):
    """أجزاء موجودة على الجهاز (في النسخة الحالية من اللعبة) تُنسخ بدل تنزيلها. يعيد الأعمال الباقية."""
    import hashlib
    dest, old = j["dest"], (gog_record(j) or {}).get("files") or {}
    roots, src, open_ = gog_backup_roots(dest), {}, {}
    want = {x["md5"] for x in jobs}
    for rel, f in old.items():
        off = 0
        for md5, size in f["chunks"]:
            if md5 in want:
                src.setdefault(md5, (rel, off))
            off += size
    for rel, ok in need.items():  # الأجزاء السليمة من ملف ناقص أو تالف
        off = 0
        for good, (md5, size) in zip(ok, plan["files"][rel]["chunks"]):
            if good:
                k = "keep:%s:%d" % (rel, off)
                if k not in done:
                    if stop():
                        raise DlStopped()
                    p = gog_backup_of(dest, rel, roots) or os.path.join(dest, *rel.split("/"))
                    with open(p, "rb") as f:
                        f.seek(off)
                        _gog_write(stage, [(rel, off, 0, size)], f.read(size))
                    done.add(k)
            off += size
    left = []
    try:
        for x in jobs:
            if x["id"] in done:
                continue
            at = src.get(x["md5"])
            if at:
                if stop():
                    raise DlStopped()
                try:
                    if at[0] not in open_:
                        if len(open_) > 32:
                            open_.popitem()[1].close()
                        open_[at[0]] = open(gog_backup_of(dest, at[0], roots) or os.path.join(dest, *at[0].split("/")), "rb")
                    open_[at[0]].seek(at[1])
                    b = open_[at[0]].read(x["size"])
                    if hashlib.md5(b).hexdigest() == x["md5"]:
                        _gog_write(stage, x["to"], b)
                        done.add(x["id"])
                        continue
                except OSError:
                    pass
            left.append(x)
    finally:
        for f in open_.values():
            f.close()
    return left


def store_files_get(src, stage, jobs, done, save, progress, stop, say, sleep=None):
    """ينزّل الأجزاء على عدة اتصالات، ويفحصها المتجر (src.take) قبل كتابتها. done: ما اكتمل، ويُحفظ أثناء العمل (save).
    x["range"]: جزء من ملف كبير (بدايته، نهايته)."""
    sleep = sleep or time.sleep
    lock, todo = threading.Lock(), collections.deque(sorted((x for x in jobs if x["id"] not in done), key=lambda x: -x["zsize"]))
    total = sum(x["zsize"] for x in jobs)
    sh = {"got": total - sum(x["zsize"] for x in todo), "err": None, "end": False, "t": time.time(), "wait": 0}

    def halt():
        return sh["end"] or sh["err"] is not None or stop()

    def one(x):
        tries = bad = turn = 0
        dead = None
        while not halt():
            part = 0
            try:
                url, n = src.url(x, turn, dead)
                dead, buf = None, []
                a, b_ = x.get("range") or (None, None)
                with _dl_open(url, src.headers, a, b_) as r:
                    skip = a if a and getattr(r, "status", 206) == 200 else 0  # خادم أرسل الملف كله بدل الجزء
                    while part < (x["zsize"] if a is not None else 1 << 62):
                        if halt():
                            return False
                        try:
                            b = r.read(min(DL_CHUNK, skip or DL_CHUNK, x["zsize"] - part if a is not None and not skip else DL_CHUNK))
                        except Exception as e:  # noqa — انقطاع في المنتصف
                            raise _DlRetry(str(e))
                        if not b:
                            break
                        if skip:
                            skip -= len(b)
                            continue
                        buf.append(b)
                        part += len(b)
                        with lock:
                            sh["got"] += len(b)
                            sh["t"] = time.time()
                raw = src.take(x, b"".join(buf))
                if raw is None:
                    bad, turn = bad + 1, turn + 1
                    if bad >= GOG_BAD_MAX:
                        raise StoreError("وصل جزء من اللعبة تالفاً أكثر من مرة. أعد المحاولة لاحقاً.")
                    raise _DlRetry("جزء تالف")
                _gog_write(stage, x["to"], raw)
                with lock:
                    done.add(x["id"])
                    sh["got"] += x["zsize"] - part
                return True
            except (_DlRetry, DlLinkExpired) as e:
                with lock:
                    sh["got"] -= part
                    sh["wait"] += 1
                try:
                    if isinstance(e, DlLinkExpired):
                        dead, bad = n, bad + 1
                        if bad >= GOG_BAD_MAX:
                            raise StoreError("رفض %s تنزيل ملفات اللعبة. أعد المحاولة لاحقاً." % STORE_NAMES[src.kind])
                    else:
                        turn += 1
                        _dl_wait(DL_BACKOFF[min(tries, len(DL_BACKOFF) - 1)], halt, sleep)
                        tries += 1
                finally:
                    with lock:
                        sh["wait"] -= 1
        return False

    def worker():
        try:
            while not halt():
                with lock:
                    if not todo:
                        return
                    x = todo.popleft()
                if not one(x):
                    return
        except DlStopped:
            pass
        except Exception as e:  # noqa — يوقف الباقين، ويصل اللاعب سببه
            with lock:
                sh["err"] = sh["err"] or e
    ts = [threading.Thread(target=worker, daemon=True) for _ in range(min(GOG_CONN, len(todo)))]
    for t in ts:
        t.start()
    t_save, waiting = time.time(), False
    try:
        while any(t.is_alive() for t in ts):
            if progress:
                progress(sh["got"], total)
            if stop():
                break
            idle = time.time() - sh["t"]
            if idle > DL_GIVE_UP:
                raise StoreError("انقطع الاتصال بالخادم طويلاً (يمكنك استئناف التنزيل).")
            if (sh["wait"] > 0 and idle > 8) != waiting:
                waiting = not waiting
                say("بانتظار الإنترنت" if waiting else None)
            if time.time() - t_save > DL_SAVE_EVERY:
                with lock:
                    save()
                t_save = time.time()
            sleep(0.1)
    finally:
        stopped = stop()
        sh["end"] = True
        for t in ts:
            t.join(3)
        with lock:
            save()
        if waiting:
            say(None)
    if sh["err"] is not None:
        raise sh["err"]
    if stopped or any(x["id"] not in done for x in jobs):
        raise DlStopped()
    if progress and total:
        progress(total, total)


# ---------- التثبيت والتحديث والتحقق ----------
def _gog_commit(j, plan, need, gone, stage):
    """اكتمل كل شيء: تنتقل الملفات إلى مكانها. قابل للتكرار إن انقطع: ما نُقل لا يعود في stage."""
    import shutil
    dest, roots = j["dest"], gog_backup_roots(j["dest"])
    apps = set()
    for rel in need:
        s, p = _gog_staged(stage, rel), os.path.join(dest, *rel.split("/"))
        if not os.path.isfile(s):
            continue
        if plan["files"].get(rel, {}).get("x") and os.name != "nt":
            os.chmod(s, 0o755)
        b = gog_backup_of(dest, rel, roots)
        if b:
            shutil.copy2(s, b)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        os.replace(s, p)
    for rel in gone:
        p = os.path.join(dest, *rel.split("/"))
        for x in (gog_backup_of(dest, rel, roots), p):
            if x and os.path.isfile(x):
                os.remove(x)
    if os.name != "nt":
        for rel, tgt in plan["links"].items():
            p = os.path.join(dest, *rel.split("/"))
            if not os.path.lexists(p):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                os.symlink(tgt, p)
    for r in roots:  # تطبيق ماك فيه تعريب: توقيعه يُعاد بعد كل تغيير
        for x in _orig_backup_rels(r):
            full = os.path.join(r, x)
            if ".app" + os.sep + "Contents" in full:
                apps.add(full.split(".app" + os.sep, 1)[0] + ".app")
    if need or gone:
        for a in sorted(apps):
            _mac_resign(a, lambda *_: None)
    fix_exec_bits(dest)


def gog_launch_task(root):
    """(ملف التشغيل، وسائطه) كما حددهما GOG في ‎goggame-*.info‎ للعبة ويندوز، أو (None, "")."""
    for p in sorted(glob.glob(os.path.join(glob.escape(root), "goggame-*.info"))):
        try:
            with open(p, encoding="utf-8-sig") as f:
                d = json.load(f)
            if str(d.get("rootGameId") or d.get("gameId")) != str(d.get("gameId")):  # إضافة لا لعبة
                continue
            for t in d.get("playTasks") or []:
                rel = gog_rel(t.get("path"))
                if t.get("isPrimary") and t.get("type") == "FileTask" and rel and rel.lower().endswith(".exe"):
                    exe = os.path.join(root, *rel.split("/"))
                    if os.path.isfile(exe):
                        return exe, str(t.get("arguments") or "").strip()
        except (OSError, ValueError, AttributeError):
            continue
    return None, ""


def gog_files_run(j, stop, progress=None, log=print, say=None):
    """يثبّت اللعبة أو يحدّثها أو يتحقق منها (j["verify"]). يعيد (المجلد، رسالة، تغييرات السجل)، أو None إن كان مثبّت GOG
    هو الطريق. الإيقاف يحفظ ما نُزّل، والاستئناف يكمله."""
    say = say or (lambda t: None)
    dest, verify = j["dest"], bool(j.get("verify"))
    say("يقرأ قائمة الملفات")
    plan = gog_plan(j)
    if not plan:
        say(None)
        if verify:
            return dest, "لا يتيح GOG فحص ملفات هذه اللعبة. أعد تثبيتها إن لم تعمل.", {"verify": None, "did": "verify", "changed": 0}
        if j.get("installed_ver") and os.path.isdir(dest):
            raise StoreError("لم أجد نسخة هذه اللعبة في GOG الآن. أعد المحاولة لاحقاً.")
        return None
    return store_files_apply(j, plan, _GogLinks(), stop, progress, say)


def store_files_apply(j, plan, src, stop, progress=None, say=None):
    """يجعل مجلد اللعبة كما في plan: ينزّل الناقص والمختلف جانباً، ثم ينقله ويحذف ما حُذف. src: أجزاء المتجر.
    يعيد (المجلد، رسالة، تغييرات السجل)."""
    import shutil
    say = say or (lambda t: None)
    progress = progress or (lambda a, b: None)
    dest, verify = j["dest"], bool(j.get("verify"))
    had = bool(j.get("installed_ver")) and os.path.isdir(dest)
    stage = os.path.join(dest, "_download", src.kind)
    stp = os.path.join(stage, "state.json")
    try:
        with open(stp, encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        st = {}
    if st.get("ver") != plan["ver"] or st.get("lang") != j.get("lang"):
        shutil.rmtree(stage, ignore_errors=True)
        st = {}
    if st.get("commit"):  # انقطع والملفات تُنقل: نكمل النقل
        need, gone = {r: [] for r in st["commit"][0]}, st["commit"][1]
    else:
        need, gone = gog_diff(j, plan, verify, stop, say)
    done = set(st.get("done") or [])

    def save(commit=None):
        with open(stp + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"ver": plan["ver"], "lang": j.get("lang"), "done": sorted(done), "commit": commit}, f)
        os.replace(stp + ".tmp", stp)
    if (need or gone) and not st.get("commit"):
        size = sum(plan["files"][r]["size"] for r in need)
        free, have = disk_free(dest), 0
        jobs = src.jobs(plan, need)
        fresh = set()
        for rel in need:
            s = _gog_staged(stage, rel)
            if os.path.isfile(s) and os.path.getsize(s) == plan["files"][rel]["size"]:
                have += plan["files"][rel]["size"]
            else:
                fresh.add(rel)
        if free is not None and size - have > free:
            raise StoreError("المساحة لا تكفي: تحتاج %s أخرى." % fmt_size(size - have - free))
        os.makedirs(stage, exist_ok=True)
        for rel in fresh:
            s = _gog_staged(stage, rel)
            os.makedirs(os.path.dirname(s), exist_ok=True)
            with open(s, "wb") as f:
                f.truncate(plan["files"][rel]["size"])
        done -= {x["id"] for x in jobs if any(t[0] in fresh for t in x["to"])}
        done -= {k for k in done if k.startswith("keep:") and k[5:].rsplit(":", 1)[0] in fresh}
        say("يستعمل ما على جهازك" if had else None)
        try:
            left = src.reuse(j, plan, need, stage, jobs, done, stop)
        finally:
            save()
        say(None)
        ids = {x["id"] for x in left}
        want = [x for x in jobs if x["id"] in ids or x["id"] in (st.get("done") or ())]
        for last in (False, True):
            store_files_get(src, stage, want, done, save, progress, stop, say)
            bad = src.recheck(plan, need, stage, jobs, stop)
            if not bad:
                break
            done -= set(bad)
            save()
            if last:
                raise StoreError("وصل ملف من اللعبة تالفاً أكثر من مرة. أعد المحاولة لاحقاً.")
    if need or gone or not had:
        why = dl_game_busy[0](dest) if dl_game_busy[0] and had else None
        if why:
            raise StoreError(why)
        if had:
            for r in [dest] + gog_backup_roots(dest):  # «العب بدون تعريب»: التعريب يرجع أولاً، وإلا اختلطت النسختان
                if orig_mode_on(r):
                    orig_mode_set(r, False)
        os.makedirs(stage, exist_ok=True)
        save([sorted(need), gone])
        dl_update(j["key"], status="installing", net=None)
        try:
            _gog_commit(j, plan, need, gone, stage)
        except PermissionError:
            raise StoreError("ملفات اللعبة مستعملة الآن. أغلق اللعبة ثم أعد المحاولة.")
    gog_record_save(j, plan)
    shutil.rmtree(os.path.join(dest, "_download"), ignore_errors=True)
    store_install_set([k for k in (j["key"], j.get("base_key")) if k], dest)
    say(None)
    n = len(need) + len(gone)
    if not had:
        msg = "✔ ثُبّتت اللعبة وأضيفت إلى مكتبتك."
    elif j.get("dlc_was") is not None:
        msg = "✔ طُبّق اختيارك للإضافات."
    elif verify:
        msg = "أُصلح %s." % ar_n(n, "ملف واحد", "ملفان", "ملفات", "ملفاً") if n else "كل ملفات اللعبة سليمة."
    else:
        msg = "✔ حُدّثت اللعبة."
    return dest, msg, {"installed_ver": plan["ver"], "ver": plan["ver"], src.kind + "_files": True, "os": plan["os"], "files": [],
                       "ver_name": plan["name"], "verify": None, "update_ver": None, "dlc_was": None,
                       "did": ("verify" if verify else "update") if had else "install", "changed": n if had else 0}


def files_job_for(path, stores=("gog", "amazon")):
    """سجل تنزيل لعبة ثبّتها البرنامج بالملفات في هذا المجلد، أو None."""
    p = os.path.abspath(path)
    for j in dl_load().values():
        d = os.path.abspath(j["dest"]) if j.get("dest") else None
        if j.get("store") in stores and j.get("installed_ver") and d and (p == d or p.startswith(d + os.sep)):
            return j
    return None


def gog_job_for(path):
    return files_job_for(path, ("gog",))
