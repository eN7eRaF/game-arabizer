# @arabizer-part indent=8
# ================= بطاقة «الباتشات والمودات» أسفل صفحة اللعبة =================
# المركّب وحاله، ثم صفحة الناشر الرسمية، ثم صفحة اللعبة في F95zone. كل صفحة يفتحها اللاعب بنفسه، والبرنامج يلتقط ما يضغط تنزيله.
def patches_load(self, host):
    p, e = host.root, lib_get(host.root) or {}

    def job():
        data = None
        try:
            data = game_patch_facts(p, e)
        except Exception as ex:  # noqa
            _diag("patches %s: %r" % (os.path.basename(p), ex))

        def ui():
            try:
                self.addons_fill(host, data, True)
            except RuntimeError:  # أُغلقت الصفحة
                pass
        self.bridge.ui.emit(ui)
    threading.Thread(target=job, daemon=True).start()


def patches_card(self, p, data):
    w = QtWidgets.QFrame()
    w.setObjectName("bigCard")
    gl = QtWidgets.QVBoxLayout(w)
    gl.setContentsMargins(*[DS_SPACE[4]] * 4)
    gl.setSpacing(DS_SPACE[2])
    top = QtWidgets.QHBoxLayout()
    top.addWidget(ar_label("الباتشات والمودات", "setGroup"), 1)
    if not data["guard"]:
        top.addWidget(button("أضف من ملف…", "pillBtn", lambda: self.install_patch_ui(p)))
    gl.addLayout(top)
    if data["guard"]:
        gl.addWidget(ar_label("في هذه اللعبة حماية ضد الغش (\u2068%s\u2069)، فلا يُركَّب عليها إلا باتش ناشرها." % data["guard"], "muted", True))
    if data["items"]:
        gl.addWidget(ar_label("عندك", "setDesc"))
        gl.addWidget(self.set_card([self.patch_row(p, x) for x in data["items"]]))
    rows = [self.patch_page_row(p, x) for x in data["official"]]
    if data["page"]:
        rows.append(self.card_row("باتشات اللاعبين في F95zone", "في صفحة اللعبة: اضغط رابط الباتش ونزّله، ويسألك البرنامج قبل تركيبه. "
                                 "غير رسمية، فاقرأ وصف كل باتش وإصداره.",
                                 self.set_ctl(button("افتح الصفحة", "pillBtn", lambda: self.open_f95_store(data["page"], pick=True)))))
    if rows:
        gl.addWidget(ar_label("المتاح", "setDesc"))
        gl.addWidget(self.set_card(rows))
    return w


def patch_page_row(self, p, x):
    """سطر باتش رسمي في صفحة ناشره."""
    bits = ["رسمي"] + (["محتوى للبالغين"] if x["kind"] == "adult" else []) + (["لنسخة Steam"] if x["fit"][0] != "no" else [])
    if x["account"]:
        bits.append("يطلب حساباً في موقعه")
    fit, why = x["fit"]
    bits.insert(1, {"yes": "يناسب نسختك", "no": "لا يناسب نسختك: " + why, "unsure": "لم نتأكد أنه يناسب نسختك: " + why}[fit])
    ctl = [button("افتح صفحته", "pillBtn" if fit == "no" else "accentPill", lambda: self.open_patch_page(p, x))]
    if x["verify"]:  # تحقق بشري قد يتكرر في المتصفح المدمج
        bits.append("إن تكرر طلب التحقق فافتحها في متصفح جهازك، ثم «أضف من ملف»")
        ctl.insert(0, button("في متصفح جهازك", "pillBtn", lambda: self.open_url(x["page"])))
    r = self.card_row("باتش \u2068%s\u2069" % x["name"], " · ".join(bits), self.set_ctl(*ctl))
    r.pub = x["pub"]
    return r


def open_patch_page(self, p, x):
    """صفحة الناشر الرسمية في نافذة البرنامج: يدخل اللاعب بنفسه إن لزم، وما ينزّله منها يُفتح له تركيب الباتش."""
    if not self.web_ready():
        return
    self.dl_boot()
    self.web_dls = getattr(self, "web_dls", {})
    name = (lib_get(p) or {}).get("name") or game_name(p)
    args = {"mode": "patch", "url": x["page"], "home": x["page"], "title": x["name"], "web_hosts": dl_web_hosts(), "size": [1100, 800],
            "patch": {"id": x["pub"], "title": name, "url": x["page"], "game": p, "name": x["name"], "hosts": x["hosts"]},
            "note": "نزّل الباتش من الصفحة، والبرنامج يكمل تركيبه"}
    self.web_dl_window("patch_proc", args, x["name"])

def patches_watch(self, ents):
    """في خيط الخلفية، بعد فحص تحديثات الألعاب: باتش مسحه التحديث، أو صار لإصدار آخر أو لا يناسب النسخة. ينبَّه عنه مرة."""
    for e in ents:
        try:
            got = patch_alerts(e["path"], e)
        except Exception as ex:  # noqa
            _diag("patch alerts: %r" % ex)
            continue
        if got:
            self.bridge.ui.emit(lambda p=e["path"], g=got: self.patches_told(p, g))

def patches_told(self, p, got):
    e = lib_get(p)
    if not e or p in self.running or p in (getattr(self, "job_root", None), self.chat_root) or p in self.jq:
        return
    lib_set(p, patch_told=dict(e.get("patch_told") or {}, **{x["id"]: why for x, why in got}))
    later = (e.get("done") or 0) > 0 and cfg.get("auto_rearabize", True) is not False  # يُعرض تركيبه بعد إعادة التعريب (patch_copy_offer)
    got = [(x, why) for x, why in got if not (why == "gone" and x["copy"] and later)]
    if not got:
        return
    x, why = got[-1]
    text = {"gone": "مسح تحديث اللعبة الباتش «%s».", "part": "مسح تحديث اللعبة بعض ملفات الباتش «%s».",
            "stale": "حُدّثت اللعبة بعد تركيب الباتش «%s»، وقد لا يناسب إصدارها الجديد.", "unfit": "الباتش «%s» لم يعد يناسب نسختك."}[why]
    again = why in ("gone", "part") and x["copy"]
    act = ("أعد تركيبه", lambda: self.install_patch_ui(p, os.path.join(patch_copy_dir(p), x["copy"]["zip"]), saved=x["copy"])) if again \
        else ("افتح اللعبة", lambda: self.open_game(p))
    self.toast(e.get("name") or game_name(p), text % x["name"], "warn", (act,), 15000)
