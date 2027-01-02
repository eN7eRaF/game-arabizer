# -*- coding: utf-8 -*-
"""فحص الواجهة بدون شاشة (QT_QPA_PLATFORM=offscreen). يحتاج PySide6.

    python3 tests/smoke_gui.py startup   يشغّل arabizer.py كما يشغّله المستخدم ويتأكد أنه يفتح ويبقى سليماً
    python3 tests/smoke_gui.py rollback  تحديث معطوب يتوقف عند الفتح ← يرجع وحده للإصدار السابق
    python3 tests/smoke_gui.py drive     يفتح الواجهة ويحمّل مكتبة تجريبية ويعرّب لعبتين صغيرتين
                                         (Ren'Py و RPG Maker MV — الثانية من المكتبة المشتركة) ويفتح
                                         الشاشة الكبيرة ويتنقل فيها بيد التحكم

أي خطأ غير معالج في الواجهة، أو نافذة خطأ، أو تجاوز المهلة = فشل (رمز خروج غير صفري).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H  # noqa: E402

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def ok(msg):
    print(msg, flush=True)
    if os.environ.get("GITHUB_ACTIONS"):
        print("::notice::" + msg, flush=True)


def fail(msg):
    print(msg, flush=True)
    print("::error::" + msg.replace("%", "%25").replace("\n", "%0A")[:3500], flush=True)
    sys.stdout.flush()
    os._exit(1)


# ---------------------------------------------------------------------------------------------
def sample_library(home):
    """مكتبة تجريبية: لعبتان حقيقيتان صغيرتان + لعبة نُقلت من مكانها + لعبة معرّبة جزئياً."""
    games = os.path.join(home, "Games")
    os.makedirs(games)
    renpy = H.copy_fixture("renpy_mini", games)
    rpgm = H.copy_fixture("rpgmv_mini", games)
    lib = [
        {"path": renpy, "name": "Ren'Py Mini", "engine": "renpy", "label": "Ren'Py", "total": 0, "done": 0,
         "added": time.time() - 100},
        {"path": rpgm, "name": "Tiny Test Quest", "engine": "rpgmaker", "label": "RPG Maker MV/MZ", "total": 0,
         "done": 0, "added": time.time() - 90},
        {"path": os.path.join(games, "Moved Away Game"), "name": "Moved Away Game", "engine": "unity",
         "label": "Unity", "total": 120, "done": 60, "added": time.time() - 80},
        {"path": os.path.join(games, "Half Done"), "name": "Half Done", "engine": "rpgmaker",
         "label": "RPG Maker MV/MZ", "total": 50, "done": 25, "added": time.time() - 70, "playtime": 3600},
    ]
    os.makedirs(os.path.join(games, "Half Done"))
    os.makedirs(os.path.join(home, ".game_arabizer"), exist_ok=True)
    with open(os.path.join(home, ".game_arabizer", "library.json"), "w", encoding="utf-8") as f:
        json.dump(lib, f, ensure_ascii=False)
    return renpy, rpgm


def startup():
    """يشغّل البرنامج كعملية مستقلة (نفس مسار المستخدم: gui ← نسخ نفسه للمثبت ← حارس التشغيل ← Qt)."""
    home = H.fresh_home("arabizer-startup-")
    sample_library(home)
    env = dict(os.environ, HOME=home, USERPROFILE=home, QT_QPA_PLATFORM="offscreen",
               ARABIZER_EXIT_AFTER_HEALTHY="1", ARABIZER_HEALTHY_MS="5000", PYTHONDONTWRITEBYTECODE="1")
    for k in ("ARABIZER_NO_REDIRECT", "ARABIZER_ROLLED_BACK"):
        env.pop(k, None)
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, H.APP], capture_output=True, text=True, timeout=180, env=env)
    except subprocess.TimeoutExpired:
        fail("البرنامج لم يفتح أو لم يُغلق خلال 180 ثانية (تجمّد عند التشغيل)")
    logd = os.path.join(home, ".game_arabizer", "logs")
    sess = ""
    try:
        sess = open(os.path.join(logd, "session.log"), encoding="utf-8", errors="replace").read()
    except OSError:
        pass
    print(r.stdout[-3000:])
    print("----- session.log -----\n" + sess[-6000:])
    if r.returncode != 0:
        fail("رمز الخروج %s\n%s\n%s" % (r.returncode, r.stderr[-3000:], sess[-3000:]))
    m = re.search(r"ARABIZER_HEALTHY (\S+) (\w+)", r.stdout)
    if not m or m.group(2) != "ok":
        fail("لم تصل الواجهة لحالة «سليم» (النافذة لم تظهر أو حدث خطأ أثناء الفتح)\n" + sess[-3000:])
    if "Traceback" in sess or "Fatal Python error" in sess:
        fail("خطأ غير معالج أثناء التشغيل:\n" + sess[-4000:])
    if "CLEAN_EXIT" not in sess:
        fail("البرنامج لم يُغلق بشكل طبيعي")
    st = json.load(open(os.path.join(home, ".game_arabizer", "app", "startup.json"), encoding="utf-8"))
    if m.group(1) not in st.get("healthy", []):
        fail("حارس بدء التشغيل لم يسجّل الإصدار سليماً: %s" % st)
    if not os.path.isfile(os.path.join(home, ".game_arabizer", "app", "arabizer.py")):
        fail("البرنامج لم يثبّت نسخته (مطلوبة للتحديث التلقائي)")
    ok("✔ البرنامج %s يفتح ويبقى سليماً ويُغلق طبيعياً (%.1f ث)" % (m.group(1), time.time() - t0))


# ---------------------------------------------------------------------------------------------
def rollback():
    """رجوع تلقائي حقيقي: تحديث وصل للجهاز (99.0.0) يتوقف عند الفتح بخطأ مثل 5.60.1،
    فيرجع البرنامج وحده للإصدار السابق (الحالي) ويفتح سليماً ويُظهر إشعاراً ويحفظ التقرير."""
    home = H.fresh_home("arabizer-rollback-")
    sample_library(home)
    appdir = os.path.join(home, ".game_arabizer", "app")
    os.makedirs(appdir, exist_ok=True)
    src = open(H.APP, encoding="utf-8").read()
    cur = re.search(r'^VERSION = "([0-9.]+)"', src, re.M).group(1)
    marker = "self.big_grid, self.lib_any = False, False"  # سطر من بناء المكتبة: يعمل عند كل فتح
    assert marker in src, "تغيّر السطر الذي يحاكي خطأ 5.60.1 — حدّث هذا الفحص"
    broken = re.sub(r'^VERSION = "[0-9.]+"', 'VERSION = "99.0.0"', src, count=1, flags=re.M)
    broken = broken.replace(marker, 'self.big_grid, self.lib_any = big_mode["on"], False', 1)
    with open(os.path.join(appdir, "arabizer.py"), "w", encoding="utf-8") as f:
        f.write(broken)  # «التحديث» الذي نزل للتو
    with open(os.path.join(appdir, "arabizer_prev.py"), "w", encoding="utf-8") as f:
        f.write(src)  # الإصدار السابق السليم (كما يحفظه التحديث التلقائي)
    with open(os.path.join(appdir, "startup.json"), "w", encoding="utf-8") as f:
        json.dump({"healthy": [cur], "bad": {}}, f)  # الإصدار السابق سبق أن فتح سليماً على هذا الجهاز
    env = dict(os.environ, HOME=home, USERPROFILE=home, QT_QPA_PLATFORM="offscreen",
               ARABIZER_EXIT_AFTER_HEALTHY="1", ARABIZER_HEALTHY_MS="5000", PYTHONDONTWRITEBYTECODE="1")
    for k in ("ARABIZER_NO_REDIRECT", "ARABIZER_ROLLED_BACK"):
        env.pop(k, None)
    try:  # المستخدم يفتح البرنامج من مكانه المعتاد؛ البرنامج ينتقل للنسخة المثبتة الأحدث (99.0.0)
        r = subprocess.run([sys.executable, H.APP], capture_output=True, text=True, timeout=240, env=env)
    except subprocess.TimeoutExpired:
        fail("الرجوع التلقائي: البرنامج لم يُغلق خلال 240 ثانية")
    print(r.stdout[-3000:])
    st = json.load(open(os.path.join(appdir, "startup.json"), encoding="utf-8"))
    print(json.dumps(st, ensure_ascii=False, indent=1)[:2000])
    m = re.search(r"ARABIZER_HEALTHY (\S+) (\w+)", r.stdout)
    if not m or m.group(1) != cur or m.group(2) != "ok":
        fail("بعد التوقف لم يفتح الإصدار السابق %s سليماً:\n%s\n%s" % (cur, r.stdout[-2000:], r.stderr[-2000:]))
    if "99.0.0" not in st.get("bad", {}):
        fail("الإصدار المعطوب لم يُسجَّل فلا شيء يمنع تنزيله ثانية: %s" % st)
    if cur not in st.get("healthy", []):
        fail("الإصدار السابق لم يُسجَّل سليماً: %s" % st)
    v_inst = re.search(r'^VERSION = "([0-9.]+)"', open(os.path.join(appdir, "arabizer.py"), encoding="utf-8").read(4000), re.M)
    if not v_inst or v_inst.group(1) != cur:
        fail("النسخة المثبتة لم ترجع للإصدار السابق")
    rep = st["bad"]["99.0.0"].get("report") or ""
    if not os.path.isfile(rep) or "NameError" not in open(rep, encoding="utf-8").read():
        fail("تقرير الخطأ لم يُحفظ أو لا يحتوي سبب التوقف: %s" % rep)
    ok("✔ الرجوع التلقائي يعمل: 99.0.0 توقف عند الفتح ← رجع وحده إلى %s، وحُفظ التقرير" % cur)


# ---------------------------------------------------------------------------------------------
def until(cond, tries=60):
    """ينتظر شرطاً (حتى 6 ثوانٍ) بدل مدة ثابتة: مدة ثابتة تفشل أحياناً على جهاز بطيء. yield from until(lambda: …)"""
    for _ in range(tries):
        yield 100
        if cond():
            return


class DiskWatch:
    """كل سؤال للقرص من خيط الواجهة داخل with: اسم الدالة ومن استدعاها. الرسم لا يسأله: على جهاز مشغول يتجمّد البرنامج."""
    NAMES = [(os, n) for n in ("stat", "lstat", "listdir", "scandir")] + [
        (os.path, n) for n in ("exists", "isfile", "isdir", "getsize", "getmtime")] + [(__import__("builtins"), "open")]

    def __enter__(self):
        import threading
        self.hits, me, self.old = [], threading.get_ident(), [(o, n, getattr(o, n)) for o, n in self.NAMES]

        def spy(name, real):
            def call(*a, **kw):
                if threading.get_ident() == me:
                    f, at = sys._getframe(1), []  # لا traceback: هو نفسه يسأل القرص
                    while f and len(at) < 6:
                        at.append(f.f_code.co_name)
                        f = f.f_back
                    self.hits.append("%s ← %s" % (name, " ← ".join(at)))
                return real(*a, **kw)
            return call
        for o, n, real in self.old:
            setattr(o, n, spy(n, real))
        return self

    def __exit__(self, *_):
        for o, n, real in self.old:
            setattr(o, n, real)


def shot(w, name):
    """صورة للنافذة في مجلد SMOKE_SHOTS (يرفعها فحص الماك لتراجعها قبل الدمج)."""
    d = os.environ.get("SMOKE_SHOTS")
    if not d:
        return
    try:
        os.makedirs(d, exist_ok=True)
        w.grab().save(os.path.join(d, name + ".png"))
    except Exception as e:  # noqa
        print("shot %s: %r" % (name, e))


def drive():
    home = H.fresh_home("arabizer-drive-")
    renpy, rpgm = sample_library(home)
    if sys.platform.startswith("linux"):  # نسخ Proton وهمية: اثنتان من Steam وواحدة مثبتة يدوياً
        steam = os.path.join(home, ".local", "share", "Steam")
        for d in (os.path.join(steam, "steamapps", "common", "Proton 8.0"),
                  os.path.join(steam, "steamapps", "common", "Proton 9.0 (Beta)"),
                  os.path.join(steam, "compatibilitytools.d", "GE-Proton9-20")):
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "proton"), "w") as f:
                f.write("#!/bin/sh\n")

    app_mod = H.load_app()
    H.patch_offline_translation(app_mod)
    # مكتبة التعريبات المشتركة بلا إنترنت: فهرس محلي فيه تعريب لـ «Tiny Test Quest»، والتنزيل وهمي
    shared_src = "A young hero from a small village."
    shared_tr = "مشترك: بطل شاب من قرية صغيرة."
    sdir = os.path.join(home, ".game_arabizer", "shared")
    os.makedirs(sdir, exist_ok=True)
    with open(os.path.join(sdir, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "packs": [{"id": 42, "key": "f95-424242", "keys": ["f95-424242"],
                                           "name_key": "tiny-test-quest", "name": "Tiny Test Quest", "version": "1.0",
                                           "count": 1, "manual": 1, "author": "tester", "rating": 4.5, "votes": 2,
                                           "reviewed": True, "sha256": "abc"}]}, f)
    app_mod.shared_download = lambda pack, timeout=120: {"memory": {shared_src: shared_tr}, "manual": [shared_src],
                                                          "names": []}
    from PySide6 import QtCore, QtGui, QtWidgets

    errors, boxes = [], []

    deleted = []

    def hook(tp, val, tb):
        txt = "".join(traceback.format_exception(tp, val, tb))
        sys.__stderr__.write(txt)
        if app_mod._qt_deleted_error(tp, val):
            deleted.append(txt)  # البرنامج يتجاهلها عمداً (عنصر أُغلق قبل مؤقّته)؛ نعرضها فقط
            return
        errors.append(txt)

    def uhook(u):  # PySide6 يبلّغ عن أخطاء دوال الواجهة (resizeEvent…) من هنا
        if u.exc_type is None:
            return
        frames = traceback.extract_tb(u.exc_traceback) if u.exc_traceback else []
        txt = "%s\n%s" % (u.err_msg, "".join(traceback.format_exception(u.exc_type, u.exc_value, u.exc_traceback)))
        sys.__stderr__.write(txt)
        if any(os.path.abspath(f.filename) == os.path.abspath(H.APP) for f in frames):
            (deleted if app_mod._qt_deleted_error(u.exc_type, u.exc_value) else errors).append(txt)
    sys.unraisablehook = uhook

    # النوافذ المنبثقة لا تنتظر ضغطة: نسجّلها ونكمل (نافذة «خطأ» = فشل)
    MB = QtWidgets.QMessageBox

    def _rec(kind):
        def f(*a, **k):
            txt = " | ".join(str(x) for x in a[1:3] if isinstance(x, str))
            boxes.append((kind, txt))
            print("[%s] %s" % (kind, txt), flush=True)
            return MB.StandardButton.Yes if kind == "question" else MB.StandardButton.Ok
        return staticmethod(f)
    for kind in ("information", "warning", "critical", "question"):
        setattr(MB, kind, _rec(kind))
    MB.exec = lambda self: (boxes.append(("box", self.text() + "\n" + self.informativeText())), print("[box] " + self.text(), flush=True), 0)[2]
    QtWidgets.QDialog.exec = lambda self: (boxes.append(("dialog", self.windowTitle())), 0)[1]

    results = {}
    state = {"step": "init", "t": time.time()}

    def qt_web_ok():
        try:
            from PySide6 import QtWebEngineWidgets  # noqa
            return True
        except Exception:  # noqa
            return False

    def steps():
        w = None
        t_end = time.time() + 30
        while w is None or not w.isVisible():
            w = getattr(app_mod.qt_gui, "main", None)
            if time.time() > t_end:
                raise AssertionError("النافذة الرئيسية لم تظهر")
            yield 100
        app = QtWidgets.QApplication.instance()
        w.bridge.finished.connect(lambda r: results.__setitem__(os.path.abspath(r["info"]["root"]), r))
        w.bridge.failed.connect(lambda m: results.__setitem__("failed", m))

        state["step"] = "library"
        app_mod.lib_set(renpy, source="itch.io")  # شعار المنصة على الغلاف
        w.go(0)
        w.refresh_library()
        yield 800
        assert w.lib_cards[renpy].side() == "itch.io", "المصدر لم يظهر تحت الغلاف: " + w.lib_cards[renpy].side()
        shown = [p for p in w.lib_cards if p]
        assert len(shown) >= 4, "المكتبة التجريبية لم تظهر كاملة: %s" % shown
        ok("✔ المكتبة التجريبية ظهرت: %d ألعاب" % len(shown))
        for size in ((1280, 800), (960, 640), (1600, 1000), (1240, 820)):  # تغيير الحجم (سبب توقف 5.60.1)
            w.resize(*size)
            yield 150
        # الشريط الجانبي يطفو ويتمدد بالأسماء عند الوقوف عليه
        assert w.rail_fx.pinned and w.side_wrap.width() == app_mod.DS_RAIL_W, "الشريط ليس ممدداً بأسمائه عند أول فتح"
        w.rail_btn.click()
        yield 450
        w.rail_fx.set_expanded(True)
        yield from until(lambda: w.side_float.width() >= app_mod.DS_RAIL_W)
        assert w.side_float.width() > 150 and w.navs[0].text().strip() == "المكتبة", \
            "الشريط لم يتمدد: %d «%s»" % (w.side_float.width(), w.navs[0].text())
        w.navs[3].click()  # التنقل يعمل والشريط ممدد
        yield 300
        assert w.pages.currentIndex() == 5 and w.tr_tabs.isVisible(), "زر الشريط الممدد لم ينقل للصفحة"
        w.rail_fx.set_expanded(False)
        yield 450
        assert w.side_float.width() == 70 and not w.navs[0].text(), "الشريط لم يرجع لأيقونات"
        # فقاعة اسم القسم عند الوقوف على أيقونة الشريط (مثل GameHub)
        QtWidgets.QApplication.sendEvent(w.navs[0], QtCore.QEvent(QtCore.QEvent.Type.Enter))
        yield 200
        assert w.rail_fx.tip.isVisible() and w.rail_fx.tip.text == "المكتبة", "فقاعة اسم القسم لم تظهر"
        assert not w.rail_fx.tip.grab().isNull()
        QtWidgets.QApplication.sendEvent(w.navs[0], QtCore.QEvent(QtCore.QEvent.Type.Leave))
        yield 100
        assert not w.rail_fx.tip.isVisible(), "فقاعة اسم القسم لم تختفِ"
        # القوائم المنبثقة زجاجية (شفافة بزوايا دائرية وخلفية ضبابية)
        m_ = QtWidgets.QMenu(w)
        m_.addAction("عنصر أول")
        m_.addAction("عنصر ثانٍ")
        m_.popup(w.mapToGlobal(QtCore.QPoint(300, 200)))
        yield 300
        assert m_.testAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground), "القائمة ليست زجاجية"
        assert id(m_) in w.glass_popups.bgs, "لا خلفية ضبابية للقائمة"
        assert not m_.grab().isNull()
        m_.close()
        yield 100
        # التمديد اختياري: زر «توسيع الشريط» يثبّته مفتوحاً ويزيح الصفحة، وضغطة ثانية تطويه
        assert not w.rail_fx.hover, "التمدد بالوقوف يجب أن يكون مطفأً افتراضياً"
        w.rail_btn.click()
        yield 450
        assert w.rail_fx.pinned and w.side_wrap.width() > 150 and w.navs[0].text().strip() == "المكتبة", \
            "زر توسيع الشريط لم يثبّته مفتوحاً"
        # الشريط الممدد: الصفوف بعرض واحد داخل الشريط (لا تلتصق بحافته)، والأيقونات في عمود واحد،
        # واسم البرنامج وزر الطي بجانب الشعار، ورقم الإصدار في الأسفل
        rail_ = w.navs[0].parentWidget()
        rows_ = list(w.navs)
        assert [b_.text() for b_ in sorted(rows_, key=lambda b_: b_.y())] == [
            "المكتبة", "المتاجر", "التنزيلات", "الترجمة", "ترجمة الشاشة", "الإعدادات"], [b_.text() for b_ in rows_]
        assert len({b_.width() for b_ in rows_}) == 1, "صفوف الشريط بعروض مختلفة: %s" % [b_.width() for b_ in rows_]
        for b_ in rows_:
            g_ = b_.geometry()
            assert g_.left() >= 8 and rail_.width() - g_.right() >= 8, "الصف ملتصق بحافة الشريط: %s" % g_
        img_ = w.navs[1].grab().toImage()
        dpr_ = img_.width() / max(1, w.navs[1].width())
        box_ = [x for x in range(img_.width()) for y in range(int(img_.height() * 0.3), int(img_.height() * 0.7))
                if img_.pixelColor(x, y).lightness() > 100 and img_.pixelColor(x, y).alpha() > 120]
        b1_ = w.navs[1]
        icon_ = [x for x in box_ if (x > img_.width() - 40 * dpr_ if b1_.isRightToLeft() else x < 40 * dpr_)]
        text_ = [x for x in box_ if 40 * dpr_ <= x <= img_.width() - 40 * dpr_]
        near_ = (max(text_) > img_.width() - 80 * dpr_) if b1_.isRightToLeft() else (min(text_ or [999]) < 80 * dpr_)
        assert icon_ and text_ and near_, \
            "الأيقونة أو الاسم ليسا في بداية السطر: rtl=%s/%s style=%s text=%r size=%s img=%dx%d xs=%s..%s icon=%s" % (
                b1_.isRightToLeft(), w.isRightToLeft(), b1_.toolButtonStyle(), b1_.text(), b1_.size(),
                img_.width(), img_.height(), min(box_) if box_ else None, max(box_) if box_ else None,
                b1_.iconSize())
        _hn = w.rail_head[2]
        assert _hn.isVisible() and abs(w.rail_btn.geometry().center().y() - w.logo_btn.geometry().center().y()) < 6, \
            "اسم البرنامج وزر الطي ليسا بجانب الشعار"
        assert w.ver_lbl.isVisible() and w.ver_lbl.text() == "الإصدار " + app_mod.VERSION, w.ver_lbl.text()
        assert _hn.width() >= _hn.sizeHint().width(), "اسم البرنامج مقصوص في رأس الشريط: %d < %d" % (
            _hn.width(), _hn.sizeHint().width())
        shot(w, "rail_expanded")
        ok("✔ الشريط الممدد: صفوف بعرض واحد داخل الحافة، الأيقونات يميناً، الاسم وزر الطي بجانب الشعار")
        # «يُعرّب الآن»: يظهر أثناء التعريب فقط، باللعبة والنسبة والوقت الباقي
        assert w.rail_job.isHidden(), "صندوق «يُعرّب الآن» ظاهر بلا تعريب"
        w.busy, w.job_root, w.job_stage, w.job_prog, w.t0 = True, renpy, 2, (64, 100), time.time() - 640
        w.gp_job_refresh()
        assert w.rail_job.isVisible() and w.rail_job.info.text() == "64٪، بقي نحو 6 دقائق", w.rail_job.info.text()
        assert w.lib_cards[renpy].state()[0] == "يُعرّب الآن 64٪", w.lib_cards[renpy].state()
        yield 700
        shot(w, "rail_job")
        w.busy, w.job_root, w.job_prog = False, None, (0, 0)
        w.rail_job.sync()
        assert w.rail_job.isHidden()
        w.rail_btn.click()
        yield 450
        assert not w.rail_fx.pinned and w.side_wrap.width() == 70 and not w.navs[0].text(), "زر طيّ الشريط لم يعمل"
        assert not w.rail_head[2].isVisible() and w.rail_btn.geometry().top() > w.logo_btn.geometry().bottom(), \
            "زر التوسيع ليس تحت الشعار حين يُطوى"
        _vp = w.ver_lbl.parentWidget()
        _vg = w.ver_lbl.geometry().translated(_vp.pos())
        assert w.ver_lbl.isVisible() and _vp.parentWidget().rect().contains(_vg), ("رقم الإصدار خارج الشريط", _vg)
        assert w.ver_lbl.fontMetrics().horizontalAdvance(w.ver_lbl.text()) <= w.ver_lbl.width(), "رقم الإصدار مقصوص"
        # أصغر نافذة (960×640): الشريط يتكيّف مع مساحته الفعلية — مطوياً لا يختبئ زر الطي تحت الشعار ولا يتراكب
        # شيء، وممدداً لا تتجاوز الصفوف حافته (كانت الأيقونات مقصوصة عند المستخدم)
        _sz = w.size()
        w.resize(960, 640)
        yield 500
        rail_ = w.navs[0].parentWidget()
        _vis = [b_ for b_ in w.navs if b_.isVisible()]

        def _inside(tag_):
            r_ = rail_.rect()
            for b_ in _vis + [w.rail_btn]:
                g_ = b_.geometry() if b_.parentWidget() is rail_ else \
                    QtCore.QRect(b_.mapTo(rail_, QtCore.QPoint(0, 0)), b_.size())
                assert r_.contains(g_), "%s: «%s» خارج الشريط %s ⊄ %s" % (tag_, b_.accessibleName(), g_, r_)
            ys_ = sorted((b_.mapTo(rail_, QtCore.QPoint(0, 0)).y(), b_.height()) for b_ in _vis)
            for (y1, h1), (y2, _h2) in zip(ys_, ys_[1:]):
                assert y1 + h1 <= y2, "%s: أزرار الشريط متراكبة" % tag_
        _inside("مطوي")
        lg_ = w.logo_btn.mapTo(rail_, QtCore.QPoint(0, 0)).y() + w.logo_btn.height()
        assert w.rail_btn.mapTo(rail_, QtCore.QPoint(0, 0)).y() >= lg_, "زر الطي تحت الشعار في النافذة الصغيرة"
        w.rail_btn.click()
        yield 500
        _inside("ممدد")
        _hn2 = w.rail_head[2]
        assert not _hn2.isVisible() or _hn2.width() >= _hn2.sizeHint().width(), "اسم البرنامج مقصوص"
        shot(w, "rail_expanded_small")
        w.rail_btn.click()
        yield 450
        w.resize(_sz)
        yield 300
        ok("✔ الشريط في أصغر نافذة: لا تراكب ولا قصّ، مطوياً وممدداً")
        w.go(0)
        yield 300
        # الإشعارات: إشعاران على الأكثر، و«تم تعريب» المتتالية تُجمع في إشعار واحد (كانت تتكدس فوق المحتوى)
        for n_ in ("لعبة 1", "لعبة 2", "لعبة 3", "لعبة 4"):
            w.toast("تم تعريب " + n_, "", "ok", (), 9000, group="arabized")
            yield 60
        live_ = [t_ for t_ in w._toasts if not t_.closing and getattr(t_, "group", None) == "arabized"]
        assert len(live_) == 1 and live_[0].property("titleText") == "تم تعريب 4 ألعاب", \
            [t_.property("titleText") for t_ in w._toasts if not t_.closing]
        for n_ in range(3):
            w.toast("إشعار %d" % n_, "", "ok", (), 9000)
            yield 60
        assert len([t_ for t_ in w._toasts if not t_.closing]) <= w.TOAST_MAX, "تجاوزت الإشعارات الحد"
        for t_ in list(w._toasts):
            t_.dismiss()
        # إضافة الترجمة أثناء اللعب لم تُحمَّل (سجل BepInEx أقدم من التشغيل): إشعار بترجمة الشاشة بدلها
        _ug = os.path.join(os.path.dirname(renpy), "UnityLive")
        os.makedirs(os.path.join(_ug, "BepInEx", "core"), exist_ok=True)
        open(os.path.join(_ug, "winhttp.dll"), "w").close()
        open(os.path.join(_ug, "BepInEx", "LogOutput.log"), "w").close()
        os.utime(os.path.join(_ug, "BepInEx", "LogOutput.log"), (1000, 1000))
        _items = app_mod.lib_load()
        _items.append({"path": _ug, "name": "Unity Live", "engine": "unity"})
        app_mod.lib_save(_items)

        class _P:
            pid = os.getpid()

            def poll(self):
                return None
        _t0 = time.time()
        w.sessions[_ug] = app_mod.GameSession(_ug, proc=_P(), t0=_t0)
        _sb = app_mod.screen_backend
        app_mod.screen_backend = lambda: (None, "x")
        try:
            w.live_plugin_watch(_ug, _t0)
        finally:
            app_mod.screen_backend = _sb
            del w.running[_ug]
        yield 150
        assert any("لم تعمل" in (t_.property("titleText") or "") for t_ in w._toasts if not t_.closing), \
            [t_.property("titleText") for t_ in w._toasts]
        assert app_mod.lib_get(_ug).get("live_failed")
        app_mod.lib_remove(_ug)
        for t_ in list(w._toasts):
            t_.dismiss()
        ok("✔ إضافة لم تعمل أثناء اللعب: إشعار بترجمة الشاشة بدلها")
        # ملف ترجمة كبير لم يُصحَّح بعد: يُصحَّح قبل التشغيل في خيط آخر والنافذة لا تتوقف (Digimon Survive: 9 ثوانٍ)
        _big = [os.path.join(_ug, "_big.txt")]
        with open(_big[0], "w", encoding="utf-8") as _f:
            _f.write("x" * 300000)
        _keep = app_mod.unity_sounds, app_mod._xunity_files, app_mod.detect_game
        _gate, _done, _e = threading.Event(), [], {"engine": "unity", "name": "Unity Live"}
        app_mod.unity_sounds = lambda root: _gate.wait(10)
        app_mod._xunity_files = lambda root: _big
        app_mod.detect_game = lambda p_: {"root": p_}
        try:
            _t0 = time.time()
            assert w.unity_fix_before(_ug, _e, lambda: _done.append(w.unity_fix_before(_ug, _e, None))) is True
            assert w.unity_fix_before(_ug, _e, None) is True and not _done and time.time() - _t0 < 1   # ضغطة ثانية لا تشغّل مرتين
            _gate.set()
            for _ in range(60):
                if _done:
                    break
                yield 50
            assert _done == [False], _done
            assert w.unity_fix_before(_ug, {"engine": "renpy"}, None) is False
        finally:
            app_mod.unity_sounds, app_mod._xunity_files, app_mod.detect_game = _keep
            os.remove(_big[0])
        ok("✔ تصحيح ترجمة لعبة Unity قبل تشغيلها لا يجمّد النافذة")
        # نسخة ماك/لينكس أصلية (run_bepinex.sh): الترجمة تُكتب داخل ملفات اللعبة (Stuck at Home)
        open(os.path.join(_ug, "run_bepinex.sh"), "w").close()
        _items = app_mod.lib_load()
        _items.append({"path": _ug, "name": "Unity Native", "engine": "unity"})
        app_mod.lib_save(_items)
        _t0 = time.time()
        w.sessions[_ug] = app_mod.GameSession(_ug, proc=_P(), t0=_t0)
        _sb = app_mod.screen_backend
        app_mod.screen_backend = lambda: (None, "x")
        _jobs = []
        _sj = w.start_job
        w.start_job = lambda p_, *a, **k: _jobs.append(p_)
        try:
            w.toast("✔ إشعار آخر", "")  # إشعار يصل في الوقت نفسه (مثل «قارئ أدق» على ويندوز) لا يُضيّع زرّ التعريب
            w.live_plugin_watch(_ug, _t0)
            yield 150
            assert app_mod.lib_get(_ug).get("unity_infile"), app_mod.lib_get(_ug)
            _tt = [t_ for t_ in w._toasts if not t_.closing and "إضافة الترجمة" in (t_.property("titleText") or "")]
            assert _tt, [t_.property("titleText") for t_ in w._toasts]
            _btn = [b_ for b_ in _tt[0].findChildren(QtWidgets.QPushButton) if "داخل ملفاتها" in b_.text()]
            assert _btn, "لا زر «عرّبها داخل ملفاتها»"
            _btn[0].click()
            yield 100
            assert _jobs == [_ug], _jobs
        finally:
            app_mod.screen_backend = _sb
            w.start_job = _sj
            w.running.pop(_ug, None)
        app_mod.lib_remove(_ug)
        for t_ in list(w._toasts):
            t_.dismiss()
        ok("✔ BepInEx لم يعمل في نسخة أصلية: «عرّبها داخل ملفاتها»")
        # الإضافة تعمل لكنها لا ترى إلا حروفاً مفردة (حوار يُرسم حرفاً حرفاً بنظام لا نعرفه)
        _td = os.path.join(_ug, "BepInEx", "Translation", "ar", "Text")
        os.makedirs(_td, exist_ok=True)
        with open(os.path.join(_td, "_AutoGeneratedTranslations.txt"), "w", encoding="utf-8") as f_:
            f_.write("".join("%s=%s\n" % (c_, c_) for c_ in "abcdefghijklmnopqrstuvwxyzABCDEFGH"))
        _items = app_mod.lib_load()
        _items.append({"path": _ug, "name": "Unity Letters", "engine": "unity"})
        app_mod.lib_save(_items)
        _jobs = []
        _sj = w.start_job
        w.start_job = lambda p_, *a, **k: _jobs.append(p_)
        try:
            assert w.unity_letter_check(_ug)
            yield 150
            assert app_mod.lib_get(_ug).get("unity_infile"), app_mod.lib_get(_ug)
            _tt = [t_ for t_ in w._toasts if not t_.closing and "حرفاً حرفاً" in (t_.property("titleText") or "")]
            assert _tt, [t_.property("titleText") for t_ in w._toasts]
            _btn = [b_ for b_ in _tt[0].findChildren(QtWidgets.QPushButton) if "داخل ملفاتها" in b_.text()]
            assert _btn, "لا زر «عرّبها داخل ملفاتها»"
            _btn[0].click()
            yield 100
            assert _jobs == [_ug], _jobs
            assert not w.unity_letter_check(_ug)  # مرة واحدة لكل لعبة
        finally:
            w.start_job = _sj
        app_mod.lib_remove(_ug)
        __import__("shutil").rmtree(os.path.join(_ug, "BepInEx", "Translation"), True)
        for t_ in list(w._toasts):
            t_.dismiss()
        ok("✔ حوار يُرسم حرفاً حرفاً بنظام غير معروف: «عرّبها داخل ملفاتها»")
        # انهيار WoW64 العشوائي في Wine (ألعاب WOLF على الماك): يعيد البرنامج التشغيل بنفسه مرتين ثم يظهر الخطأ
        _lp = os.path.join(app_mod.CACHE_DIR, "logs", "builtin_WowFlake.log")
        os.makedirs(os.path.dirname(_lp), exist_ok=True)
        with open(_lp, "w", encoding="utf-8") as f_:
            f_.write("err:seh:NtRaiseException Exception frame is not in stack limits => unable to dispatch exception.\n")

        class _Dead:
            returncode = 5

            def poll(self):
                return 5
        _plays, _fails = [], []
        _pl, _sf, _plat = w.play, w.show_launch_failure, app_mod.sys.platform
        w.play = lambda p_, *a, **k: _plays.append(p_)
        w.show_launch_failure = lambda *a, **k: _fails.append(a)
        _items = app_mod.lib_load()
        _items.append({"path": _ug, "name": "Wow Flake", "engine": "wolf", "wine_alt": True})
        app_mod.lib_save(_items)
        try:
            for _ in range(3):  # على نسخة Wine الثانية أصلاً: محاولتان ثم رسالة الخطأ
                w.sessions[_ug] = app_mod.GameSession(_ug, proc=_Dead(), t0=time.time())
                w.sessions[_ug].log = _lp
                w.poll_running()
                yield 1700
            assert _plays == [_ug, _ug], _plays
            assert len(_fails) == 1, _fails
            # على الماك بنسخة Wine الأساسية: بعد محاولتين تنتقل اللعبة للنسخة الثانية وتُشغَّل من جديد
            app_mod.lib_set(_ug, wine_alt=None)
            app_mod.sys.platform = "darwin"
            del _plays[:]
            for _ in range(3):
                w.sessions[_ug] = app_mod.GameSession(_ug, proc=_Dead(), t0=time.time())
                w.sessions[_ug].log = _lp
                w.poll_running()
                yield 1700
            assert _plays == [_ug, _ug, _ug], _plays
            assert app_mod.lib_get(_ug).get("wine_alt"), app_mod.lib_get(_ug)
            assert len(_fails) == 1, _fails
        finally:
            app_mod.sys.platform = _plat
            w.play, w.show_launch_failure = _pl, _sf
            w.running.pop(_ug, None)
            w.sessions.pop(_ug, None)
            app_mod.lib_remove(_ug)
        ok("✔ انهيار Wine العشوائي: إعادة تشغيل مرتين، ثم نسخة Wine الثانية على Mac")
        # مكونات ويندوز: سجل Wine يقول «d3dx11_43.dll not found» ← تثبيت حزمتها ثم إعادة التشغيل بلا رسالة خطأ
        _items = app_mod.lib_load()
        _items.append({"path": _ug, "name": "Needs DX", "engine": "unity"})
        app_mod.lib_save(_items)
        _bl = os.path.join(app_mod.CACHE_DIR, "logs", "builtin_needs_dx.log")
        with open(_bl, "w", encoding="utf-8") as f_:
            f_.write('0024:err:module:import_dll Library d3dx11_43.dll (which is needed by L"Z:\\g\\Game.exe") not found\n')
        _got = []
        _wu, _pl = w.wine_packages_ui, w.play
        w.wine_packages_ui = lambda p_, names=None, then=None: _got.append((p_, names, then))
        try:
            w.show_launch_failure(_bl, 53, _ug)
            assert _got and _got[0][1] == ["d3dx11"] and _got[0][2], _got
            # وزر القائمة: نافذة اختيار المكونات
            QtCore.QTimer.singleShot(300, lambda: w._wine_pkg_dlg[0].reject())
            w.wine_packages_pick(_ug)
            assert set(w._wine_pkg_dlg[1]) == set(app_mod.WINE_PACKAGES), list(w._wine_pkg_dlg[1])
        finally:
            w.wine_packages_ui, w.play = _wu, _pl
            app_mod.lib_remove(_ug)
        ok("✔ مكونات Windows: من سجل Wine تُثبَّت الحزمة الناقصة ثم تُعاد اللعبة")
        # لعبة ستيم محمية: ستيم لويندوز يُثبَّت ← الدخول فيه ← ‎-applaunch‎ (كلها بلا تشغيل حقيقي)
        _items = app_mod.lib_load()
        _items.append({"path": _ug, "name": "Koumajou", "engine": "unity", "steamcmd": True, "appid": "1229880"})
        app_mod.lib_save(_items)
        _calls = []
        _orig = {n_: getattr(app_mod, n_) for n_ in ("steamwin_installed", "steamwin_logged_in", "steamwin_start",
                                                    "steamwin_launch", "builtin_ready", "builtin_package_needs")}
        _iru = w.install_runtime_ui
        try:
            app_mod.builtin_ready = lambda: ("/w/bin/wine", "/dxvk")
            app_mod.builtin_package_needs = lambda e_, wn_, pf_: []
            _uw = w.steam_unified_login
            w.steam_unified_login = lambda then=None, page=0: _calls.append(("wizard", page))
            app_mod.steamwin_installed = lambda: False
            w.steamwin_play(_ug)
            app_mod.steamwin_installed = lambda: True
            app_mod.steamwin_logged_in = lambda: ""
            w.steamwin_play(_ug)
            w.steam_unified_login = _uw
            app_mod.steamwin_logged_in = lambda: "76561197960278073"
            _slow, _seen = [], threading.Event()
            def _fake_launch(root, appid, log=None, step=None, cancelled=None):
                if _slow:  # ستيم بطيء: ينتظر حتى يُلغى
                    step("Steam يبدأ")
                    for _ in range(200):
                        if cancelled():
                            _calls.append(("cancel", appid))
                            return
                        time.sleep(0.05)
                if step:
                    step("Steam يبدأ")
                    _seen.wait(20)  # الخطوة تبقى على الزر حتى يراها الفحص (كان 0.25 ث تفوته على جهاز بطيء)
                _calls.append(("launch", appid))
            app_mod.steamwin_launch = _fake_launch
            _prew = []
            _op, _pl = app_mod.steamwin_prewarm, app_mod.plan_launch
            app_mod.steamwin_prewarm = lambda e_, log=None: _prew.append(e_["appid"]) or True
            app_mod.plan_launch = lambda e_: {"needs": [app_mod.NEED_STEAMWIN]}
            try:
                w.open_game(_ug)  # فتح صفحة لعبة ستيم يبدأ ستيم في الخلفية
                for _ in range(20):
                    if _prew:
                        break
                    yield 50
                assert _prew == ["1229880"], _prew
            finally:
                app_mod.steamwin_prewarm, app_mod.plan_launch = _op, _pl
            w.steamwin_play(_ug)
            yield from until(lambda: "Steam يبدأ" in w.game_play.text())
            assert "Steam يبدأ" in w.game_play.text() and not w.game_play.isEnabled(), w.game_play.text()
            _n = len(_calls)
            w.steamwin_play(_ug)  # ضغطة ثانية واللعبة تبدأ: لا أمر ثانٍ
            assert w.launching == {_ug} and len(_calls) == _n, (_calls, w.launching)
            w.sync_running(_ug)  # تحديث المكتبة أو إعادة بناء الصفحة أثناء الانتظار لا يرجعان الزر لـ «العب»
            assert "Steam يبدأ" in w.game_play.text() and not w.game_play.isEnabled(), w.game_play.text()
            w.open_game(_ug)
            assert "Steam يبدأ" in w.game_play.text() and not w.game_play.isEnabled(), w.game_play.text()
            _ofc = next(c_ for c_ in w.findChildren(QtWidgets.QCheckBox) if c_.accessibleName() == "اللعب بلا اتصال")
            assert not _ofc.isChecked()
            _ofc.click()  # «اللعب بلا اتصال» لهذه اللعبة وحدها
            assert app_mod.lib_get(_ug).get("steam_offline") is True
            _ofc.click()
            assert not app_mod.lib_get(_ug).get("steam_offline")
            _seen.set()
            yield from until(lambda: _ug not in w.launching)
            assert _calls.count(("launch", "1229880")) == 1, _calls
            # انتظار طويل: الزر يعرض المدة ويصير «إلغاء»، والضغط يوقف التشغيل ويعيد «العب»
            _ca, app_mod.STEAM_CANCEL_AFTER = app_mod.STEAM_CANCEL_AFTER, 0
            _slow.append(1)
            w.steamwin_play(_ug)
            for _ in range(60):
                if "إلغاء" in w.game_play.text():
                    break
                yield 50
            assert "إلغاء" in w.game_play.text() and "Steam يبدأ" in w.game_play.text() and w.game_play.isEnabled(), \
                w.game_play.text()
            w.game_play.click()
            for _ in range(60):
                if "العب" in w.game_play.text() and w.game_play.isEnabled():
                    break
                yield 50
            assert "العب" in w.game_play.text() and _calls[-1] == ("cancel", "1229880"), (w.game_play.text(), _calls)
            assert _ug not in w.launching and not w.launch_wait
            _slow.clear()
            app_mod.STEAM_CANCEL_AFTER = _ca
            w.game_path = None  # الخطوات التالية تضع ألعاباً أخرى في المسار نفسه وتفتح صفحتها من جديد
            # مجموعة «ستيم لويندوز» في الإعدادات: الحالة وزر التشغيل/الإيقاف وخيار «أبقِ ستيم جاهزاً»
            _srows = w.steam_rows()
            w.steam_timer.stop()
            assert len(_srows) == 2
            w.steam_show("ready", app_mod.STEAM_STATES["ready"], "76561197960278073")
            assert w.steam_state_lbl.text() == "Steam جاهز" and w.steam_state_btn.text() == "إيقاف Steam" \
                and w.steam_state_btn.isEnabled(), (w.steam_state_lbl.text(), w.steam_state_btn.text())
            w.steam_show("stopped", app_mod.STEAM_STATES["stopped"], "")
            assert "لم تدخل" in w.steam_state_lbl.text() and not w.steam_state_btn.isEnabled()
            w.steam_show("stopped", app_mod.STEAM_STATES["stopped"], "76561197960278073")
            _st, _ss, _sd = app_mod.steamwin_start, app_mod.steamwin_session, app_mod.steamwin_shutdown
            _sc = []
            app_mod.steamwin_start = lambda args, log=None: _sc.append(("start", tuple(args)))
            app_mod.steamwin_shutdown = lambda: _sc.append(("stop",))
            try:
                w.steam_state_btn.click()  # متوقف ← يبدأ في الخلفية بلا نافذة
                for _ in range(20):
                    if _sc:
                        break
                    yield 50
                assert _sc == [("start", ("-silent",))], _sc
                yield 300  # الزر يعود بعد انتهاء العملية
                w.steam_show("ready", app_mod.STEAM_STATES["ready"], "76561197960278073")
                assert w.steam_state_btn.isEnabled(), sorted(w.sessions)
                w.steam_state_btn.click()
                for _ in range(20):
                    if len(_sc) > 1:
                        break
                    yield 50
                assert _sc[-1] == ("stop",), _sc
                _kc = app_mod.load_cfg()
                _kc["steam_keep_ready"] = True
                app_mod.save_cfg(_kc)
                _or, _oi = app_mod.steamwin_running, app_mod.steamwin_installed
                app_mod.steamwin_running, app_mod.steamwin_installed = (lambda: False), (lambda: True)
                del _sc[:]
                w.steam_keep_ready()  # مع فتح البرنامج
                for _ in range(20):
                    if _sc:
                        break
                    yield 50
                assert _sc == [("start", ("-silent",))], _sc
                app_mod.steamwin_running, app_mod.steamwin_installed = _or, _oi
                _kc["steam_keep_ready"] = False
                app_mod.save_cfg(_kc)
            finally:
                app_mod.steamwin_start, app_mod.steamwin_session, app_mod.steamwin_shutdown = _st, _ss, _sd
            yield 100
            assert _calls == [("wizard", 2), ("wizard", 2), ("launch", "1229880"), ("cancel", "1229880")], _calls  # معالج الدخول صفحة 3
            # اتفاقية الناشر في برنامجنا: «أوافق وألعب» تحفظ الموافقة ثم تُشغَّل اللعبة (بلا نافذة ستيم)
            _eo = {n_: getattr(app_mod, n_) for n_ in ("steamwin_eula_pending", "steamwin_eula_html",
                                                       "steamwin_eula_accept")}
            _acc = []
            _eu = [{"id": "1229880_eula_0", "name": "Test EULA", "url": "https://store.steampowered.com/eula/x",
                    "version": "2"}]
            app_mod.steamwin_eula_pending = lambda a_: [] if _acc else _eu
            app_mod.steamwin_eula_html = lambda u_: "<p>The following <b>Terms</b></p>"
            app_mod.steamwin_eula_accept = lambda a_, e_: _acc.append((a_, [x["id"] for x in e_]))
            _we = w.watch_external
            # متابعة التشغيل السابق تعيد نفسها كل 3 ثوانٍ (t_ > 0)، وتصل هنا على جهاز بطيء: ليست من هذا التشغيل
            w.watch_external = lambda p_, t_=0, m_=40: t_ or _calls.append(("watch", t_, m_))
            try:
                del _calls[:]
                w.watch_external(_ug, 2, 100)
                w.steamwin_play(_ug)
                yield 300
                _dlg, _view, _okb = w._eula_dlg
                assert _dlg.isVisible() and "Terms" in _view.toPlainText(), _view.toPlainText()[:200]
                assert _calls == [], _calls  # لا تشغيل قبل الموافقة
                _okb.click()
                for _ in range(30):
                    if _calls:
                        break
                    yield 100
                assert _acc == [("1229880", ["1229880_eula_0"])], _acc
                assert _calls[0] == ("launch", "1229880"), _calls
                for _ in range(20):
                    if ("watch", 0, 100) in _calls:
                        break
                    yield 100
                assert ("watch", 0, 100) in _calls, _calls  # يتابع عملية اللعبة: «إنهاء اللعبة» ووقت اللعب
            finally:
                del w.watch_external
                for n_, f_ in _eo.items():
                    setattr(app_mod, n_, f_)
        finally:
            for n_, f_ in _orig.items():
                setattr(app_mod, n_, f_)
            w.install_runtime_ui = _iru
            app_mod.lib_remove(_ug)
        ok("✔ Steam لنظام Windows: تثبيت ← دخول ← اتفاقية الناشر في برنامجنا ← تشغيل اللعبة من Steam")
        # مكوّن إضافي فشل تثبيته (DirectX أبريل 2006 لا يطابق): إشعار بلا نافذة، واللعبة تعمل
        _ran = []

        def _bad(pr_, st_):
            raise RuntimeError("ملف DirectX (أبريل 2006) المحمّل لا يطابق")
        w.install_runtime_ui(_bad, "مكونات Windows", "⏳ ...", lambda: _ran.append(1), title="المشغّل المدمج",
                             optional=True)
        for _ in range(30):
            if _ran:
                break
            yield 100
        assert _ran == [1], "اللعبة لم تُشغَّل بعد فشل مكوّن إضافي"
        assert not [x for x in QtWidgets.QApplication.topLevelWidgets()
                    if isinstance(x, QtWidgets.QMessageBox) and x.isVisible()], "ظهرت نافذة تحجب اللعبة"
        ok("✔ مكوّن Windows إضافي لم يُثبَّت: إشعار فقط واللعبة تعمل")
        # انهيار WoW64 في منتصف اللعب: لا إعادة تشغيل، والمرة القادمة بنسخة Wine الثانية (على الماك)
        _items = app_mod.lib_load()
        _items.append({"path": _ug, "name": "Mid Crash", "engine": "wolf"})
        app_mod.lib_save(_items)
        _plays = []
        _pl, _plat = w.play, app_mod.sys.platform
        w.play = lambda p_, *a, **k: _plays.append(p_)
        app_mod.sys.platform = "darwin"
        try:
            w.sessions[_ug] = app_mod.GameSession(_ug, proc=_Dead(), t0=time.time() - 60)
            w.sessions[_ug].log = _lp
            w.poll_running()
            yield 300
            assert not _plays, _plays
            assert app_mod.lib_get(_ug).get("wine_alt"), app_mod.lib_get(_ug)
            _tt = [t_ for t_ in w._toasts if not t_.closing and "أثناء اللعب" in (t_.property("titleText") or "")]
            assert _tt, [t_.property("titleText") for t_ in w._toasts]
            _btn = [b_ for b_ in _tt[0].findChildren(QtWidgets.QPushButton) if "الآن" in b_.text()]
            _btn[0].click()
            yield 100
            assert _plays == [_ug], _plays
        finally:
            app_mod.sys.platform = _plat
            w.play = _pl
            w.running.pop(_ug, None)
            w.sessions.pop(_ug, None)
            app_mod.lib_remove(_ug)
            for t_ in list(w._toasts):
                t_.dismiss()
        ok("✔ انهيار Wine أثناء اللعب: نسخة Wine الثانية من المرة القادمة")
        # طريقة رسوميات فشلت (أُغلقت فوراً برمز 1): إشعار، والتشغيل مرة ثانية بالطريقة التالية وحده
        _items = app_mod.lib_load()
        _items.append({"path": _ug, "name": "Gfx Fail", "engine": "unity", "runner": "builtin"})
        app_mod.lib_save(_items)
        _plays = []
        _pl = w.play
        w.play = lambda p_, *a, **k: _plays.append((p_, a))
        _ogr, _ofl, _odx = app_mod.graphics_ready, app_mod.find_launch, app_mod.game_dx_api
        app_mod.graphics_ready = lambda st_: "/x"
        app_mod.find_launch = lambda e_: {"kind": "win", "target": os.path.join(_ug, "G.exe")}
        app_mod.game_dx_api = lambda r_, x_: "11"

        class _GfxDead:
            returncode = 1
            arabizer_graphics = "dxmt"
            arabizer_log = None

            def poll(self):
                return 1
        try:
            w.sessions[_ug] = app_mod.GameSession(_ug, proc=_GfxDead(), t0=time.time() - 3)
            w.poll_running()
            for _ in range(30):
                if _plays:
                    break
                yield 100
            assert _plays and _plays[0][0] == _ug, _plays
            _pp = app_mod.launch_profile(app_mod.lib_get(_ug))
            assert _pp["graphics"] == "dxvk", _pp  # التالية بعد DXMT
            _tt = [t_ for t_ in w._toasts if not t_.closing and "DXMT" in (t_.property("titleText") or "")]
            assert _tt, [t_.property("titleText") for t_ in w._toasts]
            _h = app_mod.lib_get(_ug)["launch_props"]["history"]
            assert _h[-1]["graphics"] == "dxmt" and not _h[-1]["ok"], _h
        finally:
            w.play = _pl
            app_mod.graphics_ready, app_mod.find_launch, app_mod.game_dx_api = _ogr, _ofl, _odx
            w.sessions.pop(_ug, None)
            w.__dict__.get("_gfx_tried", {}).pop(_ug, None)
            app_mod.lib_remove(_ug)
            for t_ in list(w._toasts):
                t_.dismiss()
        ok("✔ طريقة رسوميات فشلت: تُجرَّب التالية وحدها وتُسجَّل")
        # لوحة «خصائص التشغيل»: اختيار DXVK يُحفظ لهذه اللعبة، و«رجوع للتلقائي» يمسحه
        _items = app_mod.lib_load()
        _items.append({"path": _ug, "name": "Panel Game", "engine": "unity", "runner": "builtin"})
        app_mod.lib_save(_items)
        _ofl = app_mod.find_launch
        app_mod.find_launch = lambda e_: {"kind": "win", "target": os.path.join(_ug, "G.exe")}
        try:
            if os.name != "nt":  # ألعاب ويندوز على ماك ولينكس فقط؛ على ويندوز لا طبقة رسوميات تُختار
                w.open_launch_panel(_ug)  # صفوف في قسم «الرسوميات» بصفحة إعدادات اللعبة، وكل تغيير يُحفظ فوراً
                yield 400
                assert w.pages.currentIndex() == app_mod.PAGE_GAME_SETTINGS and w.gs_key == "gfx", (w.pages.currentIndex(), w.gs_key)
                shot(w, "game_settings_graphics")
                w.gs_btns["run"]()  # «المشغّل»: طريقة التشغيل قائمة واحدة
                yield 250
                shot(w, "game_settings_run_win")
                _rc = [c_ for c_ in w.gs_stack.currentWidget().findChildren(QtWidgets.QComboBox) if c_.findData("builtin") >= 0]
                assert _rc and _rc[0].currentData() == "builtin", "قائمة طريقة التشغيل لا تعرض المشغّل الحالي"
                w.gs_btns["gfx"]()
                yield 200
                _f = w._launch_ctl
                _f["graphics"].setCurrentIndex(_f["graphics"].findData("dxvk"))
                _f["fps"].setValue(60)
                yield 100
                _pp = app_mod.launch_profile(app_mod.lib_get(_ug))
                assert _pp["graphics"] == "dxvk" and _pp["fps_limit"] == 60 and "graphics" in _pp["_user"], _pp
                w._launch_ctl["reset"].click()
                yield 300
                _pp = app_mod.launch_profile(app_mod.lib_get(_ug))
                assert _pp["graphics"] == "auto" and "_user" not in _pp, _pp
                assert w.pages.currentIndex() == app_mod.PAGE_GAME_SETTINGS and w.gs_key == "gfx", "تغيير إعداد أخرجك من صفحة الإعدادات"
                w.gs_back.click()
                yield 300
                assert w.pages.currentIndex() == 4, "الرجوع من إعدادات اللعبة لا يعود لصفحتها"
                w.go(0)
                yield 200
        finally:
            app_mod.find_launch = _ofl
            app_mod.lib_remove(_ug)
        ok("✔ خصائص التشغيل: اختيار الرسوميات وحد الإطارات يُحفظ، والرجوع للتلقائي يمسحه")
        # ستيم دك (وضع الألعاب): ترجمة الشاشة المفعّلة للعبة تبدأ بعد تشغيلها دون مطابقة نوافذ (لا تظهر هناك)
        _ss, _gs = [], app_mod.gamescope_session
        _st = w.screen_start
        w.screen_start = lambda p_=None, *a, **k: _ss.append(p_)
        app_mod.gamescope_session = lambda: True
        try:
            w.screen_wait = {"p": _ug, "pid": None, "t0": time.time() - 3, "until": time.time() + 180}
            w._screen_wait_tick()
            assert not _ss and w.screen_wait, "بدأت قبل أن تفتح اللعبة نافذتها"
            w.screen_wait["t0"] = time.time() - 9
            w._screen_wait_tick()
            assert _ss == [_ug], _ss
            assert w.screen_wait is None
        finally:
            w.screen_start = _st
            app_mod.gamescope_session = _gs
            w.screen_wait = None
            w.screen_wait_t.stop()
        ok("✔ Steam Deck: ترجمة الشاشة المفعّلة تبدأ مع اللعبة بلا اختصار")
        # الإعدادات تفتح على «عام» حتى لو كان آخر قسم زرته غيره
        w.show_settings("support")
        yield 300
        assert w.rep_ui["desc"].isVisible(), "show_settings لم يفتح قسم «الإبلاغ عن مشكلة»"
        w.go(0)
        yield 200
        w.go(3)
        yield 300
        assert not w.rep_ui["desc"].isVisible(), "الإعدادات فتحت على آخر قسم بدل «عام»"
        w.go(0)
        yield 200
        ok("✔ الإشعارات محدودة ومجمّعة، والإعدادات تفتح على «عام»")
        # المكتبة: التبويبات بأعدادها، واختيار الحالة، وقائمة الترتيب
        assert [(b_.text(), b_.n) for b_ in w.source_tabs.values()][0] == ("الكل", "4"), list(w.source_tabs)
        w.source_tabs["itch.io"].click()
        yield 400
        assert list(w.lib_cards) == [renpy], "تبويب itch.io يعرض غيره: %s" % list(w.lib_cards)
        w.source_tabs["all"].click()
        yield 400
        w.lib_seg.btns["wait"].click()
        yield 400
        names_ = {t_.it["name"] for t_ in w.lib_cards.values()}
        assert w.lib_filter == "wait" and "Half Done" in names_ and "Moved Away Game" not in names_, names_
        w.lib_seg.btns["all"].click()
        yield 400
        assert len(w.lib_cards) == 4
        _sb, _sec = w.lib_scroll.verticalScrollBar(), w.sections[0]
        m_ = w.build_lib_menu()
        assert [a_.text() for a_ in m_.actions() if a_.isChecked()] == ["الاسم (أ - ي)"], [a_.text() for a_ in m_.actions()]
        assert (w.lib_sort, w.shelf_sort()) == (1, 0), "صف الشاشة الكبيرة: الأحدث أولاً لمن لم يختر"
        next(a_ for a_ in m_.actions() if a_.text() == "تجميع حسب المحرك").trigger()
        yield 400
        assert len(w.sections) >= 2 and w.lib_sort == 3, "التجميع حسب المحرك لم يعمل"
        w.lib_set_sort(0)
        assert w.shelf_sort() == 0
        w.lib_set_sort(1)
        assert w.shelf_sort() == 1
        w.lib_set_sort(0)
        yield 400
        assert len(w.sections) == 1 and w.sections[0] is _sec, "القسم بُني من جديد بدل أن تتبدل ألعابه"
        g_ = w.grids[0]
        a_ = g_.dele.art_rect(g_.visualRect(g_.model().index(0, 0)))
        assert abs(a_.height() - a_.width() * 1.5) <= 1, "الغلاف ليس 2:3: %s" % a_.size()
        # التحديد يبقى على لعبته حين يتغير الترتيب، والغلاف يُقرأ في الخلفية ثم يُحفظ
        g_.setCurrentRow(g_.rows[renpy])
        w.lib_set_sort(1)
        yield 300
        assert g_ is w.grids[0] and g_.card(g_.currentIndex()).key == renpy, "ضاع التحديد مع تغيير الترتيب"
        w.lib_set_sort(0)
        yield from until(lambda: w.covers.pms and not w.covers.pending)
        assert w.covers.pms and not w.covers.pending and w.covers.size <= w.covers.BUDGET, "الأغلفة لم تصل من الخلفية"
        # مقاس جديد والسابق معروض: يُقرأ مرة ولو تأخر الخيط (كان يُطلب بلا نهاية)
        _cs, _jobs = w.covers, []
        _slot, _put = (renpy, 91, 137, 1.0, False), _cs.disk.put
        _cs.disk.put = lambda _k, fn_: _jobs.append(fn_)
        _cs.get(w.lib_cards[renpy], *_slot[1:])
        _cs.disk.put = _put
        for fn_ in _jobs:
            fn_()
        yield 100
        assert len(_jobs) == 1 and _slot in _cs.pms, "المقاس الجديد لم يُقرأ"
        # الفأرة: ضغطة تفتح الصفحة، والزر الأيمن القائمة، وعلامة التشغيل تشغّل بعد أن تظهر بوضوح
        from PySide6.QtTest import QTest
        _calls, _saved = [], (w.open_game, w.play, w.build_game_menu)
        w.open_game, w.play = (lambda p_: _calls.append(("open", p_))), (lambda p_: _calls.append(("play", p_)))
        w.build_game_menu = lambda p_, it_: _calls.append(("menu", p_))
        try:
            a_ = g_.dele.art_rect(g_.visualRect(g_.model().index(g_.rows[renpy], 0)))
            QTest.mouseMove(g_.viewport(), a_.center())
            QTest.mouseClick(g_.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=a_.center())  # ضغطة عابرة: الصفحة
            yield 60
            g_.hover_t = time.time() - 1
            QTest.mouseClick(g_.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=a_.center())
            yield 60
            QTest.mouseClick(g_.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=a_.topLeft() + QtCore.QPoint(8, 8))
            yield 60
            g_.menu(a_.center())
            g_.setFocus()
            QTest.keyClick(g_, QtCore.Qt.Key.Key_Return)
            yield 60
            assert _calls == [("open", renpy), ("play", renpy), ("open", renpy), ("menu", renpy), ("open", renpy)], _calls
        finally:
            w.open_game, w.play, w.build_game_menu = _saved
            QTest.mouseMove(w, QtCore.QPoint(1, 1))  # لا يبقى المؤشر فوق ما يُفتح بعدها
        ok("✔ المكتبة: تبويبات المصدر، واختيار الحالة، والترتيب، وأغلفة 2:3")
        # أشكال العرض: من الزر الذي في الصفحة، بلا إعادة ملء، وتُحفظ، وتبقى اللعبة التي أمامك مكانها
        app_mod.lib_set(renpy, last_played=time.time())  # والصف ظاهر فوقها، وطوله يتغير مع الشكل
        w.refresh_library()
        yield from until(w.lib_recent.isVisible)
        assert w.lib_recent.isVisible(), "صف «آخر ما لعبت» لم يظهر"
        # الرسم من الذاكرة: لا يسأل القرص في أي شكل، لأي نوع من البطاقات
        _base = type(w.lib_cards[renpy]).__mro__[1]
        _kinds = {c_.__name__: c_ for c_ in _base.__subclasses__() + [y_ for x_ in _base.__subclasses__() for y_ in x_.__subclasses__()]}
        _own = [_kinds["OwnedCard"](w, {"key": "gog:%d" % i_, "id": i_, "store": "gog", "title": "Owned %d" % i_}) for i_ in range(6)]
        _dls = [_kinds["DlCard"](w, {"key": "itch:%d" % i_, "id": i_, "store": "itch", "title": "Dl %d" % i_, "status": st_, "got": 3, "size": 9})
                for i_, st_ in enumerate(("paused", "queued", "error"))]
        w.lib_sections_fill([("", _dls + [w.lib_cards[renpy], w.lib_cards[rpgm]] + _own)])
        yield 100
        for k_ in list(app_mod.LIB_VIEWS) + ["cover"]:
            w.lib_view_set(k_)
            yield from until(lambda: not w.covers.pending)
            w.grids[0].setCurrentRow(3)
            with DiskWatch() as _dw:
                w.lib_scroll.widget().grab()
            assert not _dw.hits, "الرسم يسأل القرص في %s (%d مرة):\n%s" % (k_, len(_dw.hits), "\n".join(sorted(set(_dw.hits))))
        ok("✔ المكتبة: رسم البطاقات لا يسأل القرص في أي شكل")
        _LV, _many = app_mod.LIB_VIEWS, [type(w.lib_cards[renpy])(w, {"path": "/x/%03d" % i_, "name": "Game %03d" % i_})
                                         for i_ in range(150)]
        w.lib_sections_fill([("", _many)])
        yield 200
        g_ = w.grids[0]
        _cols = {}
        w.lib_view_btn.click()
        yield 100
        _pn = w._glass
        assert _pn.isVisible() and _pn.opts["cover"].isChecked() and _pn.size_.value() == 1, "لوحة شكل العرض"
        for k_ in _LV:
            _pn.opts[k_].click()
            yield 120
            a_ = g_.dele.art_rect(g_.visualRect(g_.model().index(0, 0)))
            _got = g_.view, _pn.isVisible(), app_mod.load_cfg().get("lib_view", "cover")
            assert _got == (k_, True, k_), (k_, _got)
            if k_ == "list":
                assert g_.gridSize().height() == _LV[k_]["sizes"][1] and a_.height() < g_.gridSize().height() < 60, a_
            else:
                assert abs(a_.height() - a_.width() * _LV[k_]["ratio"]) <= 1 and a_.width() >= _LV[k_]["sizes"][1], (k_, a_)
            assert _LV[k_]["name"] in w.lib_view_btn.accessibleName()
            _w = []
            for n_ in range(4):
                _pn.size_.setValue(n_)
                yield 40
                _w.append(g_.gridSize().height())
            assert _w == sorted(_w) and len(set(_w)) >= 3, "الحجم لا يكبر: %s %s" % (k_, _w)  # نافذة ضيقة: قد يتساوى أكبر حجمين
            _pn.size_.setValue(1)
            _cols[k_] = g_.gridSize().width()
            yield from until(lambda: not w.covers.pending)
            shot(w, "library_%s" % k_)
        assert _cols["mini"] < _cols["cover"] < _cols["wide"], _cols
        _pn.size_.setValue(3)
        w.lib_view_set("cover")  # لكل شكل حجمه
        assert w.lib_view_now() == ("cover", 1) and _pn.opts["cover"].isChecked() and _pn.size_.value() == 1
        w.lib_view_set("mini")
        assert w.lib_view_now() == ("mini", 3)
        w.lib_view_set(size=1)
        w.lib_view_btn.click()
        yield 100
        assert w._glass is None, "ضغطة ثانية لم تغلق اللوحة"
        w.lib_view_set("cover")
        yield 60
        _sb.setValue(_sb.maximum() // 2)
        yield 60
        _at = w.lib_spot()
        for k_ in ("wide", "list", "mini", "cover"):
            w.lib_view_set(k_)
            c_ = w.lib_cards[_at[0]]
            y_ = g_.viewport().mapTo(w.lib_scroll.viewport(), g_.visualRect(g_.model().index(g_.rows[c_.key], 0)).topLeft()).y()
            assert abs(y_ - _at[1]) <= 1 or _sb.value() in (0, _sb.maximum()), "ضاع المكان في %s: %s بدل %s" % (k_, y_, _at)
            yield 60
        assert w.lib_spot() == _at, (w.lib_spot(), _at)
        _sb.setValue(0)
        w.refresh_library()
        yield 300
        ok("✔ أشكال العرض: التبديل من الصفحة، والحجم لكل شكل، والحفظ، والبقاء في المكان نفسه")
        # صف «آخر ما لعبت»: الأحدث أولاً، والأولى بزرّيها، ويتحرك أفقياً، ويختفي مع التصفية ومن ⋮ ويعود من الإعدادات
        _rw, _rg, _now = w.lib_recent, w.lib_recent.grid, time.time()
        app_mod.lib_set(renpy, last_played=_now)
        w.refresh_library()
        yield from until(lambda: _rg.cards and _rg.cards[0].path == renpy)
        assert _rw.isVisible() and _rg.cards[0].path == renpy and len({c_.path for c_ in _rg.cards}) == len(_rg.cards)
        assert app_mod.lib_recent_text(*_rg.why[renpy]) == "لعبتها اليوم" and _rg.cards[0].grid is _rg and w.lib_cards[renpy].grid is g_
        _cell = _rg.visualRect(_rg.model().index(0, 0))
        _bs = _rg.dele.hero_btns(_rg.cards[0], _cell)[0]
        assert [b_[1] for b_ in _bs] == ["العب", "عرّبها"] and _cell.width() > 2 * _rg.cell(1).width(), _bs
        _sj = w.start_job
        w.open_game, w.play = (lambda p_: _calls.append(("open", p_))), (lambda p_: _calls.append(("play", p_)))
        w.start_job = lambda p_, *a__: _calls.append(("job", p_))
        _calls.clear()
        try:
            for at_ in (_bs[0][0].center(), _bs[1][0].center(), _cell.center() - QtCore.QPoint(0, 60)):
                QTest.mouseClick(_rg.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=at_)
                yield 60
            _rg.setCurrentRow(0)
            QTest.keyClick(_rg, QtCore.Qt.Key.Key_Space)
            from PySide6.QtGui import QKeyEvent as _KE
            _rg.keyPressEvent(_KE(QtCore.QEvent.Type.KeyPress, QtCore.Qt.Key.Key_Space,
                                  QtCore.Qt.KeyboardModifier.NoModifier, " ", True))  # تكرار تلقائي: لا أمر ثانٍ
            yield 60
            assert _calls == [("play", renpy), ("job", renpy), ("open", renpy), ("play", renpy)], _calls
        finally:
            w.open_game, w.play, w.start_job = _saved[0], _saved[1], _sj
            QTest.mouseMove(w, QtCore.QPoint(1, 1))
        _rw.fill([(c_, "play", _now - i_ * 9e4) for i_, c_ in enumerate(_many[:15])])
        yield 100
        _hb = _rg.horizontalScrollBar()
        assert _hb.maximum() > 0 and _hb.value() == 0 and not _rw.prev.isEnabled() and _rw.next.isEnabled(), _hb.maximum()
        assert _rg.visualRect(_rg.model().index(1, 0)).right() < _rg.visualRect(_rg.model().index(0, 0)).left() + 2, "ليس من اليمين"
        shot(w, "library_recent")
        _rw.next.click()
        yield 500
        assert _hb.value() > 0 and _rw.prev.isEnabled()
        _rg.setCurrentRow(14)
        _rg.scrollTo(_rg.currentIndex())
        yield 500
        assert _rg.viewport().rect().contains(_rg.visualRect(_rg.currentIndex()).center()) and not _rw.next.isEnabled()
        _tall = _rg.height()
        w.lib_view_set("list")
        assert _rg.height() < _tall and _rg.small, "الصف لم يصغر في القائمة"
        w.lib_view_set("cover")
        w.lib_filter_set("wait")
        yield 200
        assert not _rw.isVisible(), "الصف ظهر مع التصفية"
        w.lib_filter_set("all")
        w.lib_recent_show(False)
        yield 200
        assert not _rw.isVisible() and app_mod.load_cfg().get("lib_recent") is False and not w.lib_recent_sw.isChecked()
        w.lib_recent_sw.setChecked(True)
        yield 200
        assert _rw.isVisible() and _rg.cards[0].path == renpy, "الصف لم يعد من الإعدادات"
        g_.setCurrentRow(-1)
        app_mod.lib_set(renpy, last_played=None)
        ok("✔ صف «آخر ما لعبت»: ترتيبه، وأزرار أول لعبة، والحركة أفقياً، والإخفاء والعودة")
        # القائمة: عنوان العمود يرتّب ثم يعكس، وزر السطر يشغّل، و⋮ القائمة، والسطر يفتح الصفحة
        w.lib_view_set("list")
        yield 60
        _hd, g_ = w.lib_head, w.grids[0]
        assert _hd.isVisible() == (_hd.parentWidget().width() >= 780) and "side" in g_.cols(900, 56) and "side" not in g_.cols(700, 56)
        _nm = lambda: [c_.name for c_ in w.grids[0].cards]  # noqa: E731
        _hd.btns["name"][0].click()
        yield from until(lambda: _nm() == sorted(_nm(), key=str.lower) and w.lib_sort == 1)
        assert _nm() == sorted(_nm(), key=str.lower) and not w.lib_rev and "▾" in _hd.btns["name"][0].text(), _nm()
        _hd.btns["name"][0].click()
        yield from until(lambda: w.lib_rev and _nm() == sorted(_nm(), key=str.lower, reverse=True))
        assert _nm() == sorted(_nm(), key=str.lower, reverse=True) and app_mod.load_cfg().get("lib_rev") is True, _nm()
        _hd.btns["state"][0].click()
        yield 200
        _rt = [c_.state()[2] or 0 for c_ in g_.cards]
        assert _rt == sorted(_rt, reverse=True) and not w.lib_rev, _rt
        w.open_game, w.play = (lambda p_: _calls.append(("open", p_))), (lambda p_: _calls.append(("play", p_)))
        w.build_game_menu = lambda p_, it_: _calls.append(("menu", p_))
        _calls.clear()
        try:
            _cell = g_.visualRect(g_.model().index(g_.rows[renpy], 0))
            assert w.lib_cards[renpy].row_button() == ("العب", "play"), w.lib_cards[renpy].row_button()
            for r_ in (g_.dele.col(_cell, "btn"), g_.dele.col(_cell, "more"), g_.dele.col(_cell, "name")):
                QTest.mouseClick(g_.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=r_.center())
                yield 60
            assert _calls == [("play", renpy), ("menu", renpy), ("open", renpy)], _calls
        finally:
            w.open_game, w.play, w.build_game_menu = _saved
            QTest.mouseMove(w, QtCore.QPoint(1, 1))
        shot(w, "library_table")
        w.lib_view_set("cover")
        w.lib_set_sort(0)
        yield 300
        assert _hd.isHidden() and not w.lib_rev
        ok("✔ القائمة: ترتيب من عناوين الأعمدة وعكسه، وزر السطر، و⋮")
        # الحالات الفارغة: بحث بلا نتائج ← «اعرض كل الألعاب»
        w.lib_search.setText("zzzz-لا-توجد")
        yield 700
        es = [x for x in w.findChildren(QtWidgets.QFrame) if x.objectName() == "emptyState" and x.isVisible()]
        assert es and hasattr(es[0], "btn"), "حالة «لا توجد ألعاب بهذا البحث» لم تظهر"
        es[0].btn.click()
        yield 700
        assert not w.lib_search.text() and len([p for p in w.lib_cards if p]) >= 4, "زر «اعرض كل الألعاب» لم يعمل"
        w.go(2)
        yield 200
        assert w.gloss_empty.isVisible() == (w.gloss.rowCount() == 0), "حالة المسرد الفارغ"
        w.go(1)
        yield 200
        assert w.empty_ed.isVisible() or w.ed_split.isVisible(), "صفحة المراجعة فارغة بلا رسالة"
        pr_ = app_mod.Project()  # المراجعة: التبويبات بأعدادها، والتعديل، والمسرد بجانبها
        pr_.memory = {"Sky Armor": "درع السماء", "Hi {name}": "مرحباً", "Go now": "اذهب الآن"}
        pr_.sources = lambda: list(pr_.memory) + ["Untranslated line"]
        w.add_gloss_row("Sky Armor", "درع السماء")
        w.save_gloss()
        w.load_into_editor({"root": rpgm, "engine": "custom"}, pr_)
        yield 300
        assert [w.ed_tabs[k_].n for k_ in ("all", "look", "edited", "none")] == ["4", "1", "0", "1"], \
            [w.ed_tabs[k_].n for k_ in ("all", "look", "edited", "none")]
        assert w.model.badge("Sky Armor")[0] == "في المسرد" and w.model.badge("Go now")[0] == ""
        assert not w.save_btn.isVisible()
        w.ed_tabs["look"].click()
        yield 100
        assert w.fmodel.rowCount() == 1 and "{name}" in w.d_src.toPlainText(), w.d_src.toPlainText()
        w.d_tr.setPlainText("مرحباً {name}")
        w.detail_save()
        yield 100
        assert w.ed_tabs["look"].n == "0" and w.ed_tabs["edited"].n == "1" and w.save_btn.isVisible()
        assert w.empty_find.isVisible() and not w.table.isVisible(), "تبويب فارغ بلا رسالة"
        w.ed_filter("all")
        yield 200
        shot(w, "review")
        app_mod.refused_mark(rpgm, add=["Go now"])  # رفضها النموذج: تظهر في «تحتاج نظرة» حتى يراجعها اللاعب
        w.dirty = False
        w.load_into_editor({"root": rpgm, "engine": "custom"}, pr_)
        yield 200
        assert w.model.badge("Go now")[0] == "رفضها النموذج" and w.ed_tabs["look"].n == "1"
        w.ed_tabs["look"].click()
        yield 100
        shot(w, "review_refused")
        w.detail_save()
        yield 100
        assert w.ed_tabs["look"].n == "0" and not app_mod.refused_load(rpgm)
        pr_.memory["That bastard ran."] = "هرب ذلك الرجل."  # خفّفها Google ولم تُصحَّح وحدها
        app_mod._softened_save(rpgm, {"That bastard ran.": "هرب ذلك الرجل."}, {})
        w.dirty = False
        w.load_into_editor({"root": rpgm, "engine": "custom"}, pr_)
        yield 200
        assert w.model.badge("That bastard ran.")[0] == "أخف من الأصل" and w.ed_tabs["look"].n == "1"
        w.ed_tabs["look"].click()
        yield 100
        shot(w, "review_softened")
        w.detail_save()
        yield 100
        assert w.ed_tabs["look"].n == "0" and not app_mod.softened_load(rpgm, pr_.memory)
        w.ed_filter("all")
        w.dirty = False
        w.gloss.setRowCount(0)
        w.save_gloss()
        w.gloss_empty_sync()
        w.go(2)
        yield 200
        shot(w, "glossary")
        w.go(0)
        yield 200
        ok("✔ الحالات الفارغة: المكتبة والمسرد والمراجعة")

        for label, root, check in (("Ren'Py", renpy, "zz_arabizer.rpy"), ("RPG Maker", rpgm, None)):
            state["step"] = "arabize " + label
            w.start_job(root)
            t_end = time.time() + 240
            while os.path.abspath(root) not in results and "failed" not in results:
                if time.time() > t_end:
                    raise AssertionError("تعريب %s لم ينتهِ خلال 4 دقائق" % label)
                yield 200
            assert "failed" not in results, "فشل تعريب %s: %s" % (label, results.get("failed"))
            r = results[os.path.abspath(root)]
            assert r.get("ok"), "تعريب %s لم ينجح: %s — %s" % (label, r.get("title"), r.get("message"))
            assert r.get("total", 0) > 3 and r.get("done") == r.get("total"), \
                "تعريب %s ناقص: %s/%s" % (label, r.get("done"), r.get("total"))
            mem = r["proj"].memory
            assert mem and all(H.has_arabic(v) or app_mod.known_ui(k) == v for k, v in mem.items()), \
                "ترجمات %s ليست عربية" % label  # HP وMP تبقى لاتينية عمداً
            if check:
                assert os.path.isfile(os.path.join(root, "game", check)), "ملف التعريب لم يُضف لـ %s" % label
            t_end = time.time() + 20
            while w.busy:
                assert time.time() < t_end, "الواجهة بقيت مشغولة بعد انتهاء التعريب"
                yield 100
            yield 1600  # إشعار النجاح + إعادة بناء المكتبة
            e = app_mod.lib_get(root) or {}
            assert e.get("done") == r["total"], "المكتبة لم تُحدَّث بعد تعريب %s: %s" % (label, e)
            if root == rpgm:  # عُرض التعريب المشترك («تبي تنزّله؟» ← نعم) وطُبّق قبل الترجمة الآلية
                assert any(k == "question" and "تعريب جاهز" in txt for k, txt in boxes), "لم يُعرض التعريب المشترك"
                assert mem.get(shared_src) == shared_tr, "التعريب المشترك لم يُطبّق: %r" % mem.get(shared_src)
                assert (e.get("shared_pack") or {}).get("id") == 42, "لم يُسجَّل التعريب المشترك المطبّق"
                ok("✔ المكتبة المشتركة: عُرض التعريب الجاهز ونُزّل وطُبّق")
            ok("✔ عُرّبت %s من الواجهة: %d نص" % (label, r["total"]))

        state["step"] = "game page"
        w.open_game(renpy)
        yield 800
        assert w.pages.currentIndex() == 4, "صفحة اللعبة لم تُفتح"

        state["step"] = "ambient game page"  # «إضاءة الغلاف» اختيارية: الصفحة بلون واحد حتى تُفعَّل
        from PySide6 import QtGui as _G
        assert type(w.game_body).__name__ == "AmbientBody", "خلفية صفحة اللعبة ليست AmbientBody"
        red = _G.QImage(64, 36, _G.QImage.Format.Format_RGB32)
        red.fill(_G.QColor(200, 30, 30))
        # الصفحة قد تُبنى من جديد بعد ثوانٍ (وصل غلاف أو معلومات اللعبة): نعيد المحاولة على الصفحة الجديدة
        # (وقد يغيّر المعرض صورته وحده بعد ذلك، فنكتفي بأن الخلفية وصلت للأحمر خلال الانتقال)
        seen = []
        for attempt in range(4):
            body_, stage_ = w.game_body, w.game_stage
            stage_.art.pm = _G.QPixmap.fromImage(red)  # المشهد المعروض نفسه أحمر
            stage_.push_tone()  # مشهد جديد (صورة أو إطار فيديو): الخلفية تتلوّن به بنعومة
            for _ in range(16):
                yield 100
                try:
                    c_ = w.game_body.color
                except RuntimeError:
                    break
                if c_ is not None:
                    seen.append(c_.name())
                    if c_.red() > c_.blue() + 60 and c_.red() > c_.green() + 60:
                        break
            else:
                if w.game_body is body_:
                    break
                continue
            break
        assert seen and any(int(x[1:3], 16) > int(x[5:7], 16) + 60 and int(x[1:3], 16) > int(x[3:5], 16) + 60
                            for x in seen), "الخلفية لم تتبع لون المشهد: %s" % seen[-5:]
        ok("✔ صفحة اللعبة: الخلفية تتلوّن بلون المشهد المعروض")
        # وصول غلاف أو معلومات يبني الصفحة من جديد، فيُحذف المعرض القديم أثناء الفحص (فشل لينكس، الطلب 366): ننتظر حتى تثبت
        st_, still = w.game_stage, 0
        for _ in range(100):
            yield 100
            still = still + 1 if w.game_stage is st_ else 0
            st_ = w.game_stage
            if still >= 15:
                break
        assert still >= 15, "صفحة اللعبة تُبنى من جديد بلا توقف"
        # المعرض: صورة 16:9 وتحتها المصغّرات (لا تغطيها)، وفي يسارها النصان، وعمود الاسم والتشغيل يميناً
        ag_ = st_.art.geometry()
        # الشكل المدمج (الافتراضي): «العب» في الشريط فوق المعرض، والصورة 16:9
        assert w._gl_built == "bar" and abs(ag_.height() - ag_.width() * 9 / 16) <= 2, "صورة المعرض ليست 16:9: %s" % ag_
        assert w.game_play.mapTo(w, QtCore.QPoint(0, 0)).y() < st_.mapTo(w, QtCore.QPoint(0, 0)).y(), "«العب» ليس في الشريط فوق المعرض"
        # المصغّرات داخل الصورة، مخفية حتى يقف المؤشر عليها
        assert st_.height() == ag_.height() and not st_.strip.isVisible(), "المصغّرات ظاهرة بلا مؤشر أو خارج الصورة"
        QtWidgets.QApplication.sendEvent(st_, QtCore.QEvent(QtCore.QEvent.Type.Enter))
        yield 100
        assert st_.strip.isVisible() and st_.strip.geometry().bottom() < ag_.bottom() and st_.strip.geometry().top() > ag_.center().y(), \
            "المصغّرات لم تظهر داخل أسفل الصورة عند الوقوف عليها"
        shot(w, "game_page_thumbs_hover")
        QtWidgets.QApplication.sendEvent(st_, QtCore.QEvent(QtCore.QEvent.Type.Leave))
        yield 100
        assert not st_.strip.isVisible(), "المصغّرات بقيت بعد خروج المؤشر"
        assert w.game_play.height() == 54, w.game_play.height()
        if len(st_.items) > 1:
            # السهمان رسم (لا حرفان تقلبهما الواجهة العربية): الأيسر ‹ التالي والأيمن › السابق
            lb_, rb_ = sorted(st_.nav_btns, key=lambda b_: b_.geometry().center().x())
            assert (lb_.property("side"), rb_.property("side")) == ("l", "r"), \
                (lb_.property("side"), rb_.property("side"))
            assert not lb_.icon().isNull() and not rb_.icon().isNull(), "السهمان بلا رسم"
            img_ = lb_.icon().pixmap(18, 18).toImage()
            xs_ = [x for x in range(18) for y in (8, 9) if img_.pixelColor(x, y).alpha() > 100]
            ys_ = [x for x in range(18) for y in (2, 3, 14, 15) if img_.pixelColor(x, y).alpha() > 100]
            assert xs_ and ys_ and min(xs_) < min(ys_), "السهم الأيسر لا يشير لليسار"
            c0 = st_.cur
            lb_.click()
            yield 100
            assert st_.cur == (c0 + 1) % len(st_.items), "السهم الأيسر لا ينتقل للصورة التالية"
            if c0 + 1 < len(st_.items):
                assert st_.thumbs[st_.cur].geometry().x() < st_.thumbs[c0].geometry().x(), "الاختيار تحرك عكس جهة السهم"
            rb_.click()
            yield 100
            assert st_.cur == c0, "السهم الأيمن لا يرجع للصورة السابقة"
            # الصفحة قد تُبنى من جديد أثناء الانتظار (تحميل الصور في الخلفية): عنوان العدّاد القديم يُحذف من Qt
            # («Internal C++ object already deleted» على ويندوز والماك)، فنقرأ المعرض الحالي بعد الانتظار
            st2_ = w.game_stage
            assert st2_.counter.text() == "%d / %d" % (st2_.cur + 1, len(st2_.items)), st2_.counter.text()
            ok("✔ سهما المعرض: الأيسر ‹ التالي والأيمن › السابق")
        shot(w, "game_page")
        # «إعدادات اللعبة» صفحة وحدها بأقسامها، تُفتح من زر تحت «العب» وترجع لصفحة اللعبة
        gsb_ = next(b_ for b_ in w.game_body.findChildren(QtWidgets.QPushButton) if b_.accessibleName() == "gameSettingsBtn")
        assert gsb_.isVisible(), "زر «إعدادات اللعبة» غير ظاهر في صفحة اللعبة"
        gsb_.click()
        yield 400
        assert w.pages.currentIndex() == app_mod.PAGE_GAME_SETTINGS and w.navs[0].isChecked(), w.pages.currentIndex()
        assert [k_ for k_, _t in app_mod.GAME_SET_SECTIONS if k_ in w.gs_btns][:2] == ["ar", "run"] and "adv" in w.gs_btns, list(w.gs_btns)
        for k_ in w.gs_btns:
            w.gs_btns[k_]()
            yield 250
            assert w.gs_key == k_
            shot(w, "game_settings_" + k_)
        w.gs_back.click()
        yield 300
        assert w.pages.currentIndex() == 4 and w.game_body.isVisible(), "الرجوع من إعدادات اللعبة"
        # أداء الفيديو: إطار 1080p ← العرض، مع إعادة رسم الصفحة (كما يحدث أثناء انتقال لون الخلفية)
        from PySide6 import QtGui
        from PySide6.QtCore import Qt
        big_ = QtGui.QImage(1920, 1080, QtGui.QImage.Format.Format_RGB32)
        big_.fill(QtGui.QColor(190, 60, 40))

        class _Frame:  # مثل QVideoFrame: _video_frame لا يستخدم منه إلا toImage (الفحص بلا مكتبة الفيديو)
            def toImage(self):
                return big_.copy()
        vf_ = _Frame()
        if vf_ is not None:
            st_ = w.game_stage  # الصفحة قد بُنيت من جديد أثناء جولة الإعدادات: المعرض القديم محذوف (ويندوز، 5.157.0)
            art_ = st_.art
            st_.playing_video, art_.fast = True, True
            t0_ = time.perf_counter()
            for _ in range(30):
                st_._tone_t = 0  # نحسب لون المشهد مع كل إطار
                st_._video_frame(vf_)
                for _ in range(3):  # 3 رسمات لكل إطار: الإطار نفسه + خطوتا انتقال لون الخلفية
                    art_.repaint()
            new_ = (time.perf_counter() - t0_) * 1000 / 30
            st_.playing_video, art_.fast = False, False
            ok("✔ إطار فيديو 1080p: %.1f ms" % new_)
            assert new_ < 60, "إطار الفيديو بطيء: %.1f ms" % new_
            # جهاز المستخدم (ماك، 2026-12-29): إشارة لكل إطار تراكمت حين تجمّدت الواجهة (22 غ.ب)، والمقطع يعمل أثناء اللعب.
            # الواجهة تأخذ آخر إطار حين تتفرغ، والمقطع يتوقف أثناء اللعب ويكمل بعده
            class _Sink:
                asked, frame = 0, None

                def videoFrame(self):
                    self.asked += 1
                    return self.frame

            class _Player:
                calls = ()

                def play(self):
                    self.calls += ("play",)

                def pause(self):
                    self.calls += ("pause",)

                def stop(self):
                    self.calls += ("stop",)
            keep_, sink_, pl_ = (st_.player, getattr(st_, "sink", None)), _Sink(), _Player()
            seen_, real_vf = [], st_._video_frame
            st_.player, st_.sink, st_._video_frame = pl_, sink_, lambda f: seen_.append(f)
            try:
                sink_.frame = "a"
                st_.playing_video = True
                st_.video_ticking(True)
                yield 120
                time.sleep(0.4)  # الواجهة متجمّدة: لا شيء يتراكم
                n_ = sink_.asked
                app.processEvents()
                assert sink_.asked - n_ <= 2, "الإطارات تراكمت أثناء تجمّد الواجهة: %d" % (sink_.asked - n_)
                assert seen_ == ["a"], "الإطار نفسه رُسم أكثر من مرة: %s" % seen_
                w.launching = {"some-game"}
                yield from until(lambda: pl_.calls == ("pause",))
                assert not st_.video_allowed()
                w.launching = set()
                yield from until(lambda: pl_.calls == ("pause", "play"))
                st_.stop_video()
                assert not st_.vtick.isActive()
            finally:
                w.launching = set()
                st_.stop_video()
                st_._video_frame = real_vf
                st_.player, st_.sink = keep_
            ok("✔ مقطع العرض: لا تتراكم إطاراته، ويتوقف أثناء اللعب")
            st_.select(st_.cur, user=False)
        assert not st_.grab().isNull()  # رسم التوهّج والقناع بلا أخطاء
        # زر التعريب بحالاته + «العب معرّبة» + بطاقة جودة التعريب
        ab = w.gp["abtn"]
        assert ab is not None, "زر التعريب غير موجود"
        assert ab.state == "done" and not ab.isVisible(), "لعبة معرّبة وزر التعريب ظاهر: %s" % ab.state
        assert w.game_play.text().strip() == "العب" and w.game_ar_btn.isChecked(), w.game_play.text()
        assert w.gp["big"].text() == "معرّبة" and w.gp["pct"].text().startswith("8 من 8"), w.gp["pct"].text()
        ab.set_state("running", "جارٍ التعريب 45%", 0.45)
        assert not ab.grab().isNull()
        ab.set_state("running", "استخراج النصوص…", -1)
        yield 120
        ab = w.gp["abtn"]  # قد تُعاد بناء الصفحة خلال الانتظار (ويندوز): الزر القديم حُذف
        assert ab is not None and not ab.grab().isNull()
        # على أجهزة الفحص البطيئة (ويندوز) قد يكون تعريب سابق لم ينتهِ بعد: ننتظره بدل الفشل
        t_end = time.time() + 30
        while True:
            w.gp_job_refresh()
            # الصفحة قد يُعاد بناؤها في الخلفية (فحص الجودة/الصور): الزر القديم يُحذف فنأخذ الجديد
            ab = (w.gp or {}).get("abtn") or ab
            if ab.state == "done" or time.time() > t_end:
                break
            yield 300
        assert ab.state == "done", "الحالة لم ترجع بعد التحديث: %s (busy=%s)" % (ab.state, w.busy)
        t_end = time.time() + 15
        while w.gp["qbox"].count() == 0:
            assert time.time() < t_end, "بطاقة جودة التعريب لم تظهر"
            yield 200
        qtxt = [l_.text() for l_ in w.findChildren(QtWidgets.QLabel) if l_.objectName() in ("qText", "qOk")]
        ok("✔ زر التعريب بحالاته، «العب معرّبة»، وجودة التعريب: %s" % (qtxt[:2],))

        state["step"] = "play without arabization"  # زر «العب بدون تعريب» بجانب «ترجمة الشاشة»: يبدّل ثم يرجع
        w.go(0)
        yield 200
        w.open_game(renpy)
        # حالة اللعبة مكتوبة مع الصفحة نفسها: كانت تُكتب بعدها بلحظة، فتومض فارغة مع كل إعادة رسم (وتعطّل النشر مرة)
        assert w.gp["big"].text(), "حالة اللعبة فارغة لحظة فتح الصفحة"
        # من المكتبة إلى صفحة اللعبة: المحتوى مرتّب بعرض الصفحة الظاهرة فوراً (كان يُرسم لحظةً مقصوصاً ومنزاحاً)
        assert w.game_scroll.widget().width() == w.game_scroll.viewport().width(), \
            (w.game_scroll.widget().width(), w.game_scroll.viewport().width())
        yield 300
        ob_ = w.game_orig_btn
        assert ob_ is not None and ob_.isVisible(), "اختيار «بلغتها الأصلية» غير ظاهر في لعبة معرّبة"
        assert not ob_.isChecked() and w.game_ar_btn.isChecked()
        zz_ = os.path.join(renpy, "game", "zz_arabizer.rpy")
        assert os.path.isfile(zz_)
        ob_.click()
        yield 300
        assert app_mod.orig_mode_on(renpy) and not os.path.isfile(zz_), "الملفات الأصلية لم ترجع"
        assert w.game_orig_btn.isChecked() and not w.game_ar_btn.isChecked(), "الاختيار لا يعرض الحال الفعلي"
        assert "الأصلي" in w.gp["big"].text(), w.gp["big"].text()
        shot(w, "game_page_original")
        w.game_ar_btn.click()
        yield 300
        assert not app_mod.orig_mode_on(renpy) and os.path.isfile(zz_), "التعريب لم يرجع"
        assert w.game_ar_btn.isChecked()
        ok("✔ «العب بدون تعريب»: الأصل يرجع والتعريب يرجع كما كان")

        state["step"] = "ai refine halted"  # نفد الرصيد: سبب وزر «أكمل» في صفحة اللعبة، والباقي في الانتظار
        old_llm_ = app_mod.Translator._llm
        told_, old_toast_ = [], w.toast
        w.toast = lambda *a_, **k_: (told_.append(a_[0]), old_toast_(*a_, **k_))[1]

        def no_money_(self_, masked_):
            raise RuntimeError("HTTP Error 402: Payment Required")
        app_mod.Translator._llm = no_money_
        try:
            assert w.ai_refine_start(renpy, "deepseek")
            t_end = time.time() + 30
            while not (app_mod.lib_get(renpy) or {}).get("refine_halt") or w.refine_root:
                assert time.time() < t_end, "التحسين لم يتوقف عند نفاد الرصيد"
                yield 200
        finally:
            app_mod.Translator._llm = old_llm_
        assert app_mod.drafts_load(renpy) and not (app_mod.lib_get(renpy) or {}).get("refined_with")
        assert not told_, "إشعار منبثق عند توقف التحسين: %s" % told_
        assert [x_ for x_ in w.ops_done if x_[0] == renpy and "نفد رصيد DeepSeek" in x_[2]], w.ops_done
        w.resume_refines()
        assert not w.refine_root, "أعاد المحاولة وحده فوراً بلا رصيد"

        def more_btn_():
            out_ = []
            for b_ in w.findChildren(QtWidgets.QPushButton):
                try:
                    if b_.text().strip() == "أكمل" and b_.isVisible():
                        out_.append(b_)
                except RuntimeError:
                    pass
            return out_
        t_end = time.time() + 15
        while not more_btn_():
            assert time.time() < t_end, "زر «أكمل» لم يظهر بعد توقف التحسين"
            yield 200
        shot(w, "refine_halted")
        more_btn_()[0].click()
        t_end = time.time() + 30
        while app_mod.drafts_load(renpy) or w.refine_root:
            assert time.time() < t_end, "«أكمل» لم يكمل التحسين"
            yield 200
        assert (app_mod.lib_get(renpy) or {}).get("refined_with") == "deepseek"
        assert not (app_mod.lib_get(renpy) or {}).get("refine_halt")
        ok("✔ نفاد رصيد الذكاء الاصطناعي: السبب في صفحة اللعبة، و«أكمل» يكمل من حيث توقف")

        state["step"] = "ai refine switch"  # نفد رصيد خدمة وعند اللاعب أخرى: يكمل بها وحده بلا إشعار
        f_ = w._next_refine.__func__
        live_ = dict(zip(f_.__code__.co_freevars, f_.__closure__))["cfg"].cell_contents
        keys0_ = dict(live_.get("keys") or {})
        live_["keys"] = {"deepseek": "a", "gemini": "b"}
        del told_[:]
        app_mod.lib_set(renpy, refined_with=None)

        def one_broke_(self_, masked_):
            if self_.provider == "deepseek":
                raise RuntimeError("HTTP Error 402: Payment Required")
            return old_llm_(self_, masked_)
        app_mod.Translator._llm = one_broke_
        try:
            assert w.ai_refine_start(renpy, "deepseek")
            t_end = time.time() + 30
            while app_mod.drafts_load(renpy) or w.refine_root:
                assert time.time() < t_end, "التحسين لم يكمل بالخدمة الأخرى"
                yield 200
        finally:
            app_mod.Translator._llm = old_llm_
            live_["keys"] = keys0_
            del w.toast
        assert (app_mod.lib_get(renpy) or {}).get("refined_with") == "gemini"
        assert not [x_ for x_ in told_ if "اكتمل" not in x_], "إشعار منبثق عند الانتقال: %s" % told_
        assert w.refine_down.get("deepseek"), "لم يتذكر الخدمة المتعطلة"
        w.refine_down.clear()
        shot(w, "refine_switched")
        ok("✔ نفد رصيد خدمة: يكمل التحسين بخدمة اللاعب الأخرى بلا إشعار")

        state["step"] = "ai refine hint"  # تعريب Google: اقتراح «حسّن الترجمة» في بطاقة الجودة + ✕ يخفيه
        assert app_mod.machine_translated(dict(done=5, tr_provider="google"), {"provider": "google"})
        assert not app_mod.machine_translated(dict(done=5, tr_provider="google", refined_with="deepseek"), {})
        app_mod.lib_set(renpy, tr_provider="google", refined_with=None, refine_hint_off=None)
        app_mod.drafts_save(renpy, set())
        w.quality_start(renpy, app_mod.lib_get(renpy) or {})
        t_end = time.time() + 15
        while not [f_ for f_ in w.findChildren(QtWidgets.QFrame) if f_.property("aiHint") and f_.isVisible()]:
            assert time.time() < t_end, "اقتراح تحسين الترجمة بالذكاء الاصطناعي لم يظهر"
            yield 200
        hint_ = [f_ for f_ in w.findChildren(QtWidgets.QFrame) if f_.property("aiHint") and f_.isVisible()][0]
        assert any("حسّن الترجمة" in b_.text() for b_ in hint_.findChildren(QtWidgets.QPushButton))
        # «عبر محادثة مجانية»: تُنسخ الدفعة، ورد المحادثة المنسوخ يصل اللعبة وحده ثم تُنسخ التي بعدها
        state["step"] = "chat refine"
        clip_, seen_, live_["chat_batch"] = QtWidgets.QApplication.clipboard(), [], 20

        def chat_dlg_(d_):
            d_.show()
            t_ = clip_.text()
            QtWidgets.QApplication.processEvents()
            shot(d_, "chat_refine")
            assert "Never soften" in t_, "الدفعة لم تُنسخ: " + t_[:80]
            ask_ = json.loads(t_[t_.rindex("\n{") + 1:])
            st_ = d_.findChild(QtWidgets.QLabel, "chatState")
            [b_ for b_ in d_.findChildren(QtWidgets.QPushButton) if b_.text() == "ألصق الرد"][0].click()
            assert st_.text().startswith("✘"), st_.text()  # ما زالت الدفعة نفسها في الحافظة
            clip_.setText("```json\n" + json.dumps({k_: "سطر محسّن بالمحادثة" for k_ in ask_}, ensure_ascii=False) + "\n```")
            QtWidgets.QApplication.processEvents()
            shot(d_, "chat_refine_done")
            seen_.extend([len(ask_), st_.text()])
            return 1
        ex0_ = QtWidgets.QDialog.exec
        QtWidgets.QDialog.exec = chat_dlg_
        try:
            [b_ for b_ in hint_.findChildren(QtWidgets.QPushButton) if "محادثة" in b_.text()][0].click()
        finally:
            QtWidgets.QDialog.exec = ex0_
            live_.pop("chat_batch")
        assert seen_ and "وصل الرد" in seen_[1], seen_
        _, pj_ = app_mod.load_project(renpy, app_mod.Callbacks(log=lambda m: None, status=lambda m: None))
        n_ = [v_ for v_ in pj_.memory.values() if v_ == "سطر محسّن بالمحادثة"]
        assert n_, "رد المحادثة لم يصل اللعبة"
        assert renpy not in w.refine_paused and w.chat_root is None, "بقي تحسين اللعبة موقوفاً بعد إغلاق النافذة"
        ok("✔ حسّن عبر المحادثة: نسخ الدفعة، وأخذ الرد من الحافظة، والحفظ في اللعبة")

        # قاموس اللعبة: يعمل في الخلفية بلا نافذة، ويصحح الجملة التي فيها المصطلح وحدها، والبحث الفاشل لا يوقفه
        state["step"] = "game glossary"
        t_end = time.time() + 40
        while w.glossary_root or w.glossary_queue:
            assert time.time() < t_end, "القاموس لم ينتهِ: %s %s" % (w.glossary_root, w.glossary_queue)
            yield 200
        # ما تُرجم أثناء لعب WOLF: في «مراجعة الترجمة»، وتعديله يصل اللعبة، وبعد إغلاقها يصله ما يصل بقية النصوص
        wolf_ = os.path.join(home, "WolfGame")
        os.makedirs(os.path.join(wolf_, "Data", "BasicData"))
        for f_, b_ in (("Game.exe", b"MZ"), ("winmm.dll", b"MZ"), ("Data/BasicData/Game.dat", app_mod.WOLF_MAGIC + bytes(40))):
            with open(os.path.join(wolf_, f_), "wb") as fh_:
                fh_.write(b_)
        app_mod._wl_write_ini(wolf_)
        app_mod.lib_update({"root": wolf_, "engine": "wolf", "label": "WOLF"}, 1, 1)
        w.live.remember({"Hello there": "مرحبا بك", "New line": "سطر جديد"})
        w.live.save()
        w.live.wolf.roots["g"] = wolf_
        assert w.live.wolf.post(b"Hello there", "g", "110 20 1 2 1 0 20")[0]
        w.open_editor(wolf_)
        yield 200
        assert w.model.rows == ["Hello there"], w.model.rows
        w.table.setCurrentIndex(w.fmodel.index(0, 2))
        w.d_tr.setPlainText("يا هلا")
        w.detail_save()
        w.save_to_game()
        with open(os.path.join(wolf_, app_mod.WOLF_LIVE_DAT), "rb") as fh_:
            assert app_mod.s4_encode(app_mod.arabize("يا هلا", "reshape_reverse", 0)) in fh_.read(), "التعديل لم يصل اللعبة"
        w.live.wolf.post(b"New line", "g", "110 20 1 2 1 0 20")
        w.wolf_session_done(wolf_, time.time() + 60)
        assert not w.glossary_queue, "لا جديد في هذه الجلسة"
        w.wolf_session_done(wolf_, time.time() - 60)
        assert w.glossary_queue == [wolf_]
        while w.glossary_root or w.glossary_queue:
            assert time.time() < t_end, "ما تُرجم أثناء اللعب لم يُراجع"
            yield 200
        mem_ = app_mod.tr_load(app_mod.tr_memory_path(wolf_))
        assert mem_ == {"Hello there": "يا هلا", "New line": "سطر جديد"}, mem_
        assert not (app_mod.lib_get(wolf_) or {}).get("glossary_at"), "بُني قاموس لعبة سابقة وحده"
        app_mod.lib_remove(wolf_)
        w.refresh_library()
        ok("✔ ما تُرجم أثناء لعب WOLF في المراجعة، وتعديله في اللعبة")
        cb_ = app_mod.Callbacks(log=lambda m: None, status=lambda m: None)
        inf_, pj_ = app_mod.load_project(renpy, cb_)
        src_ = [s_ for s_ in pj_.memory if len(s_.split()) > 3 and re.search("[A-Za-z]{4}", s_)][0]
        term_ = re.findall("[A-Za-z]{4,}", src_)[0]
        pj_.memory[src_] = "جملة فيها %s هنا" % term_
        app_mod.save_project(inf_, pj_, {}, cb_)
        keep_ = {k_: v_ for k_, v_ in app_mod.load_project(renpy, cb_)[1].memory.items() if term_ not in k_}
        app_mod.terms_edit(renpy, {term_: "مصطلحي"})  # كما يكتبه اللاعب: يُفرض ولو كان كلمة عادية (Welcome)
        n0_ = len(w.ops_done)
        w.open_game(renpy)
        yield 400
        assert w.findChild(QtWidgets.QComboBox, "namesRule") is not None, "قاعدة كتابة المصطلحات غير موجودة"
        assert any(en_ == term_ and ed_.text() == "مصطلحي" for en_, ed_ in w._name_edits), "المصطلح غير معروض"
        w.glossary_queue_add(renpy)
        t_end = time.time() + 40
        while len(w.ops_done) == n0_ or w.glossary_root:
            assert time.time() < t_end, "القاموس لم يصحح شيئاً"
            yield 200
        now_ = app_mod.load_project(renpy, cb_)[1].memory
        assert now_[src_] == "جملة فيها مصطلحي هنا", now_[src_]
        assert all(now_.get(k_) == v_ for k_, v_ in keep_.items()), "تغيّرت جملة لا مصطلح فيها"
        # التعريب الأول وحده يبني القاموس: لا فتح الصفحة ولا إعادة الكتابة يعيدان قراءة نصوص اللعبة (أثقل جهاز المستخدم)
        app_mod.lib_set(renpy, glossary_at=time.time())
        w.glossary_after_job(renpy)
        assert not w.glossary_queue, "أُعيد بناء قاموس مكتمل"
        app_mod.lib_set(renpy, glossary_at=None)
        w.open_game(renpy)
        yield 600
        assert not w.glossary_queue and not w.glossary_root, "فتح صفحة لعبة سابقة بدأ قاموسها"
        w.glossary_after_job(renpy)
        assert w.glossary_queue == [renpy], "التعريب الأول لم يبنِ القاموس"
        t_end = time.time() + 40
        while w.glossary_root or w.glossary_queue:
            assert time.time() < t_end, "القاموس لم ينتهِ"
            yield 200
        # أكثر من 60 مصطلحاً: تعديل المعروض لا يحذف ما لا يظهر
        was_ = app_mod.names_load(renpy)
        kinds_ = [("Cyan", "سيان", "person"), ("Narshe", "نارشي", "place"), ("Cure Potion", "جرعة شفاء", "item")]
        app_mod.names_save(renpy, [[a_, b_] for a_, b_, _k in kinds_] + [["Hero%d" % i_, "بطل%d" % i_] for i_ in range(67)])
        gm_ = app_mod.glossary_meta(renpy)
        gm_["terms"].update({a_: {"kind": k_, "ar": b_} for a_, b_, k_ in kinds_})
        app_mod.glossary_meta_save(renpy, gm_)
        w.open_game(renpy)
        yield 300
        w._name_edits[0][1].setText("سيان الفارس")
        w._name_edits[0][1].editingFinished.emit()
        assert "عدّلته بيدك" in w._term_notes["Cyan"].text(), w._term_notes["Cyan"].text()
        assert renpy in w.glossary_edited and w.glossary_edit_timer.isActive(), "التعديل لا يُطبَّق وحده"
        w.glossary_edit_timer.stop()
        w.glossary_edited.clear()
        got_ = dict(x_[:2] for x_ in app_mod.names_load(renpy))
        assert len(got_) == 70 and got_["Cyan"] == "سيان الفارس" and got_["Hero66"] == "بطل66", (len(got_), got_.get("Cyan"))
        w.open_game_settings(None, "ar")
        yield 300
        for sc_ in w.pages.currentWidget().findChildren(QtWidgets.QScrollArea):
            if sc_.isAncestorOf(w._name_edits[2][1]):
                sc_.ensureWidgetVisible(w._name_edits[2][1], 0, 200)
        yield 200
        shot(w, "game_glossary")
        state["step"] = "game world"
        chips_ = lambda: {b_.property("termKind"): b_ for b_ in w.world_box.findChildren(QtWidgets.QPushButton)  # noqa: E731
                          if b_.property("termKind")}
        assert set(chips_()) == {"all", "person", "place", "item"}, set(chips_())
        n_ = len(w._name_edits)
        [b_ for b_ in w.world_box.findChildren(QtWidgets.QPushButton) if b_.text() == "اعرض المزيد"][0].click()
        assert (n_, len(w._name_edits)) == (60, 70), (n_, len(w._name_edits))
        w._name_edits[1][1].setText("نارش")  # بلا خروج من الحقل: زر الماك لا يأخذ التركيز
        chips_()["place"].click()
        yield 100
        assert [x_[0] for x_ in w._name_edits] == ["Narshe"] and w._name_edits[0][1].text() == "نارش", "التصنيف أضاع التعديل"
        w.world_term_remove(renpy, "Narshe")
        assert "Narshe" not in dict(x_[:2] for x_ in app_mod.names_load(renpy)) and len(w._name_edits) == 60, "الحذف"
        w.glossary_edit_timer.stop()
        w.glossary_edited.clear()
        gm_["card"] = {"about": "مملكة متجمدة يحكمها جيش الآلات.", "src": "wikipedia", "tone": ["violence and threats"]}
        gm_.update(wiki="tiny", held={"Bastard Sword": "سيف طويل"})
        app_mod.glossary_meta_save(renpy, gm_)
        w.open_game(renpy)
        yield 300
        assert "ويكيبيديا" in w.glossary_line.text() and "tiny" in w.glossary_line.text(), w.glossary_line.text()
        assert "look" in chips_(), "المصطلح الموقوف لا يظهر في «تحتاج نظرة»"
        w.open_game_settings(None, "ar")
        yield 300
        for sc_ in w.pages.currentWidget().findChildren(QtWidgets.QScrollArea):
            if sc_.isAncestorOf(w.world_card):
                sc_.ensureWidgetVisible(w._name_edits[1][1], 0, 40)
        yield 1500
        shot(w, "game_world")
        w.world_card_fill(renpy, True)
        w.findChild(QtWidgets.QPlainTextEdit, "worldCardEdit").setPlainText("مملكة متجمدة. حوارها ساخر.")
        yield 200
        shot(w, "game_world_edit")
        [b_ for b_ in w.world_card.findChildren(QtWidgets.QPushButton) if b_.text() == "حفظ"][0].click()
        yield 100
        assert "حوارها ساخر" in app_mod.game_card(renpy)[0], "بطاقة اللاعب لا تصل النموذج"
        app_mod.card_about_save(renpy, "")
        ok("✔ عالم اللعبة: البطاقة تُعدَّل في مكانها، والمصطلحات حسب النوع، والتعديل يُطبَّق وحده")
        app_mod.names_save(renpy, was_)
        w.gs_back.click()
        yield 200
        ok("✔ قاموس اللعبة: تصحيح الجمل المتأثرة وحدها في الخلفية، بلا إنترنت أيضاً")
        state["step"] = "ai refine hint"
        app_mod.lib_set(renpy, refined_with=None)
        w.open_game(renpy)
        yield 400
        w.quality_start(renpy, app_mod.lib_get(renpy) or {})
        t_end = time.time() + 15
        while True:
            yield 300
            hint_ = [f_ for f_ in w.findChildren(QtWidgets.QFrame) if f_.property("aiHint") and f_.isVisible()]
            if hint_:
                break
            assert time.time() < t_end, "الاقتراح لم يعد"
        hint_ = hint_[-1]
        [b_ for b_ in hint_.findChildren(QtWidgets.QPushButton) if b_.text() == "✕"][0].click()
        assert (app_mod.lib_get(renpy) or {}).get("refine_hint_off"), "✕ لم يُحفظ"
        w.quality_start(renpy, app_mod.lib_get(renpy) or {})  # البطاقة قد تُرسم من جديد: الاقتراح لا يرجع
        yield 1500

        def _vis_hint():
            out_ = []
            for f_ in w.findChildren(QtWidgets.QFrame):
                try:
                    if f_.property("aiHint") and f_.isVisible():
                        out_.append(f_)
                except RuntimeError:
                    pass
            return out_
        assert not _vis_hint(), "✕ لم يخفِ الاقتراح"
        w.show_settings("translate")
        yield 300
        ar_ = w.findChild(QtWidgets.QCheckBox, "autoRefine")
        assert ar_ is not None, "خيار «حسّن تلقائياً» غير موجود في الإعدادات"
        ar_.setChecked(True)
        assert app_mod.load_cfg().get("auto_refine"), "خيار «حسّن تلقائياً» لم يُحفظ"
        ar_.setChecked(False)
        # ترتيب خدمات الذكاء الاصطناعي: السهم يقدّم، والمفتاح يستثني، والحفظ يصل للتحسين
        live_["keys"] = {"deepseek": "a", "gemini": "b", "openai": "c"}
        seen_ = []

        def order_dlg_(d_):
            d_.show()
            QtWidgets.QApplication.processEvents()
            [b_ for b_ in d_.findChildren(QtWidgets.QToolButton) if b_.property("aiMove") == "openai:-1"][0].click()
            QtWidgets.QApplication.processEvents()
            sw_ = [x_ for x_ in d_.findChildren(QtWidgets.QCheckBox, "aiUse_deepseek") if x_.isVisible()]
            sw_[0].setChecked(False)
            QtWidgets.QApplication.processEvents()
            shot(d_, "ai_order")
            [b_ for b_ in d_.findChildren(QtWidgets.QPushButton) if b_.text() == "حفظ"][0].click()
            seen_.append(d_.windowTitle())
            return 1
        ex0_ = QtWidgets.QDialog.exec
        QtWidgets.QDialog.exec = order_dlg_
        try:
            w.findChild(QtWidgets.QPushButton, "aiOrder").click()
        finally:
            QtWidgets.QDialog.exec = ex0_
        c_ = app_mod.load_cfg()
        assert seen_ and c_["ai_order"][:3] == ["gemini", "openai", "deepseek"], c_.get("ai_order")
        assert app_mod.refine_services(c_, "gemini") == ["gemini", "openai"], app_mod.refine_services(c_, "gemini")
        for k_ in ("ai_order", "ai_skip"):
            live_.pop(k_)
        live_["keys"] = keys0_
        app_mod.save_cfg(live_)

        assert w.findChild(QtWidgets.QCheckBox, "unityPrefill") is not None, "خيار الترجمة المسبقة لألعاب Unity غير موجود"
        w.go(0)
        yield 200
        ok("✔ تعريب آلي: اقتراح «حسّن الترجمة» يظهر ويُخفى، وخيار التحسين التلقائي في الإعدادات")

        state["step"] = "page wheel speed"  # جولة الماك: عجلة الفأرة كانت تحرّك الصفحة قليلاً جداً
        from PySide6 import QtGui as _QG
        from PySide6.QtCore import Qt as _Qt
        w.go(0)
        yield 300
        sa_ = w.lib_scroll
        vb_ = sa_.verticalScrollBar()
        if vb_.maximum() > 300:
            vb_.setValue(0)
            vp_ = sa_.viewport()
            pos_ = QtCore.QPointF(vp_.width() / 2, vp_.height() / 2)
            ev_ = _QG.QWheelEvent(pos_, vp_.mapToGlobal(pos_), QtCore.QPoint(0, 0), QtCore.QPoint(0, -120),
                                  _Qt.MouseButton.NoButton, _Qt.KeyboardModifier.NoModifier,
                                  _Qt.ScrollPhase.NoScrollPhase, False)
            QtWidgets.QApplication.sendEvent(vp_, ev_)
            yield 100
            assert vb_.value() >= 90, "نقرة عجلة حرّكت المكتبة %d نقطة فقط" % vb_.value()
            vb_.setValue(0)
        assert w.findChild(QtWidgets.QComboBox, "startPage") is not None, "خيار «الصفحة عند فتح البرنامج» غير موجود"
        ok("✔ عجلة الفأرة تحرّك الصفحة 100 نقطة، وخيار صفحة البداية في الإعدادات")

        state["step"] = "calm operations"  # لا بطاقة تقدّم فوق المكتبة: العدّاد في الشريط، والتفاصيل في «العمليات»
        w.go(0)
        yield 200
        assert not hasattr(w, "prog_card"), "بطاقة التقدّم العلوية رجعت"
        jq0, jp0 = list(w.jq), set(w.jq_paused)
        w.jq[:] = [rpgm]
        w.job_reset(renpy)
        w.job_log.append("سطر في السجل")
        w.stop.recent.extend([("Release the anchor!", "أنزلوا المرساة!"), ("The road is not safe.", "الطريق غير آمن.")])
        w.resize(960, 640)
        yield 200
        assert not w.lib_kbd.isVisible(), "تلميح الاختصار فوق نص البحث في النافذة الصغيرة"
        w.resize(1240, 820)
        yield 200
        w.busy, w.job_root, w.job_stage, w.job_prog, w.job_total, w.t0 = True, renpy, 2, (64, 100), 100, time.time() - 640
        w.go(5)
        w.ops_page_refresh(True)
        yield 500
        assert w.ops_pct.text() == "64٪" and "بقي نحو 6 دقائق" in w.ops_eta.text(), (w.ops_pct.text(), w.ops_eta.text())
        assert [s_[0].state for s_ in w.ops_steps] == ["done", "done", "now", "wait"], [s_[0].state for s_ in w.ops_steps]
        g_ = [d_.parentWidget().geometry() for d_, _n, _s, _l in w.ops_steps]
        assert all(a_.bottom() < b_.top() + 1 for a_, b_ in zip(g_, g_[1:])), "صفوف المراحل متداخلة: %s" % g_
        assert w.ops_recent_rows[0][2].text() == "The road is not safe.", w.ops_recent_rows[0][2].text()
        assert w.ops_pause_btn.isVisible() and w.ops_cancel_btn.isVisible() and ("jq", rpgm) in w.ops_rows
        w.ops_log_btn.click()
        assert w.ops_log.isVisible() and "سطر في السجل" in w.ops_log.toPlainText()
        w.ops_log_btn.click()
        yield 200
        shot(w, "operations")
        w.busy, w.job_root, w.job_prog = False, None, (0, 0)
        w.jq[:] = jq0
        w.jq_paused.clear()
        w.jq_paused.update(jp0)
        w.ops_page_refresh(True)
        yield 100
        assert not w.ops_job.isVisible() and w.ops_name.text() == "الترجمة"
        w.statusBar().showMessage("✔ رسالة قصيرة", 5000)
        assert w.notice.isVisible() and w.notice.text() == "رسالة قصيرة", w.notice.text()
        w.statusBar().clearMessage()
        yield 320  # تختفي بتدرّج
        assert not w.notice.isVisible()
        w.go(0)
        ok("✔ العمليات: النسبة والمراحل وآخر الجمل والسجل، والرسائل القصيرة عائمة")

        state["step"] = "gog game files"  # لعبة GOG مثبتة بالملفات: تنبيه النسخة الأحدث، والتحديث، والفحص. بلا إنترنت
        _gr = {n_: getattr(app_mod, n_) for n_ in ("gog_files_run", "gog_latest_ver", "store_account")}
        _q1, _upds, _gf0 = QtWidgets.QMessageBox.question, [], w._game_updates_found
        _gd1 = os.path.join(app_mod.store_games_dir("gog"), "Smoke GOG")
        os.makedirs(_gd1, exist_ok=True)
        with open(os.path.join(_gd1, "index.html"), "w") as _f:
            _f.write("<html></html>")
        app_mod.store_account = lambda k_: {"name": "moayad"} if k_ == "gog" else _gr["store_account"](k_)
        # البرنامج يفحص النسخ وحده بعد 60 ث من فتحه، وقد تقع هنا: لا نسخة أحدث قبل أن يطلبها الفحص نفسه
        app_mod.gog_latest_ver = lambda j_: "build:1|"

        def _run(j_, stop, progress=None, log=print, say=None):
            say("يتحقق من الملفات 40٪")
            progress(5, 10)
            time.sleep(0.3)
            _v = bool(j_.get("verify"))
            return _gd1, "أُصلح ملفان." if _v else "✔ حُدّثت اللعبة.", {
                "installed_ver": "build:2|", "gog_files": True, "ver_name": "1.2", "verify": None, "update_ver": None,
                "did": "verify" if _v else "update", "changed": 2}
        app_mod.gog_files_run = _run
        app_mod.dl_save({"gog:77": {"key": "gog:77", "store": "gog", "id": "77", "title": "Smoke GOG", "dest": _gd1, "status": "done",
                                    "files": [], "t": time.time(), "installed_ver": "build:1|", "gog_files": True, "ver_name": "1.1"}})
        app_mod.lib_add_discovered({"name": "Smoke GOG", "path": _gd1, "engine": "custom", "label": "", "source": "GOG"})
        app_mod.lib_set(_gd1, done=5, total=5)
        w._game_updates_found = lambda hits: _upds.extend(h_[0] for h_ in hits)
        QtWidgets.QMessageBox.question = lambda *a_, **k_: QtWidgets.QMessageBox.StandardButton.Yes
        try:
            w.open_game(_gd1)
            yield 200
            _btn = lambda: next((b_ for b_ in w.findChildren(QtWidgets.QPushButton)  # noqa: E731
                                 if b_.accessibleName() == "storeUpdateBtn" and b_.isVisible()), None)
            assert _btn() is None, "تنبيه تحديث بلا تحديث"
            yield from until(lambda: not getattr(w, "_store_upd_busy", False))
            app_mod.gog_latest_ver = lambda j_: "build:2|"
            app_mod.dl_update("gog:77", chk_t=0)
            with DiskWatch() as _dw:
                w.store_updates_bg()
            assert not _dw.hits, "فحص نسخ المتاجر يقرأ القرص في خيط الواجهة: %s" % _dw.hits
            yield from until(lambda: app_mod.dl_load()["gog:77"].get("update_ver"))
            w.open_game(_gd1)
            yield from until(lambda: _btn() is not None)
            assert _btn().text() == "تحديث", _btn().text()
            shot(w, "gog-game-update")
            _btn().click()
            yield from until(lambda: app_mod.dl_load()["gog:77"].get("installed_ver") == "build:2|" and not w.dl_active)
            yield from until(lambda: _upds)
            assert _upds == [_gd1] and not app_mod.dl_load()["gog:77"].get("update_ver"), _upds
            assert not (app_mod.lib_get(_gd1) or {}).get("dl_fresh"), "لعبة محدّثة ظهرت كأنها جديدة"
            yield from until(lambda: _btn() is None)
            assert _btn() is None

            class _Alive:
                pid = 1

                def poll(self):
                    return None
            w.sessions[_gd1] = app_mod.GameSession(_gd1, proc=_Alive(), t0=time.time())  # تعمل: لا تُستبدل ملفاتها
            assert "تعمل الآن" in app_mod.dl_game_busy[0](_gd1) and app_mod.dl_game_busy[0](_gd1 + "x") is None
            w.sessions.pop(_gd1, None)
            w.store_verify_ui(_gd1)
            yield from until(lambda: len(_upds) == 2 and not w.dl_active)
            assert len(_upds) == 2 and app_mod.dl_load()["gog:77"]["did"] == "verify", app_mod.dl_load()["gog:77"]
            w.open_game_settings(_gd1, "run")
            yield 300
            shot(w, "gog-game-settings")
            w.go(app_mod.PAGE_DOWNLOADS)
            w.dl_page_refresh(True)
            yield 200
            _t = [b_.text() for b_ in w.dl_rows[("dl", "gog:77")].findChildren(QtWidgets.QPushButton)]
            assert "تحقق وأصلح" in _t, _t
        finally:
            for n_, f_ in _gr.items():
                setattr(app_mod, n_, f_)
            QtWidgets.QMessageBox.question = _q1
            w._game_updates_found = _gf0
            app_mod.lib_remove(_gd1)
            w.dl_forget("gog:77")
        ok("✔ لعبة GOG بالملفات: تنبيه النسخة الأحدث، والتحديث، والفحص، وإعادة التعريب بعدهما")

        state["step"] = "epic game"  # لعبة Epic: من زرها في المتاجر إلى المكتبة، ثم التشغيل بدخول اللاعب. بلا إنترنت
        _er = {n_: getattr(app_mod, n_) for n_ in ("epic_files_run", "epic_launch_args", "epic_game_for", "store_account", "epic_latest_ver",
                                                   "launch_game", "plan_launch", "epic_cloud_has", "cloud_sync", "cloud_probe", "epic_install_info")}
        app_mod.epic_install_info = lambda g_: {"info": None, "base": (1 << 30, 2 << 30), "branches": [], "more": 0, "dlc": [
            {"id": "SmokeDlc", "name": "Smoke Extra", "down": 1 << 20, "disk": 2 << 20}]}
        _ed, _ea, _el, _et = [], [], [], w.toast
        _eg = {"key": "epic:Smoke", "store": "epic", "id": "Smoke", "title": "Smoke Epic", "works": ["windows"], "url": None, "image": None}

        def _erun(j_, stop, progress=None, log=print, say=None):
            _ed.append(j_["dest"])
            progress(5, 10)
            os.makedirs(j_["dest"], exist_ok=True)
            with open(os.path.join(j_["dest"], "index.html"), "w") as f_:
                f_.write("<html></html>")
            app_mod.store_install_set([j_["key"]], j_["dest"])
            return j_["dest"], "✔ ثُبّتت اللعبة وأضيفت إلى مكتبتك.", {
                "installed_ver": "1.4", "ver_name": "1.4", "epic_files": True, "did": "install", "changed": 0, "fresh": None}

        class _EGame:
            pid, returncode = 1, None

            def poll(self):
                return self.returncode
        app_mod.epic_files_run = _erun
        app_mod.store_account = lambda k_: {"name": "moayad", "id": "e1"} if k_ == "epic" else _er["store_account"](k_)
        app_mod.epic_game_for = lambda p_: ("Smoke", {}) if _ed and p_ == _ed[0] else (None, None)
        app_mod.plan_launch = lambda e_: {"needs": [], "error": None, "kind": "win"}
        app_mod.epic_launch_args = lambda a_, stop=None: _ea.pop(0)
        app_mod.launch_game = lambda e_: (_el.append((e_.get("store_args"), _EGame())) or _el[-1][1], None)
        w.toast = lambda *a_, **k_: _said_e.append(a_[0]) or _et(*a_, **k_)
        _said_e = []
        try:
            assert w.stores_action_text(_eg) == "تنزيل وتثبيت"
            w.store_action(_eg)
            yield 200
            assert not _ed and w.inst_dlg.isVisible(), "بدأ التنزيل قبل اختيار مكان التثبيت"
            yield from until(lambda: w.inst_dlg.dlc)
            assert list(w.inst_dlg.dlc) == ["SmokeDlc"], w.inst_dlg.dlc
            shot(w.inst_dlg, "epic-install-sheet")
            w.inst_dlg.ok.click()
            yield from until(lambda: (app_mod.dl_load().get("epic:Smoke") or {}).get("status") == "done" and not w.dl_active)
            assert app_mod.dl_load()["epic:Smoke"]["status"] == "done", app_mod.dl_load().get("epic:Smoke")
            assert os.path.basename(os.path.dirname(_ed[0])) == "Epic", _ed
            yield from until(lambda: app_mod.lib_get(_ed[0]))
            assert app_mod.lib_get(_ed[0])["source"] == "Epic", "لم تُضف إلى المكتبة"
            w.go(app_mod.PAGE_DOWNLOADS)
            w.dl_page_refresh(True)
            yield 200
            _t = [b_.text() for b_ in w.dl_rows[("dl", "epic:Smoke")].findChildren(QtWidgets.QPushButton)]
            assert "تحقق وأصلح" in _t, _t
            shot(w, "epic-download")
            _ea[:] = [(["-AUTH_PASSWORD=S1"], ""), ([], "تعذر الوصول إلى Epic الآن.")]
            for want_ in (["-AUTH_PASSWORD=S1"], []):
                _n = len(_el)
                w.play(_ed[0], True, True)
                yield from until(lambda: len(_el) > _n)
                assert len(_el) == _n + 1 and _el[-1][0] == want_, (_el, want_)
                _el[-1][1].returncode = 0
                yield from until(lambda: _ed[0] not in w.sessions and _ed[0] not in getattr(w, "launching", ()))
            assert not _ea and any("بلا دخول إلى Epic" in x_ for x_ in _said_e), _said_e
            _ec = []  # الحفظ السحابي: ينزل قبل اللعب، ويُرفع بعده، ثم التشغيل بدخول اللاعب كما هو

            def _esync(gid, e_, root_, keep=None, busy=None, stop=None, say=None):
                _ec.append((gid, len(_el)))
                app_mod._cloud_state_set(gid, ok=True, t=time.time())
                return {"state": "ok", "n": 0, "backup": None}
            app_mod.epic_cloud_has, app_mod.cloud_sync = lambda a_: True, _esync
            app_mod.cloud_probe = lambda gid, e_, r_: app_mod._cloud_state_set(gid, ok=True)
            _ea[:], _n = [(["-AUTH_PASSWORD=S2"], "")], len(_el)
            w.play(_ed[0], True, True)
            yield from until(lambda: len(_el) > _n)
            assert _ec == [("epic-Smoke", _n)] and _el[-1][0] == ["-AUTH_PASSWORD=S2"], (_ec, _el)
            _el[-1][1].returncode = 0
            yield from until(lambda: len(_ec) == 2 and not w._cloud_busy and _ed[0] not in w.sessions)
            assert len(_ec) == 2 and "آخر مزامنة" in w.store_cloud_text(_ed[0]), (_ec, w.store_cloud_text(_ed[0]))
            w.store_cloud_toggle("epic", False)
            assert w.store_cloud_job(_ed[0]) is None and app_mod.store_cloud_on("gog")
            w.store_cloud_toggle("epic", True)
            app_mod.epic_latest_ver = lambda j_: "1.5"  # نسخة أحدث: تنبيهها في صفحة اللعبة، ولا تُفتح وملفاتها تتبدل
            assert app_mod.dl_check_updates(["epic:Smoke"]) == ["epic:Smoke"]
            w.open_game(_ed[0])
            yield 200
            _b = [b_ for b_ in w.findChildren(QtWidgets.QPushButton) if b_.accessibleName() == "storeUpdateBtn" and b_.isVisible()]
            assert _b and _b[0].text() == "تحديث", _b
            shot(w, "epic-game-update")
            w.open_game_settings(_ed[0], "run")
            yield 200
            shot(w, "epic-game-settings")
            _n, w.dl_active = len(_el), "epic:Smoke"
            w.play(_ed[0], True, True)
            w.dl_active = None
            assert len(_el) == _n and "لا تُفتح اللعبة الآن" in _said_e, "فُتحت اللعبة وملفاتها تُحدَّث"
            app_mod.dl_update("epic:Smoke", part="install:1.5")  # تحديث انقطع في منتصفه: يُسأل قبل اللعب
            _asked = []
            w.store_game_update = _asked.append

            _mx = QtWidgets.QMessageBox.exec
            QtWidgets.QMessageBox.exec = lambda bx: next(b_ for b_ in bx.buttons() if b_.text() == "أكمل التحديث").click()
            try:
                w.play(_ed[0], True, True)
            finally:
                QtWidgets.QMessageBox.exec = _mx
            assert _asked == ["epic:Smoke"] and len(_el) == _n, _asked
            del w.store_game_update
            app_mod.dl_update("epic:Smoke", part=None, update_ver=None)
        finally:
            for n_, f_ in _er.items():
                setattr(app_mod, n_, f_)
            del w.toast
            if _ed:
                app_mod.lib_remove(_ed[0])
            w.dl_forget("epic:Smoke")
            w.go(0)
        ok("✔ لعبة Epic: التثبيت من زرها، وإضافتها إلى المكتبة، والتشغيل بدخول اللاعب وبلا إنترنت")

        state["step"] = "amazon"  # Amazon Games من أوله: الدخول، وبطاقته وقسمه، والتثبيت، والتشغيل، والتحديث. بخادم وهمي على الجهاز
        import amazon_fake
        _az = amazon_fake.Amazon()
        _ak = {n_: getattr(app_mod, n_) for n_ in ("AMAZON_API", "AMAZON_DIST", "AMAZON_KEY", "launch_game", "plan_launch")}
        app_mod.AMAZON_API, app_mod.AMAZON_DIST, app_mod.AMAZON_KEY = _az.url, _az.url + "/dist", amazon_fake.KEY
        _az.add("smoke", "Smoke Amazon")
        _az.add("other", "Other Amazon")
        _af = {"Game.exe": b"MZ", "index.html": b"<html></html>", "fuel.json": b'{"Main": {"Command": "Game.exe", "Args": ["-x"],}}'}
        _az.build("smoke", "V1", _af)
        _ap, _al = [], []
        w.web_ready = lambda ask=True: True
        w.web_send = lambda pr, **c_: None
        w.web_login_page = lambda kind, res, end, ready=None, why="", fresh=False, url=None: _ap.append((kind, res, url)) or {"pr": None}
        try:
            w.go(0)
            w.store_link_dialog("amazon")
            assert _ap[-1][0] == "amazon" and _ap[-1][2].startswith("https://www.amazon.com/ap/signin?"), _ap
            _ap[-1][1]({"kind": "amazon", "url": "https://www.amazon.com/?openid.oa2.authorization_code=ONE"})
            yield from until(lambda: w._store_login["phase"] in ("done", "fail"))
            assert w._store_login["phase"] == "done", open(os.path.join(app_mod.CACHE_DIR, "logs", "accounts.log"), encoding="utf-8").read()[-600:]
            shot(w._store_login["dlg"], "login-amazon")
            w._store_login["dlg"].reject()
            assert app_mod.store_account("amazon")["name"] == "Mo"
            w.store_counts_soon()
            _ac = w.store_cards["amazon"]
            yield from until(lambda: _ac.isVisible() and _ac.nums["games"].text().endswith("2") and _ac.state.text() == "متصل")
            assert _ac.isVisible() and _ac.nm.text() == "Mo" and _ac.nums["games"].text().endswith("2"), (_ac.nm.text(), _ac.nums["games"].text())
            assert _ac.state.width() >= _ac.state.sizeHint().width(), "حالة مقصوصة في بطاقة Amazon"
            shot(w, "amazon-card")
            w.show_settings("amazon")
            yield 200
            _as = w.store_set["amazon"]
            assert "Mo" in _as.acc.text() and _as.swap.isVisible() and _as.fix.isVisible() and "Amazon" in _as.where.text(), _as.acc.text()
            assert not hasattr(_as, "cloud") and not hasattr(_as, "lang"), "Amazon بلا حفظ سحابي ولا لغة: لا يظهر لهما خيار"
            shot(w, "amazon-settings")
            w.go(0)
            _ag = next(g_ for g_ in app_mod.store_all(["amazon"]) if g_["id"] == "smoke")
            assert w.stores_action_text(_ag) == "تنزيل وتثبيت"
            w.store_action(_ag)
            yield 200
            shot(w.inst_dlg, "amazon-install-sheet")
            w.inst_dlg.ok.click()
            yield from until(lambda: (app_mod.dl_load().get("amazon:smoke") or {}).get("status") in ("done", "error") and not w.dl_active)
            _aj = app_mod.dl_load()["amazon:smoke"]
            assert _aj["status"] == "done" and os.path.basename(os.path.dirname(_aj["dest"])) == "Amazon", _aj
            _aroot = _aj["dest"]
            yield from until(lambda: app_mod.lib_get(_aroot))
            assert app_mod.lib_get(_aroot)["source"] == "Amazon Games" and w.game_platform(app_mod.lib_get(_aroot)) == "amazon"
            app_mod.plan_launch = lambda e_: {"needs": [], "error": None, "kind": "win"}
            app_mod.launch_game = lambda e_: _al.append(app_mod.amazon_sdk_ready()) or (None, None)
            os.remove(os.path.join(app_mod._amazon_sdk_dir(), "version"))  # تعذرت مكتبات Amazon عند التثبيت: تنزل قبل التشغيل
            w.play(_aroot, True, True)
            yield from until(lambda: _al)
            assert _al == [True], _al
            yield from until(lambda: _aroot not in getattr(w, "launching", ()))
            _az.build("smoke", "V2", dict(_af, **{"new.txt": b"new"}))
            assert app_mod.dl_check_updates(["amazon:smoke"]) == ["amazon:smoke"]
            w.open_game(_aroot)
            yield 200
            _b = lambda: next((b_ for b_ in w.findChildren(QtWidgets.QPushButton)  # noqa: E731
                               if b_.accessibleName() == "storeUpdateBtn" and b_.isVisible()), None)
            assert _b() is not None and _b().text() == "تحديث"
            yield 400
            shot(w, "amazon-game-update")
            _b().click()  # يُطلب من جديد: تحديث المكتبة أثناء الانتظار يعيد بناء صفحة اللعبة وأزرارها
            yield from until(lambda: app_mod.dl_load()["amazon:smoke"].get("installed_ver") == "V2" and not w.dl_active)
            assert os.path.isfile(os.path.join(_aroot, "new.txt")), app_mod.dl_load()["amazon:smoke"]
            w.open_game_settings(_aroot, "run")
            yield 200
            yield 400
            shot(w, "amazon-game-settings")
        finally:
            for n_, f_ in _ak.items():
                if n_ in ("launch_game", "plan_launch"):
                    setattr(app_mod, n_, f_)
            for n_ in ("web_ready", "web_send", "web_login_page"):
                w.__dict__.pop(n_, None)
            app_mod.store_logout("amazon")
            for i_ in range(50):
                if any(x_[1] == "/auth/deregister" for x_ in _az.log):
                    break
                yield 50
            for n_, f_ in _ak.items():
                setattr(app_mod, n_, f_)
            _az.close()
            if app_mod.dl_load().get("amazon:smoke"):
                app_mod.lib_remove(app_mod.dl_load()["amazon:smoke"]["dest"])
                w.dl_forget("amazon:smoke")
            w.acct_info.pop("amazon", None)
            w.accounts_after_link()
            w.go(0)
        assert any(x_[1] == "/auth/deregister" for x_ in _az.log), "الخروج ترك تسجيل الجهاز في الحساب"
        ok("✔ Amazon Games: الدخول والبطاقة والقسم، والتثبيت والتشغيل والتحديث، والخروج")

        state["step"] = "gog cloud saves"  # الحفظ السحابي لألعاب GOG: قبل اللعب وبعده، والاختيار عند الاختلاف. بلا إنترنت
        _keep = {k: getattr(app_mod, k) for k in ("cloud_sync", "cloud_probe", "store_account", "launch_game", "plan_launch")}
        _gd2 = os.path.join(app_mod.store_games_dir("gog"), "Smoke Cloud")
        os.makedirs(_gd2, exist_ok=True)
        with open(os.path.join(_gd2, "index.html"), "w") as _f:
            _f.write("<html></html>")
        _calls, _runs, _ans = [], [], []
        _down = threading.Event()  # أول مزامنة لا تنتهي قبل أن يُرى زر اللعب ينتظرها، ولو كان الجهاز بطيئاً

        class _Game:
            pid, returncode = 1, None

            def poll(self):
                return self.returncode

        def _sync(gid, e_, root_, keep=None, busy=None, stop=None, say=None):
            _calls.append(keep)
            _down.wait(30)
            time.sleep(0.15)
            r_ = _ans.pop(0) if _ans else {"state": "ok", "n": 0, "backup": None}
            if isinstance(r_, Exception):
                app_mod._cloud_state_set(gid, need="retry")
                raise r_
            app_mod._cloud_state_set(gid, ok=True, t=time.time(), need="conflict" if r_["state"] == "conflict" else None)
            return r_
        app_mod.cloud_sync = _sync
        app_mod.cloud_probe = lambda gid, e_, r_: app_mod._cloud_state_set(gid, ok=True)
        app_mod.store_account = lambda k_: {"name": "moayad"} if k_ == "gog" else _keep["store_account"](k_)
        app_mod.launch_game = lambda e_: (_runs.append(_Game()) or _runs[-1], None)
        app_mod.plan_launch = lambda e_: {"needs": [], "error": None, "kind": "win"}
        app_mod.dl_save({"gog:78": {"key": "gog:78", "store": "gog", "id": "78", "title": "Smoke Cloud", "dest": _gd2, "status": "done",
                                    "files": [], "t": time.time(), "installed_ver": "build:1|", "gog_files": True, "ver_name": "1.1"}})
        app_mod.lib_add_discovered({"name": "Smoke Cloud", "path": _gd2, "engine": "custom", "label": "", "source": "GOG"})
        _clash = {"state": "conflict", "here": int(time.time()) - 7200, "cloud": int(time.time()) - 600}
        _facts = lambda: " ".join(l_.text() for l_ in w.findChildren(QtWidgets.QLabel) if l_.isVisible())  # noqa: E731

        def _open():
            try:
                return w.cloud_dlg.isVisible()
            except (AttributeError, RuntimeError):  # أُغلقت وحُذفت
                return False
        try:
            w.open_game(_gd2)
            yield from until(lambda: "يُزامن حين تلعب" in _facts())
            w.play_or_end(_gd2)
            yield from until(lambda: _gd2 in w.launching)
            assert not _runs and "يزامن حفظك" in w.game_play.text(), w.game_play.text()  # لا تبدأ اللعبة قبل أن ينزل الحفظ
            _down.set()
            yield from until(lambda: _runs)
            assert _calls == [None] and _gd2 in w.sessions, _calls
            _ans.append(dict(_clash))
            _runs[-1].returncode = 0  # أُغلقت: يُرفع الحفظ، وهناك اختلاف
            w.poll_running()
            yield from until(lambda: len(_calls) == 2 and not w._cloud_busy)
            w.open_game(_gd2)
            yield 100
            assert "ينتظر اختيارك" in _facts()
            _ans.append(dict(_clash))
            w.play(_gd2)
            yield from until(lambda: _open())
            _cd = w.cloud_dlg
            shot(_cd, "gog-cloud-conflict")
            assert len(_runs) == 1 and set(_cd.pick) == {"here", "cloud", "other"}
            _cd.reject()  # «لاحقاً»: لا تبدأ اللعبة ولا يتغير شيء
            yield 100
            assert len(_runs) == 1 and len(_calls) == 3 and _gd2 not in w.launching
            _ans.append(dict(_clash))
            w.play(_gd2)
            yield from until(lambda: _open())
            w.cloud_dlg.pick["cloud"].click()
            yield from until(lambda: len(_runs) == 2)
            assert _calls[-1] == "cloud" and len(_calls) == 5, _calls  # بعد الاختيار تبدأ بلا مزامنة ثانية
            _runs[-1].returncode = 0
            w.poll_running()
            yield from until(lambda: len(_calls) == 6 and not w._cloud_busy)
            _ans.append(app_mod.StoreError("تعذر الوصول إلى سحابة GOG الآن."))
            w.play(_gd2)
            yield from until(lambda: len(_runs) == 3)  # عطل السحابة لا يمنع اللعب
            _runs[-1].returncode = 0
            w.poll_running()
            yield from until(lambda: len(_calls) == 8 and not w._cloud_busy)
            w.open_game_settings(_gd2, "run")
            yield 300
            _b = next(b_ for b_ in w.findChildren(QtWidgets.QPushButton) if b_.accessibleName() == "storeCloudNow" and b_.isVisible())
            shot(w, "gog-cloud-settings")
            _b.click()
            yield from until(lambda: len(_calls) == 9 and not w._cloud_busy)
            w.store_cloud_toggle("gog", False)  # أوقفه اللاعب: لا مزامنة ولا سطر
            assert w.store_cloud_text(_gd2) == "" and not w.store_cloud_before(_gd2, lambda: None)
            w.store_cloud_toggle("gog", True)
        finally:
            _down.set()
            w.sessions.pop(_gd2, None)
            for n_, f_ in _keep.items():
                setattr(app_mod, n_, f_)
            app_mod.lib_remove(_gd2)
            w.dl_forget("gog:78")
        ok("✔ الحفظ السحابي لألعاب GOG: قبل اللعب وبعده، والاختيار بين حفظين، والعطل لا يمنع اللعب")

        state["step"] = "gog playtime"  # وقت اللعب والإنجازات من GOG في صفحة اللعبة. بلا إنترنت
        _keep = {k: getattr(app_mod, k) for k in ("store_account", "_gog_token", "_sreq", "gog_cloud_info", "cloud_probe",
                                                  "fetch_media_file", "make_live_translator")}
        _gd3 = os.path.join(app_mod.store_games_dir("gog"), "Smoke Play")
        os.makedirs(_gd3, exist_ok=True)
        with open(os.path.join(_gd3, "index.html"), "w") as _f:
            _f.write("<html></html>")
        _asked, _got = [], []
        _answer = threading.Event()  # الرد في الخيط الآخر لا يسبق بناء الصفحة: كان الفحص يفشل أحياناً

        def _areq(url, **k_):
            _asked.append(url)
            _answer.wait(30)
            if url.endswith("/sessions"):
                return {"time_sum": 754}
            return {"items": [{"name": "Goal %d" % n_, "description": "Do %d" % n_, "visible": n_ != 7,
                               "date_unlocked": "2026-01-0%dT10:00:00+0000" % n_ if n_ < 4 else None,
                               "image_url_unlocked": "https://images.gog.com/on%d.png" % n_,
                               "image_url_locked": "https://images.gog.com/off%d.png" % n_} for n_ in range(1, 9)]}

        def _pic(url):
            _got.append(url)
            f_ = app_mod.media_file(url)
            os.makedirs(os.path.dirname(f_), exist_ok=True)
            im_ = QtGui.QImage(60, 60, QtGui.QImage.Format.Format_RGB32)
            im_.fill(QtGui.QColor("#3aa0ff"))
            im_.save(f_)
            return f_
        app_mod.store_account = lambda k_: {"name": "moayad", "id": "U1"} if k_ == "gog" else _keep["store_account"](k_)
        app_mod._gog_token, app_mod._sreq, app_mod.fetch_media_file = (lambda: "T"), _areq, _pic
        app_mod.gog_cloud_info = lambda gid, os_, full=True: {"client": "C1", "locs": []}
        app_mod.cloud_probe = lambda *a_: None
        app_mod.make_live_translator = lambda *a_: type("Tr", (), {"translate": lambda s_, xs: ({x: "معرّب " + x for x in xs}, 0)})()
        app_mod.dl_save({"gog:79": {"key": "gog:79", "store": "gog", "id": "79", "title": "Smoke Play", "dest": _gd3, "status": "done",
                                    "files": [], "t": time.time(), "installed_ver": "build:1|", "gog_files": True, "ver_name": "1.1"}})
        app_mod.lib_add_discovered({"name": "Smoke Play", "path": _gd3, "engine": "custom", "label": "", "source": "GOG"})
        _facts = lambda: [l_.text() for l_ in w.game_body.findChildren(QtWidgets.QLabel) if l_.isVisible()]  # noqa: E731
        try:
            w.go(0)  # الخطوة السابقة تركت صفحة إعدادات لعبة، ومنها لا تنتقل open_game إلى صفحة اللعبة
            w.open_game(_gd3)
            assert _facts() and "وقت اللعب في GOG" not in _facts() and "إنجازات GOG" not in _facts()  # قبل الجواب: لا رقم وهمي
            _answer.set()
            _all = lambda: {"إنجازات GOG", "وقت اللعب في GOG", "13 ساعة"} <= set(_facts()) and any("3 من 8" in x for x in _facts())  # noqa: E731
            yield from until(_all)
            assert _all(), _facts()
            assert len(_got) == 5 and len(_asked) == 2, (_got, _asked)
            w.open_game(_gd3)
            yield 200
            assert len(_asked) == 2  # لا يُسأل مع كل فتح
            shot(w, "gog-play-page")
            next(b_ for b_ in w.game_body.findChildren(QtWidgets.QPushButton) if b_.accessibleName() == "achAllBtn").click()
            _d = w.steam_dlg
            yield from until(lambda: len(_got) == 8 and any("معرّب Goal" in x.text() for x in _d.findChildren(QtWidgets.QLabel)))
            yield 200
            assert not any("Do 7" in x.text() for x in _d.findChildren(QtWidgets.QLabel))
            shot(_d, "gog-play-dialog")
            _d.close()
        finally:
            _answer.set()
            for n_, f_ in _keep.items():
                setattr(app_mod, n_, f_)
            app_mod.lib_remove(_gd3)
            w.dl_forget("gog:79")
        ok("✔ وقت اللعب والإنجازات من GOG في صفحة اللعبة")

        state["step"] = "downloads manager"  # قسم التنزيلات: إيقاف/استئناف/إعادة تثبيت من الملف المحمّل
        import zipfile as _zf
        _src = os.path.join(os.path.expanduser("~"), "dl_src.zip")
        with _zf.ZipFile(_src, "w") as z:
            z.writestr("Game/index.html", "<html>v1</html>")
        _url = QtCore.QUrl.fromLocalFile(_src).toString()
        _orig_res = app_mod.dl_resolve
        app_mod.dl_resolve = lambda j: ([{"name": "dl_game.zip", "url": _url, "size": os.path.getsize(_src)}],
                                        "linux", "v1")
        app_mod.dl_save({"itch:991": {"key": "itch:991", "store": "itch", "id": 991, "title": "Smoke DL",
                                      "dest": os.path.join(app_mod.store_games_dir("itch"), "Smoke DL"),
                                      "status": "paused", "files": [], "t": time.time()}})
        w.dl_ready = False
        w.go(app_mod.PAGE_DOWNLOADS)
        w.dl_page_refresh(True)
        yield 300
        assert ("dl", "itch:991") in w.dl_rows, "التنزيل لم يظهر في صفحة العمليات"
        names = [b.text() for b in w.dl_rows[("dl", "itch:991")].findChildren(QtWidgets.QPushButton)]
        assert any("استئناف" in n for n in names), names
        w.dl_resume("itch:991")
        for _ in range(60):
            yield 100
            if (app_mod.dl_load().get("itch:991") or {}).get("status") == "done" and not w.dl_active:
                break
        j = app_mod.dl_load()["itch:991"]
        assert j["status"] == "done", j
        assert os.path.isfile(os.path.join(j["dest"], "Game", "index.html")), "لم تُثبَّت اللعبة بعد التحميل"
        w.dl_page_refresh(True)
        for _ in range(30):  # الصف يُعاد رسمه بعد اكتمال التنزيل: على جهاز بطيء بقي لحظةً بشكل «الجاري» (ارتفاع 81)
            yield 100
            row = w.dl_rows[("dl", "itch:991")]
            if row.height() <= 80 and any(b_.property("act") == "dlReinstall" for b_ in row.findChildren(QtWidgets.QPushButton)):
                break
        assert any(b_.property("act") == "dlReinstall" for b_ in row.findChildren(QtWidgets.QPushButton)), "زر إعادة التثبيت مفقود"
        assert row.objectName() == "opsRow" and row.height() <= 80, (row.objectName(), row.height())
        assert not any(0x2190 < ord(c_) < 0xFB00 or ord(c_) > 0x1F000 for x_ in row.findChildren(QtWidgets.QWidget)
                       if hasattr(x_, "text") for c_ in x_.text()), "رمز تعبيري في صف التنزيل"
        _dj = app_mod.dl_load()  # مثبتة كثيرة: خمس منها، والبقية بضغطة
        app_mod.dl_save(dict(_dj, **{"itch:88%d" % _i: dict(j, key="itch:88%d" % _i, title="T%d" % _i) for _i in range(7)}))
        w.dl_page_refresh(True)
        assert sum(1 for k_ in w.dl_rows if k_[0] == "dl") == 5, list(w.dl_rows)
        next(b_ for b_ in w.dl_page.findChildren(QtWidgets.QPushButton) if b_.text() == "عرض الكل (8)").click()
        assert sum(1 for k_ in w.dl_rows if k_[0] == "dl") == 8, list(w.dl_rows)
        w.dl_show_all = False
        app_mod.dl_save(_dj)
        _rf = w.refine_root, w.refine_info
        w.refine_root, w.refine_info = renpy, (renpy, "Mini", "x", 1, 9)
        w.ops_job_sync()
        assert "Mini" in w.ops_sub.text(), "«لا شيء يعمل» أثناء تحسين الترجمة: " + w.ops_sub.text()
        w.refine_root, w.refine_info = _rf
        w.dl_page_refresh(True)
        os.remove(os.path.join(j["dest"], "Game", "index.html"))
        w.dl_reinstall_ui("itch:991")
        for _ in range(50):
            yield 100
            if "itch:991" not in w.dl_busy_ops:
                break
        assert os.path.isfile(os.path.join(j["dest"], "Game", "index.html")), "إعادة التثبيت من الملف المحمّل فشلت"
        app_mod.dl_resolve = _orig_res
        w.dl_forget("itch:991")
        yield 100
        assert ("dl", "itch:991") not in w.dl_rows
        ok("✔ التنزيلات: استئناف، تثبيت، إعادة تثبيت من الملف المحمّل، وإزالة من القائمة")
        # صف التنزيل: صورة مصغرة (أو أيقونة)، وسطر الحالة بقيم إنجليزية محصورة الاتجاه
        app_mod.dl_save({"itch:993": {"key": "itch:993", "store": "itch", "id": 993, "title": "Smoke Thumb",
                                      "dest": os.path.join(app_mod.store_games_dir("itch"), "Smoke Thumb"),
                                      "status": "downloading", "files": [], "t": time.time()}})
        w.dl_prog["itch:993"] = (94 * 1024 * 1024, 78 * 1024 ** 3, 2 * 1024 * 1024)
        w.open_downloads()
        w.dl_page_refresh(True)
        yield 300
        th_ = [l_ for l_ in w.findChildren(QtWidgets.QLabel) if l_.objectName() == "dlThumb" and l_.isVisible()]
        assert th_, "صف التنزيل بلا صورة مصغرة"
        stx = w.dl_status_text(app_mod.dl_load()["itch:993"])
        assert "\u202a" in stx and "/s" in stx and " left" in stx and "باقٍ" not in stx, repr(stx)
        for _ in range(3):
            yield 400  # تحديث سطر الحالة
        shot(w, "downloads")
        w.dl_prog.pop("itch:993", None)
        w.dl_forget("itch:993")
        yield 100

        state["step"] = "long toast"  # لعبة اسمها طويل: كان عنوان الإشعار ونصه يُقصّان
        w.toast("▶ «DRAGON QUEST VII Reimagined» تعمل عبر Steam لنظام Windows", "Steam يعمل في الخلفية معها. أول مرة قد يتأخر ظهورها قليلاً.\n"
                "• سطر ثانٍ طويل يكفي ليلتف على أكثر من سطر واحد داخل الإشعار نفسه", "ok", [("حسناً", lambda: None)], 9000)
        yield 500
        for l_ in w._toasts[-1].findChildren(QtWidgets.QLabel):
            if l_.wordWrap():
                assert l_.height() >= l_.heightForWidth(l_.width()), "نص الإشعار مقصوص: " + l_.text()
        shot(w, "toast-long")
        w._toasts[-1].dismiss()

        state["step"] = "steam account card"  # بطاقة حساب ستيم وحالة الظهور في المكتبة
        _sz, _old = w.size(), {k_: getattr(app_mod, k_) for k_ in (
            "store_account", "steamwin_installed", "steamwin_session", "steam_persona_set", "steam_profile_fetch", "steam_persona")}
        _ses, _per, _picked = ["ready"], ["invisible"], []
        assert w.platform_col.isHidden() and w.platform_chip.isHidden(), "بطاقة Steam ظاهرة بلا حساب"
        app_mod.store_account = lambda k_: {"id": "76561198138123739", "name": "abukarar"} if k_ == "steam" else _old["store_account"](k_)
        app_mod.steamwin_installed = lambda: True
        app_mod.steam_persona = lambda: _per[0]
        app_mod.steamwin_session = lambda: (_ses[0], "")
        app_mod.steam_persona_set = lambda k_: (_picked.append(k_), _per.__setitem__(0, k_))[0]
        app_mod.steam_profile_fetch = lambda: app_mod.steam_profile_cached()
        _faces = {}
        for _n, _c in (("me", "#8E1F2B"), ("zed", "#2B6C8E"), ("bo", "#3E8E4F")):
            _im = QtGui.QImage(184, 184, QtGui.QImage.Format.Format_RGB32)
            _im.fill(QtGui.QColor(_c))
            _faces[_n] = "https://avatars.test/%s.png" % _n
            os.makedirs(os.path.dirname(app_mod.media_file(_faces[_n])), exist_ok=True)
            assert _im.save(app_mod.media_file(_faces[_n]), "PNG")
        with open(app_mod._steam_profile_file(), "w", encoding="utf-8") as f_:
            json.dump({"sid": "76561198138123739", "name": "abukarar", "level": 108, "created": int(time.time() - 12.6 * 31556952),
                       "games": 1219, "minutes": 1220178, "t": time.time(), "avatar": _faces["me"], "friends": [
                           {"sid": "76561198000000001", "name": "Zed", "state": 1, "game": "FINAL FANTASY", "avatar": _faces["zed"]},
                           {"sid": "76561198000000003", "name": "Bo", "state": 3, "game": "", "avatar": _faces["bo"]},
                           {"sid": "76561198000000002", "name": "Amy", "state": 0, "game": ""}]}, f_)
        try:
            w.go(0)
            w.resize(1400, 820)
            yield 200
            w.steam_card_sync()
            w.steam_card_tick()
            yield from until(lambda: w.steam_ses == "ready" and w.platform_col.isVisible())
            c_ = w.steam_card
            assert w.platform_col.isVisible() and "غير مرئي" in c_.state.text() and "الدردشة" in c_.note.text(), (c_.state.text(), c_.note.text())
            assert (c_.pic.level, c_.nm.text()) == ("108", "abukarar"), (c_.pic.level, c_.nm.text())
            assert [x_.text().strip("\u200f") for x_ in c_.nums.values()] == ["12.6 سنة", "1,219", "20,336 س"]
            assert "2 / 3" in c_.fr_n.text() and [n_ for _p, n_ in c_.faces.faces] == ["Zed", "Bo"] and c_.tone is not None, c_.fr_n.text()
            for x_ in list(c_.nums.values()) + [c_.fr_n, c_.state]:
                assert x_.fontMetrics().horizontalAdvance(x_.text()) <= x_.width(), "نص مقصوص في بطاقة Steam: " + x_.text()
            _tab, _x = [], c_.state  # التنقل بلوحة المفاتيح داخل البطاقة بترتيب الظهور
            for _i in range(400):
                _tab += [n_ for n_ in ("state", "sw", "re", "sid", "fr") if getattr(c_, n_) is _x]
                _x = _x.nextInFocusChain()
                if _x is c_.state:
                    break
            assert _tab == ["state", "sw", "re", "sid", "fr"], _tab
            assert c_.state.height() >= 26, "شارة الحالة أقصر من ضعف زاويتها: تُرسم مربعة (%d)" % c_.state.height()
            _r = w.lib_scroll.mapTo(w.home_page, QtCore.QPoint(0, 0)).x()
            assert w.platform_col.x() + w.platform_col.width() <= _r, "البطاقة فوق الألعاب"
            shot(w, "steam-card")
            c_.faces.set_faces([(None, x_) for x_ in "ABC"])
            yield 100
            assert c_.fr_t.x() >= c_.faces.x() + c_.faces.width() and c_.fr_t.width() >= c_.fr_t.sizeHint().width(), "الوجوه فوق «الأصدقاء»"
            w.steam_persona_pick("away")
            yield from until(lambda: "بعيد" in c_.state.text())
            assert _picked == ["away"] and "بعيد" in c_.state.text(), (_picked, c_.state.text())
            _ses[0] = "connecting"
            w.steam_card_tick()
            yield from until(lambda: "الدردشة" not in c_.note.text())
            _ses[0] = "stopped"
            w.steam_card_tick()
            yield from until(lambda: "غير متصل" in c_.note.text())
            shot(w, "steam-card-stopped")
            w.steam_friends_dialog()
            yield 300
            shot(w.steam_dlg, "steam-friends")
            _fr = [b_ for b_ in w.steam_dlg.findChildren(QtWidgets.QPushButton) if b_.objectName() == "cardRow"]
            assert [b_.accessibleName() for b_ in _fr][2] == "Amy، غير متصل" and "FINAL FANTASY" in _fr[0].accessibleName()
            # المحادثة في نافذة من البرنامج: تُفتح مرة، ثم تستلم الصديق التالي دون عملية ثانية
            _sp, _cm, _run = w.web_spawn, [], [False]
            try:
                w.web_ready = lambda ask=True: True
                w.steam_chat_running = lambda: _run[0]
                w.web_spawn = lambda a_, ev_, ex_, flag="": (_cm.append((flag, a_)), _run.__setitem__(0, True))[0]
                w.web_send = lambda pr_, **k_: _cm.append(k_)
                _fr[0].click()
                yield from until(lambda: any(isinstance(x_, dict) and x_.get("cmd") == "open" for x_ in _cm))
                assert _cm[0] == ("--chat", {"persona": 3}) and _cm[-1] == {"cmd": "open", "sid": "76561198000000001"}, _cm
                yield 200
                assert not any(x_.isVisible() and x_.windowTitle() == "أصدقاء Steam" for x_ in app.topLevelWidgets()), "قائمة الأصدقاء بقيت فوق المحادثة"
                w.steam_friends_dialog()
                _fr = [b_ for b_ in w.steam_dlg.findChildren(QtWidgets.QPushButton) if b_.objectName() == "cardRow"]
                _fr[1].click()
                assert _cm[-1]["sid"] == "76561198000000003" and sum(isinstance(x_, tuple) for x_ in _cm) == 1, _cm
                w.steam_chat_event({"state": "ready"})
                assert c_.note.isHidden(), c_.note.text()
                w.steam_persona_pick("online")
                assert _cm[-1] == {"cmd": "persona", "value": 1}, _cm
                w.steam_persona_pick("invisible")  # ستيم يتجاهل مكالمات الأصدقاء في هذه الحالة: نقولها للاعب
                assert "المكالمات" in c_.note.text() and not c_.note.isHidden(), c_.note.text()
                w.steam_persona_pick("online")
                assert c_.note.isHidden(), c_.note.text()
                w.steam_chat_event({"notify": {"id": "0", "title": "Zed", "body": "يتصل بك"}})
                yield 200
                shot(w, "steam-chat-note")
                _run[0] = False
                w.steam_chat_exit(False, 1)
                assert "الدردشة" in c_.note.text()
                # لعبة تعمل عبر ستيم المخفي: إغلاق النافذة يخفيها، وأيقونة البرنامج تعيدها، وبعد اللعبة يُغلق
                _pl0, _go0, _q = sys.platform, app_mod.steamwin_game_open, []
                _close0, _quit0 = w.close, QtWidgets.QApplication.quit
                try:
                    sys.platform, app_mod.steamwin_game_open = "darwin", lambda: True
                    assert w.steam_keeps_app() and w.isHidden() and w.steam_wait_t.isActive()
                    w.steam_wait_state(QtCore.Qt.ApplicationState.ApplicationActive)
                    assert w.isVisible() and not w.steam_wait_t.isActive()
                    assert w.steam_keeps_app()
                    w.steam_wait_tick()
                    app_mod.steamwin_game_open = lambda: False
                    w.close, QtWidgets.QApplication.quit = (lambda: _q.append("close")), (lambda: _q.append("quit"))
                    for _i in range(3):
                        assert not _q
                        w.steam_wait_tick()
                    assert _q == ["close", "quit"], _q
                    assert not w.steam_keeps_app(), "لا لعبة: يُغلق مباشرة"
                finally:
                    sys.platform, app_mod.steamwin_game_open, QtWidgets.QApplication.quit = _pl0, _go0, _quit0
                    w.__dict__.pop("close", None)
                    w.show()
                # اختيار الحالة وفتح البرنامج يصلان الدردشة بلا نافذة (كان لا بد من فتح محادثة حتى تتغير الحالة)
                _sid0 = app_mod.steam_agent_sid
                app_mod.steam_agent_sid = lambda: "76561198138123739"
                try:
                    for _go, _key, _want in ((lambda: w.steam_persona_pick("online"), "online", 1), (w.steam_chat_at_start, "online", 1),
                                             (w.steam_chat_at_start, "invisible", 0)):
                        _run[0], _cm[:] = False, []
                        _per[0] = _key
                        _go()
                        yield 300
                        assert sum(isinstance(x_, tuple) for x_ in _cm) == _want, (_key, _cm)
                        if _want:
                            yield from until(lambda: {"cmd": "load"} in _cm)
                            assert not any(isinstance(x_, dict) and x_.get("cmd") == "open" for x_ in _cm), _cm
                            assert "تتصل" in c_.note.text(), c_.note.text()
                finally:
                    app_mod.steam_agent_sid = _sid0
                    _run[0] = False
            finally:
                for k_ in ("web_ready", "steam_chat_running", "web_spawn", "web_send"):
                    w.__dict__.pop(k_, None)
            w.steam_friends_dialog()
            _fr = [b_ for b_ in w.steam_dlg.findChildren(QtWidgets.QPushButton) if b_.objectName() == "cardRow"]
            w.steam_dlg.findChild(QtWidgets.QLineEdit).setText("am")
            assert _fr[0].isHidden() and not _fr[2].isHidden(), "بحث الأصدقاء لا يعمل"
            w.steam_dlg.close()
            w.platform_chip.click()  # لوحة الحسابات: إخفاء البطاقة وإظهارها، ويُحفظ
            yield 100
            _r = w._glass.rows["steam"]
            assert list(w._glass.rows) == ["steam"] and "1,219 لعبة" in _r.sub.text() and _r.show_.isChecked(), _r.sub.text()
            _r.show_.click()
            assert w.platform_col.isHidden() and app_mod.load_cfg().get("cards_hidden") == ["steam"]
            _r.show_.click()
            assert not w.platform_col.isHidden() and app_mod.load_cfg().get("cards_hidden") == []
            w.platform_chip.click()  # ضغطة ثانية تغلقها
            assert w._glass is None
            assert w.platform_chip.pm is not None, "صورة Steam ليست في زر الحسابات"
            w.resize(960, 640)
            yield 200
            assert w.platform_col.isHidden() and w.platform_chip.isVisible(), "البطاقة تزاحم الألعاب في نافذة ضيقة"
            w.platform_chip.click()
            yield 100
            assert w._glass.rows["steam"].show_.isHidden() and w._glass.cap.isHidden(), "مفتاح بطاقة لا تتسع لها النافذة"
            shot(w, "accounts-narrow")
            w._glass.close_panel()
        finally:
            for k_, v_ in _old.items():
                setattr(app_mod, k_, v_)
            app_mod.steam_profile_forget()
            w.resize(_sz)
            w.steam_card_sync()
        ok("✔ بطاقة حساب Steam: الأرقام والأصدقاء، تغيير الظهور، تنبيه Steam المغلق، والطي")

        state["step"] = "platform base"  # أساس البطاقات: منصة بلا أصدقاء ولا حالة تظهر بما عندها فقط، وبطاقتها تحت بطاقة ستيم
        _sz, _col0, _cards0, _sent = w.size(), w.platform_col, w.platform_cards, []
        _g1 = w.platform_card("gog", "GOG", lambda: _sent.append("re"), lambda: _sent.append("sw"), (("games", "الألعاب"), ("ar", "المعرّبة")))
        _g2 = w.platform_card("epic", "Epic Games", lambda: None, lambda: None, (("games", "الألعاب"),),
                              rows=(w.platform_card_row("users", "صف", lambda: _sent.append("row"), "صف"),))
        _host = w.build_platform_col([_g1, _g2])
        try:
            _names = lambda c_: {x_.objectName() for x_ in c_.findChildren(QtWidgets.QWidget)}  # noqa: E731
            assert not _names(_g1) & {"cardState", "cardSid", "cardRow"} and "cardRow" in _names(_g2), _names(_g1)
            assert list(_g1.nums) == ["games", "ar"]
            w.platform_card_who(_g1, "Moayad", None)
            assert (_g1.nm.text(), _g1.pic.letter, _g1.tone) == ("Moayad", "M", None)
            w.resize(1400, 820)
            yield 200
            w.platform_cards_show({"gog"})
            assert not _host.isHidden() and not _g1.isHidden() and _g2.isHidden()
            w.platform_cards_show(set())
            assert _host.isHidden()
            for x_ in (_g1.re, _g1.sw, _g2.findChild(QtWidgets.QPushButton, "cardRow")):
                x_.click()
            assert _sent == ["re", "sw", "row"], _sent
            _gate, _tst, _synced = threading.Event(), w.toast, []
            w.toast = lambda *a_, **k_: _sent.append(a_)

            def _work():
                _gate.wait(5)
                raise app_mod.StoreError("401")
            w.platform_card_fetch(_g1, _work, lambda: _synced.append(1), True)
            w.platform_card_fetch(_g1, _work, lambda: _synced.append(2), True)  # جلب واحد في الوقت نفسه
            assert not _g1.re.isEnabled()
            _gate.set()
            yield from until(lambda: _synced)
            w.toast = _tst
            assert _synced == [1] and _g1.re.isEnabled() and "انتهى دخول GOG" in _sent[-1][1], (_synced, _sent)
            w.platform_cards_show({"gog", "epic"})
            _host.adjustSize()
            yield 100
            shot(_host, "platform-base")
        finally:
            w.__dict__.pop("toast", None)
            w.platform_col, w.platform_cards = _col0, _cards0
            _host.close()
            _host.deleteLater()
            w.resize(_sz)
            w.steam_card_sync()
        ok("✔ أساس بطاقات المنصات: كل منصة بما عندها فقط")

        state["step"] = "gog card"  # بطاقة GOG بكل حالاتها، وقسمه في الإعدادات، والطي، وزر الحسابات. بلا إنترنت
        _keep = {n_: getattr(app_mod, n_) for n_ in ("store_account", "store_owned", "store_profile_fetch", "store_counts",
                                                     "store_list_time", "store_owned_cached", "store_repair", "store_logout",
                                                     "fetch_media_file")}
        _sz, _info, _acc = w.size(), dict(w.acct_info), {"gog": {"name": "moayad", "id": "7", "avatar": "https://images.test/me.jpg"}}
        _err, _got, _toast0, _said, _opened = [None], [], w.toast, [], []
        _q0 = QtWidgets.QMessageBox.question
        _im = QtGui.QImage(184, 184, QtGui.QImage.Format.Format_RGB32)
        _im.fill(QtGui.QColor("#5B4A86"))
        os.makedirs(os.path.dirname(app_mod.media_file(_acc["gog"]["avatar"])), exist_ok=True)
        assert _im.save(app_mod.media_file(_acc["gog"]["avatar"]), "JPG")

        def _owned(kind, refresh=False, progress=None):
            _got.append(kind)
            if _err[0]:
                raise app_mod.StoreError(_err[0])
            return [{}] * 86
        app_mod.store_account = lambda k_: _acc.get(k_)
        app_mod.store_owned, app_mod.store_profile_fetch = _owned, lambda k_: None
        app_mod.store_counts = lambda ks_: {k_: {"games": 1086, "here": 3, "ar": 2} for k_ in ks_}
        app_mod.store_list_time, app_mod.store_owned_cached = (lambda k_: time.time() - 300), (lambda k_: [{}] * 86)
        app_mod.store_repair = lambda k_: _said.append("repair") or 5
        app_mod.store_logout = lambda k_: _acc.pop(k_, None)
        app_mod.fetch_media_file = lambda u_: None
        w.toast = lambda *a_, **k_: _said.append(a_)
        w.store_link_dialog = lambda k_, manual=False: _opened.append(("enter", k_))
        w.store_login = lambda k_, then=None, swap=False: _opened.append(("swap" if swap else "login", k_))
        w.accounts_check = lambda force=False: None
        _host = None
        try:
            w.go(0)
            w.resize(1400, 820)
            yield 200
            w.acct_info.clear()
            w.store_cards_sync()
            w.store_counts_soon()
            c_ = w.store_cards["gog"]
            yield from until(lambda: w.store_nums.get("gog") and c_.isVisible() and "1,086" in c_.nums["games"].text())
            assert w.steam_card.isHidden() and w.platform_chip.isVisible() and "GOG" in w.platform_chip.toolTip(), w.platform_chip.toolTip()
            assert c_.nm.text() == "moayad" and c_.tone is not None and "5" in c_.sub.text(), c_.sub.text()
            w.store_card_fetch("gog", True)
            yield from until(lambda: "متصل" == c_.state.text())
            assert _got == ["gog"] and c_.note.isHidden() and c_.again.isHidden()
            for x_ in list(c_.nums.values()) + [c_.state, c_.sub]:
                assert x_.fontMetrics().horizontalAdvance(x_.text()) <= x_.width(), "نص مقصوص في بطاقة GOG: " + x_.text()
            shot(w, "gog-card")
            _err[0] = "timeout"  # بلا إنترنت: يقول ذلك، ويعيد المحاولة وحده بعد دقيقتين لا قبلها
            w.store_card_fetch("gog")
            yield from until(lambda: c_.state.text() == "لا اتصال")
            assert "نعيد المحاولة" in c_.note.text() and c_.again.isHidden() and not _said, _said
            _n = len(_got)
            w.store_cards_tick()
            assert len(_got) == _n and not c_.fetching
            w._store_try["gog"], _err[0] = 0, "انتهت جلسة GOG. ادخل من جديد."
            w.store_cards_tick()
            yield from until(lambda: c_.state.text() == "انتهت الجلسة")
            assert c_.again.isVisible() and "كالمعتاد" in c_.note.text()
            shot(w, "gog-card-ended")
            w._store_try["gog"], _n = 0, len(_got)
            w.store_cards_tick()  # انتهت الجلسة: لا محاولات بلا فائدة
            assert len(_got) == _n and not c_.fetching
            c_.again.click()
            assert _opened == [("enter", "gog")], _opened
            c_.fold.click()  # مطوية: سطر واحد يبقى فيه التنبيه
            yield 100
            assert c_.body.isHidden() and c_.tools.isHidden() and c_.short.text() == "انتهت الجلسة" and c_.height() < 70, c_.height()
            assert app_mod.load_cfg().get("cards_folded") == ["gog"]
            shot(w, "gog-card-folded")
            c_.fold.click()
            assert not c_.body.isHidden() and app_mod.load_cfg().get("cards_folded") == []
            assert [x_[2] for x_ in w.platform_chip.arcs()] == ["bad"] and w.platform_chip.pm is not None, w.platform_chip.arcs()
            _acc["steam"] = {"name": "abukarar", "id": "1"}  # بطاقتان: الزر يجمع شعاريهما، والعمود يُمرَّر في نافذة قصيرة
            w.steam_card_fetch = lambda asked=False: None
            w.steam_card_sync()
            w.store_cards_sync()
            yield 100
            assert w.steam_card.isVisible() and c_.isVisible() and c_.y() > w.steam_card.y() + w.steam_card.height() - 1
            _w1, _a = w.platform_chip.width(), w.platform_chip.arcs()
            assert _w1 == 46 and len(_a) == 2 and "يحتاج دخولاً: GOG" in w.platform_chip.toolTip(), (_w1, w.platform_chip.toolTip())
            shot(w, "two-cards")
            _acc.update(epic={"name": "Moayad E", "id": "e"}, itch={"name": "mo", "id": 5}, amazon={"name": "Mo", "id": "a"})
            w.acct_info.update(steam=("ok", "abukarar"), epic=("ok", ""), itch=("net", None))
            w._store_try.update(dict.fromkeys(("epic", "itch", "amazon"), time.time()))  # وإلا أعاد مؤقت البرنامج المحاولة أثناء الانتظار فتغيّر الحال
            w.store_counts_soon()
            w.store_cards_sync()
            w.store_cards_tick()
            yield from until(lambda: w.store_nums.get("amazon"))
            w.platform_chip.click()
            yield 200
            _g = w._glass
            assert list(_g.rows) == ["steam", "gog", "epic", "itch", "amazon"] and w.platform_chip.width() == _w1
            assert [x_[2] for x_ in w.platform_chip.arcs()] == ["accent", "bad", "accent", "muted", "muted"], w.platform_chip.arcs()
            assert [x_.enter.isVisible() for x_ in _g.rows.values()] == [False, True, False, False, False]
            assert [x_.state.text() for x_ in _g.rows.values() if x_.state.isVisible()] == ["متصل", "متصل", "لا اتصال", "جارٍ التحقق"]
            assert _g.geometry().bottom() < w.centralWidget().height() and w.focusWidget() is _g.rows["steam"].open_, (_g.geometry(), w.focusWidget())
            for x_ in _g.rows.values():
                for y_ in (x_.state, x_.enter):
                    assert y_.isHidden() or y_.width() >= y_.sizeHint().width(), "نص مقصوص في لوحة الحسابات: " + y_.text()
            shot(w, "accounts-panel")
            _g.rows["epic"].show_.click()  # بطاقة واحدة تختفي، والبقية كما هي
            assert w.store_cards["epic"].isHidden() and c_.isVisible() and app_mod.load_cfg().get("cards_hidden") == ["epic"]
            _g.rows["epic"].show_.click()
            w.acct_info["itch"] = ("ok", "mo")  # يتحدث وهي مفتوحة
            w.store_cards_sync()
            yield 50
            assert _g.rows["itch"].state.text() == "متصل"
            _n = len(_opened)
            _g.rows["gog"].enter.click()
            assert _opened[_n:] == [("enter", "gog")] and _g.isHidden(), _opened
            del _opened[_n:]
            for k_ in ("steam", "itch"):  # السطر يفتح قائمة حسابه تحت الزر
                w.platform_chip.click()
                w._glass.rows[k_].open_.click()
                _m = QtWidgets.QApplication.activePopupWidget()
                assert isinstance(_m, QtWidgets.QMenu) and any("إعدادات" in a_.text() for a_ in _m.actions()), k_
                _m.close()
            _said.clear()
            w.owned_refresh = lambda: _said.append("refresh")
            w.platform_chip.click()
            w._glass.again.click()
            w.__dict__.pop("owned_refresh")
            assert _said == ["refresh"] and w._glass.isVisible()
            _said.clear()
            for k_ in ("epic", "itch", "amazon"):
                del _acc[k_]
                w.acct_info.pop(k_, None)
            w.store_cards_sync()
            yield 50
            try:
                _open = w._glass.isVisible()
            except RuntimeError:
                _open = False
            assert not _open, "اللوحة باقية بحسابات خرجت"
            w.resize(1200, 620)
            yield 200
            assert w.height() <= 640 and w.platform_col.verticalScrollBar().maximum() > 0, (w.height(), "البطاقات تمدّ النافذة")
            _r = w.lib_scroll.mapTo(w.home_page, QtCore.QPoint(0, 0)).x()
            assert w.platform_col.x() + w.platform_col.width() <= _r and c_.width() == 300
            shot(w, "two-cards-short")
            w.resize(1400, 820)
            del _acc["steam"]
            w.steam_card_sync()
            w.store_cards_sync()
            yield 200
            _acc["epic"], _n = {"name": "Moayad E", "id": "e1"}, len(_got)  # بطاقة Epic: بلا صورة، ولا تُجلب بلا توقف بسببها
            w.store_counts_soon()
            w.store_cards_sync()
            e_ = w.store_cards["epic"]
            yield from until(lambda: e_.isVisible() and "1,086" in e_.nums["games"].text())
            assert e_.isVisible() and e_.nm.text() == "Moayad E" and e_.pic.letter == "M" and e_.y() > c_.y(), e_.nm.text()
            w._store_try["epic"] = 0
            w.store_cards_tick()
            assert not e_.fetching and "epic" not in _got[_n:], _got
            shot(w, "epic-card")
            w.acct_info["epic"] = ("bad", None)
            w.store_cards_sync()
            assert e_.again.isVisible() and "لتنزيل الألعاب" in e_.note.text()
            for t_ in w.STORE_CARD_STATE.values():
                e_.state.setText(t_[0])
                yield from until(lambda: e_.state.width() >= e_.state.sizeHint().width())   # Mac الفحص البطيء يرتّب بعد أكثر من 50 مللي ثانية
                assert e_.state.width() >= e_.state.sizeHint().width(), ("حالة مقصوصة في بطاقة Epic: " + t_[0], e_.state.width(), e_.state.sizeHint().width())
            w.store_cards_sync()
            w.acct_info["epic"] = ("ok", "Moayad E")
            _eh = QtWidgets.QWidget()
            _ev, _e0 = QtWidgets.QVBoxLayout(_eh), w.store_set["epic"]
            for x_ in w.platform_section("epic"):
                _ev.addWidget(x_)
            _ev.addStretch(1)
            w.store_settings_load()
            _eh.resize(640, 620)
            _eh.show()
            yield 100
            _es = w.store_set["epic"]
            assert "Moayad E" in _es.acc.text() and _es.swap.isVisible() and _es.fix.isVisible(), _es.acc.text()
            assert not hasattr(_es, "lang") and _es.cloud.isChecked(), "خيار من GOG في قسم Epic، أو بلا حفظ سحابي"
            assert _es.where.isVisible() and "Epic" in _es.where.text(), _es.where.text()
            shot(_eh, "epic-settings")
            w.store_set["epic"] = _e0
            _eh.close()
            _eh.deleteLater()
            del _acc["epic"]
            w.store_cards_sync()
            yield 100
            assert e_.isHidden() and c_.isVisible()
            _acc["itch"] = {"name": "Mo A", "username": "mo", "id": 5, "avatar": "", "url": "https://mo.itch.io"}  # بطاقة itch.io
            w.store_counts_soon()
            w.store_cards_sync()
            i_ = w.store_cards["itch"]
            yield from until(lambda: i_.isVisible() and "1,086" in i_.nums["games"].text())
            assert i_.nm.text() == "Mo A" and i_.pic.letter == "M" and "itch.io" in w.platform_chip.toolTip(), i_.nm.text()
            _e0, _err[0], _n = _err[0], None, len(_got)
            w.store_card_fetch("itch", True)
            yield from until(lambda: "itch" in _got[_n:] and not i_.fetching and i_.state.text() == "متصل")
            _err[0] = _e0
            shot(w, "itch-card")
            _pages, _pm = [], w.platform_account_menu
            w.platform_account_menu = lambda c_, page, at=None, first=None: _pages.append(page)
            for k_ in ("itch", "gog"):
                w.store_card_menu(k_)
            w.platform_account_menu = _pm
            assert [x_[1] for x_ in _pages] == ["https://mo.itch.io", "https://www.gog.com/u/moayad"], _pages
            _ih = QtWidgets.QWidget()
            _iv, _i0 = QtWidgets.QVBoxLayout(_ih), w.store_set["itch"]
            for x_ in w.platform_section("itch"):
                _iv.addWidget(x_)
            _iv.addStretch(1)
            w.store_settings_load()
            _ih.resize(640, 480)
            _ih.show()
            yield 100
            _is = w.store_set["itch"]
            assert "Mo A" in _is.acc.text() and _is.swap.isVisible() and _is.fix.isVisible() and _is.where.isVisible(), _is.acc.text()
            assert not hasattr(_is, "cloud") and not hasattr(_is, "lang"), "itch.io بلا حفظ سحابي ولا لغة: لا يظهر لهما خيار"
            shot(_ih, "itch-settings")
            w.platform_account_swap("itch")
            assert _opened[-1] == ("swap", "itch") and "itch" in _acc, "تبديل الحساب أخرج الحالي قبل الدخول بالآخر"
            w.store_set["itch"] = _i0
            _ih.close()
            _ih.deleteLater()
            del _acc["itch"]
            w.store_cards_sync()
            w.platform_account_swap("gog")
            assert _opened[-1] == ("swap", "gog") and "gog" in _acc, "تبديل الحساب أخرج الحالي قبل الدخول بالآخر"
            _host = QtWidgets.QWidget()
            _hv = QtWidgets.QVBoxLayout(_host)
            _s0 = w.store_set["gog"]
            for x_ in w.platform_section("gog"):
                _hv.addWidget(x_)
            _hv.addStretch(1)
            w.store_settings_load()
            _host.resize(640, 620)
            _host.show()
            yield 100
            _s = w.store_set["gog"]
            assert "انتهت الجلسة" in _s.acc.text() and _s.enter.isVisible() and not _s.swap.isVisible(), _s.acc.text()
            w.acct_info["gog"] = ("ok", "moayad")
            w.store_settings_load()
            yield 100
            assert "86 لعبة" in _s.acc.text() and _s.swap.isVisible() and _s.out.isVisible() and not _s.enter.isVisible(), _s.acc.text()
            shot(_host, "gog-settings")
            _s.lang.setCurrentIndex(_s.lang.findData("fr"))
            assert app_mod.load_cfg().get("gog_lang") == "fr"
            _s.lang.setCurrentIndex(0)
            _dir = os.path.join(os.path.expanduser("~"), "OtherDisk")
            os.makedirs(_dir, exist_ok=True)
            _gd = QtWidgets.QFileDialog.getExistingDirectory
            QtWidgets.QFileDialog.getExistingDirectory = staticmethod(lambda *a_, **k_: _dir)
            w.store_root_pick("gog")
            QtWidgets.QFileDialog.getExistingDirectory = _gd
            assert w.install_root_last("gog") == os.path.abspath(_dir) and os.path.basename(_dir) in _s.where.text(), _s.where.text()
            QtWidgets.QMessageBox.question = lambda *a_, **k_: QtWidgets.QMessageBox.StandardButton.Yes
            _err[0] = None
            _s.fix.click()
            yield from until(lambda: any(isinstance(x_, tuple) and "أُصلحت" in x_[0] for x_ in _said))
            assert "repair" in _said and _s.fix.isEnabled()
            yield from until(lambda: not c_.fetching)
            _s.out.click()  # بلا حساب: لا بطاقة ولا خيارات، صف الدخول وحده
            yield 100
            assert "gog" not in _acc and c_.isHidden() and w.platform_chip.isHidden()
            assert _s.enter.isVisible() and not _s.out.isVisible() and all(g_.isHidden() for g_ in _s.more)
            w.store_set["gog"] = _s0
        finally:
            for k_, v_ in _keep.items():
                setattr(app_mod, k_, v_)
            QtWidgets.QMessageBox.question = _q0
            for k_ in ("toast", "store_link_dialog", "store_login", "accounts_check", "steam_card_fetch"):
                w.__dict__.pop(k_, None)
            w.toast = _toast0
            _c = app_mod.load_cfg()
            for k_ in ("install_last", "install_roots", "gog_lang", "cards_folded", "cards_hidden"):
                _c.pop(k_, None)
            app_mod.save_cfg(_c)
            w.acct_info.clear()
            w.acct_info.update(_info)
            if _host is not None:
                _host.close()
                _host.deleteLater()
            w.resize(_sz)
            w.steam_card_sync()
            w.store_cards_sync()
        ok("✔ بطاقات GOG وEpic Games وitch.io وأقسامها في الإعدادات: الحالات الثلاث، والطي، وتبديل الحساب، والإصلاح، والخروج")

        state["step"] = "free games"  # «مجانية الآن»: القائمة، وصفحة المتجر، وما يحدث بعد إغلاقها. بقائمة وهمية، وما كان سيُفتح في المتصفح
        _keep = {n_: getattr(app_mod, n_) for n_ in ("epic_free_games", "store_account", "store_owned", "store_all")}
        _sz, _acc, _fail, _calls, _sp, _said = w.size(), {}, [True], [], [], []
        _im = QtGui.QImage(1280, 720, QtGui.QImage.Format.Format_RGB32)
        _im.fill(QtGui.QColor("#35506B"))
        os.makedirs(os.path.dirname(app_mod.media_file("https://images.test/free.png")), exist_ok=True)
        assert _im.save(app_mod.media_file("https://images.test/free.png"), "PNG")

        def _fg(i_, t_, left_):
            return {"shop": "epic", "key": "epic-free:%d" % i_, "id": str(i_), "ns": "n%d" % i_, "title": t_, "dev": "", "free": True,
                    "url": "https://store.epicgames.com/p/g%d" % i_, "image": "https://images.test/free.png", "hero": "", "tall": "",
                    "short": "لعبة تعاونية لأربعة لاعبين.", "until": time.time() + left_}

        def _free():
            _calls.append(1)
            if _fail[0]:
                raise OSError("net")
            return [_fg(1, "PAYDAY 3", 5 * 86400), _fg(2, "Second", 7300)]
        app_mod.epic_free_games = _free
        app_mod.store_account = lambda k_: _acc.get(k_)
        _mine = {"key": "epic:App", "store": "epic", "id": "App", "ns": "n1", "title": "PAYDAY 3", "image": "", "works": ["windows"]}
        app_mod.store_all = lambda *a_: [dict(_mine)] if _acc.get("got") else []
        app_mod.store_owned = lambda k_, refresh=False, progress=None: _calls.append(k_) or []
        w.open_url = _sp.append
        _pr = []  # قراءة صفحة Amazon: عملية وهمية
        w.web_ready = lambda ask=True: True
        w.web_spawn = lambda args, on_event, on_exit, safe=False, flag="--web": _pr.append((args, on_event, on_exit, flag))
        w.prime_at = 0
        w.accounts_check = lambda force=False: None
        w.toast = lambda *a_, **k_: _said.append(a_) if "لك" in a_[0] else None  # إشعارات غيرها قد تصل أثناءه
        try:
            w.resize(1400, 820)
            w.shop_switch_to("free")
            yield from until(lambda: w.free_retry.isVisible())
            assert w.pages.currentIndex() == app_mod.PAGE_FREE and w.shop_bar_top.isVisible() and "تعذر" in w.free_msg.text(), w.free_msg.text()
            assert w.navs[w.nav_page.index(7)].isChecked() and w.free_login.isVisible()
            _fail[0] = False
            w.free_retry.click()
            yield from until(lambda: w.free_hero is not None)
            yield 300
            _h = w.free_hero
            assert _h.isVisible() and _h.g["title"] == "PAYDAY 3" and _h.buy.text() == "احصل عليها" and not _h.more.isVisible(), _h.buy.text()
            assert len(_h.thumbs) == 2 and not w.free_msg.isVisible() and not w.free_retry.isVisible()
            shot(w, "free-now")
            w.go(0)
            w.go(app_mod.PAGE_FREE)  # محفوظة نصف ساعة
            yield 100
            assert len(_calls) == 2 and w.free_hero is _h and w.shop_seg.btns["free"].isChecked(), _calls
            def _back():  # رجع إلى البرنامج بعد المتصفح
                w.free_claimed["at"] -= 9
                app.applicationStateChanged.emit(QtCore.Qt.ApplicationState.ApplicationActive)
            _h.buy.click()
            assert _sp == ["https://store.epicgames.com/p/g1"] and "PAYDAY 3" in w.free_sub.text(), (_sp, w.free_sub.text())
            shot(w, "free-now-wait")
            _back()  # بلا حساب مرتبط: لا ادعاء
            assert not _said and "epic" not in _calls
            _acc["epic"] = {"name": "Mo", "id": "e"}
            app.applicationStateChanged.emit(QtCore.Qt.ApplicationState.ApplicationActive)  # قبل 5 ثوانٍ: هو فتح المتصفح نفسه
            _back()  # لم يؤكد بعد: القائمة بلا اللعبة، فلا «صارت لك»، والانتظار باقٍ
            yield from until(lambda: "epic" in _calls and not w.free_claimed["busy"])
            assert not _said and _h.buy.text() == "احصل عليها" and "PAYDAY 3" in w.free_sub.text(), _said
            _acc["got"] = {"id": 1}
            w.free_games = [dict(g_) for g_ in w.free_games]  # تجددت القائمة أثناء الانتظار
            w.free_render()
            _back()
            yield from until(lambda: _said)
            assert "PAYDAY 3" in _said[0][0] and w.free_hero.buy.text() == "تنزيل وتثبيت" and not w.free_login.isVisible(), _said
            assert w.free_claimed is None and "متصفحك" not in w.free_sub.text()
            app.applicationStateChanged.emit(QtCore.Qt.ApplicationState.ApplicationActive)  # لا شيء ينتظر
            yield 100
            assert len(_said) == 1 and _calls.count("epic") == 2, (_said, _calls)
            assert len(_pr) == 1 and _pr[0][3] == "--read" and _pr[0][0]["url"] == app_mod.PRIME_PAGE and w.prime_row is None, _pr
            _pr[0][2](False, 0)  # لم تُقرأ: يبقى زر الصفحة، ولا محاولة ثانية فوراً
            w.free_load()
            assert w.prime_row is None and "صفحة Amazon" in w.prime_sub.text() and len(_pr) == 1, w.prime_sub.text()
            w.prime_at = 0
            w.free_load()
            _u = "https://luna.amazon.com/claims/%s/dp/amzn1.pg.item.%d"
            _pr[1][1]({"text": json.dumps([{"t": t_, "u": _u % (s_, i_), "i": "https://images.test/free.png"} for i_, (t_, s_) in enumerate((
                ("Construction Simulator 3", "cs-gog"), ("Payday 3", "pd-epic"), ("Bloodshed", "b-epic"), ("Arcadia", "arcadia"), ("WarBreeds", "wb-gog")))])})
            _pr[1][2](False, 1)
            yield 200
            _pc = w.prime_row.cards
            assert [(c_.get.text(), c_.code.isHidden()) for c_ in _pc] == [("احصل عليها", False), ("تنزيل وتثبيت", True), ("احصل عليها", True),
                                                                         ("احصل عليها", True), ("احصل عليها", False)], [c_.get.text() for c_ in _pc]
            w.resize(1400, 1300)
            yield 300
            assert all(c_.isVisible() and c_.get.geometry().top() >= c_.card.geometry().bottom() for c_ in _pc)
            shot(w, "free-now-prime")
            _pc[0].get.click()
            assert _sp[-1] == _u % ("cs-gog", 0) and "Construction" in w.prime_sub.text() and "Construction" not in w.free_sub.text()
            _pc[0].code.click()
            assert _sp[-1] == app_mod.GOG_REDEEM
            _acc["gog"] = {"name": "Mo"}
            app_mod.store_all = lambda *a_: [dict(_mine), dict(_mine, key="gog:7", store="gog", id="7", title="Construction Simulator 3")]
            _back()
            yield from until(lambda: len(_said) == 2)
            assert "gog" in _calls and "Construction" in _said[1][0] and _pc[0].code.isHidden() and _pc[0].get.text() == "تنزيل وتثبيت", _said
            w.resize(960, 640)
            yield 200
            shot(w, "free-now-mine")
            w.free_games[1]["until"] = 1  # انتهى وقتها وهي معروضة
            w.free_sync()
            assert [x_["title"] for x_ in w.free_hero.games] == ["PAYDAY 3"]
            w.shop_seg.btns["free"].click()
            w.go_back()
            assert w.pages.currentIndex() == 0
        finally:
            for k_, v_ in _keep.items():
                setattr(app_mod, k_, v_)
            for k_ in ("open_url", "accounts_check", "toast", "web_ready", "web_spawn"):
                w.__dict__.pop(k_, None)
            w.free_at, w.free_games, w.prime_games = 0, [], []
            w.free_render()
            w.stores_populate()
            w.resize(_sz)
            w.go(0)
        ok("✔ «مجانية الآن»: القائمة وما في الحساب منها، وصفحة المتجر، ولا ادعاء قبل أن تظهر في القائمة")

        state["step"] = "store login"  # نافذة الدخول إلى GOG وEpic بكل حالاتها، بصفحة منصة وهمية
        _sp = []  # ما يصل لعملية الصفحة: الرأس وأيقوناته، وانهيار أول مرة يعيدها بالوضع الآمن
        w.web_spawn = lambda args, on_event, on_exit, safe=False: _sp.append((args, on_event, on_exit, safe)) or len(_sp)
        _ends = []
        _ws = w.web_login_page("gog", _ends.append, _ends.append, lambda: _ends.append("ready"), "سبب")
        _hd = _sp[0][0]["head"]
        assert _hd["name"] == "GOG" and _hd["why"] == "سبب" and all("<path" in x_ for x_ in (_hd["logo"], *_hd["icons"].values())), _hd
        _sp[0][1]({"ready": True})
        _sp[0][2](True, 0)
        assert _sp[1][3] and _ws["pr"] == 2 and _ends == ["ready"], (_sp, _ends)
        _sp[1][1]({"result": {"net": True}})
        _sp[1][2](False, 1)
        w.web_login_page("itch", _ends.append, _ends.append)
        _sp[2][1]({"result": {"kind": "itch", "key": "k"}})
        assert _ends == ["ready", "net", {"kind": "itch", "key": "k"}] and _sp[2][0]["net_end"], _ends
        assert _sp[2][0]["head"]["name"] == "itch.io" and not _sp[2][0]["fresh"]
        w.__dict__.pop("web_spawn")
        _keep = {k_: getattr(app_mod, k_) for k_ in ("gog_login", "epic_login", "ItchAuth", "store_owned", "store_account")}
        _pg, _raised, _said, _err = [], [], [], [None]
        w.web_login_page = lambda kind, res, end, ready=None, why="", fresh=False, url=None: _pg.append(
            {"kind": kind, "url": url, "res": res, "end": end, "ready": ready, "why": why, "pr": None}) or _pg[-1]
        w.web_ready = lambda ask=True: True
        w.web_send = lambda pr, **c_: _raised.append(c_)
        w.accounts_after_link = lambda: _said.append("sync")
        w.open_url = lambda u_: _said.append(u_)
        w.toast = lambda *a_, **k_: _said.append(a_)
        _go = threading.Event()

        def _login(_x):
            if _err[0]:
                raise _err[0]
            return {"name": "moayad"}

        def _owned(kind, refresh=False, progress=None):
            progress(48, 86)
            _go.wait(10)
            if _err[0]:
                raise _err[0]
            return [{}] * 86
        app_mod.gog_login = app_mod.epic_login = _login
        app_mod.store_owned = _owned
        app_mod.store_account = lambda k_: {"name": "moayad"} if k_ == "gog" else None

        _aus = []

        class _Auth:  # itch.io وهمي
            def __init__(self, on_done):
                _aus.append(self)
                self.on_done, self.url, self.codes, self.closed = on_done, "https://itch.test/%d" % len(_aus), [], False

            def login(self, code):
                self.codes.append(code)
                return _login(code)

            def close(self):
                self.closed = True
        app_mod.ItchAuth = _Auth

        def _st():
            s_ = w._store_login
            return s_ and (s_["phase"], s_["dlg"].isVisible(), " ".join(x_.text() for x_ in s_["dlg"].findChildren(QtWidgets.QLabel)))

        def _btn(name):
            return next(b_ for b_ in w._store_login["dlg"].findChildren(QtWidgets.QPushButton) if b_.objectName() == name)
        try:
            w.acct_info["gog"] = ("bad", None)
            w.store_link_dialog("gog")
            assert _st()[:2] == ("open", True) and "انتهت جلسة GOG" in _pg[-1]["why"], (_st(), _pg)
            shot(w._store_login["dlg"], "login-open")
            _pg[-1]["ready"]()
            assert _st()[:2] == ("page", False), _st()  # نافذة واحدة أمام اللاعب
            w.store_link_dialog("gog")  # ضغطة ثانية تُظهر الصفحة المفتوحة، لا تفتح أخرى
            assert len(_pg) == 1 and _raised == [{"cmd": "raise"}], (_pg, _raised)
            _pg[-1]["res"]({"kind": "gog", "url": "u"})
            yield from until(lambda: "48" in _st()[2])
            assert _st()[:2] == ("link", True), _st()
            shot(w._store_login["dlg"], "login-link")
            _go.set()
            yield from until(lambda: _st()[0] == "done")
            assert "86 لعبة" in _st()[2] and "اتصل حساب moayad" in _st()[2] and "sync" in _said, (_st(), _said)
            shot(w._store_login["dlg"], "login-done")
            w._store_login["dlg"].reject()
            assert w._store_login is None

            w.acct_info.pop("gog", None)
            for _e, _t in ((OSError("offline"), "لم نصل إلى GOG"), (app_mod.StoreError("x", http=503), "لا يستجيب"),
                           (app_mod.StoreError("x", http=400), "لم يقبل GOG")):
                _err[0] = _e
                w.store_login("gog")
                assert _pg[-1]["why"] == ""
                _pg[-1]["ready"]()
                _pg[-1]["res"]({"kind": "gog", "url": "u"})
                yield from until(lambda: _st()[0] == "fail")
                assert _t in _st()[2] and _st()[1], _st()
                shot(w._store_login["dlg"], "login-fail-%s" % getattr(_e, "http", 0))
                _n = len(_pg)
                _btn("accent").click()  # حاول من جديد
                assert len(_pg) == _n + 1 and _st()[0] == "open"
                _pg[-1]["end"]("net")
                assert "لم نصل" in _st()[2]
                _btn("pillBtn").click()
                assert w._store_login is None

            _err[0] = app_mod.StoreError("x", http=400, code="errors.com.epicgames.oauth.corrective_action_required",
                                         url="https://www.epicgames.com/id/step")
            w.store_login("epic")
            _pg[-1]["ready"]()
            _pg[-1]["res"]({"kind": "epic", "text": "t"})
            yield from until(lambda: _st()[0] == "step")
            shot(w._store_login["dlg"], "login-epic-step")
            _btn("accent").click()
            assert _said[-1] == "https://www.epicgames.com/id/step" and _btn("accent").text() == "أكملتها، تابع", _said
            _err[0] = None
            _btn("accent").click()
            _pg[-1]["ready"]()
            _go.clear()
            _pg[-1]["res"]({"kind": "epic", "text": "t"})
            yield from until(lambda: "48" in _st()[2])
            _btn("pillBtn").click()  # أكمل في الخلفية: إشعار حين يكتمل
            _go.set()
            yield from until(lambda: w._store_login is None)
            assert _said[-1][0] == "اتصل حساب moayad", _said

            w.store_link_dialog("itch")  # itch.io بالنافذة نفسها
            assert _pg[-1]["kind"] == "itch" and _st()[0] == "open" and "itch.io" in _st()[2], _st()
            _pg[-1]["ready"]()
            _au = _aus[-1]
            assert _pg[-1]["url"] == "https://itch.test/1"
            threading.Thread(target=lambda: _au.on_done("c1", "")).start()  # من خيط الخادم كما في الحقيقة
            yield from until(lambda: _st()[0] == "done")
            _pg[-1]["end"](False)  # نافذة الصفحة أُغلقت بعد الرمز: لا تلغي الدخول
            assert _st()[0] == "done" and _au.codes == ["c1"], (_st(), _au.codes)
            shot(w._store_login["dlg"], "login-itch")
            w._store_login["dlg"].reject()
            assert _au.closed
            w.store_login("itch")
            _aus[-1].on_done("", "access_denied")  # رفض الموافقة بنفسه: لا رسالة خطأ
            yield from until(lambda: w._store_login is None)
            w.store_login("itch")
            _pg[-1]["end"](True)  # المتصفح المدمج توقف: يكمل من متصفح الجهاز بلا مفتاح ولا لصق
            assert _btn("accent").text() == "ادخل من متصفحك"
            _btn("accent").click()
            assert _st()[0] == "browser" and _said[-1] == _aus[-1].url and _aus[-2].closed, (_st(), _said[-1])
            shot(w._store_login["dlg"], "login-itch-browser")
            _aus[-1].on_done("c2", "")
            yield from until(lambda: _st()[0] == "done")
            w._store_login["dlg"].reject()
            w.web_ready = lambda ask=True: False  # بلا متصفح مدمج: متصفح الجهاز مباشرة، ولا يُطلب تثبيته
            _n = len(_pg)
            w.store_login("itch")
            assert _st()[0] == "browser" and len(_pg) == _n, _st()
            _btn("pillBtn").click()
            assert w._store_login is None
            w.web_ready = lambda ask=True: True

            w.store_login("epic")
            _pg[-1]["ready"]()
            _pg[-1]["end"](False)  # أغلق الصفحة بنفسه: لا رسالة
            assert w._store_login is None
            _then = []
            w.store_login("gog", then=lambda: _then.append(1))
            assert "انتهت جلسة" in _pg[-1]["why"]
            _pg[-1]["res"]({"kind": "gog", "url": "u"})
            yield from until(lambda: _then)
            assert w._store_login is None
            _dlk = app_mod.dl_load  # «أعد المحاولة» لتنزيل أوقفته جلسة منتهية: الدخول أولاً
            app_mod.dl_load = lambda: {"gog:9": {"store": "gog", "status": "error", "err": "انتهت جلسة GOG. ادخل من جديد."}}
            w.store_login = lambda kind, then=None: _then.append((kind, bool(then)))
            w.acct_info.clear()
            try:
                w.dl_resume("gog:9")
            finally:
                app_mod.dl_load = _dlk
                w.__dict__.pop("store_login")
            assert _then[-1] == ("gog", True), _then
        finally:
            for k_ in ("web_login_page", "web_ready", "web_send", "accounts_after_link", "open_url", "toast"):
                w.__dict__.pop(k_, None)
            for k_, f_ in _keep.items():
                setattr(app_mod, k_, f_)
            w.acct_info.clear()
        ok("✔ الدخول إلى GOG وEpic Games وitch.io: ينتظر، يجلب، نجح، فشل وسببه، خطوة Epic، وإكمال ما توقف")

        state["step"] = "not installed in library"  # ألعاب الحسابات غير المثبتة داخل المكتبة
        _old = {k_: getattr(app_mod, k_) for k_ in ("store_all", "store_account", "shop_detail")}
        _g = lambda st_, i_, t_, **k_: dict({"key": "%s:%s" % (st_, i_), "store": st_, "id": i_, "title": t_, "url": "https://x/" + i_,  # noqa: E731
                                             "image": "", "works": ["windows"], "path": None, "in_lib": False, "entry": None}, **k_)
        app_mod.store_account = lambda k_: {"name": "x", "id": "1"} if k_ in ("steam", "gog") else None
        app_mod.store_all = lambda *a_: [_g("steam", "1", "Zelda-like", last_played=5), _g("steam", "2", "Alpha", last_played=9),
                                         _g("gog", "3", "Beta"), _g("steam", "4", "Here", path=renpy, in_lib=True)]
        app_mod.shop_detail = lambda g_: dict(g_, desc="A town.", shots=[], tags=[])
        try:
            w.go(0)
            w.stores_populate()
            yield 200
            assert w.lib_seg.btns["not"].isVisible() and w.owned_rb.isHidden()
            w.lib_seg.btns["not"].toggle()  # كما يفعل VoiceOver: قلب الزر بلا نقرة
            _names = lambda: [c_.name for c_ in w.lib_cards.values() if type(c_).__name__ == "OwnedCard"]  # noqa: E731
            yield from until(lambda: len(_names()) == 3)
            assert _names() == ["Alpha", "Zelda-like", "Beta"], _names()
            assert renpy not in w.lib_cards and "3 ألعاب" in w.lib_count.text(), w.lib_count.text()
            assert set(w.source_tabs) == {"all", "Steam", "GOG"}, list(w.source_tabs)
            shot(w, "library-not-installed")
            w.lib_source_set("GOG")
            yield from until(lambda: _names() == ["Beta"])
            assert _names() == ["Beta"], _names()
            w.lib_source_set("all")
            w.lib_search.setText("zel")
            yield from until(lambda: _names() == ["Zelda-like"])
            assert _names() == ["Zelda-like"], _names()
            w.lib_search.clear()
            yield from until(lambda: len(_names()) == 3)
            yield 100
            _og = w.grids[0]
            _or = _og.visualItemRect(_og.item(0))
            QTest.mouseClick(_og.viewport(), Qt.MouseButton.LeftButton,
                             pos=_og.dele.art_rect(_or).topLeft() + QtCore.QPoint(20, 20))  # ضغطة واحدة تفتحها
            yield from until(lambda: w.pages.currentIndex() == 8)
            assert w.pages.currentIndex() == 8 and w.shop_game == "steam:2" and w.shop_go.isVisible(), w.shop_game
            assert "Steam" in w.shop_go.text() or "Windows" in w.shop_go.text(), w.shop_go.text()
            w.go_back()
            assert w.pages.currentIndex() == 0
            assert app_mod.load_cfg().get("lib_filter") != "not", "المكتبة ستفتح على غير المثبتة"
            w.lib_filter_set("all")
            yield from until(lambda: renpy in w.lib_cards)
            assert w.owned_rb.isHidden() and renpy in w.lib_cards, "الألعاب المثبتة لم تعد"
        finally:
            for k_, v_ in _old.items():
                setattr(app_mod, k_, v_)
            w.lib_filter = "all"
            w.stores_populate()
            w.refresh_library()
        yield 300
        assert w.lib_seg.btns["not"].isHidden(), "«غير مثبتة» ظاهرة بلا حساب مرتبط"
        ok("✔ المكتبة: ألعاب الحسابات غير المثبتة ببحثها ومصادرها، وصفحة اللعبة قبل التنزيل")

        state["step"] = "downloads in library"  # ما يتنزّل يظهر بطاقةً في المكتبة، وصفحته فيها شريطه
        def _dlj(k_, st_, **kw_):
            return dict({"key": k_, "store": "itch", "id": 995, "title": "Smoke Card", "image": None, "url": "https://x.itch.io/y",
                         "dest": os.path.join(app_mod.store_games_dir("itch"), "Smoke Card"), "status": st_, "files": [],
                         "t": time.time(), "size": 1000}, **kw_)
        _ck, _dk = "itch:995", "dl:itch:995"
        _saved_dl, _sdet = app_mod.dl_load(), app_mod.shop_detail
        app_mod.shop_detail = lambda g_: dict(g_, desc="A quiet town.", dev="Dev X", shots=[], tags=[], genre="RPG")
        try:
            w.go(0)
            yield 200
            _art = app_mod.store_art_path({"key": _ck})
            os.makedirs(os.path.dirname(_art), exist_ok=True)
            _im = QtGui.QImage(300, 450, QtGui.QImage.Format.Format_RGB32)
            _im.fill(QtGui.QColor("#C0503A"))
            _im.save(_art)
            app_mod.dl_save({_ck: _dlj(_ck, "downloading")})
            w.dl_prog[_ck] = (420 * 1024 ** 2, 1000 * 1024 ** 2, 18 * 1024 ** 2)
            yield from until(lambda: _dk in w.lib_cards)
            t_ = w.lib_cards[_dk]
            assert w.grids[0].cards[0] is t_, "بطاقة التنزيل ليست أول المكتبة"
            assert "42٪" in t_.state()[0] and "/s" in t_.state()[0] and "د" in t_.state()[0], t_.state()[0]
            assert abs(t_.state()[2] - 0.42) < 0.01, t_.state()[2]
            assert not t_.can_play(), "تشغيل لعبة لم تكتمل"
            assert not any(x_.get("name") == "Smoke Card" for x_ in app_mod.lib_load()), "دخلت ملف المكتبة قبل اكتمالها"
            _dg = w.grids[0]
            _da = _dg.dele.art_rect(_dg.visualRect(_dg.model().index(0, 0)))
            assert QtGui.QFontMetrics(_dg.dele.fonts()[1]).horizontalAdvance(t_.state()[0]) <= _da.width(), "سطر التنزيل أعرض من البطاقة"
            yield 600
            _px = _dg.viewport().grab(_da).toImage()
            _up, _dn = _px.pixelColor(_px.width() // 2, _px.height() // 5), _px.pixelColor(_px.width() // 2, _px.height() * 9 // 10)
            assert _up.hsvSaturation() < 20 < 100 < _dn.hsvSaturation(), "الغلاف لا يتلوّن من أسفله: %s %s" % (_up.name(), _dn.name())
            shot(w, "library-downloading")
            w.dl_prog[_ck] = (800 * 1024 ** 2, 1000 * 1024 ** 2, 18 * 1024 ** 2)
            yield from until(lambda: abs(t_.state()[2] - 0.8) < 0.01)
            assert w.lib_cards[_dk] is t_ and abs(t_.state()[2] - 0.8) < 0.01, "البطاقة أُعيد بناؤها أو لم تتحرك"
            w.dl_open_game(_ck)
            yield 500
            assert w.pages.currentIndex() == 8 and w.shop_dl is not None, "صفحة اللعبة بلا شريط التنزيل"
            names = [b_.text() for b_ in w.shop_dl.findChildren(QtWidgets.QPushButton)]
            assert names[:2] == ["إيقاف مؤقت", "إلغاء التنزيل"], names
            assert w.navs[w.nav_page.index(0)].isChecked(), "لعبة فُتحت من المكتبة والقسم المحدد غيرها"
            assert not w.shop_go.isVisible(), "«نزّل وثبّت» ظاهر أثناء التنزيل"
            _hd = next(x_ for x_ in w.shop_game_scroll.widget().findChildren(QtWidgets.QLabel) if x_.objectName() == "gameName")
            assert w.shop_dl.mapTo(w, QtCore.QPoint(0, 0)).y() > _hd.mapTo(w, QtCore.QPoint(0, 0)).y() and \
                w.shop_dl.width() > w.shop_game_scroll.width() * 0.7, "بطاقة التنزيل ليست أعلى الصفحة بعرضها"
            shot(w, "game-downloading")
            w.dl_prog.pop(_ck)
            app_mod.dl_update(_ck, status="paused", got=800, size=1000)
            for _ in range(30):
                yield 100
                names = [b_.text() for b_ in w.shop_dl.findChildren(QtWidgets.QPushButton)]
                if names[0] == "استئناف":
                    break
            assert names[:2] == ["استئناف", "إلغاء التنزيل"], names
            w.go_back()
            assert w.pages.currentIndex() == 0, "الرجوع من لعبة فُتحت من المكتبة لم يعد إليها"
            app_mod.dl_update(_ck, status="error", err="انقطع الاتصال")
            yield from until(lambda: _dk in w.lib_cards and "تعذر" in w.lib_cards[_dk].state()[0])
            t_ = w.lib_cards[_dk]
            assert "تعذر" in t_.state()[0] and "انقطع الاتصال" in t_.tip(), (t_.state()[0], t_.tip())
            w.lib_search.setText("zzz-none")
            yield from until(lambda: _dk not in w.lib_cards)
            assert _dk not in w.lib_cards, "التنزيل يظهر في بحث لا يطابقه"
            w.lib_search.setText("")
            yield from until(lambda: _dk in w.lib_cards)
            assert _dk in w.lib_cards
            _root = os.path.join(app_mod.store_games_dir("itch"), "Smoke Card")
            shutil.copytree(renpy, _root)
            app_mod.dl_update(_ck, status="done", err=None)
            app_mod.store_add_to_library({"store": "itch", "id": 995, "key": _ck, "title": "Smoke Card", "path": _root})
            _lp = app_mod.store_lib_path({"path": _root})
            app_mod.lib_set(_lp, dl_fresh=True)
            _fresh = lambda: _lp in w.lib_cards and w.lib_cards[_lp].button(False)  # noqa: E731
            yield from until(lambda: _dk not in w.lib_cards and _fresh())
            assert _dk not in w.lib_cards and _fresh(), \
                ("بلا «عرّب الآن» عند الاكتمال", list(w.lib_cards), app_mod.lib_get(_lp), w.pages.currentIndex())
            shot(w, "library-downloaded")
            _got, _sj = [], w.start_job
            w.start_job = lambda p_, *a_: _got.append(p_)
            _dg = w.grids[0]
            _dc = _dg.visualRect(_dg.model().index(_dg.rows[_lp], 0))
            QTest.mouseClick(_dg.viewport(), Qt.MouseButton.LeftButton, pos=_dg.dele.btn_geo(w.lib_cards[_lp], _dc, False)[0].center())
            yield 100
            w.start_job = _sj
            yield from until(lambda: _lp in w.lib_cards and not _fresh())
            assert _got == [_lp] and not _fresh(), _got
            app_mod.lib_remove(_lp)
            shutil.rmtree(_root, ignore_errors=True)
            app_mod.dl_save({_ck: _dlj(_ck, "queued")})  # أُلغي: تختفي البطاقة
            yield from until(lambda: _dk in w.lib_cards)
            assert _dk in w.lib_cards
            app_mod.dl_cancel(_ck)
            yield from until(lambda: _dk not in w.lib_cards)
            assert _dk not in w.lib_cards, "التنزيل الملغى بقي في المكتبة"
        finally:
            app_mod.shop_detail = _sdet
            w.dl_prog.pop(_ck, None)
            app_mod.dl_save(_saved_dl)
        ok("✔ التنزيل في المكتبة: بطاقة تتلوّن، صفحة بشريطها، وإيقاف وتعذر وإلغاء، ثم «عرّب الآن»")

        state["step"] = "arabize all parts"  # تقرير Futa Quest: «هل تعربت الجزء الأول فقط أم كل الأجزاء»
        _pd = [os.path.join(home, "PartsGame", n_) for n_ in ("Part I", "Part II", "Part III")]
        for d_ in _pd:
            os.makedirs(d_, exist_ok=True)
        _items0 = app_mod.lib_load()
        app_mod.lib_save(_items0 + [{"path": d_, "name": "Parts — " + os.path.basename(d_), "group": "g-parts",
                                     "group_name": "Parts"} for d_ in _pd])
        _bn, _jq = w.batch_next, list(w.jq)
        _got = []
        w.batch_next = lambda: _got.append(list(w.batch or []))
        try:
            w.open_game(_pd[1])
            yield 300
            _ab = [b_ for b_ in w.findChildren(QtWidgets.QPushButton) if b_.objectName() == "allPartsBtn"]
            assert _ab and _ab[0].isVisible(), "زر «عرّب كل الأجزاء» غير ظاهر في صفحة لعبة بأجزاء"
            w.arabize_all_parts(_pd[1])
            assert _got and sorted(_got[0]) == sorted(_pd), _got
        finally:
            w.batch_next = _bn
            w.batch = None
            w.jq[:] = _jq
            app_mod.lib_save(_items0)
        ok("✔ عرّب كل الأجزاء: الأجزاء الثلاثة في دفعة واحدة")

        state["step"] = "f95 browser download controls"  # Sentry APP-1: «إلغاء» تنزيل F95 كان يرمي AttributeError
        _sent, _cb = [], {}

        class _FakeProc:
            running = True

            def state(self):
                return QtCore.QProcess.ProcessState.Running if self.running else QtCore.QProcess.ProcessState.NotRunning

            def write(self, b):
                _sent.append(json.loads(bytes(b).decode("utf-8")))
        _ws, _wr = w.web_spawn, w.web_ready
        w.web_ready = lambda: True
        w.web_spawn = lambda args, on_event, on_exit, safe=False: (_cb.update(ev=on_event, ex=on_exit), _FakeProc())[1]
        _qq = QtWidgets.QMessageBox.question
        QtWidgets.QMessageBox.question = staticmethod(lambda *a, **k: QtWidgets.QMessageBox.StandardButton.Yes)
        try:
            w.open_f95_store()
            _cb["ev"]({"key": "f95:777", "dl": "start", "id": 777, "title": "Smoke F95", "url": "https://x/y.zip"})
            yield 100
            w.dl_pause("f95:777")
            w.dl_resume("f95:777")
            w.dl_cancel_ui("f95:777")
            yield 100
            got = [(c_.get("cmd"), c_.get("key")) for c_ in _sent]
            assert got == [("pause", "f95:777"), ("resume", "f95:777"), ("cancel", "f95:777")], got
            assert (app_mod.dl_load().get("f95:777") or {}).get("status") in (None, "cancelled")
            # النافذة أُغلقت: «إيقاف» لا يترك التنزيل معلّقاً بلا رسالة (مراجعة Graphify)
            _cb["ev"]({"key": "f95:778", "dl": "start", "id": 778, "title": "Smoke F95 2", "url": "https://x/z.zip"})
            w.f95_proc.running = False
            w.dl_pause("f95:778")
            yield 100
            assert app_mod.dl_load()["f95:778"]["status"] == "error", app_mod.dl_load()["f95:778"]
            assert "f95:778" not in w.web_dls
            app_mod.dl_cancel("f95:778")
        finally:
            QtWidgets.QMessageBox.question = _qq
            w.web_spawn, w.web_ready = _ws, _wr
            w.f95_proc = None
            w.web_dls.clear()
        ok("✔ تنزيل F95: إيقاف واستئناف وإلغاء تصل لنافذة المتصفح")

        state["step"] = "external link download"  # ملف على Mega: يُفتح في المتصفح ويُلتقط من مجلد التنزيلات
        app_mod.dl_save({"itch:992": {"key": "itch:992", "store": "itch", "id": 992, "title": "Smoke Ext",
                                      "dest": os.path.join(app_mod.store_games_dir("itch"), "Smoke Ext"),
                                      "status": "browser", "ext_url": "https://mega.nz/file/x#y", "ext_host": "mega.nz",
                                      "browser_t": time.time(), "files": [], "t": time.time()}})
        w.dl_page_refresh(True)
        yield 200
        assert any(
            b_.property("act") == "dlImport" for b_ in w.dl_rows[("dl", "itch:992")].findChildren(QtWidgets.QPushButton)), "زر اختيار الملف مفقود"
        w.dl_watch_browser()
        yield 300
        assert w.dl_pick_uploads({"title": "Parts"}, [{"id": 1, "display_name": "Part I", "traits": ["p_windows"]},
                                                      {"id": 2, "display_name": "Part II", "storage": "external",
                                                       "host": "mega.nz"}]) == []
        w.dl_forget("itch:992")
        ok("✔ الروابط الخارجية: صف «من المتصفح» + اختيار الملف + نافذة اختيار الأجزاء")

        state["step"] = "download engine rows"  # محرك التنزيل: «بانتظار الإنترنت»، تجديد الرابط، وباتش من صفحة اللعبة
        app_mod.dl_save({"f95:995": {"key": "f95:995", "store": "f95", "id": "995", "title": "Smoke Net",
                                     "dest": os.path.join(app_mod.store_games_dir("f95"), "Smoke Net"),
                                     "status": "downloading", "net": "بانتظار الإنترنت", "files": [], "t": time.time()},
                         "f95:996": {"key": "f95:996", "store": "f95", "id": "996", "title": "Smoke Relink",
                                     "dest": os.path.join(app_mod.store_games_dir("f95"), "Smoke Relink"),
                                     "status": "browser", "relink": True, "ext_url": "https://f95zone.to/threads/x.996/",
                                     "ext_host": "f95zone.to", "files": [], "t": time.time()}})
        w.dl_prog["f95:995"] = (3 * 1024 * 1024, 9 * 1024 * 1024, 0)
        w.open_downloads()
        w.dl_page_refresh(True)
        yield 300
        assert w.dl_status_text(app_mod.dl_load()["f95:995"]).lstrip("\u200f").startswith("بانتظار الإنترنت")
        assert "انتهى رابط التنزيل" in w.dl_status_text(app_mod.dl_load()["f95:996"])
        assert any(b_.text() == "افتح الرابط" for b_ in w.dl_rows[("dl", "f95:996")].findChildren(QtWidgets.QPushButton))
        shot(w, "downloads_engine")
        w.dl_prog.pop("f95:995", None)
        for k_ in ("f95:995", "f95:996"):
            w.dl_forget(k_)
        import shutil as _sh2
        pg = os.path.join(home, "F95PatchGame")
        _sh2.copytree(os.path.join(H.FIXTURES, "renpy_mini"), pg)
        app_mod.lib_save(app_mod.lib_load() + [{"path": pg, "name": "F95 Patch Game",
                                                "page_url": "https://f95zone.to/threads/f95-patch-game.997/"}])
        assert app_mod.f95_lib_game("997") == pg and "997" in app_mod.f95_lib_threads()
        prpa = os.path.join(home, "incest patch.rpa")
        with open(prpa, "wb") as f:
            f.write(b"RPA-3.0 0000000000000010 deadbeef\ninit python:\n")
        app_mod.dl_save({"f95patch:997:x": {"key": "f95patch:997:x", "store": "f95", "id": "997", "title": "F95 Patch Game — p",
                                            "status": "done", "patch_for": pg, "files": [], "t": time.time()}})
        w.dl_patch_ready("f95patch:997:x", prpa)
        t_end = time.time() + 20
        while not app_mod.patch_list(pg):
            assert time.time() < t_end, "باتش صفحة اللعبة لم يُركّب"
            yield 200
        assert os.path.isfile(os.path.join(pg, "game", "incest patch.rpa"))
        assert "f95patch:997:x" not in app_mod.dl_load()
        app_mod.patch_uninstall(pg, app_mod.patch_list(pg)[0]["id"], log=lambda m: None)
        # باتش نُزّل وللعبة نفسها تحديث ينتظر ملفه: لا يأخذ سجل التحديث (كان التحديث يُركَّب باتشاً)
        app_mod.dl_save({"f95:997@2": {"key": "f95:997@2", "store": "f95", "id": "997", "title": "F95 Patch Game", "update_of": pg,
                                       "status": "browser", "files": [], "t": time.time()}})
        w.web_dl_event({"dl": "start", "key": "f95patch:997:y", "id": "997", "title": "F95 Patch Game — y", "url": "https://f95zone.to/y",
                        "patch": True}, "f95_proc")
        _dj = app_mod.dl_load()
        assert not _dj["f95:997@2"].get("patch_for") and _dj["f95patch:997:y"]["patch_for"] == pg, _dj
        w.web_dls.pop("f95patch:997:y", None)
        for k_ in ("f95:997@2", "f95patch:997:y"):
            w.dl_forget(k_)
        ok("✔ محرك التنزيل: «بانتظار الإنترنت»، تجديد الرابط، وباتش من صفحة اللعبة يُركَّب للعبة في المكتبة")

        state["step"] = "patches card"  # بطاقة الباتشات: صفحة الناشر تُفتح في نافذة البرنامج، وما يُنزَّل منها يُركَّب للعبة ومصدره رسمي
        _idx = app_mod.patch_index
        app_mod.patch_index = lambda: {"4242": [{"pub": "p", "name": "Pub", "page": "https://pub.com/g/", "kind": "adult", "title": "G",
                                                 "account": True, "verify": True, "hosts": ["pub.com"], "os": [], "ver": [], "dlc": {}, "no_dlc": {}}]}
        app_mod.lib_set(pg, appid="4242", inst_ver="1.0")
        _tst, _told = w.toast, []
        w.web_ready = lambda: True
        w.web_spawn = lambda args, on_event, on_exit, safe=False: (_cb.update(ev=on_event, ex=on_exit, args=args), _FakeProc())[1]
        _ofs, _f95u = w.open_f95_store, []
        w.open_f95_store = lambda url=None, pick=False, game=None: _f95u.append((url, game))
        try:
            w.open_game(pg)
            yield from until(lambda: w.patches_host.ready and w.patches_host.data)
            _ptx = lambda: " ".join(l_.text() for l_ in w.patches_host.findChildren(QtWidgets.QLabel))
            _pbs = lambda: {b_.text(): b_ for b_ in w.patches_host.findChildren(QtWidgets.QPushButton)}
            assert "رسمي" in _ptx() and "يطلب حساباً" in _ptx() and {"افتح صفحته", "في متصفح جهازك", "أضف من ملف…", "افتح الصفحة"} <= set(_pbs()), (_ptx(), list(_pbs()))
            assert "لا يناسب نسختك: الباتش لنسخة Steam، ونسختك من F95zone" in _ptx(), _ptx()
            shot(w.patches_host, "patches_card")
            assert w.patches_host.minimumSizeHint().width() <= 450, ("بطاقة الباتشات توسّع صفحة نافذة ضيقة", w.patches_host.minimumSizeHint().width())
            _pbs()["افتح الصفحة"].click()
            assert _f95u == [("https://f95zone.to/threads/f95-patch-game.997/", pg)], _f95u
            _pbs()["افتح صفحته"].click()
            assert _cb["args"]["mode"] == "patch" and _cb["args"]["patch"]["game"] == pg, _cb["args"]
            _ps = {"key": "pub:p:1", "id": "p", "title": "G — patch", "url": "https://pub.com/g/", "patch": True, "store": "patch", "game": pg,
                   "src": app_mod.patch_source("pub", "https://pub.com/g/", pub="p", name="Pub", official=True)}
            _cb["ev"](dict(_ps, dl="start"))
            assert app_mod.dl_load()["pub:p:1"]["patch_for"] == pg
            # التنزيل في البطاقة نفسها: اسمه وتقدّمه وأزراره، ويختفي حين ينتهي أو يُلغى
            assert "يتنزّل الآن" not in _ptx()
            yield from until(lambda: "يتنزّل الآن" in _ptx())
            _cb["ev"]({"dl": "prog", "key": "pub:p:1", "a": 3 << 20, "b": 12 << 20})
            yield from until(lambda: w.patch_dl._rows[0]._bar.value() == 250)
            _dlb = lambda: [b_ for b_ in w.patch_dl.findChildren(QtWidgets.QAbstractButton) if b_.isVisibleTo(w.patch_dl)]
            assert [b_.toolTip() for b_ in _dlb()] == ["إيقاف مؤقت", "إلغاء"], [b_.toolTip() for b_ in _dlb()]
            assert any(l_.text() == "patch" for l_ in w.patch_dl.findChildren(QtWidgets.QLabel)), _ptx()
            w.game_scroll.ensureWidgetVisible(w.patches_host) if hasattr(w, "game_scroll") else None
            yield 200
            shot(w, "patches_card_dl")
            _dlb()[0].click()
            yield from until(lambda: any(b_.text() == "استئناف" for b_ in w.patch_dl.findChildren(QtWidgets.QPushButton)))
            app_mod.dl_update("pub:p:1", status="error", err="تعذر")
            yield from until(lambda: any(b_.text() == "أعد المحاولة" for b_ in w.patch_dl.findChildren(QtWidgets.QPushButton)))
            _cb["ev"](dict(_ps, dl="start"))
            # الموقع رفض محرك البرنامج من أول الملف: يعود التنزيل إلى النافذة التي سلّمته، بلا ضغطة ثانية
            _tk, _snd = [], w.web_send
            w.web_send = lambda pr, **c_: _tk.append(c_)
            try:
                w.web_given = {"pub:p:1": ("pub:p:1", "patch_proc")}
                app_mod.dl_update("pub:p:1", direct={"name": "p x.zip", "url": "https://h.io/p x.zip"})
                assert w.web_dl_take("pub:p:1") and _tk == [{"cmd": "take", "key": "pub:p:1", "url": "https://h.io/p%20x.zip"}], _tk
                w.web_given = {}
                assert w.web_dl_take("pub:p:1") is False
            finally:
                w.web_send = _snd
            _cb["ev"]({"dl": "done", "key": "pub:p:1", "path": prpa})
            t_end = time.time() + 20
            while not app_mod.patch_list(pg):
                assert time.time() < t_end, "باتش الناشر لم يُركّب"
                yield 200
            assert app_mod.patch_list(pg)[0]["src"]["official"] is True
            w.open_game(pg)
            yield from until(lambda: w.patches_host.ready and "افتح صفحته" not in _pbs() and "إزالة" in _pbs())
            assert "مركّب" in _ptx() and "Pub" in _ptx(), _ptx()
            shot(w.patches_host, "patches_card_on")
            app_mod.patch_index = lambda: {}  # تحديث اللعبة بعد التركيب: تنبيه مرة واحدة، والبطاقة تقوله
            app_mod.lib_set(pg, inst_ver="2.0")
            w.toast = lambda *a_, **k_: _told.append(a_)
            w.patches_watch([app_mod.lib_get(pg)])
            yield from until(lambda: _told)
            assert "حُدّثت اللعبة بعد تركيب" in _told[0][1] and _told[0][3][0][0] == "افتح اللعبة", _told
            w.patches_watch([app_mod.lib_get(pg)])
            yield 300
            assert len(_told) == 1, _told
            w.open_game(pg)
            yield from until(lambda: w.patches_host.ready and "وحُدّثت اللعبة بعده" in _ptx())
            _sts, app_mod.steam_site = app_mod.steam_site, lambda p_, e_: "https://www.maker.com/g"  # لا صفحة باتش معروفة: موقعها الرسمي
            try:
                w.open_game(pg)
                yield from until(lambda: w.patches_host.ready and "maker.com" in _ptx())
                _pbs()["افتح الموقع"].click()
                assert _cb["args"]["url"] == "https://www.maker.com/g" and _cb["args"]["patch"]["game"] == pg, _cb["args"]
                shot(w, "patches_card_site")
            finally:
                app_mod.steam_site = _sts
        finally:
            app_mod.patch_index, w.open_f95_store, w.toast = _idx, _ofs, _tst
            w.web_spawn, w.web_ready = _ws, _wr
            w.patch_proc = None
            w.web_dls.clear()
        app_mod.patch_uninstall(pg, app_mod.patch_list(pg)[0]["id"], log=lambda m: None)
        w.open_game(renpy)
        ok("✔ بطاقة الباتشات: الرسمي من صفحة ناشره، وF95zone، والمركّب ومصدره")

        state["step"] = "web login + f95 store"  # الدخول من الموقع الرسمي، ومتجر F95zone داخل البرنامج
        _c = app_mod.load_cfg()
        _had = _c.get("f95_cookie")
        if not _had:
            _c["f95_cookie"] = "xf_user=test"
            app_mod.save_cfg(_c)
        w.go(0)
        w.accounts_side_update()
        yield 200
        assert not w.shop_seg.btns["f95"].isHidden(), "متجر F95zone مفقود من الشريط بعد الدخول"
        if not _had:
            _c.pop("f95_cookie", None)
            app_mod.save_cfg(_c)
            w.accounts_side_update()
            yield 100
            assert w.shop_seg.btns["f95"].isHidden(), "متجر F95zone في الشريط بلا دخول"
        assert app_mod.load_cfg  # noqa
        _wp = w.f95_game_title({"id": "1", "title": "Ren'Py - Completed - My Game [v1.2] [Dev] | F95zone"})
        assert _wp == ("My Game", "v1.2"), _wp
        ok("✔ متجر F95zone وتسجيل الدخول الرسمي (المتصفح المدمج: %s)" % ("متاح" if qt_web_ok() else "غير مثبت"))

        state["step"] = "in-app shops"  # متجرا F95zone وitch.io داخل البرنامج: قائمة، صفحات، صفحة لعبة، رجوع
        _sv = {n: getattr(app_mod, n) for n in ("f95_query", "f95_meta", "itch_list", "shop_detail", "_f95_cookie", "steam_list",
                                                "shop_cache", "shop_front",
                                                "fetch_media_file", "store_account")}
        _calls = []

        def _row(i):
            return {"thread_id": i, "title": "Harbor %d" % i, "creator": "Dev", "version": "v0.%d" % i, "prefixes": [7],
                    "tags": [1], "rating": 4.6, "cover": "", "date": "3 hrs"}

        def _q(page=1, search="", sort="date", prefixes=(), tags=(), rows=30):
            _calls.append((page, search, sort, tuple(prefixes)))
            return [_row(page * 100 + i) for i in range(1 if search else 30)], 1 if search else 2
        app_mod.f95_query = _q
        app_mod.f95_meta = lambda: {"prefixes": {"7": "Ren'Py", "18": "Completed"}, "tags": {"1": "romance"}}
        app_mod._f95_cookie = lambda: "x"
        app_mod.fetch_media_file = lambda u: None
        app_mod.store_account = lambda k: {"x": 1} if k in ("f95", "itch") else _sv["store_account"](k)
        app_mod.shop_detail = lambda g: dict(
            g, desc="وصف عربي", shots=[], tags=g["tags"] if g["shop"] == "steam" else ["romance"], date="", status="مكتملة",
            hosts=[("Win/Linux", ["Pixeldrain", "Mega"]), ("Android", ["Gofile"])] if g["shop"] == "f95" else [])
        app_mod.shop_cache = lambda name, make, days=7: {
            "steam_tags": [["19", "Action"], ["122", "RPG"]] + [[str(1000 + _i), "Tag %d" % _i] for _i in range(300)],
            "itch_tags2": [["tag-horror", "Horror"], ["tag-adult", "Adult"]]}.get(name)
        app_mod.steam_list = lambda page, search, sort, tags, os_, price: (_calls.append(("steam", list(tags), list(os_))), [
            {"key": "steam:%d" % _i, "shop": "steam", "id": str(_i), "title": "Steam %d" % _i, "ver": "", "dev": "", "rating": 0,
             "rate": "92٪ إيجابية", "when": "2026", "image": "", "engine": "", "status": "", "tags": ["Action", "Tag 5"],
             "price": "$9.99", "off": "-15%", "works": ["windows"], "url": "https://store.steampowered.com/app/%d/" % _i}
            for _i in range(12)])[1:] + (False,)
        _fronts = []

        def _front(kind):  # واجهة المتجر ببيانات تجريبية، بشكل shop_front نفسه
            _fronts.append(kind)
            g_ = lambda i, **k: dict({"key": "%s:%d" % (kind, i), "shop": kind, "id": str(i), "title": "Front %d" % i, "dev": "Dev",  # noqa: E731
                                      "image": "", "price": "$9.99", "base": "$19.99", "off": "-50%", "rate": "92٪ إيجابية",
                                      "short": "وصف قصير للعبة يظهر بجانب صورتها. " * 4, "engine": "" if kind == "steam" else "Ren'Py", "ver": "v0.%d" % i,
                                      "when": "11 نوفمبر, 2026", "tags": [], "url": "https://x/%d" % i, "works": ["windows"]},
                                     **dict({"price": "", "base": "", "off": "", "rate": "", "rating": 4.6, "when": "قبل 3 ساعات"} if kind == "f95" else {}, **k))
            return ([] if kind == "itch" else [{"id": "hero", "title": "", "style": "hero", "games": [g_(i) for i in range(4)],
                                                "sort": "", "sel": {}}]) + [
                {"id": r_[0], "title": r_[1], "style": r_[2], "games": [g_(10 + i) for i in range(r_[3])], "sort": r_[4], "sel": r_[5]}
                for r_ in app_mod.SHOP_FRONT[kind]]
        app_mod.shop_front = _front
        app_mod.itch_list = lambda *a: (app_mod.itch_cells(
            '<div class="game_cell" data-game_id="5"><a class="title game_link" href="https://d.itch.io/two">Two</a></div>'), False)
        _of, _picked = w.open_f95_store, []
        w.open_f95_store = lambda url=None, pick=False: _picked.append((url, pick))
        try:
            w.go(0)
            w.open_shop("f95")
            yield 500
            _cards = lambda: [c_ for c_ in w.shop_front_box.findChildren(QtWidgets.QAbstractButton, "shopCard") if c_.isVisible()]  # noqa: E731
            assert w.shop_front_on() and w.shop_hero is not None and not w.shop_host.isVisible() and not _calls, _calls
            assert len(_cards()) >= 4 + 8 + 8 + 6, len(_cards())
            for _c in _cards():
                assert _c.x() >= 0 and _c.geometry().right() <= _c.parentWidget().width(), (_c.style_, _c.geometry())
            _l1 = app_mod.lib_load()  # تحديثات ألعابك بعد البارزة وقبل الصفوف
            app_mod.lib_save([dict(e_, page_url="https://f95zone.to/threads/a.77/", new_ver="9.9", label="Ren'Py")
                              if e_["path"] == renpy else e_ for e_ in _l1])
            w.shop_lib_sync()
            yield 200
            _uc = [c_ for c_ in w.shop_upd.cards if c_.isVisible()]
            _y = lambda x_: x_.mapTo(w.shop_front_box, QtCore.QPoint(0, 0)).y()  # noqa: E731
            _r1 = next(c_ for c_ in _cards() if c_.style_ == "tile")
            assert len(_uc) == 1 and _y(w.shop_hero) < _y(_uc[0]) < _y(_r1), [_y(x_) for x_ in (w.shop_hero, w.shop_upd, _r1)]
            shot(w, "shop_front_f95")
            w.shop_scroll.verticalScrollBar().setValue(w.shop_scroll.verticalScrollBar().maximum())
            yield 200
            shot(w, "shop_front_f95_low")
            app_mod.lib_save(_l1)
            w.shop_lib_sync()
            _said, w.store_link_dialog = [], lambda k_, *a_: _said.append(k_)
            w.shop_say_error(app_mod.F95LoginNeeded("انتهى الدخول"), "")
            w.shop_retry.click()  # الجلسة منتهية والرمز محفوظ: الدخول، لا المحاولة نفسها
            del w.store_link_dialog
            assert _said == ["f95"], _said
            w.shop_after_link()
            yield 300
            assert not w.shop_retry.isVisible() and _fronts == ["f95", "f95"], _fronts
            _fronts.clear()
            w.shop_all_btn.click()
            yield 400
            assert w.pages.currentIndex() == 7 and w.shop_list.count() == 30, (w.pages.currentIndex(), w.shop_list.count())
            assert w.navs[w.nav_page.index(7)].isChecked()
            for _i in range(8):  # عرض يقبل القسمة على الأعمدة تماماً كان يُسقط آخر عمود ويترك فراغاً
                w.shop_host.setFixedWidth(1274 + _i)
                w.shop_host.fit()
                w.shop_list.doItemsLayout()
                _tops = [w.shop_list.visualItemRect(w.shop_list.item(_k)).top() for _k in range(30)]
                assert _tops.count(_tops[0]) == 4, (_i, _tops.count(_tops[0]))
            w.shop_host.setMinimumWidth(0)
            w.shop_host.setMaximumWidth(16777215)
            w.shop_scroll.verticalScrollBar().setValue(w.shop_scroll.verticalScrollBar().maximum())
            yield 400
            assert w.shop_list.count() == 60 and _calls[-1][0] == 2, (w.shop_list.count(), _calls)
            w.shop_tabs["likes"].click()
            yield 300
            assert _calls[-1][:3] == (1, "", "likes") and w.shop_list.count() == 30, _calls[-1]
            w.shop_filter_btn.click()
            yield 200
            next(c_ for _g, _v, c_ in w._glass.chips if c_.text() == "Ren'Py").click()
            yield 900
            assert _calls[-1][3] == ("7",) and "Ren'Py" in w.shop_filter_btn.text(), (_calls[-1], w.shop_filter_btn.text())
            w._glass.reset()
            w.shop_filter_btn.click()
            yield 900
            w.shop_search.setText("harbor")
            yield 1000
            assert _calls[-1][1] == "harbor" and w.shop_list.count() == 1, _calls[-1]
            w.shop_open_game(next(iter(w.shop_items.values())))
            yield 400
            _tx = [x.text() for x in w.shop_game_scroll.widget().findChildren(QtWidgets.QLabel)]
            assert w.pages.currentIndex() == 8 and "Pixeldrain" in _tx and "Gofile" not in _tx, _tx
            w.shop_go.click()
            assert _picked == [("https://f95zone.to/threads/100/", True)], _picked
            w.go_back()
            yield 200
            assert w.pages.currentIndex() == 7 and w.shop_list.count() == 1, "الرجوع لا يعيد القائمة كما كانت"
            w.go(0)  # «المتاجر» تفتح آخر متجر كما تركته
            yield 200
            assert w.pages.currentIndex() == 0 and not w.shop_bar_top.isVisible()
            w.navs[w.nav_page.index(7)].click()
            yield 200
            assert w.pages.currentIndex() == 7 and w.shop == "f95" and w.shop_list.count() == 1 and w.shop_seg.btns["f95"].isChecked()
            w.go_back()
            yield 300
            assert w.pages.currentIndex() == 7 and w.shop_front_on() and _fronts == [], "الرجوع من الشبكة لا يعيد واجهة F95zone"
            w.go_back()  # لا صفحة وسيطة: الرجوع من الواجهة للمكتبة
            yield 200
            assert w.pages.currentIndex() == 0
            w.go(7)
            assert list(w.shop_seg.btns) == ["free"] + list(app_mod.SHOP_KINDS) and w.shop_bar_top.isVisible(), "في شريط المتاجر غير المتاجر"
            w.shop_seg.btns["itch"].click()
            yield 400
            assert w.shop_front_box.isVisible() and not w.shop_host.isVisible() and w.shop_seg.btns["itch"].isChecked() and app_mod.load_cfg()["shop_last"] == "itch"
            shot(w, "shop_front_itch")
            w.shop_all_btn.click()
            yield 400
            assert w.shop_list.count() == 1 and w.shop_host.isVisible(), w.shop_list.count()
            app_mod.itch_list = lambda *a: (_calls.append(("itch", list(a[3]))), ([], False))[1]
            w.shop_filter_btn.click()  # وسم للكبار: يُسأل عن العمر مرة، ووسم ليس في القائمة يُجرَّب
            yield 200
            _p, _n = w._glass, len(boxes)
            next(c_ for _g, v_, c_ in _p.chips if v_ == "tag-adult").click()
            _p.find.setText("Space Cats")
            yield 100
            next(c_ for _g, v_, c_ in _p.chips if v_ == "tag-space-cats").click()
            yield 900
            assert _calls[-1] == ("itch", ["tag-adult", "tag-space-cats"]), _calls[-1]
            assert len(boxes) == _n + 1 and "18" in boxes[-1][1], boxes[_n:]
            _p.close_panel()
            w._glass = None
            w.shop_seg.btns["steam"].click()  # متجر بنفس الشكل: كل وسومه في اللوحة، والبحث فيها، واختيار أكثر من وسم
            yield 500
            assert w.shop_front_on() and w.shop_hero is not None and _fronts == ["itch", "steam"], _fronts  # جُلبت مرة واحدة لكل متجر
            assert not w.shop_bar.isVisible() and "Steam" in w.shop_hero.buy.text(), w.shop_hero.buy.text()
            assert len(_cards()) >= 4 + 3 + 8, len(_cards())
            shot(w, "shop_front_steam")
            yield 400
            assert w.shop_hero.cur == 0, "اللعبة البارزة تبدّلت وحدها"
            w.shop_hero.thumbs[2].click()
            assert w.shop_hero.g["key"] == "steam:2" and w.shop_hero.thumbs[2].isChecked(), w.shop_hero.g
            for _c in _cards():  # لا بطاقة تخرج عن عرض الصفحة
                assert _c.x() >= 0 and _c.geometry().right() <= _c.parentWidget().width(), (_c.style_, _c.geometry())
            next(c_ for c_ in _cards() if c_.style_ == "rank").click()
            yield 300
            assert w.pages.currentIndex() == 8 and w.shop_game == "steam:10", w.shop_game
            w.go_back()
            yield 200
            assert w.shop_front_on() and w.shop_hero.cur == 2 and _fronts == ["itch", "steam"], (w.shop_hero.cur, _fronts)
            w.shop_fronts["steam"] = (time.time() - app_mod.SHOP_FRONT_AGE - 1, w.shop_fronts["steam"][1])
            w.go(0)
            w.go(7)  # مر نصف ساعة: تُجلب العروض من جديد، واللعبة التي اخترتها تبقى
            yield 400
            assert _fronts == ["itch", "steam", "steam"] and w.shop_hero.cur == 2, (_fronts, w.shop_hero.cur)
            w.shop_search.setText("st")
            yield 900
            assert w.shop_host.isVisible() and not w.shop_front_box.isVisible() and w.shop_back.isVisible() and "Steam" in w.shop_back.text(), w.shop_back.text()
            w.go_back()
            yield 200
            assert w.pages.currentIndex() == 7 and w.shop_front_on() and not w.shop_search.text(), "الرجوع من البحث لا يعيد الواجهة"
            assert not w.shop_back.isVisible()
            w.shop_all_btn.click()
            yield 300
            assert w.shop_host.isVisible(), "تبويب المتجر تراجع عن «كل الألعاب» وحده"
            w.shop_seg.btns["steam"].click()  # المتجر المفتوح نفسه: يعود إلى واجهته
            yield 200
            assert w.shop_front_on()
            next(b_ for b_ in w.shop_front_box.findChildren(QtWidgets.QPushButton) if b_.accessibleName() == "عرض الكل: الجديد").click()
            yield 400
            assert w.shop_sort["steam"] == "new" and w.shop_tabs["new"].isChecked() and w.shop_host.isVisible(), w.shop_sort
            assert w.shop_list.count() == 12, w.shop_list.count()
            w.shop_filter_btn.click()
            yield 300
            _p = w._glass
            _tags = lambda: [c_ for _g, _v, c_ in _p.chips if _g["id"] == "tags"]  # noqa: E731
            assert len(_tags()) == _p.FEW, len(_tags())
            shot(w, "shop_filters")
            _p.more.click()
            yield 100
            assert len(_tags()) == 300, len(_tags())
            _p.find.setText("tag 29")
            yield 100
            assert len(_tags()) == 11, [c_.text() for c_ in _tags()]
            _tags()[0].click()
            next(c_ for _g, _v, c_ in _p.chips if c_.text() == "حركة").click()
            next(c_ for _g, _v, c_ in _p.chips if c_.text() == "macOS").click()
            yield 900
            assert _calls[-1] == ("steam", ["19", "1029"], ["mac"]), _calls[-1]
            _p.close_panel()
            w._glass = None
            w.shop_open_game(w.shop_items["steam:3"])
            yield 400
            assert "اشترها من Steam" in w.shop_go.text(), w.shop_go.text()
            for _k in ("hub", "bar"):  # الشكل المختار في الإعدادات يصل صفحة اللعبة قبل التنزيل أيضاً
                w.game_layout_cb.setCurrentIndex(w.game_layout_cb.findData(_k))
                w.game_layout_cb.activated.emit(w.game_layout_cb.currentIndex())
                w.go(0)
                w.go(8)
                yield 300
                _sb = w.shop_game_scroll.widget()
                assert w.shop_gl == _k and type(_sb).__name__ == "AmbientBody", w.shop_gl
                assert bool(_sb.findChildren(QtWidgets.QFrame, "playPill")) == (_k == "hub"), _k
                assert w.shop_go.objectName() == "playBig" and w.shop_go.width() >= w.shop_go.sizeHint().width(), "زر مقصوص"
                shot(w, "shop_game_" + _k)
                # صورة المستخدم (5.170.0): غلاف محفوظ في شكل لا يعرضه بقي بلا أب فظهر نافذة مستقلة فوق الصفحة
                _cvf, _png = app_mod.store_cover_cached, os.path.join(app_mod.CACHE_DIR, "cover_test.png")
                _pm = QtGui.QPixmap(60, 80)
                _pm.fill(QtGui.QColor("red"))
                _pm.save(_png)
                app_mod.store_cover_cached = lambda *_a: (_png, True)
                _tl0 = set(QtWidgets.QApplication.topLevelWidgets())
                w.shop_open_game(w.shop_items["steam:3"])
                yield 300
                _stray = [x for x in QtWidgets.QApplication.topLevelWidgets() if x not in _tl0 and x.isVisible()]
                app_mod.store_cover_cached = _cvf
                assert not _stray, "نافذة طافية من صفحة اللعبة في المتجر (%s): %s" % (_k, [type(x).__name__ for x in _stray])
            next(b_ for b_ in w.shop_game_scroll.widget().findChildren(QtWidgets.QPushButton) if b_.text() == "Tag 5").click()
            yield 400
            assert w.pages.currentIndex() == 7 and _calls[-1][1] == ["1005"], _calls[-1]
        finally:
            for _n, _f in _sv.items():
                setattr(app_mod, _n, _f)
            w.open_f95_store = _of
        w.go(0)
        yield 200
        ok("✔ متاجر F95zone وitch.io وSteam: القائمة والصفحات والترتيب والفلترة والبحث وصفحة اللعبة والرجوع")

        state["step"] = "multi-part game"  # أجزاء لعبة واحدة: بطاقة واحدة + قائمة اختيار الجزء + محدد في صفحة اللعبة
        _l0 = app_mod.lib_load()
        _pp = [os.path.join(os.path.expanduser("~"), "MP", n) for n in ("A", "B")]
        for _q in _pp:
            os.makedirs(_q, exist_ok=True)
        app_mod.lib_save(_l0 + [{"name": "MP — Part I", "path": _pp[0], "group": "itch:77", "group_name": "MP"},
                                {"name": "MP — Part II", "path": _pp[1], "group": "itch:77", "group_name": "MP"}])
        w.refresh_library()
        yield 400
        assert sum(1 for _p in w.lib_cards if _p in _pp) == 1, "أجزاء اللعبة ظهرت أكثر من بطاقة"
        w.open_game(_pp[0])
        yield 400
        assert w.findChild(QtWidgets.QComboBox, "partCombo") is not None, "محدد الأجزاء مفقود في صفحة اللعبة"
        app_mod.lib_save(_l0)
        w.go(0)
        w.refresh_library()
        yield 200
        ok("✔ لعبة بأجزاء: بطاقة واحدة ومحدد للأجزاء")

        state["step"] = "missing game menu"  # لعبة حُذفت من مكانها: «إزالة من المكتبة» أول القائمة
        _mm = w.build_game_menu("/no/such/game", {"name": "Gone"})
        assert any("إزالة من المكتبة" in a.text() for a in _mm.actions()), [a.text() for a in _mm.actions()]
        _mm.deleteLater()
        ok("✔ قائمة لعبة غير موجودة: إزالة من المكتبة")

        state["step"] = "game updated once"  # التحديث نفسه يُعالَج مرة، لا كل 20 دقيقة (والمكتبة لا تُبنى من جديد)
        _f = w._game_updates_found.__func__
        _cf = dict(zip(_f.__code__.co_freevars, _f.__closure__))["cfg"].cell_contents
        _keep = (w.start_job, w.refresh_library, app_mod.game_update_adopt, _cf.get("auto_rearabize"),
                 (app_mod.lib_get(renpy) or {}).get("outdated"))
        _n = {"job": 0, "lib": 0}
        w.start_job = lambda *a_, **k_: _n.__setitem__("job", _n["job"] + 1)
        w.refresh_library = lambda: _n.__setitem__("lib", _n["lib"] + 1)
        app_mod.game_update_adopt = lambda *a_, **k_: 0
        try:
            _hit = lambda t: [(renpy, {"files": [], "sig": True, "fresh": False, "newest": t})]  # noqa: E731
            _cf["auto_rearabize"] = False
            for t_ in (5, 5, 5):
                w._game_updates_found(_hit(t_))
            assert _n == {"job": 0, "lib": 1}, _n
            assert "أعيد تعريبها" not in w.statusBar().currentMessage(), w.statusBar().currentMessage()
            _cf["auto_rearabize"] = True
            for t_ in (6, 6):
                w._game_updates_found(_hit(t_))
            assert _n == {"job": 1, "lib": 2}, _n
        finally:
            w.start_job, w.refresh_library, app_mod.game_update_adopt = _keep[:3]
            _cf["auto_rearabize"] = _keep[3]
            app_mod.lib_set(renpy, outdated=_keep[4])
            w._gupd_seen = {}
        ok("✔ تحديث اللعبة يُعالَج مرة واحدة")

        state["step"] = "steam verify"  # «التحقق من ملفات اللعبة»: سؤال ← فحص في الخلفية ← النتيجة، والتعريب يعود
        _keep = {k: getattr(app_mod, k) for k in ("steam_verify_kind", "steamwin_verify")}
        _e0 = dict(app_mod.lib_get(renpy) or {})
        _q0, _upd0, _toast0 = QtWidgets.QMessageBox.question, w.game_updates_bg, w.toast
        _asked, _said, _upd = [], [], []
        app_mod.steam_verify_kind = lambda e_, p_: "win"
        app_mod.steamwin_verify = lambda p_, a_, pr, st: (st("⏳"), 5 << 20)[1]
        QtWidgets.QMessageBox.question = lambda *a_, **k_: (_asked.append(a_[2]),
                                                            QtWidgets.QMessageBox.StandardButton.Yes)[1]
        w.toast = lambda *a_, **k_: _said.append(a_[0])
        w.game_updates_bg = lambda only=None, settled=False: _upd.append((only, settled))
        try:
            app_mod.lib_set(renpy, appid="42", done=5, restored=None)
            _vm = w.build_game_menu(renpy, app_mod.lib_get(renpy))
            _acts = [a_ for s_ in _vm.actions() if s_.menu() for a_ in s_.menu().actions()]
            next(a_ for a_ in _acts if "التحقق من ملفات" in a_.text()).trigger()
            yield from until(lambda: _said)
            assert _asked and "تعريبها من الذاكرة" in _asked[0], _asked
            assert _said and "أُصلحت" in _said[0], _said
            assert _upd == [({renpy}, True)], _upd
            _vm.deleteLater()
        finally:
            QtWidgets.QMessageBox.question, w.game_updates_bg, w.toast = _q0, _upd0, _toast0
            for k, v in _keep.items():
                setattr(app_mod, k, v)
            app_mod.lib_set(renpy, **{k: _e0.get(k) for k in ("appid", "done", "restored")})
        ok("✔ التحقق من ملفات لعبة Steam وإعادة تعريبها")

        state["step"] = "steam dlc"  # بطاقة «إضافات اللعبة (DLC)»: ما تملكه وما في المتجر، والتثبيت والإزالة، وزر «إدارة الإضافات»
        _names = ("game_dlc_facts", "dlc_saved", "dlc_save", "steam_dlc_fetch", "steam_dlc_state", "steamwin_dlc_set")
        _keep = {k: getattr(app_mod, k) for k in _names}
        _e0 = app_mod.lib_get(renpy) or {}
        _set, _said, _urls, _asked, _toast0, _open0 = [], [], [], [], w.toast, w.open_url
        _on = {"21": True, "22": False}
        _mine = lambda: [{"id": "21", "name": "Ashes of the Lantern", "down": 33 << 20, "disk": 47 << 20, "on": _on["21"]},  # noqa: E731
                         {"id": "22", "name": "Winter Chapter", "down": 40 << 20, "disk": 41 << 20, "on": _on["22"]},
                         {"id": "23", "name": "Original Soundtrack", "down": 0, "disk": 0, "on": True}]
        _it = lambda i, n, **k: dict({"id": i, "name": n, "kind": app_mod.dlc_kind(n), "price": "", "was": "", "off": 0,  # noqa: E731
                                      "free": False, "shown": True}, **k)
        _shop = [_it("21", "Ashes of the Lantern"), _it("22", "Winter Chapter"), _it("23", "Original Soundtrack"),
                 _it("31", "Harbor Story", price="22.49 SAR", was="74.95 SAR", off=70), _it("32", "Free Costume Pack", free=True),
                 _it("33", "Chapter V: The Long Road Home Through the Burning Valley of Old Kings, Deluxe Edition"), _it("40", "Digital Artbook", price="7.18 SAR")]
        _shop += [_it(str(60 + i_), "Costume %d" % i_, price="3.75 SAR") for i_ in range(6)]
        app_mod.game_dlc_facts = lambda p_, e_: {"store": "steam", "id": "55", "by": "win", "owned": {55, 21, 22, 23}, "local": _mine()}
        app_mod.dlc_saved = lambda *a_: None
        app_mod.dlc_save = lambda *a_: None
        app_mod.steam_dlc_fetch = lambda a_, m_=(): (_asked.append(list(m_)), {"t": time.time(), "items": _shop})[1]
        app_mod.steam_dlc_state = lambda a_: {"more": 0, "dlc": _mine()}
        app_mod.steamwin_dlc_set = lambda p_, a_, off_, pr, st: (_set.append(off_), _on.update({k: k not in off_ for k in _on}))
        w.toast = lambda *a_, **k_: _said.append(a_[0])
        w.open_url = _urls.append
        try:
            app_mod.lib_set(renpy, appid="55")
            w.open_game(renpy)
            assert w.addons_host.isHidden(), "ظهرت بطاقة الإضافات قبل محتواها"
            yield from until(lambda: w.addons_host.ready)
            assert _asked == [["21", "22", "23"]] and not w.addons_host.isHidden(), _asked
            _rows = lambda: {r_.addon: r_ for r_ in w.addons_host.findChildren(QtWidgets.QFrame) if hasattr(r_, "addon")}  # noqa: E731
            _btn = lambda i_: [b_ for b_ in _rows()[i_].findChildren(QtWidgets.QPushButton)][0]  # noqa: E731
            _txt = lambda x_: " ".join(l_.text() for l_ in x_.findChildren(QtWidgets.QLabel))  # noqa: E731
            assert "تملك 3 من 13" in _txt(w.addons_host), _txt(w.addons_host)
            assert "47 MB" in _txt(_rows()["21"]) and _btn("21").text() == "إزالة" and _btn("22").text() == "تثبيت"
            assert not _rows()["23"].findChildren(QtWidgets.QPushButton), "زر لإضافة بلا ملفات"
            assert "22.49 SAR" in _txt(_rows()["31"]) and "70" in _txt(_rows()["31"]) and "مجانية" in _txt(_rows()["32"])
            assert "لا سعر لها" in _txt(_rows()["33"]) and "لا تغيّر اللعبة" in _txt(_rows()["40"])
            _btn("31").click()
            assert _urls == ["https://store.steampowered.com/app/31/"], _urls
            assert _rows()["65"].isHidden()
            [b_ for b_ in w.addons_host.findChildren(QtWidgets.QPushButton) if "عرض الكل" in b_.text()][0].click()
            assert not _rows()["65"].isHidden()
            w.open_game_settings(renpy)  # زر «إدارة الإضافات» في إعدادات اللعبة: يفتح صفحتها على البطاقة
            w.addons_show(renpy)
            yield 400
            _y = w.addons_host.mapTo(w.game_scroll.viewport(), QtCore.QPoint(0, 0)).y()
            assert w.pages.currentIndex() == 4 and -20 <= _y < w.game_scroll.viewport().height() - 100, _y
            shot(w, "dlc_card")
            _was = w.size()
            for sz_ in ((1440, 900), (1040, 760), (820, 700)):  # البطاقة في عمود «عن اللعبة» وبعرضه، لا بعرض الصفحة كلها
                w.resize(*sz_)
                yield 300
                _span = lambda x_: (x_.mapTo(w, QtCore.QPoint(0, 0)).x(), x_.width())  # noqa: E731
                assert _span(w.addons_host) == _span(w.game_stage), (sz_, _span(w.addons_host), _span(w.game_stage))
                assert w.game_scroll.widget().width() <= w.game_scroll.viewport().width(), ("البطاقة وسّعت الصفحة عن النافذة", sz_, w.game_scroll.widget().width(), w.addons_host.minimumSizeHint().width(), w.width())
                shot(w, "dlc_card_%d" % sz_[0])
            w.resize(_was)
            yield 300
            w.addons_show(renpy)
            yield 200
            for r_ in _rows().values():
                assert r_.width() <= w.addons_host.width() and r_.height() >= r_.minimumSizeHint().height(), "صف إضافة مقصوص"
            _btn("22").click()  # التثبيت بلا سؤال، ولا يغيّر غيرها
            yield from until(lambda: _said and w.addons_host.ready)
            assert _set == [[]] and _btn("22").text() == "إزالة", (_set, _said)
            _btn("21").click()  # الإزالة تسأل (رسائل السؤال هنا تُجاب بنعم)
            yield from until(lambda: len(_said) == 2 and w.addons_host.ready)
            assert _set == [[], ["21"]] and _btn("21").text() == "تثبيت", (_set, _said)

            def _offline(*a_):
                raise OSError("offline")
            app_mod.steam_dlc_fetch = _offline
            w.open_game(renpy)
            yield from until(lambda: w.addons_host.ready)
            assert sorted(_rows()) == ["21", "22", "23"] and "تعذر الوصول إلى متجر Steam" in _txt(w.addons_host), _txt(w.addons_host)
            app_mod.game_dlc_facts = lambda p_, e_: None  # ليست من Steam: لا بطاقة، والزر يقول ذلك
            w.open_game(renpy)
            w.addons_show(renpy)
            yield from until(lambda: len(_said) == 3)
            assert w.addons_host.isHidden() and "لا إضافات" in _said[-1], _said
        finally:
            w.toast, w.open_url = _toast0, _open0
            for k, v in _keep.items():
                setattr(app_mod, k, v)
            app_mod.lib_set(renpy, appid=_e0.get("appid"))
        ok("✔ بطاقة إضافات لعبة Steam: المملوك والمتجر، والتثبيت والإزالة")

        state["step"] = "gog dlc"  # لعبة GOG: التغيير تنزيل كغيره، والبطاقة تقول ذلك حتى يكتمل
        _names = ("gog_dlc_fetch", "store_account")
        _keep = {k: getattr(app_mod, k) for k in _names}
        _went, _toast0, _resume0, _e0 = [], w.toast, w.dl_resume, app_mod.lib_get(renpy) or {}
        app_mod.store_account = lambda k_: {"name": "me"} if k_ == "gog" else _keep["store_account"](k_)
        app_mod.gog_dlc_fetch = lambda j_: {"t": time.time(), "owned": ["77", "78", "79"], "base": [1, 2],
                                            "parts": {"78": [5 << 20, 9 << 20], "79": [3 << 20, 4 << 20]}, "items": [
            _it("78", "North", url="https://www.gog.com/game/north"), _it("79", "East"),
            _it("80", "South", price="65.65 SAR", was="109.45 SAR", off=40, url="https://www.gog.com/game/south")]}
        w.toast = lambda *a_, **k_: None
        w.dl_resume = lambda k_: (_went.append(k_), app_mod.dl_update(k_, status="queued"))
        app_mod.dl_save(dict(app_mod.dl_load(), **{"gog:77": {
            "key": "gog:77", "base_key": "gog:77", "store": "gog", "id": "77", "title": "Hero", "dest": renpy, "status": "done",
            "gog_files": True, "installed_ver": "build:1|78", "files": [], "t": 1}}))
        try:
            w.open_game(renpy)
            yield from until(lambda: w.addons_host.ready)
            assert _btn("78").text() == "إزالة" and _btn("79").text() == "تثبيت" and "GOG" in _btn("80").text(), _txt(w.addons_host)
            assert "تملك 2 من 3" in _txt(w.addons_host) and "65.65 SAR" in _txt(_rows()["80"])
            _btn("79").click()
            yield from until(lambda: w.addons_host.ready and "التنزيلات الآن" in _txt(w.addons_host))
            _j = app_mod.dl_load()["gog:77"]
            assert _went == ["gog:77"] and _j["dlc_off"] == [] and _j["dlc_was"] == [], _j
            assert not _rows()["79"].findChildren(QtWidgets.QPushButton)
            app_mod.dl_update("gog:77", status="done", dlc_was=None)
            w.open_game(renpy)
            yield from until(lambda: w.addons_host.ready and _rows()["78"].findChildren(QtWidgets.QPushButton))
            _btn("78").click()
            assert app_mod.dl_load()["gog:77"]["dlc_off"] == ["78", "79"], app_mod.dl_load()["gog:77"]
        finally:
            w.toast, w.dl_resume = _toast0, _resume0
            for k, v in _keep.items():
                setattr(app_mod, k, v)
            app_mod.dl_save({k_: v_ for k_, v_ in app_mod.dl_load().items() if k_ != "gog:77"})
            w.open_game(renpy)
        ok("✔ بطاقة إضافات لعبة GOG: التثبيت والإزالة من التنزيلات")

        state["step"] = "epic dlc"  # لعبة Epic: ما تملكه وحده بلا أسعار، والإزالة من التنزيلات بعد تأكيد
        _keep = {k: getattr(app_mod, k) for k in ("epic_dlc_fetch", "store_account", "epic_game_for", "epic_ours")}
        _went[:] = []
        _er2 = {"Hero": {"install_path": renpy, "title": "Hero", "platform": "Windows"},
                "HeroDlc": {"install_path": renpy, "title": "Hero North", "is_dlc": True, "install_size": 9 << 20}}
        app_mod.store_account = lambda k_: {"name": "me"} if k_ == "epic" else _keep["store_account"](k_)
        app_mod.epic_ours = lambda: _er2
        app_mod.epic_game_for = lambda p_: ("Hero", _er2["Hero"]) if p_ == renpy else (None, None)
        app_mod.epic_dlc_fetch = lambda j_: {"t": time.time(), "owned": ["HeroDlc", "HeroTwo", "k9"], "parts": {
            "HeroDlc": [0, 9 << 20], "HeroTwo": [3 << 20, 4 << 20]}, "items": [
            app_mod._epic_item(j_, *x_) for x_ in (("HeroDlc", "Hero North"), ("HeroTwo", "Hero: East"), ("k9", "Hero Key"))]}
        w.toast, w.dl_resume = (lambda *a_, **k_: None), (lambda k_: (_went.append(k_), app_mod.dl_update(k_, status="queued")))
        app_mod.dl_save(dict(app_mod.dl_load(), **{"epic:Hero": {
            "key": "epic:Hero", "base_key": "epic:Hero", "store": "epic", "id": "Hero", "title": "Hero", "dest": renpy, "status": "done",
            "epic_files": True, "installed_ver": "1", "files": [], "t": 1}}))
        try:
            w.open_game(renpy)
            yield from until(lambda: w.addons_host.ready and "HeroTwo" in _rows())
            _t = _txt(w.addons_host)
            assert _btn("HeroDlc").text() == "إزالة" and _btn("HeroTwo").text() == "تثبيت", _t
            assert not _rows()["k9"].findChildren(QtWidgets.QPushButton) and "ولا ملفات لها" in _txt(_rows()["k9"]), _t
            assert "إضافاتك وحدها" in _t and "تملك 3" not in _t and "تعذر معرفة" not in _t, _t
            shot(w.addons_host, "addons_epic")
            _btn("HeroDlc").click()
            assert _went == ["epic:Hero"] and app_mod.dl_load()["epic:Hero"]["dlc_off"] == ["HeroDlc", "HeroTwo"], app_mod.dl_load()["epic:Hero"]
        finally:
            w.toast, w.dl_resume = _toast0, _resume0
            for k, v in _keep.items():
                setattr(app_mod, k, v)
            app_mod.dl_save({k_: v_ for k_, v_ in app_mod.dl_load().items() if k_ != "epic:Hero"})
            w.open_game(renpy)
        ok("✔ بطاقة إضافات لعبة Epic Games: المملوك وحده")

        state["step"] = "steam cloud conflict"  # «أي حفظ يبقى؟»: الوقتان، والاختيار يُطبَّق ثم تُشغَّل اللعبة، و«لاحقاً» لا يغيّر شيئاً
        _keep = {k: getattr(app_mod, k) for k in ("steam_cloud_conflicts", "steam_cloud_resolve")}
        _done, _again = [], []
        app_mod.steam_cloud_conflicts = lambda a_: [("s", int(time.time()) - 7200, int(time.time()) - 86400 * 3)]
        app_mod.steam_cloud_resolve = lambda a_, p_, k_: (_done.append(k_), app_mod.CACHE_DIR)[1]
        try:
            _cd = w.cloud_conflict_ui(renpy, lambda: _again.append(1))
            yield 150
            shot(_cd, "cloud_conflict")
            _txt = " ".join(l_.text() for l_ in _cd.findChildren(QtWidgets.QLabel))
            assert "حفظ هذا الجهاز (الأحدث)" in _txt and "حفظ السحابة (" not in _txt, _txt
            _cd.reject()
            yield 100
            assert not _done and not _again
            _cd = w.cloud_conflict_ui(renpy, lambda: _again.append(1))
            _cd.pick["cloud"].click()
            yield from until(lambda: _again)
            assert _done == ["cloud"], _done
        finally:
            for k, v in _keep.items():
                setattr(app_mod, k, v)
        ok("✔ تعارض الحفظ السحابي: اختيار ثم تشغيل")

        state["step"] = "steam achievements"  # بطاقة الإنجازات في صفحة اللعبة، وقائمتها معرّبة
        _keep = {k: getattr(app_mod, k) for k in ("steam_achievements", "steamwin_installed", "make_live_translator")}
        _e0 = dict(app_mod.lib_get(renpy) or {})

        class _Tr:
            def translate(self, xs):
                return {x: "معرّب " + x for x in xs}, 0
        _aic = os.path.join(app_mod.CACHE_DIR, "ach_icon")  # بلا امتداد، كما يحفظها ستيم
        _apm = QtGui.QPixmap(64, 64)
        _apm.fill(QtGui.QColor("#3aa0ff"))
        assert _apm.save(_aic, "JPG")
        app_mod.steam_achievements = lambda a_: [
            {"name": "Thrifty Spender", "desc": "Obtained 10,000 gil.", "hidden": False, "done": True, "t": 1772026243, "icon": _aic},
            {"name": "Secret", "desc": "Spoiler", "hidden": True, "done": False, "t": 0, "icon": ""}]
        app_mod.steamwin_installed = lambda: True
        app_mod.make_live_translator = lambda *a_: _Tr()
        try:
            app_mod.lib_set(renpy, appid="42", steamcmd=True)
            w.open_game(renpy)
            yield 200
            _b = next(b for b in w.game_body.findChildren(QtWidgets.QPushButton) if b.accessibleName() == "achAllBtn")
            _ai = next(x for x in w.game_body.findChildren(QtWidgets.QLabel) if x.toolTip() == "Thrifty Spender")
            assert _ai.pixmap().toImage().pixelColor(20, 20).blue() > 200, "أيقونة الإنجاز لا تظهر"
            shot(w, "ach_page")
            _b.click()
            _d = w.steam_dlg
            yield from until(lambda: any("معرّب Thrifty" in x.text() for x in _d.findChildren(QtWidgets.QLabel)))
            _t = [x.text() for x in _d.findChildren(QtWidgets.QLabel)]
            assert any("معرّب Thrifty" in x for x in _t), _t
            assert not any("Spoiler" in x for x in _t) and any("إنجاز مخفي" in x for x in _t), _t
            shot(_d, "ach_dialog")
            _d.close()
        finally:
            for k, v in _keep.items():
                setattr(app_mod, k, v)
            app_mod.lib_set(renpy, **{k: _e0.get(k) for k in ("appid", "steamcmd")})
        ok("✔ إنجازات Steam في صفحة اللعبة")

        state["step"] = "wolf live menu"  # زر الترجمة أثناء اللعب في قائمة لعبة WOLF
        _gm = w.build_game_menu(renpy, dict(app_mod.lib_get(renpy) or {"name": "renpy"}, engine="wolf"))
        _acts = [b_ for a_ in _gm.actions() for b_ in (a_.menu().actions() if a_.menu() else [a_])]  # في قائمة فرعية
        assert any("احتياطية تلقائية أثناء اللعب" in a_.text() and a_.isChecked() for a_ in _acts), "لعبة WOLF بلا زر الترجمة أثناء اللعب"
        _gm.deleteLater()
        ok("✔ لعبة WOLF: زر الترجمة أثناء اللعب")

        state["step"] = "menu icons"  # القوائم بأيقونات مرسومة: لا رمز تعبيري في أول أي عنصر (ومنها الفرعية)
        import unicodedata as _ud
        _gm = w.build_game_menu(renpy, app_mod.lib_get(renpy) or {"name": "renpy"})
        _left, _n = [], [0]

        def _walk(m_):
            app_mod_iconize(m_)
            for a_ in m_.actions():
                if a_.isSeparator():
                    continue
                t_ = a_.text().strip()
                if t_ and _ud.category(t_[0])[0] == "S":  # رمز (So/Sm…) في أول النص
                    _left.append(t_[:30])
                if not a_.icon().isNull():
                    _n[0] += 1
                if a_.menu() is not None:
                    _walk(a_.menu())
        app_mod_iconize = w._menu_icons and (lambda m_: m_.show() or m_.hide())
        _walk(_gm)
        _gm.deleteLater()
        assert not _left and _n[0] >= 5, "رموز تعبيرية باقية في قائمة اللعبة: %s (أيقونات: %d)" % (_left, _n[0])
        ok("✔ قائمة اللعبة: %d عنصراً بأيقونات مرسومة ولا رمز تعبيري" % _n[0])

        state["step"] = "shared library ui"
        w.open_game(rpgm)  # بطاقة «تعريب مشترك مطبّق» + زر المشاركة والتقييم
        yield 600
        w.shared_share_ui(rpgm)  # نافذة المشاركة (تُلغى تلقائياً في الفحص)
        yield 200
        w.shared_rate_ui(rpgm)
        yield 200
        assert ("dialog", "مشاركة التعريب") in boxes, "نافذة مشاركة التعريب لم تُفتح"
        ok("✔ نافذتا المشاركة والتقييم تفتحان")

        state["step"] = "pages"
        for i in (1, 2, 5, 3, 0):
            w.go(i)
            yield 300
        for _ in range(3):  # تنقّل سريع بين صفحات الألعاب والمكتبة (كما يفعل المستخدم بيد التحكم)
            for root in (renpy, rpgm):
                w.open_game(root)
                yield 60
                w.go(0)
                yield 40
        yield 600

        state["step"] = "rail follows window"  # الشريط الجانبي يتبع النافذة في اللحظة نفسها عند تغيير حجمها، لا بعدها بإطار
        w.go(0)
        yield 300
        _ph, _sd = w.rail_fx.ph, w.rail_fx.side
        _sz1 = w.size()
        for _wd in (1100, 1400, 980, _sz1.width()):
            w.resize(_wd, _sz1.height())
            QtWidgets.QApplication.sendPostedEvents(None, QtCore.QEvent.Type.LayoutRequest)  # التخطيط فقط، بلا مؤقتات
            _g = _ph.geometry()
            assert (_sd.geometry().right(), _sd.geometry().top(), _sd.height()) == (_g.right(), _g.top(), _g.height()), \
                "الشريط انفصل عن مكانه عند عرض %d: %s مقابل %s" % (_wd, _sd.geometry(), _g)
        for _ in range(2):  # زر الطي والتوسيع: الشريط والصفحة يتحركان معاً في اللحظة نفسها، لا واحد يسبق الآخر
            w.rail_btn.click()
            QtWidgets.QApplication.sendPostedEvents(None, QtCore.QEvent.Type.LayoutRequest)
            _g = _ph.geometry()
            assert (_sd.width(), _sd.geometry().right()) == (_g.width(), _g.right()), \
                "الشريط والصفحة لم يتحركا معاً عند الطي أو التوسيع: %s مقابل %s" % (_sd.geometry(), _g)
        yield 200
        ok("✔ الشريط الجانبي ملتصق بمكانه عند تغيير حجم النافذة وعند طيّه وتوسيعه")

        state["step"] = "game layouts"
        w.open_game(renpy)
        yield 500
        # شكل صفحة اللعبة يُختار من الإعدادات: «لوحة معلومات» يعيد ترتيب القطع نفسها («العب» تحت المعرض، واللوحة بجانبه)
        _glc = w.game_layout_cb
        assert w._gl_built == "bar" and [_glc.itemData(i_) for i_ in range(_glc.count())] == ["bar", "hub"]
        w.go(3)
        yield 200
        _glc.setCurrentIndex(_glc.findData("hub"))
        _glc.activated.emit(_glc.currentIndex())
        w.go(4)  # الرجوع لصفحة اللعبة يبنيها بالشكل الجديد
        yield 600
        assert w.pages.currentIndex() == 4 and w._gl_built == "hub", w._gl_built
        assert w.game_play.isVisible() and w.gp["bar"].isVisible(), "قطع الصفحة ناقصة في شكل لوحة المعلومات"
        assert w.game_play.mapTo(w, QtCore.QPoint(0, 0)).y() > w.game_stage.mapTo(w, QtCore.QPoint(0, w.game_stage.height())).y(), \
            "لوحة المعلومات: «العب» تحت المعرض"
        _gx = lambda x_: QtCore.QRect(x_.mapTo(w, QtCore.QPoint(0, 0)), x_.size())
        assert _gx(w.gp["bar"]).top() < _gx(w.game_stage).bottom() and not _gx(w.gp["bar"]).intersects(_gx(w.game_stage)), \
            "حالة التعريب بجانب المعرض، لا تحته حيث تُقصّ"
        _pt = w.game_play.text()  # خطوة تشغيل طويلة على الزر لا تقلب ترتيب الصفحة
        w.game_play.setProperty("pstate", "starting")
        w.game_play.setText("مزامنة الحفظ السحابي، 1:25 إلغاء التشغيل…")
        w.resize(1240, w.height())
        w.game_scroll.widget().on_width(1030)
        yield 100
        assert w.gp["bar"].mapTo(w, QtCore.QPoint(0, 0)).y() < w.game_play.mapTo(w, QtCore.QPoint(0, 0)).y(), "نص الزر قلب الترتيب"
        w.game_play.setProperty("pstate", "idle")
        w.game_play.setText(_pt)
        w.game_scroll.widget().on_width(w.game_scroll.viewport().width())
        yield 100
        shot(w, "game_page_hub")
        w.go(0)  # أول فتح لصفحة لعبة: مكانها ما زال بمقاسه الابتدائي (640) حتى تظهر
        w.game_scroll.resize(640, 480)
        w.open_game(renpy)
        yield 400
        assert w.game_scroll.viewport().width() > 1000 and w.game_scroll.widget().layout().contentsMargins().left() == 48 and \
            _gx(w.gp["bar"]).top() < _gx(w.game_stage).bottom(), "أول فتح للصفحة رُتّب لنافذة ضيقة"
        _sz0 = w.size()
        w.resize(820, 700)  # نافذة ضيقة: اللوحة تنزل تحت المعرض
        yield 300
        _sc = next(x_ for x_ in w.findChildren(QtWidgets.QScrollArea) if x_.widget() and x_.widget().isAncestorOf(w.game_stage)
                   and x_.isVisible())
        assert _sc.widget().width() <= _sc.viewport().width(), "الصفحة أعرض من النافذة فتُقصّ البطاقة الجانبية"
        assert _gx(w.gp["bar"]).top() > _gx(w.game_play).bottom(), "نافذة ضيقة: التعريب تحت «العب» مباشرة"
        assert _gx(w.game_play).bottom() < w.height(), "«العب» مقصوص أسفل النافذة القصيرة"
        shot(w, "game_page_hub_narrow")
        w.resize(_sz0)
        _glc.setCurrentIndex(_glc.findData("bar"))
        _glc.activated.emit(_glc.currentIndex())
        w.open_game(w.game_path)
        yield 400
        assert w._gl_built == "bar" and w.game_play.isVisible()
        # صفحة بطول النافذة تقريباً: ارتفاع المعرض يتبع عرضها، فظهور شريط التمرير كان يغيّر العرض ويخفيه بلا نهاية (انهيار على Mac)
        for _x in range(-16, 20, 2):
            _vp = w.game_scroll.viewport()
            w.resize(_sz0.width(), w.height() - _vp.height() + w.game_scroll.widget().heightForWidth(_vp.width()) + _x)
            w.open_game(w.game_path)
            assert w.game_scroll.viewport().width() == _vp.width() == w.game_scroll.widget().width(), (_x, _vp.width())
            yield 0
        w.resize(_sz0)
        yield 200
        _chk = lambda: any("فحص التعريب" in b_.text() for b_ in w.game_body.findChildren(QtWidgets.QPushButton))  # noqa: E731
        _gp0 = w.game_path
        for _e in [x for x in app_mod.lib_load() if os.path.isdir(x["path"]) and not x.get("original")][:12]:
            w.open_game(_e["path"])
            yield 30
            assert _chk() == (app_mod.game_status(_e)[1] != "plain"), "زر «فحص التعريب» للعبة %s" % _e.get("name")
        w.open_game(_gp0)
        yield 100
        # صورة المستخدم (5.148.0): خطأ أثناء بناء الصفحة («Too many open files») ترك «العب» وبطاقة الملاحظات نافذتين طافيتين
        _tl0 = set(QtWidgets.QApplication.topLevelWidgets())
        _body0 = w.game_body

        def _boom(*a_, **k_):
            raise OSError(24, "Too many open files")
        w.game_layout = _boom
        try:
            w.open_game(w.game_path)
            raise AssertionError("الخطأ ابتُلع بصمت: يجب أن يصل لمعالج الأخطاء ليُسجَّل")
        except OSError:
            pass
        del w.game_layout
        yield 150
        _stray = [x for x in QtWidgets.QApplication.topLevelWidgets() if x not in _tl0 and x.isVisible()]
        assert not _stray, "بقيت قطع من صفحة اللعبة نوافذ طافية بعد فشل بنائها: %s" % [type(x).__name__ for x in _stray]
        assert w.game_body is _body0 and w.game_play.isVisible(), "الصفحة السابقة يجب أن تبقى سليمة بعد فشل بناء الجديدة"
        w.open_game(w.game_path)
        yield 300
        assert w.game_play.isVisible() and w.game_play.window() is w
        w.go(0)
        yield 200
        ok("✔ شكل صفحة اللعبة: مدمج ولوحة معلومات، وفشل البناء لا يترك نوافذ طافية")

        state["step"] = "dialogs"  # النوافذ: هيكل واحد وحقول واحدة وأزرار في مكان واحد
        _seen = []
        _ex0 = QtWidgets.QDialog.exec

        def _look(self_):
            self_.show()
            QtWidgets.QApplication.processEvents()
            _seen.append(self_)
            shot(self_, "dialog-%d" % len(_seen))
            assert self_.layoutDirection() == Qt.LayoutDirection.RightToLeft, self_.windowTitle()
            _fl = [x for x in self_.findChildren(QtWidgets.QFrame) if x.objectName() == "dsField"]
            assert len(_fl) >= 2, "نافذة «%s» بلا حقول موحّدة" % self_.windowTitle()
            _bs = {b_.objectName() for b_ in self_.findChildren(QtWidgets.QPushButton)}
            assert "accent" in _bs and "quiet" in _bs, "أزرار «%s» ليست بالشكل الموحّد: %s" % (self_.windowTitle(), _bs)
            assert not self_.findChildren(QtWidgets.QDialogButtonBox), "أزرار النظام بدل أزرار البرنامج"
            self_.hide()
            return 0
        QtWidgets.QDialog.exec = _look
        try:
            w.go(1)
            yield 200
            w.gloss_quick_add()
            w.find_replace()
            w.f95_login_dialog(manual=True)
        finally:
            QtWidgets.QDialog.exec = _ex0
        assert len(_seen) == 3, len(_seen)
        # رسائل التأكيد والتنبيه (نحو 220 موضعاً) ونوافذ أزرار النظام: تُوحَّد في مكان واحد عند ظهورها
        _mb = QtWidgets.QMessageBox(w)
        _mb.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        _mb.setWindowTitle("إزالة التعريب")
        _mb.setText("إزالة تعريب «Harold's Quest»؟")
        _mb.setInformativeText("ترجع ملفات اللعبة الأصلية، وتبقى الترجمات محفوظة لإعادة التعريب.")
        _y = _mb.addButton("أزل التعريب", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        _n = _mb.addButton("إلغاء", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        _mb.show()
        yield 200
        assert _mb.layoutDirection() == Qt.LayoutDirection.RightToLeft, "رسالة التأكيد ليست باتجاه عربي"
        assert (_y.objectName(), _n.objectName()) == ("accent", "quiet"), (_y.objectName(), _n.objectName())
        # عرض أدنى على النص نفسه يجعل Qt يظنه يكفيه، فلا يلفّه: رسائل طويلة ظهر منها 320 نقطة على شاشات أعرض من 840
        # (ماك المستخدم، 5.166.0). شاشة الفحص 800 تخفي ذلك، فنفحص السبب
        assert _mb.findChild(QtWidgets.QLabel, "qt_msgbox_label").minimumWidth() < 100
        assert _mb.property("ds_icon") == "alert", "أيقونة النظام بدل أيقونة البرنامج المرسومة"
        shot(_mb, "message-box")
        _mb.close()
        _dg = QtWidgets.QDialog(w)
        _bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel, _dg)
        _dg.show()
        yield 100
        _okb, _cb = _bb.button(QtWidgets.QDialogButtonBox.StandardButton.Ok), _bb.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        assert (_okb.objectName(), _cb.objectName()) == ("accent", "quiet") and _cb.text() == "إلغاء" and _okb.text() == "موافق", \
            (_okb.objectName(), _cb.objectName(), _okb.text(), _cb.text())
        _dg.close()
        w.go(0)
        yield 150
        ok("✔ النوافذ والرسائل: حقول وأزرار وأيقونات موحّدة")

        state["step"] = "steam settings"  # الإعدادات ← ستيم: القيم من ملفاته، والخيار يُطبَّق ويقول ما حدث، والمفتاح
        _keep = {n_: getattr(app_mod, n_) for n_ in ("steamwin_installed", "steam_agent_known", "steam_cloud_on", "steam_regions",
                                                     "steam_region", "steam_hidden_ids", "steam_cache_size", "steam_setting_set",
                                                     "steam_repair", "steam_key_activate")}
        _set, _q0, _toast0, _said, _ans = [], QtWidgets.QMessageBox.question, w.toast, [], [QtWidgets.QMessageBox.StandardButton.No]
        app_mod.steamwin_installed = app_mod.steam_agent_known = app_mod.steam_cloud_on = lambda: True
        app_mod.steam_regions = lambda: [("126", "السعودية - الرياض"), ("127", "الإمارات"), ("44", "أمريكا - Washington, DC")]
        app_mod.steam_region, app_mod.steam_cache_size = (lambda: "127"), (lambda: 900 << 20)
        app_mod.steam_hidden_ids = lambda: {"1", "2", "3"}
        app_mod.steam_setting_set = lambda k_, v_: (_set.append((k_, v_)), v_ != "44")[1]
        app_mod.steam_repair = lambda: 5 << 20
        QtWidgets.QMessageBox.question = lambda *a_, **k_: _ans[0]
        w.toast = lambda *a_, **k_: _said.append(a_)
        _host = QtWidgets.QWidget()
        try:
            _hv, _sm0 = QtWidgets.QVBoxLayout(_host), (w.store_set["steam"], w.steam_set)
            for c_ in w.platform_section("steam"):
                _hv.addWidget(c_)
            w.steam_timer.stop()
            _s = w.steam_set
            assert not _s.cloud.isEnabled() and not _s.region.isEnabled()  # لا تُغيَّر قيمة قبل قراءتها
            _host.resize(640, 900)
            _host.show()
            w.steam_settings_load()
            yield from until(lambda: _s.region.isEnabled())
            assert (_s.region.currentData(), _s.region.count(), _s.cloud.isChecked()) == ("127", 3, True) and not _set
            assert "ثلاث" in _s.hide_note.text() or "3" in _s.hide_note.text(), _s.hide_note.text()
            assert "900" in _s.fix_note.text(), _s.fix_note.text()
            shot(_host, "steam-settings")
            _s.region.setCurrentIndex(0)
            yield from until(lambda: _s.region.isEnabled() and _set)
            assert _set == [("region", "126")] and "الرياض" in w.statusBar().currentMessage(), (_set, w.statusBar().currentMessage())
            _s.region.setCurrentIndex(2)  # لعبة تعمل: ينتظر
            yield from until(lambda: "لعبة تعمل" in w.statusBar().currentMessage())
            _s.cloud.setChecked(False)  # يسأل أولاً؛ «لا» تعيده
            assert _s.cloud.isChecked() and len(_set) == 2
            _ans[0] = QtWidgets.QMessageBox.StandardButton.Yes
            _s.cloud.setChecked(False)
            yield from until(lambda: len(_set) == 3)
            assert _set[-1] == ("cloud", "0")
            _s.fix.click()
            yield from until(lambda: _said)
            assert "أُصلحت" in _said[0][0] and _s.fix.isEnabled(), _said
            _keys = []

            def _act(k_):
                _keys.append(k_)
                if len(_keys) == 1:
                    raise app_mod.StoreError("المفتاح مستعمل في حساب آخر.")
                return ["Portal"]
            app_mod.steam_key_activate = _act
            w.steam_key_dialog()
            _d = w.steam_key_dlg
            _d.ok.click()
            assert not _keys and _d.msg.isVisible(), "مفتاح فارغ أُرسل"
            _d.key.setText("aaaaa bbbbb ccccc")
            _d.ok.click()
            yield from until(lambda: "حساب آخر" in _d.msg.text())
            shot(_d, "steam-key")
            assert _d.ok.isEnabled() and _keys == ["AAAAA-BBBBB-CCCCC"], _keys
            _sr, w.stores_refresh = w.stores_refresh, lambda *a_: _said.append(("refresh",))
            _d.ok.click()
            yield from until(lambda: ("refresh",) in _said)
            del w.stores_refresh
            assert any("Portal" in str(x_) for x_ in _said), _said
        finally:
            _host.close()
            w.store_set["steam"], w.steam_set = _sm0
            QtWidgets.QMessageBox.question, w.toast = _q0, _toast0
            for k_, v_ in _keep.items():
                setattr(app_mod, k_, v_)
        ok("✔ الإعدادات ← Steam: السحابة والمنطقة والمفتاح والإصلاح")

        state["step"] = "sections"  # الأقسام الستة: «التنزيلات» صفحة وحدها، و«الترجمة» بتبويباتها الثلاثة
        tr_nav = w.navs[w.nav_page.index(5)]
        w.navs[w.nav_page.index(app_mod.PAGE_DOWNLOADS)].click()
        yield 300
        assert w.pages.currentIndex() == app_mod.PAGE_DOWNLOADS and not w.tr_tabs.isVisible(), "«التنزيلات» لم تفتح من الشريط"
        assert not hasattr(w, "ops_dl_all") and not any(k_[0] == "dl" for k_ in w.ops_rows), "التنزيلات ما زالت في صفحة الترجمة"
        shot(w, "downloads_page")
        tr_nav.click()
        yield 300
        assert w.pages.currentIndex() == 5 and w.tr_tabs.isVisible() and w.tr_seg.btns[5].isChecked(), "«الترجمة» لم تفتح بتبويباتها"
        shot(w, "translation_running")
        w.tr_seg.btns[2].click()
        yield 300
        assert w.pages.currentIndex() == 2 and tr_nav.isChecked() and w.tr_seg.btns[2].isChecked(), "تبويب «المسرد»"
        shot(w, "translation_glossary")
        w.tr_seg.btns[1].click()
        yield 300
        assert w.pages.currentIndex() == 1 and tr_nav.isChecked() and w.tr_seg.btns[1].isChecked(), "تبويب «مراجعة الترجمة»"
        shot(w, "translation_review")
        tr_nav.click()  # وأنت في أحد تبويبات القسم: الضغط على القسم لا ينقلك
        yield 200
        assert w.pages.currentIndex() == 1
        w.go(0)
        yield 300
        assert not w.tr_tabs.isVisible() and w.navs[0].isChecked()
        ok("✔ الأقسام: «التنزيلات» وحدها، و«الترجمة» بتبويبات الجاري والمراجعة والمسرد")

        state["step"] = "screen translation"
        from PySide6 import QtGui
        w.navs[w.nav_page.index(app_mod.PAGE_SCREEN)].click()  # قسم «ترجمة الشاشة» صفحة وحدها
        yield 300
        shot(w, "screen_page")
        assert w.pages.currentIndex() == app_mod.PAGE_SCREEN and "screen" not in w.set_secs and w.screen_go_btn.isVisible(), \
            "صفحة ترجمة الشاشة لم تفتح من الشريط"
        fake_paras = [{"text": "Welcome to the village, traveler.", "x": 40, "y": 300, "w": 500, "h": 60, "lh": 30,
                       "n": 2},
                      {"text": "New Game", "x": 600, "y": 40, "w": 120, "h": 26, "lh": 26, "n": 1}]
        ocr_calls = []
        app_mod.ocr_image = lambda png, be, lang="auto", cut=None: (ocr_calls.append(png), [dict(p) for p in fake_paras])[1]
        read_ = app_mod.GameLang.read

        def plain_read(self, png, be, cut=None):  # القراءة المصنوعة هنا؛ معرفة اللغة لها خطوتها
            self.sure = True
            return app_mod.ocr_image(png, be, self.lang, cut)
        app_mod.GameLang.read = plain_read
        app_mod.screen_backend = lambda: ("test", "")
        app_mod.mac_screen_access = lambda request=False: True

        def fake_grab(win, n=[0]):
            n[0] += 1
            img = QtGui.QImage(800, 450, QtGui.QImage.Format.Format_RGB32)
            img.fill(QtGui.QColor(20, 30 + (n[0] % 2) * 8, 40))  # صورة تتغير: كل لقطة تُقرأ
            return img
        fwin = {"id": -1, "pid": 0, "owner": "Test", "title": "Test Game", "x": 120, "y": 120, "w": 800, "h": 450}
        for rnd in (1, 2):
            s_ = w.screen_start(renpy, win=fwin, grab=fake_grab)
            assert s_ is not None and w.screen is s_, "ترجمة الشاشة لم تبدأ"
            t_end = time.time() + 30
            while len(s_.overlay.items) < 2:
                assert time.time() < t_end, "الترجمة لم تظهر في الطبقة (%d عنصر، قراءات %d، خطأ: %s)" % (
                    len(s_.overlay.items), len(ocr_calls), s_.last_err)
                yield 150
            assert all(H.has_arabic(it["text"]) for it in s_.overlay.items), "نص الطبقة ليس عربياً"
            assert s_.overlay.isVisible() and s_.overlay.geometry().width() == 800, "الطبقة ليست فوق النافذة"
            assert w.screen_btn.accessibleName() == "ترجمة الشاشة (تعمل الآن)" and w.screen_go_btn.text() == "أوقف ترجمة الشاشة", w.screen_btn.accessibleName()
            its_ = s_.overlay.items
            assert {x_["mode"] for x_ in its_} == {"erase"}, "الافتراضي: يُمحى الأصل وتُكتب العربية مكانه: %s" % [x_["mode"] for x_ in its_]
            for x_, p_ in zip(its_, sorted(s_.paras, key=lambda q: -len(q["src"]))):
                box_ = QtCore.QRectF(p_["x"], p_["y"], p_["w"], p_["h"])
                assert x_["rect"].adjusted(-1, -1, 1, 1).contains(box_), "الأصل يظهر خلف الترجمة"
                pc = s_.overlay.grab().toImage().pixelColor(int(box_.left()) + 2, int(box_.top()) + 2)
                assert pc.blue() == 40 and pc.red() == 20 and pc.alpha() == 255, "لون المحو: %s" % pc.name()
            talk_ = its_[0]
            assert talk_["ink"].right() > 700 and talk_["size"] >= 20, "الحوار من يمين اللوحة وبحجم الأصل: %s %s" % (
                talk_["ink"], talk_["size"])
            shot(s_.overlay, "screen_overlay")
            s_.overlay.blend = False  # خيار «صندوق بلون اللعبة»
            s_.render()
            yield 100
            it = s_.overlay.items[0]
            pc = s_.overlay.grab().toImage().pixelColor(int(it["rect"].left()) + 3, int(it["rect"].center().y()))
            assert it["mode"] == "box" and pc.blue() == 40 and pc.red() == 20 and pc.alpha() == 255, "لون الصندوق: %s" % pc.name()
            # شاشة بداية Loren: رسالتان فوق رسم. صندوق بلون الرسم لكل واحدة، يغطي الأصل كله ولا يمس الأخرى
            s_.overlay.blend = True
            art_ = {"bg": [[(120, 60, 30)] * 16] * 4, "fg": (255, 250, 230), "base": (0, 0, 0), "box": (66, 33, 16), "busy": 30,
                    "faint": False, "room": (0, 0, 0, 0)}
            two_ = [(180, 230, 420, 26, 26, 1, "التوسعة: تم تفعيل قلعة نمار الكبيرة", art_),
                    (240, 278, 300, 26, 26, 1, "تم تفعيل النسخة الكاملة من اللعبة", art_)]
            s_.overlay.set_items(two_)
            a_, b_ = s_.overlay.items
            im_ = s_.overlay.grab().toImage()
            assert a_["mode"] == b_["mode"] == "box" and not a_["rect"].intersects(b_["rect"]), (a_["rect"], b_["rect"])
            for x_, t_ in zip((a_, b_), two_):
                assert x_["rect"].contains(QtCore.QRectF(*t_[:4])) and x_["rect"].contains(x_["ink"]), "النص خارج صندوقه"
                pc = im_.pixelColor(int(x_["rect"].left()) + 8, int(x_["rect"].top()) + 3)
                assert (pc.red(), pc.green(), pc.blue(), pc.alpha()) == (66, 33, 16, 255), "صندوق أسود أو شفاف: %s" % pc.name()
            # نص أطول بكثير من مكانه: يُصغَّر ويُلفّ، ولا يخرج من النافذة ولا يغطي ما تحته
            flat_ = dict(art_, busy=0, box=(20, 30, 40), base=(20, 30, 40))
            s_.overlay.set_items([(500, 200, 60, 24, 24, 1, "ترجمة طويلة جداً لا تتسع في مكان كلمة واحدة قصيرة أبداً", flat_),
                                  (500, 236, 60, 24, 24, 1, "حفظ", flat_)])
            a_, b_ = s_.overlay.items
            assert not a_["ink"].intersects(b_["ink"]) and a_["ink"].left() >= 0 and a_["ink"].right() <= 800, (a_["ink"], b_["ink"])
            # عمودان على خلفية واحدة (شاشة أسلوب اللعب في Loren): كل ترجمة في عمودها، وفي الوسط كالأصل، وبحجم واحد
            cols_ = [{"x": 60, "y": 100, "w": 300, "h": 50, "lh": 24, "look": dict(flat_, mid=True, room=(60, 430, 20, 30))},
                     {"x": 440, "y": 100, "w": 300, "h": 50, "lh": 24, "look": dict(flat_, mid=True, room=(430, 60, 20, 30))}]
            app_mod.clamp_rooms(cols_)
            s_.overlay.set_items([(c_["x"], c_["y"], c_["w"], c_["h"], c_["lh"], 2, t_, c_["look"]) for c_, t_ in zip(cols_, (
                "تكتسب الشخصيات نقطة مهارة جديدة في كل مستويين",
                "للاعبين الذين يرغبون في البدء بالعديد من المهارات المعروفة لتجربة المجموعات، وهم على استعداد"))])
            a_, b_ = s_.overlay.items
            assert not a_["ink"].intersects(b_["ink"]) and a_["ink"].right() < 400 < b_["ink"].left(), (a_["ink"], b_["ink"])
            assert abs(a_["ink"].center().x() - 210) < 3 and a_["size"] == b_["size"], (a_["ink"], a_["size"], b_["size"])
            # الخلفية وحدها تغيّرت (المؤشر ابتعد عن الزر): لون المحو يتبعها بلا قراءة جديدة
            im_ = QtGui.QImage(800, 450, QtGui.QImage.Format.Format_RGB32)
            im_.fill(QtGui.QColor(60, 70, 80))
            geom_ = {"x": 120, "y": 120, "w": 800, "h": 450}
            _old, new_ = s_._relook(im_, geom_)
            assert _old is s_.paras and new_[0]["look"]["bg"][0][0] == (60, 70, 80), new_[0]["look"]
            keep_, s_.paras = s_.paras, new_
            assert s_._relook(im_, geom_) is None, "إعادة رسم بلا تغيّر"
            s_.paras = keep_
            # خلفية تتحرك وراء نص ثابت: صندوق بلون ثابت لا يومض
            s_.scene = {}
            for n_ in range(5):
                ps_ = [{"src": "Hold the gate!", "y": 300, "lh": 30,
                        "look": dict(flat_, bg=[[(20 + 60 * (n_ % 2), 30, 40)] * 16] * 4, box=(20 + 60 * (n_ % 2), 30, 40))}]
                s_._settle(ps_)
            assert ps_[0]["look"].get("moving"), "الخلفية المتحركة لم تُكشف"
            last_ = ps_[0]["look"]["box"]
            ps_ = [dict(ps_[0], look=dict(flat_, bg=[[(90, 90, 90)] * 16] * 4, box=(90, 90, 90)))]
            s_._settle(ps_)
            assert ps_[0]["look"]["box"] == last_, "لون الصندوق يومض مع الحركة"
            s_.render()
            # انتقل اللاعب إلى برنامج آخر: تختفي الترجمة ويتوقف التصوير، وتعود مع أول لقطة بعد رجوعه
            gv_ = app_mod.game_view
            try:
                app_mod.game_view = lambda win: ("covered", None)
                s_.watch()
                while s_.busy:
                    yield 50
                yield 400
                n0_ = len(ocr_calls)
                im_ = s_.overlay.grab().toImage().convertToFormat(QtGui.QImage.Format.Format_ARGB32)
                assert not any(bytes(im_.constBits())), "الترجمة ما زالت فوق برنامج آخر"
                yield 2000
                assert len(ocr_calls) == n0_, "القراءة مستمرة واللاعب خارج اللعبة"
                app_mod.game_view = lambda win: ("front", None)
                s_.watch()
                t_end = time.time() + 15
                while s_.overlay.away or len(s_.overlay.items) < 2:
                    assert time.time() < t_end, "الترجمة لم تعد بعد الرجوع للعبة"
                    yield 100
                assert len(ocr_calls) > n0_
            finally:
                app_mod.game_view = gv_
            if rnd == 2:
                assert s_.n_tr == 0, "المرة الثانية يجب أن تأتي الترجمات من الذاكرة المحفوظة"
            yield 300
            w.screen_toggle()  # الاختصار: إيقاف
            yield 200
            assert w.screen is None and not s_.alive, "إيقاف ترجمة الشاشة لم يعمل"
        # سطر حوار جديد (تغيّر صغير في صندوق الحوار) يعيد القراءة — تقرير الماك: «تبدأ ثم تتوقف»
        state["step"] = "screen small change"

        def dialog_grab(win, n=[0]):
            n[0] += 1
            img = QtGui.QImage(800, 450, QtGui.QImage.Format.Format_RGB32)
            img.fill(QtGui.QColor(20, 30, 40))
            p_ = QtGui.QPainter(img)
            p_.fillRect(60 + (n[0] % 3) * 60, 380, 40, 10, QtGui.QColor(240, 240, 240))  # «كلمات» تتغير
            p_.end()
            return img
        s_ = w.screen_start(renpy, win=fwin, grab=dialog_grab)
        n0 = len(ocr_calls)
        t_end = time.time() + 5  # أقل من القراءة الاحتياطية كل 6 ثوانٍ: التغيّر نفسه يعيد القراءة
        while len(ocr_calls) < n0 + 3:
            assert time.time() < t_end, "تغيّر صغير في صندوق الحوار لم يُعِد القراءة (%d قراءة)" % (len(ocr_calls) - n0)
            yield 150
        yield 600
        w.screen_toggle()
        yield 200
        ok("✔ ترجمة الشاشة: سطر حوار جديد يعيد القراءة (لا تتوقف بعد أول جملة)")
        # لينكس وستيم دك: القارئ بطيء، فيُقرأ صندوق الحوار الذي تغيّر وحده وتبقى القائمة كما قُرئت
        state["step"] = "screen partial read"
        sizes_, ocr_ = [], app_mod.ocr_image

        def part_ocr(png, be, lang="auto", cut=None):
            sizes_.append(QtGui.QImage(png).size())
            if len(sizes_) == 1:
                return [dict(fake_paras[1]), dict(fake_paras[1], text="Hold the gate!", x=60, y=370, w=300)]
            return [dict(fake_paras[1], text="Run to the bridge!", x=20, y=20, w=300)]
        app_mod.ocr_image = part_ocr
        s_ = w.screen_start(renpy, win=fwin, grab=dialog_grab)
        s_.backend = "rapidocr"
        t_end = time.time() + 15
        while len(sizes_) < 3 or len(s_.overlay.items) < 2:
            assert time.time() < t_end, "الجزء المتغير لم يُقرأ: %s %s" % (sizes_, s_.last_err)
            yield 100
        assert sizes_[0].width() == 800 and sizes_[1].height() < 200, "قُرئت الشاشة كلها: %s" % sizes_
        ps_ = {p_["src"]: p_ for p_ in s_.paras}
        assert set(ps_) == {"New Game", "Run to the bridge!"} and ps_["Run to the bridge!"]["y"] > 300, ps_
        w.screen_toggle()
        app_mod.ocr_image = ocr_
        yield 200
        ok("✔ ترجمة الشاشة: يُقرأ الجزء الذي تغيّر وحده، ويبقى ما خارجه")
        # حوار يُكتب حرفاً حرفاً (25 حرفاً في الثانية) ومشهد يتحرك فوقه: كل جملة تُطلب وتُعرض مرة واحدة
        state["step"] = "screen typed dialogue"
        lines_ = ["The captain said the northern road is closed. We must cross the frozen lake before sunrise.",
                  "Bring two lanterns, and do not wake the guards.", "Is somebody hiding behind the old mill?"]
        t0_, tick_ = time.time(), [0]

        def typed_():
            t_ = time.time() - t0_
            for l_ in lines_:
                n_ = int(t_ * 25)
                if n_ < len(l_) + 50:  # تبقى ثانيتين بعد أن تكتمل
                    return l_[:max(1, n_)]
                t_ -= (len(l_) + 50) / 25.0
            return lines_[-1]

        def typed_grab(win):
            tick_[0] += 1
            img = QtGui.QImage(800, 450, QtGui.QImage.Format.Format_RGB32)
            img.fill(QtGui.QColor(20, 30, 40))
            p_ = QtGui.QPainter(img)
            p_.fillRect((tick_[0] * 60) % 700, 60, 80, 80, QtGui.QColor(200, 90, 40))  # المشهد يتحرك
            f_ = QtGui.QFont()
            f_.setPixelSize(22)
            p_.setFont(f_)
            p_.setPen(QtGui.QColor(240, 240, 240))
            now_ = typed_()
            p_.drawText(QtCore.QRect(60, 340, 680, 80), Qt.TextFlag.TextWordWrap, now_)
            p_.end()
            img.setText("line", now_)
            return img
        reads_, ocr_ = [], app_mod.ocr_image

        def typed_ocr(png, be, lang="auto", cut=None):
            now_ = QtGui.QImage(png).text("line")
            reads_.append(now_)
            n_ = 1 + len(now_) // 60
            return [{"text": now_, "x": 60, "y": 344, "w": min(660, 11 * len(now_)), "h": 26 * n_, "lh": 24, "n": n_}]
        app_mod.ocr_image = typed_ocr
        s_ = w.screen_start(renpy, win=fwin, grab=typed_grab)
        s_.timer.setInterval(700)  # خيار «سريعة»: أكثر ما يظهر معه الوميض
        asked_, shown_ = [], []
        sub_, set_ = s_.tr.submit, s_.overlay.set_items
        s_.tr.submit = lambda text, *a: (asked_.append(text), sub_(text, *a))
        s_.overlay.set_items = lambda items: (shown_.append(items[0][6] if items else ""), set_(items))
        t_end = time.time() + 30
        while time.time() - t0_ < sum(len(l_) + 50 for l_ in lines_) / 25.0:
            assert time.time() < t_end
            yield 100
        app_mod.ocr_image = ocr_
        w.screen_toggle()
        yield 200
        steps_ = [x_ for i_, x_ in enumerate(shown_) if x_ and (i_ == 0 or shown_[i_ - 1] != x_)]
        ok("حوار يُكتب: %d لقطة، %d قراءة، %d طلب، %d ترجمة معروضة" % (tick_[0], len(reads_), len(asked_), len(steps_)))
        full_ = [l_ for l_ in asked_ if l_ in lines_]
        assert sorted(full_) == sorted(lines_), "جمل كاملة لم تُطلب مرة واحدة: %s" % asked_
        assert len(asked_) <= 9, "طلبات لنصف جملة: %s" % asked_
        assert len(steps_) == 3, "الترجمة تومض: %s" % steps_
        ok("✔ ترجمة الشاشة: الحوار الذي يُكتب حرفاً حرفاً يُترجم حين يكتمل، بلا وميض")
        # لغة اللعبة: لا يختارها اللاعب. تُعرف من الشاشة، وتُحفظ لهذه اللعبة فتبدأ بها الجلسة التالية
        state["step"] = "screen language"
        ja_ = ["Lorenは夜明けからあなたを待っています。", "Lorenの剣を持って、村を出なさい。"]  # المترجم الوهمي يعرّب اللاتيني
        langs_, looks_ = [], []

        def ja_rows():
            return [{"text": ja_[(len(langs_) + len(looks_)) // 4 % 2], "x": 40, "y": 300, "w": 500, "h": 30, "lh": 30, "n": 1}]

        def ja_look(png, be, lang, other=True):
            looks_.append(lang)
            return ja_rows(), "ja", False
        look_, ocr_ = app_mod.screen_look, app_mod.ocr_image
        app_mod.screen_look = ja_look
        app_mod.ocr_image = lambda png, be, lang="auto", cut=None: (langs_.append(lang), ja_rows())[1]
        app_mod.GameLang.read = read_
        key_ = app_mod.screen_mem_key(renpy, fwin)
        for rnd in (1, 2):
            s_ = w.screen_start(renpy, win=fwin, grab=fake_grab)
            assert s_.lang.lang == ("auto" if rnd == 1 else "ja"), s_.lang.lang
            n_ = len(langs_)
            t_end = time.time() + 20
            while len(langs_) < n_ + 1 or not s_.overlay.items:
                assert time.time() < t_end, "اللغة لم تثبت: %s %s %s" % (looks_, langs_, s_.last_err)
                yield 100
            w.screen_toggle()
            yield 200
        assert set(langs_) == {"ja"} and app_mod.screen_lang_get(key_) == "ja", (langs_, looks_)
        app_mod.screen_look, app_mod.ocr_image, app_mod.GameLang.read = look_, ocr_, plain_read
        ok("✔ ترجمة الشاشة: لغة اللعبة تُعرف وحدها وتُحفظ (%d نظرة، ثم القراءة بها)" % len(looks_))
        # السياق: خيارات تكمل جملة المتكلم، وخاصية Will بين الخصائص، وخدمة اللاعب تحسّن ما غاب عن الشاشة فقط
        state["step"] = "screen context"

        def row_(t, y, w_=400, x=60):
            return {"text": t, "x": x, "y": y, "w": w_, "h": 24, "lh": 24, "n": 1}
        scene_ = [[row_("Elenor", 330, 80), row_("Bandits wanted me to join them, and I...", 360, 600), row_("Strength 05", 40, 110, 640),
                   row_("Skill 14", 80, 80, 640), row_("Will 12", 120, 70, 640)],
                  [row_("...refused, but still helped them that night.", 100, 520),
                   row_("...reported them to the authorities at dawn.", 140, 520)]]
        now_, asked_, refined_ = [0], [], []
        app_mod.ocr_image = lambda png, be, lang="auto", cut=None: [dict(x_) for x_ in scene_[now_[0]]]

        class FakeAI:
            halt, scene = None, ""

            def translate(self, texts, stop=None):
                refined_.append((list(texts), self.scene))
                return {t_: "ترجمة محسّنة" for t_ in texts}, []
        ais_, make_, wait_ = app_mod.screen_ai_services, app_mod.make_translator, app_mod.ScreenRefiner.WAIT
        app_mod.screen_ai_services = lambda c, root=None: ["deepseek"]
        app_mod.make_translator = lambda c, root=None: FakeAI() if c["provider"] == "deepseek" else make_(c, root)
        app_mod.ScreenRefiner.WAIT = 0.2
        try:
            s_ = w.screen_start(renpy, win=fwin, grab=fake_grab)
            sub_ = s_.tr.submit
            s_.tr.submit = lambda text, *a: (asked_.append(text), sub_(text, *a))
            t_end = time.time() + 30
            line_ = scene_[0][1]["text"]
            while not s_.better.get(line_):
                assert time.time() < t_end, "لم تُحسَّن: %s %s %s" % (refined_, s_.better, s_.last_err)
                yield 100
            assert s_._tr("Will 12") == "الإرادة 12" and "Will 12" not in asked_, (
                s_._tr("Will 12"), asked_, s_.ctx.fixed, [(p_["src"], p_.get("held")) for p_ in s_.paras])
            assert s_._tr(line_) != "ترجمة محسّنة", "تبدلت الجملة أمام القارئ"
            now_[0] = 1
            while "...I refused, but still helped them that night." not in asked_ or not s_._tr(scene_[1][0]["text"]):
                assert time.time() < t_end, "الخيار بلا فاعل: %s" % asked_
                yield 100
            assert scene_[1][0]["text"] not in asked_, asked_
            assert s_._tr(line_) == "ترجمة محسّنة", "المحسَّن لم يحل بعد أن غابت الجملة"
            w.screen_toggle()
            yield 200
        finally:
            app_mod.screen_ai_services, app_mod.make_translator, app_mod.ScreenRefiner.WAIT = ais_, make_, wait_
            app_mod.ocr_image = ocr_
        ok("✔ ترجمة الشاشة: المعنى من السياق، والتحسين لا يبدّل ما يُقرأ")
        # مقدمة قصة تصعد: العربية معها بسرعتها، وتغطي الأصل. القياس من الطبقة نفسها كل بضع لقطات
        state["step"] = "screen rolling text"
        crawl_ = ["Long ago, the kingdom of Alara lived in peace.", "Then the northern sky turned black, and the dragons",
                  "returned from the frozen sea.", "He carried a sword that no one could lift.",
                  "Nobody knows that she is already here.", "Hiro Tanaka", "Anna Bell"]
        speed_, t0_ = 45.0, time.time()

        def rows_at(t_):
            return [(s_t, 440 + 44 * i_ - speed_ * (t_ - t0_)) for i_, s_t in enumerate(crawl_)]

        def crawl_grab(win):
            t_ = time.time()
            img = QtGui.QImage(800, 450, QtGui.QImage.Format.Format_RGB32)
            img.fill(QtGui.QColor(8, 8, 12))
            p_ = QtGui.QPainter(img)
            f_ = QtGui.QFont()
            f_.setPixelSize(20)
            p_.setFont(f_)
            p_.setPen(QtGui.QColor(240, 240, 240))
            for s_t, y_ in rows_at(t_):
                p_.drawText(QtCore.QRectF(120, y_, 560, 24), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), s_t)
            p_.end()
            img.setText("t", repr(t_))
            return img

        def crawl_ocr(png, be, lang="auto", cut=None):
            t_ = float(QtGui.QImage(png).text("t") or time.time())
            time.sleep(0.25)  # القراءة تأخذ وقتاً والنص يصعد
            ls_ = [{"text": s_t, "x": 120, "y": y_, "w": 10 * len(s_t), "h": 24} for s_t, y_ in rows_at(t_) if 0 < y_ < 426]
            return app_mod.merge_lines(ls_)
        app_mod.ocr_image = crawl_ocr
        s_ = w.screen_start(renpy, win=fwin, grab=crawl_grab)
        asked_, off_ = [], []
        sub_ = s_.tr.submit
        s_.tr.submit = lambda text, *a: (asked_.append(text), sub_(text, *a))
        while time.time() - t0_ < 17:
            yield 40
            if s_.overlay.roll and s_.overlay.items:
                now_y = {app_mod.screen_norm(s_t): y_ for s_t, y_ in rows_at(time.time())}
                for p_ in s_.paras:
                    y_ = now_y.get(app_mod.screen_norm(p_["src"]))
                    if y_ is not None and s_._tr(p_["src"]) and not p_.get("held"):
                        off_.append(abs(p_["y"] - s_.overlay.roll_at() - y_))
                if len(off_) == 40:
                    shot(s_.overlay, "screen_roll")
        app_mod.ocr_image = ocr_
        w.screen_toggle()
        yield 200
        off_.sort()
        ok("نص يصعد 45 نقطة في الثانية: %d قياس، البعد عن الأصل وسطه %.1f وأقصاه %.1f نقطة" % (
            len(off_), off_[len(off_) // 2] if off_ else -1, off_[-1] if off_ else -1))
        assert len(off_) > 60 and off_[int(len(off_) * 0.95)] < 6, "العربية لا تلازم النص الصاعد"
        assert "Then the northern sky turned black, and the dragons returned from the frozen sea." in asked_, asked_
        assert not {"Hiro Tanaka", "Anna Bell"} & set(asked_), "تُرجمت أسماء فريق العمل"
        ok("✔ ترجمة الشاشة: العربية تصعد مع النص الصاعد")
        state["step"] = "screen choice buttons"  # مربع قراءة أطول من سطره يمس إطار الزر: كل خيار يبقى داخل زره
        btn_ = ["I convinced him not to escape.", "I reported him to the guards.", "I refused, but helped to free him."]
        tall_ = [30, 30, 30]

        def btn_grab(win):
            img = QtGui.QImage(800, 450, QtGui.QImage.Format.Format_RGB32)
            img.fill(QtGui.QColor(150, 140, 120))
            p_ = QtGui.QPainter(img)
            f_ = QtGui.QFont()
            f_.setPixelSize(20)
            p_.setFont(f_)
            for i_, s_t in enumerate(btn_):
                p_.setPen(QtGui.QPen(QtGui.QColor(235, 200, 90), 4))
                p_.setBrush(QtGui.QColor(58, 53, 50))
                p_.drawRect(100, 100 + 58 * i_, 600, 40)
                p_.setPen(QtGui.QColor(190, 155, 125))
                p_.drawText(QtCore.QRectF(100, 100 + 58 * i_, 600, 40), int(Qt.AlignmentFlag.AlignCenter), s_t)
            p_.end()
            return img

        def btn_ocr(png, be, lang="auto", cut=None):
            f_ = QtGui.QFont()
            f_.setPixelSize(20)
            wide_ = [QtGui.QFontMetricsF(f_).horizontalAdvance(s_t) for s_t in btn_]
            return app_mod.merge_lines([{"text": s_t, "x": 400 - w_ / 2.0, "y": 120 + 58 * i_ - h_ / 2.0, "w": w_, "h": h_}
                                        for i_, (s_t, w_, h_) in enumerate(zip(btn_, wide_, tall_))])
        app_mod.ocr_image = btn_ocr
        for tall_[1:] in ([30, 30], [42, 42], [30, 46]):
            s_ = w.screen_start(renpy, win=fwin, grab=btn_grab)
            for _i in range(60):
                yield 100
                if len([it for it in s_.overlay.items if it["text"]]) == 3:
                    break
            yield 300
            modes_ = [it["mode"] for it in s_.overlay.items]
            shot(s_.overlay, "screen_buttons_%d_%d" % tuple(tall_[1:]))
            w.screen_toggle()
            yield 200
            assert modes_ == ["erase"] * 3, "ارتفاعات القراءة %s: %s" % (tall_, modes_)
        app_mod.ocr_image = ocr_
        ok("✔ ترجمة الشاشة: كل خيار داخل زره ولو كبر مربع القراءة")
        state["step"] = "screen shop fields"  # ثلاثة حقول قرأها القارئ سطراً واحداً: كل حقل في مكانه بلونيه
        row_, font_ = [("Quantity:", "2"), ("Price:", "13"), ("Discount:", "3")], QtGui.QFont()
        font_.setPixelSize(22)
        fm_ = QtGui.QFontMetricsF(font_)
        ends_ = []

        def shop_grab(win):
            img = QtGui.QImage(800, 450, QtGui.QImage.Format.Format_RGB32)
            img.fill(QtGui.QColor(18, 24, 60))
            p_ = QtGui.QPainter(img)
            p_.setFont(font_)
            x_, ends_[:] = 100.0, []
            for pair_ in row_:
                for s_t, c_ in zip(pair_, ((255, 255, 255), (250, 210, 90))):
                    p_.setPen(QtGui.QColor(*c_))
                    p_.drawText(QtCore.QPointF(x_, 200), s_t)
                    x_ += fm_.horizontalAdvance(s_t + " ")
                ends_.append(x_)
            p_.setPen(QtGui.QColor(255, 255, 255))
            p_.drawText(QtCore.QPointF(100, 232), "Category: Heavy armor")
            p_.setPen(QtGui.QColor(70, 75, 105))
            p_.drawText(QtCore.QPointF(130, 262), "Open Inventory")  # زر باهت خلف النافذة
            p_.end()
            return img
        app_mod.ocr_image = lambda png, be, lang="auto", cut=None: app_mod.merge_lines([{
            "text": "Quantity 2 Price: 13 Discount: 3", "x": 98, "y": 200 - fm_.ascent(), "w": ends_[-1] - 100, "h": fm_.height()}, {
            "text": "Category: Heavy armor", "x": 98, "y": 232 - fm_.ascent(), "w": fm_.horizontalAdvance("Category: Heavy armor") + 4, "h": fm_.height()}, {
            "text": "pen Inventory", "x": 146, "y": 262 - fm_.ascent(), "w": fm_.horizontalAdvance("pen Inventory"), "h": fm_.height()}], cut)
        s_ = w.screen_start(renpy, win=fwin, grab=shop_grab)
        for _i in range(60):
            yield 100
            if len([it for it in s_.overlay.items if it["text"]]) == 4:
                break
        yield 300
        its_ = sorted(s_.overlay.items, key=lambda it: it["rect"].x())
        under_ = [it for it in its_ if it["rect"].y() > 200 * s_.overlay.height() / 450.0]
        its_ = [it for it in its_ if it not in under_]
        shot(s_.overlay, "screen_shop")
        w.screen_toggle()
        yield 200
        app_mod.ocr_image = ocr_
        assert [it["text"] for it in its_] == ["الكمية: 2", "السعر: 13", "الخصم: 3"], [it["text"] for it in its_]
        assert [it["text"] for it in under_] == ["الفئة: دروع ثقيلة"], [it["text"] for it in under_]
        assert all(it["mode"] == "erase" and it["layout"].formats() for it in its_), "قيمة الحقل بلا لونها"
        assert all(a_["rect"].right() <= b_["rect"].left() + 2 for a_, b_ in zip(its_, its_[1:])), "حقول المتجر تتداخل"
        ok("✔ ترجمة الشاشة: حقول المتجر كل واحد في مكانه بلونيه")
        # حماية ضد الغش: سؤال واحد لهذه اللعبة. «إلغاء» لا يشغّل شيئاً ولا يُعدّ جواباً
        state["step"] = "screen anti cheat"
        eac_ = os.path.join(renpy, "EasyAntiCheat")
        os.makedirs(eac_)
        asked_, says_ = [], [False, True]
        w._screen_guard_ask = lambda name: (asked_.append(name), says_[len(asked_) - 1])[1]
        app_state_ = QtWidgets.QApplication.applicationState
        QtWidgets.QApplication.applicationState = staticmethod(lambda: Qt.ApplicationState.ApplicationActive)
        try:
            assert w.screen_start(renpy, win=fwin, grab=fake_grab) is None and w.screen is None, "بدأت بعد «إلغاء»"
            for _ in range(2):
                assert w.screen_start(renpy, win=fwin, grab=fake_grab) is not None
                w.screen_toggle()
                yield 200
        finally:
            QtWidgets.QApplication.applicationState = app_state_
            del w._screen_guard_ask
            os.rmdir(eac_)
        assert asked_ == ["Easy Anti-Cheat"] * 2, "سُئل مع كل تشغيل: %s" % asked_
        ok("✔ ترجمة الشاشة: تنبيه واحد في لعبة فيها حماية ضد الغش")
        # مناطق الترجمة: تُحدَّد على لقطة النافذة، تُحفظ للعبة، وتُقرأ وحدها
        state["step"] = "screen regions"
        s_ = w.screen_start(renpy, win=fwin, grab=fake_grab)
        yield 300
        seen_r = {}

        def pick_region(dlg):
            cv_ = dlg.findChild(QtWidgets.QWidget, "regionCanvas")
            seen_r["canvas"] = cv_ is not None
            cv_.regions = [[0.0, 0.6, 1.0, 0.4]]  # مربع الحوار أسفل النافذة
            dlg.show()
            QtWidgets.QApplication.processEvents()
            shot(dlg, "screen_regions")
            dlg.hide()
            next(b_ for b_ in dlg.findChildren(QtWidgets.QPushButton) if b_.accessibleName() == "regionSave").click()
            return QtWidgets.QDialog.DialogCode.Accepted
        old_exec = QtWidgets.QDialog.exec
        QtWidgets.QDialog.exec = pick_region
        try:
            w.screen_region_ui(renpy)
        finally:
            QtWidgets.QDialog.exec = old_exec
        assert seen_r.get("canvas"), "نافذة تحديد المنطقة بلا لقطة اللعبة"
        assert s_.regions == [[0.0, 0.6, 1.0, 0.4]], s_.regions
        assert app_mod.screen_regions_get(app_mod.screen_mem_key(renpy, fwin)) == s_.regions, "المناطق لم تُحفظ"
        n0 = len(ocr_calls)
        t_end = time.time() + 20
        while not (s_.paras and len(ocr_calls) > n0 and min(p_["y"] for p_ in s_.paras) >= 450 * 0.6 - 1):
            assert time.time() < t_end, "القراءة لم تنحصر في المنطقة: %s" % [round(p_["y"]) for p_ in s_.paras]
            yield 150
        w.screen_toggle()
        yield 200
        app_mod.screen_regions_set(app_mod.screen_mem_key(renpy, fwin), [])  # «النافذة كاملة»
        assert app_mod.screen_regions_get(app_mod.screen_mem_key(renpy, fwin)) == []
        ok("✔ مناطق ترجمة الشاشة: تُحدَّد على لقطة اللعبة، تُحفظ للعبة، والقراءة داخلها فقط")
        # ستيم دك، وضع الألعاب: بلا نافذة «اختر اللعبة»؛ الشاشة كلها من gamescope (PipeWire) في خيط خلفي
        state["step"] = "screen gamescope"
        gs_calls = []

        def gs_capture(node, n=[0]):
            n[0] += 1
            gs_calls.append(node)
            return bytes([30 + (n[0] % 2) * 60]) * (800 * 3 * 450), 800, 450, 800 * 3
        saved_gs = (app_mod.gamescope_session, app_mod.gamescope_node, app_mod.gamescope_capture,
                    app_mod.gamescope_overlay_display, app_mod.gamescope_focused_app)
        focus = {"app": 4242, "win": 1}
        app_mod.gamescope_session = lambda: True
        app_mod.gamescope_node = lambda: (77, 800, 450)
        app_mod.gamescope_capture = gs_capture
        app_mod.gamescope_overlay_display = lambda: ":0"  # البرنامج على شاشة غير الأولى: الطبقة في عملية مستقلة
        app_mod.gamescope_focused_app = lambda what="GAMESCOPE_FOCUSED_APP": focus["app" if "APP" in what else "win"]
        own_ = app_mod.gamescope_own_app
        app_mod.gamescope_own_app = lambda env=None: 777
        old_pick = w.screen_pick_dialog
        w.screen_pick_dialog = lambda *a, **k: (_ for _ in ()).throw(AssertionError("نافذة اختيار اللعبة ظهرت"))
        try:
            s_ = w.screen_start(renpy)
            assert s_ is not None and s_.win.get("owner") == "gamescope", "ترجمة الشاشة لم تبدأ على شاشة gamescope"
            assert s_.grab_bg, "تصوير gamescope يجب أن يكون في خيط خلفي"
            t_end = time.time() + 30
            while len(s_.overlay.items) < 2:
                assert time.time() < t_end, "ترجمة gamescope لم تظهر (%d لقطة، خطأ: %s)" % (len(gs_calls), s_.last_err)
                yield 150
            assert gs_calls and gs_calls[0] == (77, 800, 450)
            if QtGui.QGuiApplication.platformName() == "xcb":
                assert s_.overlay.remote is not None, "لم تُفتح الطبقة على شاشة gamescope الأولى"
            sent = []

            class _FakePr:
                def state(self):
                    return QtCore.QProcess.ProcessState.Running

                def write(self, b_):
                    sent.append(b_)
            real_pr = s_.overlay.remote
            s_.overlay.remote = _FakePr()
            s_.overlay._dirty = True
            s_.overlay._remote_push()
            assert sent, "صورة الطبقة لم تُرسل"
            import base64 as _b64
            img_ = QtGui.QImage.fromData(_b64.b64decode(json.loads(sent[-1])["img"]), "PNG")
            assert img_.width() == s_.overlay.width() and img_.hasAlphaChannel(), "صورة الطبقة غير صحيحة"
            assert img_.pixelColor(0, 0).alpha() == 0, "خلفية صورة الطبقة ليست شفافة"
            s_.overlay.remote = real_pr
            n_before = len(gs_calls)
            focus["app"] = app_mod.GAMESCOPE_STEAM_APP  # واجهة Steam ظاهرة: لا تصوير ولا ترجمة
            yield 1500
            assert len(gs_calls) <= n_before + 1, "صُوّرت واجهة Steam (%d لقطة)" % (len(gs_calls) - n_before)
            assert not s_.overlay.items, "الترجمة باقية فوق واجهة Steam"
            focus.update(app=777, win=int(w.winId()))  # معرّب الألعاب نفسه على الشاشة
            yield 300
            n_before = len(gs_calls)
            yield 1500
            assert len(gs_calls) <= n_before + 1, "صُوّر البرنامج نفسه"
            focus["win"] = 1  # لعبة شغّلها البرنامج: رقمها رقمه، ونافذتها غير نوافذه
            t_end = time.time() + 20
            while not s_.overlay.items:
                assert time.time() < t_end, "لم تعد الترجمة مع لعبة شغّلها البرنامج"
                yield 100
            yield 600  # الاختصار يتجاهل ضغطتين خلال نصف ثانية
            w.screen_toggle()
            yield 200
            assert w.screen is None, "إيقاف ترجمة gamescope لم يعمل"
        finally:
            (app_mod.gamescope_session, app_mod.gamescope_node, app_mod.gamescope_capture,
             app_mod.gamescope_overlay_display, app_mod.gamescope_focused_app) = saved_gs
            app_mod.gamescope_own_app = own_
            w.screen_pick_dialog = old_pick
        ok("✔ وضع الألعاب (gamescope): ترجمة الشاشة على الشاشة كلها، الطبقة تُنقل للشاشة الأولى، وواجهة Steam لا تُقرأ")
        state["step"] = "screen translation"
        memf = os.path.join(home, ".game_arabizer", "screen", "memory")
        assert os.path.isdir(memf) and os.listdir(memf), "ترجمات الشاشة لم تُحفظ"
        w.screen_game_toggle(renpy, True)
        yield 300
        assert (app_mod.lib_get(renpy) or {}).get("screen_tr"), "تفعيل ترجمة الشاشة للعبة لم يُحفظ"
        w.screen_game_toggle(renpy, False)
        yield 300
        w.unsupported_offer(rpgm)
        yield 200
        w.unsupported_offer(rpgm, "وُجد 33 نص فقط في ملفات اللعبة", partial=True)  # تعريب جزئي (Unity على الماك)
        yield 200
        w.native_js_failure(rpgm, None, ("TypeError: x", "enc_lv2d.js"), None)  # خطأ إضافة في التشغيل الأصلي
        yield 200
        w.uninstall_ui(rpgm)  # نافذة إلغاء التثبيت (تُغلق بلا تأكيد: اللعبة تبقى)
        yield 200
        assert app_mod.lib_get(rpgm), "إلغاء التثبيت نفّذ بلا تأكيد"
        w.ue_live_off_ui(renpy)  # لعبة بلا UE4SS: لا شيء يحدث ولا خطأ
        yield 100
        w.go(0)
        yield 300
        ok("✔ ترجمة الشاشة: الطبقة تعرض العربية، الإيقاف يعمل، والترجمات تُحفظ وتُستخدم في المرة الثانية")

        state["step"] = "settings sections"
        tg_ = [c_ for c_ in w.findChildren(QtWidgets.QCheckBox) if c_.property("bare")]
        assert len(tg_) >= 3, "خيارات الإعدادات ليست مفاتيح تشغيل: %d" % len(tg_)
        assert not w.rep_ui["send"].isEnabled()
        w.show_settings("translate")
        yield 200
        cut_ = [(c_.accessibleName(), c_.width(), c_.height()) for c_ in tg_ if c_.isVisible() and (c_.width() < 38 or c_.height() < 22)]
        cut_ += [(c_.accessibleName(), c_.geometry()) for c_ in tg_ if c_.isVisible() and
                 not c_.parentWidget().rect().contains(c_.geometry())]  # الماك: كانت تخرج 7 بكسل عن الصف
        assert not cut_, "مفاتيح التشغيل مقصوصة: %s" % cut_
        assert not __import__("gc").isenabled(), "تنظيف الذاكرة ما زال يعمل من الخيوط الخلفية"
        assert w.side_wrap.isVisible(), "الشريط الجانبي اختفى في الإعدادات"
        w.prov_radios["other"].click()
        yield 100
        assert w.prov.isVisible() and w.cur_prov() not in ("google", "ollama") and w.key.isVisible(), w.cur_prov()
        w.prov_radios["google"].click()
        yield 100
        assert w.cur_prov() == "google" and not w.prov.isVisible() and w.prov_radios["google"].isChecked()
        # الإعدادات العامة كلها بالصف الموحّد: لا نماذج قديمة (تسمية: حقل) ولا عناوين فرعية بمقاس آخر
        assert not w.set_stack.findChildren(QtWidgets.QFormLayout), "في الإعدادات نموذج قديم بدل الصفوف الموحّدة"
        _h2 = [l_.text() for l_ in w.set_stack.findChildren(QtWidgets.QLabel) if l_.objectName() == "setH2"]
        assert not _h2, "عناوين مجموعات بمقاس مختلف في الإعدادات: %s" % _h2
        for k_, s_ in w.store_set.items():
            assert s_.acc.parent().objectName() == "setRow" and w.set_blocks[k_][0].isAncestorOf(s_.enter), "حساب %s ليس صفاً موحّداً" % k_
        for x_ in (w.prov, w.key, w.model_cb, w.base_e, w.region_e, w.local_cb, w.sgdb_e):
            assert w.prov_rows.get(x_) is not None or x_ is w.sgdb_e, "حقل خدمة الترجمة ليس في صف موحّد"
        w.prov_radios["other"].click()
        yield 100
        assert w.prov_rows[w.key].isVisible() and not w.prov_rows[w.local_cb].isVisible(), "صفوف الخدمة لا تتبع الاختيار"
        shot(w, "settings-translate-other")
        w.prov_radios["ollama"].click()
        yield 100
        shot(w, "settings-translate-ollama")
        w.prov_radios["google"].click()
        yield 100
        assert not [r_ for r_ in set(w.prov_rows.values()) if r_.isVisible()], "صفوف خدمة أخرى ظاهرة مع Google"
        for k_ in list(w.set_nav) + list(app_mod.SETTINGS_PLATFORMS):
            if k_ in w.set_secs:
                w.show_settings(k_)
                yield 250
                shot(w, "settings-" + k_)
        w.show_settings("translate")
        yield 100
        assert [b_ for b_ in w.findChildren(QtWidgets.QPushButton) if b_.objectName() == "dangerPill"], \
            "مسح المؤقت وإعادة الضبط غير موجودين في الإعدادات"
        # الإرسال التلقائي مغلق حتى يوافق اللاعب. أول مشكلة تسأله، و«اعرض ما سيُرسل» فيها، والجواب يُحفظ
        assert not w.tel_cb.isChecked(), "الإرسال مفعّل قبل الموافقة"
        app_mod.outbox_put({"event_id": "0123456789abcdef", "message": {"formatted": "مشكلة للتجربة"}}, "smoke")
        _seen, _post = [], app_mod._tel_post
        app_mod._tel_post = lambda ev, timeout=4: _seen.append(ev) or 200

        def _press(d_, text):
            [b_ for b_ in d_.findChildren(QtWidgets.QPushButton) if b_.text() == text][0].click()

        def _dialogs(*steps):
            """كل نافذة تُفتح تُعرض ويعمل فيها اللاعب خطوتها التالية، بدل exec."""
            left = list(steps)

            def run(d_):
                name_, act_ = left.pop(0)
                d_.show()
                QtWidgets.QApplication.processEvents()
                shot(d_, name_)
                act_(d_)
                d_.hide()
                return d_.result()
            return run

        def _consent(d_):
            a_, b_ = [x for x in d_.findChildren(QtWidgets.QPushButton) if x.text() in ("نعم، أرسل", "لا ترسل")]
            assert abs(a_.width() - b_.width()) <= 1 and a_.objectName() == b_.objectName(), "الزران غير متساويين"
            assert d_.height() <= 720, "النافذة أطول من شاشة Steam Deck: %d" % d_.height()
            _press(d_, "اعرض ما سيُرسل")
            assert not _seen, "أُرسل تقرير قبل الجواب"
            _press(d_, "نعم، أرسل")

        def _view(d_):
            assert "مشكلة للتجربة" in d_.findChild(QtWidgets.QPlainTextEdit).toPlainText()
        from unittest import mock as _mock
        _env = _mock.patch.dict(os.environ)  # الفحوص توقف الإرسال كله: يُفتح هنا وحده، و_tel_post وهمي
        _env.start()
        for k_ in ("ARABIZER_NO_TELEMETRY", "CI", "GITHUB_ACTIONS"):
            os.environ.pop(k_, None)
        _ex = QtWidgets.QDialog.exec
        QtWidgets.QDialog.exec = _dialogs(("report-consent", _consent), ("report-consent-view", _view),
                                          ("report-consent-again", lambda d_: d_.reject()))
        try:
            assert w.report_consent(), "«نعم، أرسل» لم تُحسب موافقة"
            yield 400
            assert w.tel_cb.isChecked() and len(_seen) == 1 and app_mod.tel_answer() == "yes", (_seen, app_mod.tel_answer())
            assert "أُرسل في آخر 30 يوماً" in w.tel_lbl.text()
            w.sessions["smoke-playing"] = {}  # لعبة تعمل: المؤقت لا يرسل ولا يسأل
            try:
                app_mod.outbox_put(dict(_seen[0], event_id="0" * 32), "smoke-playing")
                w.reports_tick()
                assert app_mod.outbox_flush(2) == 0 and len(_seen) == 1, "أُرسل تقرير أثناء اللعب"
            finally:
                w.sessions.pop("smoke-playing")
            # الإغلاق بلا اختيار «لا»، والمفتاح يرجع مغلقاً
            w.tel_cb.setChecked(False)
            w.tel_cb.setChecked(True)
            assert not w.tel_cb.isChecked() and app_mod.tel_answer() == "no", "الإغلاق بلا اختيار حُسب موافقة"
        finally:
            QtWidgets.QDialog.exec = _ex
            _env.stop()
        app_mod._tel_post = _post
        ok("✔ الموافقة على إرسال التقارير، و«اعرض ما سيُرسل»")
        yield 100
        _ne = os.environ.pop("ARABIZER_NO_TELEMETRY", None)
        _ci = {k_: os.environ.pop(k_, None) for k_ in ("CI", "GITHUB_ACTIONS")}
        try:
            assert not app_mod.telemetry_enabled(), "إيقاف تقارير الأخطاء من الإعدادات لم يوقفها"
        finally:
            os.environ.update({k_: v_ for k_, v_ in _ci.items() if v_ is not None})
            if _ne is not None:
                os.environ["ARABIZER_NO_TELEMETRY"] = _ne
        # ملاحظات التحديث: قسم بعد «التحديثات»، فيه الإصدار الحالي بنوعه
        w.show_settings("notes")
        yield 300
        _vis = [l_.text() for l_ in w.findChildren(QtWidgets.QLabel) if l_.isVisible()]
        _all = " | ".join(_vis)
        assert app_mod.VERSION + " · " in _all, "الإصدار الحالي غير ظاهر في الملاحظات: %s" % _all[:300]
        assert "إصدارك الحالي" in _all and ("تحديث كبير" in _all or "إصلاح سريع" in _all), _all[:300]
        shot(w, "settings-notes")
        ok("✔ ملاحظات التحديث في الإعدادات")
        # بطاقة «ما الجديد» بعد التحديث: زرها يفتح قسم الملاحظات
        w.show_settings("general")
        yield 150
        _old = app_mod.PATCH_NOTES[1]["v"] if len(app_mod.PATCH_NOTES) > 1 else None
        _card = w.show_update_card(_old)
        yield 200
        assert _card is not None and _card.isVisible(), "بطاقة ما الجديد لم تظهر"
        shot(w, "update-card")
        _nb = [b_ for b_ in _card.findChildren(QtWidgets.QPushButton) if b_.text().strip() == "ما الجديد"]
        assert _nb, "زر «ما الجديد» غير موجود في البطاقة"
        _nb[0].click()
        yield 400
        _h1 = [l_.text() for l_ in w.findChildren(QtWidgets.QLabel) if l_.objectName() == "setH1" and l_.isVisible()]
        assert "ملاحظات التحديث" in _h1, "زر «ما الجديد» لم يفتح ملاحظات التحديث: %s" % _h1
        assert w.show_update_card(app_mod.VERSION) is None
        for t_ in list(w._toasts):
            t_.dismiss()
        ok("✔ بطاقة ما الجديد بعد التحديث")
        # كل مفتاح جديد وقديم يفتح قسمه، والزر المختار في القائمة زر ذلك القسم
        _names = dict(app_mod.SETTINGS_SECTIONS)
        for key, want in [(k_, k_) for k_ in w.set_nav] + [("display", "translate"), ("general", "look"), ("big", "look"),
                                                           ("accounts", "platforms"), ("steam", "platforms"), ("gog", "platforms"),
                                                           ("epic", "platforms"), ("updates", "app"), ("notes", "app"),
                                                           ("about", "app"), ("support", "help")]:
            w.show_settings(key)
            yield 120
            assert w.set_nav[want].isChecked(), "«%s» لم يفتح قسم «%s»" % (key, _names[want])
            if key in app_mod.SETTINGS_PLATFORMS:
                assert w.set_plat == key and w.plat_boxes[key].isVisible() and w.plat_seg.btns[key].isChecked(), key
                assert sum(b_.isVisible() for b_ in w.plat_boxes.values()) == 1, "أكثر من منصة ظاهرة"
        w.show_settings("notes")
        yield 200
        w.set_nav["app"].click()  # القسم نفسه مفتوح على الملاحظات: الضغط يرجع إليه
        yield 200
        assert w.set_stack.currentIndex() == w.set_index["app"], "لا رجوع من ملاحظات التحديث"
        # كل مفتاح تشغيل يكتب خياره القديم نفسه، قيمة صح أو خطأ
        _rows = {f_.title: f_ for f_ in w.set_stack.findChildren(QtWidgets.QFrame, "setRow")}
        for t_, k_ in (("بلا تلطيف", "faithful"), ("التحسين التلقائي", "auto_refine"), ("إعادة التعريب بعد تحديث اللعبة", "auto_rearabize"),
                       ("مزامنة التعريبات بين أجهزتك", "tr_sync"), ("حذف التشكيل", "strip"), ("ترجمة سريعة ثم تحسين", "fast_first"),
                       ("Google أثناء اللعب", "live_fast"), ("ترجمة ملفات Unity مسبقاً", "unity_prefill"),
                       ("صف «آخر ما لعبت»", "lib_recent"), ("تشغيل المقطع تلقائياً", "media_autoplay"), ("إضاءة الغلاف", "ambient"),
                       ("تمديد الشريط الجانبي", "rail_hover"), ("أصوات الواجهة", "ui_sounds"), ("التحديث التلقائي", "auto_update")):
            sw_ = _rows[t_].findChild(QtWidgets.QCheckBox)
            was_ = sw_.isChecked()
            sw_.setChecked(not was_)
            assert app_mod.load_cfg().get(k_) is (not was_), "«%s» لا يكتب %s" % (t_, k_)
            sw_.setChecked(was_)
            assert app_mod.load_cfg().get(k_) is was_, t_
        # أدوات الوصول (VoiceOver) «تبدّل» زر القسم بدل نقره: يجب أن تتغير الصفحة أيضاً
        navb = [b_ for b_ in w.findChildren(QtWidgets.QPushButton) if b_.objectName() == "setNavBtn"
                and b_.text().strip() == "البرنامج والتحديثات"]
        assert navb, "زر «البرنامج والتحديثات» غير موجود"
        w.show_settings("general")
        yield 200
        navb[0].toggle()
        yield 300
        h1 = [l_.text() for l_ in w.findChildren(QtWidgets.QLabel) if l_.objectName() == "setH1" and l_.isVisible()]
        assert "البرنامج والتحديثات" in h1, "تبديل زر القسم لم يغيّر الصفحة: %s" % h1
        # البحث في الإعدادات: يبقي الأقسام المطابقة وينتقل لأولها
        w.set_find.setText("التحديث التلقائي")
        yield 300
        h1 = [l_.text() for l_ in w.findChildren(QtWidgets.QLabel) if l_.objectName() == "setH1" and l_.isVisible()]
        assert "البرنامج والتحديثات" in h1, "البحث لم ينتقل لقسم «البرنامج والتحديثات»: %s" % h1
        vis = [b_.text().strip() for b_ in w.findChildren(QtWidgets.QPushButton)
               if b_.objectName() == "setNavBtn" and b_.isCheckable() and b_.isVisible()]
        assert "البرنامج والتحديثات" in vis and "التخزين" not in vis, "فلترة الأقسام لا تعمل: %s" % vis
        for q_, sec_, plat_ in (("ستيم", "platforms", "steam"), ("Steam", "platforms", "steam"), ("ويندوز", "windows", None),
                                ("Windows", "windows", None), ("منطقة التنزيل", "platforms", "steam"), ("لغة الألعاب", "platforms", "gog")):
            if sec_ not in w.set_nav or q_ == "منطقة التنزيل" and not hasattr(w.steam_set, "region"):
                continue
            w.set_find.setText("")
            w.show_settings("translate")
            w.set_find.setText(q_)
            yield 150
            assert w.set_nav[sec_].isChecked() and w.set_stack.isVisible(), "البحث عن «%s» لم يصل إلى «%s»" % (q_, sec_)
            assert plat_ is None or w.set_plat == plat_ and w.plat_boxes[plat_].isVisible(), (q_, w.set_plat)
            assert plat_ is None or any(not b_.isHidden() for b_ in w.set_blocks[plat_]), "نتيجة بحث فارغة: %s" % q_
        w.set_find.setText("سرعة القراءة")  # خيار في صفحة «ترجمة الشاشة»: البحث يدل عليها
        yield 150
        assert w.set_else.isVisible() and w.set_none.isHidden() and "سرعة القراءة" in w.set_else.said.text()
        w.set_find.setText("قثصضق")
        yield 150
        assert w.set_none.isVisible() and not w.set_stack.isVisible() and w.set_else.isHidden()
        w.set_find.setText("")
        yield 200
        assert w.set_stack.isVisible() and all(b_.isVisible() for b_ in w.set_nav.values()) and w.set_none.isHidden()
        w.show_settings("gog")
        yield 200
        for l_ in w.set_stack.currentWidget().findChildren(QtWidgets.QLabel):  # ما يبدأ بكلمة إنجليزية يبقى من اليمين
            if l_.isVisible() and l_.objectName() in ("setTitle", "setDesc", "setGroup") and re.match("[A-Za-z]", l_.text()) and \
                    app_mod.has_arabic(l_.text()):
                assert QtWidgets.QLabel.text(l_).startswith("\u200f"), "نص يبدأ بالإنجليزية ينقلب: %s" % l_.text()
        ok("✔ الإعدادات: كل مفتاح قديم يصل، وكل خيار يكتب قيمته، والبحث بالعربية والإنجليزية")
        t_end = time.time() + 30
        while w.stor_ui.get("data") is None:
            assert time.time() < t_end, "حساب المساحة لم ينتهِ: %s" % w.stor_ui["intro"].text()
            yield 200
        assert "المساحة الحرة" in w.stor_ui["intro"].text(), "إجمالي المساحة لم يظهر"
        # اسم لعبة طويل كان يمدّ صفحة التخزين خارج النافذة فتختفي أزرار «تنظيف» (جولة الماك)
        w.show_settings("storage")
        long_ = dict(path=rpgm, name="Avelis Burger - Femboy Story Game With A Very Long Title " * 3,
                     backup=10 << 20, work=1 << 20, memory=1 << 20, total=12 << 20)
        data_ = dict(w.stor_ui["data"])
        data_["games"] = [long_, long_] + list(data_.get("games") or [])
        w.storage_render(data_)
        yield 400
        sc_ = w.stor_ui["grid"].parentWidget()
        while sc_ is not None and not isinstance(sc_, QtWidgets.QScrollArea):
            sc_ = sc_.parentWidget()
        assert sc_ is not None
        assert sc_.widget().width() <= sc_.viewport().width() + 2, \
            "صفحة التخزين أعرض من النافذة: %d > %d" % (sc_.widget().width(), sc_.viewport().width())
        # المراجعة: كل بند بسببه وحجمه، وما يُلغى لا يُحذف، والمفتوح لا يُمس، ثم النتيجة. ويتوقف الفحص ما دامت لعبة تعمل
        su_ = w.stor_ui
        put_ = lambda p_, n_: (os.makedirs(os.path.dirname(p_), exist_ok=True), open(p_, "wb").write(b"w" * n_), p_)[2]  # noqa: E731
        ga_ = os.path.join(home, ".game_arabizer")
        wc_, art_ = put_(os.path.join(ga_, "web", "cache", "x.bin"), 2 << 20), put_(os.path.join(ga_, "store_art", "s.jpg"), 3 << 20)
        arcs_ = [os.path.dirname(put_(os.path.join(app_mod.dl_archive_dir("itch", "Smoke %s" % t_), "g.zip"), 1 << 20)) for t_ in ("One", "Two")]
        jobs_, open_, trash_ = app_mod.dl_jobs, w.web_open, app_mod.move_to_trash
        app_mod.dl_jobs = lambda: [{"key": "itch:" + t_, "store": "itch", "title": "Smoke %s" % t_, "status": "done"} for t_ in ("One", "Two")]
        app_mod.move_to_trash = lambda p_: shutil.rmtree(p_)

        def until_(what, cond):
            t_ = time.time() + 30
            while not cond():
                assert time.time() < t_, what
                yield 100

        def switches_():
            return {s_.accessibleName(): s_ for s_ in su_["review"].findChildren(QtWidgets.QCheckBox) if s_.isVisible()}
        try:
            w.sessions["smoke-playing"] = {}
            w.storage_refresh(force=True)
            yield from until_("الفحص لم يتوقف للعبة", lambda: "لعبة تعمل" in su_["intro"].text())
            yield 1500
            assert su_["scan"], "الفحص أكمل ولعبة تعمل"
            shot(w, "storage-paused")
            w.sessions.pop("smoke-playing")
            yield from until_("الفحص لم يكمل بعد اللعبة", lambda: not su_["scan"])
            ids_ = {x_["id"] for x_ in su_["data"]["items"]}
            assert {"web", "art", *("archives:" + d_ for d_ in arcs_)} <= ids_, ids_
            _g = 1 << 30  # صورة بأحجام واقعية: أسماء الأنواع كلها وسطر ما لم يصنعه البرنامج داخل عرض النافذة
            real_ = su_["data"]
            w.storage_render(dict(real_, free=44 * _g, unknown=[("save-test-old", 60 << 20), ("backup-20261210", 33 << 20)],
                                  kinds={k_: _g * (n_ + 1) // 3 for n_, (k_, _a, _b) in enumerate(app_mod.STORAGE_KINDS)}, total=31 * _g,
                                  items=[dict(x_, size=_g // (n_ + 1)) for n_, x_ in enumerate(real_["items"])]))
            yield 800
            assert sc_.widget().width() <= sc_.viewport().width() + 2, "دليل الألوان يمدّ الصفحة خارج النافذة"
            assert all(QtWidgets.QLabel.text(l_).startswith("\u200f") for l_ in su_["legend"].findChildren(QtWidgets.QLabel)), \
                "اسم يبدأ بالإنجليزية ينقلب في دليل الألوان"
            shot(w, "storage-home")
            w.storage_render(real_)
            su_["go"].click()
            yield 500
            assert su_["review"].isVisible() and not su_["home"].isVisible()
            sws_ = {k_: next(s_ for n_, s_ in switches_().items() if k_ in n_)
                    for k_ in ("المتصفح المدمج", "صور المتاجر", "Smoke One", "Smoke Two")}
            assert [s_.isChecked() for s_ in sws_.values()] == [True, True, False, False], "الآمن محدد وما يحتاج القرار غير محدد"
            sws_["صور المتاجر"].setChecked(False)
            sws_["Smoke One"].setChecked(True)
            yield 200
            assert "يتحرر الآن" in su_["pick"].text() and "السلة" in su_["pick"].text(), su_["pick"].text()
            assert sc_.widget().width() <= sc_.viewport().width() + 2, "المراجعة أعرض من النافذة"
            shot(w, "storage-review")
            w.web_open = lambda: True
            su_["clean"].click()
            yield from until_("التنظيف لم ينتهِ", lambda: su_["result"].isVisible())
            yield 400
            assert os.path.isfile(wc_), "نُظّف مؤقت متصفح مفتوح"
            assert os.path.isfile(art_) and os.path.isdir(arcs_[1]), "حُذف ما أُلغي اختياره"
            assert not os.path.isdir(arcs_[0]), "المختار بقي"
            assert su_["trash"].isVisible()
            shot(w, "storage-result")
            w.web_open = open_
            su_["ok"].click()
            yield from until_("الصفحة بعد التنظيف", lambda: su_["home"].isVisible() and not su_["scan"])
            w.settings_find("حساب المساحة")  # البحث لا يُظهر شاشتي المراجعة والنتيجة
            yield 200
            assert su_["home"].isVisible() and su_["review"].isHidden() and su_["result"].isHidden()
            w.settings_find("")
            su_["go"].click()
            yield 300
            for s_ in switches_().values():
                s_.setChecked(False)
            assert not su_["clean"].isEnabled() and "لم تحدد" in su_["pick"].text(), su_["pick"].text()
            next(s_ for n_, s_ in switches_().items() if "المتصفح المدمج" in n_).setChecked(True)
            su_["clean"].click()
            yield from until_("مؤقت المتصفح لم يُنظَّف", lambda: not os.path.isfile(wc_) and su_["result"].isVisible())
            assert os.path.isfile(art_) and os.path.isdir(arcs_[1])
            su_["ok"].click()
            yield from until_("الفحص الأخير", lambda: not su_["scan"])
            # لعبة أُزيلت وبقي ملفها المضغوط: إشعار يفتح مراجعة بنودها وحدها. والمساحة القليلة: تنبيه واحد
            w.go(0)
            w.storage_after_remove("Smoke Two", {arcs_[1]})
            toast_ = lambda t_: [x_ for x_ in getattr(w, "_toasts", []) if not x_.closing and t_ in (x_.property("titleText") or "")]  # noqa: E731
            yield from until_("إشعار البقايا لم يظهر", lambda: toast_("بقي من"))
            shot(w, "storage-leftovers")
            next(b_ for b_ in toast_("بقي من")[0].findChildren(QtWidgets.QPushButton) if b_.text() == "مراجعة").click()
            yield 500
            assert su_["review"].isVisible() and len(switches_()) == 1 and not su_["clean"].isEnabled(), list(switches_())
            free_ = app_mod.disk_free
            app_mod.disk_free = lambda p_: 8 << 30
            try:
                w.low_disk_check()
                yield 200
                assert len(toast_("المساحة الحرة قليلة")) == 1
                shot(w, "storage-low")
                toast_("المساحة الحرة قليلة")[0].dismiss()
                yield 500
                w.low_disk_check()
                yield 200
                assert not toast_("المساحة الحرة قليلة"), "التنبيه تكرر"
            finally:
                app_mod.disk_free = free_
            w.show_settings("storage")
            yield 300
            assert su_["home"].isVisible(), "فتح القسم من جديد لا يرجع إلى صفحته"
        finally:
            w.sessions.pop("smoke-playing", None)
            app_mod.dl_jobs, w.web_open, app_mod.move_to_trash = jobs_, open_, trash_
        # لعبة عادت ولها حفظ نُقل من بيئتها: يرجع في الخلفية قبل التشغيل، وإن تعذر لا تُشغَّل
        waits_, now_, warn_, said_, ran_ = app_mod.env_return_waits, app_mod.env_return_now, QtWidgets.QMessageBox.warning, [], []
        QtWidgets.QMessageBox.warning = staticmethod(lambda *a_: said_.append(a_[2]))
        try:
            assert not w.save_return_before(rpgm, lambda: ran_.append(1)), "لعبة بلا حفظ محفوظ تأخرت"
            app_mod.env_return_waits = lambda p_: True
            app_mod.env_return_now = lambda e_: time.sleep(0.3)
            assert w.save_return_before(rpgm, lambda: ran_.append(w.save_return_before(rpgm, None)))
            assert rpgm in w.launching and not ran_
            yield from until_("لم تُشغَّل بعد رجوع الحفظ", lambda: ran_ == [False])

            def fail_(e_):
                raise app_mod.SaveError("تعذر إرجاع الحفظ")
            app_mod.env_return_now = fail_
            assert w.save_return_before(rpgm, lambda: ran_.append(1))
            yield from until_("سبب التعذر لم يُقل", lambda: said_ == ["تعذر إرجاع الحفظ"])
            assert ran_ == [False] and rpgm not in w.launching
        finally:
            app_mod.env_return_waits, app_mod.env_return_now, QtWidgets.QMessageBox.warning = waits_, now_, warn_
        ok("✔ التخزين: القائمة بأسبابها، وما أُلغي لا يُحذف، والمفتوح لا يُمس، والفحص يتوقف ما دامت لعبة تعمل")
        # «الإبلاغ عن مشكلة»: نموذج بوصف ونوع، والوصف يدخل ملف التقرير نفسه
        app_mod.reveal_file = lambda path: None
        w.report_ui(rpgm)  # من قائمة اللعبة: يفتح النموذج على هذه اللعبة
        yield 300
        assert w.rep_ui["game"].currentData() == rpgm, "النموذج لم يُفتح على اللعبة"
        assert not w.rep_ui["send"].isEnabled(), "زر الإرسال مفعّل بلا وصف"
        w.rep_ui["kind"].setCurrentIndex(w.rep_ui["kind"].findData("order"))
        w.rep_ui["desc"].setPlainText("الكلمات معكوسة في الحوار فقط")
        yield 100
        assert w.rep_ui["send"].isEnabled(), "زر الإرسال لم يتفعّل"
        # بلا مفتاح GitHub: يصل إلى خادم التقارير، وما عُرض هو ما أُرسل، والنموذج يُفرغ
        import gzip as _gz
        _req, _rhttp, _view_, _info = [], app_mod.report_http, [], QtWidgets.QMessageBox.information
        app_mod.report_http = lambda m_, path_, data=None, timeout=15: _req.append((m_, path_, data)) or (
            (201, {"id": "feed" * 4, "want": "log"}) if path_ == "report" else (200, {"deleted": 1}))
        _rv = w.report_view
        w.report_view = lambda title_, intro_, items_, empty_: _view_.append(items_)
        _said = []
        QtWidgets.QMessageBox.information = lambda _w, _t, text_, *a_: _said.append(text_)
        try:
            w.report_form_preview()
            yield from until_("«اعرض ما سيُرسل» لم يُعرض", lambda: bool(_view_))
            w.report_form_send()
            yield from until_("لم يُرسل التقرير", lambda: bool(_said))
            _rep = json.loads(_gz.decompress(_req[0][2]))
            assert [r_[1] for r_ in _req] == ["report", "report/%s/log" % ("feed" * 4)], [r_[:2] for r_ in _req]
            assert json.loads(_view_[0][0][1]) == _rep and "معكوسة" in _rep["note"] and _rep["level"] == "user", _rep
            assert "feed" * 4 in _said[0] and not w.rep_ui["desc"].toPlainText(), _said
            app_mod.report_key()  # ينشئه report_http الحقيقي عند أول إرسال
            w.report_forget_ui()
            yield from until_("«حذف تقاريري» لم يحذف", lambda: _req[-1][:2] == ("DELETE", "reports") and not [
                1 for _p, _t, ev_ in app_mod.outbox_read("sent") if "report" in ev_])
        finally:
            app_mod.report_http, QtWidgets.QMessageBox.information = _rhttp, _info
            del w.report_view
        ok("✔ «إرسال التقرير» يصل إلى الخادم كما عُرض، و«حذف تقاريري»")
        import zipfile as _zf
        rdir = os.path.join(home, ".game_arabizer", "reports")
        last = max((os.path.join(rdir, f) for f in os.listdir(rdir) if f.endswith(".zip")), key=os.path.getmtime)
        note_ = _zf.ZipFile(last).read("user_note.txt").decode("utf-8")
        assert "معكوسة" in note_ and "الكلمات بترتيب" in note_, note_
        assert w.rep_ui["hist"].count() >= 1, "سجل التقارير فارغ"
        # صور اللعبة: اختصار التصوير يحفظ لقطة ولا يرفقها، والزر يرفقها، ولعبة أخرى تبدأ بلا صور
        _sh = w.game_shot_now(rpgm, grab=lambda _w: b"\x89PNG\r\n\x1a\nshot")
        if _sh is None:  # بلا نوافذ في الفحص بلا شاشة: النافذة تُختار من القائمة
            app_mod.list_windows = lambda: [{"id": 1, "pid": 1, "owner": "Game", "title": "Game", "x": 0, "y": 0,
                                             "w": 100, "h": 80, "scale": 1.0}]
            w._screen_pick_auto = lambda wins, p, fh: wins[0]
            _sh = w.game_shot_now(rpgm, grab=lambda _w: b"\x89PNG\r\n\x1a\nshot")
        assert _sh and os.path.isfile(_sh), "التصوير لم يحفظ صورة"
        w.report_form_game(rpgm)
        yield 200
        w.report_form_clear_images()
        w.game_shot_now(rpgm, from_hotkey=True, grab=lambda _w: b"\x89PNG\r\n\x1a\nshot")
        w.report_form_game(rpgm)
        assert w.rep_ui["imgs"] == [] and w.rep_ui["shots"].isVisible(), "لقطات اللعب أُرفقت وحدها أو زرها مخفي"
        w.rep_ui["shots"].click()
        assert _sh in w.rep_ui["imgs"] and os.path.basename(_sh) in w.rep_ui["imgs_lbl"].toolTip(), w.rep_ui["imgs"]
        shot(w, "report_form")
        w.report_form_game("")
        assert w.rep_ui["imgs"] == [] and not w.rep_ui["shots"].isVisible(), "صور لعبة بقيت لتقرير غيرها"
        w.report_form_game(rpgm)
        # النافذة والتصوير وهميان: screencapture على الماك لا يصوّر نافذة الفحص
        from unittest import mock as _mock
        with _mock.patch.object(w, "_screen_pick_auto", lambda wins, p, fh: {"id": 1}), \
                _mock.patch.object(w, "_window_png", lambda win: b"\x89PNG\r\n\x1a\nshot"):
            w.report_form_shot()
        assert len(w.rep_ui["imgs"]) == 1, "«صوّر اللعبة الآن» من النموذج لم يرفق الصورة"
        w.report_form_clear_images()
        # «اعرض ما سيُرسل» في النموذج: كل أجزاء التقرير، ثم «إرسال التقرير» يرسل الملف نفسه
        w.rep_ui["desc"].setPlainText("وصف للتجربة في الفحص")
        w.rep_ui["kind"].setCurrentIndex(1)
        _views = []
        w.report_view = lambda t_, i_, items_, e_: _views.append(items_)
        w.rep_ui["show"].click()
        for _ in range(300):
            yield 100
            if _views:
                break
        del w.report_view
        assert _views and any("وصف للتجربة في الفحص" in t_ for _n, t_ in _views[0]), "لم يُعرض التقرير: %s" % _views
        _pv = w.rep_ui["ready"][2]
        assert w.report_form_ready(*w.report_form_note()) == _pv, "التقرير المعروض لا يُستخدم للإرسال"
        w.rep_ui["desc"].clear()
        w.rep_ui["kind"].setCurrentIndex(0)
        w.go(0)
        yield 300
        ok("✔ الإعدادات: الأقسام المجمّعة، «التخزين» (%s) و«حول»" % app_mod.fmt_size(w.stor_ui["data"]["total"]))

        state["step"] = "stores"
        app_mod.stores_save({})
        w.stores_open("all")
        yield 400
        assert w.pages.currentIndex() == 0 and w.lib_filter == "all", "بلا حسابات: المكتبة كما هي"
        # ألعاب الحسابات: حساب Steam محفوظ وقائمة ألعاب محفوظة (بلا إنترنت)، ولعبة مثبتة من المكتبة
        app_mod.stores_save({"steam": {"id": "76561198000000002", "name": "Tester", "key": ""}})
        with open(app_mod._owned_cache("steam"), "w", encoding="utf-8") as f:
            json.dump([{"key": "steam:999001", "store": "steam", "id": "999001", "title": "Not Installed Game", "image": ""}], f)
        w.stores_open("steam")
        yield 500
        assert w.pages.currentIndex() == 0 and w.lib_filter == "not" and w.owned_rb.isVisible(), "«غير مثبتة» لم تُفتح"
        assert w.source_tabs["Steam"].isChecked() and w.owned_filter.isVisible() and w.owned_rb.isVisible(), "تبويب المتجر أو الأدوات"
        assert list(w.lib_cards) == ["steam:999001"], "ألعاب المنصة لم تظهر: %s" % list(w.lib_cards)
        g_ = w.stores_games["steam:999001"]
        yield from until(lambda: any(k_[0] == "steam:999001" for k_ in w.covers.pms))
        assert any(k_[0] == "steam:999001" for k_ in w.covers.pms), "لعبة بلا صورة بلا غلاف بديل"
        assert w.stores_status(g_)[0] == "غير مثبتة", w.stores_status(g_)
        og_, oh_ = w.grids[0], w.sections[0].host
        a_ = og_.dele.art_rect(og_.visualRect(og_.model().index(0, 0)))
        assert abs(a_.height() - a_.width() * 1.5) <= 1 and oh_.rect().right() - og_.mapTo(
            oh_, a_.topRight()).x() in (0, 1), "الغلاف ليس 2:3 أو ليس على حافة الصفحة"
        assert "Steam" in w.stores_action_text(g_), "زر التثبيت لم يظهر"
        # الماك: لعبة ستيم بلا نسخة ماك ← «حمّل نسخة ويندوز» بـ SteamCMD (لا رابط ستيم الذي يرفضها)
        _plat, _gw = app_mod.sys.platform, dict(g_)
        app_mod.sys.platform = "darwin"
        try:
            g_["works"] = ["windows"]
            assert w.stores_action_text(g_) == "تنزيل نسخة Windows", w.stores_action_text(g_)
            _seen = []
            w.install_runtime_ui = lambda inst, what, msg, then=None, title="": _seen.append(("install", what))
            w.steam_unified_login = lambda then=None, pw_first=False: _seen.append(("login",))
            _sp, _su = app_mod.steamcmd_path, app_mod.steamcmd_user
            app_mod.steamcmd_path = lambda: None
            w.store_action(g_)
            app_mod.steamcmd_path = lambda: "/x/steamcmd.sh"
            app_mod.steamcmd_user = lambda: ""
            w.store_action(g_)
            assert _seen == [("install", "SteamCMD"), ("login",)], _seen  # SteamCMD أولاً ثم الدخول
            app_mod.steamcmd_user = lambda: "tester"
            _kick = w.dl_kick
            w.dl_kick = lambda: None
            w.store_action(g_)
            yield 100
            assert not app_mod.dl_load().get("steam:999001"), "بدأ التنزيل قبل اختيار مكان التثبيت"
            w.inst_dlg.ok.click()
            w.dl_kick = _kick
            _j = app_mod.dl_load().get("steam:999001") or {}
            assert _j.get("status") == "queued" and os.path.basename(os.path.dirname(_j["dest"])) == "Steam", _j
            app_mod.dl_cancel("steam:999001") if hasattr(app_mod, "dl_cancel") else None
            w.stores_busy.discard("steam:999001")
            app_mod.steamcmd_path, app_mod.steamcmd_user = _sp, _su
            del w.install_runtime_ui, w.steam_unified_login
            # نافذة التثبيت: لعبة لها نسختان وفرع قديم وإضافات، ومكان آخر
            _GB = 1024 ** 3
            _man = lambda n: {"manifests": {"public": {"download": n, "size": 2 * n}, "old": {"download": n // 2, "size": n}}}  # noqa: E731
            _dd = {"info": {"depots": {"11": _man(_GB // 4), "branches": {}}}, "more": 3,
                   "branches": [("public", "", 9), ("old", "Legacy 1.5", 5)],
                   "dlc": [{"id": "21", "name": "Ashes", "down": _GB // 4, "disk": _GB // 2},
                           {"id": "22", "name": "Bonus", "down": 0, "disk": 0}]}
            _so = {k_: getattr(app_mod, k_) for k_ in ("steamwin_installed", "steamwin_logged_in", "steam_install_info", "disk_free")}
            app_mod.steamwin_installed = lambda: True
            app_mod.steamwin_logged_in = lambda: "76561198000000002"
            app_mod.steam_install_info = lambda a_: _dd
            app_mod.disk_free = lambda p_: 30 * _GB
            _opened, w.store_open_install = [], lambda x_: _opened.append(x_["key"])
            w.dl_kick = lambda: None
            _root2 = os.path.join(app_mod.CACHE_DIR, "disk two")
            os.makedirs(_root2, exist_ok=True)
            try:
                g_["works"] = ["windows", "mac"]
                w.store_action(g_)
                _d = w.inst_dlg
                yield from until(lambda: _d.branch.count() == 2)
                yield 150
                assert "512 MB" in _d.size_lbl.text() and "30 GB" in _d.free_lbl.text(), (_d.size_lbl.text(), _d.free_lbl.text())
                shot(_d, "install_sheet")
                assert _d.width() == 600 and _d.height() < 820 and all(
                    x_.height() >= x_.heightForWidth(x_.width()) for x_ in _d.findChildren(QtWidgets.QLabel)
                    if x_.isVisible() and x_.wordWrap()), "نص مقصوص في نافذة التثبيت: %s" % _d.size()
                _d.dlc["21"].setChecked(False)
                assert "256 MB" in _d.size_lbl.text() and "22" not in _d.dlc, _d.size_lbl.text()
                _d.branch.setCurrentIndex(1)
                assert "128 MB" in _d.size_lbl.text(), _d.size_lbl.text()
                app_mod.disk_free = lambda p_: 1024
                _d.branch.setCurrentIndex(0)
                assert not _d.ok.isEnabled() and "لا تكفي" in _d.free_lbl.text(), "يبدأ التنزيل بلا مساحة"
                app_mod.disk_free = lambda p_: 30 * _GB
                w.install_root_use("steam", _root2)
                _d.loc.addItem("two", _root2)
                _d.loc.setCurrentIndex(_d.loc.count() - 1)
                _d.branch.setCurrentIndex(1)
                _d.short.setChecked(True)
                _d.ver_seg.btns["mac"].click()
                yield 100
                assert not _d.loc.isVisible() and _d.ok.text() == "افتح Steam", _d.ok.text()
                shot(_d, "install_sheet_mac")
                _d.ver_seg.btns["win"].click()
                yield 100
                assert _d.loc.isVisible() and _d.ok.text() == "ثبّت"
                _d.ok.click()
                _j = app_mod.dl_load()["steam:999001"]
                assert _j["dest"] == os.path.join(_root2, "Not Installed Game") and _j["branch"] == "old" and \
                    _j["dlc_off"] == ["21"] and _j["shortcut"] is True and not _opened, _j
                app_mod.dl_cancel("steam:999001")
                w.stores_busy.discard("steam:999001")
                w.store_action(g_)
                yield 200
                assert w.inst_dlg.loc.currentData() == _root2, "لم يتذكر آخر مكان"
                w.inst_dlg.ver_seg.btns["mac"].click()
                w.inst_dlg.ok.click()
                assert _opened == ["steam:999001"] and "steam:999001" not in app_mod.dl_load(), _opened
                # نسخة الماك: ينزّلها تطبيق ستيم، وتقدّمها في «التنزيلات» ثم تُضاف إلى المكتبة
                del w.store_open_install
                _so.update({k_: getattr(app_mod, k_) for k_ in ("steam_app_here", "steam_app_install_state")})
                _as, _ur = [("wait", 0, 0, None)], []
                app_mod.steam_app_here = lambda: True
                app_mod.steam_app_install_state = lambda a_: _as[0]
                w.open_url = _ur.append
                w.store_open_install(g_)
                assert _ur == ["steam://install/999001"] and app_mod.dl_load()["steam:999001"]["status"] == "app", _ur
                _pg = w.pages.currentIndex()
                w.open_downloads()
                yield 200
                assert "وافق" in w.dl_rows[("dl", "steam:999001")]._info.text()
                _as[0] = ("get", _GB, 4 * _GB, None)
                w.dl_app_watch()
                yield from until(lambda: "steam:999001" in w.dl_prog)
                w.dl_page_refresh()
                _rw = w.dl_rows[("dl", "steam:999001")]
                assert "1 GB / 4 GB" in _rw._info.text() and _rw._bar.value() == 250, (_rw._info.text(), _rw._bar.value())
                yield 100
                shot(w, "downloads-steam-app")
                w.dl_app_open("steam:999001")
                assert _ur[-1] == "steam://open/downloads", _ur
                _inst = os.path.join(app_mod.CACHE_DIR, "mac game")
                os.makedirs(_inst, exist_ok=True)
                _as[0] = ("done", 0, 0, _inst)
                w.dl_app_watch()
                yield from until(lambda: app_mod.dl_load()["steam:999001"]["status"] == "done")
                _rt = app_mod.store_lib_path({"path": _inst})
                assert _rt and "steam:999001" not in w.dl_prog, "لم تُضف إلى المكتبة"
                w.dl_resume("steam:999001")  # «تحميل من جديد»: من ستيم، لا نسخة ويندوز
                assert app_mod.dl_load()["steam:999001"]["status"] == "app" and _ur[-1] == "steam://install/999001"
                w.dl_forget("steam:999001")
                assert "steam:999001" not in app_mod.dl_load()
                app_mod.lib_remove(_rt)
                w.refresh_library()
                w.pages.setCurrentIndex(_pg)
            finally:
                for k_, v_ in _so.items():
                    setattr(app_mod, k_, v_)
                for k_ in ("store_open_install", "open_url"):
                    w.__dict__.pop(k_, None)
                w.dl_kick = _kick
        finally:
            app_mod.sys.platform = _plat
            g_.clear()
            g_.update(_gw)
        # معالج دخول ستيم (3 صفحات): حسابك ← تأكيد الدخول (SteamCMD وهمي عبر طرفية) ← تجهيز ستيم لويندوز والدخول فيه
        if os.name != "nt":
            _fd = os.path.join(app_mod.CACHE_DIR, "fake-steamcmd")
            os.makedirs(_fd, exist_ok=True)
            _fsh = os.path.join(_fd, "steamcmd.sh")
            with open(_fsh, "w") as f_:
                f_.write("#!/bin/sh\nprintf 'password: '; read p\n[ \"$p\" = secret ] || { echo 'FAILED (Invalid Password)'; exit 5; }\n"
                         "printf 'Steam Guard code:'; read c\n"
                         "echo \"Logging in user '$2' [U:1:12345] to Steam Public...OK\"\n")
            os.chmod(_fsh, 0o755)
            _sv = {n_: getattr(app_mod, n_) for n_ in ("steamcmd_path", "steam_link", "steamwin_installed",
                                                       "install_steamwin", "steamwin_start", "steamwin_logged_in",
                                                       "steamwin_set_user", "store_logout_list_only", "steam_qr_begin",
                                                       "steam_qr_poll")}
            _qr = {"polls": 0, "ok": False}
            app_mod.steam_qr_begin = lambda: {"url": "https://s.team/q/1/4294", "client_id": "1", "request_id": "r",
                                              "interval": 0.2}

            def _qpoll(s_):
                _qr["polls"] += 1
                return {"sid": "76561198138123739", "name": "abukarar"} if _qr["ok"] and _qr["polls"] > 2 else None
            app_mod.steam_qr_poll = _qpoll
            app_mod.store_logout_list_only = lambda kind: None  # حساب Steam الوهمي للخطوات التالية يبقى
            _links, _sw = [], {"inst": False, "logged": "", "started": []}
            app_mod.steamcmd_path = lambda: _fsh
            app_mod.steam_link = lambda sid, key="", cookie=None, via=None: (_links.append((sid, via)) or
                                                                             ({"id": sid, "name": "tester"}, 1181))
            app_mod.steamwin_installed = lambda: _sw["inst"]

            def _inst(progress=None, step=print):
                progress(50, 100)
                _sw["inst"] = True
            app_mod.install_steamwin = _inst
            app_mod.steamwin_set_user = lambda user: _sw["started"].append(("user", user))
            app_mod.steamwin_start = lambda args=(), log=None: (_sw["started"].append(("start", list(args))),
                                                                _sw.__setitem__("logged", "76561197960278073"))
            app_mod.steamwin_logged_in = lambda: _sw["logged"]
            _step = {"n": 0, "seen": []}
            with open(os.path.join(app_mod.CACHE_DIR, "steam_logo.svg"), "w") as f_:  # شعار تجريبي (مستطيل)
                f_.write('<svg xmlns="http://www.w3.org/2000/svg" width="176" height="44"><rect width="176" height="44" '
                         'fill="#fff"/></svg>')

            def _drive():
                d_ = getattr(w, "_steam_login_dlg", None)
                if d_ is None or not d_.isVisible():
                    return
                pg = d_.property("page")
                _step["seen"].append(pg)
                if os.environ.get("SMOKE_SHOTS") and (pg, _step["n"]) not in _step.setdefault("shots", set()):
                    _step["shots"].add((pg, _step["n"]))
                    d_.grab().save(os.path.join(os.environ["SMOKE_SHOTS"], "wizard_p%d_s%d.png" % (pg, _step["n"])))
                nxt = d_.findChild(QtWidgets.QPushButton, "wizNext")
                if pg == 0 and _step["n"] == 0:
                    d_.findChild(QtWidgets.QPushButton, "wizPwMode").click()  # الدخول بكلمة المرور (SteamCMD)
                    _pm = d_.findChild(QtWidgets.QLabel, "steamLogo").pixmap()
                    assert _pm is not None and not _pm.isNull(), "شعار Steam لم يظهر في المعالج"
                    assert round(_pm.width() / _pm.devicePixelRatio()) == 88, _pm.width()  # بنسبته الأصلية
                    d_.findChild(QtWidgets.QLineEdit, "wizUser").setText("tester")
                    d_.findChild(QtWidgets.QLineEdit, "wizPass").setText("secret")
                    nxt.click()
                    _step["n"] = 1
                elif pg == 1 and _step["n"] == 1 and d_.findChild(QtWidgets.QLineEdit, "wizCode").isVisible():
                    assert d_.findChild(QtWidgets.QLineEdit, "wizPass").text() == "", "كلمة المرور بقيت في النافذة"
                    d_.findChild(QtWidgets.QLineEdit, "wizCode").setText("AB12C")
                    d_.findChild(QtWidgets.QPushButton, "wizCodeGo").click()
                    _step["n"] = 2
                elif pg == 1 and _step["n"] == 2 and nxt.isEnabled():
                    assert "1,181" in d_.findChild(QtWidgets.QLabel, "wizOk").text(), d_.findChild(QtWidgets.QLabel, "wizOk").text()
                    nxt.click()
                    _step["n"] = 3
                elif pg == 2 and _step["n"] == 3:
                    nxt.click()  # «جهّزه الآن» مختار من البداية
                    _step["n"] = 4
                elif pg == 2 and _step["n"] == 4 and nxt.text().startswith("إنهاء") and nxt.isEnabled():
                    nxt.click()
                    _step["n"] = 5
            _tm = QtCore.QTimer()
            _tm.timeout.connect(_drive)
            _tm.start(150)
            QtCore.QTimer.singleShot(30000, lambda: w._steam_login_dlg.reject() if getattr(w, "_steam_login_dlg", None)
                                     and w._steam_login_dlg.isVisible() else None)
            _ex = QtWidgets.QDialog.exec

            def _real_exec(self_):  # الفحص يستبدل exec بإغلاق فوري؛ هنا نافذة حقيقية حتى تُغلق
                lp_ = QtCore.QEventLoop()
                self_.finished.connect(lp_.quit)
                self_.show()
                lp_.exec()
                return self_.result()
            QtWidgets.QDialog.exec = _real_exec
            try:
                _r = w.steam_unified_login()
            finally:
                QtWidgets.QDialog.exec = _ex
                _tm.stop()
                for n_, f_ in _sv.items():
                    setattr(app_mod, n_, f_)
            try:
                assert _r is True and _step["n"] == 5, ("المعالج لم يكتمل", _step["n"], sorted(set(_step["seen"])))
                assert app_mod.steamcmd_user() == "tester" and app_mod.steamcmd_sid() == "76561197960278073"
                assert _links == [("76561197960278073", "steamcmd")], _links  # القائمة من الدخول نفسه
                assert ("user", "tester") in _sw["started"] and ("start", []) in _sw["started"], _sw["started"]
            finally:
                app_mod.steamcmd_logout()
            ok("✔ معالج دخول Steam: حسابك ← تأكيد الدخول ← Steam لنظام Windows جاهز")
            # الدخول برمز QR (وكيلنا): بلا كلمة مرور ولا صفحة تأكيد، والقائمة من GetOwnedGames
            _qr.update(ok=True, polls=0)
            _step2 = {"n": 0}
            app_mod.steam_qr_begin = lambda: {"url": "https://s.team/q/1/4294", "client_id": "1", "request_id": "r",
                                              "interval": 0.2}
            app_mod.steam_qr_poll = _qpoll
            app_mod.store_logout_list_only = lambda kind: None
            app_mod.steam_link = lambda sid, key="", cookie=None, via=None: (_links.append((sid, via)) or
                                                                             ({"id": sid, "name": "abukarar"}, 1397))
            app_mod.steamwin_installed = lambda: True
            app_mod.steamwin_logged_in = lambda: "76561198138123739"

            def _drive2():
                d_ = getattr(w, "_steam_login_dlg", None)
                if d_ is None or not d_.isVisible():
                    return
                pg = d_.property("page")
                nxt = d_.findChild(QtWidgets.QPushButton, "wizNext")
                if pg == 0 and _step2["n"] == 0 and nxt.isEnabled():
                    assert "لعبة في قائمتك" in d_.findChild(QtWidgets.QLabel, "wizQrState").text()
                    assert not d_.findChild(QtWidgets.QLineEdit, "wizUser").isVisible(), "نموذج كلمة المرور ظهر"
                    nxt.click()
                    _step2["n"] = 1
                elif pg == 2 and _step2["n"] == 1 and nxt.isEnabled():
                    nxt.click()
                    _step2["n"] = 2
            _tm2 = QtCore.QTimer()
            _tm2.timeout.connect(_drive2)
            _tm2.start(150)
            QtCore.QTimer.singleShot(20000, lambda: w._steam_login_dlg.reject() if w._steam_login_dlg.isVisible() else None)
            QtWidgets.QDialog.exec = _real_exec
            try:
                _r2 = w.steam_unified_login()
            finally:
                QtWidgets.QDialog.exec = _ex
                _tm2.stop()
                for n_, f_ in _sv.items():
                    setattr(app_mod, n_, f_)
            assert _r2 is True and _step2["n"] == 2, ("معالج QR لم يكتمل", _step2)
            assert ("76561198138123739", "agent") in _links, _links
            ok("✔ دخول Steam برمز QR: بلا كلمة مرور، ثم Steam لنظام Windows")
        # النظام: لوحة زجاجية، واللعبة بلا نظام معروف تختفي
        w.stores_populate()  # العناصر من جديد: التجارب أعلاه غيّرت أنظمتها
        w.owned_filter.click()
        yield 300
        gl = w._glass
        assert gl is not None and gl.isVisible() and gl.bg is not None, "لوحة الفلترة لم تظهر"
        assert gl.bg.width() == gl.width() and abs(gl.bg.devicePixelRatio() - 1.0) < 0.01, "خلفية اللوحة بحجم خاطئ"
        for _cb, _i, c_ in gl.chips:  # فحص 5.79: الشرائح كانت تخرج تحت حدود اللوحة
            r_ = QtCore.QRect(c_.mapTo(gl, QtCore.QPoint(0, 0)), c_.size())
            assert gl.rect().contains(r_), "شريحة «%s» خارج اللوحة" % c_.text()
        shot(w, "library-owned-filter")
        [c for cb, i, c in gl.chips if c.text() == "macOS"][0].click()
        yield 300
        assert "macOS" in w.owned_filter.text() and not w.lib_cards and "النظام" in w.lib_count.text(), w.lib_count.text()
        gl.reset()
        gl.close_panel()
        w._glass = None
        _sz = w.size()  # أضيق نافذة وأطول اسم نظام: الأزرار كلها داخل الصفحة
        w.resize(w.minimumSize())
        w.owned_os.setCurrentIndex(w.owned_os.findData("deck"))
        yield 400
        shot(w, "library-owned-narrow")
        _vp = w.lib_scroll.viewport()
        for b_ in (w.lib_seg, w.owned_filter, w.owned_rb, w.lib_more):
            assert _vp.rect().adjusted(-1, -9999, 1, 9999).contains(QtCore.QRect(b_.mapTo(_vp, QtCore.QPoint(0, 0)), b_.size())), \
                "«%s» خارج الصفحة في النافذة الضيقة" % (b_.accessibleName() or b_.objectName())
        w.owned_os.setCurrentIndex(0)
        w.resize(_sz)
        yield 300
        assert len(w.lib_cards) == 1 and "macOS" not in w.owned_filter.text()
        _rf, w.stores_refresh = [], lambda force=False: _rf.append(force)
        w.owned_rb.click()
        del w.stores_refresh
        assert _rf == [True], "«تحديث القوائم» لا يجلب من جديد"
        w.stores_errs = ["Steam: انقطع الإنترنت"]
        w.refresh_library()
        yield 200
        assert "لم تتحدّث قائمة Steam" in w.lib_count.text() and "انقطع" in w.lib_count.toolTip(), w.lib_count.text()
        w.stores_errs = []
        # ثبّتها متجرها من خارج البرنامج: صف أعلى «الكل» و«بانتظار التعريب» حتى تدخل المكتبة أو يزيلها المستخدم
        _inst = os.path.join(app_mod.CACHE_DIR, "outside install")
        os.makedirs(_inst, exist_ok=True)
        _im = app_mod.store_installed_map
        app_mod.store_installed_map = lambda: {"steam:999001": _inst}
        w.lib_filter_set("all")
        w._stores_scan_t = 0
        w.go(0)  # العودة للمكتبة تكفي: لا تحديث يدوي
        yield from until(lambda: w.lib_new_box.isVisible())
        assert w.lib_new_box.isVisible() and [c_.g["key"] for c_ in w.lib_new.cards] == ["steam:999001"], "المثبتة خارج المكتبة لم تظهر"
        yield 300
        shot(w, "library-installed-outside")
        w.lib_filter_set("done")
        yield 200
        assert w.lib_new_box.isHidden()
        w.lib_filter_set("not")
        yield 200
        assert w.lib_new_box.isHidden() and not w.lib_cards, "المثبتة ما زالت في «غير مثبتة»"
        w.lib_filter_set("wait")
        yield 200
        assert w.lib_new_box.isVisible()
        app_mod.lib_add_discovered({"name": "Not Installed Game", "path": _inst, "engine": "custom", "label": ""})
        w.refresh_library()
        yield 300
        assert w.lib_new_box.isHidden() and _inst in w.lib_cards, "بقيت بعد دخولها المكتبة"
        app_mod.lib_remove(_inst)
        w.refresh_library()
        w.stores_populate()
        yield 300
        assert w.lib_new_box.isHidden(), "ما أزاله المستخدم بنفسه يُعرض عليه من جديد"
        app_mod.store_installed_map = _im
        w.lib_filter_set("not")
        w.stores_populate()
        yield 300
        assert len(w.lib_cards) == 1 and w.lib_new_box.isHidden()
        app_mod.store_logout("steam")
        w.accounts_after_link()
        yield 200
        assert not w.lib_cards, "الخروج لم يُخفِ ألعاب Steam"
        w.lib_filter_set("all")
        yield 300
        assert w.owned_rb.isHidden() and w.owned_filter.isHidden(), "أدوات «غير مثبتة» بقيت بعد تركها"
        ok("✔ ألعاب الحسابات في المكتبة: الربط المحفوظ، والنظام، والتحديث، وما ثبّته متجره، وتسجيل الخروج")

        state["step"] = "game update versions"  # زر «تحديث»: النسخة الجديدة إصدار ثانٍ للبطاقة نفسها، ثم سؤال القديمة
        app_mod.lib_set(rpgm, page_url="https://f95zone.to/threads/tiny-test-quest.424242/", new_ver="2.0")
        # Sentry APP-4: تحديث ينتظر من جلسة سابقة ومدير التنزيلات لم يبدأ بعد ← صفحة اللعبة كانت ترمي AttributeError
        app_mod.dl_enqueue({"store": "f95", "id": "424242", "key": "f95:424242@2.0", "title": "Tiny v2.0",
                            "url": "https://f95zone.to/threads/tiny-test-quest.424242/"})
        app_mod.dl_update("f95:424242@2.0", status="browser", update_of=rpgm, ver="2.0")
        app_mod.lib_set(rpgm, upd_key="f95:424242@2.0", upd_to="2.0")
        for a_ in ("dl_ready", "dl_prog"):
            w.__dict__.pop(a_, None)
        w.open_game(rpgm)
        yield 600
        app_mod.dl_cancel("f95:424242@2.0")
        app_mod.lib_set(rpgm, upd_key=None, upd_to=None)
        w.open_game(rpgm)
        yield 600
        assert [b_ for b_ in w.findChildren(QtWidgets.QPushButton) if b_.accessibleName() == "gameUpdateBtn"
                and b_.isVisible()], "زر «تحديث» لم يظهر في صفحة لعبة لها نسخة جديدة"
        upd_dl = os.path.join(home, "Games", "Tiny Test Quest v2.0")  # كما يتركه مدير التنزيلات: اللعبة داخل مجلد
        new_root = os.path.abspath(H.copy_fixture("rpgmv_mini", upd_dl))
        os.makedirs(os.path.join(rpgm, "www", "save"), exist_ok=True)
        with open(os.path.join(rpgm, "www", "save", "file1.rpgsave"), "w") as f:
            f.write("save")
        env_ = app_mod.builtin_game_prefix(rpgm)  # حفظ داخل بيئة Windows للعبة ينتقل أيضاً
        os.makedirs(os.path.join(env_, "drive_c"), exist_ok=True)
        with open(os.path.join(env_, "drive_c", "save.dat"), "w") as f:
            f.write("save")
        n_box = len(boxes)
        w.game_update_installed(rpgm, upd_dl, "2.0")
        t_end = time.time() + 240
        while new_root not in results and "failed" not in results:
            assert time.time() < t_end, "تعريب النسخة الجديدة لم ينتهِ"
            yield 200
        assert results.get(new_root, {}).get("ok"), "تعريب النسخة الجديدة لم ينجح"
        t_end = time.time() + 20
        while w.busy or ("dialog", "تحديث اللعبة") not in boxes[n_box:]:
            assert time.time() < t_end, "سؤال «حذف النسخة القديمة؟» لم يظهر بعد التحديث"
            yield 200
        en = app_mod.lib_get(new_root) or {}
        assert en.get("group_kind") == "versions" and en.get("ver_current"), en
        assert os.path.isfile(os.path.join(new_root, "www", "save", "file1.rpgsave")), "الحفظ لم ينتقل للنسخة الجديدة"
        assert os.path.isfile(os.path.join(app_mod.builtin_game_prefix(new_root), "drive_c", "save.dat")), "حفظ بيئة Windows لم ينتقل"
        _sh0 = __import__("shutil")
        for p_ in (rpgm, new_root):
            _sh0.rmtree(app_mod.builtin_game_prefix(p_), ignore_errors=True)
        w.open_game(new_root)
        yield 600
        pcs = [c for c in w.findChildren(QtWidgets.QComboBox) if c.objectName() == "partCombo" and c.isVisible()]
        assert pcs and pcs[0].count() == 2 and pcs[0].itemText(0).startswith("v2.0"), \
            [pcs[0].itemText(i) for i in range(pcs[0].count())] if pcs else "لا قائمة إصدارات"
        acts = [a_.text() for a_ in w.build_game_menu(new_root, en).actions()]
        assert any("حذف إصدار v" in t_ for t_ in acts), acts
        shot(w, "game_versions")
        app_mod.lib_remove(new_root)  # المكتبة كما كانت لبقية الخطوات
        app_mod.lib_set(rpgm, group=None, group_kind=None, group_name=None, ver_current=None, ver_label=None,
                        page_url=None, new_ver=None)
        w.refresh_library()
        w.go(0)
        yield 400
        ok("✔ تحديث لعبة: زر «تحديث»، إصدار ثانٍ بالحفظ والتعريب، قائمة الإصدارات، وسؤال النسخة القديمة")

        state["step"] = "calm foundation"  # «السهل الممتنع»: المقاييس والخط والأزرار الأربعة وخط التقدّم
        c_ = app_mod.qss("dark")[0]
        assert (c_["bg"], c_["panel"], c_["accent"], c_["ok"]) == ("#141414", "#1C1D1F", "#E0BC72", "#8CCB9B"), c_
        if app_mod.ensure_plex_fonts():  # بلا إنترنت يبقى خط الرجوع، وهو سليم أيضاً
            assert app.font().families()[0] == "IBM Plex Sans Arabic", app.font().families()
            widths = set()
            for wt in (300, 400, 500, 600):
                f_ = QtGui.QFont(app.font())
                f_.setWeight(QtGui.QFont.Weight(wt))
                f_.setPixelSize(46)
                assert QtGui.QFontInfo(f_).family().startswith("IBM Plex Sans Arabic"), QtGui.QFontInfo(f_).family()
                widths.add(round(QtGui.QFontMetricsF(f_).horizontalAdvance("المكتبة Library"), 1))
            assert len(widths) >= 3, "أوزان الخط لا تُحمَّل كلها: %s" % widths
            ok("✔ خط الواجهة IBM Plex Sans Arabic بأوزانه")
        w.go(0)
        yield 300
        for b_ in (w.main_btn, w.lib_more, w.lib_search, w.lib_seg):
            assert b_.height() == 42, "ارتفاع %s: %d" % (b_.objectName(), b_.height())
        assert w.main_btn.objectName() == "white" and w.save_btn.objectName() == "white"
        assert w.main_btn.grab().toImage().pixelColor(12, 6).name() == "#ebebeb", "«إضافة لعبة» ليس أبيض"
        ln = type(w.ops_line)(4)
        ln.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
        ln.resize(200, 4)
        ln.setRange(0, 100)
        ln.show()

        def line_px(x):
            return ln.grab().toImage().pixelColor(x, 2).name()
        ln.setValue(40)
        for _ in range(50):  # نحو 36 خطوة من مؤقّت 16 جزءاً من الألف: جهاز بطيء (ماك GitHub) يحتاج أكثر من ثانية
            yield 100
            if not ln._tm.isActive():
                break
        assert (line_px(190), line_px(10)) == ("#e0bc72", "#2e2f32"), "الخط لا يمتلئ من اليمين: %s %s" % (
            line_px(190), line_px(10))
        assert not ln._tm.isActive(), "مؤقّت الخط يعمل بلا حركة"
        ln.set_waiting(True)
        assert line_px(190) == "#3a3b3e", line_px(190)
        ln.set_waiting(False)
        ln.setValue(100)
        for _ in range(12):  # الحركة 0.9 ثانية على جهاز سريع؛ مشغّل الماك في GitHub يتأخر أحياناً (5.157.0)
            yield 300
            if line_px(10) == "#8ccb9b":
                break
        assert line_px(10) == "#8ccb9b", "الاكتمال ليس أخضر: " + line_px(10)
        ln.close()
        app_mod.lib_set(rpgm, last_played=time.time())  # صف «آخر ما لعبت»
        for size in ((1240, 820), (960, 640)):
            w.resize(*size)
            for i_ in range(w.pages.count()):
                if i_ == 4:
                    w.open_game(rpgm)
                    yield 500
                    gs_ = w.game_scroll
                    assert gs_.horizontalScrollBar().maximum() == 0, "صفحة اللعبة أعرض من النافذة عند %s" % (size,)
                else:
                    w.go(i_)
                yield 350
                if i_ == 0:
                    assert w.lib_recent.isVisible() and w.lib_recent.grid.cards[0].path == rpgm, "صف «آخر ما لعبت» لم يظهر"
                shot(w, "calm_page%d_%d" % (i_, size[0]))
                for _ in range(10):  # نص تبدّل للتو يأخذ عرضه في الدورة التالية: جهاز بطيء (ماك GitHub) قيس قبلها
                    cut = [(b_.text(), b_.width(), b_.sizeHint().width())
                           for b_ in w.pages.currentWidget().findChildren(QtWidgets.QPushButton)
                           if b_.isVisible() and b_.width() < b_.sizeHint().width()]
                    if not cut:
                        break
                    yield 200
                assert not cut, "أزرار مقصوصة عند %s في الصفحة %d: %s" % (size, i_, cut)
            assert (w.width(), w.height()) == size, "النافذة لا تصغر إلى %s: %s" % (size, w.size())
        w.resize(1240, 820)
        w.go(0)
        yield 200
        ok("✔ أساس التصميم: المقاييس، الأزرار بارتفاع 42، وخط التقدّم من اليمين بألوانه الثلاثة")

        state["step"] = "dialog palette"  # ستيم دك: النوافذ الصغيرة ظهرت بيضاء ونصها الفاتح لا يُقرأ
        qapp = QtWidgets.QApplication.instance()
        for _ in range(2):  # المظهر الحالي ثم الآخر (التبديل يحدّث اللوحة أيضاً)
            theme = app_mod.load_cfg().get("theme", "dark")
            c_, _qss = app_mod.qss(theme, app_mod.load_cfg().get("accent"))
            assert qapp.palette().color(QtGui.QPalette.ColorRole.Window).name() == c_["panel"].lower(), theme
            dl = QtWidgets.QDialog(w)
            QtWidgets.QVBoxLayout(dl).addWidget(QtWidgets.QLabel("نص للقراءة"))
            dl.resize(240, 120)
            dl.show()
            yield 150
            px = dl.grab().toImage().pixelColor(3, 3).name()
            dl.close()
            assert px == c_["panel"].lower(), "خلفية النافذة %s بدل %s (%s)" % (px, c_["panel"], theme)
            w.toggle_theme()
            yield 200
        ok("✔ النوافذ الصغيرة بخلفية المظهر (الداكن والفاتح) لا بلون النظام")

        state["step"] = "rpa patch"  # باتش Ren'Py من ملف ‎.rpa‎ واحد: يوضع في game، وتنبيه حين يذكر إصداراً آخر
        import shutil as _sh
        rg = os.path.join(home, "RpaSmokeGame")
        _sh.copytree(os.path.join(H.FIXTURES, "renpy_mini"), rg)
        open(os.path.join(rg, "game", "changelog.txt"), "w").write("# 21.0.0\n")
        rpa = os.path.join(home, "ipatch 0.20.16.rpa")
        with open(rpa, "wb") as f:
            f.write(b"RPA-3.0 0000000000000010 deadbeef\ninit python:\n")
        n_box = len(boxes)
        w.install_patch_ui(rg, rpa)
        t_end = time.time() + 20
        while not app_mod.patch_list(rg):
            assert time.time() < t_end, "باتش rpa لم يُركّب: %s" % boxes[n_box:]
            yield 200
        assert os.path.isfile(os.path.join(rg, "game", "ipatch 0.20.16.rpa")), "ملف rpa ليس في مجلد game"
        asked = [b_[1] for b_ in boxes[n_box:] if b_[0] == "question"]
        assert asked and "0.20.16" in asked[0] and "21.0.0" in asked[0], "لا تنبيه لاختلاف الإصدار: %s" % asked
        ok("✔ باتش rpa: يُركّب في مجلد game مع تنبيه حين يذكر اسمه إصداراً غير إصدار اللعبة")
        with open(os.path.join(rg, "game", "ipatch 0.20.16.rpa"), "ab") as f:
            f.write(b"game update")  # تحديث اللعبة كتب فوق ملف الباتش: إزالته تبقيه وتقول ذلك
        _pt = lambda: w.patch_row(rg, app_mod.patches_state(rg)[0])
        _pb = lambda r_: {b_.text(): b_ for b_ in r_.findChildren(QtWidgets.QPushButton)}
        t_end = time.time() + 20
        while not app_mod.patches_state(rg)[0]["copy"]:  # تُحفظ نسخته بعد تركيبه
            assert time.time() < t_end, "لم تُحفظ نسخة الباتش"
            yield 100
        r_ = _pt()
        assert set(_pb(r_)) == {"أعد تركيبه", "إزالة"} and "مسحه تحديث اللعبة" in " ".join(
            l_.text() for l_ in r_.findChildren(QtWidgets.QLabel)), list(_pb(r_))
        _pb(r_)["أعد تركيبه"].click()
        t_end = time.time() + 20
        while True:  # بين إزالة سجله القديم وكتابة الجديد في الخلفية لا سجل له لحظةً، فالقائمة فارغة
            st_ = app_mod.patches_state(rg)
            if st_ and st_[0]["state"] == "on" and st_[0]["copy"]:
                break
            assert time.time() < t_end, st_
            yield 200
        assert len(app_mod.patch_list(rg)) == 1 and set(_pb(_pt())) == {"إزالة"}, app_mod.patches_state(rg)
        ok("✔ باتش مسحه تحديث اللعبة: يقول ذلك، ويُعاد تركيبه من نسخته")
        with open(os.path.join(rg, "game", "ipatch 0.20.16.rpa"), "ab") as f:
            f.write(b"game update 2")
        n_box = len(boxes)
        w.remove_patch_ui(rg, app_mod.patch_list(rg)[0]["id"], "ipatch 0.20.16")
        t_end = time.time() + 20
        while app_mod.patch_list(rg) or not [b_ for b_ in boxes[n_box:] if b_[0] == "information"]:
            assert time.time() < t_end, "إزالة الباتش لم تكتمل: %s" % boxes[n_box:]
            yield 200
        told = [b_[1] for b_ in boxes[n_box:] if b_[0] == "information"]
        assert "تغيّرت بعد تركيبه (1)" in told[0], told
        assert os.path.isfile(os.path.join(rg, "game", "ipatch 0.20.16.rpa")), "حُذف ملف كتبه تحديث اللعبة"
        os.remove(os.path.join(rg, "game", "ipatch 0.20.16.rpa"))
        ok("✔ إزالة باتش بعد تحديث اللعبة: ما حدّثته اللعبة يبقى، وتقول الرسالة ذلك")

        if sys.platform.startswith("linux"):
            state["step"] = "proton runner"  # لينكس وستيم دك: اختيار نسخة Proton من قائمة منسدلة لتشغيل ألعاب ويندوز
            seen = {}

            def pick_proton(dlg):  # بدل النافذة: نختار Proton والنسخة الثانية ثم «حفظ»
                cb = dlg.findChild(QtWidgets.QComboBox, "protonVer")
                seen["items"] = [cb.itemData(i) for i in range(cb.count())] if cb else []
                rb = next(r for r in dlg.findChildren(QtWidgets.QRadioButton) if r.text().startswith("Proton"))
                rb.setChecked(True)
                seen["enabled"] = cb.isEnabled()
                cb.setCurrentIndex(1)
                dlg.show()  # تُعرض لحظة لتُصوَّر بألوانها (صورة نافذة لم تُعرض بلا خلفية)
                QtWidgets.QApplication.processEvents()
                shot(dlg, "proton_runner")
                dlg.hide()
                return QtWidgets.QDialog.DialogCode.Accepted
            old_exec = QtWidgets.QDialog.exec
            QtWidgets.QDialog.exec = pick_proton
            try:
                assert w.choose_runner(renpy, False), "نافذة اختيار التشغيل لم تحفظ Proton"
            finally:
                QtWidgets.QDialog.exec = old_exec
            assert seen["items"] == ["Proton 9.0 (Beta)", "Proton 8.0", "GE-Proton9-20"], seen
            assert seen["enabled"], "قائمة نسخ Proton بقيت معطّلة بعد اختيار Proton"
            assert app_mod.load_cfg().get("win_runner") == "proton" and \
                app_mod.load_cfg().get("win_proton") == "Proton 8.0", app_mod.load_cfg().get("win_proton")
            assert getattr(w, "proton_ver", None) is not None and w.proton_ver.count() == 3, "الإعدادات بلا نسخ Proton"
            yield 200
            ok("✔ Proton: قائمة النسخ المثبتة، الاختيار يُحفظ، والإعدادات تعرضها")

            state["step"] = "exe patch"  # باتش exe برنامج (Sister-Travel-EN-Patch-v1.exe): سؤال النسخة الاحتياطية
            prog = os.path.join(home, "Sister-Travel-EN-Patch-v1.exe")
            with open(prog, "wb") as f:
                f.write(b"MZ" + b"\x90" * 4000 + b"patcher program")
            n_box = len(boxes)
            w.install_patch_ui(rpgm, prog)
            t_end = time.time() + 20
            while not any(b_[0] == "box" and "برنامج باتش" in b_[1] for b_ in boxes[n_box:]):
                assert time.time() < t_end, "سؤال تشغيل باتش البرنامج لم يظهر: %s" % boxes[n_box:]
                yield 200
            _bx = next(b_[1] for b_ in boxes[n_box:] if b_[0] == "box" and "برنامج باتش" in b_[1])
            assert "غير رسمي" in _bx, _bx
            assert app_mod.patch_list(rpgm) == [], "رُكّب باتش مع أن المستخدم لم يوافق"
            w.open_game(rpgm)  # باتش يعمل الآن: تقوله البطاقة، ولا يبدأ ثانٍ على اللعبة نفسها (Leanna's Slice of Life)
            _lb = lambda: " ".join(l_.text() for l_ in w.patch_dl.findChildren(QtWidgets.QLabel)) if w.patch_dl else ""
            _gpf, app_mod.game_patch_facts = app_mod.game_patch_facts, lambda p_, e_: {"items": [], "official": [], "page": None, "guard": None, "site": ""}
            try:
                w.patching[rpgm] = ("EN Patch", "نسخة احتياطية للعبة أولاً")
                w.open_game(rpgm)
                yield from until(lambda: w.patches_host.ready and "يُركَّب الآن" in _lb())
                assert "EN Patch" in _lb(), _lb()
                shot(w.patches_host, "patches_card_installing")
                n_box = len(boxes)
                w.install_patch_ui(rpgm, prog)
                assert any("يُركَّب الآن" in str(b_) for b_ in boxes[n_box:]), boxes[n_box:]
                w.patching.clear()
                w.patch_dl_tick()
                yield from until(lambda: "يُركَّب الآن" not in _lb())
            finally:
                app_mod.game_patch_facts = _gpf
                w.patching.clear()
            ok("✔ باتش exe: يُعرف أنه برنامج، ويُسأل عن النسخة الاحتياطية قبل تشغيله عبر Proton، ولا يعمل اثنان معاً")

        if sys.platform == "darwin":
            state["step"] = "builtin runner"  # الماك: المشغّل المدمج (Wine + DXVK) متاح قبل تجهيزه، ويُحفظ اختياره
            seen = {}

            def pick_builtin(dlg):
                rb = dlg.findChild(QtWidgets.QRadioButton, "runner_builtin")
                seen["enabled"] = bool(rb and rb.isEnabled())
                if rb:
                    rb.setChecked(True)
                dlg.show()
                QtWidgets.QApplication.processEvents()
                shot(dlg, "builtin_runner")
                dlg.hide()
                return QtWidgets.QDialog.DialogCode.Accepted
            old_exec = QtWidgets.QDialog.exec
            QtWidgets.QDialog.exec = pick_builtin
            try:
                assert w.choose_runner(renpy, False), "نافذة اختيار التشغيل لم تحفظ المشغّل المدمج"
            finally:
                QtWidgets.QDialog.exec = old_exec
            assert seen["enabled"], "خيار المشغّل المدمج معطّل قبل تجهيزه"
            assert app_mod.load_cfg().get("win_runner") == "builtin", app_mod.load_cfg().get("win_runner")
            yield 200
            ok("✔ المشغّل المدمج: يظهر في نافذة الاختيار ويُحفظ")

        state["step"] = "share after refine"  # اكتمل تحسين الترجمة: إشعار يقترح مشاركة التعريب
        app_mod.lib_set(rpgm, shared_shared=None, share_ask_off=None)
        app_mod.drafts_save(rpgm, set())
        assert w.refine_share_ask(rpgm, "Tiny Test Quest"), "إشعار مشاركة التعريب لم يظهر بعد اكتمال التحسين"
        yield 900  # بعد انتهاء حركة الظهور (للصورة)
        _ts = [t_ for t_ in w.findChildren(QtWidgets.QFrame, "toast") if t_.isVisible()
               and any("اكتمل تحسين الترجمة" in l_.text() for l_ in t_.findChildren(QtWidgets.QLabel))]
        assert _ts, "الإشعار غير ظاهر"
        shot(w, "share_after_refine")
        _bs = {b_.text().strip(): b_ for b_ in _ts[-1].findChildren(QtWidgets.QPushButton)}
        assert any("مشاركة" in k for k in _bs), list(_bs)
        next(b_ for k, b_ in _bs.items() if "لا تسألني" in k).click()
        yield 200
        assert (app_mod.lib_get(rpgm) or {}).get("share_ask_off"), "«لا تسألني لهذه اللعبة» لم يُحفظ"
        assert not w.refine_share_ask(rpgm, "Tiny Test Quest"), "سأل مرة أخرى بعد «لا تسألني»"
        app_mod.lib_set(rpgm, share_ask_off=None)
        app_mod.drafts_save(rpgm, {"Hello"})
        assert not w.refine_share_ask(rpgm, "Tiny Test Quest"), "سأل والتحسين لم يكتمل"
        app_mod.drafts_save(rpgm, set())
        ok("✔ بعد اكتمال تحسين الترجمة: إشعار «مشاركة»، و«لا تسألني عنها» يُحفظ")

        state["step"] = "unpack archive"  # مجلد لعبة فيه ملف مضغوط فقط (Futa Concoction): «فك الضغط هنا»
        import zipfile as _zf
        _ud = os.path.join(home, "Games", "Zipped Game")
        os.makedirs(_ud)
        _arc = os.path.join(_ud, "ZippedGame_Win.zip")
        with _zf.ZipFile(_arc, "w") as z_:
            for dp_, _dn, fn_ in os.walk(rpgm):
                for n_ in fn_:
                    fp_ = os.path.join(dp_, n_)
                    z_.write(fp_, os.path.join("Zipped Game", os.path.relpath(fp_, rpgm)))
        _l1 = app_mod.lib_load()
        app_mod.lib_save(_l1 + [{"path": _ud, "name": "Zipped Game", "engine": "custom", "label": "مخصص",
                                 "total": 0, "done": 0, "added": time.time()}])
        w.refresh_library()
        w.open_game(_ud)
        yield 300
        _ub = [b_ for b_ in w.findChildren(QtWidgets.QPushButton) if b_.accessibleName() == "gameUnpackBtn"]
        assert _ub, "بطاقة «اللعبة لم تُفك بعد» لم تظهر"
        shot(w, "unpack_card")
        n_box = len(boxes)
        # «العب» على لعبة لم تُفك بعد يفكها (كزر البطاقة)، لا رسالة «لم أجد ملف تشغيل» (My 4 Housemates، 5.157.0)
        w.play(_ud)
        t_end = time.time() + 30
        while (app_mod.lib_get(_ud) or {}).get("engine") != "rpgmaker":
            assert time.time() < t_end, "اللعبة لم تُفك أو لم يُعد فحصها: %s" % (app_mod.lib_get(_ud),)
            yield 200
        yield 300
        assert any(b_[0] == "box" and "فُكّت اللعبة" in b_[1] for b_ in boxes[n_box:]), boxes[n_box:]
        assert os.path.isfile(_arc), "حُذف الملف المضغوط بلا موافقة"
        assert not [b_ for b_ in w.findChildren(QtWidgets.QPushButton)
                    if b_.accessibleName() == "gameUnpackBtn" and b_.isVisible()], "البطاقة بقيت بعد الفك"
        # «عرّب الآن» على لعبة ما زالت مضغوطة: تُفك ثم يبدأ التعريب وحده، بلا سؤال الحذف
        _ud2 = os.path.join(home, "Games", "Zipped Game 2")
        os.makedirs(_ud2)
        import shutil as _shz
        _shz.copy(_arc, os.path.join(_ud2, "ZippedGame_Win.zip"))
        app_mod.lib_save(app_mod.lib_load() + [{"path": _ud2, "name": "Zipped Game 2", "engine": "custom",
                                                 "label": "مخصص", "total": 0, "done": 0, "added": time.time()}])
        _started = []
        _sj = w.start_job
        w.start_job = lambda p_, *a_, **k_: _started.append(p_)
        n_box = len(boxes)
        try:
            w.arabize_btn_click(_ud2)
            t_end = time.time() + 30
            while not _started:
                assert time.time() < t_end, "لم يبدأ التعريب بعد فك اللعبة: %s" % (app_mod.lib_get(_ud2),)
                yield 200
        finally:
            w.start_job = _sj
        assert _started == [_ud2] and (app_mod.lib_get(_ud2) or {}).get("engine") == "rpgmaker", _started
        assert not any("فُكّت اللعبة" in b_[1] for b_ in boxes[n_box:]), "سأل عن الحذف في الفك التلقائي"
        app_mod.lib_save(_l1)
        ok("✔ «فك الضغط هنا»: تُفك اللعبة، يُعاد فحصها (RPG Maker)، والأرشيف لا يُحذف إلا بموافقة")
        ok("✔ «عرّب الآن» على لعبة مضغوطة: تُفك ثم يبدأ تعريبها وحده")
        # «إضافة إلى مكتبة Steam» من صفحة اللعبة: اختصار في shortcuts.vdf وإشعار
        _st = os.path.join(home, "FakeSteam")
        os.makedirs(os.path.join(_st, "userdata", "42", "config"))
        _sr = app_mod.steam_roots
        app_mod.steam_roots = lambda: [_st]
        try:
            w.open_game(rpgm)
            yield 300
            _sb = [b_ for b_ in w.findChildren(QtWidgets.QPushButton) if b_.text().strip() == "إضافة إلى Steam"]
            assert _sb, "زر «إضافة إلى مكتبة Steam» غير موجود في إعدادات اللعبة"
            _sb[0].click()
            yield 300
        finally:
            app_mod.steam_roots = _sr
        _scs = app_mod.steam_shortcuts(os.path.join(_st, "userdata", "42", "config", "shortcuts.vdf"))
        assert len(_scs) == 1 and " play " in _scs[0].get("launchoptions", ""), _scs
        assert any("إلى Steam" in (t_.property("titleText") or "") for t_ in w._toasts), "لا إشعار بعد الإضافة"
        for t_ in list(w._toasts):
            t_.dismiss()
        ok("✔ «إضافة إلى مكتبة Steam»: اختصار يفتح اللعبة معرّبة")

        state["step"] = "light theme"  # المظهر الفاتح: الأيقونات تأخذ ألوانها من المظهر، لا رمادي المظهر الداكن
        w.go(0)
        yield 200
        w.toggle_theme()
        yield 400
        assert app_mod.load_cfg().get("theme") == "light", "المظهر الفاتح لم يُفعَّل"
        shot(w, "light_library")
        w.open_game(renpy)
        yield 500
        shot(w, "light_game_page")
        w.open_game_settings(None, "adv")
        yield 400
        shot(w, "light_game_settings")
        w.go(app_mod.PAGE_SCREEN)
        yield 300
        shot(w, "light_screen_page")
        w.toggle_theme()
        yield 400
        assert app_mod.load_cfg().get("theme") == "dark"
        w.go(0)
        yield 200
        ok("✔ المظهر الفاتح يُفتح ويُرجع عنه")

        state["step"] = "big screen"
        w.set_big(True)
        yield 800
        assert w.big_bar.isVisible(), "شريط الشاشة الكبيرة لم يظهر"
        assert app.font().pixelSize() == 19, "خط الشاشة الكبيرة لم يُطبّق"
        if w.pages.currentIndex() == 0 and w.shelf.isVisible():
            assert not w.pad.ring.isVisible() and type(w.pad.cur).__name__ == "BigCover", \
                "التحديد عند فتح الشاشة الكبيرة ليس على غلاف: %r" % w.pad.cur
        for size in ((1280, 800), (1920, 1080), (1280, 800)):
            w.resize(*size)
            yield 200
        pad = getattr(w, "pad", None)
        assert pad is not None, "يد التحكم (PadNav) لم تُجهّز"
        w.go(0)
        yield 400
        sh_ = w.shelf  # صف الأغلفة: اللعبة المختارة خلفية الشاشة، واليسار ينتقل للتالية
        assert sh_.isVisible() and not w.home_page.isVisible() and len(sh_.covers) >= 2, "صف الأغلفة لم يظهر"
        pad._set(pad._first())
        yield 300
        assert type(pad.cur).__name__ == "BigCover" and sh_.cur == pad.cur.i
        i0_ = sh_.cur
        pad.direction(-1, 0)
        yield 400
        assert sh_.cur == i0_ + 1 and pad.cur is sh_.covers[sh_.cur], "اليد لم تنتقل للغلاف التالي"
        assert pad.cur.width() > sh_.covers[i0_].width(), "الغلاف المختار ليس أكبر"
        assert not pad.ring.isVisible() and [k_ for k_, _t in pad.hint.items][0] == "A"
        shot(w, "big_shelf")
        # كمكتبة ستيم دك: ☰ قائمة خيارات اللعبة، وA صفحتها
        pad._active = lambda: True
        p0_ = sh_.card().path
        pad.on_button("start", True)
        yield 300
        mn_ = QtWidgets.QApplication.activePopupWidget()
        assert isinstance(mn_, QtWidgets.QMenu) and mn_.actions(), "☰ لم يعرض قائمة خيارات اللعبة"
        assert w.pages.currentIndex() == 0, "☰ غيّر الصفحة بدل عرض القائمة"
        pad.on_button("b", True)  # B يغلق القائمة كما في ستيم
        yield 200
        assert QtWidgets.QApplication.activePopupWidget() is None, "B لم يغلق قائمة الخيارات"
        # X الفلاتر وY الترتيب كمكتبة ستيم دك
        for b_, want_ in (("x", "بانتظار التعريب"), ("y", w.LIB_SORTS[0])):
            pad.on_button(b_, True)
            yield 300
            mn_ = QtWidgets.QApplication.activePopupWidget()
            assert isinstance(mn_, QtWidgets.QMenu) and want_ in [a_.text() for a_ in mn_.actions()], (b_, mn_)
            assert w.pages.currentIndex() == 0
            mn_.close()
            yield 100
        pad.on_button("a", True)
        yield 600
        assert w.pages.currentIndex() == 4 and w.game_path == p0_, "A لم يفتح صفحة اللعبة"
        pad.on_button("start", True)  # صفحة اللعبة: ☰ قائمة خياراتها كما في ستيم دك (لا الإعدادات)
        yield 300
        mn_ = QtWidgets.QApplication.activePopupWidget()
        assert isinstance(mn_, QtWidgets.QMenu), "☰ في صفحة اللعبة لم يعرض قائمتها"
        assert w.pages.currentIndex() == 4, "☰ في صفحة اللعبة غيّر الصفحة"
        mn_.close()
        yield 100
        for b_ in ("x", "y"):  # في ستيم دك لا يفعلان شيئاً في صفحة اللعبة
            pad.on_button(b_, True)
            yield 250
            assert QtWidgets.QApplication.activePopupWidget() is None and w.pages.currentIndex() == 4, b_
        pad.back()
        yield 500
        assert sh_.isVisible()
        w.big_grid_set(True)
        yield 300
        assert w.home_page.isVisible() and w.main_btn.isVisible(), "الشبكة لم تظهر في الشاشة الكبيرة"
        assert pad._card() is not None and pad._card().key == p0_, "التحديد ضاع عند فتح الشبكة: %s" % pad.cur
        # شكل العرض من Y ← «شكل العرض»: كل شكل بحجمه، والتحديد على لعبته، والمحفوظ للنافذة لا يتغير
        _win = app_mod.load_cfg().get("lib_view", "cover")
        pad.on_button("y", True)
        yield 300
        pad.on_button("a", True)  # أول ما فيها قائمة الأشكال
        yield 300
        mn_ = QtWidgets.QApplication.activePopupWidget()
        assert [a_.text() for a_ in mn_.actions() if a_.text()] == list(app_mod.LIB_BIG.values()) + ["أكبر", "أصغر"], mn_
        assert [a_.text() for a_ in mn_.actions() if a_.isChecked()] == ["أغلفة طولية"]
        pad.on_button("b", True)
        yield 100
        while QtWidgets.QApplication.activePopupWidget():
            QtWidgets.QApplication.activePopupWidget().close()
            yield 50
        for k_ in ("wide", "list", "cover"):
            w.lib_view_set(k_)
            yield 400
            assert w.grids[0].view == k_ and pad._card() and pad._card().key == p0_, "التحديد ضاع مع %s: %s" % (k_, pad.cur)
            assert app_mod.load_cfg()["lib_view_big"] == k_ and app_mod.load_cfg().get("lib_view", "cover") == _win
            shot(w, "big_" + k_)
        _mw = w.grids[0].MINW
        w.lib_view_set(size=2)
        yield 300
        assert w.grids[0].MINW > _mw and pad._card().key == p0_
        w.lib_view_set(size=1)
        pad.on_button("a", True)  # صفحتها ثم B: إليها نفسها
        yield 600
        assert w.pages.currentIndex() == 4 and w.game_path == p0_
        pad.back()
        yield 600
        assert w.home_page.isVisible() and pad._card() and pad._card().key == p0_, "الرجوع من صفحة اللعبة: %s" % pad.cur
        # صف «آخر ما لعبت» بيد التحكم: من الألعاب إليه، ويساراً، وتحت يرجع إلى الألعاب
        _rg = w.lib_recent.grid
        assert w.lib_recent.isVisible() and _rg.count() >= 1 and _rg.height() > 270
        for _ in range(6):
            if pad.cur is _rg:
                break
            pad.direction(0, -1)
            yield 250
        assert pad.cur is _rg and _rg.currentRow() >= 0, "اليد لا تصل إلى صف «آخر ما لعبت»: %s" % pad.cur
        w.lib_view_set("shelf")
        yield 400
        assert sh_.isVisible() and type(pad.cur).__name__ == "BigCover"
        _dls = app_mod.dl_load()
        app_mod.dl_save(dict(_dls, **{"itch:big1": {"key": "itch:big1", "store": "itch", "id": "9", "title": "Big Download",
                                                    "status": "paused", "got": 30, "size": 100, "t": time.time()}}))
        w.refresh_library()
        yield 300
        assert sh_.cards[0].key == "dl:itch:big1" and sh_.cards[0].state()[2] == 0.3, "ما يُنزَّل ليس في صف الأغلفة"
        app_mod.dl_save(_dls)
        w.refresh_library()
        yield 300
        sh_.select(sh_.rows[p0_])
        w.big_grid_set(True)
        yield 300
        # لوحة المفاتيح: ترتيب العربية 101 وأزرار لوحة ستيم دك (X حذف، Y مسافة، B إغلاق)
        _fld = w.lib_search
        _fld.setText("")
        pad.keyboard(_fld)
        yield 200
        _o = pad.osk
        assert _o is not None and _o.isVisible(), "لوحة المفاتيح لم تظهر"
        if _o.lang != "ar":
            _o.toggle_lang()
        _txt = ["".join(b_.text() for b_ in r_) for r_ in _o.rows[:4]]
        assert _txt[0].startswith("ذ1") and _txt[1] == "ضصثقفغعهخحجد" and _txt[2].startswith("شسيبلاتنمكط↵") and "لا" in _txt[3], _txt
        # كلوحة ستيم دك: من اليسار لليمين كاللوحة الحقيقية (ض أعلى اليسار) رغم أن البرنامج من اليمين لليسار
        assert _o.rows[1][0].x() < _o.rows[1][1].x(), "اللوحة معكوسة: ض ليس في اليسار"
        assert _o.rows[0][-1].text().startswith("⌫") and _o.rows[3][0].text().startswith("⇧"), _txt
        assert not pad.ring.isVisible(), "إطار التحديد الذهبي ظاهر فوق لوحة المفاتيح"
        # التنقل كاللوحة نفسها: اليمين يذهب يميناً، والأعلى/الأسفل للزر الذي فوقه/تحته في الشاشة
        _o.r, _o.c = 2, 3
        _x0 = _o.rows[2][3].geometry().center().x()
        _o.pad_dir(1, 0)
        assert _o.rows[2][_o.c].geometry().center().x() > _x0, "السهم الأيمن ذهب يساراً"
        _o.pad_dir(-1, 0)
        assert _o.c == 3, _o.c
        _o.r, _o.c = 2, len(_o.rows[2]) - 1  # ↵ في آخر الصف الثالث
        _o.pad_dir(0, 1)
        assert _o.rows[3][_o.c].text().startswith("⇧"), _o.rows[3][_o.c].text()  # تحته ⇧ الأيمن
        _o.pad_dir(0, 1)
        assert "إخفاء" in _o.rows[4][_o.c].text(), _o.rows[4][_o.c].text()
        _o.r, _o.c = 1, 0
        _o.paint_cur()
        shot(w, "osk_ar")
        assert _o.panel.width() == _o.width() and _o.panel.geometry().bottom() >= _o.height() - 1, "ليست بعرض الشاشة في أسفلها"
        _o.r, _o.c = 1, 0
        pad.on_button("a", True)
        yield 150
        pad.on_button("y", True)
        pad.on_button("a", True)
        yield 150
        assert _fld.text() == "ض ض", repr(_fld.text())
        # كلوحة ستيم دك: L2 مضغوطاً Shift (العربية: ا ← أ)، ويرجع عند تركه
        pad.on_button("lt", True)
        yield 100
        _t2 = "".join(b_.text() for b_ in _o.rows[2])
        assert _o.shift and "أ" in _t2 and "لأ" in _t2, _t2
        assert _o.rows[0][7].text() == "&&", "زر & فارغ"
        shot(w, "osk_ar_shift")
        _o.r, _o.c = 2, [b_.text() for b_ in _o.rows[2]].index("أ")
        pad.on_button("a", True)
        pad.on_button("lt", False)
        yield 100
        assert not _o.shift and _fld.text() == "ض ضأ", repr(_fld.text())
        pad.on_button("x", True)
        pad.on_button("x", True)
        assert _fld.text() == "ض ", repr(_fld.text())
        pad.on_button("lb", True)
        assert _o.lang == "en" and "".join(b_.text() for b_ in _o.rows[1]) == "qwertyuiop"
        pad.on_button("lb", True)
        pad.on_button("b", True)
        yield 200
        assert not _o.isVisible(), "B لم يغلق لوحة المفاتيح"
        _fld.setText("")
        # ستيم دك: «تتراقص فوق وتحت» — غلاف أطول من العرض مع هامشه: متابعته مرة ثانية لا تحرّك الصفحة
        ar_, tl_ = pad._scroll_area(), next((c_ for c_ in pad._cands() if type(c_).__name__ == "LibGrid"), None)
        if ar_ is not None and tl_ is not None:
            seen_ = []
            sz_ = w.size()
            w.resize(1280, 720)
            yield 200
            for _ in range(3):
                pad._follow(ar_, tl_, tl_.visualRect(tl_.model().index(tl_.count() - 1, 0)))
                yield 320
                seen_.append(ar_.verticalScrollBar().value())
            assert len(set(seen_)) == 1, "الشبكة تهتز مع كل نقلة: %s" % seen_
            w.resize(sz_)
            yield 200
        pad.back()
        yield 300
        assert sh_.isVisible(), "الرجوع من الشبكة لم يُعِد صف الأغلفة"
        for dx, dy in ((1, 0), (1, 0), (0, 1), (-1, 0), (0, -1)):  # تنقل بيد التحكم بين البطاقات
            pad.direction(dx, dy)
            yield 150
        # ستيم دك: «التنقل يتداخل» — إشعار منبثق فوق الصفحة لا يخطف التحديد، والتنقل يبقى في منطقة المؤشر
        w.toast("إشعار تجريبي", "فوق المكتبة", "ok", [("زر الإشعار", lambda: None)], 8000)
        yield 300
        for dx, dy in ((0, 1), (0, 1), (-1, 0), (0, 1), (1, 0), (0, -1)):
            pad.direction(dx, dy)
            yield 120
            assert not pad._in_toast(pad.cur), "التحديد قفز إلى زر الإشعار المنبثق"
        _z0 = pad._zone(pad.cur)
        pad.direction(1, 0)
        yield 120
        assert pad._zone(pad.cur) is _z0 or not [c_ for c_ in pad._cands() if pad._zone(c_) is _z0
                                                 and pad._rect(c_).center().x() > pad._rect(pad.cur).center().x()], \
            "التنقل خرج من منطقة المؤشر وفيها عنصر في نفس الاتجاه"
        w.open_game(rpgm)  # صفحة لعبة داخل الشاشة الكبيرة (سبب توقف 5.60.0)
        yield 800
        # قائمة اللعبة لها زر واحد («خيارات»): زر «الإعدادات» الكبير كان يفتح القائمة نفسها (طلب المستخدم على ستيم دك)
        _acts = [b_.text().strip() for b_ in w.findChildren(QtWidgets.QPushButton)
                 if b_.objectName() in ("bigAct", "bigActMain") and b_.isVisible()]
        assert len(_acts) == 3 and "الإعدادات" not in _acts, "أزرار صفحة اللعبة الكبيرة: %s" % _acts
        assert sum(1 for b_ in w.findChildren(QtWidgets.QPushButton)
                   if b_.isVisible() and b_.accessibleName() == "gameMoreBtn") == 1, "زر «خيارات» ليس واحداً"
        # بطاقتا الإضافات والباتشات بيد التحكم: من قائمة اللعبة إلى أول زر، وامتلاء البطاقة ثانية لا يضيّع التحديد
        _idx8, _ofs8 = app_mod.patch_index, w.open_patch_page
        _pg8 = lambda k_: {"pub": k_, "name": "Pub " + k_, "page": "https://pub.com/", "kind": "", "title": "G", "account": False, "verify": False,
                           "hosts": [], "os": [], "ver": [], "dlc": {}, "no_dlc": {}}
        app_mod.patch_index = lambda: {"4242": [_pg8("a"), _pg8("b")]}
        _was8, _went8 = (app_mod.lib_get(rpgm) or {}).get("appid"), []
        app_mod.lib_set(rpgm, appid="4242")
        w.open_patch_page = lambda p_, x_: _went8.append(x_["pub"])
        try:
            w.open_game(rpgm)
            w.patches_show(rpgm)
            yield from until(lambda: w.patches_host.ready and w.patches_host.data and pad.cur is not None
                             and pad._alive(pad.cur) and w.patches_host.isAncestorOf(pad.cur))
            _row8 = lambda: w.card_row_key(pad.cur, w.patches_host)
            while _row8() != "b":
                _b8 = pad.cur
                pad.direction(0, 1)
                yield 150
                assert pad.cur is not _b8 and w.patches_host.isAncestorOf(pad.cur), "لا يصل يد التحكم إلى صفوف بطاقة الباتشات"
            shot(w, "big_patches")
            w.addons_fill(w.patches_host, dict(w.patches_host.data, page="https://f95zone.to/threads/x.1/"), True)
            yield 200
            assert pad._alive(pad.cur) and _row8() == "b" and pad.cur.text() == "افتح صفحته", "ضاع التحديد حين امتلأت البطاقة ثانية"
            pad.activate()
            yield from until(lambda: _went8)
            assert _went8 == ["b"], _went8
        finally:
            app_mod.patch_index, w.open_patch_page = _idx8, _ofs8
            app_mod.lib_set(rpgm, appid=_was8)
        w.open_game(rpgm)
        yield 500
        pad._set(pad._first_on_page())
        pad.direction(0, 1)
        yield 150
        pad.back()
        yield 500
        # ألعابي في المنصات في الشاشة الكبيرة: تبويب في الشريط، والتنقل بين الألعاب بيد التحكم
        app_mod.stores_save({"steam": {"id": "76561198000000002", "name": "Tester", "key": ""}})
        with open(app_mod._owned_cache("steam"), "w", encoding="utf-8") as f:
            json.dump([{"key": "steam:%d" % n, "store": "steam", "id": str(n), "title": "Game %d" % n, "image": ""}
                       for n in range(1, 7)], f)
        assert any(k == 7 for _, k in w.big_tabs), "تبويب «المتاجر» غير موجود في الشاشة الكبيرة"
        w.big_section(1)
        yield 600
        assert w.pages.currentIndex() == 7 and w.shop_bar_top.isVisible(), "L1/R1 لم ينتقل إلى «المتاجر»"
        shot(w, "shop_big")
        w.go(0)
        yield 300
        m_ = w.build_lib_filter_menu()  # X في يد التحكم
        next(a_ for a_ in m_.actions() if a_.text() == "غير مثبتة").trigger()
        yield from until(lambda: len(w.lib_cards) == 6 and w.lib_filter == "not")
        ol_ = w.grids[0]
        assert ol_.count() == 6 and w.shelf.isHidden() and pad._first() is ol_, ol_.count()
        shot(w, "library-not-installed-big")
        pad._set(ol_)
        yield 100
        ol_.setCurrentRow(-1)
        pad.direction(0, 1)  # أول ضغطة: تحديد أول لعبة
        pad.direction(-1, 0)
        yield 150
        assert ol_.currentRow() >= 1, "يد التحكم لا تتنقل بين ألعاب المنصات: %d" % ol_.currentRow()
        pad.direction(0, -1)
        for _ in range(6):
            pad.direction(0, -1)
            yield 60
        assert not isinstance(pad.cur, QtWidgets.QListWidget) and ol_.currentRow() < 0, "لا خروج من الشبكة لأعلى"
        w.big_go_back()  # B: من «غير مثبتة» إلى صف الأغلفة
        yield 300
        assert w.lib_filter == "all" and w.owned_rb.isHidden() and w.shelf.isVisible(), "الرجوع من «غير مثبتة»"
        app_mod.store_logout("steam")
        w.show_settings("storage")  # التخزين في الشاشة الكبيرة: المراجعة بيد التحكم، وB يرجع منها لا من الإعدادات
        yield 600
        su_ = w.stor_ui
        t_end = time.time() + 30
        while su_["scan"] or su_["data"] is None:
            assert time.time() < t_end, su_["intro"].text()
            yield 100
        w.storage_render(dict(su_["data"], items=[
            {"id": "x%d" % n_, "kind": "web", "name": "بند %d" % n_, "why": "سبب قصير", "size": (n_ + 1) << 20, "safe": n_ < 2, "paths": None}
            for n_ in range(4)]))
        yield 300
        shot(w, "storage-big")
        pad._set(su_["go"])
        pad.activate()
        yield 400
        assert su_["review"].isVisible() and isinstance(pad.cur, QtWidgets.QCheckBox), pad.cur
        was_ = pad.cur.isChecked()
        pad.activate()
        yield 200
        assert pad.cur.isChecked() != was_, "A لا يغيّر التحديد"
        for _ in range(4):
            pad.direction(0, 1)
            yield 60
        shot(w, "storage-big-review")
        assert pad.cur in (su_["clean"],) or pad.cur.text() == "رجوع", "يد التحكم لا تصل لزر التنظيف: %s" % pad.cur
        pad.back()
        yield 400
        assert su_["home"].isVisible() and w.pages.currentIndex() == 3, "B خرج من الإعدادات بدل المراجعة"
        # ستيم دك: «أواجه صعوبة في التنقل» — يسار من القسم كان يقفز للشريط العلوي ولا يصل لأي خيار
        w.set_secs["translate"]()
        yield 350
        pad._set(pad._first())
        nb_ = w.set_pill.buttons
        assert pad.cur is nb_[0], pad.cur
        pad.direction(0, 1)
        yield 300
        assert pad.cur is nb_[1] and nb_[1].isChecked() and w.set_stack.currentIndex() == 1, "الأسهم لا تفتح القسم"
        w.set_secs["look"]()  # قسم كثير الخيارات
        yield 300
        pad._set(next(b_ for b_ in nb_ if b_.isChecked()))
        pad.direction(-1, 0)
        yield 300
        assert w.set_stack.isAncestorOf(pad.cur), "يسار لا يدخل خيارات القسم"
        ys_ = []
        for _ in range(12):
            ys_.append(pad.cur.mapTo(w.set_stack.currentWidget().widget(), QtCore.QPoint(0, 0)).y())
            pad.direction(0, 1)
            yield 260
            assert w.set_stack.isAncestorOf(pad.cur), "التحديد خرج من الخيارات"
        assert ys_ == sorted(ys_) and len(set(ys_)) >= 4, "تحت لا يمر على الخيارات بالترتيب: %s" % ys_
        pad.direction(1, 0)
        yield 200
        assert pad.cur is next(b_ for b_ in nb_ if b_.isChecked()), "يمين لا يرجع لقائمة الأقسام"
        for _ in range(7):  # الأقسام التي فوقه، البحث، تبويب الإعدادات، ثم لا شيء فوقه
            pad.direction(0, -1)
            yield 200
        assert pad.cur in [b_ for b_, _k in w.big_tabs], "فوق لا يصل إلى الشريط العلوي ويقف: %s" % pad.cur
        pad.direction(0, 1)
        yield 200
        assert pad.cur is nb_[0], "تحت من الشريط العلوي لا يرجع للقسم المفتوح"
        pad.direction(0, 1)
        yield 200
        pad.direction(-1, 0)
        yield 200
        pad.back()
        yield 200
        assert pad.cur is nb_[1] and w.pages.currentIndex() == 3, "B لا يرجع من الخيار إلى الأقسام"
        w.set_secs["steam"]()  # شريط المنصات بيد التحكم: من القسم إليه، ثم يساراً وA تفتح المنصة
        yield 300
        pad._set(w.set_nav["platforms"])
        pad.direction(-1, 0)
        yield 250
        assert pad.cur is w.plat_seg.btns["steam"], "يد التحكم لا تصل إلى شريط المنصات: %s" % pad.cur
        pad.direction(-1, 0)
        yield 250
        assert pad.cur is w.plat_seg.btns["gog"], pad.cur
        pad.activate() if hasattr(pad, "activate") else pad.cur.click()
        yield 250
        assert w.set_plat == "gog" and w.plat_boxes["gog"].isVisible(), "A على المنصة لا تفتحها"
        w.show_settings("help")
        yield 250
        assert w.report_now.isVisible(), "لا إرسال مباشر للتقرير في الشاشة الكبيرة"
        sw_ = next(c_ for c_ in w.findChildren(QtWidgets.QCheckBox) if c_.property("bare"))
        assert sw_.t == (1.0 if sw_.isChecked() else 0.0), "المفتاح لا يعكس حالته: %s" % sw_.t
        p_ = w.set_pill  # خلفية القسم المختار تنزلق وتستقر عليه
        w.set_secs["translate"]()  # غير القسم المفتوح (المساعدة)
        yield 60
        mid_ = p_.geometry().y()
        yield 400
        assert p_.geometry() == p_.target().geometry() and mid_ != p_.geometry().y(), "خلفية القسم لا تنزلق"
        w.set_secs["storage"]()
        yield 400
        nav_ = sorted((b_.geometry() for b_ in w.findChildren(QtWidgets.QPushButton, "setNavBtn") if b_.isVisible()),
                      key=lambda g_: g_.y())
        if w.height() >= 780:
            assert len(nav_) >= 7 and all(a_.bottom() < b_.top() for a_, b_ in zip(nav_, nav_[1:])), \
                "أقسام الإعدادات متراكبة في الشاشة الكبيرة: %s" % [(g_.y(), g_.height()) for g_ in nav_]
        n_ = w.statusBar()
        n_.showMessage("رسالة طويلة")
        yield 350
        assert w.height() - n_.geometry().bottom() > 60, "الرسالة تغطي تلميحات يد التحكم"
        n_.clearMessage()
        pad._set(pad._first())
        for dx, dy in ((0, 1), (0, 1), (-1, 0), (0, 1), (1, 0), (0, -1)):
            pad.direction(dx, dy)
            yield 120
        assert pad.cur is not None, "يد التحكم لم تجد عناصر في صفحة الإعدادات"
        w.go(0)
        yield 500
        # الأقسام الجديدة بيد التحكم: تبويبات «الترجمة»، وأقسام «إعدادات اللعبة» وزر رجوعها
        w.go(5)
        yield 400
        _c = pad._cands()
        _tabs = [w.tr_seg.btns[pg_] for pg_, _t in app_mod.TR_TABS]
        assert all(b_.isVisible() and b_ in _c for b_ in _tabs), "تبويبات «الترجمة» لا تصلها يد التحكم"
        pad._set(_tabs[1])
        pad.activate()
        yield 400
        assert w.pages.currentIndex() == app_mod.TR_TABS[1][0], "A على تبويب «مراجعة الترجمة» لم يفتحه"
        w.open_game(renpy)
        yield 400
        w.open_game_settings()
        yield 500
        assert w.pages.currentIndex() == app_mod.PAGE_GAME_SETTINGS
        _c = pad._cands()
        _gb = [b_ for b_ in w.gs_nav.findChildren(QtWidgets.QPushButton, "setNavBtn") if b_.isVisible()]
        assert len(_gb) >= 3 and all(b_ in _c for b_ in _gb) and w.gs_back in _c, "أقسام إعدادات اللعبة لا تصلها يد التحكم"
        _k0 = w.gs_key
        pad._set(_gb[1])
        pad.activate()
        yield 400
        assert _gb[1].isChecked() and w.gs_key != _k0, "A على قسم في إعدادات اللعبة لم يفتحه: %s" % w.gs_key
        shot(w, "big_game_settings")
        pad.back()  # B يرجع لصفحة اللعبة، لا للمكتبة
        yield 500
        assert w.pages.currentIndex() == 4, "B من إعدادات اللعبة لم يرجع لصفحتها: %d" % w.pages.currentIndex()
        w.go(0)
        yield 300
        w.set_big(False)
        yield 600
        assert not w.big_bar.isVisible(), "الخروج من الشاشة الكبيرة لم يعمل"
        ok("✔ الشاشة الكبيرة تفتح وتُغلق، والتنقل بيد التحكم يعمل")
        state["step"] = "done"

    gen = steps()
    out = {"rc": None}

    def tick():
        try:
            ms = next(gen)
        except StopIteration:
            out["rc"] = 0
            QtWidgets.QApplication.instance().quit()
            return
        except Exception:  # noqa
            out["rc"] = 1
            errors.append("الخطوة «%s»:\n%s" % (state["step"], traceback.format_exc()))
            QtWidgets.QApplication.instance().quit()
            return
        if errors:
            out["rc"] = 1
            QtWidgets.QApplication.instance().quit()
            return
        QtCore.QTimer.singleShot(ms, tick)

    # نبدأ خطوات الفحص حين يدخل البرنامج حلقة الأحداث
    orig_exec = QtWidgets.QApplication.exec

    def exec_with_driver(*a, **k):
        app_hook = sys.excepthook  # qt_gui تضع معالجها الخاص؛ نسجّل الأخطاء فوقه

        def chained(tp, val, tb):
            hook(tp, val, tb)
            app_hook(tp, val, tb)
        sys.excepthook = chained
        QtCore.QTimer.singleShot(500, tick)
        QtCore.QTimer.singleShot(12 * 60 * 1000, lambda: (errors.append("انتهت المهلة الكلية عند: " + state["step"]),
                                                         QtWidgets.QApplication.instance().quit()))
        return orig_exec()
    QtWidgets.QApplication.exec = exec_with_driver

    app_mod.qt_gui()
    crit = [b for b in boxes if b[0] == "critical"]
    if errors or crit or out["rc"] != 0:
        fail("فشل فحص الواجهة عند «%s»:\n%s\n%s" % (state["step"], "\n".join(errors)[-6000:], crit))
    if deleted:
        print("::warning::%d خطأ «عنصر أُغلق قبل مؤقّته» (يتجاهلها البرنامج):%%0A%s"
              % (len(deleted), deleted[0].replace("\n", "%0A")[:1500]), flush=True)
    # flush: بلا تفريغ يضيع السطر مع os._exit، فلا يُعرف من السجل هل انتهت العملية بخطأ قبل النجاح أم بعده
    print("✔ فحص الواجهة كاملاً نجح (%.0f ث)" % (time.time() - state["t"]), flush=True)


if __name__ == "__main__":
    import faulthandler
    faulthandler.enable(all_threads=True)  # انهيار (Segmentation fault) يكتب مكانه في السجل بدل أن يضيع
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("startup", "all"):
        startup()
    if mode in ("rollback", "all"):
        rollback()
    if mode in ("drive", "all"):
        drive()
    A = sys.modules.get("arabizer_under_test")
    (A._end_process if A else os._exit)(0)  # كما ينهي البرنامج نفسه: خيوط الخلفية لا تؤخر انتهاء الفحص
