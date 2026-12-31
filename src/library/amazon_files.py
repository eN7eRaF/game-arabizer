# @arabizer-part indent=0
# ================= ألعاب Amazon Games: تثبيت وتحديث وتحقق وتشغيل، بلا برنامج Amazon =================
# لكل نسخة قائمة ملفات (protobuf) موقّعة من Amazon، وفيها SHA-256 لكل ملف. المقارنة والتنزيل والنقل والتعريب هي نفسها التي لـ GOG
# (store_files_apply). ألعابه لويندوز وحده. ملف التشغيل ووسائطه في fuel.json داخل اللعبة.
AMAZON_PIECE = 8 << 20  # الملف الأكبر ينزل أجزاءً: يُستأنف من حيث توقف، وعلى عدة اتصالات
AMAZON_SDK_CHANNEL = "87d38116-4cbf-4af0-a371-a5b498975346"  # مكتبات Amazon التي تسأل عنها بعض ألعابه عند التشغيل
# المفتاح العام الذي توقّع به Amazon قوائم ملفاتها (RSA-2048، والأس 65537)
AMAZON_KEY = ("6fSRMUi3VpTtv9P4+KvMAcAIP4SYbTQfB1ns7vyUjsj8nrF2lGNtQTtGLnrNmM2ElZ2R7VmQtNiRtPMxToIWRajin0H0OyzGrHA8P6w96Mj4q1Je"
              "ORCzJeVFgLOBClCCMmB+5bJBWnJcq/sEMwu9gGynCeiYNLt7ZMVpL1GOsNjl+yLk7OMMGpMj1JWCVFfgYE9Lud1QZJllFAWhRBoTwTctAUZT"
              "ikObFUoBm+KEiCsKIcay4WOybvJwxTNBUl2GL8c+ihrT2ntLPpb9aIJE/gXU3Ihl5oXe/0P/QN0CRu/ybXWLiGzIYqKIok4nepkdo8V3gWR5"
              "5K801pOuck0Baw==")


# ---------- قائمة الملفات ----------
def _pb(b):
    """حقول رسالة protobuf: {رقم الحقل: [قيمه]}، أعداداً أو بايتات."""
    out, i = {}, 0

    def num():
        nonlocal i
        v = s = 0
        while True:
            c = b[i]
            i += 1
            v |= (c & 127) << s
            if c < 128:
                return v
            s += 7
    while i < len(b):
        k = num()
        w = k & 7
        if w == 0:
            v = num()
        else:
            n = {1: 8, 5: 4}.get(w) or (num() if w == 2 else None)
            if n is None or i + n > len(b):
                raise ValueError("protobuf")
            v = b[i:i + n]
            i += n
        out.setdefault(k >> 3, []).append(v)
    return out


def _amazon_signed(data, sig):
    """توقيع RSA (PKCS#1 v1.5) بـ SHA-256 من Amazon نفسها."""
    import base64
    import hashlib
    n = int.from_bytes(base64.b64decode(AMAZON_KEY), "big")
    want = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(data).digest()
    return len(sig) == 256 and pow(int.from_bytes(sig, "big"), 65537, n).to_bytes(256, "big") == \
        b"\0\1" + b"\xff" * (253 - len(want)) + b"\0" + want


def amazon_manifest(raw):
    """[(المسار، حجمه، بصمته)] من ‎manifest.proto‎. StoreError إن لم تكن موقّعة من Amazon أو تغيّرت صيغتها."""
    import lzma
    try:
        n = int.from_bytes(raw[:4], "big")
        head, body = _pb(raw[4:4 + n]), raw[4 + n:]
        if (_pb((head.get(1) or [b""])[0]).get(1) or [0])[0]:
            body = lzma.decompress(body)
        sig = _pb((head.get(3) or [b""])[0])
        if (sig.get(1) or [0])[0] or not _amazon_signed(body, (sig.get(2) or [b""])[0]):
            raise ValueError("signature")
        out = []
        for pk in _pb(body).get(1) or []:
            for f in _pb(pk).get(2) or []:
                f = _pb(f)
                h = _pb((f.get(5) or [b""])[0])
                hx = (h.get(2) or [b""])[0].hex()
                size = (f.get(3) or [0])[0]
                if (h.get(1) or [0])[0] or len(hx) != 64 and size:
                    raise ValueError("hash")
                out.append((f[1][0].decode("utf-8"), size, hx))
        return out
    except (ValueError, IndexError, KeyError, lzma.LZMAError, AttributeError, TypeError) as ex:
        _diag("amazon manifest: %r" % ex)
        raise StoreError("لم أستطع قراءة قائمة ملفات اللعبة من Amazon Games.")


