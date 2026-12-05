# -*- coding: utf-8 -*-
"""مكتبة التعريبات المشتركة — معالجة الطلبات على GitHub Actions (بلا مكتبات خارجية).

يشغّله .github/workflows/shared-library.yml عند:
  * تعليق جديد على طلب: آخر جزء من تعريب مرفوع ← فحص ونشر، أو تقييم ← إعادة حساب المتوسط.
  * وسم/إغلاق/إعادة فتح طلب: «مراجع» يثبّت المراجعة، «مرفوض» أو الإغلاق يُخفيه من المكتبة.
  * كل ساعة (sweep): يلتقط ما فات (تشغيلات أُلغيت بسبب الازدحام) ويعيد حساب التقييمات.

التخزين: إصدار باسم shared-library فيه index.json وملف pack-<رقم الطلب>.json.gz لكل تعريب.
لا يُنفَّذ أي شيء من محتوى الطلب: البيانات تُقرأ JSON فقط وتُفحص قبل النشر.
"""
import base64
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

REPO = os.environ.get("GITHUB_REPOSITORY", "")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
API = "https://api.github.com"
TAG = "shared-library"
LABEL_PACK = "تعريب-مشترك"
LABEL_REVIEWED = "مراجع"
LABEL_REJECTED = "مرفوض"


def _env_int(k, d):
    try:
        return int(os.environ.get(k) or d)
    except ValueError:
        return d


REQUIRE_REVIEW = (os.environ.get("SHARED_REQUIRE_REVIEW") or "false").strip().lower() in ("1", "true", "yes")
MIN_ACCOUNT_DAYS = _env_int("SHARED_MIN_ACCOUNT_DAYS", 7)
DAILY_LIMIT = _env_int("SHARED_DAILY_LIMIT", 5)
BLOCKED = {x.strip().lower() for x in (os.environ.get("SHARED_BLOCKED") or "").split(",") if x.strip()}

MAX_GZ = 4 * 1024 * 1024
MAX_RAW = 48 * 1024 * 1024
MIN_ENTRIES, MAX_ENTRIES = 20, 300000
KEY_RX = re.compile(r"^(steam-\d{1,10}|f95-\d{1,10}|itch-[a-z0-9_-]{1,64}/[a-z0-9_-]{1,96})$")
CHUNK_RX = re.compile(r"<!-- arabizer-chunk sid=([0-9a-f]{6,32}) i=(\d+) n=(\d+) sha=([0-9a-f]{64}) -->\s*```\s*([A-Za-z0-9+/=\s]+?)\s*```")
RATE_RX = re.compile(r"<!-- arabizer-rate ([1-5]) -->|^\s*/rate\s+([1-5])\b", re.M)
AR_RX = re.compile(r"[؀-ۿﭐ-﷿ﹰ-﻿]")
LAT_RX = re.compile(r"[A-Za-z]{3,}")
URL_RX = re.compile(r"(?i)\b(?:https?://|www\.)\S+")
TOKEN_RX = re.compile(r"\{[^{}\s]{0,40}\}|%[-+ #0-9.]*[sdifx%]|\[[^\[\]\n]{1,40}\]|<[^<>\n]{1,60}>|\\[A-Za-z]{1,3}\[[^\]]{0,10}\]|\\[A-Za-z{}|.!<>^$]")


# ================= الفحص (يُستخدم أيضاً في tests/test_core.py) =================
def gunzip_limited(data, limit=MAX_RAW):
    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
    out = d.decompress(data, limit + 1)
    if len(out) > limit or d.unconsumed_tail:
        raise ValueError("الملف بعد فك الضغط أكبر من المسموح")
    return out


def _tokens(s):
    return sorted(m.group(0).lower() for m in TOKEN_RX.finditer(s))


