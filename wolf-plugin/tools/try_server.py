#!/usr/bin/env python3
"""خادم تجربة للإضافة على لعبة حقيقية، بلا البرنامج: ‎`python3 wolf-plugin/tools/try_server.py [المنفذ]`‎.

يترجم بـ Google عبر مترجم البرنامج نفسه، ويطبع كل جملة وترجمتها. للتجربة وحدها: الالتفاف داخل المربع، والحفظ، والقاموس، والمراجعة
تأتي مع ربط الإضافة بالبرنامج (المرحلة 3).
"""
import http.server
import importlib.util
import json
import os
import re
import sys
import threading

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
RIGHT = b"\x01\x02\x15"
COLOR = 6                                                       # طول كود اللون
PLACE = re.compile(rb"(\x01\x05[\x1d\x1e]...)", re.S)           # «ابدأ الرسم من هنا»: ما بعده جملة مستقلة
HEAD = re.compile(rb"(?:\x01\x06.{5})*", re.S)
TAIL = re.compile(rb"(?:\x01\x06.{5}|\n)*\Z", re.S)


def program():
    spec = importlib.util.spec_from_file_location("arabizer", os.path.join(ROOT, "arabizer.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def decode(b):
    """النص وأكواده: اللون يصير ‎\\c[رقم]‎ وغيره ‎\\v[رقم]‎، وهما مما يحميه المترجم."""
    text, codes, i, run = "", [], 0, bytearray()
    while i < len(b):
        if b[i] == 1 and i + 1 < len(b):
            codes.append(b[i:i + 1 + b[i + 1]])
            text += run.decode("cp932", "replace") + "\\%s[%d]" % ("c" if b[i + 1] == COLOR else "v", len(codes))
            run = bytearray()
            i += 1 + b[i + 1]
        else:
            run.append(b[i])
            i += 1
    return text + run.decode("cp932", "replace"), codes


def encode(mod, text, codes):
    out, at = b"", 0
    colors = [c for c in codes if c[1] == COLOR]
    for m in re.finditer(r"\\[cv]\[(\d+)\]", text):
        n = int(m[1])
        out += mod.s4_encode(text[at:m.start()])
        out += codes[n - 1] if 0 < n <= len(codes) else (colors[-1] if colors else b"")
        at = m.end()
    return out + mod.s4_encode(text[at:])


class Live:
    def __init__(self, mod):
        self.mod, self.done, self.lock = mod, {}, threading.Lock()

    def sentence(self, text):
        with self.lock:
            ar = self.done.get(text)
        if ar is None:
            got = self.mod.Translator("google", source_lang="en").translate([text])
            got = got[0] if isinstance(got, tuple) else got
            ar = got.get(text) or ""
            with self.lock:
                self.done[text] = ar
            print(json.dumps([text, ar], ensure_ascii=False), flush=True)
        return ar

    def reply(self, body):
        """الجملة جاهزة للرسم، أو b"" إن لم يكن فيها ما يُترجم."""
        parts, out, changed = PLACE.split(body), [], False
        for i, part in enumerate(parts):
            head = HEAD.match(part).group(0)
            core = part[len(head):]
            tail = TAIL.search(core).group(0)
            core = core[:len(core) - len(tail)]
            text, codes = decode(core)
            words = re.search("[A-Za-z]{2}", re.sub(r"\\[cv]\[\d+\]", "", text))
            ar = self.sentence(text) if not i % 2 and words else ""
            if not self.mod.has_arabic(ar):
                out.append(part)
                continue
            changed = True
            lines = self.mod.arabize(ar, "reshape_reverse", 0).split("\n")
            right = RIGHT if len(parts) == 1 else b""
            out.append(head + b"\n".join(right + encode(self.mod, x, codes) for x in lines) + tail)
        return b"".join(out) if changed else b""


def main():
    live = Live(program())

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            try:
                out = live.reply(body)
                code = 200 if out else 204
            except Exception as ex:  # noqa: BLE001
                print("خطأ", repr(ex), flush=True)
                out, code = b"", 500
            self.send_response(code)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 47811
    print("http://127.0.0.1:%d/wolf" % port, flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