def _amazon_get(url):
    return store_fetch(url, STORE_NAMES["amazon"], {"User-Agent": AMAZON_UA})


def _amazon_url(base, tail):
    """مسار تحت رابط التنزيل: الرابط موقّع، فما بعد ‎?‎ يبقى كما هو."""
    u = urllib.parse.urlsplit(base)
    return urllib.parse.urlunsplit(u._replace(path=u.path.rstrip("/") + tail))


def _amazon_entitlement(j):
    """رقم ملكية اللعبة: مع التنزيل، وإلا من قائمة الحساب."""
    ent = j.get("dl_key") or next((g.get("dl_key") for g in store_owned("amazon", True) if g["id"] == str(j["id"])), None)
    if not ent:
        raise StoreError("لم أجد «%s» في حسابك في Amazon Games." % j["title"])
    return ent


def _amazon_download(ent):
    d = amazon_call("GetGameDownload", {"entitlementId": ent, "Operation": "GetGameDownload"})
    if not d.get("downloadUrl") or not d.get("versionId"):
        raise StoreError("Amazon Games لم يُرجع رابط تنزيل اللعبة.")
    return d


def amazon_latest_ver(j):
    """رقم آخر نسخة، أو None إن لم يذكرها Amazon."""
    pid = str(j["id"])
    d = amazon_call("GetLiveVersionIds", {"adgProductIds": [pid], "Operation": "GetLiveVersions"})
    return (d.get("adgProductIdToVersionIdMap") or {}).get(pid)


def amazon_plan(j, src):
    """وصف آخر نسخة بالشكل الذي تنتظره store_files_apply."""
    out = {"ver": src.ver, "os": "windows", "name": "", "files": {}, "links": {},
           "keep": {"ent": src.ent, "sku": next((g.get("sku") for g in store_owned_cached("amazon") if g["id"] == str(j["id"])), "")}}
    cases = {} if os.name != "nt" else None
    for path, size, h in amazon_manifest(_amazon_get(_amazon_url(src.base, "/manifest.proto"))):
        rel = gog_rel(path)
        if rel:
            out["files"][_one_case(cases, rel)] = {"size": size, "chunks": [[h, size]] if size else []}
    if not out["files"]:
        raise StoreError("لم أستطع قراءة قائمة ملفات اللعبة من Amazon Games.")
    return out


# ---------- التنزيل ----------
class _AmazonParts:
    """ملفات Amazon لـ store_files_apply: كل ملف برابط بصمته، والكبير منها أجزاء تُفحص مجتمعة في آخره."""
    kind, headers = "amazon", {"User-Agent": AMAZON_UA}

    def __init__(self, ent):
        d = _amazon_download(ent)
        self.ent, self.ver, self.base = ent, d["versionId"], d["downloadUrl"]
        self.lock, self.turn = threading.Lock(), 0

    def jobs(self, plan, need):
        to = {}
        for rel in need:
            for h, size in plan["files"][rel]["chunks"]:
                to.setdefault((h, size), []).append(rel)
        out = []
        for (h, size), rels in to.items():
            for a in range(0, size, AMAZON_PIECE):
                n = min(AMAZON_PIECE, size - a)
                x = {"id": "%s:%d" % (h, a), "z": h, "zsize": n, "size": n, "whole": n == size, "to": [(r, a, 0, n) for r in rels]}
                if n != size:
                    x["range"] = (a, a + n)
                out.append(x)
        return out

    def reuse(self, j, plan, need, stage, jobs, done, stop):
        return [x for x in jobs if x["id"] not in done]

    def url(self, x, turn=0, dead=None):
        with self.lock:
            if dead == self.turn:  # الرابط الموقّع انتهى: غيره للنسخة نفسها
                d = _amazon_download(self.ent)
                if d["versionId"] != self.ver:
                    raise StoreError("صدرت نسخة أحدث من اللعبة أثناء التنزيل. أعد المحاولة لتنزيلها.")
                self.base, self.turn = d["downloadUrl"], self.turn + 1
            return _amazon_url(self.base, "/files/" + x["z"]), self.turn

    def take(self, x, b):
        import hashlib
        if len(b) < x["zsize"]:
            raise _DlRetry("انقطع الاتصال")
        return b if len(b) == x["zsize"] and (not x["whole"] or hashlib.sha256(b).hexdigest() == x["z"]) else None

    def recheck(self, plan, need, stage, jobs, stop):
        """الملفات التي نزلت أجزاءً: أرقام أجزاء ما خالف بصمته منها."""
        bad = set()
        for h, rel in {x["z"]: x["to"][0][0] for x in jobs if not x["whole"]}.items():
            if not all(_gog_parts_ok(_gog_staged(stage, rel), plan["files"][rel]["chunks"], stop)):
                bad.add(h)
        return [x["id"] for x in jobs if x["z"] in bad]


