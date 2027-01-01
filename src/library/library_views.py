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
