# @arabizer-part indent=8
# ================= الإعدادات ← ستيم =================
def steam_section(self):
    """بطاقات القسم. ما يخص ستيم لويندوز يظهر إن كان مثبتاً، وما يخص الحساب يظهر دائماً. القيم تُقرأ في الخلفية عند فتحه."""
    srow, here = self.set_srow, steamwin_installed()
    self.steam_set = s = types.SimpleNamespace(loading=False)
    out = []
    if here:
        out.append(self.set_group("ستيم لويندوز", self.steam_rows()))
        s.cloud = Switch()
        s.cloud.setObjectName("steamCloud")
        s.cloud.setChecked(True)
        s.cloud.toggled.connect(self.steam_cloud_toggle)
        s.region = QtWidgets.QComboBox()
        s.region.setObjectName("steamRegion")
        s.region.setMinimumWidth(220)
        s.region.setMaxVisibleItems(14)
        s.region.currentIndexChanged.connect(self.steam_region_pick)
        s.region_note = label("خادم ستيم الذي تنزل منه ألعابك. الأقرب إليك أسرع غالباً. إن كان التنزيل بطيئاً فجرّب غيره.", "setDesc", True)
        out.append(self.set_group("الحفظ والتنزيل", [
            srow("الحفظ السحابي", "ينقل حفظ ألعابك بين أجهزتك عبر ستيم. هذا خيار حسابك نفسه: ما تختاره هنا يصل إلى أجهزتك الأخرى.",
                 s.cloud),
            srow("منطقة التنزيل", s.region_note, s.region)]))
        for w in (s.cloud, s.region):
            w.setEnabled(False)
    rows = [srow("تفعيل مفتاح لعبة", "مفتاح اشتريته أو وصلك هدية: تُضاف لعبته إلى حسابك وتظهر في المكتبة.",
                 button("فعّل مفتاحاً", "pillBtn", self.steam_key_dialog))]
    if here:
        s.hide = Switch()
        s.hide.setObjectName("steamHide")
        s.hide.setChecked(load_cfg().get("steam_hide", True) is not False)
        s.hide.toggled.connect(self.steam_hide_toggle)
        s.hide_note = label("ما أخفيته في مكتبة ستيم لا يظهر هنا بين ألعابك غير المثبتة.", "setDesc", True)
        rows.append(srow("إخفاء ألعابك المخفية", s.hide_note, s.hide))
    out.append(self.set_group("ألعاب حسابك", rows))
    if here:
        s.fix_note = label(self.STEAM_FIX_NOTE % "", "setDesc", True)
        s.fix = button("إصلاح", "pillBtn", self.steam_repair_ui)
        out.append(self.set_group("إن واجهت مشكلة", [srow("إصلاح بيانات ستيم", s.fix_note, s.fix)]))
    return out

STEAM_FIX_NOTE = ("إن لم تظهر ألعابك أو صورها، أو علق ستيم عند البدء. يحذف بياناته المؤقتة%s وينزّلها من جديد. لا يمس حسابك ولا "
                  "حفظك ولا ألعابك.")

def steam_bg(self, work, done):
    """work() في الخلفية ثم done(النتيجة، الخطأ) في الواجهة، ولا شيء إن أُغلقت الإعدادات قبلها."""
    def job():
        res = err = None
        try:
            res = work()
        except Exception as ex:  # noqa
            err = friendly_error(ex)
            if not isinstance(ex, (RuntimeError, StoreError)):
                _diag("steam settings: %r" % ex)

        def ui():
            try:
                done(res, err)
            except RuntimeError:
                pass
        self.bridge.ui.emit(ui)
    threading.Thread(target=job, daemon=True).start()

def steam_settings_load(self):
    """يقرأ قيم القسم من ملفات ستيم ويعرضها."""
    s = getattr(self, "steam_set", None)
    if s is None or not hasattr(s, "cloud") or s.loading:
        return
    s.loading = True

    def show(res, err):
        s.loading = False
        if err or not res:
            return
        on, regions, cur, hidden, size = res
        for w in (s.cloud, s.region):
            w.blockSignals(True)
        s.cloud.setChecked(on)
        s.region.clear()
        if not cur:
            s.region.addItem("يختارها ستيم", "")
        for num, name in regions:
            s.region.addItem(name, num)
        i = s.region.findData(cur)
        if i < 0:
            s.region.insertItem(0, "المنطقة %s" % cur, cur)
            i = 0
        s.region.setCurrentIndex(i)
        for w in (s.cloud, s.region):
            w.blockSignals(False)
        s.cloud.setEnabled(True)
        s.region.setEnabled(bool(regions))
        s.hide_note.setText("في حسابك %s مخفية. لا تظهر هنا بين ألعابك غير المثبتة." % ar_n(hidden, "لعبة واحدة", "لعبتان", "ألعاب", "لعبة")
                            if hidden else "لم تُخفِ أي لعبة في مكتبة ستيم. ما تخفيه هناك لا يظهر هنا.")
        s.fix_note.setText(self.STEAM_FIX_NOTE % (" (%s)" % fmt_size(size) if size else ""))
    self.steam_bg(lambda: (steam_cloud_on(), steam_regions(), steam_region(), len(steam_hidden_ids()), steam_cache_size()), show)