def mem_sha(memory):
    return hashlib.sha256(json.dumps(memory, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def validate(payload):
    """يعيد (الأخطاء، الإحصاءات). لا أخطاء = صالح للنشر."""
    errs = []
    if not isinstance(payload, dict) or payload.get("format") != 1:
        return ["صيغة الملف غير معروفة"], {}
    g = payload.get("game")
    if not isinstance(g, dict):
        return ["بيانات اللعبة ناقصة"], {}
    keys = g.get("keys") or ([g["key"]] if g.get("key") else [])
    if not isinstance(keys, list) or not keys or len(keys) > 5 or not all(isinstance(k, str) and KEY_RX.match(k) for k in keys):
        errs.append("معرّف اللعبة مفقود أو غير صالح (رقم ستيم، أو رابط F95zone أو itch.io)")
    if g.get("key") and g.get("key") not in keys:
        errs.append("معرّف اللعبة غير متسق")
    for f, mx in (("name", 200), ("version", 40), ("engine", 40), ("name_key", 60)):
        v = g.get(f)
        if v is not None and (not isinstance(v, str) or len(v) > mx):
            errs.append("حقل %s غير صالح" % f)
    if g.get("version") and not re.match(r"^[\w .+\-]{1,40}$", g["version"]):
        errs.append("رقم الإصدار غير صالح")
    if g.get("name_key") and not re.match(r"^[a-z0-9-]{0,60}$", g["name_key"]):
        errs.append("مفتاح الاسم غير صالح")
    note = payload.get("note") or ""
    if not isinstance(note, str) or len(note) > 500 or URL_RX.search(note):
        errs.append("الملاحظة طويلة أو فيها روابط")
    mem = payload.get("memory")
    if not isinstance(mem, dict):
        return errs + ["لا توجد ترجمات"], {}
    if not (MIN_ENTRIES <= len(mem) <= MAX_ENTRIES):
        errs.append("عدد الترجمات (%d) خارج الحد المسموح (%d–%d)" % (len(mem), MIN_ENTRIES, MAX_ENTRIES))
    bad_types = sum(1 for k, v in mem.items() if not isinstance(k, str) or not isinstance(v, str)
                    or len(k) > 4000 or len(v) > 8000 or "\x00" in k or "\x00" in v)
    if bad_types:
        errs.append("%d ترجمة بصيغة غير صالحة أو طويلة جداً" % bad_types)
        return errs, {}
    words = [(k, v) for k, v in mem.items() if LAT_RX.search(k)]
    ar = sum(1 for _k, v in words if AR_RX.search(v))
    ratio = ar / len(words) if words else 1.0
    if words and ratio < 0.6:
        errs.append("نسبة النصوص المترجمة للعربية منخفضة (%d%%)" % round(ratio * 100))
    with_tok = [(k, v) for k, v in mem.items() if TOKEN_RX.search(k)]
    tok_ok = sum(1 for k, v in with_tok if _tokens(k) == _tokens(v))
    tok_ratio = tok_ok / len(with_tok) if with_tok else 1.0
    if with_tok and len(with_tok) >= 10 and tok_ratio < 0.85:
        errs.append("رموز الألوان/المتغيرات تالفة في %d%% من الترجمات" % round((1 - tok_ratio) * 100))
    links = sum(1 for k, v in mem.items() if any(u.group(0) not in k for u in URL_RX.finditer(v)))
    if links > 3:
        errs.append("فيه %d ترجمة تضيف روابط غير موجودة في الأصل" % links)
    manual = payload.get("manual") or []
    if not isinstance(manual, list) or len(manual) > len(mem) or not all(isinstance(x, str) and x in mem for x in manual):
        errs.append("قائمة التصحيحات اليدوية غير صالحة")
    names = payload.get("names") or []
    if not isinstance(names, list) or len(names) > 3000 or not all(
            isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) and 0 < len(y) <= 80 for y in x) for x in names):
        errs.append("قائمة الأسماء غير صالحة")
    stats = {"count": len(mem), "manual": len(manual) if isinstance(manual, list) else 0,
             "names": len(names) if isinstance(names, list) else 0,
             "arabic": round(ratio, 3), "tokens_ok": round(tok_ratio, 3)}
    return errs, stats


