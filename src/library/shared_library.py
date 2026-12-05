# @arabizer-part indent=0
# ---------------- مكتبة التعريبات المشتركة بين المستخدمين ----------------
# التخزين مجاني على GitHub نفسه:
#   * الرفع: البرنامج يفتح «طلب» (Issue) في المستودع العام باسم المستخدم (تسجيل دخول GitHub بالرمز، بلا كلمة مرور)
#     ويرسل التعريب مضغوطاً على أجزاء. سير العمل .github/workflows/shared-library.yml يفحصه آلياً (حجم، صيغة،
#     نسبة العربية، سلامة الرموز، عمر الحساب، حد يومي لكل مستخدم) ثم ينشره ملفاً في إصدار «shared-library».
#   * التنزيل: index.json وملفات التعريب من روابط الإصدار العامة (بلا حساب ولا حدود API).
#   * التقييم: تعليق مُعلَّم على طلب التعريب نفسه، وسير العمل يحسب المتوسط (تقييم واحد لكل حساب، وليس لصاحبه).
#   * المراجعة: المشرف يضع وسم «مراجع» (أو «مرفوض» فيُحذف من المكتبة).
SHARED_REPO = "eN7eRaF/game-arabizer"
SHARED_TAG = "shared-library"
SHARED_GH_CLIENT_ID = "Iv23liKnDNeTrz6nWS2Y"  # تطبيق GitHub «Game Arabizer Shared Library» (Device Flow) — انظر .github/shared-library/README.md
SHARED_FORMAT = 1
SHARED_INDEX_TTL = 6 * 3600
SHARED_MAX_GZ = 4 * 1024 * 1024  # أقصى حجم مضغوط للرفع
SHARED_MAX_RAW = 48 * 1024 * 1024  # أقصى حجم بعد فك الضغط (حماية من الملفات المفخخة)
SHARED_CHUNK = 60000  # حد تعليق GitHub ‏65536 حرفاً


def _shared_dir():
    d = os.path.join(CACHE_DIR, "shared")
    os.makedirs(d, exist_ok=True)
    return d


def shared_dl_url(name):
    return "https://github.com/%s/releases/download/%s/%s" % (SHARED_REPO, SHARED_TAG, name)


# ---------- التصحيحات اليدوية (ما عدّله المستخدم بيده في المحرر) ----------
def manual_path(root):
    import hashlib
    return os.path.join(CACHE_DIR, "manual", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".json")


def manual_load(root):
    try:
        d = json.load(open(manual_path(root), encoding="utf-8"))
        return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(d, dict) else {}
    except Exception:  # noqa
        return {}


def manual_mark(root, edits):
    """edits: {النص الأصلي: الترجمة اليدوية أو None (مُسحت)}."""
    if not root or not edits:
        return
    cur = manual_load(root)
    for k, v in edits.items():
        if v and str(v).strip():
            cur[k] = v
        else:
            cur.pop(k, None)
    p = manual_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    _write_text(p, json.dumps(cur, ensure_ascii=False))


# ---------- هوية اللعبة ----------
def shared_id_from_url(url):
    """f95zone.to/threads/name.12345 ← f95-12345 ، author.itch.io/game ← itch-author/game ، متجر ستيم ← steam-N."""
    u = (url or "").strip()
    m = re.search(r"f95zone\.to/threads/(?:[^/]*?\.)?(\d+)", u, re.I)
    if m:
        return "f95-" + m.group(1)
    m = re.search(r"(?:https?://)?([a-z0-9_-]+)\.itch\.io/([a-z0-9_-]+)", u, re.I)
    if m:
        return ("itch-%s/%s" % (m.group(1), m.group(2))).lower()
    m = re.search(r"store\.steampowered\.com/app/(\d+)|steamcommunity\.com/app/(\d+)", u, re.I)
    if m:
        return "steam-" + (m.group(1) or m.group(2))
    return None


