# @arabizer-part indent=0
# ---------------- مقاطع الفيديو: تمر عبر البرنامج بمهلة ----------------
# مشغّل Qt على Mac قرأ مقطع متجر من الشبكة بلا مهلة، وانتظرته الواجهة 5 دقائق (2027-01-01، 11:29 إلى 11:34: خيط QFFmpeg::Demuxer
# عالق في SSLRead). هنا يقرأ البرنامج المقطع بمهلته ويعطيه للمشغّل من 127.0.0.1، ويُقطع فوراً حين يُوقف.
MEDIA_STALL = 10  # ثوانٍ بلا بايت واحد: ينتهي الطلب، ولا ينتظر المشغّل
_MEDIA_TEXT = ("mpegurl", "dash+xml")


class MediaRelay:
    """وسيط محلي لمقطع واحد: url() رابطه للمشغّل، وcut() يقطع كل ما يُقرأ منه الآن فلا ينتظره المشغّل."""

    def __init__(self, stall=MEDIA_STALL):
        self.stall, self.key, self.socks, self.srv = stall, "", set(), None
        self.slow = False  # علق طلب ولم يصل بعده شيء: التالي ينتظر أقل، فالمشغّل يعيد القطعة مرات
        self.lock = threading.Lock()

    def url(self, url):
        """رابط المقطع عبر الوسيط. ما ليس من الشبكة، أو تعذر فتح الوسيط: الرابط نفسه."""
        if not re.match(r"https?://", url or ""):
            return url
        try:
            if self.srv is None:
                self._open()
        except OSError as ex:
            _diag("media relay: %r" % ex)
            return url
        if not self.key:
            self.key = os.urandom(12).hex()
        return self._local(url)

    def _local(self, url):
        scheme, rest = url.split("://", 1)
        return "http://127.0.0.1:%d/%s/%s/%s" % (self.srv.server_address[1], self.key, scheme, rest)

    def cut(self):
        """أُوقف المقطع: روابطه السابقة لا تعمل، وما يُقرأ منها الآن ينتهي فوراً."""
        import socket
        with self.lock:
            self.key, socks = "", list(self.socks)
        for s in socks:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def _open(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        relay = self

        class Pass(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                with relay.lock:
                    relay.socks.add(self.connection)
                try:
                    relay._serve(self)
                except OSError:  # المشغّل أغلق، أو قُطع المقطع
                    pass
                finally:
                    with relay.lock:
                        relay.socks.discard(self.connection)

            do_HEAD = do_GET

        class Srv(ThreadingHTTPServer):
            daemon_threads = True

        self.srv = Srv(("127.0.0.1", 0), Pass)
        threading.Thread(target=self.srv.serve_forever, daemon=True, name="media-relay").start()

    def _serve(self, h):
        import http.client
        import ssl
        m = re.match(r"/(\w+)/(https?)/(.+)", h.path)
        key = self.key
        if not m or not key or m.group(1) != key:
            return h.send_error(410)
        url = "%s://%s" % (m.group(2), m.group(3))
        hdrs = {k: h.headers[k] for k in ("Range", "User-Agent") if h.headers.get(k)}
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=hdrs, method=h.command),
                                       timeout=min(self.stall, 2) if self.slow else self.stall)
        except urllib.error.HTTPError as ex:
            ex.close()
            return h.send_error(ex.code)
        except (OSError, ValueError, http.client.HTTPException) as ex:
            _diag("media relay: %r" % ex)
            if isinstance(getattr(ex, "reason", None), ssl.SSLCertVerificationError):  # شهادات بايثون ناقصة: المشغّل يقرؤه بنفسه كما كان
                h.send_response(302)
                h.send_header("Location", url)
                return h.end_headers()
            self.slow = True
            return h.send_error(504)
        with r:
            if r.geturl() != url:  # حُوّل الرابط: الروابط النسبية في القائمة تُحسب من مكانها الجديد
                h.send_response(302)
                h.send_header("Location", self._local(r.geturl()))
                return h.end_headers()
            kind, body = r.headers.get("Content-Type") or "", None
            if h.command == "GET" and (any(t in kind.lower() for t in _MEDIA_TEXT) or re.search(r"\.(m3u8|mpd)(\?|$)", url)):
                body = r.read(8 << 20).replace(b"https://", self._local("https://").encode())  # قطع بروابط كاملة: عبر الوسيط أيضاً
            h.send_response(200 if body is not None else r.status)
            for k in ("Content-Type", "Content-Range", "Accept-Ranges") + (() if body is not None else ("Content-Length",)):
                if r.headers.get(k):
                    h.send_header(k, r.headers[k])
            if body is not None:
                h.send_header("Content-Length", str(len(body)))
            h.end_headers()
            if h.command == "HEAD":
                return None
            if body is not None:
                return h.wfile.write(body)
            while key == self.key:
                try:
                    b = r.read1(65536)
                except OSError:
                    self.slow = True
                    raise
                if not b:
                    break
                self.slow = False
                h.wfile.write(b)
