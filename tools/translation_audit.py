#!/usr/bin/env python3
"""يقيس أخطاء الترجمة المتكررة في ترجمات محفوظة، لمقارنة إصدار بإصدار. قراءة فقط.

    python3 tools/translation_audit.py <مجلد .game_arabizer أو ملفات memory.json>  [--show 5]

يطبع أعداداً وحدها. جمل الألعاب خاصة: --show يعرض أمثلة على الشاشة، ولا تُنسخ إلى المستودع ولا إلى طلب دمج.
«يصلحها هذا الإصدار» = ما كان خاطئاً وتصححه القواعد الحالية، و«بقي» = ما لا تصل إليه."""
import glob
import json
import os
import random
import re
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tests"))

# (الاسم، الأصل، العربي الخاطئ): ما يبقى منها بعد الإصلاح هو العمل القادم
LEFT = [("كلمة إنجليزية داخل الترجمة", r"[a-z]{3}", r"(?<![\w\[{\\/.%<=])[a-z]{3,}(?![\w\]}=/.>(])"), ("«يو» مكان You", r"\byou\b", r"(?<![ء-ي])يو(?![ء-ي])"),
        ("«الخاص بك/بي» مكان الضمير", r"\b(?:your|my)\b", r"(?:ال)?خاصة? ب(?:ك|ي)(?![ء-ي])"), ("«أصعب» مكان harder", r"\bharder\b", r"[أا]صعب"), ("«رطب» مكان wet", r"\b(?:wet|thirsty)\b", r"رطب"),
        ("«حزب» مكان party", r"\bparty\b", r"(?:ال)?حزب"), ("«السكتة» مكان stroke", r"\bstrok", r"سكت(?:ة|ات) "), ("«برد» مكان chill", r"\bchill\b", r"برد")]


def files(args):
    for a in args:
        if os.path.isdir(a):
            for pat in ("memories/*.json", "screen/memory/*.json", "live_memory.json", "**/_arabizer_backup/memory.json"):
                yield from sorted(glob.glob(os.path.join(a, pat), recursive=True))
        else:
            yield a


def one(path):
    import harness
    harness.fresh_home()
    app = harness.load_app()
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return 0, {}
    d = d.get("memory", d) if isinstance(d, dict) else {}
    mem = {k: v for k, v in d.items() if isinstance(v, str) and re.search("[A-Za-z]{2}", k)}
    hits = {}

    def add(name, k, v):
        hits.setdefault(name, []).append((k, v))
    for k, v in list(mem.items()):
        new = app.saved_fix(k, v)
        if app.known_ui(k) == k and v != k and len(k) > 4:
            add("أسماء ملفات ورسائل مطوّر مترجمة (يصلحها هذا الإصدار)", k, v)
        elif new != v:
            add("كلمة أو صوت بمعنى آخر (يصلحها هذا الإصدار)", k, v)
        mem[k] = new
    if os.path.basename(path) != "live_memory.json":
        for k, v in app.game_repair(mem).items():
            add("جنس شخصية أو اسم بقي بالإنجليزية (يصلحها هذا الإصدار)", k, v)
    for name, src, bad in LEFT:
        s, b = re.compile(src, re.I), re.compile(bad)
        for k, v in mem.items():
            if s.search(k) and b.search(v):
                add("بقي: " + name, k, v)
    return len(mem), hits


def main():
    args, show = sys.argv[1:], 0
    if "--show" in args:
        i = args.index("--show")
        show, args = int(args[i + 1]), args[:i] + args[i + 2:]
    paths = list(files(args))
    if not paths:
        sys.exit(__doc__)
    total, hits = 0, {}
    with Pool(min(4, os.cpu_count() or 1)) as pool:
        for n, got in pool.imap_unordered(one, sorted(paths, key=os.path.getsize, reverse=True)):
            total += n
            for name, rows in got.items():
                hits.setdefault(name, []).extend(rows)
    print("%d ملف، %d نص إنجليزي" % (len(paths), total))
    for name, rows in sorted(hits.items(), key=lambda x: (x[0].startswith("بقي"), -len(x[1]))):
        print("%7d  %5.2f%%  %s" % (len(rows), 100.0 * len(rows) / max(1, total), name))
        for k, v in random.sample(rows, min(show, len(rows))):
            print("          %s ← %s" % (v[:90].replace("\n", " "), k[:90].replace("\n", " ")))


if __name__ == "__main__":
    main()
