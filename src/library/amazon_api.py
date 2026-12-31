# @arabizer-part indent=0
# ================= حساب Amazon Games: الدخول، وقائمة الألعاب، والاتصال بخدمة التوزيع =================
# واجهة Amazon Games نفسها (غير منشورة، والحقائق عنها من مشاريع مفتوحة بلا نقل كود). اللاعب يدخل في صفحة Amazon، فتعود برمز
# يُستعمل مرة واحدة مع PKCE، ويسجّل Amazon هذا الجهاز في حساب اللاعب. الخروج من البرنامج يحذف هذا التسجيل وحده.
AMAZON_API = "https://api.amazon.com"
AMAZON_DIST = "https://gaming.amazon.com/api/distribution"
AMAZON_RETURN = "https://www.amazon.com"
AMAZON_DEVICE = "A2UMVHOX7UP4V7"  # نوع الجهاز: برنامج Amazon Games لويندوز
AMAZON_APP = {"app_name": "AGSLauncher for Windows", "app_version": "1.0.0"}
AMAZON_UA = "AGSLauncher/1.0.0"
AMAZON_CODE = "openid.oa2.authorization_code"


class AmazonAuth:
    """محاولة دخول واحدة: ‎.url‎ صفحة الدخول، وlogin(رابط الصفحة التي عاد إليها) يكملها."""

    def __init__(self):
        import base64
        import hashlib
        import secrets
        self.serial = secrets.token_hex(16).upper()
        self.client = ("%s#%s" % (self.serial, AMAZON_DEVICE)).encode().hex()
        self.verifier = secrets.token_urlsafe(32)
        chal = base64.urlsafe_b64encode(hashlib.sha256(self.verifier.encode()).digest()).rstrip(b"=").decode()
        sel = "http://specs.openid.net/auth/2.0"
        self.url = "https://www.amazon.com/ap/signin?" + urllib.parse.urlencode({
            "openid.ns": sel, "openid.claimed_id": sel + "/identifier_select", "openid.identity": sel + "/identifier_select",
            "openid.mode": "checkid_setup", "openid.oa2.scope": "device_auth_access",
            "openid.ns.oa2": "http://www.amazon.com/ap/ext/oauth/2", "openid.oa2.response_type": "code",
            "openid.oa2.code_challenge_method": "S256", "openid.oa2.client_id": "device:" + self.client, "language": "en_US",
            "marketPlaceId": "ATVPDKIKX0DER", "openid.return_to": AMAZON_RETURN, "openid.pape.max_auth_age": 0,
            "openid.assoc_handle": "amzn_sonic_games_launcher", "pageId": "amzn_sonic_games_launcher",
            "openid.oa2.code_challenge": chal})

    def login(self, url):
        code = amazon_code(url)
        if not code:
            raise StoreError("الصق رابط الصفحة التي وصلت إليها بعد الدخول (فيه %s)." % AMAZON_CODE)
        old = store_account("amazon") and _amazon_session()
        acc = _store_login("amazon", code, verifier=self.verifier, client=self.client, serial=self.serial)
        if old:  # تسجيل الدخول السابق لا يبقى في قائمة أجهزة الحساب
            threading.Thread(target=amazon_release, args=old, daemon=True).start()
        return acc

    def close(self):
        pass


def amazon_code(url):
    """رمز الدخول من رابط صفحة Amazon التي يعود إليها، أو ""."""
    u = urllib.parse.urlparse(str(url or "").strip())
    if u.scheme != "https" or u.netloc != urllib.parse.urlparse(AMAZON_RETURN).netloc:
        return ""
    return (urllib.parse.parse_qs(u.query).get(AMAZON_CODE) or [""])[0]


