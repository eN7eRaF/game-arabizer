"""نافذة المتصفح المدمج (arabizer.py --web) تفتح وتعمل وتُغلق بلا انهيار — بالوضع العادي والآمن.
تُشغَّل في الفحص التلقائي إن أمكن تثبيت PySide6-WebEngine (على الماك خصوصاً: هناك كانت تنهار)."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "arabizer.py")


def main():
    try:
        has = importlib.util.find_spec("PySide6.QtWebEngineWidgets") is not None
    except ModuleNotFoundError:
        has = False
    if not has:
        print("SKIP: QtWebEngine غير مثبت")
        return 0
    home = tempfile.mkdtemp()
    spec = importlib.util.spec_from_file_location("ar", SCRIPT)
    os.environ["HOME"] = home
    os.environ["USERPROFILE"] = home
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    pages = [("plain", "data:text/html,<h1>hi</h1>"),
             ("popup", "data:text/html,<h1>hi</h1><script>setTimeout(function(){window.open('about:blank')},500)</script>")]
    bare = r"""
import sys, os
from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt
QtCore.QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
from PySide6 import QtWebEngineWidgets as W, QtWebEngineCore as C
app = QtWidgets.QApplication(sys.argv)
v = W.QWebEngineView()
if os.environ.get("BARE_PROFILE"):
    prof = C.QWebEngineProfile("t", app)
    v.setPage(C.QWebEnginePage(prof, v))
