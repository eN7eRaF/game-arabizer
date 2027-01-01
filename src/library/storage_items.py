# @arabizer-part indent=0
# ================= التخزين: بنود الصفحة. ماذا يمكن حذفه ولماذا، وحذف ما اختاره اللاعب، ونتيجته =================
def storage_items(stop=None):
    """ما يمكن تنظيفه الآن: [{"id"، "kind"، "name"، "why"، "size": ما سيتحرر، "safe": يعود وحده فيُحدد مسبقاً، "paths": مجلداته إن كان بعض النوع}].
    المؤقت بند لكل نوع، وما يحتاج قرار اللاعب بند لكل مجلد. الأكبر أولاً."""
    out = []
    for k, (title, why) in STORAGE_CLEAN.items():
        storage_breathe(stop)
        if stop is not None and stop():
            break
        if k == "tools":
            out += storage_tool_items(stop)
            continue
        got = storage_clean_list(k, stop=stop)
        if k not in STORAGE_ASK:
            n = sum(x["size"] for x in got)
            if n:
                out.append({"id": k, "kind": k, "name": title, "why": why, "size": n, "safe": True, "paths": None})
            continue
        for x in got:
            out.append(dict(x, id="%s:%s" % (k, x["path"]), safe=False, paths=[x["path"]]))
    return sorted(out, key=lambda x: (not x["safe"], -x["size"]))


def storage_final(x):
    """هل يتحرر حجم هذا البند فوراً؟ ما يعود وحده، والمحفوظ القديم على قرص بلا سلة. والباقي ينتظر في السلة."""
    return x["safe"] or x["kind"] == "kept"


def storage_clean_items(items, busy=(), wait=4.0):
    """يحذف هذه البنود وحدها ويقيس المساحة الحرة قبله وبعده. كل بند يُحسب من جديد لحظة حذفه: ما صار قيد الاستعمال يبقى.
    يعيد {"items": [البند + "done": ما حُذف، "left": لماذا بقي أو None]، "direct"، "trash"، "kept": مجلد على قرص بلا سلة أو None، "before"، "free"،
    "gained"}."""
    before = disk_free(CACHE_DIR) or 0
    res = []
    for x in items:
        info = {}
        try:
            n, err = storage_clean(x["kind"], busy=busy, only=x["paths"], info=info), None
        except Exception as ex:  # noqa
            n, err = 0, friendly_error(ex)
        left = None
        if not n:
            left = err or (
                "قيد الاستعمال الآن، فلم يُنقل. أعد التنظيف بعد إغلاق اللعبة" if not x["safe"] and storage_is_busy(x["paths"][0], busy) else
                "تعذر النقل إلى سلة المحذوفات، فبقي في مكانه" if not x["safe"] and os.path.exists(x["paths"][0]) else
                "قيد الاستعمال الآن، فلم يُحذف. أغلق المتصفح المدمج ثم أعد التنظيف" if x["kind"] == "web" and busy else
                "قيد الاستعمال الآن، فلم يُحذف. أعد التنظيف بعد انتهاء التعريب" if x["kind"] == "fonts" and busy else
                "قيد الاستعمال الآن، فلم يُحذف. أعد التنظيف بعد إغلاق اللعبة" if x["kind"] in ("tools", "profiles") and busy else
                "لم يبق منه ما يُحذف الآن")
        res.append(dict(x, done=n, left=left, kept=info.get("kept")))
    direct, trash = (sum(x["done"] for x in res if storage_final(x) == s) for s in (True, False))
    end, free = time.time() + wait, disk_free(CACHE_DIR) or 0
    while direct > 1 << 20 and free - before < direct * 0.95 and time.time() < end:  # macOS يحررها متأخراً قليلاً
        time.sleep(0.25)
        free = disk_free(CACHE_DIR) or 0
    return {"items": res, "direct": direct, "trash": trash,
            "kept": next((x["kept"] for x in res if x["kept"]), None), "before": before, "free": free, "gained": max(0, free - before)}


def storage_result_lines(r):
    """نتيجة التنظيف: [(الرقم، وصفه)]. الرقم الأول زيادة المساحة الحرة فعلاً، لا مجموع أحجام الملفات."""
    out = []
    if r["direct"] and r["gained"] >= r["direct"] / 2:
        out.append((fmt_size(r["gained"]), "تحرر فعلاً"))
    elif r["direct"]:  # شيء آخر يكتب على القرص الآن، أو قياس صغير: لا نقول إن المساحة زادت
        out.append((fmt_size(r["direct"]), "حُذف، ولم يظهر كله بعد في المساحة الحرة"))
    out.append((fmt_size(r["free"]), "المساحة الحرة الآن، وكانت \u2068%s\u2069" % fmt_size(r["before"])))
    if r["trash"]:
        out.append((fmt_size(r["trash"]), "في سلة المحذوفات، ويتحرر حين تفرغها" if not r.get("kept") else
                    "نُقل، ويتحرر حين تفرغ السلة أو تحذف مجلد \u2068%s\u2069" % KEPT_DIR))
    return out


def storage_bar(kinds, least=0.02):
    """أجزاء الشريط ودليله: [(الاسم، اللون، بايت)]. الأنواع الصغيرة تُجمع في «غيرها» حتى يُقرأ الدليل بنظرة."""
    total = sum(kinds.values()) or 1
    big = [(n, c, kinds.get(k, 0)) for k, n, c in STORAGE_KINDS if k != "other" and kinds.get(k, 0) >= total * least]
    rest = sum(kinds.values()) - sum(x[2] for x in big)
    return sorted(big, key=lambda x: -x[2]) + ([("غيرها", "#8A90A0", rest)] if rest else [])


def storage_note(data):
    """سطر تحت الدليل: هل الأحجام تقديرية، وما في المجلد ولم يصنعه البرنامج (بالاسم، ولا يُنظَّف)."""
    iso = lambda s: "\u2068%s\u2069" % s  # noqa: E731
    out = ["الأحجام تقديرية: نظام الملفات هنا يتشارك المساحة بين الملفات." if data.get("estimated") else
           "كل حجم هنا هو ما سيتحرر فعلاً من القرص."]
    big = [(n, s) for n, s in data.get("unknown") or [] if s >= 5 << 20]
    if big:
        out.append("في المجلد ملفات لم يصنعها البرنامج، ولا يلمسها: %s." % "، ".join(
            iso(("%s (%s)" % (n, fmt_size(s))).replace(" ", "\u00a0")) for n, s in big[:5]))
    return " ".join(out)


def open_trash():
    """يفتح سلة المحذوفات في مدير الملفات."""
    import subprocess
    cmd = ["/usr/bin/open", os.path.expanduser("~/.Trash")] if sys.platform == "darwin" else \
        ["explorer", "shell:RecycleBinFolder"] if os.name == "nt" else ["gio", "open", "trash:///"]
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as ex:
        _diag("trash: %r" % ex)
