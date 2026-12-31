# @arabizer-part indent=0
# ================= الدخول إلى itch.io بطريقته الرسمية (https://itch.io/docs/api/oauth) =================
# اللاعب يوافق في صفحة itch.io، فتعود به إلى عنوان في هذا الجهاز وحده برمز يُستعمل مرة واحدة. لا سر للتطبيق: PKCE بدله.
ITCH_CLIENT = "2a36aa0d75ae4f05b3395f95160def80"  # رقم التطبيق في itch.io، ليس سراً
ITCH_CALLBACK = "/itch/callback"  # كما سُجّل في itch.io. المنفذ يتغير بسماح منه
ITCH_AUTH_URL = "https://itch.io/user/oauth"
# قراءة الاسم والألعاب والمجموعات وتنزيل الملفات. لا تعديل ولا شراء
ITCH_SCOPES = "profile:me profile:owned profile:collections collection:view game:view:uploads"


class ItchAuth:
    """محاولة دخول واحدة: ‎.url‎ صفحة الموافقة. on_done(الرمز، الخطأ) مرة واحدة من خيط الخادم: "" و"access_denied" = رفض اللاعب."""

    def __init__(self, on_done):
        import base64
        import hashlib
        import secrets
        import socketserver
        from http.server import BaseHTTPRequestHandler
        self.verifier, state, left = secrets.token_urlsafe(48), secrets.token_urlsafe(24), [on_done]

        class Back(BaseHTTPRequestHandler):
            timeout = 15  # المتصفح يفتح اتصالات لا يستعملها

            def log_message(self, *a):  # الرمز في العنوان: لا يُكتب في السجل
                pass

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
                code, err = q.get("code") or "", q.get("error") or ""
                ours = u.path == ITCH_CALLBACK and secrets.compare_digest(q.get("state", "").encode(), state.encode()) and (code or err)
                body = _itch_back_page(not err).encode() if ours else b""
                self.send_response(200 if ours else 404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
                self.wfile.flush()
                if ours:
                    try:
                        done = left.pop()
                    except IndexError:  # أعاد فتح الصفحة
                        return
                    done(code, err)

        class Srv(socketserver.ThreadingTCPServer):
            daemon_threads = True
        self.srv = Srv(("127.0.0.1", 0), Back)
        self.back = "http://127.0.0.1:%d%s" % (self.srv.server_address[1], ITCH_CALLBACK)
        chal = base64.urlsafe_b64encode(hashlib.sha256(self.verifier.encode()).digest()).rstrip(b"=").decode()
        self.url = ITCH_AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": ITCH_CLIENT, "scope": ITCH_SCOPES, "redirect_uri": self.back, "response_type": "code",
            "code_challenge": chal, "code_challenge_method": "S256", "state": state})
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()

    def login(self, code):
        """يبدل الرمز بمفتاح دائم محدود الصلاحية، ثم يدخل به."""
        r = _sreq("https://api.itch.io/oauth/token", form={
            "grant_type": "authorization_code", "code": code, "code_verifier": self.verifier, "redirect_uri": self.back,
            "client_id": ITCH_CLIENT})
        if not r.get("access_token"):
            raise StoreError("رد itch.io ناقص.", http=400)
        return itch_login(r["access_token"])

    def close(self):
        def job():
            self.srv.shutdown()
            self.srv.server_close()
        threading.Thread(target=job, daemon=True).start()


def _itch_back_page(ok):
    return ('<!DOCTYPE html><html lang="ar" dir="rtl"><meta charset="utf-8"><title>معرّب الألعاب</title>'
            '<body style="margin:0;height:100vh;display:grid;place-items:center;background:#141414;color:#eee;'
            'font:18px system-ui,sans-serif"><p>%s</p></body></html>'
            % ("تمت الموافقة. ارجع إلى معرّب الألعاب، والدخول يكتمل هناك." if ok else
               "لم يكتمل الدخول. أغلق هذه الصفحة وارجع إلى معرّب الألعاب."))