def steam_setting_apply(self, w, key, value, what):
    """يطبّق خياراً ويقول هل طُبّق الآن أم ينتظر. w يُقفل حتى ينتهي."""
    w.setEnabled(False)

    def done(now, err):
        w.setEnabled(True)
        if err:
            self.toast("تعذّر تغيير الخيار", err, "warn")
            self.steam_settings_load()
        else:
            self.statusBar().showMessage(
                "✔ %s" % what if now else "%s: يبدأ حين يُغلق ستيم ويُفتح من جديد (لعبة تعمل عبره الآن)." % what, 8000)
    self.steam_bg(lambda: steam_setting_set(key, value), done)

def steam_cloud_toggle(self, on):
    c = self.steam_set.cloud
    if not on and QtWidgets.QMessageBox.question(
            self, "الحفظ السحابي", "إيقاف الحفظ السحابي؟\nلن يُرفع حفظ ألعابك ولن ينزل، على هذا الجهاز وعلى أجهزتك الأخرى بالحساب نفسه. "
            "ما هو في السحابة يبقى فيها.") != QtWidgets.QMessageBox.StandardButton.Yes:
        c.blockSignals(True)
        c.setChecked(True)
        c.blockSignals(False)
        return
    self.steam_setting_apply(c, "cloud", "1" if on else "0", "الحفظ السحابي مفعّل" if on else "أُوقف الحفظ السحابي")

def steam_region_pick(self, _i):
    r = self.steam_set.region
    if r.currentData():
        self.steam_setting_apply(r, "region", r.currentData(), "تنزل ألعابك الآن من: %s" % r.currentText())

def steam_hide_toggle(self, on):
    c = load_cfg()
    c["steam_hide"] = cfg["steam_hide"] = bool(on)
    save_cfg(c)
    self.stores_populate()
    self.refresh_library()

def steam_repair_ui(self):
    if QtWidgets.QMessageBox.question(
            self, "إصلاح ستيم", "إصلاح بيانات ستيم الآن؟\nيُغلق ستيم ويحذف بياناته المؤقتة. بدؤه بعدها أبطأ مرة واحدة ويحتاج "
            "إنترنت.") != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    s = self.steam_set
    s.fix.setEnabled(False)
    s.fix.setText("جاري الإصلاح…")

    def done(freed, err):
        s.fix.setEnabled(True)
        s.fix.setText("إصلاح")
        if err:
            self.toast("لم يُصلَح ستيم", err, "warn")
        else:
            self.toast("أُصلحت بيانات ستيم", "تحرّر %s. يعيد ستيم تنزيل ما يحتاجه عند بدئه." % fmt_size(freed), "ok")
        self.steam_settings_load()
    self.steam_bg(steam_repair, done)

def steam_key_dialog(self):
    """نافذة تفعيل المفتاح: المفتاح يذهب إلى متجر ستيم وحده ولا يُحفظ."""
    if not steam_agent_known():
        self.toast("ادخل بحسابك أولاً", "التفعيل يضيف اللعبة إلى حسابك في ستيم.", "warn",
                   [("دخول", lambda: self.store_link_dialog("steam"))])
        return
    d = self.steam_key_dlg = QtWidgets.QDialog(self)
    d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    d.setWindowTitle("تفعيل مفتاح لعبة")
    d.setFixedWidth(480)
    v = QtWidgets.QVBoxLayout(d)
    v.setContentsMargins(28, 24, 28, 24)
    v.setSpacing(DS_SPACE[3])
    v.addWidget(ar_label("تفعيل مفتاح لعبة", "cardTitle", True))
    v.addWidget(ar_label("الصق المفتاح كما وصلك. التفعيل نهائي: تُضاف اللعبة إلى حسابك ولا يُنقل المفتاح بعدها إلى حساب آخر.", "muted", True))
    e = d.key = QtWidgets.QLineEdit()
    e.setPlaceholderText("AAAAA-BBBBB-CCCCC")
    e.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    e.setAccessibleName("مفتاح اللعبة")
    v.addWidget(e)
    msg = d.msg = label("", "dlgError", True)
    msg.hide()
    v.addWidget(msg)
    row = QtWidgets.QHBoxLayout()
    row.addStretch(1)
    no = button("إلغاء", "pillBtn", d.reject)
    no.setAutoDefault(False)
    ok = d.ok = button("فعّل", "accent", None)
    row.addWidget(no)
    row.addWidget(ok)
    v.addLayout(row)

    def say(t):
        msg.setText(t)
        msg.setVisible(bool(t))
        d.adjustSize()

    def go():
        try:
            key = steam_key_clean(e.text())
        except StoreError as ex:
            say(str(ex))
            return
        e.setText(key)
        say("")
        for w in (e, ok, no):
            w.setEnabled(False)
        ok.setText("جاري التفعيل…")

        def done(names, err):
            if err:
                for w in (e, ok, no):
                    w.setEnabled(True)
                ok.setText("فعّل")
                say("انتهى دخولك إلى ستيم. ادخل من جديد من الإعدادات ← الحسابات." if err == "LOGIN" else err)
                return
            d.accept()
            self.toast("فُعّل المفتاح", "أُضيفت إلى حسابك: %s" % "، ".join(n for n in names if n) if any(names) else
                       "أُضيفت اللعبة إلى حسابك.", "ok")
            self.stores_refresh(True)
        self.steam_bg(lambda: steam_key_activate(key), done)
    ok.clicked.connect(go)
    e.returnPressed.connect(go)
    ok.setAutoDefault(False)
    d.setWindowModality(Qt.WindowModality.WindowModal)
    d.show()
    e.setFocus()
