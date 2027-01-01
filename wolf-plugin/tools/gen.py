#!/usr/bin/env python3
"""يولّد ما تحتاجه الإضافة قبل الترجمة: تمرير دوال winmm، وجدول الرموز المحجوزة للعربية.

الجدول من `S4_MAP` في `src/engines/system4.py` نفسه، فلا يختلف ما ترسمه الإضافة عما يكتبه البرنامج في الملفات.
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def s4_map():
    spec = importlib.util.spec_from_file_location("arabizer", os.path.join(HERE, "..", "..", "arabizer.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.S4_MAP


def table():
    """[(رمز Shift-JIS، حرف ويندوز له، الحرف العربي)] مرتبة بحرف ويندوز."""
    return sorted((ord(bytes((c >> 8, c & 0xFF)).decode("cp932")), c, ord(a)) for a, c in s4_map().items())


def main(out):
    os.makedirs(out, exist_ok=True)
    names = open(os.path.join(HERE, "..", "src", "winmm.txt"), encoding="ascii").read().split()
    with open(os.path.join(out, "winmm.def"), "w", encoding="ascii", newline="\n") as f:
        f.write("LIBRARY winmm.dll\nEXPORTS\n" + "".join("%s=px_%d\n" % (n, i) for i, n in enumerate(names)))
    with open(os.path.join(out, "proxy.s"), "w", encoding="ascii", newline="\n") as f:
        f.write(".intel_syntax noprefix\n.data\n.globl _proxy_to\n_proxy_to: .space %d\n.globl _proxy_names\n_proxy_names:\n"
                % (4 * len(names)))
        f.write("".join(".long s%d\n" % i for i in range(len(names))) + ".long 0\n.section .rdata,\"dr\"\n")
        f.write("".join("s%d: .asciz \"%s\"\n" % x for x in enumerate(names)) + ".text\n")
        for i in range(len(names)):
            f.write(".globl _px_%d\n_px_%d:\npushad\npushfd\ncall _plugin_init\npopfd\npopad\n"
                    "jmp dword ptr [_proxy_to+%d]\n" % (i, i, 4 * i))
    rows = table()
    with open(os.path.join(out, "artable.h"), "w", encoding="ascii", newline="\n") as f:
        f.write("#define AR_N %d\n" % len(rows))
        for name, k in (("ar_key", 0), ("ar_sjis", 1), ("ar_form", 2)):
            f.write("static const WORD %s[AR_N] = {%s};\n" % (name, ",".join("0x%x" % r[k] for r in rows)))


if __name__ == "__main__":
    main(sys.argv[1])
