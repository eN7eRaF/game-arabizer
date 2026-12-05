# @arabizer-part indent=8
# ================= مكتبة التعريبات المشتركة: الواجهة =================
def shared_bg_refresh(self, force=False):
    """تحديث فهرس المكتبة المشتركة في الخلفية (مرة كل 6 ساعات)."""
    def job():
        try:
            shared_index(allow_net=True, force=force)
        except Exception:  # noqa
            pass
    threading.Thread(target=job, daemon=True).start()

def shared_offer_then(self, folder, cont):
    """قبل أول تعريب: إن وُجد تعريب مشترك للعبة نسأل «تبي تنزّله؟»، ثم نكمل (cont) في كل الأحوال."""
    self.statusBar().showMessage("🌍 البحث عن تعريب جاهز لهذه اللعبة في المكتبة المشتركة…", 8000)

    def job():
        try:
            hit = shared_lookup(folder, allow_net=True)
        except Exception:  # noqa
            hit = None
        self.bridge.ui.emit(lambda: self.shared_ask(folder, hit, cont) if hit else cont())
    threading.Thread(target=job, daemon=True).start()

def shared_offer_text(self, hit, name=""):
    pk = hit["pack"]
    head = ("فيه تعريب جاهز ومراجَع لـ «%s»" if pk.get("reviewed") else
            "فيه تعريب جاهز لـ «%s» في المكتبة المشتركة (فُحص آلياً، ولم يراجعه المشرف بعد)") % (pk.get("name") or name)
    lines = [head, "", shared_summary(pk)]
    if hit.get("note"):
        lines += ["", hit["note"]]
    if hit.get("match") == "name":
        lines += ["", "ℹ️ وُجد بالاسم فقط: تأكد أنها نفس اللعبة."]
    return "\n".join(lines)

def shared_ask(self, folder, hit, cont=None):
    nm = (lib_get(folder) or {}).get("name") or game_name(folder)
    r = QtWidgets.QMessageBox.question(self, "🌍 تعريب جاهز",
                                       self.shared_offer_text(hit, nm) + "\n\nتبي تنزّله؟ يُطبّق في ثوانٍ، "
                                       "وما ينقصه فقط يُترجم آلياً.")
    if r != QtWidgets.QMessageBox.StandardButton.Yes:
        if lib_get(folder):
            lib_set(folder, shared_declined=time.time())
        if cont:
            cont()
        return
    self.shared_get(folder, hit["pack"], cont)

def shared_get(self, folder, pack, cont=None):
    """ينزّل التعريب ويدمجه في ذاكرة اللعبة، ثم يكمل التعريب (يُكتب على اللعبة ولا يُترجم إلا الناقص)."""
    self.statusBar().showMessage("🌍 تنزيل التعريب المشترك…", 30000)

    def job():
        try:
            n = shared_apply(folder, shared_download(pack), pack)
            err = None
        except Exception as ex:  # noqa
            n, err = 0, str(ex)

        def done():
            if err:
                QtWidgets.QMessageBox.warning(self, "التعريب المشترك", "تعذّر تنزيل التعريب:\n%s\n\nسنكمل بالترجمة الآلية." % err)
            else:
                self.statusBar().showMessage("✔ نُزّل التعريب المشترك (%s ترجمة) — جاري تطبيقه على اللعبة…"
                                             % "{:,}".format(n), 10000)
            if cont:
                cont()
            else:
                self.start_job(folder)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

# ---------- تسجيل الدخول بـ GitHub ----------
def shared_token(self):
    return (cfg.get("shared_gh_token") or "").strip(), cfg.get("shared_gh_login")

