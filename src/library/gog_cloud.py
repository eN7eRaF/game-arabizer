# @arabizer-part indent=0
# ================= الحفظ السحابي لألعاب GOG =================
# GOG يصف مجلدات الحفظ لكل لعبة (remote-config)، ويحفظ كل ملف مضغوطاً بـ gzip باسم «المجلد/المسار»، وبصمته بصمة المضغوط لا
# بصمة الحفظ، فلا تُقارن البصمتان مباشرة. ما يُرفع وما ينزل ومتى يُسأل اللاعب: src/library/cloud_sync.py.
GOG_CLOUD = "https://cloudstorage.gog.com/v1"
GOG_REMOTE = "https://remote-config.gog.com/components/galaxy_client/clients/%s?component_version=2.0.45"
# الخدمة لا تقبل إلا اسم برنامج GOG، و‎dont_sync_marker‎ كي لا يعدّ جهاز آخر ما رفعناه ملفاً رفعه هو
GOG_CLOUD_UA = "GOGGalaxyCommunicationService/2.0.13.27 (Windows_32bit) dont_sync_marker/true installation_source/gog"
GOG_CLOUD_GONE = "aadd86936a80ee8a369579c3926f1b3c"  # بصمة يضعها GOG مكان ملف حُذف
GOG_CLOUD_INFO_AGE = 7 * 86400
_cloud_secret = {}


# ---------- ما يقوله GOG عن اللعبة ----------
def gog_cloud_info(gid, os_, full=True):
    """{client, locs: [[الاسم، المكان]]} لنسخة اللعبة على هذا النظام (windows أو osx)، وlocs فارغة إن لم يكن لها حفظ سحابي.
    full: للمزامنة نفسها، فيلزم سر اللعبة في الذاكرة."""
    old = (cloud_state(gid).get("info") or {}).get(os_)
    if old and time.time() - old["t"] < GOG_CLOUD_INFO_AGE and (not full or not old["locs"] or old["client"] in _cloud_secret):
        return old
    b = gog_build(gid, os_)
    meta = gog_json(b["link"]) if b else {}
    client, locs = str(meta.get("clientId") or ""), []
    if client and meta.get("clientSecret"):
        _cloud_secret[client] = meta["clientSecret"]  # علني في وصف اللعبة، ولا حاجة لحفظه
        try:
            d = gog_json(GOG_REMOTE % urllib.parse.quote(client, safe=""))
        except DlLinkExpired:  # 404: لا إعداد لهذه اللعبة
            d = {}
        c = ((d.get("content") or {}).get("Windows" if os_ == "windows" else "MacOS") or {}).get("cloudStorage") or {}
        if c.get("enabled"):
            locs = [[str(x.get("name") or ""), str(x.get("location") or "")] for x in c.get("locations") or []]
            if not locs and os_ == "windows":  # المكان الذي تحفظ فيه مكتبة GOG نفسها. مكانه على الماك غير مؤكد فلا نخمّنه
                locs = [["__default", "<?APPLICATION_DATA_LOCAL?>/GOG.com/Galaxy/Applications/%s/Storage/Shared/Files" % client]]
    info = {"client": client, "locs": locs, "t": time.time()}
    _cloud_state_set(gid, info=dict(cloud_state(gid).get("info") or {}, **{os_: info}))
    return info


def _cloud_token(client):
    """(رمز اللعبة، رقم الحساب). رمز خاص باللعبة وحدها يبقى في الذاكرة، ولا يمس جلسة الحساب ولا رمزه (without_new_session)."""
    _gog_token()  # يجدد رمز الحساب إن انتهى، أو يقول إن الجلسة انتهت
    with _STORE_LOCK["gog"]:
        a = store_account("gog") or {}
        ref = a.get("refresh") or secret_load("gog")
        if not ref:
            raise StoreError("انتهت جلسة GOG. ادخل من جديد.")
        try:
            r = _sreq("https://auth.gog.com/token?" + urllib.parse.urlencode({
                "client_id": client, "client_secret": _cloud_secret[client], "grant_type": "refresh_token", "refresh_token": ref,
                "without_new_session": "1"}))
        except StoreError as ex:
            _diag("gog cloud token: HTTP %s" % ex.http)
            r = {}
    user = str(r.get("user_id") or a.get("id") or "")
    if not r.get("access_token") or not user:
        raise StoreError("لم يقبل GOG الدخول إلى حفظ هذه اللعبة الآن.")
    return r["access_token"], user


def gog_cloud_dirs(locs, where):
    """{اسم المجلد في السحابة: مكانه على الجهاز}، أو None إن لم نعرف مكان واحد منها: لا نزامن نصف حفظ."""
    out = {}
    for name, loc in locs:
        m = re.match(r"^\s*<\?(\w+)\?>[\\/]*(.*)$", loc)
        rel = gog_rel(m.group(2)) if m else None
        base = where.get(m.group(1).upper()) if m else None
        if not name or "/" in name or name in out or not rel or not base or re.search(r'[*?<>|"%]', rel):  # مجلد اللعبة كله ليس مجلد حفظ
            _diag("gog cloud: unknown save place %r" % loc)
            return None
        parts = rel.split("/")
        if m.group(1).upper() == "INSTALL" and parts[0].lower() == "contents" and not os.path.isdir(os.path.join(base, parts[0])):
            apps = [n for n in (os.listdir(base) if os.path.isdir(base) else []) if n.endswith(".app")]
            if len(apps) != 1:
                return None
            parts.insert(0, apps[0])
        p = _ci_join(base, parts)
        if os.path.lexists(p) and not os.path.isdir(p):
            return None
        out[name] = p
    return out or None


