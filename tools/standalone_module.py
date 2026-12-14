#!/usr/bin/env python3
"""وحدة Python مستقلة من وحدات src/ لتجربتها على جهاز المستخدم (بلا البرنامج كاملاً ولا Qt).

    python3 tools/build.py
    python3 tools/standalone_module.py src/engines/electron_js.py --with _read_text,_write_text \
        -o /mnt/user-data/outputs/ejmod.py

- الوحدات المذكورة تُنسخ كما هي (بالترتيب)، و--with ينسخ دوال/أصناف/ثوابت بأسمائها من arabizer.py المبني.
- --arabic يضيف src/core/arabic_text.py (arabize، _FORMS …) لوحدات تحتاج التشكيل.
- تبدأ الوحدة بـ import os, re, json, sys, struct, zlib وصنف Handler فارغ وثوابت بسيطة (VERSION، BACKUP_DIR).
يُرسل الملف بعدها إلى الجهاز (device_commit_files إلى ~/.game_arabizer/tmp/) — مهارة test-on-device.
"""
import argparse
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRE = '''import os, re, json, sys, struct, zlib, time
VERSION = "standalone"
BACKUP_DIR = "_arabizer_backup"
CACHE_DIR = os.path.join(os.path.expanduser("~"), ".game_arabizer")


class Handler:
    pass


'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modules", nargs="+", help="مسارات وحدات src/ (بالترتيب)")
    ap.add_argument("--with", dest="with_", default="", help="أسماء من arabizer.py مفصولة بفواصل")
    ap.add_argument("--arabic", action="store_true", help="أضف src/core/arabic_text.py")
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()
    parts = [PRE]
    if a.arabic:
        parts.append(open(os.path.join(ROOT, "src", "core", "arabic_text.py"), encoding="utf-8").read() + "\n\n")
    names = [n for n in a.with_.split(",") if n]
    if names:
        src = open(os.path.join(ROOT, "arabizer.py"), encoding="utf-8").read()
        lines = src.splitlines(keepends=True)
        found = set()
        for n in ast.parse(src).body:
            nm = getattr(n, "name", None)
            if nm is None and isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name):
                nm = n.targets[0].id
            if nm in names:
                parts.append("".join(lines[n.lineno - 1:n.end_lineno]) + "\n\n")
                found.add(nm)
        missing = set(names) - found
        if missing:
            sys.exit("لم أجد في arabizer.py: %s" % ", ".join(sorted(missing)))
    for m in a.modules:
        parts.append(open(os.path.join(ROOT, m) if not os.path.isabs(m) else m, encoding="utf-8").read() + "\n\n")
    out = "".join(parts)
    compile(out, a.out, "exec")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(out)
    print("✔ %s (%d سطر)" % (a.out, out.count("\n")))


if __name__ == "__main__":
    main()
