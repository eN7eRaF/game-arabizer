#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني arabizer.py (الملف الواحد الذي يصل للمستخدمين ويتحدّث تلقائياً) من الوحدات في src/.

    python3 tools/build.py           يكتب arabizer.py
    python3 tools/build.py --check   يتأكد أن arabizer.py المرفوع مطابق للوحدات (يستخدمه الفحص التلقائي)

لماذا ملف واحد؟ كل النسخ المثبتة عند المستخدمين تحدّث نفسها بتنزيل arabizer.py وحده من GitHub،
ومشغّلات الماك وويندوز ولينكس تفتح arabizer.py مباشرة. لو وُزّع البرنامج كوحدات منفصلة لتعطّل
التحديث عند كل من لديه إصدار قديم. لذلك نكتب ونعدّل في src/ والتوزيع يبقى ملفاً واحداً كما هو.

ترتيب الوحدات في src/MANIFEST.txt. أول سطر في كل وحدة:
    # @arabizer-part indent=N
وحدات واجهة Qt تقع داخل الدالة qt_gui (أو داخل الصنف Main)، فتُكتب في الوحدة بلا إزاحة
ويضيف البناء N مسافة لكل سطر برمجي (لا يمس الأسطر التي تقع داخل نص متعدد الأسطر).
"""
import io
import os
import re
import sys
import tokenize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
OUT = os.path.join(ROOT, "arabizer.py")
HEAD_RX = re.compile(r"^# @arabizer-part indent=(\d+)[^\n]*\n")


def string_interior_lines(text):
    """أرقام الأسطر (تبدأ من 1) التي يبدأ أولها داخل نص متعدد الأسطر — لا تُزاح ولا تُعدّل."""
    rows, depth, f_start = set(), 0, None
    toks = tokenize.generate_tokens(io.StringIO(text).readline)
    fs_start = getattr(tokenize, "FSTRING_START", -1)
    fs_end = getattr(tokenize, "FSTRING_END", -2)
    ts_start = getattr(tokenize, "TSTRING_START", -3)
    ts_end = getattr(tokenize, "TSTRING_END", -4)
    for t in toks:
        if t.type in (fs_start, ts_start):
            if depth == 0:
                f_start = t.start[0]
            depth += 1
        elif t.type in (fs_end, ts_end):
            depth -= 1
            if depth == 0 and t.end[0] > f_start:
                rows.update(range(f_start + 1, t.end[0] + 1))
        elif t.type == tokenize.STRING and depth == 0 and t.end[0] > t.start[0]:
            rows.update(range(t.start[0] + 1, t.end[0] + 1))
    return rows


def indent_part(body, n):
    if not n:
        return body
    pad = " " * n
    inside = string_interior_lines(body)
    lines = body.split("\n")
    return "\n".join(ln if (i + 1) in inside or ln == "" else pad + ln for i, ln in enumerate(lines))


def dedent_part(body, n, first_line=1):
    """عكس indent_part (تستخدمه أداة التقسيم). يرفض أي سطر برمجي إزاحته أقل من n."""
    if not n:
        return body
    pad = " " * n
    inside = string_interior_lines(body)
    out = []
    for i, ln in enumerate(body.split("\n")):
        if (i + 1) in inside or ln == "":
            out.append(ln)
        elif ln.startswith(pad) and ln.strip():
            out.append(ln[n:])
        else:
            raise ValueError("السطر %d إزاحته أقل من %d: %r" % (first_line + i, n, ln[:60]))
    return "\n".join(out)


def manifest():
    names = []
    for ln in open(os.path.join(SRC, "MANIFEST.txt"), encoding="utf-8"):
        ln = ln.split("#", 1)[0].strip()
        if ln:
            names.append(ln)
    return names


def build_text():
    chunks = []
    for name in manifest():
        txt = open(os.path.join(SRC, name), encoding="utf-8", newline="").read()
        m = HEAD_RX.match(txt)
        if not m:
            raise SystemExit("%s: أول سطر يجب أن يكون «# @arabizer-part indent=N»" % name)
        body = txt[m.end():]
        if not body.endswith("\n"):
            raise SystemExit("%s: يجب أن ينتهي الملف بسطر جديد" % name)
        chunks.append(indent_part(body[:-1], int(m.group(1))) + "\n")
    # جدول الوحدات (أول سطر لكل وحدة في الملف المبني): تقارير الأخطاء تعرض مكان الخطأ في src/ لا في arabizer.py
    # يوضع قبل آخر وحدة (launch.py فيها تشغيل البرنامج) ليكون معرّفاً أثناء عمله؛ طوله 3 أسطر دائماً
    names, starts, line = manifest(), [], 1
    for i, (name, ch) in enumerate(zip(names, chunks)):
        if i == len(chunks) - 1:
            line += 3
        starts.append((name, line))
        line += ch.count("\n")
    chunks.insert(len(chunks) - 1, "\n# جدول الوحدات لتقارير الأخطاء (يكتبه tools/build.py)\n_SRC_PARTS = %r\n" % (starts,))
    text = "".join(chunks)
    compile(text, "arabizer.py", "exec")
    if not re.search(r'^VERSION = "[0-9.]+"', text[:4000], re.M):
        raise SystemExit('VERSION = "..." يجب أن يبقى في أول 4000 حرف (يقرؤه التحديث التلقائي)')
    return text


def main(argv):
    text = build_text()
    if "--check" in argv:
        cur = open(OUT, encoding="utf-8", newline="").read() if os.path.exists(OUT) else ""
        if cur != text:
            print("::error file=arabizer.py::arabizer.py لا يطابق src/ — شغّل: python3 tools/build.py ثم ارفع الناتج")
            return 1
        print("arabizer.py مطابق لـ src/ ✔")
        return 0
    with open(OUT + ".tmp", "w", encoding="utf-8", newline="") as f:
        f.write(text)
    if os.path.exists(OUT):
        os.chmod(OUT + ".tmp", os.stat(OUT).st_mode & 0o777)
    os.replace(OUT + ".tmp", OUT)
    print("كُتب arabizer.py (%d سطر) من %d وحدة" % (text.count("\n"), len(manifest())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
