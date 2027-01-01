# @arabizer-part indent=0
# ================= الباتشات الرسمية: فهرس صفحات الناشرين، وما تعرضه بطاقة «الباتشات والمودات» =================
# الفهرس patches/publishers.json في المستودع: صفحة الناشر لكل لعبة، لا ملف ولا نسخة منه. شروط إضافة سطر في patches/README.md.
PATCH_INDEX_AGE = 86400
_PATCH_INDEX_LOCK = threading.Lock()


def _host_in(host, sites):
    host = (host or "").lower()
    return any(host == s or host.endswith("." + s) for s in sites)


def patch_index_clean(d):
    """ما يصح من الفهرس وحده: سطر صفحته ليست في موقع ناشره لا يُعرض. {رقم Steam: [{title، page، kind، pub، name، account، verify، hosts، وما يناسبه: os، ver، dlc، no_dlc}]}."""
    pubs, out = {k: p for k, p in (d.get("publishers") or {}).items() if p.get("name") and p.get("site")}, {}
    for x in d.get("patches") or []:
        p, u = pubs.get(x.get("by")), urllib.parse.urlparse(x.get("page") or "")
        if not p or u.scheme != "https" or not _host_in(u.hostname, [p["site"]]) or not str(x.get("steam") or "").isdigit():
            continue
        out.setdefault(str(x["steam"]), []).append({
            "pub": x["by"], "name": p["name"], "page": x["page"], "kind": x.get("kind") or "", "title": x.get("title") or "",
            "account": bool(p.get("account")), "verify": bool(p.get("verify")), "hosts": [p["site"]] + list(p.get("files") or []),
            "os": list(x.get("os") or []), "ver": [str(v) for v in x.get("ver") or []],
            "dlc": dict(x.get("dlc") or {}), "no_dlc": dict(x.get("no_dlc") or {})})
    return out


def patch_index():
    """الفهرس، يُجلب في الخلفية مرة في اليوم، ومع كل إصدار جديد للبرنامج. بلا إنترنت: آخر ما حُفظ."""
    path = os.path.join(CACHE_DIR, "patch_index.json")
    with _PATCH_INDEX_LOCK:
        try:
            with open(path, encoding="utf-8") as f:
                old = json.load(f)
            if old.get("v") == VERSION and 0 <= time.time() - old["t"] < PATCH_INDEX_AGE:
                return patch_index_clean(old["d"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            old = None
        try:
            d = json.loads(_http_raw(UPDATE_RAW + "patches/publishers.json", timeout=15))
            got = patch_index_clean(d)
            _write_text(path, json.dumps({"t": time.time(), "v": VERSION, "d": d}, ensure_ascii=False))
            return got
        except Exception as ex:  # noqa
            _diag("patch index: %r" % ex)
        return patch_index_clean(old["d"]) if old else {}


def patch_source(site, url, **k):
    """مصدر باتش كما يُحفظ في سجله. official: من صفحة ناشر اللعبة أو من موقع ملفات تحيل إليه."""
    return dict({"site": site, "url": url, "official": False}, **k)


def steam_site(path, entry):
    """موقع اللعبة الرسمي كما سجّله ناشرها في Steam، أو "". يُحفظ في سجلها شهراً."""
    old = entry.get("site") or {}
    if 0 <= time.time() - (old.get("t") or 0) < 30 * 86400:
        return old.get("u") or ""
    try:
        d = _sreq("https://store.steampowered.com/api/appdetails?appids=%s&filters=basic&l=english" % entry["appid"])
        u = (((d or {}).get(str(entry["appid"])) or {}).get("data") or {}).get("website") or ""
    except Exception as ex:  # noqa
        _diag("steam site %s: %r" % (entry["appid"], ex))
        return old.get("u") or ""
    u = u if urllib.parse.urlparse(u).scheme in ("http", "https") and urllib.parse.urlparse(u).hostname else ""
    lib_set(path, site={"t": time.time(), "u": u})
    return u


def game_patch_facts(path, entry):
    """ما تعرضه بطاقة الباتشات: {items: patches_state، official: [صفحات الناشر لما لم يُركَّب، ومعها fit]، page: رابط صفحتها في F95zone، guard: اسم
    حمايتها ضد الغش، site: موقعها الرسمي إن لم تُعرف لها صفحة باتش}، أو None إن لم يكن فيها شيء. ولعبة Steam لها بطاقة دائماً."""
    e = entry or {}
    items, guard = patches_state(path), anti_cheat(path)
    appid = str(e.get("appid") or "")
    index = patch_index() if appid else {}
    pages = index.get(appid) or []
    now = game_copy_facts(path, e, dlc=True) if items or pages else None
    for x in items:
        x["why"] = patch_why(x, now, pages)
    have = {(x["src"] or {}).get("pub") for x in items if x["state"] != "off"}
    official = sorted((dict(x, fit=patch_fit(x, now)) for x in pages if x["pub"] not in have), key=lambda x: x["fit"][0] == "no")
    page = e.get("page_url") if upd_f95_thread(e.get("page_url")) and not guard else None
    site = steam_site(path, dict(e, appid=appid)) if appid and not pages and not guard else ""
    if site and _host_in(urllib.parse.urlparse(site).hostname, [x["hosts"][0] for v in index.values() for x in v]):
        site = ""  # ناشر باتشاته للبالغين، ولعبته هذه لم تُراجَع: لا تُحال إليه
    return {"items": items, "official": official, "page": page, "guard": guard, "site": site} \
        if items or official or page or appid and not guard else None
