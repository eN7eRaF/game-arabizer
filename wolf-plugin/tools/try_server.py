#!/usr/bin/env python3
"""تجربة الإضافة على نسخة من لعبة، بلا فتح البرنامج: ‎`python3 try_server.py <مجلد النسخة> [المنفذ] [winmm.dll]`‎.

يركّب الإضافة ويترجم بكود البرنامج نفسه (install_wolf_live وLiveServer)، ويطبع كل جملة وترجمتها. ذاكرة البرنامج وإعداداته لا تُلمس:
كل ما يحفظه في مجلد مؤقت.
"""
import importlib.util
import json
import os
import sys
import tempfile
import threading

import fontTools.ttLib  # noqa: F401  قبل تغيير HOME: قد يكون مثبتاً للمستخدم وحده

HERE = os.path.dirname(os.path.abspath(__file__))


def program():
    os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="wolf-try-")
    spec = importlib.util.spec_from_file_location("arabizer", os.path.join(HERE, "..", "..", "arabizer.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    root = os.path.abspath(sys.argv[1])
    dll = os.path.abspath(sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "..", "build", "winmm.dll"))
    app = program()
    app.LIVE_PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 47821
    app._fresh_file = lambda *_a: dll
    app.lib_load = lambda: [{"engine": "wolf", "path": root}]
    if not app.install_wolf_live({"engine": "wolf", "root": root}):
        return 1
    live = app.LiveServer(lambda: app.Translator("google", source_lang="en"),
                          on_event=lambda kind, text: kind == "err" and print("خطأ", text, flush=True))
    post = live.wolf.post

    def told(body, gid, box, lead):
        out = post(body, gid, box, lead)
        text = app._wl_decode(body)[0]
        print(json.dumps([text, live.memory.get(text), box, out[1]], ensure_ascii=False), flush=True)
        return out
    live.wolf.post = told
    app.wolf_live_before_run(root, live)
    if not live.start():
        print("المنفذ مشغول")
        return 1
    print("http://127.0.0.1:%d/wolf" % app.LIVE_PORT, flush=True)
    threading.Event().wait()


if __name__ == "__main__":
    sys.exit(main())
