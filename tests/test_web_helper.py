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
    page = ("data:text/html,<h1>hi</h1><a id=a href='https://example.com' target=_blank>x</a>"
            "<script>setTimeout(function(){window.open('about:blank')},500)</script>")
    bad = 0
    for safe in (False, True):
        env = m.web_helper_env(safe)
        env["HOME"] = env["USERPROFILE"] = home
        env["ARABIZER_NO_REDIRECT"] = "1"
        args = {"mode": "store", "url": page, "home": page, "title": "t"}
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
        time.sleep(4)  # الصفحة تُحمَّل وتفتح نافذة منبثقة
        alive = p.poll() is None
        if alive:
            p.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
            p.stdin.flush()
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                p.kill()
        err = p.stderr.read()[-3000:]
        ok = ready and alive and p.returncode == 0
        print("%s safe=%s ready=%s alive=%s rc=%s" % ("✔" if ok else "✘", safe, ready, alive, p.returncode))
        if not ok:
            print(err)
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
