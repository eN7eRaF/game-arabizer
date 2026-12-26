# @arabizer-part indent=8
# ================= النوافذ: هيكل واحد، حقول واحدة، وأزرار في مكان واحد =================
# كل نافذة فيها حقول تُبنى من هذه الثلاثة، فتتغير كلها معاً من لغة التصميم (design_tokens) لا نافذةً نافذة.
def ds_dialog(self, title, min_w=460, intro=None):
    """هيكل النافذة: اتجاه عربي، وهوامش ومسافات لغة التصميم، وشرح اختياري أعلاها. يعيد (النافذة، تخطيط محتواها)."""
    d = QtWidgets.QDialog(self)
    d.setWindowTitle(title)
    d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    d.setMinimumWidth(min_w)
    v = QtWidgets.QVBoxLayout(d)
    v.setContentsMargins(DS_SPACE[5], DS_SPACE[5], DS_SPACE[5], DS_SPACE[4])
    v.setSpacing(DS_SPACE[3])
    if intro:
        v.addWidget(ar_label(intro, "setDesc", True))
    return d, v

def ds_field(self, title, widget, hint=None):
    """حقل في نافذة: اسمه فوقه، وتلميحه تحته."""
    f = QtWidgets.QFrame()
    f.setObjectName("dsField")
    fv = QtWidgets.QVBoxLayout(f)
    fv.setContentsMargins(0, 0, 0, 0)
    fv.setSpacing(DS_SPACE[0] + 2)
    fv.addWidget(ar_label(title, "setTitle"))
    fv.addWidget(widget)
    if hint:
        fv.addWidget(ar_label(hint, "setDesc", True))
    return f

def ds_dialog_buttons(self, d, v, ok_text, on_ok=None, cancel_text="إلغاء", note=None):
    """صف الأزرار في آخر النافذة: «إلغاء» هادئ ثم الفعل الأساسي ذهبياً. note: QLabel لرسالة الخطأ بجانبها.
    يعيد زر الفعل الأساسي."""
    row = QtWidgets.QHBoxLayout()
    row.setSpacing(DS_SPACE[1])
    if note is not None:
        note.setObjectName("dlgError")
        note.setWordWrap(True)
        row.addWidget(note, 1)
    else:
        row.addStretch(1)
    row.addWidget(button(cancel_text, "quiet", d.reject))
    ok = button(ok_text, "accent", on_ok or d.accept)
    ok.setDefault(True)
    row.addWidget(ok)
    v.addSpacing(DS_SPACE[1])
    v.addLayout(row)
    return ok