def amazon_files_run(j, stop, progress=None, log=print, say=None):
    """يثبّت لعبة Amazon أو يحدّثها أو يتحقق منها (j["verify"]). يعيد (المجلد، رسالة، تغييرات السجل)."""
    say = say or (lambda t: None)
    say("يقرأ قائمة الملفات")
    src = _AmazonParts(_amazon_entitlement(j))
    r = store_files_apply(j, amazon_plan(j, src), src, stop, progress, say)
    try:
        amazon_sdk()
    except Exception as ex:  # noqa — اللعبة سليمة، وتُطلب المكتبات من جديد عند تشغيلها
        _diag("amazon sdk: %r" % ex)
    if r[2]["did"] == "install":
        _amazon_prereq(r[0])
    return r


# ---------- التشغيل ----------
def _amazon_sdk_dir():
    return os.path.join(CACHE_DIR, "amazon", "sdk")


def amazon_sdk_ready():
    return os.path.isfile(os.path.join(_amazon_sdk_dir(), "version"))


def amazon_sdk():
    """ينزّل مكتبات Amazon التي تطلبها بعض ألعابه، أو يحدّثها. عامة بلا حساب."""
    import hashlib
    root = _amazon_sdk_dir()
    mark = os.path.join(root, "version")
    try:
        with open(mark, encoding="utf-8") as f:
            have = f.read()
    except OSError:
        have = ""
    d = json.loads(_amazon_get("%s/v2/public/download/channel/%s" % (AMAZON_DIST, AMAZON_SDK_CHANNEL)))
    if have and have == str(d.get("versionId")):
        return
    for path, _size, h in amazon_manifest(_amazon_get(_amazon_url(d["downloadUrl"], "/manifest.proto"))):
        rel = gog_rel(path)
        if not rel or not ("FuelSDK_x64.dll" in rel or "AmazonGamesSDK_" in rel):
            continue
        b = _amazon_get(_amazon_url(d["downloadUrl"], "/files/" + h))
        if hashlib.sha256(b).hexdigest() != h:
            raise StoreError("وصل ملف من Amazon Games تالفاً. أعد المحاولة لاحقاً.")
        p = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "wb") as f:
            f.write(b)
        os.replace(p + ".tmp", p)
    os.makedirs(root, exist_ok=True)
    _write_text(mark, str(d.get("versionId") or "1"))


def _json5(t):
    """JSON كما يكتبه مطورو ألعاب Amazon: بتعليقات وفواصل زائدة ومفاتيح بلا علامات."""
    out = []
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|//[^\n]*|/\*.*?\*/|[A-Za-z_$][\w$]*|[^"\'/A-Za-z_$]+|.', t, re.S):
        x = m.group()
        if x[0] == "'":
            x = '"' + x[1:-1].replace("\\'", "'").replace('"', '\\"') + '"'
        elif x[:2] in ("//", "/*"):
            continue
        elif (x[0].isalpha() or x[0] in "_$") and x not in ("true", "false", "null"):
            x = '"%s"' % x if re.match(r"\s*:", t[m.end():]) else x
        out.append((x, x[0] == '"'))
    s, i = "", 0
    while i < len(out):  # الفواصل الزائدة خارج النصوص وحدها
        k = i
        while k < len(out) and out[k][1] == out[i][1]:
            k += 1
        run = "".join(x for x, _q in out[i:k])
        s += run if out[i][1] else re.sub(r",(\s*[}\]])", r"\1", run)
        i = k
    return json.loads(s)