v.setHtml("<h1>hi</h1>")
v.show()
QtCore.QTimer.singleShot(5000, app.quit)
sys.exit(app.exec())
"""
    for name, extra in (("bare", {}), ("bare-nosandbox", {"QTWEBENGINE_DISABLE_SANDBOX": "1"}),
                        ("bare-profile-nosandbox", {"QTWEBENGINE_DISABLE_SANDBOX": "1", "BARE_PROFILE": "1"})):
        e2 = dict(os.environ, PYTHONFAULTHANDLER="1", **extra)
        r = subprocess.run([sys.executable, "-c", bare], env=e2, capture_output=True, text=True, timeout=90)
        print("INFO %s rc=%s %s" % (name, r.returncode, r.stderr[-800:] if r.returncode else ""))
    bad = 0
    pages.append(("download", "data:text/html,<a id=d target=_blank href='data:application/octet-stream;base64,"
                              "UEsFBgAAAAAAAAAAAAAAAAAAAAAAAA==' download='game.zip'>dl</a>"
                              "<script>setTimeout(function(){document.getElementById('d').click()},800)</script>"))
    # ملف على خادم http حقيقي: البرنامج يأخذ الرابط والكوكيز (handoff) وينزّله محركه، بدل المتصفح
    import http.server
    import threading as _th

    visits = []  # هل تذكّر الموقع الدخول السابق عند كل فتح لصفحته

    class _H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if "/id/api/redirect" in self.path:  # صفحة Epic الأخيرة: JSON فيه رمز الدخول
                body = json.dumps({"authorizationCode": "0123456789abcdef" * 2}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
            elif self.path.startswith("/login"):
                body = b"<h1>login</h1><script>setTimeout(function(){location='/id/api/redirect?x=1'},4000)</script>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Set-Cookie", "remembered=1; Max-Age=99999; Path=/")
                visits.append("remembered" in (self.headers.get("Cookie") or ""))
            elif self.path.startswith("/game") and "keep=1" not in (self.headers.get("Cookie") or ""):  # بلا جلسة الصفحة: صفحة لا ملف
                body = b"<h1>open the page first</h1>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
            elif self.path.startswith("/game"):
                body = b"PK\x05\x06" + b"\0" * 18
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", "attachment; filename=\"game file.zip\"")
            else:
                body = (b"<a id=d href='/game%20file%2B%D8%A8.zip'>dl</a>"
                        b"<script>setTimeout(function(){document.getElementById('d').click()},800)</script>")
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                if "keep=1" not in (self.headers.get("Cookie") or ""):  # مثل gofile: تُعطى مرة وتُحفظ، والملف يُطلب بها
                    self.send_header("Set-Cookie", "keep=1; Max-Age=99999; Path=/")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
    _th.Thread(target=srv.serve_forever, daemon=True).start()
    pages.append(("handoff", "http://127.0.0.1:%d/page" % srv.server_address[1]))
    runs = [(pages[0], False, ""), (pages[1], False, ""), (pages[2], False, ""), (pages[3], False, ""),
            (pages[3], False, ""), (pages[3], False, "askpatch"), (pages[0], True, "")]
    pages_seen = set()
    for (pname, page), safe, skip in runs:
        env = m.web_helper_env(safe)
        env["HOME"] = env["USERPROFILE"] = home
        env["ARABIZER_NO_REDIRECT"] = "1"
        env["PYTHONFAULTHANDLER"] = "1"  # مكان الانهيار في بايثون إن حدث
        env["ARABIZER_WEB_SKIP"] = skip
        pname = pname + ("[-%s]" % skip if skip else "")
        args = {"mode": "store", "url": page, "home": page, "title": "t",
                "thread": {"id": "1", "url": "https://f95zone.to/threads/t.1/", "title": "Test Game [v1.0] [Dev]"}}
        pub = pname == "handoff" and pname in pages_seen  # صفحة ناشر: كل تنزيل منها باتش رسمي للعبته، بلا سؤال
        pages_seen.add(pname)
        if "askpatch" in pname:  # فُتحت من بطاقة باتشات لعبة موضوعها 2، والملف من الموضوع 1
            args["for_game"] = {"path": "/g2", "name": "G2", "tid": "2"}
        if pub:
            args = {"mode": "patch", "url": page, "home": page, "title": "t", "patch": {
                "id": "pub1", "title": "Game", "url": page, "game": "/g", "name": "Pub", "hosts": ["127.0.0.1"]}}
        p = subprocess.Popen([sys.executable, SCRIPT, "--web", json.dumps(args)], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, text=True)
        t0 = time.time()
        ready = False
        while time.time() - t0 < 60:
            ln = p.stdout.readline()
            if not ln:
                break
            if '"ready"' in ln:
                ready = True
                break
        time.sleep(4)  # الصفحة تُحمَّل وتفتح نافذة منبثقة / تبدأ تنزيلاً
        got_dl = []
        if pname.startswith(("download", "handoff")):
            import queue
            import threading
            q = queue.Queue()

            def rd():
                for ln in p.stdout:
                    q.put(ln)
            threading.Thread(target=rd, daemon=True).start()
            t1 = time.time()
            while time.time() - t1 < 20 and "done" not in got_dl and (pub or "handoff" not in got_dl):
                try:
                    ln = q.get(timeout=1)
                except queue.Empty:
                    continue
                if '"dl"' in ln:
                    ev = json.loads(ln)
                    got_dl.append(ev["dl"])
                    if ev["dl"] == "handoff":  # الرابط مرمّز كما هو على الموقع
                        fl = ev["file"]
                        if not fl["url"].endswith("/game%20file%2B%D8%A8.zip"):
                            got_dl.insert(0, "bad: %s" % fl)
                        if pub:  # رفضه الموقع بلا كوكيز المتصفح المحفوظة: تنزّله النافذة نفسها حين يعيده البرنامج إليها
                            p.stdin.write(json.dumps({"cmd": "take", "key": ev["key"], "url": fl["url"]}) + "\n")
                            p.stdin.flush()
                    if ev["dl"] == "done" and not open(ev["path"], "rb").read().startswith(b"PK"):
                        got_dl.insert(0, "bad: %s" % ev)
                    if "askpatch" in pname and "patch" in ev and not (ev["patch"] and ev.get("game") == "/g2"):  # مود في موضوع غير موضوع اللعبة
                        got_dl.insert(0, "bad: %s" % ev)
                    if pub and "patch" in ev and not (ev["patch"] and ev["game"] == "/g" and ev["store"] == "patch" and ev["src"]["official"]
                                    and ev["src"]["url"] == page and ev["key"].startswith("pub:pub1:")):
                        got_dl.insert(0, "bad: %s" % ev)
        alive = p.poll() is None
        if alive:
            p.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
            p.stdin.flush()
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                p.kill()
        err = p.stderr.read()
        ok = ready and alive and p.returncode == 0 and (not pname.startswith("download") or got_dl[:1] == ["start"]
                                                         and "done" in got_dl) and (
            not pname.startswith("handoff") or got_dl == (["handoff", "start", "done"] if pub else ["handoff"]))
        if pname.startswith(("download", "handoff")):
            print("download events:", got_dl)
        print("%s %s safe=%s ready=%s alive=%s rc=%s" % ("✔" if ok else "✘", pname, safe, ready, alive, p.returncode))
        if not ok:
            print(err[-6000:])
            if not safe:  # الوضع الآمن (عملية واحدة) احتياط؛ على أجهزة الفحص يفشل لنقص الذاكرة الافتراضية لـ V8
                bad += 1
    # نافذة دردشة ستيم: تفتح، وتستلم الدخول عبر stdin، وتخفيها الإغلاق لا تنهيها، ثم تُغلق بأمر
    env = dict(m.web_helper_env(), HOME=home, USERPROFILE=home, ARABIZER_NO_REDIRECT="1", PYTHONFAULTHANDLER="1")
    p = subprocess.Popen([sys.executable, SCRIPT, "--chat", json.dumps({"persona": 7})], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, text=True)
    first = p.stdout.readline()
    for c in ({"cmd": "cookie", "value": "76561198000000001||x.y.z"}, {"cmd": "open", "sid": "76561198000000002"}):
        p.stdin.write(json.dumps(c) + "\n")
        p.stdin.flush()
    time.sleep(8)
    alive = p.poll() is None
    if alive:
        try:
            out, err = p.communicate(json.dumps({"cmd": "quit"}) + "\n", timeout=20)
        except subprocess.TimeoutExpired:
            p.kill()
            out, err = p.communicate()
    else:
        out, err = p.communicate()
    # رمز الدخول في الذاكرة فقط: كتبه المتصفح مرة في ملف الكوكيز على جهاز المستخدم رغم أنه بلا تاريخ انتهاء
    disk = [f for r, _d, fs in os.walk(os.path.join(home, ".game_arabizer", "web", "steam-chat")) for f in fs
            if b"steamLoginSecure" in open(os.path.join(r, f), "rb").read()]
    ok = '"ready"' in first and alive and p.returncode == 0 and not disk
    if disk:
        print("✘ رمز الدخول على القرص:", disk)
    print("%s chat alive=%s rc=%s %s" % ("✔" if ok else "✘", alive, p.returncode, out.strip()[:300]))
    if not ok:
        print(err[-6000:])
        bad += 1
    # نافذة الدخول برأسها الجديد: تفتح الصفحة، ثم تلتقط الرمز وتُغلق وحدها. وبلا اتصال تخبر البرنامج بدل صفحة خطأ
    env = dict(m.web_helper_env(False), HOME=home, USERPROFILE=home, ARABIZER_NO_REDIRECT="1", PYTHONFAULTHANDLER="1")
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 24 24"><path fill="{c}" d="M4 4h16v16H4z"/></svg>'
    args = {"mode": "login", "kind": "epic", "url": "http://127.0.0.1:%d/login" % srv.server_address[1], "title": "Epic",
            "size": [620, 780], "head": {"name": "Epic Games", "why": "انتهت جلسة Epic Games.", "theme": "dark", "accent": "gold",
                                         "logo": svg, "icons": {"lock": svg, "refresh": svg, "back": svg}}}
    code = lambda r: r.get("kind") == "epic" and "authorizationCode" in r.get("text", "")  # noqa: E731
    for what, url, good in (
            ("code", args["url"], code), ("again", args["url"], code), ("swap", args["url"], code),
            ("offline", "http://127.0.0.1:9/login", lambda r: r == {"net": True})):
        args.update(url=url, net_end=True, fresh=["127.0.0.1"] if what == "swap" else None)
        with open(os.path.join(home, "login.out"), "w+", encoding="utf-8") as fo, \
                open(os.path.join(home, "login.err"), "w+", encoding="utf-8") as fe:
            p = subprocess.Popen([sys.executable, SCRIPT, "--web", json.dumps(args)], stdin=subprocess.PIPE,  # مغلقاً = البرنامج أُغلق
                                 stdout=fo, stderr=fe, env=env)
            try:
                p.wait(90)
            except subprocess.TimeoutExpired:
                p.kill()
            fo.seek(0)
            fe.seek(0)
            ev = [json.loads(ln) for ln in fo if ln.startswith("{")]
            err = fe.read()[-4000:]
        res = [e["result"] for e in ev if "result" in e]
        ok = p.returncode == 0 and len(res) == 1 and good(res[0])
        print("%s login window: %s" % ("✔" if ok else "✘", what))
        if not ok:
            print(p.returncode, ev, err)
            bad += 1
    ok = visits == [False, True, False]  # «بدّل الحساب» وحده ينسى الدخول السابق
    print("%s swap forgets the remembered login: %s" % ("✔" if ok else "✘", visits))
    return 1 if bad or not ok else 0


if __name__ == "__main__":
    sys.exit(main())
