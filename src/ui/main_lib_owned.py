# @arabizer-part indent=8
# ================= «غير مثبتة» في المكتبة: ألعاب حساباتك التي ليست على الجهاز =================
def build_lib_owned(self):
    """شبكة الألعاب غير المثبتة، مخفية حتى تختارها من صف التبويبات. بياناتها من قوائم المنصات (store_all)."""
    lw = self.owned_list = OwnedGrid(self)
    lw.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    lw.customContextMenuRequested.connect(lw.menu)
    lw.itemActivated.connect(lambda it: self.owned_open(self.stores_games.get(it.data(Qt.ItemDataRole.UserRole))))
    self.owned_host = StoreGridHost(lw)
    self.owned_host.hide()
    return self.owned_host


def owned_open(self, g):
    """صفحة اللعبة قبل تثبيتها: صورها ووصفها وزر التنزيل. متجر Epic لا يُقرأ، فالضغطة تثبّتها مباشرة."""
    if not g:
        return
    if g["store"] not in SHOP_KINDS or not g.get("url"):
        self.store_action(g)
        return
    self.shop_open_game({"key": g["key"], "shop": g["store"], "id": str(g["id"]), "title": g["title"],
                         "url": g["url"], "image": g.get("image") or ""}, from_lib=True)


def owned_show(self, q):
    """يعرض ألعاب حساباتك غير المثبتة مكان أغلفة المكتبة، بالبحث والمصدر والترتيب المختار نفسه."""
    games = [g for g in self.stores_games.values() if not g.get("path") and not g.get("in_lib")]
    if q:
        games = [g for g in games if q in g["title"].lower()]
    self.lib_tabs_sync([{"source": STORE_NAMES[g["store"]]} for g in games])
    if self.lib_source != "all":
        games = [g for g in games if STORE_NAMES[g["store"]] == self.lib_source]
    if self.lib_sort == 2:
        games.sort(key=lambda g: (-(g.get("playtime") or 0), g["title"].lower()))
    elif self.lib_sort == 0:
        games.sort(key=lambda g: (-(g.get("last_played") or 0), g["title"].lower()))
    else:
        games.sort(key=lambda g: g["title"].lower())
    self.owned_list.fill(games)
    self.owned_host.show()
    self.owned_host.fit()
    n = ar_n(len(games), "لعبة واحدة", "لعبتان", "ألعاب", "لعبة")
    loading = getattr(self, "_stores_loading", False)
    self.lib_count.setText("جارٍ جلب ألعابك…" if loading and not games else
                           ("%s لهذا البحث" % n if q else "%s في حساباتك ليست على جهازك" % n) if games else
                           "لا نتائج لهذا البحث" if q else "لا ألعاب غير مثبتة")
