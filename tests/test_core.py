# -*- coding: utf-8 -*-
"""فحوص أساسية بلا واجهة: البناء، التحميل، تعريب لعبتين صغيرتين، وحارس بدء التشغيل (الرجوع التلقائي).

    python3 tests/test_core.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H  # noqa: E402

HOME = H.fresh_home()
APP = H.load_app()
H.patch_offline_translation(APP)


def _write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def _run(args, env_home, timeout=120, extra_env=None):
    env = dict(os.environ, HOME=env_home, USERPROFILE=env_home, PYTHONDONTWRITEBYTECODE="1")
    env.pop("ARABIZER_NO_REDIRECT", None)
    env.pop("ARABIZER_ROLLED_BACK", None)
    env.update(extra_env or {})
    return subprocess.run([sys.executable] + args, capture_output=True, text=True, timeout=timeout, env=env)


class Build(unittest.TestCase):
    def test_build_matches_src(self):
        r = subprocess.run([sys.executable, os.path.join(H.REPO, "tools", "build.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_version_readable_by_updater(self):
        txt = _read(H.APP)
        m = re.search(r'^VERSION = "([0-9.]+)"', txt[:4000], re.M)
        self.assertTrue(m, "VERSION يجب أن يكون في أول 4000 حرف")
        self.assertEqual(m.group(1), APP.VERSION)
        published = _read(os.path.join(H.REPO, "version.txt")).strip()
        self.assertGreaterEqual(APP._ver_tuple(APP.VERSION), APP._ver_tuple(published),
                                "VERSION أقدم من version.txt المنشور")

    def test_deleted_qt_object_is_benign(self):
        e = RuntimeError("libshiboken: Internal C++ object (PySide6.QtCore.QVariantAnimation) already deleted.")
        self.assertTrue(APP._qt_deleted_error(RuntimeError, e))
        self.assertFalse(APP._qt_deleted_error(NameError, NameError("name 'big' is not defined")))

    def test_launchers_point_at_arabizer_py(self):
        for p in ("Start-Linux.sh", "Start-Windows.bat", os.path.join("Game Arabizer.app", "Contents", "MacOS", "GameArabizer")):
            self.assertIn("arabizer.py", _read(os.path.join(H.REPO, p)), p)


class Arabize(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="games-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _arabize(self, name):
        root = H.copy_fixture(name, self.tmp)
        logs = []
        cb = APP.Callbacks(log=logs.append, status=logs.append)
        res = APP.arabize_game(root, dict(APP.load_cfg(), provider="google"), cb)
        self.assertTrue(res.get("ok"), "%s\n%s" % (res, "\n".join(map(str, logs))[-3000:]))
        return root, res

    def test_renpy(self):
        root, res = self._arabize("renpy_mini")
        self.assertGreaterEqual(res["total"], 5)
        self.assertEqual(res["done"], res["total"])
        g = os.path.join(root, "game")
        self.assertTrue(os.path.isfile(os.path.join(g, "zz_arabizer.rpy")))
        # ملفات اللعبة الأصلية لم تُعدّل
        self.assertEqual(_read(os.path.join(g, "script.rpy")),
                         _read(os.path.join(H.FIXTURES, "renpy_mini", "game", "script.rpy")))
        mem = res["proj"].memory
        self.assertTrue(all(H.has_arabic(v) for v in mem.values()), mem)
        # الوسوم والمتغيرات محفوظة
        k = [s for s in mem if "{b}" in s][0]
        self.assertIn("{b}", mem[k])
        self.assertIn("[name]", mem[k])
        lib = [x for x in APP.lib_load() if os.path.abspath(x["path"]) == os.path.abspath(root)]
        self.assertTrue(lib, "اللعبة لم تُضف للمكتبة")

    def test_rpgmaker_mv(self):
        root, res = self._arabize("rpgmv_mini")
        self.assertGreater(res["total"], 5)
        m = json.loads(_read(os.path.join(root, "www", "data", "Map001.json")))
        lines = [c["parameters"][0] for c in m["events"][1]["pages"][0]["list"] if c["code"] == 401]
        self.assertTrue(all(H.has_arabic(s) for s in lines), lines)
        self.assertTrue(any("\\N[1]" in s for s in lines), lines)  # رمز المحرك محفوظ
        sysj = json.loads(_read(os.path.join(root, "www", "data", "System.json")))
        self.assertTrue(H.has_arabic(sysj["gameTitle"]))
        # النسخة الأصلية محفوظة للاسترجاع
        self.assertTrue(os.path.isdir(os.path.join(root, APP.BACKUP_DIR)))


def _load_validator():
    import importlib.util
    spec = importlib.util.spec_from_file_location("shared_process", os.path.join(H.REPO, ".github", "shared-library", "process.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SharedLibrary(unittest.TestCase):
    """مكتبة التعريبات المشتركة: هوية اللعبة، المشاركة، التطبيق (مع حفظ التصحيحات اليدوية)، الإصدار، والفحص الآلي."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shared-")
        self.V = _load_validator()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _arabize(self, root):
        res = APP.arabize_game(root, dict(APP.load_cfg(), provider="google"), APP.Callbacks(log=lambda m: None))
        self.assertTrue(res.get("ok"), res)
        return res

    def test_ids_from_links(self):
        f = APP.shared_id_from_url
        self.assertEqual(f("https://f95zone.to/threads/my-game-v0-7-dev.123456/"), "f95-123456")
        self.assertEqual(f("https://Some-Dev.itch.io/Cool-Game"), "itch-some-dev/cool-game")
        self.assertEqual(f("https://store.steampowered.com/app/1234/X/"), "steam-1234")
        self.assertIsNone(f("https://example.com/game"))

    def test_version_state(self):
        s = APP.shared_version_state
        self.assertEqual(s("0.7", "v0.7"), "same")
        self.assertEqual(s("0.7", "0.8"), "older")
        self.assertEqual(s("0.9", "0.8"), "newer")
        self.assertEqual(s("0.7", None), "unknown")
        self.assertIn("أقدم", APP.shared_version_note({"version": "0.7"}, "0.8"))
        self.assertEqual(APP.shared_version_note({"version": "0.8"}, "0.8"), "")

    def test_share_then_apply_on_another_install(self):
        # اللاعب الأول: يعرّب، يصحّح جملة بيده، ويشارك
        a = os.path.join(self.tmp, "a")
        os.makedirs(a)
        ra = H.copy_fixture("rpgmv_mini", a)
        res = self._arabize(ra)
        APP.lib_set(ra, page_url="https://f95zone.to/threads/tiny-test-quest.99001/", inst_ver="0.7")
        src = sorted(res["proj"].memory)[0]
        APP.manual_mark(ra, {src: "تصحيح يدوي من اللاعب"})
        payload, gz = APP.shared_build(ra, None, "0.7")
        self.assertEqual(payload["game"]["key"], "f95-99001")
        self.assertEqual(payload["memory"][src], "تصحيح يدوي من اللاعب")
        self.assertEqual(payload["manual"], [src])
        errs, stats = self.V.validate(payload)
        self.assertEqual(errs, [], errs)
        self.assertEqual(stats["manual"], 1)
        got = APP.shared_parse(gz, __import__("hashlib").sha256(gz).hexdigest())
        self.assertEqual(got["memory"], payload["memory"])
        # اللاعب الثاني: نفس اللعبة (إصدار أحدث)، يجدها الفهرس بالمعرّف، ويطبّقها قبل التعريب
        b = os.path.join(self.tmp, "b")
        os.makedirs(b)
        rb = H.copy_fixture("rpgmv_mini", b)
        APP.lib_update({"root": rb, "engine": "rpgmaker", "label": "RPG Maker MV/MZ"}, 0, 0)
        APP.lib_set(rb, page_url="https://f95zone.to/threads/tiny-test-quest.99001/", inst_ver="0.8")
        pack = {"id": 7, "key": "f95-99001", "keys": ["f95-99001"], "name_key": "tiny-test-quest", "version": "0.7",
                "count": len(payload["memory"]), "sha256": "x"}
        hit = APP.shared_lookup(rb, allow_net=False, packs=[pack])
        self.assertEqual(hit["match"], "id")
        self.assertIn("أقدم", hit["note"])
        self.assertTrue(APP.shared_should_offer(rb))
        mine = sorted(payload["memory"])[1]
        APP.tr_merge_into(rb, {mine: "تصحيحي أنا"})  # تصحيح يدوي سابق عند اللاعب الثاني لا يُستبدل
        APP.manual_mark(rb, {mine: "تصحيحي أنا"})
        shared = dict(payload, memory={k: "مشترك " + v for k, v in payload["memory"].items()})
        n = APP.shared_apply(rb, shared, pack)
        self.assertGreater(n, 5)
        self.assertFalse(APP.shared_should_offer(rb))
        mem = APP.tr_load(APP.tr_memory_path(rb))
        self.assertNotEqual(mem.get(mine), "مشترك " + payload["memory"][mine])
        calls = []
        orig = APP.Translator.translate
        APP.Translator.translate = lambda self, texts, *a, **k: (calls.append(list(texts)), orig(self, texts, *a, **k))[1]
        try:
            res2 = self._arabize(rb)
        finally:
            APP.Translator.translate = orig
        m2 = res2["proj"].memory
        fixed = {s for s in shared["memory"] if APP.known_ui(s)} - set(shared["manual"])  # عبارات القوائم الثابتة
        want = {s: v for s, v in shared["memory"].items() if s != mine and s not in fixed}
        self.assertEqual({s: m2.get(s) for s in want}, want, "التعريب المشترك لم يُستخدم كما هو")
        self.assertEqual(m2[src], "مشترك تصحيح يدوي من اللاعب")
        self.assertEqual(m2[mine], "تصحيحي أنا")
        self.assertIn(src, APP.manual_load(rb))  # تصحيح صاحب التعريب صار محمياً هنا
        self.assertFalse([x for c in calls for x in c if x in shared["memory"]], "تُرجم من جديد ما في التعريب المشترك")
        self.assertEqual((APP.lib_get(rb) or {}).get("shared_pack", {}).get("id"), 7)

    def test_lookup_by_name_only_when_no_id(self):
        r = os.path.join(self.tmp, "Some Game v0.3")
        os.makedirs(r)
        APP.lib_update({"root": r, "engine": "renpy", "label": "Ren'Py"}, 0, 0)
        p1 = {"id": 1, "key": "f95-1", "keys": ["f95-1"], "name_key": "some-game", "version": "0.3"}
        hit = APP.shared_lookup(r, allow_net=False, packs=[p1])  # لعبتنا بلا معرّف: نعرض بالاسم مع تنبيه
        self.assertEqual(hit["match"], "name")
        p2 = dict(p1, id=2, keys=[], key=None)
        APP.lib_set(r, page_url="https://f95zone.to/threads/x.1/")
        hit = APP.shared_lookup(r, allow_net=False, packs=[p1, p2])
        self.assertEqual((hit["pack"]["id"], hit["match"]), (1, "id"))
        APP.lib_set(r, page_url="https://f95zone.to/threads/x.999/")  # لعبة أخرى بنفس الاسم: لا نخلط
        hit = APP.shared_lookup(r, allow_net=False, packs=[p1, p2])
        self.assertEqual((hit["pack"]["id"], hit["match"]), (2, "name"))

    def _good(self, **over):
        mem = {"Hello there %d {name}" % i: "مرحباً %d {name}" % i for i in range(30)}
        p = {"format": 1, "game": {"key": "steam-10", "keys": ["steam-10"], "name": "G", "version": "1.0"},
             "memory": mem, "manual": [], "names": [["Eileen", "آيلين"]], "note": ""}
        p.update(over)
        return p

    def test_validator_rejects_spam(self):
        V = self.V
        self.assertEqual(V.validate(self._good())[0], [])
        self.assertTrue(V.validate(self._good(game={"key": "my-site", "keys": ["my-site"]}))[0])
        eng = {"Hello there %d" % i: "Hello there %d" % i for i in range(30)}
        self.assertTrue(V.validate(self._good(memory=eng))[0])
        spam = {"Hello there %d" % i: "مرحباً http://spam.example/%d" % i for i in range(30)}
        self.assertTrue(V.validate(self._good(memory=spam))[0])
        broken = {"Hello there %d {name}" % i: "مرحباً %d" % i for i in range(30)}
        self.assertTrue(V.validate(self._good(memory=broken))[0])
        self.assertTrue(V.validate(self._good(memory={"Hi a": "مرحبا"}))[0])  # قليل جداً
        self.assertTrue(V.validate(self._good(manual=["not in memory"]))[0])
        import gzip
        bomb = gzip.compress(b"0" * (V.MAX_RAW + 10))
        with self.assertRaises(ValueError):
            V.gunzip_limited(bomb)
        with self.assertRaises(RuntimeError):
            APP._gunzip_limited(bomb)


