#!/usr/bin/env python3
"""فحص نظافة الكود على الملف المبني arabizer.py (مساحة أسماء واحدة لكل وحدات src/).

    python3 tools/build.py && python3 tools/code_health.py

يطبع، مع مكان كل شيء في src/:
  - تعريفات لا يذكرها أي مكان (دوال، أصناف، ثوابت) — مرشحة للحذف بعد مراجعة
  - تعريفات مكررة بنفس الاسم (الأخيرة تطغى على الأولى بصمت — خطأ حقيقي)
  - import داخل دالة لا تستخدمه
  - متغير محلي يُسند ولا يُقرأ
لا يعدّل شيئاً. «لا يذكره أي مكان» يعني: الاسم لا يظهر ككلمة في arabizer.py (عدا تعريفه) ولا في tests/
ولا tools/ ولا سير العمل — حتى داخل النصوص، فلا تُحذف دالة تُستدعى بـ getattr(self, "اسم").
دوال يستدعيها Qt أو المكتبات بنفسها (paintEvent، createWindow، do_POST …) مستثناة.
"""
import ast
import collections
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# يستدعيها إطار العمل لا الكود: لا تُعد «غير مستخدمة»
FRAMEWORK = re.compile(r"Event$|^(find_class|redirect_request|do_GET|do_POST|log_message|columnCount|rowCount|data|"
                       r"headerData|flags|filterAcceptsRow|lessThan|expandingDirections|heightForWidth|sizeHint|hitButton|"
                       r"minimumSizeHint|createWindow|acceptNavigationRequest|interceptRequest|run|paint|"
                       r"itemAt|takeAt|addItem|count|setGeometry|hasHeightForWidth)$")


def load():
    src = open(os.path.join(ROOT, "arabizer.py"), encoding="utf-8").read()
    parts = {}
    exec([ln for ln in src.splitlines() if ln.startswith("_SRC_PARTS")][0], parts)
    table = parts["_SRC_PARTS"]

    def where(ln):
        best = ("?", ln)
        for name, start in table:
            if start <= ln:
                best = (name, ln - start + 2)
        return "src/%s:%d" % best
    return src, ast.parse(src), where


def unused_defs(src, tree, where):
    other = ""
    for f in glob.glob(os.path.join(ROOT, "tests", "*.py")) + glob.glob(os.path.join(ROOT, "tools", "*.py")) + \
            glob.glob(os.path.join(ROOT, ".github", "**", "*.*"), recursive=True):
        if os.path.basename(f) != "code_health.py":
            other += open(f, encoding="utf-8", errors="ignore").read() + "\n"
    words = collections.Counter(re.findall(r"[A-Za-z_]\w*", src))
    owords = collections.Counter(re.findall(r"[A-Za-z_]\w*", other))
    found = []

    def visit(body):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if not n.name.startswith("__") and not FRAMEWORK.search(n.name) and \
                        words[n.name] - 1 + owords[n.name] <= 0:
                    found.append((where(n.lineno), "دالة" if not isinstance(n, ast.ClassDef) else "صنف", n.name))
                visit(n.body)
    visit(tree.body)
    for n in tree.body:
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and not t.id.startswith("_") and words[t.id] - 1 + owords[t.id] <= 0:
                    found.append((where(n.lineno), "ثابت", t.id))
    return found


def duplicates(tree, where):
    out = []

    def walk(body, ctx):
        seen = {}
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if n.name in seen:
                    out.append((where(n.lineno), "مكرر (يطغى على %s)" % where(seen[n.name]), ctx + n.name))
                seen[n.name] = n.lineno
                walk(n.body, ctx + n.name + ".")
    walk(tree.body, "")
    return out


def _own(stmts):
    for st in stmts:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        yield st
        for f in ("body", "orelse", "finalbody"):
            v = getattr(st, f, None)
            if isinstance(v, list):
                yield from _own(v)
        for h in getattr(st, "handlers", None) or []:
            yield from _own(h.body)


def unused_locals(tree, where):
    out = []
    side_effect = {"pillow_avif", "PySide6"}  # import للتحقق من وجود المكتبة أو لتسجيل إضافة
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        loads = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Store)}
        decl = set()
        for n in ast.walk(fn):
            if isinstance(n, (ast.Global, ast.Nonlocal)):
                decl |= set(n.names)
        for st in _own(fn.body):
            if isinstance(st, (ast.Import, ast.ImportFrom)):
                for a in st.names:
                    nm = (a.asname or a.name).split(".")[0]
                    if nm not in loads and nm not in side_effect and nm != "*":
                        out.append((where(st.lineno), "import غير مستخدم في %s" % fn.name, nm))
            elif isinstance(st, (ast.Assign, ast.AnnAssign)):
                for t in (st.targets if isinstance(st, ast.Assign) else [st.target]):
                    if isinstance(t, ast.Name) and t.id not in loads and t.id not in decl and not t.id.startswith("_"):
                        out.append((where(st.lineno), "متغير لا يُقرأ في %s" % fn.name, t.id))
    return out


def main():
    src, tree, where = load()
    rows = duplicates(tree, where) + unused_defs(src, tree, where) + unused_locals(tree, where)
    for w, kind, name in sorted(rows):
        print("%-48s %-34s %s" % (w, kind, name))
    print("\n%d ملاحظة" % len(rows))
    return 1 if duplicates(tree, where) else 0


if __name__ == "__main__":
    sys.exit(main())