def shared_login(self, then):
    tok, login = self.shared_token()
    if tok:
        then(tok, login)
        return
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("تسجيل الدخول بحساب GitHub")
    d.setMinimumWidth(460)
    v = QtWidgets.QVBoxLayout(d)
    v.addWidget(label("المشاركة والتقييم يحتاجان حساب GitHub (مجاني) — هكذا نمنع الرفع العشوائي.\n"
                      "لا نطلب كلمة مرور: افتح الصفحة وأدخل هذا الرمز ووافق.", None, True))
    code = label("⏳ …", "bigCount")
    code.setAlignment(Qt.AlignmentFlag.AlignCenter)
    code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    v.addWidget(code)
    st = label("", "muted", True)
    v.addWidget(st)
    row = QtWidgets.QHBoxLayout()
    openb = button("نسخ الرمز وفتح GitHub", "accentPill", None)
    openb.setEnabled(False)
    row.addWidget(openb)
    row.addStretch(1)
    row.addWidget(button("إلغاء", "pillBtn", d.reject))
    v.addLayout(row)
    stop = threading.Event()
    box = {}

    def opener():
        QtWidgets.QApplication.clipboard().setText(box.get("user_code", ""))
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(box.get("verification_uri") or "https://github.com/login/device"))
        st.setText("بانتظار موافقتك في المتصفح…")
    openb.clicked.connect(lambda *_: opener())

    def job():
        try:
            dv = gh_device_start()
            box.update(dv)
            self.bridge.ui.emit(lambda: (code.setText(dv["user_code"]), openb.setEnabled(True),
                                         st.setText("الرمز صالح %d دقيقة." % (int(dv.get("expires_in", 900)) // 60))))
            t, lg = gh_device_poll(dv["device_code"], int(dv.get("interval", 5)), stop, int(dv.get("expires_in", 900)))
            if not t:
                return

            def ok_():
                cfg["shared_gh_token"], cfg["shared_gh_login"] = t, lg
                save_cfg(cfg)
                box["ok"] = (t, lg)
                d.accept()
            self.bridge.ui.emit(ok_)
        except Exception as ex:  # noqa
            self.bridge.ui.emit(lambda ex=ex: st.setText("✘ " + str(ex)))
    threading.Thread(target=job, daemon=True).start()
    d.exec()
    stop.set()
    if box.get("ok"):
        self.statusBar().showMessage("✔ سُجّل الدخول باسم @%s" % box["ok"][1], 6000)
        then(*box["ok"])

def shared_logout(self):
    cfg.pop("shared_gh_token", None)
    cfg.pop("shared_gh_login", None)
    save_cfg(cfg)

def _shared_http_error(self, ex):
    if isinstance(ex, urllib.error.HTTPError) and ex.code == 401:
        self.shared_logout()
        return "انتهت صلاحية تسجيل الدخول. حاول مرة أخرى وسجّل الدخول من جديد."
    if isinstance(ex, urllib.error.HTTPError) and ex.code in (403, 404, 410):
        return "رفض GitHub الطلب (%s). قد تكون المشاركة معطّلة مؤقتاً أو حسابك محظوراً من المكتبة." % ex.code
    return str(ex)

# ---------- المشاركة ----------
def shared_share_ui(self, p):
    e = lib_get(p) or {}
    path = tr_memory_path(p)
    mem = tr_load(path) if os.path.isfile(path) else {}
    if len(mem) < 20:
        QtWidgets.QMessageBox.information(self, "مشاركة التعريب", "عرّب اللعبة أولاً، ثم شارك تعريبها.")
        return
    ids, _nk, name, ver, _eng = shared_identity(p)
    nman = len([k for k in manual_load(p) if k in mem])
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("🌍 مشاركة التعريب")
    d.setMinimumWidth(520)
    v = QtWidgets.QVBoxLayout(d)
    v.addWidget(label("مشاركة تعريب «%s»" % name, "cardTitle"))
    v.addWidget(label("%s ترجمة  •  %d تصحيح يدوي  •  %d اسم شخصية" % ("{:,}".format(len(mem)), nman, len(names_load(p))),
                      "muted"))
    f = QtWidgets.QFormLayout()
    link = QtWidgets.QLineEdit(e.get("shared_link") or e.get("page_url") or "")
    link.setPlaceholderText("رابط اللعبة: store.steampowered.com/app/… أو f95zone.to/threads/… أو ….itch.io/…")
    if ids:
        f.addRow("معرّف اللعبة:", label("  ".join(ids), None))
    else:
        f.addRow("رابط اللعبة:", link)
    ver_ed = QtWidgets.QLineEdit(ver or "")
    ver_ed.setPlaceholderText("مثل 0.7.2")
    f.addRow("إصدار اللعبة:", ver_ed)
    note = QtWidgets.QLineEdit()
    note.setPlaceholderText("اختياري: ملاحظة للاعبين (مثلاً: راجعت الحوار كاملاً)")
    f.addRow("ملاحظة:", note)
    v.addLayout(f)
    _tok, me = self.shared_token()
    mine = _shared_my_issue(ids, me) if me else None
    if mine:
        v.addWidget(label("سيُحدَّث تعريبك السابق لهذه اللعبة (#%s) وتبقى تقييماته." % mine, "muted", True))
    agree = QtWidgets.QCheckBox("أوافق على نشر هذا التعريب علناً باسم حسابي في GitHub")
    v.addWidget(agree)
    err = label("", "muted", True)
    v.addWidget(err)
    bb = QtWidgets.QDialogButtonBox()
    go = bb.addButton("مشاركة", QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
    bb.addButton("إلغاء", QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
    go.setEnabled(False)
    agree.toggled.connect(go.setEnabled)
    bb.rejected.connect(d.reject)

    def check():
        key = ids[0] if ids else shared_id_from_url(link.text())
        if not key:
            err.setText("✘ الصق رابط صفحة اللعبة في Steam أو F95zone أو itch.io، حتى يجد اللاعبون التعريب للعبة الصحيحة.")
            return
        if not ids:
            lib_set(p, shared_link=link.text().strip())
        d.setProperty("key", key)
        d.accept()
    bb.accepted.connect(check)
    v.addWidget(bb)
    if d.exec() != QtWidgets.QDialog.DialogCode.Accepted:
        return
    key, version, nt = d.property("key"), ver_ed.text().strip(), note.text()
    if version and not e.get("inst_ver") and version != (ver or ""):
        lib_set(p, inst_ver=version)
    self.shared_login(lambda tok, login: self.shared_upload_job(p, key, version, nt, tok, login))

def shared_upload_job(self, p, key, version, note, tok, login):
    self.statusBar().showMessage("🌍 تجهيز التعريب للمشاركة…", 10000)

    def job():
        try:
            payload, gz = shared_build(p, key, version, note)
            url = shared_upload(payload, gz, tok, login, progress=lambda i, n: self.bridge.status.emit(
                "🌍 رفع التعريب: الجزء %d من %d…" % (i, n)))
            self.bridge.ui.emit(lambda: self.toast(
                "✔ أُرسل التعريب للمكتبة المشتركة",
                "يظهر للجميع بعد الفحص الآلي (دقيقة تقريباً). شكراً لك!", "ok",
                [("فتح الطلب", lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(url)))], 12000))
            lib_set(p, shared_shared=time.time())
        except Exception as ex:  # noqa
            msg = self._shared_http_error(ex)
            self.bridge.ui.emit(lambda: QtWidgets.QMessageBox.warning(self, "مشاركة التعريب", "تعذّرت المشاركة:\n" + msg))
    threading.Thread(target=job, daemon=True).start()

# ---------- التقييم ----------
def shared_rate_ui(self, p):
    sp = (lib_get(p) or {}).get("shared_pack") or {}
    if not sp.get("id"):
        return
    _t, me = self.shared_token()
    if me and me == sp.get("author"):
        QtWidgets.QMessageBox.information(self, "تقييم التعريب", "هذا تعريبك أنت — التقييم للاعبين الآخرين.")
        return
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("⭐ تقييم التعريب")
    v = QtWidgets.QVBoxLayout(d)
    v.addWidget(label("كيف كان التعريب المشترك لهذه اللعبة؟", "cardTitle"))
    grp = QtWidgets.QButtonGroup(d)
    row = QtWidgets.QHBoxLayout()
    for n in range(5, 0, -1):
        rb = QtWidgets.QRadioButton("⭐" * n)
        grp.addButton(rb, n)
        row.addWidget(rb)
        rb.setChecked(n == ((lib_get(p) or {}).get("shared_rated") or 5))
    v.addLayout(row)
    note = QtWidgets.QLineEdit()
    note.setPlaceholderText("اختياري: ملاحظة لصاحب التعريب (أخطاء، نصوص ناقصة…)")
    v.addWidget(note)
    bb = QtWidgets.QDialogButtonBox()
    bb.addButton("إرسال", QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
    bb.addButton("إلغاء", QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    v.addWidget(bb)
    if d.exec() != QtWidgets.QDialog.DialogCode.Accepted:
        return
    stars, nt = grp.checkedId(), note.text()

    def send(tok, login):
        if login and login == sp.get("author"):
            QtWidgets.QMessageBox.information(self, "تقييم التعريب", "هذا تعريبك أنت — التقييم للاعبين الآخرين.")
            return

        def job():
            try:
                shared_rate(sp["id"], stars, tok, nt)
                lib_set(p, shared_rated=stars)
                self.bridge.ui.emit(lambda: self.statusBar().showMessage("✔ شكراً! وصل تقييمك (%s)" % ("⭐" * stars), 8000))
            except Exception as ex:  # noqa
                msg = self._shared_http_error(ex)
                self.bridge.ui.emit(lambda: QtWidgets.QMessageBox.warning(self, "تقييم التعريب", "تعذّر الإرسال:\n" + msg))
        threading.Thread(target=job, daemon=True).start()
    self.shared_login(send)

# ---------- بطاقة صفحة اللعبة ----------
def shared_section(self, p, e, al, exists):
    """سطر المكتبة المشتركة داخل بطاقة «التعريب»: تعريب متوفر / مطبّق (مع التقييم وتنبيه الإصدار)."""
    try:
        packs = shared_index(allow_net=False)
    except Exception:  # noqa
        packs = []
    sp = e.get("shared_pack") or {}
    box = QtWidgets.QFrame()
    box.setObjectName("card")
    bl = QtWidgets.QVBoxLayout(box)
    bl.setContentsMargins(14, 10, 14, 10)
    bl.setSpacing(6)
    row = QtWidgets.QHBoxLayout()
    cur_v = installed_version(e)
    if sp.get("id"):
        pk = next((x for x in packs if x.get("id") == sp["id"]), None) or sp
        rate = (" ⭐ %.1f (%d)" % (pk.get("rating") or 0, pk.get("votes"))) if pk.get("votes") else ""
        row.addWidget(label("🌍 تعريب مشترك مطبّق%s%s%s" % (
            (" من @%s" % pk["author"]) if pk.get("author") else "",
            (" — v%s" % pk["version"]) if pk.get("version") else "", rate), "cardTitle"))
        row.addStretch(1)
        if exists and pk.get("sha256") and sp.get("sha256") and pk["sha256"] != sp["sha256"]:
            row.addWidget(button("⬇ تحديث التعريب المشترك", "accentPill", lambda: self.shared_get(p, pk)))
        rated = e.get("shared_rated")
        row.addWidget(button(("قيّمته %s — تعديل" % ("⭐" * rated)) if rated else "⭐ قيّم التعريب", "pillBtn",
                             lambda: self.shared_rate_ui(p)))
        bl.addLayout(row)
        note = shared_version_note(pk, cur_v)
        if note:
            bl.addWidget(label(note, "muted", True))
    else:
        hit = shared_lookup(p, allow_net=False, packs=packs) if packs else None
        if not hit:
            return
        pk = hit["pack"]
        row.addWidget(label("🌍 فيه تعريب جاهز ومراجَع" if pk.get("reviewed") else "🌍 فيه تعريب مشترك جاهز",
                            "cardTitle"))
        row.addStretch(1)
        gb = button("⬇ تنزيل وتطبيق", "accentPill", lambda: self.shared_get(p, pk))
        gb.setEnabled(exists)
        row.addWidget(gb)
        bl.addLayout(row)
        bl.addWidget(label(shared_summary(pk), "muted", True))
        if hit.get("note"):
            bl.addWidget(label(hit["note"], "muted", True))
        if hit.get("match") == "name":
            bl.addWidget(label("ℹ️ وُجد بالاسم فقط: تأكد أنها نفس اللعبة.", "muted", True))
    al.addWidget(box)
