#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني GameArabizer.zip (رابط التحميل في README) من ملفات المستودع.
يستدعيه الفحص التلقائي عند النشر فقط، بعد نجاح كل الفحوص.

الأسماء بترميز UTF-8، وصلاحيات التنفيذ محفوظة (مشغّل الماك و Start-Linux.sh و arabizer.py)
حتى يعمل الملف بعد فك الضغط على الماك ولينكس مباشرة."""
import os
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "GameArabizer.zip")
TOP = "GameArabizer/"
FILES = [
    ("arabizer.py", 0o755),
    ("Start-Linux.sh", 0o755),
    ("Start-Windows.bat", 0o644),
    ("icon.ico", 0o644),
    ("دليل مفصل.md", 0o644),
    ("اقرأني - طريقة التشغيل.txt", 0o644),
    ("Game Arabizer.app/Contents/Info.plist", 0o644),
    ("Game Arabizer.app/Contents/MacOS/GameArabizer", 0o755),
    ("Game Arabizer.app/Contents/Resources/arabizer.py", 0o755),
    ("Game Arabizer.app/Contents/Resources/AppIcon.icns", 0o644),
]


def _dir_entry(z, name, stamp):
    zi = zipfile.ZipInfo(TOP + name, stamp)
    zi.create_system = 3
    zi.external_attr = (0o40755 << 16) | 0x10
    z.writestr(zi, b"")


def main():
    stamp = time.localtime()[:6]
    a = open(os.path.join(ROOT, "arabizer.py"), "rb").read()
    b = open(os.path.join(ROOT, "Game Arabizer.app/Contents/Resources/arabizer.py"), "rb").read()
    if a != b:
        raise SystemExit("نسخة تطبيق الماك من arabizer.py لا تطابق الأصل")
    tmp = OUT + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        _dir_entry(z, "", stamp)
        made = set()
        for rel, mode in FILES:
            parts = rel.split("/")[:-1]
            for i in range(1, len(parts) + 1):
                d = "/".join(parts[:i]) + "/"
                if d not in made:
                    made.add(d)
                    _dir_entry(z, d, stamp)
            zi = zipfile.ZipInfo(TOP + rel, stamp)
            zi.create_system = 3
            zi.external_attr = (0o100000 | mode) << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, open(os.path.join(ROOT, *rel.split("/")), "rb").read())
    with zipfile.ZipFile(tmp) as z:  # تحقق: كل الملفات سليمة
        bad = z.testzip()
        if bad:
            raise SystemExit("ملف تالف داخل الضغط: %s" % bad)
    os.replace(tmp, OUT)
    print("كُتب GameArabizer.zip (%d ملف، %.1f MB)" % (len(FILES), os.path.getsize(OUT) / 1e6))
    return 0


if __name__ == "__main__":
    sys.exit(main())