def shared_identity(root):
    """(المعرّفات الأكيدة [steam-/f95-/itch-]، مفتاح الاسم، الاسم، الإصدار المثبت، المحرك)."""
    e = dict(lib_get(root) or {})
    e.setdefault("path", root)
    ids = []
    aid = e.get("appid")
    if not aid:
        try:
            aid = steam_info(root)[0]
        except Exception:  # noqa
            aid = None
    if not aid:
        try:
            aid = gamehub_appid(root, e)
        except Exception:  # noqa
            aid = None
    if aid:
        ids.append("steam-%s" % aid)
    for u in (e.get("page_url"), e.get("shared_link")):
        k = shared_id_from_url(u)
        if k and k not in ids:
            ids.append(k)
    name = e.get("name") or game_name(root)
    try:
        ver = installed_version(e)
    except Exception:  # noqa
        ver = None
    return ids, _name_key(name), name, (ver or None), e.get("engine")


# ---------- الفهرس ----------
def shared_index(allow_net=True, force=False, timeout=15):
    """فهرس المكتبة المشتركة (نسخة محلية تتجدد كل 6 ساعات). يعيد قائمة التعريبات."""
    p = os.path.join(_shared_dir(), "index.json")
    try:
        fresh = time.time() - os.path.getmtime(p) < SHARED_INDEX_TTL
    except OSError:
        fresh = False
    if allow_net and (force or not fresh):
        try:
            raw = _http_raw(shared_dl_url("index.json"), timeout=timeout)
            d = json.loads(raw.decode("utf-8"))
            if isinstance(d, dict) and isinstance(d.get("packs"), list):
                _write_text(p, json.dumps(d, ensure_ascii=False))
        except urllib.error.HTTPError as ex:
            if ex.code == 404:  # المكتبة لم تُنشأ بعد
                _write_text(p, json.dumps({"format": SHARED_FORMAT, "packs": []}))
        except Exception:  # noqa
            try:
                os.utime(p, None)  # لا نعيد المحاولة كل مرة إن كان الإنترنت مقطوعاً
            except OSError:
                pass
    try:
        d = json.load(open(p, encoding="utf-8"))
        return [x for x in d.get("packs", []) if isinstance(x, dict) and x.get("id") and not x.get("hidden")]
    except Exception:  # noqa
        return []


def _vnorm(v):
    return re.sub(r"^[^\d]*", "", (v or "").strip().lower())


def shared_version_state(pack_ver, local_ver):
    """same | older (التعريب لإصدار أقدم من لعبتك) | newer | unknown."""
    a, b = _vnorm(pack_ver), _vnorm(local_ver)
    if not a or not b:
        return "unknown"
    if a == b or _gver_tuple(a) == _gver_tuple(b):
        return "same"
    if _ver_newer(b, a):
        return "older"
    if _ver_newer(a, b):
        return "newer"
    return "different"


def shared_version_note(pack, local_ver):
    st = shared_version_state(pack.get("version"), local_ver)
    pv = pack.get("version") or "?"
    if st == "same":
        return ""
    if st == "older":
        return ("⚠ هذا التعريب لإصدار أقدم (v%s) وعندك v%s: معظم النصوص جاهزة، والجديد يُترجم آلياً." % (pv, local_ver))
    if st == "newer":
        return ("⚠ هذا التعريب لإصدار أحدث (v%s) وعندك v%s: قد لا تُستخدم كل ترجماته." % (pv, local_ver))
    if st == "different":
        return "⚠ إصدار التعريب (v%s) يختلف عن إصدار لعبتك (v%s)." % (pv, local_ver)
    if pack.get("version") and not local_ver:
        return "التعريب لإصدار v%s، وإصدار لعبتك غير معروف." % pv
    return ""


def _pack_score(p, ver):
    import math
    st = shared_version_state(p.get("version"), ver)
    return ((1 if p.get("reviewed") else 0),
            {"same": 3, "older": 2, "unknown": 1, "different": 1, "newer": 0}.get(st, 0),
            (p.get("rating") or 0) * math.log(2 + (p.get("votes") or 0)),
            p.get("count") or 0, p.get("updated") or 0)


