"""خادم Amazon Games وهمي لفحوص test_core: دخول، وقائمة ألعاب، ونسخ بقوائم ملفات موقّعة، وتنزيل بأجزاء (Range).
مفتاح التوقيع للفحص وحده، من أعداد أولية معروفة، فلا سر فيه."""
import base64
import hashlib
import json
import lzma
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_PRIMES = [2 ** k - 1 for k in (1279, 521, 127, 89, 31)]
_N, _PHI = 1, 1
for _p in _PRIMES:
    _N, _PHI = _N * _p, _PHI * (_p - 1)
KEY = base64.b64encode(_N.to_bytes(256, "big")).decode()


def _sign(data):
    t = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(data).digest()
    m = b"\0\1" + b"\xff" * (253 - len(t)) + b"\0" + t
    return pow(int.from_bytes(m, "big"), pow(65537, -1, _PHI), _N).to_bytes(256, "big")


def _num(v):
    out = b""
    while v > 127:
        out, v = out + bytes([v & 127 | 128]), v >> 7
    return out + bytes([v])


def _f(n, v):
    if isinstance(v, int):
        return _num(n << 3) + _num(v)
    return _num(n << 3 | 2) + _num(len(v)) + v


def sha(b):
    return hashlib.sha256(b).hexdigest()


def manifest(files, packed=True, sign=_sign):
    body = _f(1, _f(1, b"main") + b"".join(
        _f(2, _f(1, p.encode()) + _f(2, 420) + _f(3, len(b)) + _f(4, b"2026") + _f(5, _f(1, 0) + _f(2, hashlib.sha256(b).digest())))
        for p, b in files.items()) + _f(3, _f(1, b"empty") + _f(2, 1)))
    head = (_f(1, _f(1, 1)) if packed else b"") + _f(3, _f(1, 0) + _f(2, sign(body)))
    return len(head).to_bytes(4, "big") + head + (lzma.compress(body) if packed else body)


SDK = {"Amazon Games Services\\Legacy\\FuelSDK_x64.dll": b"FUEL", "App\\launcher.exe": b"NO",
       "Amazon Games Services\\AmazonGamesSDK\\AmazonGamesSDK_x64.dll": b"AGSDK"}


class Amazon:
    """‎.log‎: كل طلب (الطريقة، المسار، الترويسات، الجسم). ‎.publish‎ ينشر نسخة من اللعبة."""

    def __init__(self):
        self.log, self.games, self.builds, self.live = [], [], {}, {}
        self.expired, self.damage, self.no_range, self.tokens, self.cut, self.sign = set(), {}, False, 0, 0, 0
        self.blobs = {}
        me = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _go(self):
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n)
                u = urllib.parse.urlparse(self.path)
                me.log.append((self.command, u.path, dict(self.headers), json.loads(raw) if raw else None))
                code, out = me.reply(u, me.log[-1][3] or {}, self.headers)
                body = out if isinstance(out, bytes) else json.dumps(out).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            do_GET = do_POST = _go
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.url = "http://127.0.0.1:%d" % self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, args=(0.05,), daemon=True).start()
        self.build("sdk", "S1", SDK)

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()

    def build(self, name, ver, files, **kw):
        self.builds[name] = (ver, manifest(files, **kw))
        self.blobs.update({sha(b): b for b in files.values()})
        self.live[name] = ver

    def add(self, pid, title, **kw):
        self.games.append({"id": "ent-" + pid, "product": dict({"id": pid, "title": title, "sku": "sku-" + pid, "productDetail": {
            "iconUrl": "https://img.test/%s.png" % pid, "details": {"backgroundUrl1": "https://img.test/%s-bg.jpg" % pid}}}, **kw)})

    def hits(self):
        return [p.rsplit("/", 1)[1] for _m, p, _h, _b in self.log if "/files/" in p and "/sdk/" not in p]

    def _down(self, name):
        self.sign += 1
        return {"versionId": self.builds[name][0], "downloadUrl": "%s/cdn/%s?Signature=S%d" % (self.url, name, self.sign)}

    def reply(self, u, b, hd):
        p = u.path
        if p == "/auth/register":
            if b["auth_data"]["authorization_code"] == "BAD":
                return 400, {"response": {"error": {"code": "InvalidValue", "message": "One or more invalid values"}}}
            chal = b["auth_data"]["code_verifier"]
            who = b["auth_data"]["authorization_code"]
            return 200, {"response": {"success": {
                "tokens": {"bearer": {"access_token": "A-" + who, "refresh_token": "Atnr|R-" + who, "expires_in": "3600"}, "mac_dms": {"x": chal}},
                "extensions": {"customer_info": {"given_name": "Mo", "user_id": "amzn1.account." + who, "name": "Mo A"},
                               "device_info": {"device_serial_number": b["registration_data"]["device_serial"]}}}}}
        if p == "/auth/token":
            if "gone" in self.expired:
                return 400, {"error_description": "The request has an invalid grant parameter : refresh_token", "error": "invalid_grant"}
            self.tokens += 1
            return 200, {"access_token": "A-new%d" % self.tokens, "expires_in": 3600, "token_type": "bearer"}
        if p == "/auth/deregister":
            return 200, {}
        if p.startswith("/dist") and p.endswith("/channel/87d38116-4cbf-4af0-a371-a5b498975346"):
            return 200, self._down("sdk")
        if p.startswith("/dist"):
            if hd["x-amzn-token"] in self.expired:
                return 401, {"message": "expired"}
            t = hd["X-Amz-Target"].rsplit(".", 1)[1]
            if t == "GetEntitlements":
                i = int(b["nextToken"] or 0)
                return 200, dict({"entitlements": self.games[i:i + 2]}, **({"nextToken": str(i + 2)} if i + 2 < len(self.games) else {}))
            if t == "GetGameDownload":
                return 200, self._down(b["entitlementId"][4:])
            if t == "GetLiveVersionIds":
                return 200, {"adgProductIdToVersionIdMap": {k: self.live[k] for k in b["adgProductIds"] if k in self.live}}
        if p.startswith("/cdn/"):
            name = p.split("/")[2]
            if "/files/" in p and urllib.parse.parse_qs(u.query)["Signature"][0] in self.expired:
                return 403, b"<Error/>"
            if p.endswith("/manifest.proto"):
                return 200, self.builds[name][1]
            h = p.rsplit("/", 1)[1]
            data = self.blobs[h]
            if self.damage.get(h, 0):
                self.damage[h] -= 1
                data = b"\0" + data[1:]
            r = hd.get("Range")
            if r and not self.no_range:
                a, z = r[6:].split("-")
                return 206, data[int(a):int(z) + 1]
            return 200, data
        return 404, b""