def amazon_fuel(root):
    """محتوى ‎fuel.json‎، أو {}."""
    try:
        with open(os.path.join(root, "fuel.json"), encoding="utf-8-sig") as f:
            d = _json5(f.read())
        return d if isinstance(d, dict) and isinstance(d.get("Main"), dict) else {}
    except (OSError, ValueError):
        return {}


def amazon_game_for(path):
    """سجل لعبة Amazon التي ثبّتها البرنامج في هذا المجلد: {dest, ver, ent, sku}، أو None."""
    p = os.path.abspath(path or "/")
    for f in glob.glob(os.path.join(glob.escape(CACHE_DIR), "amazon_files", "*.json")):
        try:
            with open(f, encoding="utf-8") as h:
                d = json.load(h)
            r = os.path.abspath(d["dest"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if p == r or p.startswith(r + os.sep):
            return d
    return None


def amazon_launch_exe(entry):
    """ملف تشغيل اللعبة كما حدده Amazon، أو None."""
    if entry.get("source") != STORE_NAMES["amazon"]:
        return None
    g = amazon_game_for(entry.get("path"))
    rel = gog_rel((amazon_fuel(g["dest"]).get("Main") or {}).get("Command")) if g else None
    exe = _path_any_case(g["dest"], rel) if rel and rel.lower().endswith(".exe") else None
    return exe if exe and os.path.isfile(exe) else None


def _path_any_case(root, rel):
    """المسار كما هو على القرص: fuel.json يكتبه بحروف قد تخالف أسماء الملفات (ويندوز لا يفرّق)."""
    p = root
    for x in rel.split("/"):
        try:
            names = os.listdir(p)  # لا exists: قرص الماك وويندوز يقبل الاسم المخالف فلا يُعرف الصحيح
        except OSError:
            names = []
        p = os.path.join(p, x if x in names else next((n for n in names if n.lower() == x.lower()), x))
    return p


def amazon_launch(entry, target):
    """(الوسائط، مجلد العمل أو None، متغيرات البيئة) للعبة Amazon، أو ([], None, {}) لغيرها. target: ما سيُشغَّل فعلاً."""
    g = amazon_game_for(entry.get("path")) if entry.get("source") == STORE_NAMES["amazon"] else None
    if not g:
        return [], None, {}
    exe = amazon_launch_exe(entry)
    win = (lambda p: p) if os.name == "nt" else (lambda p: "Z:" + p.replace("/", "\\"))  # القرص كما تراه بيئة ويندوز
    sdk = os.path.join(_amazon_sdk_dir(), "Amazon Games Services")
    env = {"AMAZON_GAMES_FUEL_ENTITLEMENT_ID": str(g.get("ent") or ""), "AMAZON_GAMES_FUEL_PRODUCT_SKU": str(g.get("sku") or ""),
           "AMAZON_GAMES_FUEL_DISPLAY_NAME": (store_account("amazon") or {}).get("name") or ""}
    if os.path.isdir(sdk):
        env.update(FUEL_DIR=win(os.path.join(sdk, "Legacy")), AMAZON_GAMES_SDK_PATH=win(os.path.join(sdk, "AmazonGamesSDK")))
    if not exe or os.path.abspath(exe) != os.path.abspath(target or ""):  # اختار اللاعب ملفاً آخر: وسائط الأول ليست له
        return [], None, env
    m = amazon_fuel(g["dest"])["Main"]
    sub = gog_rel(m.get("WorkingSubdirOverride"))
    cwd = _path_any_case(g["dest"], sub) if sub else g["dest"]
    return [str(x) for x in m.get("Args") or []], cwd if os.path.isdir(cwd) else None, env


def _amazon_prereq(root):
    """ويندوز: مكونات ترفقها اللعبة (Visual C++ وغيرها) يثبّتها مثبّتها هو، ويسأل ويندوز عن الإذن."""
    import subprocess
    for x in amazon_fuel(root).get("PostInstall") or [] if os.name == "nt" else []:
        rel = gog_rel((x or {}).get("Command"))
        exe = os.path.join(root, *rel.split("/")) if rel else ""
        if not os.path.isfile(exe):
            continue
        try:
            subprocess.run(subprocess.list2cmdline([exe] + [str(a) for a in x.get("Args") or []]), cwd=os.path.dirname(exe), shell=True,
                           timeout=1800, creationflags=_NOWIN)
        except (OSError, subprocess.SubprocessError) as ex:
            _diag("amazon prereq: %r" % ex)