def _make_version(text, version, broken=None):
    t = re.sub(r'^VERSION = "[0-9.]+"', 'VERSION = "%s"' % version, text, count=1, flags=re.M)
    if broken == "import":
        # خطأ أثناء تحميل الملف نفسه (بعد حارس بدء التشغيل)
        t = t.replace("\n# 1) تشكيل الحروف العربية", "\nraise RuntimeError('broken at import')\n# 1) تشكيل الحروف العربية", 1)
    return t


FAKE_PREV = '''# -*- coding: utf-8 -*-
VERSION = "%s"
import os, sys
print("PREV_RAN", VERSION, os.environ.get("ARABIZER_ROLLED_BACK", ""), flush=True)
'''


class StartupGuard(unittest.TestCase):
    """الرجوع التلقائي للإصدار السابق إن توقف إصدار جديد عند التشغيل."""

    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="guard-")
        self.appdir = os.path.join(self.home, ".game_arabizer", "app")
        os.makedirs(self.appdir)
        self.src = _read(H.APP)

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def _set_state(self, st):
        _write(os.path.join(self.appdir, "startup.json"), json.dumps(st))

    def _state(self):
        return json.loads(_read(os.path.join(self.appdir, "startup.json")))

    def _install(self, new_text, prev_version="1.0.0"):
        inst = os.path.join(self.appdir, "arabizer.py")
        _write(inst, new_text)
        _write(os.path.join(self.appdir, "arabizer_prev.py"), FAKE_PREV % prev_version)
        return inst

    def _assert_rolled_back(self, r, bad="99.0.0", prev="1.0.0"):
        out = r.stdout + r.stderr
        self.assertIn("PREV_RAN %s" % prev, r.stdout, out[-3000:])
        info = json.loads(r.stdout.split("PREV_RAN %s " % prev, 1)[1].strip().splitlines()[0])
        self.assertEqual(info["from"], bad)
        self.assertEqual(info["to"], prev)
        self.assertTrue(os.path.isfile(info["report"]), info)
        st = self._state()
        self.assertIn(bad, st["bad"])
        self.assertEqual(APP._guard_file_version(os.path.join(self.appdir, "arabizer.py")), prev)
        self.assertTrue(os.path.isfile(os.path.join(self.appdir, "arabizer_bad.py")))

    def test_crash_while_loading_rolls_back(self):
        inst = self._install(_make_version(self.src, "99.0.0", broken="import"))
        r = _run([inst], self.home)
        self._assert_rolled_back(r)
        self.assertIn("broken at import", _read(self._state()["bad"]["99.0.0"]["report"]))

    def _begin_in_subprocess(self, inst):
        code = ("import importlib.util,sys;s=importlib.util.spec_from_file_location('m',%r);"
                "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m._guard_begin();print('CONTINUED')" % inst)
        return _run(["-c", code], self.home)

    def test_crash_in_previous_session_rolls_back(self):
        inst = self._install(_make_version(self.src, "99.0.0"))
        self._set_state({"healthy": [], "bad": {}, "pending": {"version": "99.0.0", "tries": 1}})
        os.makedirs(os.path.join(self.home, ".game_arabizer", "logs"))
        _write(os.path.join(self.home, ".game_arabizer", "logs", "session.log"),
            "Game Arabizer 99.0.0\nFatal Python error: Segmentation fault\n")
        self._assert_rolled_back(self._begin_in_subprocess(inst))

    def test_two_unfinished_starts_roll_back(self):
        inst = self._install(_make_version(self.src, "99.0.0"))
        self._set_state({"healthy": [], "bad": {}, "pending": {"version": "99.0.0", "tries": 2}})
        self._assert_rolled_back(self._begin_in_subprocess(inst))

    def test_qt_override_error_rolls_back(self):
        """أخطاء دوال الواجهة (resizeEvent…) يبلّغ عنها PySide6 عبر unraisablehook — مثل توقف 5.60.1."""
        inst = self._install(_make_version(self.src, "99.0.0"))
        self._set_state({"healthy": ["1.0.0"], "bad": {}})  # الإصدار السابق فتح سليماً على هذا الجهاز
        self._assert_rolled_back(_run(["-c", self._ui_error_code(inst)], self.home))

    def _ui_error_code(self, inst):
        return ("import importlib.util,sys,types;s=importlib.util.spec_from_file_location('m',%r);"
                "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m._guard_begin()\n"
                "try:\n m.reshape(None)\nexcept TypeError as e:\n"
                " sys.unraisablehook(types.SimpleNamespace(exc_type=type(e),exc_value=e,exc_traceback=e.__traceback__,"
                "err_msg='Error calling Python override of QWidget::resizeEvent()',object=None))\n"
                "m._guard_mark_healthy(True)\nprint('CONTINUED', m._GUARD['healthy'])" % inst)

    def test_ui_error_with_unknown_prev_is_reported_not_rolled_back(self):
        """الإصدار السابق لم يُعرف سليماً على هذا الجهاز (مثل أول إصدار فيه الحارس): نحفظ التقرير ولا نرجع."""
        inst = self._install(_make_version(self.src, "99.0.0"))
        r = _run(["-c", self._ui_error_code(inst)], self.home)
        self.assertIn("CONTINUED False", r.stdout, r.stdout + r.stderr)
        st = self._state()
        self.assertNotIn("99.0.0", st["bad"])
        self.assertNotIn("pending", st)  # لا يُحسب «تشغيلاً لم يكتمل» فلا يرجع لاحقاً بسببه
        self.assertTrue(os.path.isfile(st["warn"]["report"]))
        self.assertEqual(APP._guard_file_version(inst), "99.0.0")

    def test_foreign_unraisable_is_ignored(self):
        inst = self._install(_make_version(self.src, "99.0.0"))
        code = ("import importlib.util,sys,types;s=importlib.util.spec_from_file_location('m',%r);"
                "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m._guard_begin()\n"
                "try:\n int('x')\nexcept ValueError as e:\n"
                " sys.unraisablehook(types.SimpleNamespace(exc_type=type(e),exc_value=e,exc_traceback=e.__traceback__,"
                "err_msg='Exception ignored in some library',object=None))\n"
                "print('CONTINUED')" % inst)
        r = _run(["-c", code], self.home)
        self.assertIn("CONTINUED", r.stdout, r.stdout + r.stderr)

    def test_first_start_is_not_rolled_back(self):
        inst = self._install(_make_version(self.src, "99.0.0"))
        r = self._begin_in_subprocess(inst)
        self.assertIn("CONTINUED", r.stdout, r.stdout + r.stderr)
        pend = self._state()["pending"]
        self.assertEqual((pend["version"], pend["tries"]), ("99.0.0", 1))

    def test_healthy_version_never_rolled_back(self):
        inst = self._install(_make_version(self.src, "99.0.0", broken="import"))
        self._set_state({"healthy": ["99.0.0"], "bad": {}})
        r = _run([inst], self.home)
        self.assertNotIn("PREV_RAN", r.stdout)
        self.assertIn("broken at import", r.stderr)
        self.assertEqual(APP._guard_file_version(inst), "99.0.0")

    def test_no_previous_version_keeps_running(self):
        inst = os.path.join(self.appdir, "arabizer.py")
        _write(inst, _make_version(self.src, "99.0.0"))
        self._set_state({"healthy": [], "bad": {}, "pending": {"version": "99.0.0", "tries": 3}})
        r = self._begin_in_subprocess(inst)
        self.assertIn("CONTINUED", r.stdout, r.stdout + r.stderr)
        self.assertNotIn("99.0.0", self._state()["bad"])

    def test_bad_bundle_copy_runs_good_installed_copy(self):
        """فتح المستخدم مجلداً فيه الإصدار المعطوب نفسه: يُشغَّل المثبت السليم بدله ولا يُستبدل."""
        _write(os.path.join(self.appdir, "arabizer.py"), FAKE_PREV % "1.0.0")
        self._set_state({"healthy": [], "bad": {"99.0.0": {}}})
        bundle = os.path.join(self.home, "bundle", "arabizer.py")
        os.makedirs(os.path.dirname(bundle))
        _write(bundle, _make_version(self.src, "99.0.0"))
        code = ("import importlib.util,sys;s=importlib.util.spec_from_file_location('m',%r);"
                "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m._use_newest_copy();print('NOT_REDIRECTED')" % bundle)
        r = _run(["-c", code], self.home)
        self.assertIn("PREV_RAN 1.0.0", r.stdout, r.stdout + r.stderr)
        self.assertEqual(APP._guard_file_version(os.path.join(self.appdir, "arabizer.py")), "1.0.0")

    def test_updater_skips_bad_version(self):
        code = ("import importlib.util,sys;s=importlib.util.spec_from_file_location('m',%r);"
                "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);"
                "m._http_raw=lambda *a,**k: b'99.0.0';m.cfg_get_safe=lambda k,d=None:d;"
                "print('RESULT', m.github_update_fetch(manual=True))" % H.APP)
        self._set_state({"healthy": [], "bad": {"99.0.0": {}}})
        r = _run(["-c", code], self.home)
        self.assertIn("RESULT ('latest'", r.stdout, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
