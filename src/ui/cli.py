# @arabizer-part indent=0
# =====================================================================
# 8) سطر الأوامر
# =====================================================================
def cli(argv):
    ap = argparse.ArgumentParser(prog="arabizer", description=APP_NAME)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("gui", help="فتح الواجهة الرسومية")
    pl = sub.add_parser("play", help="فتح البرنامج وتشغيل لعبة معرّبة (اختصار Steam)، ثم الإغلاق بعد انتهائها")
    pl.add_argument("path")
    fx = sub.add_parser("fix", help="معالجة نص عربي جاهز (ربط + عكس)")
    fx.add_argument("text")
    fx.add_argument("--mode", default="reshape_reverse", choices=list(MODES))
    fx.add_argument("--wrap", type=int, default=0)
    r = sub.add_parser("run", help="تعريب ملفات أو مجلد لعبة")
    r.add_argument("inputs", nargs="+")
    r.add_argument("-o", "--out", default="arabized_output", help="مجلد الإخراج (لا تُعدَّل الملفات الأصلية)")
    r.add_argument("--engine", default="unity", choices=list(ENGINE_PRESETS))
    r.add_argument("--mode", choices=list(MODES), help="يتجاوز إعداد المحرك")
    r.add_argument("--wrap", type=int, default=0, help="عدد الأحرف قبل كسر السطر (0 = بدون)")
    r.add_argument("--strip-harakat", action="store_true")
    r.add_argument("--provider", default="none", choices=["none"] + list(PROVIDER_SPECS))
    r.add_argument("--region", default="", help="منطقة Azure Translator")
    r.add_argument("--api-key", default=os.environ.get("ARABIZER_API_KEY", ""))
    r.add_argument("--model", default="")
    r.add_argument("--base-url", default="", help="لخدمات متوافقة مع OpenAI مثل http://localhost:11434/v1")
    r.add_argument("--source-lang", default="auto")
    r.add_argument("--notes", default="", help="سياق اللعبة أو مسرد مصطلحات")
    r.add_argument("--memory", help="ملف ذاكرة الترجمة .json (يُقرأ ويُحفظ)")
    r.add_argument("--export-csv", help="تصدير النصوص لملف CSV للترجمة اليدوية ثم الخروج")
    r.add_argument("--import-csv", help="استيراد ترجمات من CSV (original,arabic)")
    a = ap.parse_args(argv)

    if a.cmd == "play":
        PLAY_ON_START[0] = os.path.abspath(a.path)
        return gui()
    if a.cmd == "fix":
        print(arabize(a.text, a.mode, a.wrap))
        return 0
    if a.cmd != "run":
        return gui()
    proj = Project()
    proj.add(a.inputs)
    if not proj.files:
        print("لم يُعثر على نصوص قابلة للترجمة.")
        return 1
    if a.memory and os.path.exists(a.memory):
        proj.load_memory(a.memory)
    if a.import_csv:
        print("استُورد %d ترجمة" % proj.import_csv(a.import_csv))
    if a.export_csv:
        proj.export_csv(a.export_csv)
        print("صُدِّر %d نص إلى %s" % (len(proj.sources()), a.export_csv))
        return 0
    if a.provider != "none":
        miss = proj.missing()
        print("ترجمة %d نص عبر %s ..." % (len(miss), a.provider))
        t = Translator(a.provider, a.api_key, a.model, a.base_url, a.source_lang, a.notes, region=a.region)
        res, errs = t.translate(miss, progress=lambda d, n: print("\r  %d/%d" % (d, n), end="", flush=True))
        print()
        proj.memory.update(res)
        for s, e in errs[:10]:
            print("  خطأ:", s[:40], "→", e)
        if a.memory:
            proj.save_memory(a.memory)
    mode = a.mode or ENGINE_PRESETS[a.engine][1] or "reshape_reverse"
    n = proj.export(a.out, mode, a.wrap, a.strip_harakat)
    print("تم: %d ملف في %s" % (n, os.path.abspath(a.out)))
    return 0