def _amazon_oauth(form):
    """يبدل رمز الدخول أو يجدد رمز الوصول، بشكل الرد الذي تنتظره _store_keep. رمز التجديد لا يتبدل."""
    if form["grant_type"] == "refresh_token":
        return _sreq(AMAZON_API + "/auth/token", ua=AMAZON_UA, body=dict(
            AMAZON_APP, source_token=form["refresh_token"], source_token_type="refresh_token", requested_token_type="access_token"))
    r = _sreq(AMAZON_API + "/auth/register", ua=AMAZON_UA, body={
        "auth_data": {"authorization_code": form["code"], "client_domain": "DeviceLegacy", "client_id": form["client"],
                      "code_algorithm": "SHA-256", "code_verifier": form["verifier"], "use_global_authentication": False},
        "registration_data": dict(AMAZON_APP, device_model="Windows", device_name=None, device_serial=form["serial"],
                                  device_type=AMAZON_DEVICE, domain="Device", os_version="10.0.19044.0"),
        "requested_extensions": ["customer_info", "device_info"], "requested_token_type": ["bearer", "mac_dms"],
        "user_context_map": {}})
    ok = (r.get("response") or {}).get("success") or {}
    tok, who = (ok.get("tokens") or {}).get("bearer") or {}, (ok.get("extensions") or {}).get("customer_info") or {}
    if not tok.get("access_token") or not tok.get("refresh_token") or not who.get("user_id"):
        raise StoreError("رد Amazon ناقص.", http=400)
    return {"access_token": tok["access_token"], "refresh_token": tok["refresh_token"], "expires_in": tok.get("expires_in"),
            "displayName": who.get("given_name") or who.get("name") or "", "account_id": who["user_id"],
            "device": ((ok["extensions"].get("device_info") or {}).get("device_serial_number")) or form["serial"]}


def _amazon_session():
    """(رمز الوصول إن كان صالحاً، رمز التجديد) للدخول الحالي، أو None."""
    tok, exp = _store_access.get("amazon") or ("", 0)
    try:
        ref = (store_account("amazon") or {}).get("refresh") or secret_load("amazon")
    except StoreError:
        ref = ""
    tok = tok if time.time() < exp else ""
    return (tok, ref) if tok or ref else None


def amazon_release(tok, ref):
    """يحذف تسجيل البرنامج من أجهزة الحساب بعد الخروج أو تبديل الحساب. لا يمنع الخروج إن تعذر."""
    try:
        tok = tok or _amazon_oauth({"grant_type": "refresh_token", "refresh_token": ref})["access_token"]
        _sreq(AMAZON_API + "/auth/deregister", ua=AMAZON_UA, headers={"Authorization": "bearer " + tok},
              body={"request_metadata": AMAZON_APP})
    except Exception as ex:  # noqa
        _diag("amazon deregister: %r" % ex)


def amazon_call(target, body, path="/v2/public"):
    """طلب من خدمة توزيع ألعاب Amazon."""
    name = "AnimusEntitlementsService" if path == "/entitlements" else "AnimusDistributionService"
    space = "entitlement" if path == "/entitlements" else "external"
    for again in (True, False):
        try:
            return _sreq(AMAZON_DIST + path, ua=AMAZON_UA, body=body, headers={
                "X-Amz-Target": "com.amazon.animusdistributionservice.%s.%s.%s" % (space, name, target),
                "x-amzn-token": _store_token("amazon"), "UserAgent": "com.amazon.agslauncher.win/3.0.9202.1",
                "Content-Encoding": "amz-1.0"})
        except StoreError as e:
            if e.http == 401 and again:  # رُفض قبل وقته: رمز جديد مرة واحدة
                _store_access.pop("amazon", None)
                continue
            if not e.http:
                raise
            _diag("amazon %s: %s %s" % (target, e, e.code))
            raise StoreError("انتهت جلسة Amazon Games. ادخل من جديد." if e.http == 401 else "تعذر الوصول إلى Amazon Games الآن.")


def _amazon_owned(acc, progress=None):
    import hashlib
    hw = hashlib.sha256(str(acc.get("device") or "").encode()).hexdigest().upper()
    out, nxt = {}, None
    for _ in range(200):
        d = amazon_call("GetEntitlements", {
            "Operation": "GetEntitlements", "clientId": "Sonic", "syncPoint": None, "nextToken": nxt, "maxResults": 50,
            "productIdFilter": None, "keyId": "d5dc8b8b-86c8-4fc4-ae93-18c0def5314d", "hardwareHash": hw}, "/entitlements")
        for e in d.get("entitlements") or []:
            p = e.get("product") or {}
            det = p.get("productDetail") or {}
            more = det.get("details") or {}
            if not p.get("id") or not e.get("id") or p["id"] in out:
                continue
            icon = det.get("iconUrl") or ""
            out[p["id"]] = {"key": "amazon:" + p["id"], "store": "amazon", "id": p["id"], "title": p.get("title") or "لعبة بلا اسم",
                            "image": more.get("backgroundUrl1") or more.get("backgroundUrl2") or icon, "tall": icon, "url": "",
                            "dl_key": e["id"], "sku": p.get("sku") or "", "works": ["windows"]}  # ألعابه لويندوز وحده
        if progress:
            progress(len(out), 0)
        nxt = d.get("nextToken")
        if not nxt:
            break
    return list(out.values())