# ---------- الخادم ----------
def _cloud_time(s):
    """وقت ISO من GOG ← ثوانٍ، أو 0."""
    import datetime
    try:
        d = datetime.datetime.fromisoformat(re.sub(r"\.\d+", "", str(s or "").strip().replace("Z", "+00:00")))
        return (d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)).timestamp()
    except ValueError:
        return 0


def _cloud_http(method, url, headers, data=None):
    """(المحتوى كما هو محفوظ، ترويسات الرد). الأعطال العابرة تُعاد، وغيرها StoreError ومعه رمزه."""
    import http.client
    for wait in (1, 3, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers, method=method), timeout=30) as r:
                return r.read(), r.headers
        except urllib.error.HTTPError as ex:
            code = ex.code
            if code not in (408, 429, 500, 502, 503, 504) or wait is None:
                if code in (413, 507):
                    raise StoreError("حفظ هذه اللعبة أكبر من المساحة التي يعطيها GOG لها في السحابة.", http=code)
                raise StoreError("رفض GOG الطلب (%d)." % code, http=code)
        except (OSError, http.client.HTTPException) as ex:
            if wait is None:
                _diag("gog cloud: %r" % ex)
                raise StoreError("تعذر الوصول إلى سحابة GOG الآن.")
        time.sleep(wait)


class _GogCloud:
    """ملفات لعبة واحدة في سحابة GOG."""

    def __init__(self, token, user, client):
        self.url = "/".join((GOG_CLOUD, urllib.parse.quote(user, safe=""), urllib.parse.quote(client, safe="")))
        self.hd = {"Authorization": "Bearer " + token, "User-Agent": GOG_CLOUD_UA, "X-Object-Meta-User-Agent": GOG_CLOUD_UA}
        self.blank = False  # GOG يقول 404 لا قائمة فارغة
        self.mine, self.redo = None, False

    def _at(self, name):
        return self.url + "/" + urllib.parse.quote(name, safe="/")

    def files(self, dirs):
        """{«المجلد/المسار»: (البصمة، وقت التعديل)} لمجلدات هذه اللعبة وحدها."""
        try:
            d = json.loads(_cloud_http("GET", self.url, dict(self.hd, Accept="application/json"))[0].decode("utf-8") or "[]")
        except StoreError as ex:
            if ex.http != 404:
                raise
            d = []
        except ValueError:
            d = None
        if not isinstance(d, list):
            raise StoreError("لم أفهم قائمة الحفظ من GOG.")
        self.blank = not d
        out = {}
        for x in d:
            name = str(x.get("name") or "")
            loc, _, rel = name.partition("/")
            if loc in dirs and x.get("hash") != GOG_CLOUD_GONE:
                if gog_rel(rel) != rel:
                    raise StoreError("في سحابة هذه اللعبة ملف باسم لا يصلح على هذا الجهاز.")
                out[name] = (str(x.get("hash") or ""), _cloud_time(x.get("last_modified")))
        return out

    def raw(self, name):
        return _cloud_http("GET", self._at(name), dict(self.hd, **{"Accept-Encoding": "gzip"}))

    def get(self, name, want):
        """(محتوى الحفظ، وقت تعديله). لا يُقبل ملف لا تطابق بصمته."""
        import gzip
        import hashlib
        import zlib
        b, hd = self.raw(name)
        try:
            if hashlib.md5(b).hexdigest() != want.lower():
                raise ValueError("hash")
            return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b, _cloud_time(hd.get("X-Object-Meta-LocalLastModified"))
        except (OSError, EOFError, ValueError, zlib.error):
            ex = StoreError("وصل ملف حفظ ناقصاً من GOG. لم يتغير شيء على جهازك.")
            ex.bad_file = True
            raise ex

    def put(self, name, data, mtime):
        import datetime
        import gzip
        import hashlib
        z = gzip.compress(data, 6, mtime=0)
        h = hashlib.md5(z).hexdigest()
        _cloud_http("PUT", self._at(name), dict(self.hd, **{
            "Content-Type": "application/octet-stream", "Content-Encoding": "gzip", "Etag": h, "X-Object-Meta-LocalLastModified":
            datetime.datetime.fromtimestamp(int(mtime), datetime.timezone.utc).isoformat()}), z)
        return h

    def delete(self, name):
        try:
            _cloud_http("DELETE", self._at(name), self.hd)
        except StoreError as ex:
            if ex.http != 404:
                raise

    def flush(self):
        """كل ملف وصل وحده."""