# ================= GitHub =================
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def gh(method, path, body=None, raw=None, ctype=None, accept="application/vnd.github+json", base=API):
    url = path if path.startswith("http") else base + path
    data = raw if raw is not None else (json.dumps(body).encode("utf-8") if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + TOKEN, "Accept": accept, "User-Agent": "arabizer-shared-library",
        "X-GitHub-Api-Version": "2022-11-28", "Content-Type": ctype or "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        out = r.read()
    if accept != "application/vnd.github+json":
        return out
    return json.loads(out.decode("utf-8") or "null")


def gh_pages(path):
    out, page = [], 1
    sep = "&" if "?" in path else "?"
    while True:
        chunk = gh("GET", "%s%sper_page=100&page=%d" % (path, sep, page))
        out += chunk
        if len(chunk) < 100 or page >= 30:
            return out
        page += 1


def get_release():
    try:
        return gh("GET", "/repos/%s/releases/tags/%s" % (REPO, TAG))
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    return gh("POST", "/repos/%s/releases" % REPO, {
        "tag_name": TAG, "name": "🌍 مكتبة التعريبات المشتركة",
        "body": "تُدار آلياً من سير العمل shared-library.yml — لا تعدّلها يدوياً.\n"
                "index.json فهرس التعريبات، وكل pack-N.json.gz تعريب مرفوع في الطلب رقم N.",
        "prerelease": True, "make_latest": "false"})


def asset_get(rel, name):
    a = next((x for x in rel.get("assets", []) if x["name"] == name), None)
    if not a:
        return None
    req = urllib.request.Request("%s/repos/%s/releases/assets/%s" % (API, REPO, a["id"]), headers={
        "Authorization": "Bearer " + TOKEN, "Accept": "application/octet-stream", "User-Agent": "arabizer-shared-library"})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code not in (301, 302, 307):
            raise
        loc = e.headers.get("Location")
    with urllib.request.urlopen(urllib.request.Request(loc, headers={"User-Agent": "arabizer-shared-library"}),
                                timeout=120) as r:  # رابط موقّع: بلا ترويسة التفويض
        return r.read()


def asset_put(rel, name, data, ctype):
    for a in rel.get("assets", []):
        if a["name"] == name:
            gh("DELETE", "/repos/%s/releases/assets/%s" % (REPO, a["id"]))
    up = "https://uploads.github.com/repos/%s/releases/%s/assets?name=%s" % (REPO, rel["id"], urllib.parse.quote(name))
    a = gh("POST", up, raw=data, ctype=ctype)
    rel["assets"] = [x for x in rel.get("assets", []) if x["name"] != name] + [a]
    return a


def load_index(rel):
    raw = asset_get(rel, "index.json")
    if not raw:
        return {"format": 1, "packs": [], "recent": {}}
    d = json.loads(raw.decode("utf-8"))
    d.setdefault("packs", [])
    d.setdefault("recent", {})
    return d


def save_index(rel, idx):
    idx["updated"] = int(time.time())
    cut = time.time() - 86400
    idx["recent"] = {u: [t for t in ts if t > cut] for u, ts in idx.get("recent", {}).items()}
    idx["recent"] = {u: ts for u, ts in idx["recent"].items() if ts}
    asset_put(rel, "index.json", json.dumps(idx, ensure_ascii=False, indent=0).encode("utf-8"), "application/json")


def comment(num, body):
    gh("POST", "/repos/%s/issues/%s/comments" % (REPO, num), {"body": body})


def labels(num, add=(), remove=()):
    if add:
        gh("POST", "/repos/%s/issues/%s/labels" % (REPO, num), {"labels": list(add)})
    for lb in remove:
        try:
            gh("DELETE", "/repos/%s/issues/%s/labels/%s" % (REPO, num, urllib.parse.quote(lb)))
        except urllib.error.HTTPError:
            pass


_AGE = {}


def account_days(login):
    if login not in _AGE:
        try:
            u = gh("GET", "/users/%s" % urllib.parse.quote(login))
            t = time.mktime(time.strptime(u["created_at"], "%Y-%m-%dT%H:%M:%SZ"))
            _AGE[login] = (time.time() - t) / 86400, u.get("type")
        except Exception:  # noqa
            _AGE[login] = (0, None)
    return _AGE[login]


def is_pack_issue(issue):
    return "<!-- arabizer-pack -->" in (issue.get("body") or "") and not issue.get("pull_request")


def entry_of(idx, num):
    return next((p for p in idx["packs"] if p.get("id") == num), None)


def visible_state(issue, ent):
    """يحدّث المراجعة/الإخفاء حسب الوسوم وحالة الطلب."""
    lbs = {x["name"] for x in issue.get("labels", [])}
    ent["reviewed"] = LABEL_REVIEWED in lbs and LABEL_REJECTED not in lbs
    if LABEL_REJECTED in lbs:
        ent["hidden"], ent["status"] = True, "rejected"
    elif issue.get("state") == "closed":
        ent["hidden"], ent["status"] = True, "closed"
    elif REQUIRE_REVIEW and not ent["reviewed"]:
        ent["hidden"], ent["status"] = True, "pending"
    else:
        ent["hidden"], ent["status"] = False, ("reviewed" if ent["reviewed"] else "auto")


def recount_ratings(issue, ent, comments=None):
    author = issue["user"]["login"]
    comments = comments if comments is not None else gh_pages("/repos/%s/issues/%s/comments" % (REPO, issue["number"]))
    votes = {}
    for c in comments:
        u = c["user"]
        if u["login"] == author or u.get("type") == "Bot":
            continue
        m = RATE_RX.search(c.get("body") or "")
        if not m:
            continue
        if account_days(u["login"])[0] < MIN_ACCOUNT_DAYS or u["login"].lower() in BLOCKED:
            continue
        votes[u["login"]] = int(m.group(1) or m.group(2))  # الأحدث يغلب
    ent["votes"] = len(votes)
    ent["rating"] = round(sum(votes.values()) / len(votes), 2) if votes else 0


# ================= معالجة تعريب مرفوع =================
def process_submission(rel, idx, issue, comments, sid, author):
    num = issue["number"]
    mine = [c for c in comments if c["user"]["login"] == author and CHUNK_RX.search(c.get("body") or "")]
    parts, sha, n = {}, None, None
    for c in mine:
        m = CHUNK_RX.search(c["body"])
        if m.group(1) == sid:
            parts[int(m.group(2))] = re.sub(r"\s+", "", m.group(5))
            n, sha = int(m.group(3)), m.group(4)

    def cleanup():
        for c in mine:  # الأجزاء لا حاجة لها بعد المعالجة (والطلب يبقى مقروءاً)
            try:
                gh("DELETE", "/repos/%s/issues/comments/%s" % (REPO, c["id"]))
            except urllib.error.HTTPError:
                pass

    def reject(why):
        idx.setdefault("recent", {}).setdefault(author, []).append(time.time())
        comment(num, "✘ لم يُنشر هذا التعريب:\n\n" + "\n".join("- " + w for w in why) +
                "\n\nعدّل التعريب في البرنامج وشاركه من جديد.")
        cleanup()
        return False

    if not n or set(parts) != set(range(1, n + 1)):
        return None  # لم تكتمل الأجزاء بعد (أو فاتنا جزء): ينتظر المسح الدوري
    if author.lower() in BLOCKED:
        return reject(["هذا الحساب ممنوع من المشاركة في المكتبة."])
    days, typ = account_days(author)
    if typ == "Bot" or days < MIN_ACCOUNT_DAYS:
        return reject(["حسابك في GitHub جديد: المشاركة متاحة للحسابات التي عمرها %d أيام أو أكثر." % MIN_ACCOUNT_DAYS])
    recent = [t for t in idx.get("recent", {}).get(author, []) if t > time.time() - 86400]
    if len(recent) >= DAILY_LIMIT:
        return reject(["وصلت الحد اليومي (%d مشاركات خلال 24 ساعة). حاول غداً." % DAILY_LIMIT])
    try:
        gz = base64.b64decode("".join(parts[i] for i in range(1, n + 1)), validate=True)
    except Exception:  # noqa
        return reject(["الملف المرفوع تالف."])
    if len(gz) > MAX_GZ:
        return reject(["الملف أكبر من المسموح (4 ميغا مضغوطاً)."])
    if hashlib.sha256(gz).hexdigest() != sha:
        return reject(["الملف المرفوع ناقص أو تالف (البصمة لا تطابق)."])
    try:
        payload = json.loads(gunzip_limited(gz).decode("utf-8"))
    except Exception as e:  # noqa
        return reject(["تعذّرت قراءة الملف: %s" % e])
    errs, stats = validate(payload)
    msha = mem_sha(payload.get("memory") or {})
    dup = next((p for p in idx["packs"] if p.get("mem_sha") == msha and p.get("id") != num and not p.get("hidden")), None)
    if dup:
        errs.append("هذا التعريب منشور من قبل بنفس محتواه (#%s)." % dup["id"])
    other = next((p for p in idx["packs"] if p.get("id") != num and p.get("author") == author and not p.get("hidden")
                  and set(p.get("keys") or []) & set(payload["game"].get("keys") or [])), None) if not errs else None
    if other:
        errs.append("لك تعريب منشور لهذه اللعبة (#%s): حدّثه من البرنامج بدل طلب جديد." % other["id"])
    if errs:
        return reject(errs)
    g = payload["game"]
    asset = asset_put(rel, "pack-%d.json.gz" % num, gz, "application/gzip")
    ent = entry_of(idx, num)
    changed = ent is not None and ent.get("mem_sha") != msha
    if ent is None:
        ent = {"id": num, "created": int(time.time())}
        idx["packs"].append(ent)
    ent.update({"key": g.get("key") or g["keys"][0], "keys": g["keys"], "name_key": g.get("name_key") or "",
                "name": g.get("name") or "", "engine": g.get("engine"), "version": g.get("version"),
                "author": author, "updated": int(time.time()), "sha256": sha, "mem_sha": msha, "size": len(gz),
                "asset": asset["name"], "app_version": str(payload.get("app_version") or "")[:20],
                "note": payload.get("note") or "", **stats})
    lbs = [LABEL_PACK]
    if changed and LABEL_REVIEWED in {x["name"] for x in issue.get("labels", [])}:
        labels(num, remove=[LABEL_REVIEWED])  # محتوى جديد يحتاج مراجعة جديدة
        issue["labels"] = [x for x in issue.get("labels", []) if x["name"] != LABEL_REVIEWED]
    labels(num, add=lbs)
    visible_state(issue, ent)
    recount_ratings(issue, ent)
    idx.setdefault("recent", {}).setdefault(author, []).append(time.time())
    cleanup()
    status = {"pending": "بانتظار مراجعة المشرف قبل ظهوره للجميع.",
              "auto": "ظهر الآن في المكتبة المشتركة لكل اللاعبين."}.get(ent["status"], "")
    comment(num, "✔ %s التعريب: %s نص، %d تصحيح يدوي، %d اسم — الإصدار %s.\n%s" % (
        "حُدِّث" if changed else "نُشر", "{:,}".format(stats["count"]), stats["manual"], stats["names"],
        g.get("version") or "غير محدد", status))
    return True


# ================= الأحداث =================
def handle_comment(ev):
    issue, c = ev["issue"], ev["comment"]
    if not is_pack_issue(issue):
        return
    body = c.get("body") or ""
    m = CHUNK_RX.search(body)
    rel = get_release()
    idx = load_index(rel)
    if m:
        if int(m.group(2)) != int(m.group(3)) or c["user"]["login"] != issue["user"]["login"]:
            return  # ليس الجزء الأخير، أو أجزاء من غير صاحب الطلب
        comments = gh_pages("/repos/%s/issues/%s/comments" % (REPO, issue["number"]))
        if process_submission(rel, idx, issue, comments, m.group(1), c["user"]["login"]) is not None:
            save_index(rel, idx)
    elif RATE_RX.search(body):
        ent = entry_of(idx, issue["number"])
        if ent:
            recount_ratings(issue, ent)
            save_index(rel, idx)


def handle_issue(ev):
    issue = ev["issue"]
    if not is_pack_issue(issue):
        return
    rel = get_release()
    idx = load_index(rel)
    ent = entry_of(idx, issue["number"])
    if not ent:
        return
    visible_state(issue, ent)
    save_index(rel, idx)


def sweep():
    """يلتقط الطلبات التي فاتتها المعالجة، ويعيد حساب التقييمات والحالات للطلبات المحدّثة حديثاً."""
    rel = get_release()
    idx = load_index(rel)
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 3 * 86400))
    for issue in gh_pages("/repos/%s/issues?state=all&since=%s" % (REPO, since)):
        if not is_pack_issue(issue):
            continue
        comments = gh_pages("/repos/%s/issues/%s/comments" % (REPO, issue["number"]))
        author = issue["user"]["login"]
        sids = []
        for c in comments:
            m = CHUNK_RX.search(c.get("body") or "")
            if m and c["user"]["login"] == author and m.group(1) not in sids:
                sids.append(m.group(1))
        if sids and issue.get("state") == "open":
            process_submission(rel, idx, issue, comments, sids[-1], author)
            comments = gh_pages("/repos/%s/issues/%s/comments" % (REPO, issue["number"]))
        ent = entry_of(idx, issue["number"])
        if ent:
            visible_state(issue, ent)
            recount_ratings(issue, ent, comments)
    save_index(rel, idx)


def main():
    name = os.environ.get("GITHUB_EVENT_NAME", "")
    ev = {}
    if os.environ.get("GITHUB_EVENT_PATH") and os.path.isfile(os.environ["GITHUB_EVENT_PATH"]):
        ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
    if name == "issue_comment" and ev.get("action") == "created":
        handle_comment(ev)
    elif name == "issues":
        handle_issue(ev)
    elif name in ("schedule", "workflow_dispatch"):
        sweep()


if __name__ == "__main__":
    if not REPO or not TOKEN:
        sys.exit("GITHUB_REPOSITORY / GITHUB_TOKEN مطلوبان")
    main()