def shared_lookup(root, allow_net=True, packs=None):
    """أفضل تعريب مشترك لهذه اللعبة: dict فيه pack و match (id|name) و note (تنبيه الإصدار)، أو None."""
    ids, nkey, _name, ver, _eng = shared_identity(root)
    packs = shared_index(allow_net=allow_net) if packs is None else packs
    by_id = [p for p in packs if p.get("key") in ids or set(p.get("keys") or []) & set(ids)]
    match = "id"
    if not by_id and nkey and len(nkey) >= 4:
        # بالاسم فقط حين لا نعرف معرّف لعبتنا، أو التعريب نفسه بلا معرّف أكيد
        by_id = [p for p in packs if p.get("name_key") == nkey and (not ids or not p.get("keys"))]
        match = "name"
    if not by_id:
        return None
    best = max(by_id, key=lambda p: _pack_score(p, ver))
    return {"pack": best, "match": match, "local_version": ver, "others": len(by_id) - 1,
            "note": shared_version_note(best, ver)}


def shared_summary(pack):
    bits = ["%s نص" % "{:,}".format(pack.get("count") or 0)]
    if pack.get("manual"):
        bits.append("%s تصحيح يدوي" % "{:,}".format(pack["manual"]))
    if pack.get("version"):
        bits.append("للإصدار v%s" % pack["version"])
    if pack.get("votes"):
        bits.append("⭐ %.1f (%d تقييم)" % (pack.get("rating") or 0, pack["votes"]))
    else:
        bits.append("بلا تقييمات بعد")
    if pack.get("author"):
        bits.append("من @%s" % pack["author"])
    return "  •  ".join(bits)


# ---------- التنزيل والتطبيق ----------
def _gunzip_limited(data, limit=SHARED_MAX_RAW):
    import zlib
    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
    out = d.decompress(data, limit + 1)
    if len(out) > limit or d.unconsumed_tail:
        raise RuntimeError("ملف التعريب أكبر من المسموح")
    return out


def shared_parse(raw_gz, sha=None):
    import hashlib
    if sha and hashlib.sha256(raw_gz).hexdigest() != sha:
        raise RuntimeError("ملف التعريب تالف (البصمة لا تطابق)")
    d = json.loads(_gunzip_limited(raw_gz).decode("utf-8"))
    if not isinstance(d, dict) or not isinstance(d.get("memory"), dict):
        raise RuntimeError("صيغة ملف التعريب غير معروفة")
    d["memory"] = {k: v for k, v in d["memory"].items() if isinstance(k, str) and isinstance(v, str) and v.strip()}
    d["manual"] = [x for x in (d.get("manual") or []) if isinstance(x, str)]
    d["names"] = [[a, b] for a, b in ((x[:2] if isinstance(x, list) and len(x) >= 2 else (None, None))
                                      for x in (d.get("names") or [])) if isinstance(a, str) and isinstance(b, str)]
    return d


def shared_download(pack, timeout=120):
    raw = _http_raw(shared_dl_url(pack.get("asset") or "pack-%s.json.gz" % pack["id"]), timeout=timeout)
    if len(raw) > SHARED_MAX_GZ * 2:
        raise RuntimeError("ملف التعريب أكبر من المسموح")
    return shared_parse(raw, pack.get("sha256"))


def shared_apply(root, payload, pack=None):
    """يدمج التعريب المشترك في ذاكرة اللعبة: يتقدّم على الترجمة الآلية، وتصحيحاتك اليدوية تبقى كما هي.
    يعيد عدد الترجمات التي أُضيفت أو تغيّرت."""
    mine = manual_load(root)
    mem = {k: v for k, v in payload.get("memory", {}).items()
           if k not in mine and code_intact(k, v) and (has_arabic(v) or not _has_words(k))}
    n = tr_merge_into(root, mem, prefer_local=False)
    man = {k: mem[k] for k in payload.get("manual") or [] if k in mem}
    if man:  # تصحيحات صاحب التعريب اليدوية تُعامل كتصحيحات يدوية هنا أيضاً (لا تستبدلها الترجمة الآلية)
        manual_mark(root, man)
    pairs = payload.get("names") or []
    if pairs:
        have = {a: b for a, b in names_load(root)}
        have.update({a: b for a, b in pairs if a and b})
        names_save(root, [[a, b] for a, b in have.items()])
        try:
            names_apply(root)
        except Exception:  # noqa
            pass
    if pack:
        lib_set(root, shared_pack={"id": pack.get("id"), "version": pack.get("version"), "sha256": pack.get("sha256"),
                                   "author": pack.get("author"), "applied": time.time()}, shared_declined=None)
    return n


