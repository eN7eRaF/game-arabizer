# @arabizer-part indent=8
# ================= واجهة المتجر: لعبة بارزة وصفوف قبل الشبكة (الشبكة للبحث و«عرض الكل» والفلاتر) =================
def shop_front_on(self):
    """الواجهة هي الظاهرة؟ لا بحث ولا فلتر ولا «عرض الكل»."""
    return self.shop in SHOP_FRONT and not self.shop_all and not self.shop_search.text().strip() and \
        not any(self.shop_sel[self.shop].values())


def shop_in_grid(self):
    """الشبكة ظاهرة في متجر له واجهة: «رجوع» يعيد إليها."""
    return self.shop in SHOP_FRONT and not self.shop_front_on()


def shop_view_sync(self):
    """الواجهة أو الشبكة: ما يظهر من كل منهما، ووجهة «رجوع»."""
    on = self.shop_front_on()
    self.shop_front_box.setVisible(on)
    self.shop_all_btn.setVisible(on)
    self.shop_host.setVisible(not on)
    self.shop_bar.setVisible(not on and not (self.shop == "itch" and bool(self.shop_search.text().strip())))
    self.shop_back.setText("واجهة %s" % STORE_NAMES[self.shop])
    self.shop_back.setVisible(self.shop_in_grid() and not BIGMODE["on"])  # فيها «رجوع» في الشريط العلوي
    self.big_sync()
    return on


def shop_to_front(self):
    """من الشبكة إلى واجهة المتجر نفسه. False: الواجهة ظاهرة أصلاً أو لا واجهة لهذا المتجر."""
    if not self.shop_in_grid():
        return False
    self.shop_all, self.shop_sel[self.shop] = False, {}
    self.shop_search.clear()
    self.shop_search_t.stop()
    self.shop_filter_label()
    self.shop_load()
    return True


def shop_show_all(self, sort="", sel=None):
    """«عرض الكل»: الشبكة بترتيب الصف وفلتره."""
    self.shop_all = True
    self.shop_sort[self.shop] = sort or SHOP_SORTS[self.shop][0][0]
    self.shop_sel[self.shop] = {k: list(v) for k, v in (sel or {}).items()}
    self.shop_filter_label()
    self.shop_load()


def shop_front_load(self, force=False):
    """يعرض الواجهة المحفوظة فوراً، ويجلبها من المتجر إن لم تكن موجودة أو مر عليها نصف ساعة."""
    kind = self.shop
    at, rows = self.shop_fronts.get(kind) or (0, None)
    self.shop_token += 1  # نتيجة شبكة طُلبت قبلها لا تُعرض فوقها
    self.shop_loading = False
    if rows:
        self.shop_front_render(kind, at, rows)
    else:
        self.shop_front_clear()
    fresh = rows and not force and time.time() - at < SHOP_FRONT_AGE
    self.shop_say("" if rows else "جارٍ جلب الألعاب…")
    if fresh or kind in self.shop_front_busy:
        return
    self.shop_front_busy.add(kind)

    def job():
        new, err = None, None
        try:
            new = shop_front(kind)
        except Exception as ex:  # noqa
            err = ex

        def done():
            self.shop_front_busy.discard(kind)
            if new:
                self.shop_fronts[kind] = (time.time(), new)
            if kind != self.shop or not self.shop_front_on():  # انتقلت إلى متجر آخر أو إلى الشبكة قبل وصولها
                return
            if new:
                self.shop_front_render(kind, *self.shop_fronts[kind])
                self.shop_say("")
            else:  # ما عُرض من قبل يبقى، مع تنبيه أن أسعاره قد تكون تغيّرت
                self.shop_say(("تعذر تحديث العروض: " if rows else "تعذر جلب القائمة: ") + friendly_error(err), "أعد المحاولة")
        self.bridge.ui.emit(done)
        self.shop_fac_load(kind)
    threading.Thread(target=job, daemon=True).start()


def shop_front_clear(self):
    self.shop_front_now, self.shop_hero = None, None
    while self.shop_front_l.count():
        w = self.shop_front_l.takeAt(0).widget()
        w.hide()
        w.deleteLater()


def shop_front_render(self, kind, at, rows):
    """يبني الصفوف مرة لكل نسخة من البيانات (أو عند الانتقال بين الوضع العادي والشاشة الكبيرة)."""
    now = (kind, at, BIGMODE["on"])
    if now == self.shop_front_now:
        self.shop_front_art()
        return
    keep = self.shop_hero.g["key"] if self.shop_hero is not None and self.shop_front_now[0] == kind else ""
    self.shop_front_clear()
    self.shop_front_now = now
    for s in rows:
        if s["style"] == "hero":
            w = self.shop_hero = ShopHero(self, s["games"])
            i = next((i for i, g in enumerate(s["games"]) if g["key"] == keep), 0)
            if i:  # تجدّدت البيانات وأنت على لعبة منها: تبقى عليها
                w.pick(i)
            self.shop_front_l.addWidget(w)
            continue
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(DS_SPACE[2])
        h = QtWidgets.QHBoxLayout()
        h.addWidget(ar_label(s["title"], "pageH1"), 1)
        b = button("عرض الكل", "quiet", lambda s=s: self.shop_show_all(s["sort"], s["sel"]))
        b.setAccessibleName("عرض الكل: " + s["title"])
        h.addWidget(b)
        v.addLayout(h)
        v.addWidget(ShopRow([ShopCard(self, g, s["style"], i + 1 if s["style"] == "rank" else 0)
                             for i, g in enumerate(s["games"])], s["style"]))
        self.shop_front_l.addWidget(w)


def shop_front_art(self):
    """وصلت صورة أو تغيّر حال لعبة: تُرسم البطاقات من جديد."""
    if self.shop_hero is not None:
        self.shop_hero.sync()
    for c in self.shop_front_box.findChildren(ShopCard):
        c.update()


