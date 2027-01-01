# @arabizer-part indent=0
# ================= أشكال عرض المكتبة ومقاساتها =================
# الشكل واحد للمكتبة كلها، ولكل شكل حجمه المحفوظ. الرسم في ui/lib_grid.py.
LIB_VIEWS = {
    # sizes: أقل عرض للبطاقة من الصغير إلى الكبير. ratio: ارتفاع الصورة إلى عرضها. gap: الفراغ بين البطاقات
    "cover": {"name": "أغلفة طولية", "icon": "viewCover", "sizes": (128, 168, 220, 280), "ratio": 1.5, "gap": 24,
              "wide": False, "text": True},
    "wide": {"name": "بطاقات عريضة", "icon": "viewWide", "sizes": (210, 280, 350, 450), "ratio": 215 / 460, "gap": 20,
             "wide": True, "text": True},
    # القائمة: sizes ارتفاع السطر
    "list": {"name": "قائمة", "icon": "viewList", "sizes": (44, 56, 72, 88), "ratio": 0, "gap": 0, "wide": True, "text": True},
    "mini": {"name": "مضغوط", "icon": "viewMini", "sizes": (66, 88, 110, 130), "ratio": 1.5, "gap": 10,
             "wide": False, "text": False},
}
LIB_SIZE = 1  # الحجم المعتاد لكل شكل


def lib_view_get(c, big=False):
    """(الشكل، رقم الحجم) من الإعدادات. الشاشة الكبيرة: أغلفة بحجمها المعتاد، ولا يتغير المحفوظ للنافذة."""
    v = c.get("lib_view")
    if big or v not in LIB_VIEWS:
        v = "cover"
    n = (c.get("lib_size") or {}).get(v, LIB_SIZE) if isinstance(c.get("lib_size"), dict) else LIB_SIZE
    if big or not isinstance(n, int) or not 0 <= n < len(LIB_VIEWS[v]["sizes"]):
        n = LIB_SIZE
    return v, n


def lib_view_put(c, view=None, size=None):
    """يحفظ الشكل أو حجم الشكل الحالي. يعيد True إن تغيّر شيء."""
    was = lib_view_get(c)
    v = view if view in LIB_VIEWS else was[0]
    c["lib_view"] = v
    if size is not None:
        sizes = c["lib_size"] if isinstance(c.get("lib_size"), dict) else {}
        c["lib_size"] = dict(sizes, **{v: max(0, min(int(size), len(LIB_VIEWS[v]["sizes"]) - 1))})
    return lib_view_get(c) != was


def list_cols(w, h, wide_btn=False):
    """{العمود: (x، العرض)} من اليمين لليسار، لسطر عرضه w وارتفاعه h. الضيق يترك وقت اللعب ثم المنصة وآخر مرة."""
    roomy = w >= 760
    want = [("img", 0), ("name", 0), ("state", 150 if roomy else 112)]
    if roomy:
        want += [("side", 100)] + ([("time", 92)] if w >= 900 else []) + [("last", 108)]
    want += [("btn", (128 if wide_btn else 96) if w >= 480 else 76), ("more", 30)]
    gap = 16 if roomy else 12
    left = w - 20 - gap * (len(want) - 1) - sum(x[1] for x in want)  # للصورة والاسم
    img = min(round((h - 14) * 460 / 215), max(40, left - 100))
    out, right = {}, w - 10
    for k, cw in want:
        cw = cw or (img if k == "img" else max(60, left - img))
        out[k] = (right - cw, cw)
        right -= cw + gap
    return out


# ---------------- صف «آخر ما لعبت» ----------------
LIB_RECENT_MAX = 15
_RECENT_WORDS = {"play": "لعبتها", "install": "ثُبّتت", "arabic": "اكتمل تعريبها"}


def lib_recent_list(items, n=LIB_RECENT_MAX):
    """[(اللعبة، السبب، وقته)] الأحدث أولاً: لُعبت أو ثُبّتت أو اكتمل تعريبها. كل لعبة مرة بأحدث سبب لها، وما حُذف من الجهاز
    لا يظهر. وقت لا نعرفه (0) ليس سبباً."""
    out = []
    for x in items:
        t, why = max(((x.get(k) or 0, w) for k, w in (("last_played", "play"), ("arabized_at", "arabic"),
                                                      ("installed_at", "install"))), key=lambda v: v[0])
        if t:
            out.append((x, why, t))
    out.sort(key=lambda v: -v[2])
    rows = {}  # أجزاء لعبة أو إصداراتها: لعبة واحدة، بأحدث ما جرى لأيّ منها
    for v in out:
        k = v[0].get("group") or v[0].get("path") or ""
        if k not in rows and os.path.exists(v[0].get("path") or ""):  # القرص يُسأل عمّا يُعرض فقط
            rows[k] = v
            if len(rows) == n:
                break
    return list(rows.values())


def lib_recent_text(why, t, now=None, short=False):
    """سبب ظهورها ووقته: «لعبتها اليوم»، «ثُبّتت أمس»، «اكتمل تعريبها منذ 3 أيام». اليوم يوم التقويم لا 24 ساعة."""
    import datetime
    day = datetime.date.fromtimestamp
    d = (day(now or time.time()) - day(t)).days
    return "%s %s" % ("عُرّبت" if short and why == "arabic" else _RECENT_WORDS[why], "اليوم" if d <= 0 else ago_days(d))