def shared_should_offer(root):
    """نعرض التعريب المشترك على لعبة لم تُعرّب بعد (أو بالكاد)، ما لم يرفضه المستخدم لها."""
    if (cfg_get_safe("shared_offer", True) is False):
        return False
    e = lib_get(root) or {}
    if e.get("shared_pack") or e.get("shared_declined"):
        return False
    if (e.get("done") or 0) > 0 and (e.get("total") or 0) and e["done"] >= e["total"] * 0.5:
        return False
    try:
        path = tr_memory_path(root)
        if os.path.isfile(path) and len(tr_load(path)) >= 50:
            return False
    except Exception:  # noqa
        pass
    return True


# ---------- بناء ملف المشاركة ----------
def shared_build(root, game_key, version, note=""):
    """يجمع الذاكرة + التصحيحات اليدوية + الأسماء. يعيد (البيانات، الملف المضغوط)."""
    import gzip
    path = tr_memory_path(root)
    mem = tr_load(path) if os.path.isfile(path) else {}
    mem = {k: v for k, v in mem.items() if isinstance(v, str) and v.strip() and code_intact(k, v)
           and not re.search(r"[ﭐ-﷿ﹰ-﻿]", v)}  # النص الطبيعي فقط (لا الحروف المعالجة)
    man = manual_load(root)
    for k, v in man.items():  # التصحيح اليدوي هو الأصح دائماً
        if code_intact(k, v):
            mem[k] = v
    if len(mem) < 20:
        raise RuntimeError("الترجمات المحفوظة لهذه اللعبة قليلة جداً للمشاركة (%d). عرّبها أولاً." % len(mem))
    ids, nkey, name, _v, eng = shared_identity(root)
    keys = list(dict.fromkeys([game_key] + ids)) if game_key else ids
    payload = {"format": SHARED_FORMAT, "app": "GameArabizer", "app_version": VERSION,
               "game": {"key": keys[0] if keys else None, "keys": keys, "name_key": nkey, "name": name,
                        "engine": eng, "version": (version or "").strip() or None},
               "memory": mem, "manual": sorted(k for k in man if k in mem),
               "names": [[a, b] for a, b in names_load(root) if a and b], "note": (note or "").strip()[:500]}
    gz = gzip.compress(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8"), 9)
    if len(gz) > SHARED_MAX_GZ:
        raise RuntimeError("التعريب أكبر من الحد المسموح للمشاركة (%d ميغا)." % (SHARED_MAX_GZ // 1048576))
    return payload, gz


# ---------- تسجيل الدخول بـ GitHub (رمز على الشاشة، بلا كلمة مرور) ----------
def shared_client_id():
    return (cfg_get_safe("shared_gh_client_id") or SHARED_GH_CLIENT_ID or "").strip()


def _form_post(url, fields, timeout=30):
    data = urllib.parse.urlencode(fields).encode("ascii")
    req = urllib.request.Request(url, data=data, headers={"Accept": "application/json",
                                                         "User-Agent": "GameArabizer/" + VERSION})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


def gh_device_start():
    cid = shared_client_id()
    if not cid:
        raise RuntimeError("المشاركة غير مفعّلة في هذا الإصدار بعد (لا يوجد معرّف تطبيق GitHub).")
    d = _form_post("https://github.com/login/device/code", {"client_id": cid})
    if not d.get("device_code"):
        raise RuntimeError(d.get("error_description") or "تعذّر بدء تسجيل الدخول")
    return d


def gh_device_poll(device_code, interval=5, stop=None, deadline=900):
    """ينتظر حتى يوافق المستخدم في المتصفح. يعيد (الرمز، اسم الحساب)."""
    t_end = time.time() + deadline
    while time.time() < t_end:
        if stop is not None and stop.is_set():
            return None, None
        time.sleep(interval)
        d = _form_post("https://github.com/login/oauth/access_token",
                       {"client_id": shared_client_id(), "device_code": device_code,
                        "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
        if d.get("access_token"):
            me = _gh_api("GET", "https://api.github.com/user", d["access_token"])
            return d["access_token"], me.get("login")
        err = d.get("error")
        if err == "slow_down":
            interval += 5
        elif err != "authorization_pending":
            raise RuntimeError({"expired_token": "انتهت مهلة الرمز، حاول من جديد.",
                                "access_denied": "رُفض تسجيل الدخول."}.get(err, d.get("error_description") or err))
    raise RuntimeError("انتهت مهلة تسجيل الدخول.")


# ---------- الرفع والتقييم ----------
def _shared_my_issue(game_keys, login):
    """طلب سابق لهذا المستخدم لنفس اللعبة (فيُحدَّث بدل إنشاء طلب جديد، وتبقى تقييماته)."""
    for p in shared_index(allow_net=False):
        if p.get("author") == login and (p.get("key") in game_keys or set(p.get("keys") or []) & set(game_keys)):
            return p["id"]
    return None


def shared_upload(payload, gz, token, login=None, progress=None, stop=None):
    """يرفع التعريب: طلب (Issue) + أجزاء مضغوطة في تعليقات. يعيد رابط الطلب."""
    import base64
    import hashlib
    import uuid
    api = "https://api.github.com/repos/%s" % SHARED_REPO
    g = payload["game"]
    b64 = base64.b64encode(gz).decode("ascii")
    parts = [b64[i:i + SHARED_CHUNK] for i in range(0, len(b64), SHARED_CHUNK)]
    sha = hashlib.sha256(gz).hexdigest()
    sid = uuid.uuid4().hex[:12]
    num = _shared_my_issue(g.get("keys") or [], login) if login else None
    if num:
        try:
            st = _gh_api("GET", "%s/issues/%s" % (api, num), token)
            if st.get("state") != "open":
                num = None
        except Exception:  # noqa
            num = None
    if not num:
        body = ("<!-- arabizer-pack -->\n### 🎮 %s\n\n| | |\n|---|---|\n| المعرّف | `%s` |\n| الإصدار | %s |\n"
                "| المحرك | %s |\n| النصوص | %d |\n| تصحيحات يدوية | %d |\n| الأسماء | %d |\n\n%s\n\n"
                "_رُفع من «معرّب الألعاب» %s. للتقييم: علّق بـ `/rate 1-5`._"
                % (g.get("name"), g.get("key") or g.get("name_key"), g.get("version") or "?", g.get("engine") or "?",
                   len(payload["memory"]), len(payload["manual"]), len(payload["names"]),
                   payload.get("note") or "", VERSION))
        r = _gh_api("POST", api + "/issues", token, {"title": "🌍 تعريب مشترك: %s%s" % (
            g.get("name"), (" v" + g["version"]) if g.get("version") else ""), "body": body})
        num = r["number"]
    for i, part in enumerate(parts, 1):
        if stop is not None and stop.is_set():
            raise RuntimeError("أُلغي الرفع")
        txt = "<!-- arabizer-chunk sid=%s i=%d n=%d sha=%s -->\n```\n%s\n```" % (sid, i, len(parts), sha, part)
        for attempt in range(3):
            try:
                _gh_api("POST", "%s/issues/%s/comments" % (api, num), token, {"body": txt})
                break
            except urllib.error.HTTPError as ex:
                if ex.code in (403, 429) and attempt < 2:  # حد GitHub للإنشاء المتتابع
                    time.sleep(20 * (attempt + 1))
                    continue
                raise
        if progress:
            progress(i, len(parts))
        if i < len(parts):
            time.sleep(1.2)
    return "https://github.com/%s/issues/%s" % (SHARED_REPO, num)


def shared_rate(pack_id, stars, token, note=""):
    stars = max(1, min(5, int(stars)))
    body = "<!-- arabizer-rate %d -->\n%s (%d/5)%s" % (stars, "⭐" * stars, stars,
                                                     ("\n\n" + note.strip()[:1000]) if (note or "").strip() else "")
    _gh_api("POST", "https://api.github.com/repos/%s/issues/%s/comments" % (SHARED_REPO, pack_id), token, {"body": body})
