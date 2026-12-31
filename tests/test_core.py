# -*- coding: utf-8 -*-
"""فحوص أساسية بلا واجهة: البناء، التحميل، تعريب لعبتين صغيرتين، وحارس بدء التشغيل (الرجوع التلقائي).

    python3 tests/test_core.py
"""
import ast
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H  # noqa: E402

HOME = H.fresh_home()
APP = H.load_app()
_REAL_MS_CALL = APP.Translator._ms_call
H.patch_offline_translation(APP)


def fake_sleep(fn):
    """time.sleep بديلة لخيط الفحص وحده. time وحدة مشتركة: خيط خلفي من فحص سابق ينام على البديلة نفسها كان يستهلك
    خطوات الفحص فيفشل أحياناً (أوقف نشر 5.157.0، ثم test_download_progress_and_done في 5.158.0)."""
    import time
    me, real = threading.current_thread(), time.sleep
    return mock.patch.object(time, "sleep", lambda s: fn(s) if threading.current_thread() is me else real(s))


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


class CalmHelpers(unittest.TestCase):
    """«السهل الممتنع»: آخر الجمل المترجمة، نوع اللعبة بالعربية، البحث في الترجمات، وصور Steam."""

    def test_recent_lines_from_translator(self):
        import collections
        import threading
        stop = threading.Event()
        APP.tr_recent_add(stop, [("Release the anchor!", "أنزلوا المرساة!")])  # بلا قائمة: لا شيء
        self.assertFalse(hasattr(stop, "recent"))
        stop.recent = collections.deque(maxlen=8)
        APP.tr_recent_add(stop, [("Release the anchor!", "أنزلوا المرساة!"), ("OK", "حسناً"), ("Bad", "Bad"),
                                 ("The road is long.", "الطريق طويل."), ("Two\nlines here", "سطران هنا")])
        self.assertEqual(list(stop.recent), [("Release the anchor!", "أنزلوا المرساة!"), ("The road is long.", "الطريق طويل.")])

    def test_genre_ar(self):
        self.assertEqual(APP.genre_ar("تقمص أدوار، حركة"), "تقمص أدوار")
        self.assertEqual(APP.genre_ar("Visual Novel, 3dcg"), "رواية مرئية")
        self.assertEqual(APP.genre_ar("Interactive Fiction"), "قصة تفاعلية")  # ليست «action» داخل fiction
        self.assertEqual(APP.genre_ar("3dcg, male protagonist"), "")
        self.assertEqual(APP.genre_ar(None), "")

    def test_library_text_find(self):
        import tempfile
        d = tempfile.mkdtemp()
        old = APP._memory_files
        fp = os.path.join(d, "memory.json")
        with open(fp, "w", encoding="utf-8") as fh:
            json.dump({"Reach the Harbor": "الوصول إلى الميناء"}, fh, ensure_ascii=False)
        APP._memory_files = lambda root: [fp]
        try:
            self.assertEqual(APP.lib_text_find(d, "الميناء"), "الوصول إلى الميناء")
            self.assertEqual(APP.lib_text_find(d, "harbor"), "الوصول إلى الميناء")
            self.assertEqual(APP.lib_text_find(d, "لا يوجد"), "")
        finally:
            APP._memory_files = old

    def test_app_icon_is_gold_mark(self):
        self.assertEqual(APP.app_icon_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "Game Arabizer.app/Contents/Resources/AppIcon.icns"), "rb") as fh:
            self.assertEqual(fh.read(4), b"icns")
        with open(os.path.join(root, "icon.ico"), "rb") as fh:
            self.assertEqual(fh.read(4), b"\x00\x00\x01\x00")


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

    def test_thread_reporting_to_closed_window_is_benign(self):
        # فحص النشر 5.148.2 فشل على لينكس: البرنامج أُغلق سليماً (CLEAN_EXIT)، ثم خيط خلفي (_pe) أنهى عمله وأراد
        # إشعار الواجهة: «RuntimeError: Signal source has been deleted». كُتب كخطأ غير معالج فأُوقف النشر.
        e = RuntimeError("Signal source has been deleted")
        self.assertTrue(APP._qt_deleted_error(RuntimeError, e))
        import threading
        old, sent, printed = threading.excepthook, [], []
        cap0 = APP.tel_capture_exc
        try:
            threading.excepthook = lambda a: printed.append(a.exc_value)
            APP.tel_capture_exc = lambda *a, **k: sent.append(a[1])
            APP.tel_install_thread_hook()

            def boom(x):
                raise x
            for x in (e, ValueError("real bug")):
                t = threading.Thread(target=boom, args=(x,))
                t.start()
                t.join()
            self.assertEqual([str(v) for v in sent], ["real bug"])  # الخطأ الحقيقي ما زال يُبلَّغ ويُطبع
            self.assertEqual([str(v) for v in printed], ["real bug"])
        finally:
            threading.excepthook, APP.tel_capture_exc = old, cap0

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

    def _tree(self, root):
        out = {}
        for r, ds, fs in os.walk(root):
            ds[:] = [d for d in ds if not d.startswith(APP.BACKUP_DIR) and not d.startswith(".arabizer")]
            for f in fs:
                if not f.endswith(".rpyc") and f != ".arabizer_id":
                    with open(os.path.join(r, f), "rb") as fh:
                        out[os.path.relpath(os.path.join(r, f), root)] = fh.read()
        return out

    def test_play_without_arabization(self):
        """«العب بدون تعريب»: الأصل يرجع فوراً بلا فقد، والضغطة الثانية ترجع التعريب كما كان بالضبط."""
        for name in ("rpgmv_mini", "renpy_mini"):
            root, _res = self._arabize(name)
            orig = self._tree(os.path.join(H.FIXTURES, name))
            arab = self._tree(root)
            backup = self._tree(os.path.join(root, APP.BACKUP_DIR))
            self.assertNotEqual(orig, arab, name)
            self.assertTrue(APP.orig_mode_available(root))
            self.assertFalse(APP.orig_mode_on(root))
            APP.orig_mode_set(root, True)
            self.assertTrue(APP.orig_mode_on(root))
            self.assertTrue((APP.lib_get(root) or {}).get("original"))
            self.assertEqual(self._tree(root), orig, "%s: ملفات اللعبة لم ترجع لأصلها" % name)
            self.assertEqual(APP.game_status(APP.lib_get(root))[0], "بدون تعريب")
            APP.orig_mode_set(root, True)  # ضغطة مكررة لا تغيّر شيئاً
            self.assertEqual(self._tree(root), orig)
            APP.orig_mode_set(root, False)
            self.assertFalse(APP.orig_mode_on(root))
            self.assertFalse((APP.lib_get(root) or {}).get("original"))
            self.assertEqual(self._tree(root), arab, "%s: التعريب لم يرجع كما كان" % name)
            self.assertEqual(self._tree(os.path.join(root, APP.BACKUP_DIR)), backup, "%s: النسخة الاحتياطية تغيّرت" % name)
            self.assertFalse([d for d in os.listdir(root) if d.startswith(APP.ORIG_STASH)], "بقي مجلد التبديل")
            # الإزالة الكاملة وهي «بدون تعريب» تبقى تعمل: نرجع التعريب أولاً ثم نزيله
            APP.orig_mode_set(root, True)
            APP.orig_mode_set(root, False)
            APP.restore_original(root)
            self.assertEqual(self._tree(root), orig, "%s: الإزالة بعد التبديل لم ترجع الأصل" % name)


class YoutubeStreams(unittest.TestCase):
    """مقاطع يوتيوب في المعرض: رابطا الصورة والصوت من yt-dlp، تُحفظ حتى تنتهي صلاحيتها، و None عند الفشل."""
    def setUp(self):
        self._run, self._fetch = APP._yt_run, APP.ytdlp_fetch
        APP._YT_STREAMS.clear()
        APP.ytdlp_fetch = lambda force=False: "/x/yt-dlp"

    def tearDown(self):
        APP._yt_run, APP.ytdlp_fetch = self._run, self._fetch

    def test_streams_and_cache(self):
        calls = []
        exp = int(time.time()) + 6 * 3600

        def run(tool, vid, timeout, deno=None):
            calls.append(vid)
            return ["https://rr1.googlevideo.com/videoplayback?expire=%d&itag=137" % exp,
                    "https://rr1.googlevideo.com/videoplayback?expire=%d&itag=140" % exp], ""
        APP._yt_run = run
        st = APP.yt_streams("https://www.youtube.com/watch?v=abcDEF12345")
        self.assertIn("itag=137", st["video"])
        self.assertIn("itag=140", st["audio"])
        self.assertEqual(st["exp"], exp)
        APP.yt_streams("https://youtu.be/abcDEF12345")  # نفس المقطع: من الذاكرة بلا تشغيل الأداة
        self.assertEqual(calls, ["abcDEF12345"])
        self.assertIsNone(APP.yt_streams("https://example.com/video.mp4"))

    def test_failure_falls_back(self):
        APP._YT_REFRESHED.append(1)  # لا تحديث للأداة في الفحص
        APP._yt_run = lambda *a, **k: ([], "ERROR: Sign in to confirm you're not a bot")
        os.makedirs(os.path.dirname(APP.deno_path()), exist_ok=True)
        open(APP.deno_path(), "w").close()  # لا تنزيل لـ Deno في الفحص
        try:
            self.assertIsNone(APP.yt_streams("https://www.youtube.com/watch?v=zzzZZZ00000"))
        finally:
            os.remove(APP.deno_path())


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


def _text_png(path, lines, size=(1280, 720)):
    """صورة «شاشة لعبة» فيها نص: Pillow إن وُجد، وعلى الماك AppKit عبر JavaScript (بلا مكتبات)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", size, (30, 60, 40))
        d = ImageDraw.Draw(img)
        d.rectangle([40, 440, size[0] - 40, size[1] - 30], fill=(10, 10, 25))
        font = None
        for name in ("DejaVuSans.ttf", "Arial.ttf", "arial.ttf", "LiberationSans-Regular.ttf"):
            try:
                font = ImageFont.truetype(name, 30)
                break
            except OSError:
                pass
        if font is None:
            import glob
            for f in glob.glob("/usr/share/fonts/**/*.ttf", recursive=True):
                font = ImageFont.truetype(f, 30)
                break
        if font is None:
            return False
        for (x, y, t) in lines:
            d.text((x, y), t, font=font, fill=(255, 255, 255))
        img.save(path)
        return True
    except ImportError:
        pass
    if sys.platform != "darwin":
        return False
    js = ("ObjC.import('AppKit');function run(a){var W=%d,H=%d;"
          "var img=$.NSImage.alloc.initWithSize($.NSMakeSize(W,H));img.lockFocus;"
          "$.NSColor.colorWithCalibratedRedGreenBlueAlpha(0.04,0.04,0.1,1).set;$.NSRectFill($.NSMakeRect(0,0,W,H));"
          "var at=$({NSFont:$.NSFont.systemFontOfSize(30),NSColor:$.NSColor.whiteColor});"
          "var L=JSON.parse(a[1]);for(var i=0;i<L.length;i++){$(L[i][2]).drawAtPointWithAttributes("
          "$.NSMakePoint(L[i][0],H-L[i][1]-36),at);}"
          "img.unlockFocus;var rep=$.NSBitmapImageRep.imageRepWithData(img.TIFFRepresentation);"
          "rep.representationUsingTypeProperties(4,$({})).writeToFileAtomically(a[0],true);return 'ok';}") % size
    jf = path + ".js"
    _write(jf, js)
    r = subprocess.run(["osascript", "-l", "JavaScript", jf, path, json.dumps(lines)], capture_output=True)
    return r.returncode == 0 and os.path.isfile(path)


class ScreenTranslate(unittest.TestCase):
    """ترجمة الشاشة: تجميع الأسطر، التصفية، الذاكرة، اختيار النافذة، والقراءة الحقيقية (Tesseract / Vision)."""

    def L(self, t, x, y, w, h=28):
        return {"text": t, "x": x, "y": y, "w": w, "h": h}

    def test_merge_dialogue_and_menu(self):
        paras = APP.merge_lines([
            self.L("Welcome to the village, traveler. The elder has", 90, 510, 690),
            self.L("been waiting for you since the morning.", 90, 550, 560),
            self.L("New Game", 1000, 40, 130, 22), self.L("Options", 1000, 80, 100, 22),
            self.L("Load", 1000, 120, 60, 22),
        ])
        texts = sorted(p["text"] for p in paras)
        self.assertIn("Welcome to the village, traveler. The elder has been waiting for you since the morning.", texts)
        for t in ("New Game", "Options", "Load"):
            self.assertIn(t, texts)  # عناصر القائمة تبقى منفصلة
        self.assertEqual(len(paras), 4)

    def test_worth(self):
        for t in ("Start", "New Game", "Where are you going?", "冒険を始める"):
            self.assertTrue(APP.ocr_worth(t), t)
        for t in ("HP 23/40", "12:30", "|", "مرحبا بك", "Ttrrnn", "Save_2024-05-01-133616", "", "tA/•A/Fo"):
            self.assertFalse(APP.ocr_worth(t), t)

    def test_tsv(self):
        head = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
        rows = [head,
                "5\t1\t1\t1\t1\t1\t100\t200\t80\t30\t96\tHello",
                "5\t1\t1\t1\t1\t2\t190\t202\t90\t28\t91\tthere!",
                "5\t1\t2\t1\t1\t1\t500\t40\t60\t20\t12\t~~",
                "4\t1\t1\t1\t1\t0\t100\t200\t180\t30\t-1\t"]
        out = APP.parse_tesseract_tsv("\n".join(rows))
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["text"], "Hello there!")
        self.assertEqual((out[0]["x"], out[0]["y"], out[0]["w"]), (100, 200, 180))

    def test_memory_fuzzy_and_saved(self):
        path = os.path.join(HOME, "screen-mem-test.json")
        m = APP.ScreenMemory("x", path=path)
        m.put("The elder has been waiting for you.", "الشيخ ينتظرك.")
        self.assertEqual(m.get("the elder has been waiting for you"), "الشيخ ينتظرك.")
        self.assertEqual(m.get("The eIder has been waitinq for you."), "الشيخ ينتظرك.")  # خطأ قراءة بسيط
        self.assertIsNone(m.get("Options"))
        m.save()
        m2 = APP.ScreenMemory("x", path=path)
        self.assertEqual(m2.get("The elder has been waiting for you."), "الشيخ ينتظرك.")
        self.assertGreaterEqual(len(m2), 2)  # القراءة المختلفة حُفظت أيضاً

    def test_memory_never_answers_for_another_sentence(self):
        """قياس 2026-12-30: جملة تشبه المحفوظة بنسبة 90% كانت تأخذ ترجمتها وتُحفظ لها: رقم آخر، أو نفي، أو اتجاه، أو جملة
        ناقصة من حوار يُكتب حرفاً حرفاً."""
        for saved, shown in (
                ("Collect 3 potions for the old witch.", "Collect 8 potions for the old witch."),
                ("Collect 10 potions for the old witch.", "Collect 16 potions for the old witch."),
                ("I will help you defeat the king tonight.", "I will not help you defeat the king tonight."),
                ("Take the left path after the old bridge.", "Take the right path after the old bridge."),
                ("If you fail this time, we are all doomed.", "If you fall this time, we are all doomed."),
                ("The elder has been waiting for you since the morni", "The elder has been waiting for you since the morning."),
                ("You could have saved him last night.", "You would have saved him last night.")):
            m = APP.ScreenMemory("x", path=os.path.join(tempfile.mkdtemp(), "m.json"))
            m.put(saved, "ترجمة المحفوظة")
            self.assertIsNone(m.get(shown), shown)
            self.assertIsNone(m.get(shown.upper() if "I " not in shown else shown), shown)
            self.assertEqual(m.get(saved), "ترجمة المحفوظة")

    def test_memory_heals_what_the_old_match_saved(self):
        """ما حفظته المطابقة القديمة خطأً يُطلب من جديد، ولا يُحذف شيء من الملف حتى تصل ترجمته الصحيحة."""
        path = os.path.join(tempfile.mkdtemp(), "m.json")
        old = {"collect 3 potions for the witch": "اجمع 3 جرعات", "collect 8 potions for the witch": "اجمع 3 جرعات",
               "the elder has been waiting": "الشيخ ينتظر", "the eider has been waiting": "الشيخ ينتظر",
               "new game": "لعبة جديدة", "start a new game": "لعبة جديدة"}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(old, f, ensure_ascii=False)
        m = APP.ScreenMemory("x", path=path)
        self.assertEqual(len(m), len(old))
        self.assertEqual(m.get("Collect 3 potions for the witch"), "اجمع 3 جرعات")
        self.assertIsNone(m.get("Collect 8 potions for the witch"))
        for k in ("the elder has been waiting", "the eider has been waiting", "new game", "start a new game"):
            self.assertEqual(m.get(k), old[k])
        m.put("Something else to save here", "شيء آخر")
        m.save()  # لم تصل ترجمتها بعد: الملف يحفظها كما هي، وتبقى مطلوبة في الجلسة القادمة
        with open(path, encoding="utf-8") as f:
            self.assertEqual({k: v for k, v in json.load(f).items() if k in old}, old)
        m = APP.ScreenMemory("x", path=path)
        self.assertIsNone(m.get("Collect 8 potions for the witch"))
        m.put("Collect 8 potions for the witch", "اجمع 3 جرعات")  # الخدمة أعادت النص نفسه: لا نسأل عنه كل جلسة
        m.save()
        m = APP.ScreenMemory("x", path=path)
        self.assertEqual(m.get("Collect 8 potions for the witch"), "اجمع 3 جرعات")
        self.assertEqual(len(m), len(old) + 1)

    def test_guess_window_and_hotkey(self):
        wins = [{"id": 1, "pid": 5, "owner": "Finder", "title": "", "w": 1400, "h": 900},
                {"id": 2, "pid": 9, "owner": "wine64-preloader", "title": "Eternal Quest v1.2", "w": 1280, "h": 720},
                {"id": 3, "pid": 11, "owner": "Steam", "title": "Steam", "w": 1600, "h": 1000}]
        self.assertEqual(APP.guess_game_window(wins, ["Eternal Quest"], set())["id"], 2)
        self.assertEqual(APP.guess_game_window(wins, ["Other"], {11})["id"], 3)
        self.assertEqual(APP.parse_hotkey("Ctrl+Alt+A"), ({"ctrl", "alt"}, "A"))
        self.assertEqual(APP.parse_hotkey("F9"), (set(), "F9"))
        self.assertEqual(APP.tess_lang("ja"), "jpn")
        self.assertEqual(APP.vision_langs("auto"), ["en-US"])

    def test_real_ocr(self):
        be, why = APP.screen_backend()
        if not be:
            self.skipTest("لا يوجد محرك قراءة هنا: %s" % why)
        png = os.path.join(HOME, "screen-ocr.png")
        if not _text_png(png, [[70, 470, "Welcome to the village, traveler. The elder has"],
                               [70, 512, "been waiting for you since the morning."],
                               [960, 40, "New Game"], [960, 90, "Options"]]):
            self.skipTest("تعذر إنشاء صورة الفحص")
        paras = APP.ocr_image(png, be, "en")
        print("\n    %s ← %s" % (be, [p["text"] for p in paras]))
        texts = " | ".join(p["text"] for p in paras).lower()
        self.assertIn("village", texts)
        self.assertIn("options", texts)
        dlg = [p for p in paras if "village" in p["text"].lower()][0]
        self.assertIn("morning", dlg["text"].lower())  # السطران فقرة واحدة
        self.assertGreater(dlg["y"], 400)

    @unittest.skipUnless(sys.platform == "darwin", "Mac فقط")
    def test_mac_fullscreen_overlay_panel(self):
        """لوحة Cocoa حقيقية: بعد الضبط تكون بلا تنشيط، في كل المساحات وفوق ملء الشاشة، والبرنامج مساعد مؤقتاً."""
        import ctypes as C
        o = APP._ObjC.get()
        app = C.c_void_p(o.send(o.cls("NSApplication"), "sharedApplication", C.c_void_p))
        self.assertTrue(app.value, "NSApplication")
        raw = o.send(o.cls("NSPanel"), "new", C.c_void_p)
        self.assertTrue(raw, "تعذر إنشاء NSPanel")
        panel = C.c_void_p(raw)
        view = o.send(panel, "contentView", C.c_void_p)
        self.assertTrue(view, "NSPanel بلا contentView")
        self.assertTrue(APP.mac_overlay_window(view))
        beh = o.send(panel, "collectionBehavior", C.c_ulong)
        for bit in (1, 256, 1 << 18):  # كل المساحات + ملء الشاشة + كل التطبيقات
            self.assertTrue(beh & bit, "collectionBehavior=%x" % beh)
        self.assertEqual(o.send(panel, "level", C.c_long), 1000)
        self.assertTrue(o.send(panel, "styleMask", C.c_ulong) & 128, "اللوحة ما زالت تنشّط البرنامج")
        self.assertTrue(APP.mac_accessory_mode(True))
        self.assertEqual(o.send(app, "activationPolicy", C.c_long), 1)
        self.assertTrue(APP.mac_accessory_mode(False))
        self.assertEqual(o.send(app, "activationPolicy", C.c_long), 0)
        o.send(panel, "close", None)

    @unittest.skipUnless(sys.platform == "darwin", "Mac فقط")
    def test_mac_window_list(self):
        wins = APP._mac_windows()  # JavaScript for Automation + CoreGraphics بلا مكتبات
        self.assertIsInstance(wins, list)
        # الأداة الدائمة نفسها (لا الطريقة الاحتياطية): طلبان متتاليان على العملية ذاتها
        r1 = APP._MacHelper.call({"cmd": "windows"})
        pid = APP._MacHelper._inst.p.pid
        r2 = APP._MacHelper.call({"cmd": "windows"})
        self.assertIsInstance(r1.get("windows"), list, r1)
        self.assertIsInstance(r2.get("windows"), list, r2)
        self.assertEqual(APP._MacHelper._inst.p.pid, pid, "الأداة أُعيد تشغيلها بين طلبين")
        png = os.path.join(HOME, "screen-ocr-helper.png")
        if _text_png(png, [[70, 470, "The elder has been waiting for you."]]):
            import time as _t
            t0 = _t.time()
            r = APP._MacHelper.call({"cmd": "ocr", "path": png, "langs": "en-US", "level": "accurate"})
            print("\n    Vision عبر الأداة الدائمة: %.2fث ← %s" % (_t.time() - t0, [l["t"] for l in r.get("lines", [])]))
            self.assertIn("elder", " ".join(l["t"] for l in r.get("lines", [])).lower(), r)


class UnrealOodle(unittest.TestCase):
    """أرشيف Unreal مضغوط بـ Oodle (مثل GTA الثلاثية): الكتل تُفك بأداة اللعبة نفسها وبأحجامها الصحيحة."""

    def _pak(self, path, name, data, bsz):
        import hashlib
        import struct
        import zlib
        blocks_raw = [data[i:i + bsz] for i in range(0, len(data), bsz)]
        comp = [zlib.compress(b) for b in blocks_raw]
        hdr_len = 8 + 8 + 8 + 4 + 20 + 4 + 16 * len(comp) + 1 + 4
        off = 0
        start = off + hdr_len
        blocks, pos = [], start
        for c in comp:
            blocks.append((pos, pos + len(c)))
            pos += len(c)

        def entry():
            e = struct.pack("<qqqI", off, sum(len(c) for c in comp), len(data), 1) + hashlib.sha1(data).digest()
            e += struct.pack("<I", len(blocks)) + b"".join(struct.pack("<qq", a, b) for a, b in blocks)
            return e + b"\x00" + struct.pack("<I", bsz)
        body = entry() + b"".join(comp)
        idx = APP._ue_wstring("../../../") + struct.pack("<i", 1) + APP._ue_wstring(name) + entry()
        foot = b"\x00" * 16 + b"\x00" + struct.pack("<Iiqq", APP.PAK_MAGIC, 8, len(body), len(idx)) + \
            hashlib.sha1(idx).digest() + b"Oodle".ljust(32, b"\x00") + b"\x00" * 32 * 4
        with open(path, "wb") as f:
            f.write(body + idx + foot)

    def test_oodle_blocks(self):
        import zlib
        d = os.path.join(HOME, "oodle-game", "Gameface", "Content", "Paks")
        os.makedirs(d, exist_ok=True)
        pak = os.path.join(d, "pakchunk0-WindowsNoEditor.pak")
        data = ("Mission passed! Respect + " * 40).encode()
        self._pak(pak, "Gameface/Content/Localization/Game/en/Game.locres", data, 64)
        info = APP.pak_open(pak)
        e = info["files"]["Gameface/Content/Localization/Game/en/Game.locres"]
        self.assertEqual(info["comp"][e["cm"]], "Oodle")
        sizes = []

        def fake(chunk, n):  # بدل مكتبة اللعبة: يتأكد من الحجم المطلوب لكل كتلة
            sizes.append(n)
            out = zlib.decompress(chunk)
            self.assertEqual(len(out), n)
            return out
        orig = APP.oodle_decompressor
        APP.oodle_decompressor = lambda path: fake
        try:
            self.assertEqual(APP.pak_read(pak, info, e), data)
        finally:
            APP.oodle_decompressor = orig
        self.assertEqual(sizes[:-1], [64] * (len(sizes) - 1))
        self.assertEqual(sum(sizes), len(data))
        # أداة اللعبة تُكتشف صعوداً من مجلد الأرشيف
        od = os.path.join(HOME, "oodle-game", "Engine", "Binaries", "ThirdParty", "Oodle", "Win64")
        os.makedirs(od, exist_ok=True)
        _write(os.path.join(od, "oo2core_8_win64.dll"), "x")
        self.assertTrue(APP.oodle_dll(pak).endswith("oo2core_8_win64.dll"))
        if os.name != "nt":
            with self.assertRaises(ValueError) as cm:
                APP.oodle_decompressor(pak)
            self.assertIn("Windows", str(cm.exception))

    def test_oodle_single_block_size(self):
        """ملف من كتلة واحدة حجمه ليس من مضاعفات 2048 (الفهرس المضغوط يقرّب حجم الكتلة): تُفك بالحجم كاملاً."""
        import zlib
        data = b"P" * 45120
        e = {"off": 0, "size": 0, "usize": len(data), "cm": 1, "enc": False, "bsz": 45056, "blocks": []}
        d = os.path.join(HOME, "oodle-single")
        os.makedirs(d, exist_ok=True)
        pak = os.path.join(d, "x.pak")
        comp = zlib.compress(data)
        hdr = 8 + 8 + 8 + 4 + 20 + 4 + 16 + 1 + 4
        with open(pak, "wb") as f:
            f.write(b"\0" * hdr + comp)
        e["blocks"] = [(hdr, hdr + len(comp))]
        info = {"ver": 11, "comp": ["None", "Oodle"]}
        asked = []
        orig = APP.oodle_decompressor
        APP.oodle_decompressor = lambda path: (lambda c, n: (asked.append(n), zlib.decompress(c))[1])
        try:
            self.assertEqual(APP.pak_read(pak, info, e), data)
        finally:
            APP.oodle_decompressor = orig
        self.assertEqual(asked, [45120])

    def test_report_includes_plugin_logs(self):
        import zipfile
        g = os.path.join(HOME, "ue4ss-report-game")
        b = os.path.join(g, "Game", "Binaries", "Win64")
        os.makedirs(os.path.join(b, "Mods", "ArabizerLive", "Scripts"), exist_ok=True)
        _write(os.path.join(b, "UE4SS.log"), "[Lua] ArabizerLive: error near line 3")
        _write(os.path.join(b, "Mods", "mods.txt"), "ArabizerLive : 1")
        _write(os.path.join(b, "Mods", "ArabizerLive", "missing.txt"), "Hello\n")
        out = APP.make_report({"name": "UE4SS Game", "path": g, "engine": "unreal"})
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
            self.assertIn("game/plugin_logs/Game__Binaries__Win64__UE4SS.log", names)
            self.assertIn(b"error near line 3", z.read("game/plugin_logs/Game__Binaries__Win64__UE4SS.log"))
            self.assertIn("game/plugin_logs/Game__Binaries__Win64__Mods__ArabizerLive__missing.txt", names)
            self.assertIn("game/plugin_logs/Game__Binaries__Win64__Mods__mods.txt", names)

    def test_report_includes_pak_text(self):
        """التقرير يحمل فهرس الأرشيف وملفات النصوص/الخطوط منه (لبناء دعم صيغ مثل GXT)."""
        import zipfile
        g = os.path.join(HOME, "ue-report-game")
        d = os.path.join(g, "Gameface", "Content", "Paks")
        os.makedirs(d, exist_ok=True)
        APP.pak_write(os.path.join(d, "pakchunk0-WindowsNoEditor.pak"), "../../../", {
            "Gameface/Content/Text/american.gxt": b"GXT-SAMPLE",
            "Gameface/Content/Fonts/Main.ufont": b"FONT",
            "Gameface/Content/Meshes/car.uasset": b"x" * 100})
        out = APP.make_report({"name": "UE Report Game", "path": g, "engine": "unreal"})
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
            self.assertIn("game/pak/pakchunk0-WindowsNoEditor.pak.txt", names)
            self.assertEqual(z.read("game/pak_files/Gameface/Content/Text/american.gxt"), b"GXT-SAMPLE")
            self.assertIn("game/pak_files/Gameface/Content/Fonts/Main.ufont", names)
            self.assertNotIn("game/pak_files/Gameface/Content/Meshes/car.uasset", names)
            self.assertIn("car.uasset", z.read("game/pak/pakchunk0-WindowsNoEditor.pak.txt").decode())


class ProtonOverride(unittest.TestCase):
    """ستيم دك: إضافة UE4SS/BepInEx تُحمَّل عبر إعداد داخل مجلد Proton للعبة (بلا خيارات إطلاق يدوية)."""

    def test_ue4ss_safe_profile(self):
        game = os.path.join(HOME, "ue4ss-safe")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        mods = os.path.join(b, "Mods")
        os.makedirs(os.path.join(mods, "ArabizerLive", "Scripts"), exist_ok=True)
        os.makedirs(os.path.join(mods, "ConsoleEnablerMod"), exist_ok=True)
        _write(os.path.join(b, "DQ-Win64-Shipping.exe"), "x")
        _write(os.path.join(b, "UE4SS.dll"), "x")
        _write(os.path.join(mods, "ConsoleEnablerMod", "enabled.txt"), "")
        _write(os.path.join(b, "UE4SS-settings.ini"), "[General]\nbUseUObjectArrayCache = true\n"
               "[Hooks]\nHookProcessInternal = 1\nHookBeginPlay  = 1\nHookInitGameState = 1\n")
        _write(os.path.join(mods, "mods.txt"), "\ufeffCheatManagerEnablerMod : 1\nConsoleEnablerMod : 1\n"
               "BPModLoaderMod : 1\nArabizerLive : 1\n; Built-in keybinds, do not move up!\nKeybinds : 1\n")
        self.assertTrue(APP.ue_live_profile_existing(game))
        with open(os.path.join(mods, "mods.txt"), encoding="utf-8-sig") as f:
            t = f.read()
        self.assertIn("ArabizerLive : 1", t)
        with open(os.path.join(b, "UE4SS-settings.ini"), encoding="utf-8") as f:
            ini = f.read()
        # DRAGON QUEST III على جهاز المستخدم: سبعة توقفات في خطاف LoadMap (يقرأ عنواناً فارغاً)، وهو يُركَّب دائماً،
        # ومفتاح إطفائه غير مكتوب في ملف إعدادات UE4SS 3.0.1 فيُضاف تحت [Hooks]
        self.assertRegex(ini, r"(?m)^\[Hooks\]\n(?:.*\n)*?HookLoadMap = 0$")
        self.assertEqual(ini.count("HookLoadMap"), 1)
        self.assertFalse(APP.ue_live_profile_existing(game))  # مرة واحدة
        for m in ("CheatManagerEnablerMod", "ConsoleEnablerMod", "BPModLoaderMod", "Keybinds"):
            self.assertIn("%s : 0" % m, t)
        with open(os.path.join(b, "UE4SS-settings.ini"), encoding="utf-8") as f:
            ini = f.read()
        self.assertIn("bUseUObjectArrayCache = false", ini)
        self.assertIn("HookBeginPlay  = 0", ini)
        self.assertIn("HookProcessInternal = 1", ini)  # تحتاجه خطافات SetText
        self.assertFalse(os.path.isfile(os.path.join(mods, "ConsoleEnablerMod", "enabled.txt")))
        self.assertFalse(APP.ue_live_profile_existing(game))  # مرة ثانية: لا تغيير

    def test_ue4ss_crash_guard(self):
        """اللعبة توقفت بعد تثبيت إضافة الترجمة: تُوقف الإضافة لها (فتعمل اللعبة) ولا تُثبَّت ثانية."""
        import time as _t
        game = os.path.join(HOME, "ue4ss-crash")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        os.makedirs(os.path.join(b, "Mods", "ArabizerLive", "Scripts"), exist_ok=True)
        _write(os.path.join(b, "DQ-Win64-Shipping.exe"), "x")
        _write(os.path.join(b, "UE4SS.dll"), "x")
        _write(os.path.join(b, "dwmapi.dll"), "x")
        _write(os.path.join(b, "Mods", "ArabizerLive", "Scripts", "main.lua"), "--")
        self.assertFalse(APP.ue_live_crash_guard(game))  # لا توقف: لا تغيير
        cd = os.path.join(game, "Game", "Saved", "Crashes", "UECC-Windows-ABC")
        os.makedirs(cd, exist_ok=True)
        os.utime(cd, (_t.time() + 10, _t.time() + 10))
        self.assertTrue(APP.ue_live_crash_guard(game))
        self.assertFalse(os.path.isfile(os.path.join(b, "dwmapi.dll")))
        self.assertTrue(os.path.isfile(os.path.join(b, "dwmapi.dll.arabizer-off")))
        self.assertFalse(APP.ue_live_crash_guard(game))  # مرة واحدة فقط

    @staticmethod
    def _fake_ue_exe(slot, version="4.27", tables=60):
        """ملف ويندوز 64-بت صغير: ‎.text‎ فيه بداية ProcessEvent، و‎.rdata‎ فيه جداول دوال متلاصقة تحملها في الخانة slot."""
        import struct
        base, tva, rva = 0x140000000, 0x1000, 0x3000
        fn = (b"\x40\x55\x56\x57\x41\x54\x41\x55\x41\x56\x41\x57\x48\x81\xEC\xF0\x00\x00\x00\x48\x8D\x6C\x24\x20"
              b"\x8B\x41\x0C\x45\x33\xF6\x3B\x05\x00\x00\x00\x00")
        text = (b"\xCC" * 0x200 + fn).ljust(0x1000, b"\xCC")
        pe_fn, other = base + tva + 0x200, base + tva + 0x40
        one = struct.pack("<Q", 0x1111) + struct.pack("<Q", other) * slot + struct.pack("<Q", pe_fn) + struct.pack("<Q", other) * 9
        rdata = one * tables + ("++UE4+Release-%s" % version).encode("utf-16-le") + b"\0\0"
        rdata = rdata.ljust((len(rdata) + 0x1FF) // 0x200 * 0x200, b"\0")
        hdr = bytearray(0x400)
        hdr[0:2] = b"MZ"
        struct.pack_into("<I", hdr, 0x3C, 0x80)
        hdr[0x80:0x84] = b"PE\0\0"
        struct.pack_into("<HH", hdr, 0x84, 0x8664, 2)
        struct.pack_into("<H", hdr, 0x80 + 20, 240)
        struct.pack_into("<H", hdr, 0x80 + 24, 0x20B)
        struct.pack_into("<Q", hdr, 0x80 + 24 + 24, base)
        p = 0x80 + 24 + 240
        for name, va, data, off in ((b".text", tva, text, 0x400), (b".rdata", rva, rdata, 0x400 + len(text))):
            hdr[p:p + 8] = name.ljust(8, b"\0")
            struct.pack_into("<IIII", hdr, p + 8, len(data), va, len(data), off)
            p += 40
        return bytes(hdr) + text + rdata

    def test_engine_with_an_extra_virtual_function_gets_a_vtable_layout(self):
        """DRAGON QUEST III HD-2D (Square Enix، 4.27) على جهاز المستخدم: ProcessEvent في الخانة 69 لا 68، فلم تُنفَّذ
        أوامر الإضافة في خيط اللعبة ولم يُلتقط نص. بعد VTableLayout.ini (دالة مجهولة في UObjectBase) عملت الترجمة."""
        data = self._fake_ue_exe(69)
        self.assertEqual(APP.ue_engine_version(data), "4.27")
        self.assertEqual(APP.ue_process_event_slot(data), 69)
        self.assertEqual(APP.ue_process_event_slot(self._fake_ue_exe(68)), 68)
        self.assertIsNone(APP.ue_process_event_slot(self._fake_ue_exe(69, tables=3)))  # قليلة: ليست ProcessEvent بيقين
        self.assertIsNone(APP.ue_process_event_slot(b"not a program"))
        game = os.path.join(HOME, "ue-vtable")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        os.makedirs(b, exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        with open(os.path.join(b, "Game.exe"), "wb") as f:
            f.write(data)
        self.assertEqual(APP.ue4ss_vtable_fix(game, b, b, log=lambda m: None), 1)
        ini = open(os.path.join(b, "VTableLayout.ini"), encoding="utf-8").read()
        self.assertNotIn(";", ini)  # بلا تعليقات: هكذا جُرّب، وUE4SS حسّاس لها
        secs, cur = {}, None
        for ln in ini.split("\n"):  # كما يحسب UE4SS: (ترتيبها في قسمها + أحجام الأصناف الأم بلا دالة الهدم) × 8
            if ln.startswith("["):
                cur = secs.setdefault(ln.strip("[]"), [])
            elif ln.strip():
                cur.append(ln.strip())
        off = (secs["UObject"].index("ProcessEvent") + len(secs["UObjectBase"]) - 1 + len(secs["UObjectBaseUtility"]) - 1) * 8
        self.assertEqual(off, 69 * 8)
        self.assertEqual(APP.ue4ss_vtable_fix(game, b, b, log=lambda m: None), 1)  # ملفنا: يبقى
        with open(os.path.join(game, APP.BACKUP_DIR, "installed.json"), encoding="utf-8") as f:
            self.assertIn("VTableLayout.ini", f.read())
        os.remove(os.path.join(game, APP.BACKUP_DIR, "installed.json"))  # ملف مطابق لم نسجّله (وُضع يدوياً): يُسجَّل
        self.assertEqual(APP.ue4ss_vtable_fix(game, b, b, log=lambda m: None), 1)
        with open(os.path.join(game, APP.BACKUP_DIR, "installed.json"), encoding="utf-8") as f:
            self.assertIn("VTableLayout.ini", f.read())
        _write(os.path.join(b, "VTableLayout.ini"), "[UObject]\nMine\n")  # ملف اللاعب: لا يُستبدل
        self.assertEqual(APP.ue4ss_vtable_fix(game, b, b, log=lambda m: None), 0)
        self.assertIn("Mine", open(os.path.join(b, "VTableLayout.ini"), encoding="utf-8").read())
        os.remove(os.path.join(b, "VTableLayout.ini"))
        with open(os.path.join(b, "Game.exe"), "wb") as f:
            f.write(self._fake_ue_exe(68))  # محرك غير معدّل: لا ملف
        self.assertEqual(APP.ue4ss_vtable_fix(game, b, b, log=lambda m: None), 0)
        self.assertFalse(os.path.exists(os.path.join(b, "VTableLayout.ini")))

    @classmethod
    def _fake_listener_exe(cls, crit):
        """ملف لعبة فيه كود يقفل قائمة «حذف الكائنات» عند الإزاحة crit من GUObjectArray (الأصل 0x88) ثم يقرأ القائمة قبلها."""
        data = bytearray(cls._fake_ue_exe(68))
        text = 0x400
        g = 0x1200 + 36 - 0x24  # عدد الكائنات (+0x24) هو ما تقارن به ProcessEvent في الملف المصنوع

        def lea(at, off):
            data[text + at:text + at + 7] = b"\x48\x8D\x0D" + struct.pack("<i", g + off - (0x1000 + at + 7))
        for at in (0x400, 0x440):
            lea(at, crit)
            data[text + at + 7:text + at + 13] = b"\xFF\x15\0\0\0\0"
        lea(0x480, crit - 0x10)
        lea(0x4C0, 0x30)  # قفل قائمة الكائنات نفسها: ليس المقصود
        data[text + 0x4C7:text + 0x4CD] = b"\xFF\x15\0\0\0\0"
        return bytes(data)

    def test_engine_with_an_extra_field_in_the_object_array_gets_a_patched_ue4ss(self):
        """DRAGON QUEST VII Reimagined على جهاز المستخدم: UE4SS تنهار عند بدء اللعبة (UE4SS+0x565323، عنوان فارغ) قبل إضافتنا.
        في محرك اللعبة حقل زائد (8 بايت) قبل قائمتي مراقبة الكائنات، وUE4SS تقرؤهما من مكانهما الأصلي."""
        self.assertEqual(APP.ue_listener_shift(self._fake_listener_exe(0x88)), 0)
        self.assertEqual(APP.ue_listener_shift(self._fake_listener_exe(0x90)), 8)
        self.assertEqual(APP.ue_listener_shift(self._fake_ue_exe(68)), 0)  # لا دليل: لا تعديل
        self.assertEqual(APP.ue_listener_shift(b"not a program"), 0)
        game = os.path.join(HOME, "ue-listeners")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        os.makedirs(b, exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        exe, dll = os.path.join(b, "Game.exe"), os.path.join(b, "UE4SS.dll")

        def put(path, data):
            with open(path, "wb") as f:
                f.write(data)

        def get():
            with open(dll, "rb") as f:
                return f.read()

        def fix():
            return APP.ue4ss_listener_fix(game, b, b, log=lambda m: None)
        stock = bytearray(0x570000)
        for off, code in APP.ue4ss_listener_code(0):
            stock[off:off + len(code)] = code
        stock = bytes(stock)
        put(dll, stock)
        put(exe, self._fake_listener_exe(0x88))
        self.assertTrue(fix())
        self.assertEqual(get(), stock)  # محرك غير معدّل: لا تُمس
        put(exe, self._fake_listener_exe(0x90))
        self.assertTrue(fix())
        patched = get()
        self.assertNotEqual(patched, stock)
        self.assertEqual(len(patched), len(stock))
        self.assertTrue(fix())
        self.assertEqual(get(), patched)  # مرة ثانية: لا تغيير
        put(exe, self._fake_listener_exe(0x88))  # تحديث للعبة أزال الحقل: تعود الأصلية
        self.assertTrue(fix())
        self.assertEqual(get(), stock)
        put(exe, self._fake_listener_exe(0x90))
        put(dll, b"another version" * 9)
        self.assertFalse(fix())  # نسخة لا نعرفها: لا تُعدَّل، وستنهار مع هذه اللعبة
        self.assertEqual(get(), b"another version" * 9)

    def test_ue4ss_checks_that_an_object_still_exists_before_reading_it(self):
        """DRAGON QUEST VII على جهاز المستخدم («Fatal error!» عند UE4SS+0x4baaaf): IsValid في UE4SS 3.0.1 تقرأ ذاكرة الكائن ثم
        تسأل قائمة الكائنات الحية عنه، فكائن حُذف وعادت ذاكرته للنظام يُسقط اللعبة. السؤال يسبق القراءة الآن، في كل لعبة."""
        game = os.path.join(HOME, "ue-isvalid")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        os.makedirs(b, exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        dll = os.path.join(b, "UE4SS.dll")
        stock = bytearray(0x570000)
        for off, code in APP.ue4ss_listener_code(0) + APP.ue4ss_isvalid_code(False):
            stock[off:off + len(code)] = code
        for crit in (0x88, 0x90):  # محرك أصلي، ومحرك فيه الحقل الزائد
            with open(os.path.join(b, "Game.exe"), "wb") as f:
                f.write(self._fake_listener_exe(crit))
            with open(dll, "wb") as f:
                f.write(stock)
            for _ in range(2):
                self.assertTrue(APP.ue4ss_listener_fix(game, b, b, log=lambda m: None))
                with open(dll, "rb") as f:
                    now = f.read()
                self.assertEqual(len(now), len(stock))
                for off, code in APP.ue4ss_isvalid_code(True):
                    self.assertEqual(now[off:off + len(code)], code)
                for off, code in APP.ue4ss_listener_code(crit - 0x88):
                    self.assertEqual(now[off:off + len(code)], code)
        # النداء الأول في الكود الجديد هو سؤال قائمة الكائنات الحية (0x3A0C60)، لا قراءة الكائن (0x4BAA20)
        import struct
        for off, code in APP.ue4ss_isvalid_code(True):
            self.assertEqual(code[0], 0xE8)
            self.assertEqual(off + 0xC00 + 5 + struct.unpack_from("<i", code, 1)[0], 0x3A0C60)

    def test_ue4ss_own_crash_dump_stops_the_mod(self):
        """DRAGON QUEST VII: UE4SS انهارت وكتبت crash_….dmp بجانبها فقط، فلم ينتبه الحارس وبقي اللاعب يظن أن الترجمة تعمل."""
        game = os.path.join(HOME, "ue4ss-dmp")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        os.makedirs(os.path.join(b, "Mods", "ArabizerLive", "Scripts"), exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        for n in ("G.exe", "UE4SS.dll", "dwmapi.dll", "UE4SS.log", os.path.join("Mods", "ArabizerLive", "Scripts", "main.lua")):
            _write(os.path.join(b, n), "x")
        now, dmp = time.time(), os.path.join(b, "crash_2026_12_29.dmp")
        _write(dmp, "x")
        os.utime(dmp, (now - 500, now - 500))
        self.assertFalse(APP.ue_live_crash_guard(game))  # من قبل التثبيت
        os.utime(dmp, (now + 600, now + 600))
        self.assertFalse(APP.ue_live_crash_guard(game))  # عملت عشر دقائق ثم توقفت: ليست سبب توقف البدء
        os.utime(dmp, (now + 10, now + 10))
        self.assertTrue(APP.ue_live_crash_guard(game))

    def test_rearabizing_with_a_new_profile_really_brings_the_mod_back(self):
        """DRAGON QUEST VII على جهاز المستخدم: بعد إصلاح انهيار UE4SS أوقف الحارس الإضافة في أول «إعادة تعريب» بملف الانهيار
        القديم، ثم قالت الثانية «تم تجهيز اللعبة» وبقي dwmapi.dll موقوفاً، فلا تُحمَّل الإضافة."""
        real = APP.ue_game_font_prefetch
        self.addCleanup(setattr, APP, "ue_game_font_prefetch", real)
        APP.ue_game_font_prefetch = lambda root, log=None: None
        nolog = lambda m: None  # noqa: E731
        for case in ("dump", "stopped", "lost", "manual", "again"):
            with self.subTest(case):
                game = os.path.join(HOME, "ue4ss-back-" + case)
                b = os.path.join(game, "Game", "Binaries", "Win64")
                os.makedirs(os.path.join(b, "Mods", "ArabizerLive", "Scripts"), exist_ok=True)
                self.addCleanup(shutil.rmtree, game, True)
                for n in ("G.exe", "UE4SS.dll", "UE4SS.log", os.path.join("Mods", "ArabizerLive", "Scripts", "main.lua")):
                    _write(os.path.join(b, n), "x")
                proxy, now = os.path.join(b, "dwmapi.dll"), time.time()
                _write(proxy if case == "dump" else proxy + ".arabizer-off", "x")
                dmp = os.path.join(b, "crash_2026_12_29.dmp")
                _write(dmp, "x")
                os.utime(dmp, (now + 1, now + 1))
                APP.lib_add_discovered({"name": case, "path": game, "engine": "unreal", "label": "Unreal Engine"})
                APP.lib_set(game, ue4ss_profile=APP.UE4SS_PROFILE_VER if case == "again" else "old")
                if case in ("stopped", "manual", "again"):
                    APP.lib_set(game, ue4ss_crash=now + 5)
                if case == "manual":
                    APP.lib_set(game, ue4ss_off="manual")
                back = case not in ("manual", "again")  # أوقفها اللاعب، أو انهارت بالإعداد الحالي: تبقى موقوفة
                self.assertEqual(APP.install_unreal_live({"root": game}, nolog), back)
                self.assertEqual(APP.ue_live_active(game), back)
                self.assertEqual(bool((APP.lib_get(game) or {}).get("ue4ss_crash")), not back)
                if back:
                    os.utime(dmp, (now - 60, now - 60))
                    self.assertFalse(APP.ue_live_crash_guard(game))  # الانهيار القديم لا يوقفها عند اللعب
                    self.assertTrue(APP.ue_live_active(game))
                    os.utime(dmp, (now + 30, now + 30))
                    self.assertTrue(APP.ue_live_crash_guard(game))  # انهيار جديد بالإعداد الحالي يوقفها
                    self.assertFalse(APP.install_unreal_live({"root": game}, nolog))

    def test_live_mod_scans_instead_of_hooking_settext(self):
        lua = APP.UE_LIVE_LUA
        self.assertNotIn("RegisterHook", lua)  # UE4SS 3.0.1: خطأ في السجل مع كل نداء ولا ترجمة
        self.assertIn("fonts.txt", lua)
        self.assertIn("SourceFilename", lua)

    def test_half_transliterated_words_and_digits_are_repaired(self):
        """جهاز المستخدم 5.152.1 (DRAGON QUEST III): المترجم أعاد «فrizz» و«إibis» (حرف عربي ثم باقي الكلمة لاتينياً)
        و«النسخة ١.٢.١.٠». الكلمة تُكتب كاملة بالعربية، والأرقام تبقى كما كتبتها اللعبة."""
        fix = APP.repair_translation
        self.assertEqual(fix("Frizz", "فrizz"), APP.name_translit("Frizz"))
        self.assertEqual(fix("Ibis", "إibis"), APP.name_translit("Ibis"))
        self.assertEqual(fix("Cast Frizz now", "ألقِ فrizz الآن"), "ألقِ %s الآن" % APP.name_translit("Frizz"))
        self.assertEqual(fix("Ver. 1.2.1.0", "النسخة ١.٢.١.٠"), "النسخة 1.2.1.0")
        self.assertEqual(fix("Wait {0} turns", "انتظر {٠} أدوار"), "انتظر {0} أدوار")
        self.assertEqual(fix("three coins", "٣ عملات"), "٣ عملات")  # اللعبة لم تكتب رقماً: اختيار المترجم يبقى
        self.assertEqual(fix("Enable GPU", "فعّل الـGPU"), "فعّل الـGPU")  # كلمة كاملة كما في الأصل: مقصودة
        self.assertEqual(fix("Open Steam", "افتح Steam"), "افتح Steam")
        t = APP.Translator("google")
        t._translate = lambda texts, progress=None, stop=None: ({"Cast Frizz now": "ألقِ فrizz الآن"}, [])
        self.assertEqual(t.translate(["Cast Frizz now"])[0]["Cast Frizz now"], "ألقِ %s الآن" % APP.name_translit("Frizz"))

    def test_design_placeholders_are_not_text(self):
        """نصوص المصمم في واجهات Unreal («WWWWWWWWWWWW» لقياس العرض) كانت تُرسل للترجمة وتعود «حواaaaaaaaaaaaa»."""
        for s in ("WWWWWWWWWWWW", "aaaaaaaaa\na\na\na\na\na", "XXXXXXXXXXXXXXXX"):
            self.assertFalse(APP.looks_translatable(s), s)
        for s in ("Zzz", "Mmmmm...", "Aaaaaaaaah!", "See what's behind the chair in XXXXXXXXXXXXXXXX's home."):
            self.assertTrue(APP.looks_translatable(s), s)

    def test_live_mod_takes_abbreviations_ending_with_a_dot(self):
        """«Misc.» بقيت إنجليزية في قائمة DRAGON QUEST III: الإضافة رفضت كل كلمة فيها نقطة (قاعدة أسماء الملفات).
        النقطة في آخر الكلمة اختصار لا اسم ملف؛ الاختصارات القصيرة جداً (Lv.) تبقى: مكانها في الواجهة ضيق."""
        lua = APP.UE_LIVE_LUA
        self.assertIn('s:find("[_/\\\\]") or s:find("%.%w")', lua)
        self.assertIn('s:find("^%a%a?%a?%.$")', lua)

    def test_saved_live_translations_are_repaired_once(self):
        """ما حُفظ في ar.tsv قبل الإصلاح («فrizz»، أرقام هندية، نصوص المصمم) لا يُطلب ثانية أبداً، فيُصلَح في مكانه."""
        d = os.path.join(HOME, "ue-tsv")
        os.makedirs(d, exist_ok=True)
        self.addCleanup(shutil.rmtree, d, True)
        tsv = os.path.join(d, "ar.tsv")
        good = "Yes\tنعم\nLine one\\nLine two\tسطر\\nسطران\n"
        with open(tsv, "w", encoding="utf-8", newline="") as f:
            f.write(good + "Frizz\tفrizz\nVer. 1.2.1.0\tالنسخة ١.٢.١.٠\nWWWWWWWWWWWWWWWW\tحواaaaaaaaaaaaa\n")
        self.assertEqual(APP.ue_live_tsv_repair(tsv), 3)
        self.assertEqual(open(tsv, encoding="utf-8", newline="").read(),
                         good + "Frizz\t%s\nVer. 1.2.1.0\tالنسخة 1.2.1.0\n" % APP.name_translit("Frizz"))
        m = os.path.getmtime(tsv)
        self.assertEqual(APP.ue_live_tsv_repair(tsv), 0)
        self.assertEqual(os.path.getmtime(tsv), m)  # لا كتابة بلا تغيير: اللعبة تعيد قراءته عند كل تغيّر

    def _live_game(self, name):
        game = os.path.join(HOME, name)
        b = os.path.join(game, "Game", "Binaries", "Win64")
        md = os.path.join(b, "Mods", "ArabizerLive")
        os.makedirs(os.path.join(md, "Scripts"), exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        _write(os.path.join(md, "Scripts", "main.lua"), "-- ArabizerLive\n")
        _write(os.path.join(b, "Game-Win64-Shipping.exe"), "MZ")
        return game, md

    def test_live_texts_open_in_the_editor_and_edits_reach_the_game(self):
        """جهاز المستخدم (DRAGON QUEST III): «البرنامج لا يجمع النصوص للمقارنة والتعديل». لعبة لا تُقرأ ملفاتها نصوصها
        هي ما جمعته الإضافة أثناء اللعب: المترجم في ar.tsv وما لم يُترجم بعد في missing.txt. تُعرض في المحرر، والتعديل
        يُكتب في ar.tsv (اللعبة تعيد قراءته وهي تعمل) ويُعلَّم يدوياً فلا يمسه الإصلاح التلقائي."""
        game, md = self._live_game("ue-live-edit")
        lm = os.path.join(APP.CACHE_DIR, "live_memory.json")  # الحفظ يضيف للذاكرة المشتركة: تُعاد كما كانت
        old = open(lm, "rb").read() if os.path.isfile(lm) else None
        self.addCleanup(lambda: (open(lm, "wb").write(old) if old is not None else
                                 (os.path.isfile(lm) and os.remove(lm))))
        tsv = os.path.join(md, "ar.tsv")
        with open(tsv, "w", encoding="utf-8", newline="") as f:
            f.write("Yes\tنعم\nLine one\\nLine two\tسطر\\nسطران\n")
        with open(os.path.join(md, "missing.txt"), "w", encoding="utf-8", newline="") as f:
            f.write("Yes\nNew Game\nicon_01\nNew Game\n")
        keys, mem = APP.ue_live_load(game)
        self.assertEqual(keys, ["Yes", "Line one\nLine two", "New Game"])  # المعرّفات ليست نصوصاً، وبلا تكرار
        self.assertEqual(mem, {"Yes": "نعم", "Line one\nLine two": "سطر\nسطران"})
        info = {"engine": "unreal", "root": game, "files": [], "label": "Unreal"}
        with mock.patch.object(APP, "detect_game", lambda p: dict(info)):
            _, proj = APP.load_project(game)
        self.assertEqual(proj.sources(), keys)
        self.assertEqual(proj.memory["Yes"], "نعم")
        proj.memory["Yes"] = "أجل"
        proj.memory["New Game"] = "لعبة Frizzجديدة"  # كتبها اللاعب هكذا
        APP.manual_mark(game, {"Yes": "أجل", "New Game": proj.memory["New Game"]})
        with mock.patch.object(APP, "lib_update", lambda *a: None):
            APP.save_project(info, proj, {})
        rows = open(tsv, encoding="utf-8", newline="").read()
        self.assertEqual(rows, "Yes\tأجل\nLine one\\nLine two\tسطر\\nسطران\nNew Game\tلعبة Frizzجديدة\n")
        self.assertEqual(APP.ue_live_tsv_repair(tsv, keep=APP.manual_load(game)), 0)  # تعديل اللاعب لا «يُصلَح»
        self.assertEqual(APP._live_memory().get("Yes"), "أجل")  # فلا تعيد الترجمة أثناء اللعب ما عدّله
        self.assertEqual(APP.ue_live_load(game)[1]["New Game"], "لعبة Frizzجديدة")

    def test_table_texts_are_translated_before_they_are_shown(self):
        """نصوص جداول اللعبة (tables.tsv) تُترجم في الخلفية وتُكتب في ar.tsv قبل أن تعرضها اللعبة، فلا يظهر الأصل
        أول مرة. لغات اللعبة الأخرى وجداول المطوّر والنصوص ذات الرموز (تُعالَج جملةً لاحقاً) لا تُرسل."""
        game, md = self._live_game("ue-live-tables")
        with open(os.path.join(md, "tables.tsv"), "w", encoding="utf-8", newline="") as f:
            f.write("GOP_Text_Common\tText\tPlay Dumb\n"
                    "GOP_Text_Common\tText\tYour data is corrupted.\\nIt will be reset.\n"
                    "GOP_Text_Common\tText\tPlay Dumb\n"
                    "GOP_Text_Noun_FRENCH\tSinglarNoun_M\tcarte du continent\n"
                    "GOP_Text_Noun_ENGLISH\tListNoun\tContinental Map\n"
                    "GOP_Names\tName_DE\tLandkarte\n"
                    "GOP_Text_DebugMenu\tText\tSpawn monster\n"
                    "GOP_Text_Information\tText\tSelect <6>Tactics<9> from the menu\n"
                    "GOP_Text_FieldMenu\tText\t{0} gold coins\n"
                    "GOP_Event\tEventID\tEV_TOWN_01\n"
                    "GOP_Effect\tPath\t/Game/Effects/Fire.Fire\n")
        texts = APP.ue_live_table_texts(md)
        self.assertEqual(texts, ["Play Dumb", "Your data is corrupted.\nIt will be reset.", "Continental Map"])

        class Live:
            asked = []

            def prefill(self, t):
                self.asked += list(t)

            def peek(self, s, mode, wrap=0):
                return {"Play Dumb": "تظاهر بالغباء", "Continental Map": "خريطة القارة"}.get(s)
        st = {}
        with open(os.path.join(md, "ar.tsv"), "w", encoding="utf-8", newline="") as f:
            f.write("Continental Map\tخريطة\n")  # تُرجم من قبل: لا يُطلب ولا يُكتب ثانية
        n = APP.ue_live_tables_step(Live(), md, "none", st)
        self.assertEqual(Live.asked, ["Play Dumb", "Your data is corrupted.\nIt will be reset."])
        self.assertEqual(n, 1)
        rows = open(os.path.join(md, "ar.tsv"), encoding="utf-8", newline="").read()
        self.assertEqual(rows, "Continental Map\tخريطة\nPlay Dumb\tتظاهر بالغباء\n")
        self.assertEqual(APP.ue_live_tables_step(Live(), md, "none", st), 0)  # الباقي لم يُترجم بعد: ينتظر
        self.assertEqual(len(Live.asked), 2)  # ولا يُطلب ثانية
        keys, mem = APP.ue_live_load(game)  # والمحرر يعرض نصوص الجداول كلها، ما تُرجم وما لم يُترجم
        self.assertEqual(keys, ["Continental Map", "Play Dumb", "Your data is corrupted.\nIt will be reset."])

    def test_live_server_answers_without_waiting_when_asked_to_peek(self):
        srv = APP.LiveServer(lambda: None)
        srv.memory.clear()
        srv.memory["Play Dumb"] = "تظاهر بالغباء"
        self.assertEqual(srv.peek("Play Dumb", "none"), "تظاهر بالغباء")
        t0 = time.time()
        self.assertIsNone(srv.peek("Not translated yet", "none"))
        self.assertLess(time.time() - t0, 0.5)
        self.assertNotIn("Not translated yet", srv.inflight)  # السؤال لا يضع النص في صف الترجمة

    def test_rewriting_the_live_translations_tells_the_game_to_reread(self):
        game, md = self._live_game("ue-live-rev")
        tsv = os.path.join(md, "ar.tsv")
        with open(tsv, "w", encoding="utf-8", newline="") as f:
            f.write("Yes\tنعم\nFrizz\tفrizz\n")
        self.assertFalse(os.path.exists(os.path.join(md, "ar.rev")))
        self.assertEqual(APP.ue_live_tsv_repair(tsv), 1)
        r1 = open(os.path.join(md, "ar.rev")).read()
        self.assertTrue(r1)
        time.sleep(0.01)
        with mock.patch.object(APP, "live_memory_add", lambda m: None):
            APP.ue_live_save(game, {"Yes": "أجل"}, lambda m: None)
        self.assertNotEqual(open(os.path.join(md, "ar.rev")).read(), r1)

    def test_wrapped_paragraph_is_translated_whole_and_spread_over_its_lines(self):
        """الإضافة تطلب أسطر الفقرة الملتفّة وحدة واحدة (مفصولة بـ \v): المترجم يرى الجملة كاملة، والعربي يوزَّع على
        عدد الأسطر نفسه، كل سطر حتى عرض أطول سطر في الأصل."""
        l1 = "*: In the northern part of the desert stands the great pyramid, ancestral"
        l2 = "burial place of our kings and queens."
        got = []

        class Live:
            def translate(self, s, mode, wait=0, wrap=0):
                got.append((s, mode))
                return "*: في الجزء الشمالي من الصحراء يقف الهرم الأكبر، مدفن أجداد ملوكنا وملكاتنا منذ القدم."
        out = APP.ue_live_translate(Live(), l1 + "\v" + l2, "none")
        self.assertEqual(got, [(l1 + " " + l2, "none")])  # جملة واحدة للمترجم
        a, b = out.split("\v")
        self.assertEqual((a + " " + b).strip(), "*: في الجزء الشمالي من الصحراء يقف الهرم الأكبر، مدفن أجداد ملوكنا وملكاتنا منذ القدم.")
        self.assertLessEqual(len(a), len(l1))
        self.assertTrue(b)
        self.assertEqual(APP.ue_soft_wrap([l1, l2], "نص قصير"), ["نص قصير", ""])  # العربي أقصر: السطر الثاني يفرغ
        long = " ".join(["كلمة"] * 60)
        parts = APP.ue_soft_wrap([l1, l2], long)
        self.assertEqual(len(parts), 2)  # أطول من المربع: يبقى على عدد الأسطر
        self.assertEqual(" ".join(parts), long)
        self.assertLess(abs(len(parts[0]) - len(parts[1])), 12)
        self.assertEqual(APP._ue_unesc(APP._ue_esc("a\vb\nc")), "a\vb\nc")
        self.assertNotIn("\v", APP._ue_esc("a\vb"))  # في الملف رمز مكتوب لا حرف تحكم
        # في المحرر: الفقرة جملة واحدة، وتعديلها يعود على أسطرها
        game, md = self._live_game("ue-live-para")
        tsv = os.path.join(md, "ar.tsv")
        with open(tsv, "w", encoding="utf-8", newline="") as f:
            f.write("%s\\v%s\tسطر أول\\vسطر ثانٍ\n" % (l1, l2))
        keys, mem = APP.ue_live_load(game)
        self.assertEqual(keys, [l1 + " " + l2])
        self.assertEqual(mem[keys[0]], "سطر أول سطر ثانٍ")
        with mock.patch.object(APP, "live_memory_add", lambda m: None):
            APP.ue_live_save(game, {keys[0]: "ترجمة اللاعب للجملة كلها"}, lambda m: None)
        self.assertEqual(open(tsv, encoding="utf-8", newline="").read(), "%s\\v%s\tترجمة اللاعب للجملة كلها\\v\n" % (l1, l2))

    def test_live_game_card_counts_its_texts(self):
        """جهاز المستخدم 5.155.0: «المراجعات ونصوص التعريب أين هي؟» — صفحة اللعبة تعرض «راجع الترجمة» وجملة من
        التعريب حين يكون في بطاقتها نصوص مترجمة، ولعبة تُعرَّب أثناء اللعب بقي عددها صفراً."""
        game, md = self._live_game("ue-live-count")
        APP.lib_add_discovered({"name": "UE Count", "path": game, "engine": "unreal", "label": "Unreal Engine"})
        with open(os.path.join(md, "ar.tsv"), "w", encoding="utf-8", newline="") as f:
            f.write("Yes\tنعم\nNo\tلا\nThe great pyramid stands in the northern desert.\tيقف الهرم الأكبر في شمال الصحراء.\n")
        st = {"wait": ["Not yet"]}
        self.assertTrue(APP.ue_live_counts(game, md, st))
        e = APP.lib_get(game)
        self.assertEqual((e["total"], e["done"]), (4, 3))
        self.assertFalse(APP.ue_live_counts(game, md, st))  # لا تغيير: لا كتابة في المكتبة كل دورة
        self.assertIn("The great pyramid stands in the northern desert.", APP.ue_live_memory(game))
        APP.lib_set(game, total=0, done=0)  # «إعادة التعريب» تصفّر العدد والبرنامج مفتوح: كانت البطاقة تبقى «جديدة»
        self.assertTrue(APP.ue_live_counts(game, md, st))
        self.assertEqual(APP.lib_get(game)["done"], 3)

    def test_copyright_signs_are_in_the_replacement_font(self):
        """«℗ SUGIYAMA KOBO» ظهرت بلا علامتها في الشاشة الرئيسية: الخط العربي لا يحملها."""
        for cp in (0x2117, 0x00A9, 0x00AE, 0x2122):
            self.assertIn(cp, APP._UE_FONT_SYMBOLS)

    _LUA_GAME = r"""
    NOW, FINDS, LOOPS, NEWOBJ, WIDGETS = 0, 0, {}, {}, {}
    os.clock = function() return NOW end
    function FText(t) return t end
    function LoopAsync(ms, f) if ms < 1000 then LOOPS[#LOOPS + 1] = f end end  -- حلقة النصوص، لا حلقة الخطوط
    function ExecuteInGameThread(f) f() end
    function NotifyOnNewObject(c, f) NEWOBJ[#NEWOBJ + 1] = f end
    function FindAllOf(c)
        FINDS = FINDS + 1
        local out = {}
        for _, w in ipairs(WIDGETS) do if w.cls == c then out[#out + 1] = w end end
        return out
    end
    local function obj(cls, t)
        t = t or {}
        t.cls = cls
        t.IsValid = function() return true end
        t.GetAddress = function(self) return self end
        t.GetClass = function(self) return { GetFName = function() return { ToString = function() return self.cls end } end } end
        t.GetChildrenCount = function(self) return self.n or 1 end
        t.GetChildIndex = function(self, child) return child.index or 0 end
        t.vis, t.RenderOpacity = 0, 1
        t.SetRenderOpacity = function(self, v) self.RenderOpacity = v end
        t.GetDesiredSize = function(self) return { X = self.width or 0, Y = 30 } end
        t.GetVisibility = function(self) return self.vis end
        t.SetVisibility = function(self, v) self.vis = v end
        t.IsVisible = function(self) return self.hidden ~= true and self.vis ~= 1 and self.vis ~= 2 end
        t.GetParent = function(self) return self.parent end
        t.GetOuter = function(self) return { GetOuter = function() return self.owner end } end
        return t
    end
    local function canvas_slot(left, w)
        local s = obj("CanvasPanelSlot", { bAutoSize = false, size = { X = w, Y = 30 },
            LayoutData = { Anchors = { Minimum = { X = 0 }, Maximum = { X = 0 } }, Alignment = { X = 0 }, Offsets = { Left = left } } })
        s.GetSize = function(self) return self.size end
        s.SetSize = function(self, v) self.size = v end
        return s
    end
    function text(cls, s, slot, parent)
        local w = obj(cls, { text = s, Slot = slot, parent = parent, AutoWrapText = false, Justification = 0, sets = 0 })
        w.GetText = function(self) return { ToString = function() return self.text end } end
        w.SetText = function(self, t) self.text = t self.sets = self.sets + 1 end
        WIDGETS[#WIDGETS + 1] = w
        return w
    end
    -- سطر حوار كما في DRAGON QUEST III: نص 600 في لوحة ← عمود ← لوحة ← SizeBox عرضه 1260
    function dialogue(s, siblings)
        local box = obj("NicolaSizeBox", { WidthOverride = 1260, bOverride_WidthOverride = true })
        local clip = obj("CanvasPanel", { parent = box, Slot = obj("SizeBoxSlot", { HorizontalAlignment = 0 }) })
        local col = obj("VerticalBox", { parent = clip, n = 3, Slot = canvas_slot(0, 100) })
        local row = obj("CanvasPanel", { parent = col, n = siblings or 1, Slot = obj("VerticalBoxSlot", { HorizontalAlignment = 0 }) })
        return text("RichTextBlock", s, canvas_slot(0, 600), row)
    end
    -- جدول بيانات: أعمدة بأنواعها وقيمها، ودالة المحرك التي تعيد عموداً كاملاً
    COLREADS = 0
    function FName(s) return s end
    function datatable(name, cols)
        local props = {}
        for cname, c in pairs(cols) do
            props[#props + 1] = { GetFName = function() return { ToString = function() return cname end } end,
                GetClass = function() return { GetFName = function() return { ToString = function() return c.type end } end } end }
        end
        table.sort(props, function(x, y) return x.GetFName().ToString() < y.GetFName().ToString() end)
        local t = obj("DataTable", { cols = cols, RowStruct = { ForEachProperty = function(self, f) for _, p in ipairs(props) do f(p) end end } })
        t.GetFullName = function() return "DataTable /Game/Data/" .. name .. "." .. name end
        WIDGETS[#WIDGETS + 1] = t
        return t
    end
    function StaticFindObject(path)
        return obj("DataTableFunctionLibrary", { GetDataTableColumnAsString = function(self, t, col)
            COLREADS = COLREADS + 1
            local out = {}
            for i, v in ipairs(t.cols[col].values) do out[i] = { get = function() return { ToString = function() return v end } end } end
            return out
        end })
    end
    -- صفوف عمود واحد (سطور حوار أو بنود قائمة): كل نص وحده في صفه
    function column(...)
        local col, out = obj("VerticalBox", { n = select("#", ...) }), {}
        for i, s in ipairs({ ... }) do
            local row = obj("CanvasPanel", { parent = col, index = i - 1 })
            out[i] = text("RichTextBlock", s, nil, row)
        end
        return out
    end
    -- لوحة نص كما سُجّلت في DRAGON QUEST VII: عمود ممدود على عرض اللوحة، أسطره في الصفوف 0 و2 و4 (بينها صفوف بلا نص)، وكل سطر
    -- HorizontalBox فيه ثلاث قطع نص متجاورة. say(...) تكتب القطع كما تكتبها اللعبة.
    function panel(lines, box)
        local s = canvas_slot(0, 0)
        s.bAutoSize, s.LayoutData.Anchors.Maximum.X = true, 1
        local col, p = obj("VerticalBox", { n = lines * 2, Slot = s }), { rows = {} }
        if box then col.parent = obj("LocalizeSizeBox", { WidthOverride = box, bOverride_WidthOverride = true }) end
        for i = 1, lines do
            local slot = obj("VerticalBoxSlot", { HorizontalAlignment = 0 })
            slot.SetHorizontalAlignment = function(self, v) self.HorizontalAlignment = v end
            slot.Padding = { Left = 0, Top = 0, Right = 0, Bottom = 0 }
            slot.SetPadding = function(self, v) self.Padding = v end
            local hb, r = obj("HorizontalBox", { parent = col, index = i * 2 - 2, n = 3, Slot = slot }), {}
            for c = 1, 3 do
                r[c] = text("TextBlock", "", obj("HorizontalBoxSlot", { HorizontalAlignment = 0 }), hb)
                r[c].index = c - 1
            end
            hb.GetChildAt = function(self, x) return r[x + 1] end
            r.box = hb
            p.rows[i] = r
        end
        function p.say(row, a, b, c)
            for x, t in ipairs({ a, b or "", c or "" }) do
                local w = p.rows[row][x]
                if w.text ~= t then w.text = t end
            end
        end
        -- صفحة أخرى في اللوحة نفسها: القطع التي لا تحتاجها تخفيها اللعبة ولا تفرغها
        function p.page(row, ...)
            for x = 1, 3 do
                local t = select(x, ...)
                p.rows[row][x].vis = t and 0 or 1
                if t then p.rows[row][x].text = t end
            end
        end
        function p.shown(row)
            local r = {}
            for x, w in ipairs(p.rows[row]) do
                r[x] = { text = w:IsVisible() and p.rows[row].box.RenderOpacity > 0 and w.text or "" }
            end
            return (r[1].text .. "|" .. r[2].text .. "|" .. r[3].text .. "|"):gsub(" *|", "|"):sub(1, -2)
        end
        return p
    end
    function run(dt) NOW = NOW + dt for _, f in ipairs(LOOPS) do f() end end
    function born(w) for _, f in ipairs(NEWOBJ) do f(w) end end
    """

    def _lua_mod(self, name, rows):
        try:
            import lupa
        except ImportError:
            self.skipTest("lupa غير مثبت: منطق إضافة Lua يُفحص حيث يتوفر")
        d = os.path.join(HOME, name)
        os.makedirs(d, exist_ok=True)
        self.addCleanup(shutil.rmtree, d, True)
        with open(os.path.join(d, "ar.tsv"), "w", encoding="utf-8", newline="") as f:
            f.write(rows)
        lua = lupa.LuaRuntime()
        lua.execute(self._LUA_GAME)
        return lua, d, APP.UE_LIVE_LUA.replace("@PORT@", "0").replace("@VER@", "t").replace("@DIR@", d.replace("\\", "/"))

    def test_live_mod_fixes_rewritten_text_at_once_without_rescanning_the_game(self):
        """جهاز المستخدم (DRAGON QUEST III، 5.152.2): «يظهر النص الإنجليزي وبعده العربي في كل مرة أحرك المؤشر».
        اللعبة تعيد كتابة نصوص القائمة مع كل حركة، والإضافة كانت تلحقها بعد 0.4 ث لأن كل مراجعة تبحث في كل كائنات
        اللعبة (35 من 37 جزءاً من الألف قيست هناك). البحث الكامل صار نادراً، وما أعادت اللعبة كتابته يُصحَّح فوراً."""
        lua, d, src = self._lua_mod("ue-lua-hot", "Yes\tنعم\n")
        a = lua.eval('text("TextBlock", "Yes")')
        lua.execute(src)
        run = lua.eval("run")
        run(0.004)
        self.assertEqual(a.text, "نعم")
        finds = lua.eval("FINDS")
        for _ in range(20):  # المؤشر يتحرك: اللعبة تعيد الأصل، والمراجعة التالية (بعد 4 أجزاء من الألف) تصحّحه
            a.text = "Yes"
            run(0.004)
            self.assertEqual(a.text, "نعم")
        self.assertEqual(lua.eval("FINDS"), finds)  # بلا بحث جديد في كائنات اللعبة
        b = lua.eval('text("TextBlock", "Yes")')  # قائمة فُتحت للتو: عناصرها تدخل لحظة إنشائها
        lua.eval("born")(b)
        run(0.15)
        self.assertEqual(b.text, "نعم")
        self.assertEqual(lua.eval("FINDS"), finds)
        run(6)
        self.assertGreater(lua.eval("FINDS"), finds)  # القائمة الكاملة تُجدَّد كل بضع ثوانٍ
        n = a.sets
        run(0.2)
        self.assertEqual(a.sets, n)  # نص لم يتغير لا يُكتب ثانية
        lua.eval("born")(lua.eval('text("TextBlock", "New Game")'))  # نص بلا ترجمة بعد: يُطلب من البرنامج
        run(0.2)
        run(0.2)  # يُطلب بعد أن يثبت: ما يُكتب حرفاً حرفاً لا تُطلب بداياته
        self.assertIn("New Game", open(os.path.join(d, "missing.txt"), encoding="utf-8").read())

    def test_live_mod_writes_the_game_text_tables(self):
        """طلب المستخدم (DRAGON QUEST III): نصوص اللعبة في جداول بيانات محمّلة في الذاكرة (40 جدولاً هناك). الإضافة
        تكتب أعمدتها النصية في tables.tsv، عموداً في كل مرة، والجدول يُكتب مرة واحدة، وما حُمّل لاحقاً يُلتقط."""
        lua, d, src = self._lua_mod("ue-lua-tables", "")
        lua.execute("""datatable("GOP_Text_Common", { Text = { type = "StrProperty", values = { "Yes", "", "Line one\\nLine two", "123" } },
                                                    Id = { type = "NameProperty", values = { "A", "B", "C", "D" } },
                                                    Help = { type = "TextProperty", values = { "Press any key" } } })
                       datatable("GOP_Sound", { Volume = { type = "FloatProperty", values = { 1 } } })""")
        lua.execute(src)
        run = lua.eval("run")
        for _ in range(8):
            run(0.06)
        rows = open(os.path.join(d, "tables.tsv"), encoding="utf-8").read().split("\n")
        self.assertEqual(sorted(r for r in rows if r), ["GOP_Text_Common\tHelp\tPress any key",
                                                         "GOP_Text_Common\tText\tLine one\\nLine two",
                                                         "GOP_Text_Common\tText\tYes"])
        self.assertEqual(lua.eval("COLREADS"), 2)  # الأعمدة النصية فقط، وكل عمود مرة
        for _ in range(8):
            run(0.06)
        self.assertEqual(lua.eval("COLREADS"), 2)
        lua.execute('datatable("GOP_Text_Talk_Town", { Text = { type = "StrProperty", values = { "Welcome to town" } } })')
        run(31)
        for _ in range(4):
            run(0.06)
        self.assertIn("GOP_Text_Talk_Town\tText\tWelcome to town", open(os.path.join(d, "tables.tsv"), encoding="utf-8").read())

    def test_live_mod_reads_only_what_was_added_to_the_translations(self):
        """الترجمة المسبقة تكبّر ar.tsv إلى آلاف الأسطر، وكل إضافة كانت تعيد قراءته كله داخل اللعبة. يُقرأ المضاف
        فقط؛ وحين يعيد البرنامج كتابة الملف (المحرر) يغيّر ar.rev فيُقرأ كله."""
        lua, d, src = self._lua_mod("ue-lua-incr", "Yes\tنعم\n")
        a = lua.eval('text("TextBlock", "Yes")')
        b = lua.eval('text("TextBlock", "No")')
        reads = lua.eval("""(function()
            local real, n = io.open, { bytes = 0 }
            io.open = function(p, m)
                local f = real(p, m)
                if not f or not p:find("ar%.tsv$") then return f end
                return { seek = function(_, ...) return f:seek(...) end, close = function() return f:close() end,
                         read = function(_, ...) local s = f:read(...) n.bytes = n.bytes + #(s or "") return s end }
            end
            return n
        end)()""")
        lua.execute(src)
        run = lua.eval("run")
        run(0.5)
        self.assertEqual(a.text, "نعم")
        first = reads.bytes
        with open(os.path.join(d, "ar.tsv"), "a", encoding="utf-8", newline="") as f:
            f.write("No\tلا\nHalf line with no end")
        run(0.5)
        self.assertEqual(b.text, "لا")
        self.assertLess(reads.bytes - first, 40)  # المضاف فقط، لا الملف كله
        with open(os.path.join(d, "ar.tsv"), "w", encoding="utf-8", newline="") as f:
            f.write("Yes\tأجل\nNo\tلا\n")  # المحرر أعاد كتابته (أقصر أو أطول) وغيّر ar.rev
        _write(os.path.join(d, "ar.rev"), "2")
        a.text = "Yes"
        run(0.5)
        self.assertEqual(a.text, "أجل")

    def test_wrapped_dialogue_lines_are_translated_as_one_sentence(self):
        """طلب المستخدم (DRAGON QUEST III): اللعبة تلفّ جملة الحوار على أسطر، كل سطر عنصر مستقل، وكنا نترجم كل سطر
        وحده: أنصاف جمل. الأسطر التي لم تنتهِ جملتها تُطلب وحدة واحدة ويوزَّع عربيها على الصفوف."""
        l1 = "*: In the northern part of the desert stands the great pyramid, ancestral"
        l2 = "burial place of our kings and queens."
        l3 = "*: I would dearly love to see it."
        lua, d, src = self._lua_mod("ue-lua-para", "%s\\v%s\tفي شمال الصحراء يقف الهرم الأكبر،\\vمدفن ملوكنا وملكاتنا.\n" % (l1, l2))
        rows = lua.eval("column")(l1, "", "")
        lua.execute(src)
        run = lua.eval("run")
        run(0.004)
        self.assertEqual(rows[1].text, l1)  # سطر لم تنتهِ جملته: ننتظر باقيه ولا نطلبه وحده
        rows[2].text, rows[3].text = l2, l3  # اللعبة كتبت الباقي بعد إطار
        run(0.004)
        run(0.06)
        run(0.004)
        self.assertEqual(rows[1].text, "في شمال الصحراء يقف الهرم الأكبر،")
        self.assertEqual(rows[2].text, "مدفن ملوكنا وملكاتنا.")
        run(0.15)
        asked = open(os.path.join(d, "missing.txt"), encoding="utf-8").read().split("\n")
        self.assertEqual([a for a in asked if a], [l3])  # الجملة التامة تُطلب وحدها، والسطر الأول لم يُطلب منفرداً
        rows[1].text = l1  # اللعبة أعادت كتابة سطر (المؤشر): يُصحَّح من الفقرة نفسها فوراً
        run(0.004)
        self.assertEqual(rows[1].text, "في شمال الصحراء يقف الهرم الأكبر،")
        self.assertEqual(rows[2].text, "مدفن ملوكنا وملكاتنا.")
        # رسالة جديدة أقصر: الصف الثاني فرغ
        with open(os.path.join(d, "ar.tsv"), "a", encoding="utf-8", newline="") as f:
            f.write("%s\tأودّ أن أراه.\n" % l3)
        rows[1].text, rows[2].text, rows[3].text = l3, "", ""
        run(0.5)
        self.assertEqual([rows[1].text, rows[2].text], ["أودّ أن أراه.", ""])

    @staticmethod
    def _asked(d):
        try:
            with open(os.path.join(d, "missing.txt"), encoding="utf-8") as f:
                return [x for x in f.read().split("\n") if x]
        except OSError:
            return []

    def _type_out(self, lua, p, rows, each=None):
        """اللعبة تكتب الحوار حرفاً حرفاً (حرف كل 1/30 ثانية): القطعة الأولى تكبر، ثم الوسطى، ثم الأخيرة، سطراً بعد سطر."""
        run = lua.eval("run")
        for i, chunks in enumerate(rows):
            now = ["", "", ""]
            for c, whole in enumerate(chunks):
                for n in range(1, len(whole) + 1):
                    now[c] = whole[:n]
                    p.say(i + 1, *now)
                    for _ in range(8):
                        run(0.004)
                    if each:
                        each()

    def test_dialogue_typed_in_pieces_is_one_sentence_from_the_right(self):
        """DRAGON QUEST VII على جهاز المستخدم: «tell me» انقسمت إلى tel ثم l me، فصارت «الهاتف» و«لي ماذا تفعل؟»، و134 من
        165 نصاً أُرسلت للترجمة كانت بدايات للنص التالي، والسطر العربي يبدأ من اليسار بترتيب معكوس."""
        l1 = "So that's how it's going to be, is it? You're still not going to"
        l2 = "tell me what you're up to?"
        lua, d, src = self._lua_mod("ue-lua-typed", "tel\tالهاتف\nSo that's\tهذا\n")
        p = lua.eval("panel")(3)
        lua.execute(src)
        run = lua.eval("run")
        self._type_out(lua, p, [(l1,), ("", "tel", "l me what you're up to?")])
        for _ in range(150):
            run(0.004)
        self.assertEqual(self._asked(d), [l1 + "\\v" + l2])  # طلب واحد: الجملة كاملة، لا بداياتها ولا قطعها
        with open(os.path.join(d, "ar.tsv"), "a", encoding="utf-8", newline="") as f:
            f.write("%s\\v%s\tهكذا إذن سيكون الأمر؟\\vألن تخبرني بما تخطط له؟\n" % (l1, l2))
        run(0.5)
        run(0.004)
        self.assertEqual(p.shown(1), "هكذا إذن سيكون الأمر؟||")
        self.assertEqual(p.shown(2), "|ألن تخبرني بما تخطط له؟|")
        self.assertEqual([p.rows[i].box.Slot.HorizontalAlignment for i in (1, 2)], [3, 3])  # من يمين المربع

        # الرسالة التالية: اللعبة تفرغ القطع ثم تكتب. لا يبقى أثر للسابقة، والإنجليزي يُكتب من اليسار كما صممته اللعبة
        for i in (1, 2, 3):
            p.say(i, "")
        run(0.004)
        self._type_out(lua, p, [("Well, I don't care ", "an", "yway!")])
        self.assertEqual(p.rows[1].box.Slot.HorizontalAlignment, 0)
        for _ in range(150):
            run(0.004)
        self.assertEqual(self._asked(d)[1:], ["Well, I don't care anyway!"])

    def test_lines_the_game_moved_or_centred_keep_their_place(self):
        lua, d, src = self._lua_mod("ue-lua-centre", "Long ago, in a land\tقديماً في أرض\n")
        ps = [lua.eval("panel")(1) for _ in range(3)]
        for p in ps:
            p.say(1, "Long ago, ", "in", " a land")
        ps[1].rows[1].box.Slot.HorizontalAlignment = 2
        ps[2].rows[1].box.Slot.Padding.Left = 300
        lua.execute(src)
        lua.eval("run")(0.2)
        self.assertEqual([p.shown(1) for p in ps], ["قديماً في أرض||"] * 3)
        self.assertEqual([p.rows[1].box.Slot.HorizontalAlignment for p in ps], [3, 2, 0])

    def test_known_dialogue_is_not_translated_until_the_line_is_complete(self):
        """لا كلام كافياً بعد ليُعرف أي جملة هي. «te» و«tel» و«So» قد تكون محفوظة من قبل: لا توضع مكان كلمة تُكتب. والجملة المحفوظة تظهر فور اكتمالها."""
        whole = "There are no special rewards available to claim."
        lua, d, src = self._lua_mod("ue-lua-known", "There\tهناك\nav\tأف\nThere are no\tلا\n%s\tلا مكافآت خاصة الآن.\n" % whole)
        p = lua.eval("panel")(2)
        lua.execute(src)
        run, seen = lua.eval("run"), set()
        for chunks in (("There are no special rewards ",), ("There are no special rewards ", "av"),
                       ("There are no special rewards ", "av", "ailable to claim.")):
            full = chunks[-1]
            for n in range(1, len(full) + 1):
                p.say(1, *(chunks[:-1] + (full[:n],)))
                for _ in range(8):
                    run(0.004)
                    seen.add(p.rows[1][1].text)
        self.assertFalse([t for t in seen if re.search("[\u0600-\u06FF]", t) and t not in ("هناك", "لا مكافآت خاصة الآن.")], seen)
        for _ in range(150):
            run(0.004)
        self.assertEqual(p.shown(1), "لا مكافآت خاصة الآن.||")
        self.assertEqual(self._asked(d), [])

    def test_saved_dialogue_does_not_show_english_first(self):
        """سؤال المستخدم (2026-12-29): «نص تُرجم سابقاً يعيد ترجمته، لماذا لا يستورده مباشرة؟». كان محفوظاً، لكن اللعبة تكتبه
        بالإنجليزية حرفاً حرفاً والإضافة تنتظر نهايته. يُعرف من بدايته: لا يظهر الإنجليزي، والعربي يظهر لحظة اكتماله."""
        l1, l2 = "So that's how it's going to be, is it? You're still not going to", "tell me what you're up to?"
        a1, a2 = "هكذا إذن سيكون الأمر؟", "ألن تخبرني بما تخطط له؟"
        old = "So that's how it's going to be, is it? You're\tبداية قديمة\n"  # محفوظ من جلسة سابقة: مرحلة لا جملة
        lua, d, src = self._lua_mod("ue-lua-lead", old + "%s\\v%s\t%s\\v%s\n" % (l1, l2, a1, a2))
        p, seen = lua.eval("panel")(3), []
        lua.execute(src)
        self._type_out(lua, p, [(l1,), ("", "tel", "l me what you're up to?")],
                       lambda: seen.append((p.shown(1).strip("|"), p.shown(2).strip("|"))))
        self.assertEqual(seen[-1], (a1, a2))  # مع آخر حرف، بلا انتظار
        first = [x[0] for x in seen]
        self.assertFalse([x for x in first[12:] if x not in ("", a1)])
        self.assertLessEqual(len([x for x in seen if x[1] not in ("", a2)]), 1)
        self.assertEqual(self._asked(d), [])
        # رسالة جديدة غير معروفة: السطر يعود ظاهراً كما كتبته اللعبة
        for i in (1, 2, 3):
            p.say(i, "")
        self._type_out(lua, p, [("Well, I don't care anyway",)])
        self.assertEqual([p.shown(1), p.shown(2)], ["Well, I don't care anyway||", "||"])
        self.assertEqual([p.rows[i].box.RenderOpacity for i in (1, 2, 3)], [1, 1, 1])
        self.assertEqual(p.rows[1].box.Slot.HorizontalAlignment, 0)

    def test_a_known_beginning_that_stops_is_shown_again(self):
        """بداية جملة محفوظة توقفت اللعبة عندها (جملة أخرى أقصر): لا يبقى السطر شفافاً."""
        lua, d, src = self._lua_mod("ue-lua-stop", "Welcome to the town of Emberdale, traveller!\tأهلاً بك!\n")
        p = lua.eval("panel")(1)
        lua.execute(src)
        self._type_out(lua, p, [("Welcome to the town of Ember",)])
        self.assertEqual(p.shown(1), "||")
        for _ in range(600):
            lua.eval("run")(0.004)
        self.assertEqual(p.shown(1), "Welcome to the town of Ember||")
        self.assertEqual(self._asked(d), ["Welcome to the town of Ember"])

    def test_pages_that_reuse_the_same_pieces_do_not_mix(self):
        """DRAGON QUEST VII (نصائح المسافر والمكافآت): «You can now change Maribel's look from the» التصقت بها «nst
        legendarily lethal villains» من صفحة أخرى: اللعبة تخفي القطعة ولا تفرغها، ونحن كنا نعيد إظهارها."""
        one, two = "Pit your wits against legendarily lethal villains!", "You can now change Maribel's look here!"
        lua, d, src = self._lua_mod("ue-lua-pages", "%s\tواجه أشرس الأشرار!\n" % one)
        p = lua.eval("panel")(1)
        lua.execute(src)
        run = lua.eval("run")
        pages = ((two,), ("Pit your wits agai", "nst legendarily lethal villains!"))
        for turn in range(4):
            page = pages[turn % 2]
            for n in range(3, len(page[0]) + 1, 3):  # تُكتب بسرعة، ثلاثة أحرف في كل مرة
                p.page(1, page[0][:n])
                run(0.016)
                run(0.016)
            p.page(1, *page)
            for _ in range(200):
                run(0.004)
            if turn % 2:
                self.assertEqual(p.shown(1).strip("|"), "واجه أشرس الأشرار!")
            else:
                self.assertEqual(p.shown(1).strip("|"), two)
        self.assertEqual(self._asked(d), [two])

    def test_leaving_a_page_while_it_is_typed_leaves_nothing_behind(self):
        """الخلط كما حدث: انتقل اللاعب قبل أن تكتمل الجملة، فأخفت اللعبة القطع مرة واحدة وأعدناها نحن ظاهرة بنصها القديم."""
        lua, d, src = self._lua_mod("ue-lua-flip", "Pit your wits against legendarily lethal villains you know!\tواجه الأشرار!\n")
        p, new = lua.eval("panel")(1), "You can now change Maribel's look from the menu."
        lua.execute(src)
        run = lua.eval("run")
        for before, last in (((), "Pit your wits "), (("Pit your wits ",), "agai"),
                             (("Pit your wits ", "agai"), "nst legendarily lethal vill"), ((), new)):
            p.page(1, *(before + (last[:1],)))
            for n in range(1, len(last) + 1):
                p.rows[1][len(before) + 1].text = last[:n]
                for _ in range(8):
                    run(0.004)
        for _ in range(200):
            run(0.004)
        self.assertEqual(p.shown(1), new + "||")
        self.assertEqual(self._asked(d), [new])

    def test_a_piece_moved_to_another_line_is_read_there(self):
        lua, d, src = self._lua_mod("ue-lua-moved", "")
        p = lua.eval("panel")(2)
        p.say(1, "Welcome, brave ", "adventurer!")
        lua.execute(src)
        run = lua.eval("run")
        for _ in range(3):
            run(0.2)
        lua.eval("""function(p)  -- القطعة الثانية من السطر الأول صارت أول السطر الثاني
            local a, b = p.rows[1], p.rows[2]
            a.box.GetChildrenCount = function() return 1 end
            local w = a[2]
            w.parent, w.index = b.box, 0
            local list = { w, b[1], b[2] }
            b.box.GetChildAt = function(_, x) return list[x + 1] end
            a.box.GetChildIndex = function(_, c) return c.parent == a.box and c.index or -1 end
            a[1].text, w.text, b[1].text = "Good evening.", "Would you like ", "to rest?"
        end""")(p)
        for _ in range(3):
            run(0.2)
        self.assertEqual(self._asked(d), ["Welcome, brave adventurer!", "Good evening.", "Would you like to rest?"])

    def test_line_centred_by_the_width_of_the_english_is_centred_in_arabic(self):
        """المقدمة: «الترجمة أقرب لليسار من المنتصف». المقاسات من layout.txt على جهاز المستخدم: صندوق 3400، سطر 3181.5، حشوة
        يسار 109.5 = (3400 - 3181.5) / 2."""
        lua, d, src = self._lua_mod("ue-lua-subtitle", "Right, that's enough for one day.\tحسناً، يكفي هذا اليوم.\n")
        ps = [lua.eval("panel")(1, 3400) for _ in range(2)]
        for p, left in zip(ps, (109.5, 40)):
            p.say(1, "Right, that's enough for one da", "y.")
            p.rows[1].box.width = 3181.53
            p.rows[1].box.Slot.Padding.Left = left
        ps[1].rows[1].box.width = 900  # إزاحة ليست توسيطاً: تبقى
        lua.execute(src)
        run = lua.eval("run")
        run(0.2)
        slots = [p.rows[1].box.Slot for p in ps]
        self.assertEqual([(x.HorizontalAlignment, x.Padding.Left) for x in slots], [(2, 0), (0, 40)])
        self.assertEqual(ps[0].shown(1), "حسناً، يكفي هذا اليوم.||")
        ps[0].say(1, "Now then...")  # سطر جديد بلا ترجمة: كما وضعته اللعبة
        slots[0].Padding.Left = 1500
        run(0.2)
        self.assertEqual((slots[0].HorizontalAlignment, slots[0].Padding.Left), (0, 1500))

    def test_two_saved_sentences_with_one_beginning_wait_until_they_differ(self):
        lua, d, src = self._lua_mod("ue-lua-two", "Welcome to the town of Pilchard Bay!\tأهلاً بك في خليج السردين!\n"
                                    "Welcome to the town of Emberdale!\tأهلاً بك في وادي الجمر!\n")
        p, seen = lua.eval("panel")(1), []
        lua.execute(src)
        self._type_out(lua, p, [("Welcome to the town of Emberdale!",)], lambda: seen.append(p.shown(1).strip("|")))
        n = len("Welcome to the town of ")
        self.assertTrue(all(seen[:n]))  # أي الجملتين؟ لا يُعرف بعد
        self.assertEqual(set(seen[n:-1]), {""})
        self.assertEqual(seen[-1], "أهلاً بك في وادي الجمر!")

    def test_menu_item_that_becomes_a_longer_name_is_not_typing(self):
        lua, d, src = self._lua_mod("ue-lua-longer", "Herb\tعشبة\nHerbs\tأعشاب\nIron\tحديد\nIron Claws\tمخالب حديدية\n")
        rows, one = lua.eval("column")("Herb"), lua.eval('text("TextBlock", "Iron")')
        lua.execute(src)
        run = lua.eval("run")
        run(0.2)
        rows[1].text, one.text = "Herb", "Iron"
        run(0.004)
        rows[1].text, one.text = "Herbs", "Iron Claws"
        run(0.004)
        self.assertEqual([rows[1].text, one.text], ["أعشاب", "مخالب حديدية"])

    def test_a_pause_in_the_middle_of_a_sentence_is_not_its_end(self):
        """«I'd better be getting off to be» طُلبت ثم الجملة كاملة: اللعبة توقفت لحظة وسط الكتابة."""
        lua, d, src = self._lua_mod("ue-lua-pause", "")
        p = lua.eval("panel")(2)
        lua.execute(src)
        run, half, whole = lua.eval("run"), "I'd better be getting off to be", "I'd better be getting off to bed."
        self._type_out(lua, p, [(half,)])
        for _ in range(300):  # 1.2 ثانية
            run(0.004)
        self.assertEqual(self._asked(d), [])
        p.say(1, whole)
        for _ in range(150):
            run(0.004)
        self.assertEqual(self._asked(d), [whole])

    def test_short_wrapped_line_joins_the_line_that_continues_it(self):
        """«…out of metallic monster» و«encounters! Now, onward…» طُلبا نصّين: السطر أقصر من 40 حرفاً، والتالي يبدأ بحرف صغير."""
        lua, d, src = self._lua_mod("ue-lua-lower", "")
        p = lua.eval("panel")(2)
        p.say(1, "make the most out of metallic monster")
        p.say(2, "encounters! Now, onward!")
        lua.execute(src)
        for _ in range(3):
            lua.eval("run")(0.2)
        self.assertEqual(self._asked(d), ["make the most out of metallic monster\\vencounters! Now, onward!"])

    def test_last_word_alone_on_its_line_stays_in_its_sentence(self):
        """DRAGON QUEST VII: «Your poor mother will be worried about» طُلبت بلا كلمتها الأخيرة «you.»، لأن الكلمة القصيرة وحدها في سطر
        لا تُترجم (مثل «Lv.»). هي هنا بقية جملة، ومثلها «I?»، سواء كُتبت حرفاً حرفاً أو ظهرت الصفحة كاملة."""
        for i, (one, two) in enumerate((("Your poor mother will be worried about", "you."), ("You are a lot braver than", "I?"))):
            lua, d, src = self._lua_mod("ue-lua-last%d" % i, "")
            p = lua.eval("panel")(2)
            lua.execute(src)
            self._type_out(lua, p, [(one,), (two,)])
            for _ in range(600):
                lua.eval("run")(0.004)
            self.assertEqual(self._asked(d), [one + "\\v" + two])
        for i, two in enumerate(("you.", "villains!")):
            one = "Pit your wits against the most legendarily lethal"
            lua, d, src = self._lua_mod("ue-lua-last-page%d" % i, "")
            p = lua.eval("panel")(2)
            p.say(1, one)
            p.say(2, two)
            lua.execute(src)
            for _ in range(3):
                lua.eval("run")(0.2)
            self.assertEqual(self._asked(d), [one + "\\v" + two])

    def test_value_under_a_long_text_is_not_its_last_word(self):
        one = "The number of monsters you have defeated in this land"
        lua, d, src = self._lua_mod("ue-lua-value", "")
        p = lua.eval("panel")(2)
        p.say(1, one)
        p.say(2, "34")
        lua.execute(src)
        for _ in range(3):
            lua.eval("run")(0.2)
        self.assertEqual(self._asked(d), [one])
        self.assertEqual(p.shown(2), "34||")

    _FLEE = ("If you ever want to run away from a battle, press", "and select ‘Flee’ from the ‘Tactics’ menu.")
    _ORDERS = ("You can issue orders. Press ", " on the ‘Party’ menu to access ‘Tactics’ and", "choose how everyone fights.")

    def test_piece_left_from_the_last_page_is_not_part_of_the_new_one(self):
        """نصائح DRAGON QUEST VII (6dbb09a): «…run away from a battle, press  on the ‘Party’ menu to access ‘Tactics’ and\\vand select
        ‘Flee’…» خليط صفحتين: كُتبت الصفحة الجديدة وبقيت قطعة من القديمة ظاهرة لحظات قبل أن تخفيها اللعبة."""
        a, b, c = self._ORDERS
        for name, rows in (("known", "%s%s\\v%s\tيمكنك إصدار الأوامر\\vواختيار الأسلوب\n" % (a, b, c)), ("new", "")):
            lua, d, src = self._lua_mod("ue-lua-stale-" + name, rows)
            p = lua.eval("panel")(2)
            p.page(1, a, "", b)
            p.page(2, c)
            lua.execute(src)
            run = lua.eval("run")
            for _ in range(200):
                run(0.004)
            before = self._asked(d)
            p.rows[1][1].text, p.rows[2][1].text = self._FLEE
            for _ in range(75):  # 0.3 ثانية
                run(0.004)
            p.page(1, self._FLEE[0])
            for _ in range(300):
                run(0.004)
            self.assertEqual(self._asked(d)[len(before):], ["\\v".join(self._FLEE)], name)

    def test_rows_left_from_a_translated_page_are_not_asked(self):
        """«‘Battle Speed’ from the ‘Tactics’ menu.» طُلب وحده بعد جملته الكاملة: الصفحة تُغلق صفاً صفاً، وما بقي منها ليس نصاً جديداً."""
        one = ("To change speed, open the menu during any battle and select", "‘Battle Speed’ from the ‘Tactics’ menu.")
        lua, d, src = self._lua_mod("ue-lua-leftover", "%s\\v%s\tلتغيير السرعة\\vافتح القائمة\n" % one)
        p = lua.eval("panel")(2)
        p.page(1, one[0])
        p.page(2, "‘Battle Speed", "’ from the ‘Tactics’ menu.")
        lua.execute(src)
        run = lua.eval("run")
        for _ in range(100):
            run(0.004)
        self.assertEqual(p.shown(1), "لتغيير السرعة||")
        p.page(1)
        with open(os.path.join(d, "ar.tsv"), "a", encoding="utf-8", newline="") as f:
            f.write("Items\tالأغراض\n")  # كل ترجمة تصل تعيد مراجعة ما على الشاشة
        for _ in range(300):
            run(0.004)
        self.assertEqual(self._asked(d), [])
        p.page(1, one[0])  # والصفحة نفسها تعود
        p.page(2, "‘Battle Speed", "’ from the ‘Tactics’ menu.")
        for _ in range(100):
            run(0.004)
        self.assertEqual(p.shown(1), "لتغيير السرعة||")

    def test_last_line_in_pieces_and_quoted_name_stay_in_the_sentence(self):
        """من سجل النصائح: «equipment» و«‘Tactics» و«’ menu.» و«for quick access during fights.» طُلبت وحدها. السطر الأخير مقطّع، وعلامة
        الاقتباس بعد اسم ليست نهاية جملة."""
        for i, (one, two) in enumerate((
                ("Everything you carry falls into two categories: items and", ("equipment", ".")),
                ("Simply press the button and select ‘Equipment’ from the", ("‘Tactics", "’ menu.")),
                ("You can designate frequently used items as ‘favourites’", ("for quick access during fights.",)),
                ("Claim them all by navigating to the ‘Claim Special Rewards’", ("tab found in the ", "‘System’", " menu.")))):
            lua, d, src = self._lua_mod("ue-lua-pieces%d" % i, "")
            p = lua.eval("panel")(2)
            p.say(1, one)
            p.say(2, *two)
            lua.execute(src)
            for _ in range(200):
                lua.eval("run")(0.004)
            self.assertEqual(self._asked(d), [one + "\\v" + "".join(two)])

    def test_spaces_around_a_saved_text_do_not_ask_again(self):
        lua, d, src = self._lua_mod("ue-lua-space", "There are no Special Rewards\tلا مكافآت خاصة\n")
        w = lua.eval('text("TextBlock", "There are no Special Rewards ")')
        lua.execute(src)
        lua.eval("run")(0.2)
        self.assertEqual(w.text, "لا مكافآت خاصة")
        self.assertEqual(self._asked(d), [])

    def test_label_and_value_in_one_row_stay_two_texts(self):
        """صف قائمة فيه اسم وقيمة متجاوران ليس جملة مقطّعة: كل نص وحده، في مكانه، وبلا انتظار."""
        lua, d, src = self._lua_mod("ue-lua-label", "Attack\tهجوم\nYes\tنعم\nNo\tلا\n")
        p = lua.eval("panel")(2)
        p.say(1, "Attack", "34")
        p.say(2, "Yes", "No")
        lua.execute(src)
        lua.eval("run")(0.004)
        self.assertEqual([p.shown(1), p.shown(2)], ["هجوم|34|", "نعم|لا|"])
        p.say(1, "Medicinal herb", "x3")
        p.say(2, "HP", ":", "120")
        for _ in range(3):
            lua.eval("run")(0.2)
        self.assertEqual(sorted(self._asked(d)), ["HP", "Medicinal herb"])
        self.assertEqual(p.rows[1].box.Slot.HorizontalAlignment, 0)

    def test_text_typed_in_one_box_is_asked_when_it_is_complete(self):
        """«Adventure log successfully cr…» في عنصر واحد يكبر حرفاً حرفاً: طلب واحد."""
        lua, d, src = self._lua_mod("ue-lua-one", "")
        w = lua.eval('text("TextBlock", "")')
        lua.execute(src)
        run, whole = lua.eval("run"), "Adventure log successfully created."
        for n in range(1, len(whole) + 1):
            w.text = whole[:n]
            for _ in range(8):
                run(0.004)
        for _ in range(150):
            run(0.004)
        self.assertEqual(self._asked(d), [whole])

    def test_a_reused_address_does_not_inherit_the_old_object(self):
        """عنوان كائن حُذف يُعطى لكائن جديد: ما عُرف عن القديم (عموده وصفه) لا يُستعمل له."""
        lua, d, src = self._lua_mod("ue-lua-reuse", "Yes\tنعم\nHeal\tعلاج\n")
        rows = lua.eval("column")("Heal")
        lua.execute(src)
        run = lua.eval("run")
        run(0.004)
        self.assertEqual(rows[1].text, "علاج")
        w = rows[1]
        w.parent, w.text = None, "Yes"
        lua.eval("born")(w)
        run(0.2)
        self.assertEqual(w.text, "نعم")

    def test_layout_of_translated_texts_is_written_for_reports(self):
        """المقدمة في DRAGON QUEST VII: العربي أقرب لليسار من المنتصف، ولا شيء في التقرير يقول كيف وضعت اللعبة سطرها.
        أول نص من كل ترتيب يُكتب مع سلسلة آبائه ومحاذاتها قبل أن نغيّره، مرة واحدة."""
        lua, d, src = self._lua_mod("ue-lua-layout", "Hello there\tمرحباً بك\nHi there\tأهلاً\n")
        lua.eval("dialogue")("Hello there").parent.vis = 1  # قائمة محمّلة لا تظهر: 60 منها ملأت الملف قبل الحوار
        for s in ("Hello there", "Hi there"):
            lua.eval("dialogue")(s)
        lua.execute(src)
        lua.eval("run")(0.004)
        with open(os.path.join(d, "layout.txt"), encoding="utf-8") as f:
            t = f.read()
        self.assertEqual(t.count("Hello there") + t.count("Hi there"), 1)
        for x in ("RichTextBlock", "CanvasPanelSlot", "VerticalBox", "NicolaSizeBox", "just=0"):
            self.assertIn(x, t)

    def test_arabic_shorter_than_the_lines_leaves_the_last_rows_empty(self):
        l1, l2, l3 = "*: Well met, brave adventurer! Do you hear the voices of the", "dead floating to us upon the cold and silent desert night", "wind? Verily, I do!"
        lua, d, src = self._lua_mod("ue-lua-short", "%s\\v%s\\v%s\tأهلاً أيها المغامر الشجاع! أتسمع أصوات الموتى\\vتحملها إلينا ريح الليل؟ أنا أسمعها!\\v\n" % (l1, l2, l3))
        rows = lua.eval("column")(l1, l2, l3)
        lua.execute(src)
        run = lua.eval("run")
        run(0.004)
        run(0.06)
        self.assertEqual([rows[1].text, rows[2].text, rows[3].text.strip()],
                         ["أهلاً أيها المغامر الشجاع! أتسمع أصوات الموتى", "تحملها إلينا ريح الليل؟ أنا أسمعها!", ""])
        # رسالة تالية من سطر واحد: اللعبة تفرغ الصف الذي أفرغناه نحن أيضاً، فلا يعود أصله القديم إلى الجملة
        rows[1].text, rows[2].text, rows[3].text = "Good night!", "", ""
        for _ in range(3):
            run(0.2)
        self.assertEqual(self._asked(d), ["Good night!"])
        self.assertEqual([rows[1].text, rows[2].text, rows[3].text], ["Good night!", "", ""])

    def test_menu_rows_stay_one_text_each(self):
        lua, d, src = self._lua_mod("ue-lua-menu", "Heal\tعلاج\nHeal one ally\tعالج حليفاً\nFight\tقتال\n")  # بند من كلمات بلا نقطة ليس سطراً ملتفاً
        rows = lua.eval("column")("Heal", "Heal one ally", "Fight")
        lua.execute(src)
        lua.eval("run")(0.004)
        self.assertEqual([rows[1].text, rows[2].text, rows[3].text], ["علاج", "عالج حليفاً", "قتال"])
        self.assertFalse(os.path.exists(os.path.join(d, "missing.txt")) and
                         open(os.path.join(d, "missing.txt"), encoding="utf-8").read().strip())

    def test_arabic_line_reaches_the_right_edge_of_its_row(self):
        """جهاز المستخدم: «الحوارات تبدأ من نصف مربع الحوار». سطر الحوار مربع عرضه 600 مثبّت يساراً والإنجليزي يمتد
        خارجه؛ العربي حوذي إلى يمين الـ 600. يُمدّ إلى SizeBox الذي يحويه (1260). نص له جار في سطره لا يُمس."""
        lua, d, src = self._lua_mod("ue-lua-row", "Hello there\tمرحباً بك\n")
        line = lua.eval('dialogue("Hello there")')
        shared = lua.eval('dialogue("Hello there", 2)')  # اسم وبجانبه رقم في السطر نفسه
        english = lua.eval('dialogue("Not translated yet")')
        lua.execute(src)
        lua.eval("run")(0.004)
        self.assertEqual(line.text, "مرحباً بك")
        self.assertEqual(line.Slot.size.X, 1260)
        self.assertEqual(line.Slot.size.Y, 30)
        self.assertEqual(shared.Slot.size.X, 600)
        self.assertEqual(english.Slot.size.X, 600)  # نص لم يُعرَّب يبقى كما صممته اللعبة

    def test_arabic_font_takes_the_place_of_the_game_fonts(self):
        """خطوط اللعبة تُعرف من fonts.txt الذي تكتبه الإضافة (أرشيف اللعبة مشفّر الفهرس)، وأرشيف ‎_P‎ يضع الخط العربي
        بمساراتها. خطوط المحرك لا تُمس، ولا يُعاد البناء إن لم يتغير شيء."""
        game = os.path.join(HOME, "ue-fonts")
        paks = os.path.join(game, "Game", "Content", "Paks")
        md = os.path.join(game, "Game", "Binaries", "Win64", "Mods", "ArabizerLive")
        for d in (paks, md):
            os.makedirs(d, exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        _write(os.path.join(md, "fonts.txt"), "../../../Engine/Content/EngineFonts/Faces/RobotoBold.ufont\n"
               "../../../Game/Content/UI/Font/Rodin-DB.ufont\n../../../Game/Content/UI/Font/Rodin-B.ufont\n"
               "../../../Game/Content/UI/Font/Rodin-DB.ufont\n../../../../etc/passwd.ufont\n")
        self.assertEqual(APP.ue_live_font_faces(md), ["Game/Content/UI/Font/Rodin-B.ufont", "Game/Content/UI/Font/Rodin-DB.ufont"])
        made = []
        with mock.patch.object(APP, "ue_game_font", lambda kind, w, log=print: (made.append((kind, w)), b"FONT%d" % w)[1]):
            self.assertTrue(APP.ue_live_fonts_pak(game, md, lambda m: None))
            self.assertFalse(APP.ue_live_fonts_pak(game, md, lambda m: None))  # لا تغيير
            self.assertEqual(sorted(made), [("naskh", 600), ("naskh", 700)])
            p = APP.pak_open(os.path.join(paks, APP.UE_FONTS_PAK))
            names = sorted(APP._ue_full_name(p.get("mount"), n) for n in p["files"])
            self.assertEqual(names, ["Game/Content/UI/Font/Rodin-B.ufont", "Game/Content/UI/Font/Rodin-DB.ufont"])
            APP.lib_add_discovered({"name": "UE Fonts", "path": game, "engine": "unreal", "label": "Unreal Engine"})
            APP.lib_set(game, ue_font="cairo")  # اللاعب غيّر الخط: يُبنى من جديد
            self.assertTrue(APP.ue_live_fonts_pak(game, md, lambda m: None))
            self.assertIn(("cairo", 600), made)
            # تشغيل آخر حمّلت فيه اللعبة خطاً واحداً فقط (ثم خطاً جديداً): ما عُرف من قبل يبقى، ولا بناء بلا جديد
            _write(os.path.join(md, "fonts.txt"), "../../../Game/Content/UI/Font/Rodin-B.ufont\n")
            self.assertFalse(APP.ue_live_fonts_pak(game, md, lambda m: None))
            _write(os.path.join(md, "fonts.txt"), "../../../Game/Content/UI/Font/Plantin-Bold.ufont\n")
            self.assertTrue(APP.ue_live_fonts_pak(game, md, lambda m: None))
            p = APP.pak_open(os.path.join(paks, APP.UE_FONTS_PAK))
            self.assertEqual(len(p["files"]), 3)

    def test_font_archive_is_built_off_the_translation_loop_and_failures_are_logged(self):
        """جهاز المستخدم 5.152.0: الأرشيف لم يُبنَ والترجمة تعمل، ولا أثر للسبب: البناء كان داخل حلقة الترجمة وأخطاؤه
        مكتومة ويُعاد كل ثانية ونصف. صار في خيط خاص، يكتب نتيجته في logs/unreal_fonts.log، ويتمهل بعد الفشل."""
        import time as _t
        game = os.path.join(HOME, "ue-fonts-job")
        md = os.path.join(game, "Game", "Binaries", "Win64", "Mods", "ArabizerLive")
        for d in (os.path.join(game, "Game", "Content", "Paks"), md):
            os.makedirs(d, exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        _write(os.path.join(md, "fonts.txt"), "../../../Game/Content/UI/Font/Rodin-DB.ufont\n")
        log = os.path.join(APP.CACHE_DIR, "logs", "unreal_fonts.log")
        if os.path.exists(log):
            os.remove(log)
        calls = []

        def boom(kind, w, log=print):
            calls.append(w)
            raise ImportError("No module named 'fontTools'")
        APP._UE_FONTS_JOBS.clear()
        with mock.patch.object(APP, "ue_game_font", boom):
            t0 = _t.time()
            self.assertTrue(APP.ue_live_fonts_kick(game, md))
            self.assertLess(_t.time() - t0, 0.5)  # لا ينتظر البناء
            for _ in range(100):
                if APP._UE_FONTS_JOBS.get(game, {}).get("running") is False:
                    break
                _t.sleep(0.02)
            self.assertFalse(APP.ue_live_fonts_kick(game, md))  # فشل للتو: يتمهل، لا يعيد كل دورة
            self.assertEqual(len(calls), 1)
        text = open(log, encoding="utf-8").read()
        self.assertIn("fontTools", text)
        self.assertIn("ue-fonts-job", text)
        APP._UE_FONTS_JOBS.clear()
        with mock.patch.object(APP, "ue_game_font", lambda kind, w, log=print: b"F"):
            self.assertTrue(APP.ue_live_fonts_kick(game, md))
            for _ in range(100):
                if APP._UE_FONTS_JOBS.get(game, {}).get("running") is False:
                    break
                _t.sleep(0.02)
            self.assertTrue(os.path.isfile(os.path.join(game, "Game", "Content", "Paks", APP.UE_FONTS_PAK)))
            self.assertFalse(APP.ue_live_fonts_kick(game, md))  # مبني ولم يتغير شيء
        self.assertIn("Noto Naskh", open(log, encoding="utf-8").read())

    def test_replacement_font_keeps_the_game_layout(self):
        """جهاز المستخدم: خط النسخ بصندوقه الحقيقي (ضعف السطر) مدّد صفوف الواجهة فانقص النص؛ بصندوق = السطر رجعت."""
        try:
            from fontTools.fontBuilder import FontBuilder
            from fontTools.pens.ttGlyphPen import TTGlyphPen
        except ImportError:
            self.skipTest("fontTools غير مثبت")
        fb = FontBuilder(1000, isTTF=True)
        fb.setupGlyphOrder([".notdef", "alef", "tall"])
        fb.setupCharacterMap({0x627: "alef", 0x41: "tall"})
        glyphs = {}
        for name, top, bottom in ((".notdef", 0, 0), ("alef", 700, 0), ("tall", 1900, -600)):
            pen = TTGlyphPen(None)
            if top:
                pen.moveTo((0, bottom)); pen.lineTo((100, bottom)); pen.lineTo((100, top)); pen.lineTo((0, top)); pen.closePath()
            glyphs[name] = pen.glyph()
        fb.setupGlyf(glyphs)
        fb.setupHorizontalMetrics({n: (200, 0) for n in glyphs})
        fb.setupHorizontalHeader(ascent=1300, descent=-600)
        fb.setupOS2(sTypoAscender=1300, sTypoDescender=-600, usWinAscent=1300, usWinDescent=600)
        fb.setupNameTable({"familyName": "T", "styleName": "R"})
        fb.setupPost()
        f = APP.ue_game_font_tune(fb.font, 950, 80)
        a, d = round(0.88 * 950), round(0.30 * 950)
        self.assertEqual((f["head"].unitsPerEm, f["hhea"].ascent, f["hhea"].descent), (950, a, -d))
        self.assertEqual((f["head"].yMax, f["head"].yMin), (a, -d))  # لا صندوق الحرف الطويل (1980)
        self.assertEqual(f["glyf"]["alef"].yMax, 780)  # خط الكتابة مرفوع 80
        import io
        buf = io.BytesIO()
        f.save(buf)
        from fontTools.ttLib import TTFont
        g = TTFont(io.BytesIO(buf.getvalue()))
        self.assertEqual((g["head"].yMax, g["head"].yMin), (a, -d))  # يبقى بعد الحفظ

    def test_game_stopped_by_an_older_ue4ss_profile_gets_one_more_try(self):
        game = os.path.join(HOME, "ue-retry")
        os.makedirs(game, exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        APP.lib_add_discovered({"name": "UE Retry", "path": game, "engine": "unreal", "label": "Unreal Engine"})
        APP.lib_set(game, ue4ss_crash=123.0)
        self.assertEqual((APP.lib_get(game) or {}).get("ue4ss_crash"), 123.0)
        logs = []
        self.assertFalse(APP.install_unreal_live({"root": game}, logs.append))  # لا نسخة ويندوز هنا، لكن العلامة مُسحت
        self.assertFalse((APP.lib_get(game) or {}).get("ue4ss_crash"))
        APP.lib_set(game, ue4ss_crash=456.0, ue4ss_profile=APP.UE4SS_PROFILE_VER)  # توقفت بالإعداد الحالي: تبقى موقوفة
        APP.install_unreal_live({"root": game}, logs.append)
        self.assertEqual((APP.lib_get(game) or {}).get("ue4ss_crash"), 456.0)

    def test_ue4ss_crash_seen_in_the_launch_log(self):
        """DRAGON QUEST III على جهاز المستخدم (ماك، Wine): تتوقف مع إضافة الترجمة وتفتح بلاها، لكنها لا تكتب مجلد
        Saved/Crashes في أي مكان، فلم يوقف الحارس الإضافة وبقيت تتوقف كل مرة. دليل آخر: سجل التشغيل نفسه يذكر
        أن اللعبة شغّلت CrashReportClient.exe (نافذة تقرير الأعطال)."""
        import time as _t
        game = os.path.join(HOME, "Games", "Steam", "DQ3 Remake")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        os.makedirs(os.path.join(b, "Mods", "ArabizerLive", "Scripts"), exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        for n in ("DQ3.exe", "UE4SS.dll", "dwmapi.dll"):
            _write(os.path.join(b, n), "x")
        lua = os.path.join(b, "Mods", "ArabizerLive", "Scripts", "main.lua")
        _write(lua, "--")
        os.utime(lua, (_t.time() - 100, _t.time() - 100))
        logs = os.path.join(APP.CACHE_DIR, "logs")
        os.makedirs(logs, exist_ok=True)
        own = os.path.join(logs, "builtin_%s.log" % re.sub(r"\W+", "_", "DQ3 Remake"))
        sw = os.path.join(logs, "steamwin.log")
        for f in (own, sw):
            self.addCleanup(lambda f=f: os.path.exists(f) and os.remove(f))
        line = '02c4:trace:loaddll:build_module Loaded L"Z:\\x\\%s\\Engine\\Binaries\\Win64\\CrashReportClient.exe"\n'
        _write(own, "info:  Game: DQ3.exe\n")
        _write(sw, line % "Other Game")  # لعبة أخرى توقفت في سجل ستيم المشترك
        self.assertFalse(APP.ue_live_crash_guard(game))
        _write(own, "info:  Game: DQ3.exe\n" + line % "DQ3 Remake")  # سجلها الخاص (تشغيل مباشر): كله لها
        os.utime(own, (_t.time() - 500, _t.time() - 500))  # قبل تثبيت الإضافة: لا يُحسب
        self.assertFalse(APP.ue_live_crash_guard(game))
        os.utime(own, None)
        self.assertTrue(APP.ue_live_crash_guard(game))
        self.assertTrue(os.path.isfile(os.path.join(b, "dwmapi.dll.arabizer-off")))
        os.replace(os.path.join(b, "dwmapi.dll.arabizer-off"), os.path.join(b, "dwmapi.dll"))
        _write(own, "info:  Game: DQ3.exe\n")
        # سجل ستيم مشترك وبلا توقيت: التوقف يُحسب لهذه اللعبة فقط بعد علامة تشغيلها، والعلامة تحمل وقتها.
        # جهاز المستخدم 5.151.3: توقفان قديمان بقيا في ذيل السجل، فأوقف الحارس الإضافة في كل تشغيل بعد تثبيتها من جديد.
        now = int(_t.time())
        crash = "info:  Game: CrashReportClient.exe\n"
        _write(sw, "[arabizer] applaunch 1 Other Game @%d\n" % now + crash + "[arabizer] applaunch 2 DQ3 Remake @%d\n" % now)
        self.assertFalse(APP.ue_live_crash_guard(game))
        _write(sw, "[arabizer] applaunch 2 DQ3 Remake @%d\n" % (now - 500) + crash
               + "[arabizer] applaunch 2 DQ3 Remake @%d\ninfo:  fine\n" % now)
        self.assertFalse(APP.ue_live_crash_guard(game))  # التوقف قبل تثبيت الإضافة الحالي
        _write(sw, "[arabizer] applaunch 2 DQ3 Remake\n" + crash)
        self.assertFalse(APP.ue_live_crash_guard(game))  # علامة 5.151.3 بلا وقت: لا يُعرف متى
        _write(sw, "[arabizer] applaunch 2 DQ3 Remake @%d\n" % now + crash)
        self.assertTrue(APP.ue_live_crash_guard(game))
        # طلب المستخدم 2026-12-26: ترجمة الشاشة لا تُفعَّل تلقائياً؛ يشغّلها اللاعب من زرها
        self.assertFalse((APP.lib_get(game) or {}).get("screen_tr"))
        self.assertTrue(os.path.isfile(os.path.join(b, "dwmapi.dll.arabizer-off")))
        os.replace(os.path.join(b, "dwmapi.dll.arabizer-off"), os.path.join(b, "dwmapi.dll"))
        os.remove(sw)
        _write(own, "info:  Game: DQ3.exe\ninfo:  Game: CrashReportClient.exe\n")  # تشغيل مباشر: سجل اللعبة نفسها
        self.assertTrue(APP.ue_live_crash_guard(game))

    def test_crash_after_healthy_play_keeps_the_plugin(self):
        """جهاز المستخدم (5.156.0، DRAGON QUEST III): لعب 6 دقائق بالعربي ثم خرج من قائمة اللعبة. اللعبة توقفت وهي تُغلق
        (CrashReportClient.exe)، فأوقف الحارس الإضافة وفتحت اللعبة بعدها بالإنجليزي. الحارس لتوقف عند البدء: لعبة
        عملت مع الإضافة دقيقة أو أكثر ليست معطّلة بسببها."""
        import time as _t
        game = os.path.join(HOME, "Games", "Steam", "DQ3 Quit")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        mod = os.path.join(b, "Mods", "ArabizerLive")
        os.makedirs(os.path.join(mod, "Scripts"), exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        for n in ("DQ3.exe", "UE4SS.dll", "dwmapi.dll"):
            _write(os.path.join(b, n), "x")
        now = int(_t.time())
        lua = os.path.join(mod, "Scripts", "main.lua")
        _write(lua, "--")
        os.utime(lua, (now - 4000, now - 4000))
        logs = os.path.join(APP.CACHE_DIR, "logs")
        os.makedirs(logs, exist_ok=True)
        sw = os.path.join(logs, "steamwin.log")
        self.addCleanup(lambda: os.path.exists(sw) and os.remove(sw))
        launch = now - 400
        _write(sw, "[arabizer] applaunch 2 DQ3 Quit @%d\ninfo:  Game: CrashReportClient.exe\n" % launch)
        ulog, miss = os.path.join(b, "UE4SS.log"), os.path.join(mod, "missing.txt")
        _write(ulog, "[Lua] [ArabizerLive] ready\n")
        _write(miss, "If you stop adventuring now…\n")
        os.utime(ulog, (launch + 30, launch + 30))  # الإضافة حُمّلت بعد التشغيل بثوانٍ
        os.utime(miss, (launch + 350, launch + 350))  # وما زالت تعمل بعد 6 دقائق
        self.assertFalse(APP.ue_live_crash_guard(game))
        self.assertTrue(os.path.isfile(os.path.join(b, "dwmapi.dll")))
        # ما أوقفه 5.156.0 خطأً على جهاز المستخدم يعود وحده: «إعادة التعريب» ترفض تثبيت إضافة «أوقفت اللعبة من قبل»
        APP.lib_save(APP.lib_load() + [{"path": game, "name": "DQ3 Quit", "engine": "unreal"}])
        self.addCleanup(APP.lib_remove, game)
        os.replace(os.path.join(b, "dwmapi.dll"), os.path.join(b, "dwmapi.dll.arabizer-off"))
        APP.lib_set(game, ue4ss_crash=float(now - 10))
        self.assertFalse(APP.ue_live_crash_guard(game))
        self.assertTrue(os.path.isfile(os.path.join(b, "dwmapi.dll")))
        self.assertFalse((APP.lib_get(game) or {}).get("ue4ss_crash"))
        # أوقفها اللاعب بيده: تبقى موقوفة
        os.replace(os.path.join(b, "dwmapi.dll"), os.path.join(b, "dwmapi.dll.arabizer-off"))
        APP.lib_set(game, ue4ss_crash=float(now - 10), ue4ss_off="user")
        self.assertFalse(APP.ue_live_crash_guard(game))
        self.assertFalse(os.path.isfile(os.path.join(b, "dwmapi.dll")))
        os.replace(os.path.join(b, "dwmapi.dll.arabizer-off"), os.path.join(b, "dwmapi.dll"))
        APP.lib_set(game, ue4ss_crash=None, ue4ss_off=None)
        # توقف عند البدء: الإضافة حُمّلت ثم لا أثر لها بعد ثوانٍ
        os.utime(miss, (launch + 35, launch + 35))
        self.assertTrue(APP.ue_live_crash_guard(game))
        os.replace(os.path.join(b, "dwmapi.dll.arabizer-off"), os.path.join(b, "dwmapi.dll"))
        # تشغيلة أحدث توقفت قبل أن تُحمَّل الإضافة: آثار التشغيلة السليمة القديمة لا تبرّئها
        os.utime(miss, (launch + 350, launch + 350))
        _write(sw, "[arabizer] applaunch 2 DQ3 Quit @%d\ninfo:  Game: CrashReportClient.exe\n" % (now - 20))
        self.assertTrue(APP.ue_live_crash_guard(game))
        # وما أُوقف لتوقف بدء حقيقي لا يعود
        self.assertFalse(APP.ue_live_crash_guard(game))
        self.assertFalse(os.path.isfile(os.path.join(b, "dwmapi.dll")))
        self.assertTrue((APP.lib_get(game) or {}).get("ue4ss_crash"))

    def test_graphics_crash_or_later_good_run_does_not_stop_the_plugin(self):
        """جهاز المستخدم (تقرير 2026-12-29): DRAGON QUEST I & II توقفت بعد دقيقتين لأن بطاقة الرسوميات فُقدت مع DXVK،
        وDRAGON QUEST III توقفت عند إغلاقها بعد 6 دقائق ثم فُتحت بعدها مرة قصيرة سليمة محت آثار الأولى. في الحالتين
        أوقف الحارس إضافة الترجمة فبقيت اللعبة إنجليزية."""
        import time as _t
        game = os.path.join(HOME, "Games", "Steam", "DQ12")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        mod = os.path.join(b, "Mods", "ArabizerLive")
        os.makedirs(os.path.join(mod, "Scripts"), exist_ok=True)
        self.addCleanup(shutil.rmtree, game, True)
        for n in ("DQ12.exe", "UE4SS.dll", "dwmapi.dll"):
            _write(os.path.join(b, n), "x")
        now = int(_t.time())
        lua, ulog, miss = (os.path.join(mod, "Scripts", "main.lua"), os.path.join(b, "UE4SS.log"),
                           os.path.join(mod, "missing.txt"))
        for fp, t in ((lua, now - 9000), (ulog, now - 4970), (miss, now - 4911)):  # أثر الإضافة 59 ثانية فقط
            _write(fp, "x")
            os.utime(fp, (t, t))
        logs = os.path.join(APP.CACHE_DIR, "logs")
        os.makedirs(logs, exist_ok=True)
        sw = os.path.join(logs, "steamwin.log")
        self.addCleanup(lambda: os.path.exists(sw) and os.remove(sw))
        mark, crash = "[arabizer] applaunch 2 DQ12 @%d\n", "info:  Game: CrashReportClient.exe\n"
        lost = "err:   DxvkSubmissionQueue: Command submission failed: VK_ERROR_DEVICE_LOST\n"
        proxy = os.path.join(b, "dwmapi.dll")
        APP.lib_save(APP.lib_load() + [{"path": game, "name": "DQ12", "engine": "unreal"}])
        self.addCleanup(APP.lib_remove, game)

        def stopped():
            if os.path.isfile(proxy):
                os.replace(proxy, proxy + ".arabizer-off")
            APP.lib_set(game, ue4ss_crash=float(now - 4000))
            os.utime(lua, (now - 1000, now - 1000))  # «إعادة التعريب» بعد الإيقاف تكتب الإضافة من جديد
        # الرسوميات فُقدت
        _write(sw, mark % (now - 5000) + lost + crash)
        self.assertFalse(APP.ue_live_crash_guard(game))
        stopped()  # وما أوقفه الإصدار السابق يعود، ولو طال السجل بعدها
        _write(sw, mark % (now - 5000) + lost + crash + "[arabizer] applaunch 3 Other @%d\n" % (now - 100) + "info: x\n" * 200000)
        self.assertFalse(APP.ue_live_crash_guard(game))
        self.assertTrue(os.path.isfile(proxy))
        self.assertFalse((APP.lib_get(game) or {}).get("ue4ss_crash"))
        os.utime(lua, (now - 9000, now - 9000))
        # توقفت مرة، ثم حُمّلت الإضافة في تشغيلة بعدها بلا توقف: لا تمنع اللعبة من العمل
        _write(sw, mark % (now - 8000) + crash + mark % (now - 5000) + "info:  fine\n")
        self.assertFalse(APP.ue_live_crash_guard(game))
        stopped()
        self.assertFalse(APP.ue_live_crash_guard(game))
        self.assertTrue(os.path.isfile(proxy))
        os.utime(lua, (now - 9000, now - 9000))
        # فقد الرسوميات في تشغيلة سابقة لا يبرّئ توقف بدء بعدها، ولا توقفان متتاليان
        _write(sw, mark % (now - 8000) + lost + crash + mark % (now - 5000) + crash)
        self.assertTrue(APP.ue_live_crash_guard(game))
        os.replace(proxy + ".arabizer-off", proxy)
        # التشغيلة التالية بدأت ولم تُحمَّل الإضافة فيها: لا تبرّئ
        _write(sw, mark % (now - 4980) + crash + mark % (now - 100))
        self.assertTrue(APP.ue_live_crash_guard(game))

    def test_ue4ss_crash_in_proton_appdata(self):
        """ستيم دك: تقرير التوقف داخل مجلد Proton باسم مشروع مختلف عن مجلد اللعبة."""
        import time as _t
        lib = os.path.join(HOME, "sd2", "steamapps")
        game = os.path.join(lib, "common", "DQ3")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        os.makedirs(os.path.join(b, "Mods", "ArabizerLive", "Scripts"), exist_ok=True)
        for f in ("DQIIIHD2DRemake.exe", "UE4SS.dll", "dwmapi.dll"):
            _write(os.path.join(b, f), "x")
        _write(os.path.join(b, "Mods", "ArabizerLive", "Scripts", "main.lua"), "--")
        _write(os.path.join(lib, "appmanifest_2701660.acf"), '"AppState"\n{\n\t"installdir"\t\t"DQ3"\n}\n')
        pfx = os.path.join(lib, "compatdata", "2701660", "pfx")
        cd = os.path.join(pfx, "drive_c", "users", "steamuser", "AppData", "Local", "DQIIIHD2DRemake",
                          "Saved", "Crashes", "UECC-Windows-1")
        os.makedirs(cd, exist_ok=True)
        _write(os.path.join(pfx, "user.reg"), "WINE REGISTRY Version 2\n")
        os.utime(cd, (_t.time() + 10, _t.time() + 10))
        old = APP.IS_LINUX
        APP.IS_LINUX = True
        try:
            self.assertTrue(APP.ue_live_active(game))
            self.assertTrue(APP.ue_live_crash_guard(game))
            self.assertFalse(APP.ue_live_active(game))
        finally:
            APP.IS_LINUX = old

    def test_reg_text(self):
        reg = ('WINE REGISTRY Version 2\n;; All keys relative to \\\\User\\\\S-1-5-21\n\n#arch=win64\n\n'
               '[Control Panel\\\\Desktop] 1733400000\n"FontSmoothing"="2"\n\n'
               '[Software\\\\Wine\\\\DllOverrides] 1733400000\n#time=1db4\n"atl"="native,builtin"\n'
               '"dwmapi"="builtin"\n\n[Software\\\\Wine\\\\Fonts] 1733400000\n"x"="y"\n')
        t, ch = APP.reg_add_dll_overrides(reg, ["dwmapi", "winhttp"])
        self.assertTrue(ch)
        sec = t.split("[Software\\\\Wine\\\\DllOverrides]")[1].split("\n[")[0]
        self.assertIn('"dwmapi"="native,builtin"', sec)
        self.assertIn('"winhttp"="native,builtin"', sec)
        self.assertIn('"atl"="native,builtin"', sec)
        self.assertNotIn('"dwmapi"="builtin"', t)
        self.assertIn('[Software\\\\Wine\\\\Fonts] 1733400000\n"x"="y"', t)
        t2, ch2 = APP.reg_add_dll_overrides(t, ["dwmapi"])
        self.assertFalse(ch2)
        self.assertEqual(t2, t)
        t3, ch3 = APP.reg_add_dll_overrides('WINE REGISTRY Version 2\n\n[A] 1\n"k"="v"\n', ["dwmapi"])
        self.assertTrue(ch3)
        self.assertIn('[Software\\\\Wine\\\\DllOverrides]', t3)
        self.assertTrue(t3.rstrip().endswith('"dwmapi"="native,builtin"'))

    def test_prefix_on_sd_card_library(self):
        lib = os.path.join(HOME, "sdcard", "steamapps")
        game = os.path.join(lib, "common", "DRAGON QUEST III HD-2D Remake")
        b = os.path.join(game, "Game", "Binaries", "Win64")
        os.makedirs(b, exist_ok=True)
        _write(os.path.join(b, "DQIIIHD2DR-Win64-Shipping.exe"), "x")
        _write(os.path.join(b, "UE4SS.dll"), "x")
        _write(os.path.join(b, "dwmapi.dll"), "x")
        _write(os.path.join(lib, "appmanifest_2701660.acf"),
               '"AppState"\n{\n\t"appid"\t\t"2701660"\n\t"installdir"\t\t"DRAGON QUEST III HD-2D Remake"\n}\n')
        self.assertEqual(APP.steam_appid_for(game), "2701660")
        self.assertEqual(APP.proton_overrides_for(game), ["dwmapi"])
        old = APP.IS_LINUX
        APP.IS_LINUX = True
        try:
            self.assertIsNone(APP.proton_dll_override(game, ["dwmapi"], lambda m: None))  # لم تُشغَّل بعد
            pfx = os.path.join(lib, "compatdata", "2701660", "pfx")
            os.makedirs(pfx, exist_ok=True)
            _write(os.path.join(pfx, "user.reg"), "WINE REGISTRY Version 2\n\n[Software\\\\Wine\\\\DllOverrides] 1\n")
            self.assertTrue(APP.proton_dll_override(game, ["dwmapi"], lambda m: None))
            with open(os.path.join(pfx, "user.reg"), encoding="utf-8") as f:
                self.assertIn('"dwmapi"="native,builtin"', f.read())
        finally:
            APP.IS_LINUX = old


class GameTermsOneSpelling(unittest.TestCase):
    """تقرير Niplheim's Hunter (5.150.3، «جزء من النص لا يعرب»): اسم المكان «Noble Bird Bar» مترجم وحده «بار الطيور
    نبيل»، وفي الحوار «[Noble الطيور Bar]» و«شريط الطيور النبيل» و«الحانة النبيل الطيور»: المترجم يخمّنه في كل جملة.
    مصطلح اللعبة (نص قائم بذاته بحروف كبيرة يرد داخل جمل) يُثبَّت بترجمته هو في كل جملة."""
    SRC = ["Noble Bird Bar", "Frost Bear", "Magma Golem", "Options", "Save Game", "Azel", "Blue Potion",
           "The sign says this place's called the \\c[1][Noble Bird Bar]\\c[0].",
           "We should head to this Noble Bird Bar.", "Hunt Frost Bear was added!", "A noble bird sat at the bar."]

    def test_terms_are_titles_used_inside_sentences(self):
        self.assertEqual(APP.game_terms(self.SRC), ["Noble Bird Bar", "Frost Bear"])
        self.assertEqual(APP.game_terms(["Save Game", "Please Save Game now"]), ["Save Game"])
        self.assertEqual(APP.game_terms(["Noble Bird Bar", "nothing here"]), [])

    def test_term_is_written_its_own_way_in_every_sentence(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        proj = APP.Project()
        proj.files = [{"path": root, "root": root, "handler": None,
                       "entries": [(str(i), k) for i, k in enumerate(self.SRC)]}]
        proj.memory = {"Noble Bird Bar": "بار الطيور نبيل",
                       self.SRC[7]: "تقول اللافتة أن هذا المكان يسمى \\c[1][Noble الطيور Bar]\\c[0].",
                       self.SRC[8]: "يجب أن نتوجه إلى شريط الطيور النبيل هذا.",
                       self.SRC[10]: "جلس طائر نبيل عند الحانة.", "Options": "خيارات"}
        cfg = {"provider": "google", "auto_names": True}
        echo = lambda tr, q: "\n".join("ع " + x for x in q.split("\n"))  # noqa: E731
        with mock.patch.object(APP, "transliterate_names", lambda names, cfg_: {}), \
                mock.patch.object(APP, "_local_ctx_model", lambda: ""), \
                mock.patch.object(APP.Translator, "_google", echo):
            pairs = APP.ensure_names({"root": root, "engine": "wolf"}, proj, cfg)
            self.assertIn(["Noble Bird Bar", "بار الطيور نبيل"], pairs)
            self.assertIn("Frost Bear", [a for a, _ in pairs])  # لم يكن مترجماً: تُرجم وحده ثم ثُبّت
            self.assertEqual(proj.memory["Noble Bird Bar"], "بار الطيور نبيل")
            self.assertNotIn(self.SRC[7], proj.memory)  # الجمل التي تذكره تُعاد
            self.assertNotIn(self.SRC[8], proj.memory)
            self.assertIn(self.SRC[10], proj.memory)  # «noble bird» بحروف صغيرة: جملة أخرى
            out, errs = APP.make_translator(cfg, root).translate([self.SRC[7], self.SRC[8], self.SRC[9]])
        self.assertEqual(errs, [])
        self.assertIn("\\c[1][بار الطيور نبيل]\\c[0]", out[self.SRC[7]])
        self.assertIn("بار الطيور نبيل", out[self.SRC[8]])
        self.assertIn(dict(pairs)["Frost Bear"], out[self.SRC[9]])
        n = len(APP.names_load(root))
        APP.ensure_names({"root": root, "engine": "wolf"}, proj, cfg)
        self.assertEqual(len(APP.names_load(root)), n)  # مرة واحدة


class RenpyFontGroupDialogue(unittest.TestCase):
    """تقرير My Futa Family (Ren'Py 8.2.3، «مشكلة في الترتيب»): خط الحوار FontGroup (NotoSans للاتينية والمسافة،
    وغيره للباقي)، فيقطّع Ren'Py الجملة العربية كلمةً كلمة ويرتّب كل قطعة وحدها: كلمات مقلوبة الترتيب بلا مسافات."""

    def _patched(self):
        import textwrap
        import types
        src = APP.RENPY_SCRIPT
        code = textwrap.dedent(src[src.rindex("\n", 0, src.index("# <fontgroup>")) + 1:src.index("# </fontgroup>")])

        class FontGroup(object):
            def segment(self, s):  # كما في Ren'Py: قطعة لكل تغيّر خط
                mark, old = 0, None
                for pos, c in enumerate(s):
                    f = "Noto.ttf" if ord(c) < 0x80 else "DejaVu.ttf"
                    if f != old:
                        if pos:
                            yield old, s[mark:pos]
                        old, mark = f, pos
                if old is not None:
                    yield old, s[mark:]
        font = types.ModuleType("renpy.text.font")
        font.FontGroup = FontGroup
        renpy = types.ModuleType("renpy")
        renpy.text = types.ModuleType("renpy.text")
        renpy.text.font = font
        notes = []
        ns = {"_AR_AR": re.compile(u"[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]"), "_AR_FONT": "arabizer_font.ttf",
              "_ar_diag": notes.append}
        with mock.patch.dict(sys.modules, {"renpy": renpy, "renpy.text": renpy.text, "renpy.text.font": font}):
            exec(code, ns)
            ns["_ar_fontgroup_whole"]()  # مرتان: لا يُلفّ فوق نفسه
        self.assertEqual(notes, [])
        return FontGroup()

    def test_arabic_sentence_is_one_piece(self):
        g = self._patched()
        self.assertEqual(len(list(type(g).__dict__["segment"](g, "x"))), 1)
        ar = "أحسنت، الصافرة A!"
        self.assertEqual(list(g.segment(ar)), [("arabizer_font.ttf", ar)])
        self.assertEqual(list(g.segment("Well done é")), [("Noto.ttf", "Well done "), ("DejaVu.ttf", "é")])
        self.assertEqual(list(g.segment("")), [])


class TwineImageMarkup(unittest.TestCase):
    """تقرير New Life Project (SugarCube): «مشكلة في عرض الفيديو أو الصور» — ظهر «[[img/startParty.webp]صورة]» نصاً
    مكان الصورة، لأن كلمة img ومسار الملف في ‎[img[…]]‎ تُرجما كأنهما كلام."""

    def test_image_markup_is_never_text(self):
        for mark in ("[img[img/startParty.webp]]", "[img[Party night|img/start party.webp]]",
                     "[<img[img/a.png][Next room]]", "[>IMG[img/a.png][Next][$seen to true]]"):
            src = "Something feels very strange.\n\n%s\n\nEverything went black.." % mark
            segs = APP.twine_segments(src)
            items = APP._segs_items(segs)
            self.assertEqual(items, ["Something feels very strange.", "Everything went black.."], mark)
            self.assertEqual(APP._segs_join(segs, ["شيء غريب.", "اسودّ كل شيء.."]),
                             "شيء غريب.\n\n%s\n\nاسودّ كل شيء.." % mark)

    def test_links_still_translate(self):
        items = APP._segs_items(APP.twine_segments("Go [[to the party|Party]] now [img]"))
        self.assertIn("to the party", " ".join(items))


class RenpyNamesInDialogue(unittest.TestCase):
    """تقرير Best Mom: «أسماء الشخصيات لا تتعرب بالحوار» — الجملة «زوجها [ava]…» تُترجم والمتغير يبقى، ثم يضع
    Ren'Py قيمته «Ava» بحروفها وسط العربية. الإضافة تضع الاسم مكتوباً بالعربية مكان المتغير.
    5.150.2 أخذ «ترجمة» الاسم من الترجمات المحفوظة، وفيها Jasper ← «أمي» من النموذج المحلي، فصارت كل الشخصيات
    «أمي». الاسم يأتي فقط من خدمة الأسماء في البرنامج (تتحقق أن العربي كتابةٌ للاسم نفسه)، ويُحفظ بمفتاح خاص."""

    def _names(self, store, known, live=None):
        import textwrap
        import types
        src = APP.RENPY_SCRIPT
        code = textwrap.dedent(src[src.rindex("\n", 0, src.index("# <names>")) + 1:src.index("# </names>")])
        asked, saved = [], []

        def _name_live(v):
            asked.append(v)
            return (live or {}).get(v)
        is_ar = lambda t: any(u"\u0600" <= ch <= u"\u06ff" for ch in t)  # noqa: E731
        ns = {"_ar_re": re, "_ar_text": str, "_ar_map": dict(known), "_ar_name_live": _name_live,
              "_ar_lock": threading.Lock(), "_ar_save": lambda: saved.append(1), "_ar_is_ar": is_ar,
              "_ar_ui_ok": lambda t: (len(t.strip()) >= 2 and not is_ar(t) and any(c.isalpha() for c in t)
                                      and not ("/" in t and " " not in t)),
              "renpy": types.SimpleNamespace(store=types.SimpleNamespace(**store))}
        exec(code, ns)
        return ns["_ar_names"], asked, ns["_ar_map"]

    def test_name_comes_from_the_name_service_not_saved_translations(self):
        import types
        fn, asked, amap = self._names({"ava": "Ava", "mc": types.SimpleNamespace(name="Tyler"), "day": 3,
                                       "path": "images/a.png", "jasper": "Jasper"},
                                      {"Ava": "أنتَ مُحَقّقٌ.", "Jasper": "أمي", "\x02Tyler": "تايلر", "\x01Ava": "افا"},
                                      live={"Ava": "آفا", "Jasper": "جاسبر"})
        self.assertEqual(fn("زوجها [ava] و[mc] و[jasper]"), "زوجها آفا وتايلر وجاسبر")
        self.assertEqual(asked, ["Ava", "Jasper"])  # المحفوظ بمفتاح الأسماء لا يُسأل عنه
        self.assertEqual((amap["Ava"], amap["Jasper"], amap["\x02Ava"]), ("آفا", "جاسبر", "آفا"))  # لوحة الاسم تُصحَّح
        self.assertEqual(fn("[ava] مع [jasper]"), "آفا مع جاسبر")
        self.assertEqual(asked, ["Ava", "Jasper"])
        self.assertEqual(fn("اليوم [day] في [[ava] و[missing] و[path] و[ava!u]"),
                         "اليوم [day] في [[ava] و[missing] و[path] و[ava!u]")

    def test_unknown_name_stays_as_typed_and_is_asked_once(self):
        fn, asked, amap = self._names({"mom": "Sara", "son": "Zed"}, {"Zed": "أمي"}, live={"Sara": "سَارة"})
        self.assertEqual(fn("هذه [mom] مع [son]"), "هذه سارة مع [son]")
        self.assertEqual(fn("[son] هنا"), "[son] هنا")
        self.assertEqual(asked, ["Sara", "Zed"])
        self.assertEqual(amap["Zed"], "أمي")  # لا نمسّ ما لم نتحقق منه

    def test_values_that_would_break_the_line_stay(self):
        fn, asked, _m = self._names({"a": "{b}Ava{/b}", "b": "x" * 60, "c": "آفا", "d": "Ava"}, {},
                                    live={"Ava": "[آفا]"})
        self.assertEqual(fn("[a] [b] [c] [d]"), "[a] [b] [c] [d]")


class NameWrittenInArabic(unittest.TestCase):
    """خدمة الأسماء: العربي يُقبل اسماً فقط إن كان كتابةً للحروف نفسها (Jasper ← جاسبر، لا «أمي»)."""

    def test_same_sounds(self):
        ok = APP.name_tr_plausible
        for en, ar in (("Jasper", "جاسبر"), ("Ava", "آفا"), ("Ed", "إد"), ("Tyler", "تايلر"), ("Bella", "بيلا"),
                       ("Michael", "مايكل"), ("Victoria", "فيكتوريا"), ("Xander", "زاندر"), ("Sasha", "ساشا"),
                       ("Dimitri", "ديميتري"), ("Rich", "ريتش"), ("Yui", "يوي"), ("Josephine", "جوزفين")):
            self.assertTrue(ok(en, ar), (en, ar))
        for en, ar in (("Jasper", "أمي"), ("Ed", "أمي"), ("Ava", "أنت محقق"), ("Tyler", "أخبرني"), ("Mom", "Mom"),
                       ("Bella", "جميلة"), ("Rich", "غني")):
            self.assertFalse(ok(en, ar), (en, ar))

    def test_service_asks_alone_and_checks(self):
        calls = []

        class T(object):
            provider, source_lang, glossary = "google", "en", []

        srv = APP.LiveServer(lambda: T())
        answers = {"Jasper": "يشب", "Mr. Jasper": "السيد جاسبر", "Hope": "الأمل", "Mr. Hope": "السيد الأمل",
                   "Bella": "بيلا"}  # ما يعيده Google فعلاً: الاسم وحده قد يُترجم بمعناه
        with mock.patch.object(APP.Translator, "_google", lambda tr, q: (calls.append(q), answers[q])[1]):
            self.assertEqual(srv.name("Jasper"), "جاسبر")
            self.assertEqual(srv.name("Jasper"), "جاسبر")
            self.assertEqual(srv.name("Bella"), "بيلا")
            self.assertIsNone(srv.name("Hope"))  # تُرجم معناه في الحالتين: يبقى كما كتبته اللعبة
            self.assertIsNone(srv.name("Hope"))
            self.assertIsNone(srv.name("two words here now"))
            self.assertEqual(srv.name("Mom"), "ماما")  # صلة القرابة من قاموسها
        self.assertEqual(calls, ["Jasper", "Mr. Jasper", "Bella", "Hope", "Mr. Hope"])
        srv.memory["Jasper"] = "أمي"  # ترجمة عامة خاطئة محفوظة: لا تؤثر
        self.assertEqual(srv.name("Jasper"), "جاسبر")

    def test_spelled_as_the_game_translation_spells_it(self):
        """تقرير Best Mom (5.150.3): «اسم الشخصية آفا تظهر افا» — ترجمة اللعبة كتبته «آفا» («الافتراضي: آفا») وخدمة
        الأسماء أخذت كتابة Google «افا». الاسم يُكتب كما كتبته ترجمات اللعبة نفسها، وGoogle لما لم يرد فيها."""
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        with open(os.path.join(g, "arabizer_ar.json"), "w", encoding="utf-8") as f:
            json.dump({"What is her name?(Default: Ava)": "ما هو اسمها؟ (الافتراضي: آفا)",
                       "Ava Adams smiled.": "ابتسمت آفا أدامز.", "Ava left with Tyler.": "غادرت افا مع تايلر.",
                       "Ava": "أنتَ مُحَقّقٌ.", "[ava] is here": "أمي هنا", "\x01Ava": "افا",
                       "Lavation day": "يوم الغسيل"}, f, ensure_ascii=False)
        self.assertEqual(APP.name_spelling_in_game("Ava", g), "آفا")
        self.assertEqual(APP.name_spelling_in_game("Tyler", g), "تايلر")
        self.assertIsNone(APP.name_spelling_in_game("Bella", g))
        self.assertIsNone(APP.name_spelling_in_game("Ava", os.path.join(g, "missing")))

        class T(object):
            provider, source_lang, glossary = "google", "en", []
        srv = APP.LiveServer(lambda: T())
        with mock.patch.object(APP.Translator, "_google", lambda tr, q: {"Ava": "افا", "Bella": "بيلا"}[q]):
            self.assertEqual(srv.name("Ava", g), "آفا")
            self.assertEqual(srv.name("Bella", g), "بيلا")
            self.assertEqual(srv.name("Ava"), "افا")  # لعبة أخرى لم تكتبه: كتابة Google

    def test_saved_nonsense_labels_leave_the_game_file(self):
        mem = {"Ava": "أنتَ مُحَقّقٌ.", "Tyler": "أخبرني.", "Start": "ابدأ", "He left.": "غادر."}
        self.assertEqual(APP.renpy_safe_memory(mem), {"Start": "ابدأ", "He left.": "غادر."})


class ColorCodeLetterCase(unittest.TestCase):
    """تقرير Niplheim's Hunter (WOLF): ظهر «\\C[2]Blacksmith\\C[0]» حرفياً لأن العكس كتب رمز اللون بحرف كبير،
    وWOLF لا يفهم إلا «\\c[n]». الرمز يُعاد بالحرف الذي كتبته اللعبة."""

    def test_lowercase_codes_stay_lowercase(self):
        out = APP.arabize("\\c[2]الحداد\\c[0] يفتح بابه", "reshape_reverse")
        self.assertIn("\\c[2]", out)
        self.assertNotIn("\\C[", out)

    def test_uppercase_codes_stay_uppercase(self):
        out = APP.arabize("\\C[2]الحداد\\C[0] يفتح بابه", "reshape_reverse")
        self.assertIn("\\C[2]", out)
        self.assertNotIn("\\c[", out)

    def test_inherited_colour_keeps_the_line_letter(self):
        out = APP.arabize("\\c[1]سطر أول\nسطر ثانٍ \\c[0]انتهى", "reshape_reverse")
        self.assertNotIn("\\C[", out)


class ObfuscatedPluginNames(unittest.TestCase):
    """تقرير False Idylls (RPG Maker MZ، نسخة الماك): «Cannot read properties of undefined (reading 'charAt')».
    إضافتان معمّاتان عرّفتا دالة عامة بالاسم نفسه (_0x4c1e): قائمة نصوص الأولى ومفكّك الثانية، فصارت الأولى
    تنادي مفكّك الثانية. الأسماء المعمّاة خاصة بملفها، فنعيد تسمية المكرر في الملف اللاحق قبل التشغيل."""
    A = ("const _0xaa01=_0xdec1;function _0xdec1(a,b){const arr=_0x4c1e();return _0xdec1=function(i,k){"
         "return arr[i];},_0xdec1(a,b);}function _0x4c1e(){const d=['hello','world'];"
         "_0x4c1e=function(){return d;};return _0x4c1e();}\n"
         "var A_say=function(){const f=_0xaa01;return f(0)+' '+f(1);};\n")
    B = ("function _0x4c1e(i,k){const arr=_0xb0b0();let v=arr[i];return v.charAt(0)+v.slice(1);}"
         "function _0xb0b0(){const d=['time'];_0xb0b0=function(){return d;};return _0xb0b0();}\n"
         "var B_say=function(){const f=_0x4c1e;return [..._0x4c1e(0)].join('');};\n")

    def _game(self, files, off=()):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        js = os.path.join(d, "js")
        os.makedirs(os.path.join(js, "plugins"))
        rows = ['{"name":"%s","status":%s,"description":"","parameters":{}}' % (n, "false" if n in off else "true")
                for n, _t in files]
        _write(os.path.join(js, "plugins.js"), "var $plugins =\n[\n" + ",\n".join(rows) + "\n];\n")
        for n, t in files:
            _write(os.path.join(js, "plugins", n + ".js"), t)
        return js

    def _node(self, js, names, expr):
        node = shutil.which("node")
        if not node:
            self.skipTest("node غير موجود")
        code = ("const vm=require('vm'),fs=require('fs');const c=vm.createContext({});"
                "try{for(const n of %s)vm.runInContext(fs.readFileSync(%s+'/plugins/'+n+'.js','utf8'),c,{filename:n});"
                "console.log(JSON.stringify(vm.runInContext(%s,c)));}catch(e){console.log('ERR '+e.message);}"
                % (json.dumps(names), json.dumps(js), json.dumps(expr)))
        return subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=60).stdout.strip()

    def test_top_level_names_only(self):
        t = ("// function _0xc0de(){}\nvar s='function _0x5717(){}';const _0xaaa1=1,_0xaaa2=2;let _0xaaa3;\n"
             "function _0xf00d(){function _0x1ee7(){} const _0xdeed=1;}\n(function(){function _0xbeef(){}})();\n"
             "class _0xc1a5{}\nvar re=/function _0x0bad\\(/;")
        self.assertEqual(sorted(APP.js_top_level_names(t)),
                         ["_0xaaa1", "_0xaaa2", "_0xaaa3", "_0xc1a5", "_0xf00d"])

    def test_collision_is_renamed_in_the_later_plugin(self):
        js = self._game([("First", self.A), ("Second", self.B)])
        self.assertIn("charAt", self._node(js, ["First", "Second"], "A_say()"))  # الخطأ كما في التقرير
        done = APP.rpgm_fix_helper_collisions(js)
        self.assertEqual([(f, old) for f, old, _new, _other in done], [("Second.js", "_0x4c1e")])
        self.assertEqual(_read(os.path.join(js, "plugins", "First.js")), self.A)  # الأول لا يُمس
        self.assertEqual(_read(os.path.join(js, "plugins", "Second.js.arabizer_orig")), self.B)
        fixed = _read(os.path.join(js, "plugins", "Second.js"))
        self.assertNotIn("_0x4c1e(", fixed)
        self.assertIn("_0xb0b0", fixed)  # ما لا يتكرر يبقى باسمه
        self.assertEqual(self._node(js, ["First", "Second"], "[A_say(),B_say()]"), '["hello world","time"]')
        self.assertEqual(APP.rpgm_fix_helper_collisions(js), [])  # مرة واحدة تكفي

    def test_no_collision_touches_nothing(self):
        other = self.B.replace("_0x4c1e", "_0x7e57")
        nested = "var N=function(){function _0x4c1e(){return 1;}return _0x4c1e();};\n"  # داخل دالة: ليس اسماً عاماً
        js = self._game([("First", self.A), ("Second", other), ("Third", nested), ("Off", self.B)], off=("Off",))
        self.assertEqual(APP.rpgm_fix_helper_collisions(js), [])
        self.assertEqual(sorted(os.listdir(os.path.join(js, "plugins"))), ["First.js", "Off.js", "Second.js", "Third.js"])

    def test_same_const_twice_would_not_even_load(self):
        a = "const _0xab12=function(){return 'a';};var A2=function(){return _0xab12();};\n"
        b = "const _0xab12=function(){return 'b';};var B2=function(){return _0xab12();};\n"
        js = self._game([("First", a), ("Second", b)])
        self.assertIn("already been declared", self._node(js, ["First", "Second"], "A2()+B2()"))
        self.assertEqual(len(APP.rpgm_fix_helper_collisions(js)), 1)
        self.assertEqual(self._node(js, ["First", "Second"], "A2()+B2()"), '"ab"')


class PluginCodesWithDigits(unittest.TestCase):
    """تقرير Miyuki-san: رموز فيها رقم قبل القوس (\\F1[..] \\MV2[150]) و\\N<الاسم> انكسرت وظهرت «N<Miyuki>1[150]»."""
    CODES = "\\N<Miyuki>\\F1[KENICHI_BASE_nobg]\\F2[bar_miyuki_01]\\M2[jump]\\MV2[150]\\AA[2]\\HC[-]"

    def test_codes_stay_first_and_whole(self):
        out = APP.arabize(self.CODES + "تقول شيئاً لطيفاً...", "reshape_reverse_lro", 40)
        self.assertTrue(out.startswith(self.CODES), out)
        self.assertNotIn("\\", out[len(self.CODES):])
        self.assertEqual(APP.protect(self.CODES)[1], re.findall(r"\\[^\\]+", self.CODES))

    def test_broken_translation_is_redone(self):
        self.assertTrue(APP.code_intact(self.CODES + "Hi", self.CODES + "أهلاً"))
        for a, b in (("\\MV2[150]", "MV2 [150]"), ("\\F1[KENICHI_BASE_nobg]", ""), ("\\N<Miyuki>", "N<Miyuki>")):
            self.assertFalse(APP.code_intact(self.CODES + "Hi", self.CODES.replace(a, b) + "أهلاً"), a)

    def test_namebox_name_translated(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, "data"))
        src = "\\N<ケンイチ>\\F1[KENICHI]こんにちは"
        fp = os.path.join(d, "data", "Map001.json")
        with open(fp, "w", encoding="utf-8") as f:
            json.dump({"events": [{"pages": [{"list": [{"code": 401, "parameters": [src]},
                                                        {"code": 401, "parameters": ["\\N<？？？>…"]}]}]}]}, f)
        h = APP.RpgMakerHandler()
        p = APP.Project()
        p.files = [{"path": fp, "root": d, "handler": h, "entries": h.extract(fp), "out": fp}]
        self.assertIn("ケンイチ", p.sources())
        self.assertIn("ケンイチ", p.missing())
        p.memory = {src: "\\N<ケンイチ>\\F1[KENICHI]مرحباً", "ケンイチ": "كينيتشي"}
        p.export("", "reshape_reverse_lro", 0, log=lambda *_: None)
        out = json.load(open(fp, encoding="utf-8"))["events"][0]["pages"][0]["list"][0]["parameters"][0]
        self.assertTrue(out.startswith("\\N<" + APP.arabize("كينيتشي", "reshape_reverse_lro") + ">\\F1[KENICHI]"), out)

    def test_literal_newline_then_tag_unchanged(self):
        self.assertEqual(APP.protect("a\\n<b>x</b>")[1], ["\\n", "<b>", "</b>"])


class OldTextMeshPro(unittest.TestCase):
    """تقرير Jessika's Curse (Unity 2017.1): TextMeshPro باسم ملف قديم فلم يُركَّب له خط ← مربعات."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.man = os.path.join(self.root, "G_Data", "Managed")
        os.makedirs(self.man)
        for n in ("G.exe", "G_Data/globalgamemanagers", "G_Data/Managed/UnityEngine.dll"):
            with open(os.path.join(self.root, n), "wb") as f:
                f.write(b"MZ" + b"\0" * 100 + b"2017.1.1f1\0")

    def _dll(self, name, body):
        with open(os.path.join(self.man, name), "wb") as f:
            f.write(b"MZ" + body)

    def test_detected_by_content(self):
        self.assertFalse(APP.unity_info(self.root)["tmp"])
        self._dll("Assembly-CSharp.dll", b"PlayerScript")
        self.assertFalse(APP.unity_info(self.root)["tmp"])
        self._dll("TextMeshPro-2017.3-1.0.56-Runtime.dll", b"TMPro\0TMP_FontAsset\0")
        self.assertTrue(APP.unity_info(self.root)["tmp"])

    def test_plugin_kind(self):
        def u(v, **k):
            return dict({"tmp": True, "il2cpp": False, "version": v}, **k)
        for v, kind, default in (("5.3.1f1", "", False), ("5.6.0f3", "legacy", True), ("2017.1.1f1", "legacy", True),
                                 ("2018.2.1f1", "legacy", False), ("2018.3.0f2", "modern", True),
                                 ("2022.3.5f1", "modern", True), ("6000.0.1f1", "modern", True)):
            self.assertEqual((APP._tmp_plugin_kind(u(v)), APP._tmp_runtime_ok(u(v))), (kind, default), v)
        self.assertEqual(APP._tmp_plugin_kind(u("2017.1.1f1", il2cpp=True)), "")
        self.assertEqual(APP._tmp_plugin_kind(u("2017.1.1f1", tmp=False)), "")

    def test_installs_legacy_plugin_with_glyphs(self):
        self._dll("TextMeshPro-2017.3-1.0.56-Runtime.dll", b"TMP_FontAsset")
        got = []

        def http(url, **k):
            got.append(url.split("?")[0].rsplit("/", 1)[1])
            return (b"ARZGLYF1" if "Glyphs" in url else b"MZ") + b"\0" * 5000
        with mock.patch.object(APP, "_http_raw", http), mock.patch.object(APP, "CACHE_DIR", self.root + "/c"), \
                mock.patch.object(APP, "_cached", side_effect=OSError("offline")):
            self.assertTrue(APP.install_tmp_plugin(self.root, True, lambda *_: None))
        self.assertEqual(got, ["ArabizerTMPFontLegacy.dll", "ArabizerGlyphs.bin"])
        d = os.path.join(self.root, "BepInEx", "plugins", "ArabizerTMPFont")
        self.assertEqual(sorted(os.listdir(d)), ["ArabizerGlyphs.bin", "ArabizerTMPFont.dll"])

    def test_glyph_atlas_covers_arabic(self):
        import struct
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "unity-plugin", "build", "ArabizerGlyphs.bin"), "rb") as f:
            b = f.read()
        w, h, pad = struct.unpack_from("<3i", b, 8)
        n = struct.unpack_from("<i", b, 48)[0]
        rows = [struct.unpack_from("<i7f", b, 52 + 32 * i) for i in range(n)]
        self.assertEqual(len(b), 52 + 32 * n + w * h)
        for r in rows:
            self.assertTrue(r[3] == 0 or (r[1] >= pad and r[2] >= pad and r[1] + r[3] + pad <= w and r[2] + r[4] + pad <= h), r)
        have = {r[0] for r in rows}
        text = APP.arabize("ابدأ اللعبة الآن؟ لا، إلى الإعدادات! پچگژ ١٢٣ (50%) «نعم» ئؤءىة ظضذثغخ", "reshape_reverse")
        self.assertEqual([hex(ord(c)) for c in text if ord(c) not in have], [])

    def test_wine_prefix_gets_system_fonts(self):
        src = os.path.join(self.root, "sysfonts")
        os.makedirs(src)
        for n in ("Arial.ttf", "Tahoma.ttf"):
            open(os.path.join(src, n), "w").close()
        pre = os.path.join(self.root, "it's")
        with mock.patch.object(APP, "WINE_FONTS_MAC", src), mock.patch.object(sys, "platform", "darwin"):
            sh = APP.builtin_command("/w/wine", "/dx", "/g/G.exe", pre, "9")[-1]
            APP.wine_copy_fonts(pre)
            self.assertFalse(os.path.exists(pre))  # بيئة لم تُجهَّز بعد: لا ننشئها
            os.makedirs(os.path.join(pre, "drive_c", "windows"))
            APP.wine_copy_fonts(pre)
        self.assertEqual(sorted(os.listdir(os.path.join(pre, "drive_c", "windows", "Fonts"))), ["arial.ttf", "tahoma.ttf"])
        shutil.rmtree(os.path.join(pre, "drive_c", "windows", "Fonts"))
        self.assertLess(sh.index("wineboot"), sh.index("arial.ttf"))
        if os.name != "nt":
            import subprocess
            subprocess.run(["/bin/sh", "-ec", "\n".join(l for l in sh.split("\n") if "Fonts" in l)], check=True)
            self.assertEqual(sorted(os.listdir(os.path.join(pre, "drive_c", "windows", "Fonts"))), ["arial.ttf", "tahoma.ttf"])


class UnityMacWeak(unittest.TestCase):
    """تقارير SiNiSistar 2 وSmash Girls (ماك، IL2CPP): عُرّبت القوائم فقط. الحزم المشفّرة تُكتشف وتُقترح ترجمة الشاشة."""

    def _game(self, name, enc):
        g = os.path.join(HOME, name)
        app = os.path.join(g, name + ".app", "Contents")
        d = os.path.join(app, "Resources", "Data")
        os.makedirs(os.path.join(app, "Frameworks"), exist_ok=True)
        _write(os.path.join(app, "Frameworks", "GameAssembly.dylib"), "x")
        sa = os.path.join(d, "StreamingAssets", "game_bin" if enc else "aa")
        os.makedirs(sa, exist_ok=True)
        with open(os.path.join(sa, "8ee0a15e982e0f7db58fe36291224"), "wb") as f:
            f.write((b"UnityFS\x00" if not enc else b"\x01\xf7\x92MJ\x1b") + os.urandom(2 << 20))
        with open(os.path.join(d, "StreamingAssets", "intro.mp4"), "wb") as f:
            f.write(os.urandom(1 << 20))
        return g

    def test_encrypted_bundles(self):
        g = self._game("SiNiSistar2", True)
        n, size = APP.unity_encrypted_bundles(g)
        self.assertEqual(n, 1)
        self.assertGreater(size, 1 << 20)
        self.assertIn("مشفّرة", APP.unity_weak_reason(g, 38))
        self.assertIsNone(APP.unity_weak_reason(g, 900))

    def test_plain_bundles(self):
        g = self._game("SmashGirls", False)
        self.assertEqual(APP.unity_encrypted_bundles(g)[0], 0)
        self.assertIn("IL2CPP", APP.unity_weak_reason(g, 33))

    def test_sheet_classes_liberal(self):
        for cls in ("GoogleSpreadsheetLoader.SheetContent", "SheetContent", "UnityEngine.Localization.Tables.StringTable",
                    "LanguageSourceAsset", "MessageData", "TextTable"):
            self.assertTrue(APP.UF_TEXT_CLASSES.search(cls), cls)
        for cls in ("PlayerController", "CubismModel", "AudioPlayerConfig"):
            self.assertFalse(APP.UF_TEXT_CLASSES.search(cls), cls)


class Stores(unittest.TestCase):
    """ألعابي في المنصات: ربط Steam/Epic/GOG/itch.io، حالة التثبيت، وإضافة اللعبة المثبتة للمكتبة (بلا إنترنت)."""

    def test_codes_from_paste(self):
        self.assertEqual(APP.store_code_from('{"redirectUrl":"https://x","authorizationCode":"0123456789abcdef0123456789abcdef",'
                                             '"sid":null}', "epic"), "0123456789abcdef0123456789abcdef")
        self.assertIsNone(APP.store_code_from("hello", "epic"))
        self.assertEqual(APP.store_code_from("https://embed.gog.com/on_login_success?origin=client&code=AbC-123_xyz",
                                             "gog"), "AbC-123_xyz")

    def test_steam_local_users_and_pages(self):
        cfg = os.path.join(HOME, ".steam", "steam", "config")
        os.makedirs(cfg, exist_ok=True)
        _write(os.path.join(cfg, "loginusers.vdf"), '"users"\n{\n\t"76561198000000001"\n\t{\n\t\t"AccountName"\t\t"old"\n'
               '\t\t"PersonaName"\t\t"Old"\n\t\t"MostRecent"\t\t"0"\n\t}\n\t"76561198000000002"\n\t{\n'
               '\t\t"AccountName"\t\t"moayad"\n\t\t"PersonaName"\t\t"Moayad"\n\t\t"MostRecent"\t\t"1"\n\t}\n}\n')
        self.assertEqual(APP.steam_local_users()[0], ("76561198000000002", "Moayad"))
        self.assertEqual(APP.steam_resolve("https://steamcommunity.com/profiles/76561198000000002/"), "76561198000000002")
        xml = ("<gamesList><games><game><appID>2822030</appID><name><![CDATA[Smash Girls]]></name></game>"
               "<game><appID>4466620</appID><name><![CDATA[SiNiSistar 2]]></name></game></games></gamesList>")
        self.assertEqual([g["name"] for g in APP.steam_parse_games_page(xml)], ["Smash Girls", "SiNiSistar 2"])
        html = '<div data-profile-gameslist="{&quot;rgGames&quot;:[{&quot;appid&quot;:10,&quot;name&quot;:&quot;Counter-Strike&quot;}]}">'
        self.assertEqual(APP.steam_parse_games_page(html), [{"appid": 10, "name": "Counter-Strike"}])
        self.assertIsNone(APP.steam_parse_games_page("<html>private</html>"))

    def test_pick_installer_and_upload(self):
        inst = [{"os": "windows", "language": "en", "files": [{"downlink": "w"}]},
                {"os": "linux", "language": "de", "files": [{"downlink": "l-de"}]},
                {"os": "linux", "language": "en", "files": [{"downlink": "l-en"}]}]
        self.assertEqual(APP.gog_pick_installer(inst, "linux")[0]["files"][0]["downlink"], "l-en")
        self.assertEqual(APP.gog_pick_installer(inst, "mac")[1], "windows")  # بلا نسخة ماك: نسخة ويندوز
        ups = [{"id": 1, "type": "soundtrack", "p_osx": True}, {"id": 2, "p_windows": True, "size": 5},
               {"id": 3, "p_osx": True, "size": 9}]
        self.assertEqual(APP.itch_pick_upload(ups, "mac")[0]["id"], 3)
        self.assertEqual(APP.itch_pick_upload(ups, "linux")[0]["id"], 2)
        # صيغة api.itch.io الحالية: traits (سبب «لا يوجد ملف تحميل» دائماً — Milfs Plaza)
        v2 = [{"id": 7, "type": "default", "traits": ["p_windows"], "filename": "Game-pc.zip", "size": 9, "storage": "hosted"},
              {"id": 8, "type": "default", "traits": ["p_osx"], "filename": "Game-mac.zip", "size": 8, "storage": "hosted"},
              {"id": 9, "type": "default", "traits": ["p_android"], "filename": "Game.apk", "size": 7, "storage": "hosted"},
              {"id": 10, "type": "soundtrack", "traits": [], "filename": "ost.zip", "size": 99}]
        self.assertEqual(APP.itch_pick_upload(v2, "mac")[0]["id"], 8)
        self.assertEqual(APP.itch_pick_upload(v2, "linux")[0]["id"], 7)
        self.assertEqual(APP.itch_pick_upload([{"id": 11, "type": "default", "filename": "web.zip"}], "mac")[0]["id"], 11)
        self.assertEqual(APP.itch_pick_upload([v2[2], v2[3]], "mac"), (None, None))
        self.assertEqual(APP._itch_plats({"platforms": {"windows": "all", "osx": "all"}}), {"windows", "mac"})

    def test_owned_installed_and_add_to_library(self):
        APP.stores_save({"steam": {"id": "76561198000000002", "name": "Moayad", "key": ""}})
        sa = os.path.join(HOME, ".steam", "steam", "steamapps")
        game = H.copy_fixture("renpy_mini", os.path.join(sa, "common"))
        _write(os.path.join(sa, "appmanifest_111.acf"), '"AppState"\n{\n\t"appid"\t\t"111"\n\t"name"\t\t"Mini"\n'
               '\t"StateFlags"\t\t"4"\n\t"installdir"\t\t"renpy_mini"\n}\n')
        with open(APP._owned_cache("steam"), "w", encoding="utf-8") as f:
            json.dump([{"key": "steam:111", "store": "steam", "id": "111", "title": "Mini", "image": ""},
                       {"key": "steam:222", "store": "steam", "id": "222", "title": "Not Here", "image": ""}], f)
        games = {g["key"]: g for g in APP.store_all()}
        self.assertEqual(os.path.abspath(games["steam:111"]["path"]), os.path.abspath(game))
        self.assertFalse(games["steam:111"]["in_lib"])
        self.assertIsNone(games["steam:222"]["path"])
        self.assertEqual(APP.store_install_uri(games["steam:222"]), "steam://install/222")
        root = APP.store_add_to_library(games["steam:111"])
        self.assertTrue(root and APP.lib_get(root))
        self.assertEqual(APP.lib_get(root).get("appid"), "111")
        self.assertTrue({g["key"]: g for g in APP.store_all()}["steam:111"]["in_lib"])
        self.assertTrue(oct(os.stat(APP.STORES_FILE).st_mode).endswith("600"))
        APP.store_logout("steam")
        self.assertEqual(APP.store_all(), [])

    def test_itch_library_includes_free_and_collections(self):
        """تقرير المستخدم: itch يعرض المشتراة فقط — المجانية في المجموعات وما ثبّته برنامج itch يجب أن تظهر."""
        import gzip
        app_dir = os.path.join(HOME, ".config", "itch", "apps", "free-installed")
        os.makedirs(os.path.join(app_dir, ".itch"), exist_ok=True)
        with gzip.open(os.path.join(app_dir, ".itch", "receipt.json.gz"), "wt", encoding="utf-8") as f:
            json.dump({"game": {"id": 30, "title": "Installed Free", "p_linux": True}}, f)
        pages = {"profile/owned-keys": {"owned_keys": [{"id": 9, "game": {"id": 10, "title": "Bought"}}]},
                 "profile/collections": {"collections": [{"id": 5, "title": "Free stuff"}]},
                 "collections/5/collection-games": {"collection_games": [{"game": {"id": 20, "title": "Free One"}},
                                                                         {"game": {"id": 10, "title": "Bought"}}]}}
        old_api = APP.itch_api
        APP.itch_api = lambda path, key=None: pages.get(path.split("?")[0], {}) if "page=1&" in path else {}
        try:
            games = APP._itch_owned({})
        finally:
            APP.itch_api = old_api
        self.assertEqual(sorted(g["title"] for g in games), ["Bought", "Free One", "Installed Free"])
        self.assertEqual([g["dl_key"] for g in games if g["title"] == "Bought"], [9])
        self.assertEqual(APP.store_installed_map().get("itch:30"), app_dir)

    def test_runs_on(self):
        win, both, lin, unknown = ({"works": ["windows"], "deck": 3}, {"works": ["windows", "mac"]}, {"works": ["linux"]}, {})
        t = lambda os_: [APP.store_runs_on(g, os_) for g in (win, both, lin, unknown)]  # noqa: E731
        self.assertEqual(t("all"), [True] * 4)
        self.assertEqual(t("mac"), [False, True, False, False])
        self.assertEqual(t("linux"), [False, False, True, False])
        self.assertEqual(t("deck"), [True, False, False, False])
        with mock.patch.object(APP.sys, "platform", "darwin"):  # ويندوز يعمل على الماك بمشغّل، ولينكس لا
            self.assertEqual(t("here"), [True, True, False, True])

    def test_installed_outside_library(self):
        """لعبة ثبّتها متجرها تُعرض، إلا ما في المكتبة (أو داخل مجلدها) وما أزاله المستخدم بنفسه."""
        g = lambda t, p, **k: dict({"title": t, "path": p, "in_lib": False}, **k)  # noqa: E731
        games = [g("Not Here", None), g("New", "/g/new"), g("Played", "/g/played", playtime=9), g("Known", "/g/known", in_lib=True),
                 g("Added Now", "/g/added"), g("Removed", "/g/removed"), g("Newer", "/g/new2")]
        out = APP.store_new_games(games, [{"path": "/g/added/Game"}, {"name": "x"}], ["/g/removed/bin"])
        self.assertEqual([x["title"] for x in out], ["Played", "New", "Newer"])

    def test_removed_game_is_remembered(self):
        with tempfile.TemporaryDirectory() as d:
            APP.lib_add_discovered({"name": "Tiny", "path": d, "engine": "custom", "label": ""})
            APP.lib_remove(d)
            self.assertIn(os.path.abspath(d), APP.load_cfg().get("lib_removed") or [])

    def test_steam_platforms_batch(self):
        old = APP._sreq
        APP._sreq = lambda url, **k: {"response": {"store_items": [
            {"appid": 10, "platforms": {"windows": True, "mac": True, "steam_deck_compat_category": 3}},
            {"appid": 20, "platforms": {"windows": True, "steamos_linux": True}}]}}
        try:
            pl = APP.steam_platforms(["10", "20"])
        finally:
            APP._sreq = old
        self.assertEqual(pl["10"], (["windows", "mac"], 3))
        self.assertEqual(pl["20"], (["windows", "linux"], 0))

    def test_epic_installed_manifest(self):
        d = os.path.join(HOME, "Library", "Application Support", "Epic", "EpicGamesLauncher", "Data", "Manifests")
        os.makedirs(d, exist_ok=True)
        inst = os.path.join(HOME, "EpicGame")
        os.makedirs(inst, exist_ok=True)
        _write(os.path.join(d, "x.item"), json.dumps({"AppName": "Fennec", "InstallLocation": inst}))
        self.assertEqual(APP.store_installed_map().get("epic:Fennec"), inst)

    def test_unpack_zip(self):
        import zipfile
        dest = os.path.join(HOME, "Games", "itch", "Zipped")
        os.makedirs(os.path.join(dest, "_download"), exist_ok=True)
        z = os.path.join(dest, "_download", "game.zip")
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("Game/readme.txt", "hi")
        msg = APP.store_unpack([z], dest, "linux" if sys.platform.startswith("linux") else
                               ("mac" if sys.platform == "darwin" else "windows"))
        self.assertTrue(os.path.exists(os.path.join(dest, "Game", "readme.txt")))
        self.assertFalse(os.path.exists(z))
        self.assertIn("ثُبّتت", msg)


class NativeOverExe(unittest.TestCase):
    """تقرير My Secret Summer Vacation 2 (ماك): Game.exe مختار يدوياً جعل لعبة RPG Maker MV تعمل عبر Wine بدل التشغيل الأصلي."""

    def test_rpgm_chosen_exe_runs_native(self):
        if os.name == "nt":
            self.skipTest("Windows يشغّل exe مباشرة")
        g = H.copy_fixture("rpgmv_mini", os.path.join(HOME, "nat"))
        exe = os.path.join(g, "Game.exe")
        _write(exe, "MZ")
        os.makedirs(os.path.join(g, "www", "js"), exist_ok=True)
        _write(os.path.join(g, "www", "index.html"), "<html></html>")
        _write(os.path.join(g, "www", "js", "rpg_core.js"), "//")
        how = APP.find_launch({"path": g, "engine": "rpgmaker", "exe": exe, "launch": "direct", "native": None})
        self.assertEqual(how["kind"], "nwjs")
        how = APP.find_launch({"path": g, "engine": "rpgmaker", "exe": exe, "launch": "direct", "native": False})
        self.assertEqual(how["kind"], "win")  # أطفأ التشغيل الأصلي بنفسه: نحترم Wine


class StaticNames(unittest.TestCase):
    """كل اسم تستعمله دالة معرّف في مكان ما (خطأ qsp_path في run_nwjs أوقف كل ألعاب RPG Maker الأصلية)."""

    def test_no_undefined_globals(self):
        import symtable
        import builtins
        with open(H.APP, encoding="utf-8") as f:
            src = f.read()
        top = symtable.symtable(src, "arabizer.py", "exec")
        mod = {x.get_name() for x in top.get_symbols() if x.is_assigned() or x.is_imported() or x.is_namespace()}
        mod |= set(dir(builtins)) | {"__file__", "__name__"}
        bad = []

        def walk(t, path):
            for ch in t.get_children():
                if ch.get_type() == "function":
                    bad.extend("%s (سطر %d): %s" % (path + ch.get_name(), ch.get_lineno(), x.get_name())
                               for x in ch.get_symbols() if x.is_referenced() and x.is_global()
                               and not x.is_declared_global() and x.get_name() not in mod)
                walk(ch, path + ch.get_name() + ".")
        walk(top, "")
        self.assertEqual(bad, [], "أسماء غير معرّفة")

    def test_run_nwjs_starts(self):
        if os.name == "nt":
            self.skipTest("لا نحتاج NW.js الأصلي على Windows")
        g = H.copy_fixture("rpgmv_mini", os.path.join(HOME, "nwrun"))
        nw = os.path.join(HOME, "fake_nw.sh")
        _write(nw, "#!/bin/sh\nexit 0\n")
        os.chmod(nw, 0o755)
        p = APP.run_nwjs(g, nw)
        self.assertEqual(p.wait(20), 0)
class Il2cppLiterals(unittest.TestCase):
    """Smash Girls وألعاب Unity على الماك: نصوص مكتوبة داخل الكود (global-metadata.dat) تُعرّب في مكانها."""

    LITS = ["New Game", "Idle", "Press any key to continue.", "Prefabs/Player", "Health: {0}", "OnClickStart",
            "Load Game", "Are you sure you want to quit?", "Main Menu"]

    def _meta(self, lits, ver=29):
        import struct
        hdr = bytearray(256)
        data = b"".join(x.encode() for x in lits)
        lo, do = 256, 256 + 8 * len(lits)
        struct.pack_into("<Iiiiii", hdr, 0, 0xFAB11BAF, ver, lo, 8 * len(lits), do, len(data))
        tbl = bytearray()
        off = 0
        for x in lits:
            b = x.encode()
            tbl += struct.pack("<Ii", len(b), off)
            off += len(b)
        return bytes(hdr) + bytes(tbl) + data + b"TAIL-SECTIONS"

    def test_read_filter_write(self):
        m = self._meta(self.LITS)
        ver, lits = APP.il2cpp_literals(m)
        self.assertEqual((ver, lits), (29, self.LITS))
        got = [x for x in lits if APP._uf_code_wanted(x)]
        self.assertEqual(got, ["New Game", "Press any key to continue.", "Load Game", "Are you sure you want to quit?",
                               "Main Menu"])
        nd, k = APP.il2cpp_literals_write(m, {"New Game": "لعبة جديدة", "Main Menu": "القائمة الرئيسية"})
        self.assertEqual(k, 2)
        self.assertEqual(APP.il2cpp_literals(nd)[1], ["لعبة جديدة"] + self.LITS[1:-1] + ["القائمة الرئيسية"])
        self.assertEqual(nd[:16], m[:16])  # الرأس: يتغير فقط مكان وطول بيانات النصوص
        self.assertIn(b"TAIL-SECTIONS", nd)
        self.assertEqual(APP.il2cpp_literals_write(m, {}), (m, 0))

    def test_refuses_encrypted_or_unknown(self):
        bad = bytearray(self._meta(self.LITS))
        bad[0] ^= 0x55
        self.assertRaises(ValueError, APP.il2cpp_literals, bytes(bad))
        self.assertRaises(ValueError, APP.il2cpp_literals, self._meta(self.LITS, ver=39))

    def test_mac_game_extract_apply_revert(self):
        g = os.path.join(HOME, "CodeTextGame")
        app = os.path.join(g, "CodeTextGame.app", "Contents")
        d = os.path.join(app, "Resources", "Data")
        md = os.path.join(d, "il2cpp_data", "Metadata")
        os.makedirs(md, exist_ok=True)
        os.makedirs(os.path.join(app, "Frameworks"), exist_ok=True)
        _write(os.path.join(app, "Frameworks", "GameAssembly.dylib"), "x")
        orig = self._meta(self.LITS)
        mp = os.path.join(md, "global-metadata.dat")
        with open(mp, "wb") as f:
            f.write(orig)
        texts = APP.unity_assets_extract(g, log=lambda *_: None)
        self.assertIn("Load Game", texts)
        self.assertNotIn("Idle", texts)
        n = APP.unity_assets_apply(g, {"Load Game": "تحميل اللعبة"}, mode="logical", log=lambda *_: None)
        self.assertEqual(n, 1)
        with open(mp, "rb") as f:
            self.assertIn(APP.arabize("تحميل اللعبة", "logical", 0), APP.il2cpp_literals(f.read())[1])
        n = APP.unity_assets_apply(g, {"Load Game": "تحميل", "Main Menu": "القائمة"}, mode="logical", log=lambda *_: None)
        with open(mp, "rb") as f:
            lits = APP.il2cpp_literals(f.read())[1]
        self.assertEqual((n, lits[6], lits[-1]), (2, APP.arabize("تحميل", "logical", 0), APP.arabize("القائمة", "logical", 0)))
        APP.unity_assets_revert(g, log=lambda *_: None)
        with open(mp, "rb") as f:
            self.assertEqual(f.read(), orig)


class ReportsDec7(unittest.TestCase):
    """تقارير 7 ديسمبر: My Secret Summer Vacation 2 تتوقف بخطأ إضافة Live2D في NW.js الأصلي، وحوار Smash Girls في Scenario."""

    LOG = ('[21420:3472360:1207/213359.175617:INFO:CONSOLE:27679] "\n'
           '[21420:3472360:1207/213359.426733:INFO:CONSOLE:1949] "TypeError: Cannot read properties of null '
           "(reading 'unvisibleAllModel')\n"
           "    at SceneManager.<computed> (chrome-extension://lhcf/www/js/plugins/enc_lv2d.js:185:80589)\n"
           "    at SceneManager.changeScene (chrome-extension://lhcf/www/js/plugins/TRP_Particle.js:1157:28)\n"
           "    at SceneManager.update (chrome-extension://lhcf/www/js/rpg_managers.js:1907:14)\", source: "
           "chrome-extension://lhcf/www/js/rpg_managers.js (1949)\n")

    def test_nwjs_fatal_detected(self):
        msg, plugin = APP.nwjs_fatal_error(self.LOG)
        self.assertTrue(msg.startswith("TypeError: Cannot read properties of null"))
        self.assertEqual(plugin, "enc_lv2d.js")
        self.assertIsNone(APP.nwjs_fatal_error('[1:2:INFO:CONSOLE:759] "overwriteWarning/キー上書き警告", source: x/js/plugins/a.js (759)'))

    def test_story_classes(self):
        self.assertTrue(APP.UF_STORY_CLASSES.search("CizaNovel.Implement.Scenario"))
        self.assertFalse(APP.UF_STORY_CLASSES.search("SmashEngine.Implement.MoveInfo"))
        self.assertTrue(APP._uf_story_ok("Hey, wait for me"))
        self.assertTrue(APP._uf_story_ok("Really?"))
        self.assertFalse(APP._uf_story_ok("Alice"))  # اسم متحدث / مفتاح
        self.assertFalse(APP._uf_story_ok("bg_school_day"))


class RenpyOldGui(unittest.TestCase):
    """Loren (Ren'Py 6.99.10، بلا كائن gui): ترتيب الأسطر انقلب لأن عرض الحوار لم يُحسب فلم نقسم النص بأنفسنا."""

    def _run(self, with_gui, box=False):
        import textwrap
        src = APP.RENPY_SCRIPT
        block = textwrap.dedent(src[src.index("init 1000 python:") + len("init 1000 python:\n"):].split("\n\'\'\'")[0])

        class O(object):
            pass
        cfg, st = O(), O()
        cfg.screen_width, cfg.say_arguments_callback, cfg.character_id_prefixes = 1024, None, []
        for n in ("say_dialogue", "namebox", "nvl_dialogue", "history_text", "default"):
            setattr(st, n, O())
        st.say_dialogue.size = 22
        diag = []
        g = {"config": cfg, "style": st, "_ar_wrap_n": [0], "_ar_wrap_w": [0], "_ar_measure": lambda t: 10,
             "_ar_diag": diag.append}
        if with_gui:
            gui = O()
            gui.dialogue_xpos, gui.dialogue_width, gui.name_xpos, gui.text_size = 100, 700, 200, 22
            g["gui"] = gui
        if box:
            import io
            import types
            gui.textbox_height, gui.name_ypos, gui.name_text_size = 200, 0, 30
            cfg.character_id_prefixes = ["namebox"]
            g["renpy"] = types.SimpleNamespace(file=lambda n: io.BytesIO())
        exec(block, g)
        return g, diag

    def test_no_gui_still_wraps(self):
        g, diag = self._run(False)
        self.assertEqual(g["_ar_wrap_w"][0], int(1024 * 0.8))
        self.assertGreater(g["_ar_wrap_n"][0], 10)
        self.assertFalse([d for d in diag if "error" in d], diag)
        self.assertEqual(g["style"].say_dialogue.text_align, 1.0)

    def test_wrap_measures_words_not_box(self):
        """Shackles of Ellswyn 5.112.0: كل كلمة في سطر، لأن القياس أخذ عرض الصندوق (min_width) من نمط الحوار."""
        import textwrap
        import types
        src = APP.RENPY_SCRIPT
        code = textwrap.dedent(src[src.index("    _ar_wrap_n = [0]"):src.index("    _AR_AR = _ar_re.compile")])

        class Text(object):  # مثل Ren'Py: العرض لا يقل عن min_width، من الخاصية أو من النمط
            def __init__(self, t, style=None, layout=None, **kw):
                self.w = max(len(t) * 20, kw.get("min_width", 1300))

            def size(self):
                return self.w, 30
        g = {"_ar_re": re, "renpy": types.SimpleNamespace(text=types.SimpleNamespace(text=types.SimpleNamespace(Text=Text)))}
        exec(code, g)
        g["_ar_wrap_w"][0] = 1300
        self.assertEqual(g["_ar_wrap"]("لماذا لديك قميص مكتوب عليه", 98), "لماذا لديك قميص مكتوب عليه")
        long_ = " ".join(["كلمة"] * 30)
        lines = g["_ar_wrap"](long_, 98).split("\n")
        self.assertEqual((len(lines), " ".join(lines)), (3, long_))
        probe = src[src.index("    def _ar_probe("):src.index("    def _ar_need_reorder")]
        self.assertIn("min_width=0", probe)

    def test_nvl_phone_text_not_moved(self):
        """Edgefield: رسائل الهاتف (NVL) ظهرت فقاعات فارغة: موضع/عرض صندوق الحوار دُفع على نصها."""
        g, diag = self._run(True)
        cb = g["config"].say_arguments_callback

        class Ch(object):  # مثل ADVCharacter في Ren'Py
            name, mode, screen, what_args = "val", "say", "say", {}
        _, kw = cb(Ch(), "hi")
        self.assertEqual(kw.get("what_xminimum"), 700)
        self.assertEqual(kw.get("what_min_width"), 700)  # بدونها تبقى الجملة القصيرة يساراً (Shackles of Ellswyn)
        nv = Ch()
        nv.mode, nv.screen = "nvl", "nvl"
        _, kw = cb(nv, "hi")
        self.assertNotIn("what_xminimum", kw)
        self.assertNotIn("what_xpos", kw)
        self.assertTrue(kw.get("what_text_align") == 1.0 or kw.get("what_textalign") == 1.0)

        def sv(what, interact=True):  # Seeds of Chaos: «شخصية» دالة بلا **kwargs
            return what
        self.assertEqual(cb(sv, "hi"), (("hi",), {}))

    def test_short_spoken_line_kept(self):
        """Shackles of Ellswyn: ‎t "wait..."‎ لم تُستخرج لأنها كلمة واحدة بأحرف صغيرة."""
        got = []
        APP._renpy_scan_text('label a:\n    t "wait..."\n    n "hmmmf!"\n    style "game_menu"\n    size_group "navigation"\n'
                             '    voice "a/b1.wav"\n', got.append)
        self.assertEqual(got, ["wait...", "hmmmf!"])

    def test_name_stays_in_drawn_plate(self):
        """Shackles of Ellswyn: لوحة الاسم مرسومة يسار صورة الصندوق، فنقل الاسم يميناً أخرجه منها."""
        import sys
        import types

        class Img(object):
            def __init__(self, plate):
                self.plate = plate

            def get_size(self):
                return 1024, 200

            def get_at(self, p):
                return (200, 120, 50, 255) if self.plate and p[0] < 420 else (0, 0, 0, 0)
        for plate in (True, False):
            pg = types.ModuleType("pygame_sdl2")
            pg.image = types.SimpleNamespace(load=lambda f, n, i=Img(plate): i)
            sys.modules["pygame_sdl2"] = pg
            try:
                g, diag = self._run(True, box=True)
            finally:
                del sys.modules["pygame_sdl2"]
            _, kw = g["config"].say_arguments_callback(None, "hi")
            self.assertEqual("namebox_xpos" in kw, not plate, diag)
            self.assertEqual(hasattr(g["style"].namebox, "xpos"), not plate)

    def test_new_gui_unchanged(self):
        g, diag = self._run(True)
        self.assertEqual(g["_ar_wrap_w"][0], 700)
        self.assertFalse([d for d in diag if "error" in d], diag)


class MacQuarantine(unittest.TestCase):
    """Unveiling the Unknown: تطبيق Ren'Py محجور يُغلق فوراً (App Translocation). نزيل الحجر قبل التشغيل."""

    def test_unquarantine_calls_xattr(self):
        import subprocess
        app = os.path.join(HOME, "Game.app")
        os.makedirs(os.path.join(app, "Contents", "MacOS"), exist_ok=True)
        calls = []

        class R(object):
            returncode = 0
        old_run, old_plat = subprocess.run, APP.sys.platform
        subprocess.run = lambda cmd, **k: (calls.append(cmd), R())[1]
        APP.sys.platform = "darwin"
        try:
            self.assertTrue(APP.mac_unquarantine_app(app))
        finally:
            subprocess.run, APP.sys.platform = old_run, old_plat
        self.assertEqual(calls[-1], ["/usr/bin/xattr", "-dr", "com.apple.quarantine", app])
        self.assertFalse(APP.mac_unquarantine_app(os.path.join(HOME, "game.exe")))


class TessAutoInstall(unittest.TestCase):
    """ستيم دك: أداة قراءة الشاشة تُثبَّت مع البرنامج تلقائياً، ومرة كل 6 ساعات فقط عند الفشل."""

    def test_tool_without_language_files(self):
        """ستيم دك: ‎/usr/bin/tesseract‎ موجود بلا eng.traineddata، فتوقفت ترجمة الشاشة من أول لقطة."""
        import shutil
        if not sys.platform.startswith("linux") or not shutil.which("tesseract"):
            self.skipTest("يحتاج tesseract على Linux")
        src = next((os.path.join(d, "eng.traineddata") for d, _, f in os.walk("/usr/share") if "eng.traineddata" in f), None)
        if not src:
            self.skipTest("لا ملف لغة على الجهاز")
        td = os.path.join(APP._tess_dir(), "tessdata")
        shutil.rmtree(td, ignore_errors=True)
        mark = os.path.join(APP._tess_dir(), "auto_install.json")
        if os.path.exists(mark):
            os.remove(mark)
        empty = tempfile.mkdtemp()
        png = os.path.join(empty, "a.png")
        with open(png, "wb") as f:  # صورة بيضاء تكفي: المهم أن يبدأ المحرك
            f.write(b"P5 200 60 255\n" + b"\xff" * 12000)
        old, got = APP.download, []
        os.environ["TESSDATA_PREFIX"] = empty

        def net_off(url, dest, *a, **k):
            raise OSError("no net")

        def net_on(url, dest, *a, **k):
            got.append(os.path.basename(dest))
            shutil.copy(src, dest)
        try:
            self.assertNotIn("eng", APP.tesseract_langs())
            APP.download = net_off
            with self.assertRaisesRegex(RuntimeError, "تأكد من الإنترنت"):
                APP.ocr_tesseract(png)
            APP.download = net_on
            self.assertIsInstance(APP.ocr_tesseract(png), list)
            self.assertEqual(got, ["eng.traineddata"])
            shutil.rmtree(td)
            self.assertTrue(APP.tesseract_auto_install(lambda m: None))  # عند فتح البرنامج، قبل أول استعمال
            self.assertIn("eng", APP.tesseract_langs())
        finally:
            APP.download = old
            del os.environ["TESSDATA_PREFIX"]
            shutil.rmtree(td, ignore_errors=True)
            if os.path.exists(mark):
                os.remove(mark)

    def test_auto_install_and_retry(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("Linux فقط")
        mark = os.path.join(APP._tess_dir(), "auto_install.json")
        if os.path.exists(mark):
            os.remove(mark)
        calls = []
        old_bin, old_inst = APP.tesseract_binary, APP._tesseract_install
        APP.tesseract_binary = lambda: None

        def boom(progress=None, log=print):
            calls.append(1)
            raise RuntimeError("no net")
        APP._tesseract_install = boom
        try:
            self.assertIsNone(APP.tesseract_auto_install(lambda m: None))
            self.assertIsNone(APP.tesseract_auto_install(lambda m: None))  # خلال 6 ساعات: لا محاولة ثانية
            self.assertEqual(len(calls), 1)
            with open(mark, encoding="utf-8") as f:
                st = json.load(f)
            self.assertEqual((st["fails"], st["error"]), (1, "no net"))
            st["last"] -= APP.TESS_AUTO_RETRY + 1
            with open(mark, "w", encoding="utf-8") as f:
                json.dump(st, f)
            APP._tesseract_install = lambda progress=None, log=print: "/x/tesseract"
            self.assertEqual(APP.tesseract_auto_install(lambda m: None), "/x/tesseract")
        finally:
            APP.tesseract_binary, APP._tesseract_install = old_bin, old_inst


class RenpyOldScreens(unittest.TestCase):
    """تقرير Loren (Ren'Py 6.99.10، 2026-12-31): أغلب القوائم بقيت إنجليزية، ومربعات بعد «لا» ومكان ⟦weak⟧."""

    def _rep(self, mem, tags=None, live=None):
        import textwrap
        ns = types.SimpleNamespace
        src = APP.RENPY_SCRIPT
        block = textwrap.dedent(src[src.index("    # <screens>"):src.index("    # </screens>")])
        cfg = ns(replace_text=None, custom_text_tags=dict(tags or {}))
        asked = []
        g = {"_ar_re": re, "_ar_map": dict(mem), "_ar_text": str, "config": cfg, "_ar_pending": set(), "_ar_req": object(),
             "_ar_time": time, "_ar_state": {"down": 0.0}, "_ar_ui_ok": lambda s: any(c.isalpha() for c in s),
             "_ar_spawn": lambda f, s: asked.append(s), "_ar_bg": None, "_ar_fail": lambda w, e: self.fail("%s: %r" % (w, e)),
             "_ar_clean": lambda t: t, "_ar_tr": lambda s, lv: mem.get(s) or mem.get(" ".join(s.split())) or s}
        exec(block, g)
        return cfg, asked

    def test_old_renpy_calls_replace_text_only_with_a_custom_tag(self):
        cfg, _ = self._rep({})
        self.assertTrue(cfg.custom_text_tags)
        (tag, fn), = cfg.custom_text_tags.items()
        self.assertEqual(fn(tag, "", [(1, "x")]), [(1, "x")])
        own = {"wave": len}
        self.assertEqual(self._rep({}, own)[0].custom_text_tags, own)  # للعبة وسومها: لا يلزم وسمنا

    def test_screen_pieces_find_their_translation(self):
        """Ren'Py يمرر كل قطعة بين الوسوم والأسطر وحدها، وبعد وضع قيم المتغيرات."""
        cfg, asked = self._rep({
            "{size=18}Auto Assign{/size}": "{size=18}توزيع تلقائي{/size}", "Battle Statistics\n": "إحصائيات المعركة\n",
            "Price: [price]": "السعر: [price]", "Quantity: %d": "الكمية: %d", "Type: [kind]": "النوع: [kind]",
            "Normal": "عادي", "Discount: ": "الخصم: ", "Hello there, [name].": "مرحباً يا [name].", "[a] of [b]": "[a] من [b]"})
        rep = cfg.replace_text
        self.assertEqual(rep("Auto Assign"), "توزيع تلقائي")
        self.assertEqual(rep("Battle Statistics"), "إحصائيات المعركة")
        self.assertEqual(rep("Price: 13"), "السعر: 13")
        self.assertEqual(rep("Quantity: 2"), "الكمية: 2")
        self.assertEqual(rep("Type: Normal"), "النوع: عادي")
        self.assertEqual(rep("Discount: "), "الخصم: ")
        self.assertEqual(rep("Discount: 3"), "الخصم: 3")
        self.assertEqual(rep("3 of 5"), "3 من 5")
        self.assertEqual(asked, [])
        self.assertEqual(rep("Unknown thing"), "Unknown thing")
        self.assertEqual(rep("Unknown thing"), "Unknown thing")
        self.assertEqual(asked, ["Unknown thing"])

    def test_invisible_marks_never_reach_the_old_font(self):
        import textwrap
        src = APP.RENPY_SCRIPT
        block = textwrap.dedent(src[src.index("    # <laam_alef>"):src.index("    # </laam_alef>")])
        text = types.SimpleNamespace(log2vis=lambda s, d: (s + "\ufeff", d))
        mod = types.ModuleType("renpy.text.text")
        mod.log2vis = text.log2vis
        pk, tx = types.ModuleType("renpy"), types.ModuleType("renpy.text")
        pk.text, tx.text = tx, mod
        with mock.patch.dict(sys.modules, {"renpy": pk, "renpy.text": tx, "renpy.text.text": mod}):
            exec(block, {"_ar_diag": lambda m: self.fail(m), "_ar_text": str})
        self.assertEqual(mod.log2vis("\ufefb", 1), ("\ufefb", 1))
        g = {"_ar_re": re}
        exec(textwrap.dedent(src[src.index("    _AR_MARKS ="):src.index("    def _ar_tr(")]), g)
        self.assertEqual(g["_ar_clean"]("مرّةً \u200b\u200bأخرى\u200f"), "مرة أخرى")

    def _code(self, code):
        got = []
        o = type("PyCode", (APP._PDummy,), {})(code)
        APP.rpyc_strings([o], got.append)
        return got

    CODE = '''
class Shop(object):
    """Keeps the shop state."""
    def __init__(self):
        # "Not Shown" in a comment
        self.tab = "weapons"
        self.stats = [("Damage", 1), ("HPRegen", 0)]
        self.icon = "images/shop/Big Sword.png"
        if self.tab == "x and y":
            renpy.jump("shop_label")
dagger = Item("Standard Curved Dagger", 'It\\'s light.\\nIt is "sharp".', color="#ffcc00", key="DAGGER_1")
line = "A long description " \\
    "in two pieces."
label = u"Price: %d gold" % price
'''

    def test_texts_inside_game_code(self):
        want = ["Damage", "HPRegen", "Standard Curved Dagger", 'It\'s light.\nIt is "sharp".',
                "A long description in two pieces.", "Price: %d gold"]
        self.assertEqual(self._code(self.CODE), want)
        got = []
        APP._renpy_scan_text("init python:\n" + "\n".join("    " + x for x in self.CODE.split("\n")) +
                             '\nlabel start:\n    $ note = "Bag is full"\n    "Hello."\n', got.append)
        self.assertEqual(sorted(APP._renpy_unescape(g) if g == "Hello." else g for g in got),
                         sorted(want + ["Bag is full", "Hello."]))

    def test_one_literal_is_kept_as_the_game_sees_it(self):
        self.assertEqual(self._code('"Battle Statistics\\n"'), ["Battle Statistics\n"])
        self.assertEqual(self._code('_("critic")'), ["critic"])

    def test_leftover_brackets_are_not_a_translation(self):
        self.assertIsNone(APP.restore_tokens("ضعيف⟦weak⟧", []))
        self.assertIsNone(APP.restore_tokens("⟦0⟧ ضعيف⟦weak⟧", ["{b}"]))
        self.assertEqual(APP.restore_tokens("⟦0⟧ ⟦G1⟧ هنا", ["{b}"]), "{b} ⟦G1⟧ هنا")
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        with open(os.path.join(root, "arabizer_ar.json"), "w", encoding="utf-8") as f:
            json.dump({"weak": "ضعيف⟦weak⟧", "i_loren deadly": "⟦i_loren⟧ قاتلة", "Attack": "هجوم", "⟦x⟧ a": "⟦x⟧ أ"}, f)
        with mock.patch.object(APP, "_game_cache_path", lambda g: os.path.join(root, "none.json")):
            self.assertEqual(APP.renpy_load_memory({"game_dir": root}), {"weak": "ضعيف", "Attack": "هجوم", "⟦x⟧ a": "⟦x⟧ أ"})


class RenpyWordOrder(unittest.TestCase):
    """Unveiling the Unknown (Ren'Py 8.2.2): «الكلمات معكوسة تبدأ من اليسار» — فحص الترتيب فشل (لا render_to_surface)
    فعكسنا الكلمات فوق ترتيب Ren'Py نفسه. بلا فحص: نتبع config.rtl."""

    def _run(self, rtl, has_render):
        import textwrap
        src = APP.RENPY_SCRIPT
        a = src.index("    _ar_need_rev = [None]")
        b = src.index("    def _ar_in_menu():")
        code = textwrap.dedent(src[a:b])

        class O(object):
            pass
        renpy = O()
        renpy.text = O()
        renpy.text.text = O()
        renpy.text.text.Text = lambda *a, **k: None
        if has_render:
            class Sf(object):
                def get_size(self):
                    return (100, 20)

                def get_at(self, xy):
                    return (0, 0, 0, 255 if xy[0] > 80 else 0)  # الألف على اليمين: اللعبة ترتّب بنفسها
            renpy.render_to_surface = lambda t: Sf()
        cfg = O()
        cfg.rtl = rtl
        diag = []
        g = {"renpy": renpy, "config": cfg, "_ar_diag": diag.append}
        exec(code, g)
        return g["_ar_need_reorder"](), diag

    def test_fallback_follows_config_rtl(self):
        self.assertEqual(self._run(True, False)[0], False)
        self.assertEqual(self._run(False, False)[0], True)

    def test_probe_still_used_when_available(self):
        self.assertEqual(self._run(True, True)[0], False)


class LibgdxTranslationPack(unittest.TestCase):
    """Tales of Androgyny (Java / libGDX): النصوص داخل ‎.jar‎ بنظام حزم الترجمة الرسمي. نكتب حزمة translations/ar
    (ملف اللعبة لا يتغير)، ونحافظ على صيغ ICU (select/plural والمتغيرات)."""

    def _game(self):
        import zipfile
        top = tempfile.mkdtemp(prefix="toa-")
        g = os.path.join(top, "Tales Of Androgyny Win64")
        os.makedirs(g)
        fx = os.path.join(H.FIXTURES, "libgdx_mini")
        jar = os.path.join(g, "TalesOfAndrogyny.jar")
        with zipfile.ZipFile(jar, "w") as z:
            z.write(os.path.join(fx, "strings.properties"), "translation/strings.properties")
            z.write(os.path.join(fx, "encounters.json"), "script/encounters.json")
            z.writestr("com/majalis/translation/TranslationManifest.class", b"\xca\xfe")
        _write(os.path.join(g, "TalesOfAndrogyny.json"), json.dumps(
            {"jrePath": "jre", "classPath": ["TalesOfAndrogyny.jar"], "mainClass": "com.majalis.Desktop", "vmArgs": ["-Xmx1G"]}))
        return top, g, jar

    def test_icu_units_and_rebuild(self):
        msg = "{1, select, you{You are} other{{1} is}} spanked {2} on {poss0} {3} cheek!"
        u = dict(APP.icu_units(msg))
        self.assertEqual(u[""], "{#c0} spanked {2} on {poss0} {3} cheek!")
        self.assertEqual(u["/c0:you"], "You are")
        self.assertEqual(u["/c0:other"], "{1} is")
        out = APP.icu_rebuild(msg, {"": "ضُرب {#c0} {2} على {3} {poss0}!", "/c0:you": "أنت", "/c0:other": "{1}"})
        self.assertEqual(out, "ضُرب {1, select, you {أنت} other {{1}}} {2} على {3} {poss0}!")
        pl = "{0, plural, =0{Never!} =1{1 time.} other{{0} times.}}"
        self.assertEqual(sorted(dict(APP.icu_units(pl))), ["/c0:=0", "/c0:=1", "/c0:other"])
        self.assertEqual(APP.icu_rebuild(pl, {}), "{0, plural, =0 {Never!} =1 {1 time.} other {{0} times.}}")

    def test_properties_escape_roundtrip(self):
        s = "مرحباً = {0}\nسطر"
        self.assertEqual(APP._props_unescape(APP._props_escape(s)), s)
        self.assertTrue(all(ord(c) < 128 for c in APP._props_escape(s)))

    def test_detect_arabize_pack_and_restore(self):
        top, g, jar = self._game()
        before = open(jar, "rb").read()
        info = APP.detect_game(top)
        self.assertEqual((info["engine"], os.path.abspath(info["root"])), ("libgdx", os.path.abspath(g)))
        old = APP._cached
        APP._cached = lambda *a, **k: (_ for _ in ()).throw(OSError("offline"))  # الخطوط: بلا إنترنت في الفحص
        try:
            res = APP.arabize_game(top, dict(APP.load_cfg(), provider="google"), APP.Callbacks(log=lambda m: None))
        finally:
            APP._cached = old
        self.assertTrue(res.get("ok"), res)
        self.assertGreater(res["total"], 100)
        pack = os.path.join(g, "translations", "ar")
        man = json.loads(_read(os.path.join(pack, "manifest.json")))
        self.assertTrue(H.has_arabic(man["languageName"]))
        props = _read(os.path.join(pack, "assets", "translation", "strings.properties"))
        line = [l for l in props.split("\n") if l.startswith("spanking.battle=")][0]
        val = APP._props_unescape(line.split("=", 1)[1])
        self.assertIn("{1, select, you {", val)
        self.assertIn("{poss0}", val)
        self.assertTrue(H.has_arabic(val))
        self.assertTrue(props.startswith("empty="))  # اللعبة تتجاهل أول سطر في الملف: يبقى في مكانه
        enc = json.loads(_read(os.path.join(pack, "assets", "script", "encounters.json")))
        texts = [e["text"] for e in enc["TROJA-INTRO"][:3]]
        self.assertTrue(texts and all(H.has_arabic(t) for t in texts), texts)
        self.assertEqual(enc["TROJA-INTRO"][0]["music"], "CREEPY_MUSIC")
        self.assertEqual(open(jar, "rb").read(), before)  # ملف اللعبة نفسه لم يتغير
        APP.restore_original(top)
        self.assertFalse(os.path.exists(os.path.join(g, "translations")))
        self.assertFalse(os.path.exists(os.path.join(g, "_arabizer_work")))

    def test_launch_with_java(self):
        if os.name == "nt":
            self.skipTest("Windows يشغّل ملف exe اللعبة")
        top, g, jar = self._game()
        how = APP.find_launch({"path": top, "engine": "libgdx", "launch": "direct"})
        self.assertEqual(how, {"kind": "java", "target": g})
        d, c = APP.packr_config(top)
        cmd = APP.java_launch_cmd(d, c, "/x/java")
        self.assertEqual(cmd[:2], ["/x/java", "-Xmx1G"])
        self.assertEqual(cmd[-3:], ["-cp", jar, "com.majalis.Desktop"])


class LibContentRoot(unittest.TestCase):
    """تقرير Tales of Androgyny: التعريب تمّ في مجلد المحتوى («…/Tales Of Androgyny Win64») فأُنشئت لعبة ثانية
    وبقيت اللعبة الأصلية في المكتبة «غير معرّبة». الآن تُحدَّث اللعبة الأصلية وتُدمج النسخة الزائدة."""

    def test_update_goes_to_owner(self):
        top = os.path.join(HOME, "Games", "itch", "ToA")
        sub = os.path.join(top, "ToA Win64")
        os.makedirs(sub, exist_ok=True)
        _write(os.path.join(sub, "game.jar"), "x")
        APP.lib_add_discovered({"name": "Tales of Androgyny", "path": top, "engine": "custom", "label": "مخصص"})
        APP.lib_set(top, playtime=600)
        items = APP.lib_load() + [{"name": "ToA Win64", "path": sub, "engine": "libgdx", "total": 5, "done": 1}]
        APP.lib_save(items)
        old = APP.detect_game
        APP.detect_game = lambda p, *a, **k: dict(old(p, *a, **k), root=sub) if os.path.abspath(p) == top else old(p, *a, **k)
        try:
            APP.lib_update({"root": sub, "engine": "libgdx", "label": "Java / libGDX"}, 45076, 45076)
        finally:
            APP.detect_game = old
        e = APP.lib_get(top)
        self.assertEqual((e["total"], e["done"], e["engine"]), (45076, 45076, "libgdx"))
        self.assertEqual((e["name"], e.get("playtime")), ("Tales of Androgyny", 600))
        self.assertIsNone(APP.lib_get(sub))  # لا لعبة ثانية

    def test_repair_existing(self):
        top = os.path.join(HOME, "Games", "itch", "ToA2")
        sub = os.path.join(top, "Win64")
        os.makedirs(sub, exist_ok=True)
        APP.lib_add_discovered({"name": "ToA2", "path": top, "engine": "custom", "label": "مخصص"})
        mf = os.path.join(HOME, "mem_toa2.json")
        with open(mf, "w", encoding="utf-8") as f:
            json.dump({"Hello there": "مرحباً", "Bye": "وداعاً", "x": ""}, f)
        old_d, old_m = APP.detect_game, APP.tr_memory_path
        APP.detect_game = lambda p, *a, **k: ({"root": sub, "engine": "libgdx", "label": "Java"}
                                              if os.path.abspath(p) in (top, sub) else old_d(p, *a, **k))
        APP.tr_memory_path = lambda r: mf if os.path.abspath(r) == sub else old_m(r)
        try:
            self.assertGreaterEqual(APP.lib_repair_content_roots(), 1)
        finally:
            APP.detect_game, APP.tr_memory_path = old_d, old_m
        e = APP.lib_get(top)
        self.assertEqual((e["total"], e["done"], e["engine"]), (3, 2, "libgdx"))

    def test_pack_folder_not_merged(self):
        pack = os.path.join(HOME, "Games", "PackX")
        inner = os.path.join(pack, "Inner")
        os.makedirs(inner, exist_ok=True)
        _write(os.path.join(inner, "game.txt"), "x")
        APP.lib_add_discovered({"name": "PackX", "path": pack, "engine": "custom", "label": ""})
        APP.lib_update({"root": inner, "engine": "renpy", "label": "Ren'Py"}, 10, 10)
        self.assertEqual(APP.lib_get(inner)["total"], 10)
        self.assertEqual(APP.lib_get(pack).get("total") or 0, 0)


    def test_same_folder_two_paths_one_game(self):
        """ستيم دك: «بعد تعريب اللعبة تظهر نسخة ثانية منها». نفس المجلد بمسارين (رابط إلى بطاقة الذاكرة)
        لا يصير لعبتين، لا عند الإضافة ولا عند التعريب."""
        real = os.path.join(HOME, "sdcard", "steamapps", "common", "Leanna")
        os.makedirs(real, exist_ok=True)
        _write(os.path.join(real, "Game.exe"), "x")
        link = os.path.join(HOME, "mmcblk0p1")
        if not os.path.exists(link):
            os.symlink(os.path.join(HOME, "sdcard"), link)
        via = os.path.join(link, "steamapps", "common", "Leanna")
        APP.lib_add_discovered({"name": "Leanna", "path": via, "engine": "wolf", "label": "WOLF", "source": "Steam",
                                "appid": "1013870"})
        self.assertFalse(APP.lib_add_discovered({"name": "Leanna", "path": real, "engine": "wolf", "label": "WOLF"}))
        APP.lib_update({"root": real, "engine": "wolf", "label": "WOLF RPG Editor"}, 5, 5)
        same = [x for x in APP.lib_load() if os.path.realpath(x.get("path", "")) == os.path.realpath(real)]
        self.assertEqual(len(same), 1, same)
        self.assertEqual((same[0]["done"], same[0].get("source"), same[0].get("appid")), (5, "Steam", "1013870"))
        # مكتبة فيها النسختان من إصدار سابق: التعريب التالي يدمجهما
        items = APP.lib_load()
        items.append({"name": "Leanna", "path": via, "engine": "wolf", "source": "Steam", "appid": "1013870"})
        APP.lib_save(items)
        APP.lib_update({"root": real, "engine": "wolf", "label": "WOLF RPG Editor"}, 6, 6)
        same = [x for x in APP.lib_load() if os.path.realpath(x.get("path", "")) == os.path.realpath(real)]
        self.assertEqual(len(same), 1, same)
        self.assertEqual(same[0]["done"], 6)

    def test_stored_duplicates_merge_on_load(self):
        """تقارير ستيم دك 5.131.2 (library_same_game.json): النسختان محفوظتان في المكتبة من قبل، فلا تُدمجان
        إلا بإعادة التعريب. ‎~/.steam/steam‎ رابط إلى ‎~/.local/share/Steam‎ (Digimon)، وألعاب WOLF أُضيفت قديماً
        بمجلد Data ثم بمجلد اللعبة (Sister Travel). المكتبة تعرض لعبة واحدة لكل منها بلا أي تعريب."""
        share = os.path.join(HOME, "dk", ".local", "share", "Steam")
        game = os.path.join(share, "steamapps", "common", "Digimon")
        os.makedirs(game, exist_ok=True)
        steam = os.path.join(HOME, "dk", ".steam")
        os.makedirs(steam, exist_ok=True)
        if not os.path.exists(os.path.join(steam, "steam")):
            os.symlink(share, os.path.join(steam, "steam"))
        via = os.path.join(steam, "steam", "steamapps", "common", "Digimon")
        wolf = os.path.join(HOME, "dk", "sd", "steamapps", "common", "Sister")
        os.makedirs(os.path.join(wolf, "Data"), exist_ok=True)
        keep = [x for x in APP.lib_load() if "/dk/" not in x.get("path", "").replace("\\", "/")]
        APP.lib_save(keep + [
            {"name": "Digimon", "path": game, "engine": "unity", "total": 0, "done": 0, "added": 200.0,
             "appid": "871980"},
            {"name": "Digimon", "path": via, "engine": "unity", "total": 39, "done": 39, "added": 100.0,
             "appid": "871980", "playtime": 50.0},
            {"name": "Sister", "path": wolf, "engine": "wolf", "total": 9944, "done": 27, "added": 300.0,
             "appid": "959890"},
            {"name": "Sister", "path": os.path.join(wolf, "Data"), "engine": "wolf", "total": 10193,
             "done": 10193, "added": 150.0, "appid": "959890", "screen_tr": False},
            {"name": "Other", "path": os.path.join(wolf, "Data", "Other"), "engine": "wolf", "appid": "1"},
        ])
        items = APP.lib_load()
        dig = [x for x in items if x.get("appid") == "871980"]
        self.assertEqual(len(dig), 1, dig)
        self.assertEqual((dig[0]["done"], dig[0].get("playtime")), (39, 50.0))
        sis = [x for x in items if x.get("appid") == "959890"]
        self.assertEqual(len(sis), 1, sis)
        self.assertEqual(os.path.abspath(sis[0]["path"]), os.path.abspath(wolf))  # مجلد اللعبة لا Data
        self.assertIs(sis[0].get("screen_tr"), False)
        self.assertEqual(len([x for x in items if x.get("appid") == "1"]), 1)  # لعبة أخرى داخل المجلد تبقى
        APP.lib_save(keep)

class ReportGameShots(unittest.TestCase):
    """صور اللعبة تصل في التقرير بلا خطوات: لقطات ستيم (Steam+R1 / F12) ولقطات البرنامج (Ctrl+Shift+S)."""

    def setUp(self):
        self.steam = os.path.join(HOME, "shots-steam")
        self.ud = os.path.join(self.steam, "userdata", "123")
        self.addCleanup(shutil.rmtree, self.steam, True)
        self.addCleanup(shutil.rmtree, os.path.join(APP.CACHE_DIR, "shots"), True)
        p = mock.patch.object(APP, "steam_roots", lambda: [self.steam])
        p.start()
        self.addCleanup(p.stop)

    def shot(self, sid, name, age=0):
        d = os.path.join(self.ud, "760", "remote", str(sid), "screenshots")
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, name)
        with open(f, "wb") as fh:
            fh.write(b"\xff\xd8\xff\xe0jpg")
        t = time.time() - age
        os.utime(f, (t, t))
        return f

    def test_steam_and_own_shots(self):
        e = {"name": "Digimon", "path": os.path.join(HOME, "g", "Digimon"), "appid": "871980", "gid": "abc"}
        new = self.shot(871980, "b.jpg", age=60)
        old = self.shot(871980, "a.jpg", age=3 * 3600)  # قبل ساعات: ليست من هذه الجلسة
        self.shot(1234, "other.jpg")  # لعبة أخرى
        own = APP.save_game_shot(e, b"\x89PNG\r\n\x1a\nown")
        got = APP.game_shots(e)
        self.assertEqual(got, [own, new])  # الأحدث أولاً
        self.assertNotIn(old, got)
        out = APP.make_report(e)  # بلا وصف (الشاشة الكبيرة): الصور تصل وحدها
        import zipfile
        names = zipfile.ZipFile(out).namelist()
        self.assertEqual(len([n for n in names if n.startswith("user/")]), 2, names)
        mine = os.path.join(HOME, "mine.png")
        with open(mine, "wb") as fh:
            fh.write(b"\x89PNG\r\n\x1a\nm")
        out = APP.make_report(e, {"kind": "boxes", "text": "مربعات", "images": [mine]})
        names = [n for n in zipfile.ZipFile(out).namelist() if n.startswith("user/")]
        self.assertEqual(len(names), 1, names)  # اختار صوره بنفسه: لا نضيف غيرها

    def test_shortcut_game_shots(self):
        """لعبة خارجية أضافها البرنامج لستيم: لقطاتها تحت رقم الاختصار (32 أو 64 بت)."""
        root = os.path.join(HOME, "g", "Sister Travel")
        e = {"name": "Sister Travel", "path": root}
        cfgd = os.path.join(self.ud, "config")
        os.makedirs(cfgd, exist_ok=True)
        with open(os.path.join(cfgd, "shortcuts.vdf"), "wb") as fh:
            fh.write(b"\x00shortcuts\x00" + APP._vdf_entry(0, [("appid", 0x9ABCDEF0), ("AppName", "Sister Travel"),
                                                               ("Exe", '"%s"' % os.path.join(root, "Game.exe"))])
                     + b"\x08\x08")
        a = self.shot(0x9ABCDEF0, "s32.jpg", age=10)
        b = self.shot((0x9ABCDEF0 << 32) | 0x02000000, "s64.jpg", age=20)
        self.assertEqual(APP.game_shots(e), [a, b])


class ReportNote(unittest.TestCase):
    """وصف المستخدم ونوع المشكلة وصوره تدخل التقرير، ويعرضها report_summary أولاً."""

    def test_note_in_zip_and_summary(self):
        import zipfile
        img = os.path.join(HOME, "shot.png")
        with open(img, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\nfake")
        out = APP.make_report({"name": "Note Game", "path": HOME}, {"kind": "boxes", "text": "مربعات في القائمة",
                                                                   "images": [img]})
        z = zipfile.ZipFile(out)
        note = z.read("user_note.txt").decode("utf-8")
        self.assertIn("مربعات أو حروف منفصلة", note)
        self.assertIn("مربعات في القائمة", note)
        self.assertTrue(any(n.startswith("user/1_shot") for n in z.namelist()))
        self.assertIn("Screen OCR:", z.read("system.txt").decode("utf-8"))  # هل أداة قراءة الشاشة جاهزة؟
        r = subprocess.run([sys.executable, os.path.join(H.REPO, "tools", "report_summary.py"), out,
                            "--out", os.path.join(HOME, "rs")], capture_output=True, text=True, timeout=60)
        self.assertIn("وصف المستخدم", r.stdout)
        self.assertLess(r.stdout.index("وصف المستخدم"), r.stdout.index("الجهاز والإصدار"))


class GameStoreKind(unittest.TestCase):
    """شعار المنصة على غلاف اللعبة: من appid أو المصدر أو المسار."""

    def test_kinds(self):
        f = APP.qt_gui.__code__  # الدالة داخل qt_gui: نفحص منطقها بنسخة مطابقة من النص
        src = open(H.APP, encoding="utf-8").read()
        body = src[src.index("    def game_store_kind(it):"):src.index("    return None", src.index("    def game_store_kind(it):"))
                   + len("    return None")]
        ns = {}
        exec(__import__("textwrap").dedent(body), ns)
        g = ns["game_store_kind"]
        self.assertEqual(g({"appid": "1"}), "steam")
        self.assertEqual(g({"path": "/Users/a/Games/itch/ToA"}), "itch")
        self.assertEqual(g({"source": "GOG", "path": "/x"}), "gog")
        self.assertEqual(g({"path": "/Games/Legendary/Hades"}), "epic")
        self.assertIsNone(g({"path": "/Users/a/Games/Adults/RenPy/X"}))
        self.assertTrue(f is not None)


class PluginCodesIntact(unittest.TestCase):
    """تقرير Island Saga: خيار «\\picture[fasttravel_1]» (SRD_PictureChoices) ظهر «صورة[fasttravel_1]»
    بدل الصورة. ترجمة فقدت رمز إضافة لا تُكتب في اللعبة، وتُعاد ترجمتها."""

    def test_lost_plugin_code_rejected(self):
        src = "\\picture[fasttravel_1]"
        self.assertFalse(APP.code_intact(src, "\\صورة[fasttravel_1]"))
        self.assertFalse(APP.code_intact(src, "صورة[fasttravel_1]"))
        self.assertTrue(APP.code_intact(src, src))
        self.assertTrue(APP.code_intact("\\picture[town] Go", "\\picture[town] اذهب"))
        # \\n[2] يُكتب كلمة قبل الترجمة عمداً (أسماء القرابة): لا يُرفض
        self.assertTrue(APP.code_intact("Hi \\n[2]", "مرحباً أختي"))

    def test_bad_memory_not_written(self):
        tmp = tempfile.mkdtemp(prefix="pic-")
        try:
            root = H.copy_fixture("rpgmv_mini", tmp)
            d = os.path.join(root, "www", "data")
            m = json.loads(_read(os.path.join(d, "Map001.json")))
            ch = ["\\picture[fasttravel_1]", "\\picture[fasttravel_2] Town"]
            m["events"][1]["pages"][0]["list"][0:0] = [{"code": 102, "indent": 0, "parameters": [ch, -1, 0, 2, 0]}]
            _write(os.path.join(d, "Map001.json"), json.dumps(m))
            res = APP.arabize_game(root, dict(APP.load_cfg(), provider="google"),
                                   APP.Callbacks(log=lambda x: None, status=lambda x: None))
            self.assertTrue(res.get("ok"), res)
            proj = res["proj"]
            self.assertNotIn(ch[1], proj.missing())
            proj.memory[ch[1]] = "صورة[fasttravel_2] مدينة"  # ترجمة قديمة/مشتركة فقدت الرمز
            self.assertIn(ch[1], proj.missing())  # تُعاد ترجمتها
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class WineDownloadName(unittest.TestCase):
    """Gcenx أعاد تسمية ملفات Wine للماك (osx64 ← macos-x64) فصار رابط التنزيل القديم 404."""

    def test_url(self):
        self.assertTrue(APP.WINE_URL.endswith("/wine-staging-%s-macos-x64.tar.xz" % APP.WINE_TAG), APP.WINE_URL)
class ArchiveOnlyFolder(unittest.TestCase):
    """تقرير Futa Concoction: مجلد اللعبة فيه FutaConcoctionCh5P3Win_Public.rar فقط ← «لم أتعرف على محرك».
    الرسالة الآن تقول إن اللعبة لم تُفك بعد."""

    def test_note(self):
        tmp = tempfile.mkdtemp(prefix="arc-")
        try:
            open(os.path.join(tmp, "FutaConcoctionCh5P3Win_Public.rar"), "wb").write(b"Rar!\x1a\x07\x00")
            open(os.path.join(tmp, ".arabizer_id"), "w").write("x")
            d = APP.detect_game(tmp)
            self.assertEqual(d["engine"], "custom")
            self.assertIn("FutaConcoctionCh5P3Win_Public.rar", d["note"])
            for i in range(4):
                open(os.path.join(tmp, "f%d.txt" % i), "w").write("x")
            self.assertNotIn(".rar", APP.detect_game(tmp)["note"])  # مجلد لعبة فيه ملفات أخرى: الرسالة العادية
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class GameInSubfolder(unittest.TestCase):
    """تقرير Futa Concoction الثاني: بعد فك الـ rar صار المجلد «Futa Concoction/» (RPG Maker MZ) مع ملفات txt والأرشيف.
    كان «لم أتعرف على محرك»، وتُشغَّل Game.exe عبر Wine فتظهر شاشة بيضاء. الآن تُعرف من المجلد الفرعي وتعمل بـ NW.js."""

    def test_detect_and_launch(self):
        tmp = tempfile.mkdtemp(prefix="sub-")
        try:
            top = os.path.join(tmp, "Futa Concoction")
            os.makedirs(top)
            H.copy_fixture("rpgmv_mini", top)
            game = os.path.join(top, "rpgmv_mini")
            _write(os.path.join(game, "www", "js", "rpg_core.js"), "//")
            for n in ("SaveInstructions.txt", "HowToSetupSound.txt", "FutaConcoctionCh5P3Win_Public.rar"):
                open(os.path.join(top, n), "w").write("x")
            d = APP.detect_game(top)
            self.assertEqual(d["engine"], "rpgmaker", d.get("note"))
            self.assertTrue(os.path.abspath(d["root"]).startswith(os.path.abspath(game)), d["root"])
            self.assertEqual(APP.rpgm_app_dir(game), game)
            if os.name != "nt":
                self.assertEqual((APP.find_launch({"path": top}) or {}).get("kind"), "nwjs")
            # التقرير الثالث (5.100.4): مستويان (FutaConcoctionCh5P3Win/Futa Concoction) ومجلد save بجانب اللعبة
            outer = os.path.join(tmp, "Outer")
            os.makedirs(os.path.join(outer, "FutaConcoctionCh5P3Win"))
            shutil.move(top, os.path.join(outer, "FutaConcoctionCh5P3Win", "Futa Concoction"))
            top = os.path.join(outer, "FutaConcoctionCh5P3Win", "Futa Concoction")
            game = os.path.join(top, "rpgmv_mini")
            os.makedirs(os.path.join(top, "save"))
            d = APP.detect_game(outer)
            self.assertEqual(d["engine"], "rpgmaker", d.get("note"))
            if os.name != "nt":
                self.assertEqual((APP.find_launch({"path": outer}) or {}).get("target"), game)
            open(os.path.join(top, "Game.exe"), "w").write("MZ")  # ملف لعبة بجانب المجلد: ليس مجلداً فرعياً وحيداً
            self.assertIsNone(APP.game_subdir(top))
            web = os.path.join(tmp, "web")  # تقرير MILFs In Your Area: نسخة ويب من Ren'Py
            os.makedirs(os.path.join(web, "game", "images"))
            for n in ("renpy.wasm", "game.zip", "index.html", "renpy.data"):
                open(os.path.join(web, n), "w").write("x")
            self.assertIn("نسخة الويب", APP.detect_game(web)["note"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class RpgmEditorNames(unittest.TestCase):
    """أسماء الأحداث المشتركة يكتبها المطوّر لنفسه في المحرر: ربع ما نسخه المستخدم إلى المحادثة كان منها."""

    def test_common_event_names_not_extracted(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "www", "data"))
            p = os.path.join(d, "www", "data", "CommonEvents.json")
            data = [None, {"id": 1, "name": "Open the main menu", "switchId": 1, "trigger": 0,
                           "list": [{"code": 401, "indent": 0, "parameters": ["The gate is open now."]},
                                    {"code": 320, "indent": 0, "parameters": [1, "Harold the Brave"]},
                                    {"code": 0, "indent": 0, "parameters": []}]}]
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f)
            h = APP.RpgMakerHandler()
            rows = h.extract(p)
            self.assertEqual([t for _i, t in rows], ["The gate is open now.", "Harold the Brave"])
            h.write(p, p, {i: "نص عربي" for i, _t in rows})
            out = json.loads(_read(p))[1]
            self.assertEqual(out["name"], "Open the main menu")
            self.assertEqual(out["list"][0]["parameters"], ["نص عربي"])
            q = os.path.join(d, "www", "data", "Items.json")
            with open(q, "w", encoding="utf-8") as f:
                json.dump([None, {"id": 1, "name": "Healing herb", "description": "Restores some health."}], f)
            self.assertEqual([t for _i, t in h.extract(q)], ["Healing herb", "Restores some health."])


class HtmlEntitiesInReply(unittest.TestCase):
    """رد المترجم أحياناً مهرّب كصفحة ويب (&gt; مكان >): يُفك، إلا ما كان في نص اللعبة نفسه."""

    def test_entities(self):
        fix = APP.repair_translation
        self.assertEqual(fix("Level >= 10 & up", "المستوى &gt;= 10 &amp; أعلى"), "المستوى >= 10 & أعلى")
        self.assertEqual(fix("\"Hi\", it's me", "&quot;مرحباً&quot;، أنا&#39;"), "\"مرحباً\"، أنا'")
        self.assertEqual(fix("Salt &amp; stone", "ملح &amp; حجر"), "ملح &amp; حجر")
        self.assertEqual(fix("A plain line", "سطر عادي"), "سطر عادي")


class RpgmRewrapLro(unittest.TestCase):
    """تقرير Futa Concoction (VisuMZ MessageCore): السطر الثاني من رسالة ظهر بكلمات مقلوبة. العربي مجهّز بترتيب العرض
    وكل سطر يبدأ بـ LRO، والإضافة تعيد لفّ الأسطر فيبدأ سطر جديد بلا LRO ويقلبه المتصفح. كل جزء يُرسم يأخذ LRO."""

    def test_drawtext_prefixes_lro(self):
        import shutil as _sh
        import subprocess as _sp
        if not _sh.which("node"):
            self.skipTest("node غير متاح")
        js = APP.RPGM_LIVE_JS.replace("__PORT__", "1").replace("__MODE__", "reshape_reverse_lro") \
            .replace("__WRAP__", "0").replace("__NAMES__", "{}")
        prog = ("var window={};var drawn=[];function Bitmap(){};Bitmap.prototype.drawText=function(t){drawn.push(t)};"
                "var XMLHttpRequest=function(){this.open=function(){};this.send=function(){throw 1}};\n" + js +
                "\nvar b=new Bitmap();b.drawText('\\uFEE6\\uFEDC\\uFEDF\\uFEED');b.drawText('\\u202D\\uFEE6\\uFEDC');"
                "b.drawText('Hello');console.log(JSON.stringify(drawn));process.exit(0);")
        r = _sp.run(["node", "-e", prog], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(out, ["\u202d\ufee6\ufedc\ufedf\ufeed", "\u202d\ufee6\ufedc", "Hello"])


class RpgmLiveJapanese(unittest.TestCase):
    """تقرير Miyuki-san: نصوص إضافات اللعبة اليابانية (القوائم والألعاب المصغّرة) بقيت يابانية: الترجمة الحية
    كانت تتجاهل كل نص بلا حروف لاتينية، ولا ترى ما يُرسم على اللوحة مباشرة."""

    def test_japanese_sent_and_canvas(self):
        import shutil as _sh
        import subprocess as _sp
        if not _sh.which("node"):
            self.skipTest("node غير متاح")
        js = APP.RPGM_LIVE_JS.replace("__PORT__", "1").replace("__MODE__", "reshape_reverse_lro") \
            .replace("__WRAP__", "0").replace("__NAMES__", "{}")
        prog = ("var window={};var sent=[];var drawn=[];function Bitmap(){};Bitmap.prototype.drawText=function(t){drawn.push(t)};"
                "function CanvasRenderingContext2D(){};CanvasRenderingContext2D.prototype.fillText=function(t){drawn.push(t)};"
                "var XMLHttpRequest=function(){var me=this;this.open=function(m,u,a){me.u=u;me.a=a};"
                "this.send=function(){var q=decodeURIComponent(me.u.split('text=')[1]);sent.push(q);"
                "if(!me.a){me.status=200;me.responseText='\\uFEE6'}}};\n" + js +
                "\nvar c=new CanvasRenderingContext2D();c.fillText('家事 4/4');c.fillText('A');c.fillText('Score 10');"
                "var b=new Bitmap();b.drawText('おつかい');"
                "console.log(JSON.stringify({sent:sent,want:[window.Arabizer_tr('\\\\N<ミユキ>…',true)]}));process.exit(0);")
        r = _sp.run(["node", "-e", prog], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(out["sent"], ["家事 4/4", "おつかい"])  # اللاتيني على اللوحة لا يُرسل من هنا
        self.assertEqual(out["want"], ["\\N<ミユキ>…"])  # رموز واسم فقط: لا شيء يُترجم


class RpgmSpeakerTag(unittest.TestCase):
    """Demonheart: Hunters: إضافة الحوار تقرأ «[الاسم]: النص»، وتحذف فواصل الأسطر ثم تلفّ بنفسها:
    ظهرت لوحة الاسم فارغة، وأسطر الجملة متداخلة."""
    PLUGIN = r"""
    Window_Message.prototype.convertNameBox = function (t) {
        var w = this; return t.replace(/\[(.*?)\]:\s*/gi, function () { w.who = arguments[1]; return ""; }); };
    Window_Base.prototype.setWordWrap = function (t) {
        this._wordWrap = /<WordWrap>/i.test(t);
        return t.replace(/<WordWrap>/gi, "").replace(/[\n\r]+/g, "").replace(/<br>/gi, "\n"); };
    Window_Base.prototype.checkWordWrap = function () { return true; };
    """

    def test_name_and_line_order(self):
        import shutil as _sh
        import subprocess as _sp
        tmp = tempfile.mkdtemp(prefix="spk-")
        try:
            www = os.path.join(tmp, "www")
            os.makedirs(os.path.join(www, "data"))
            os.makedirs(os.path.join(www, "js", "plugins"))
            with open(os.path.join(www, "js", "plugins", "Convo.js"), "w", encoding="utf-8") as f:
                f.write(self.PLUGIN)
            src = "[Raze]: For centuries I endured this torment until my will broke the chains."
            ar = "[راز]: لعدة قرون تحملت هذا العذاب حتى كسرت إرادتي السلاسل."
            with open(os.path.join(www, "data", "CommonEvents.json"), "w", encoding="utf-8") as f:
                json.dump([None, {"id": 1, "list": [{"code": 401, "indent": 0, "parameters": [src]}]}], f)
            p = APP.Project()
            p.add([os.path.join(www, "data")], log=lambda m: None)
            p.memory = {src: ar}
            p.export(os.path.join(tmp, "out"), "reshape_reverse_lro", 0, log=lambda m: None)
            fp = next(os.path.join(a, x) for a, _, fs in os.walk(os.path.join(tmp, "out")) for x in fs)
            with open(fp, encoding="utf-8") as f:
                t = json.load(f)[1]["list"][0]["parameters"][0]
            name = APP.arabize("راز", "reshape_reverse_lro")
            self.assertTrue(t.startswith("[%s]: " % name), ascii(t))
            if not _sh.which("node"):
                return
            js = APP.RPGM_LIVE_JS.replace("__PORT__", "1").replace("__MODE__", "reshape_reverse_lro") \
                .replace("__WRAP__", "0").replace("__NAMES__", "{}")
            prog = ("var window={};function Window_Base(){};function Window_Message(){};"
                    "Window_Message.prototype=Object.create(Window_Base.prototype);"
                    "Window_Base.prototype.standardFontSize=function(){return 20};Window_Base.prototype.textPadding=function(){return 0};"
                    "Window_Message.prototype.newLineX=function(){return 0};Window_Message.prototype.startMessage=function(){};" +
                    self.PLUGIN + js + "\nvar w=new Window_Message();w.contents={width:300,fontSize:20,"
                    "measureTextWidth:function(s){return s.length*10}};var t=" + json.dumps("<WordWrap>" + t) + ";"
                    "var o=w.convertNameBox(w.setWordWrap(t));console.log(JSON.stringify({who:w.who,rows:o.split('\\n'),"
                    "ww:w._wordWrap,cw:w.checkWordWrap({text:o})}));process.exit(0);")
            r = _sp.run(["node", "-e", prog], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            o = json.loads(r.stdout.strip().splitlines()[-1])
            self.assertEqual(o["who"], name)
            self.assertFalse(o["ww"] or o["cw"])
            self.assertGreater(len(o["rows"]), 1)
            words = [w_ for row in o["rows"] for w_ in row.replace("\u202d", "").split(" ")[::-1]]  # ترتيب القراءة
            want = APP.arabize(ar.split(": ", 1)[1], "reshape_reverse_lro").replace("\u202d", "").split(" ")[::-1]
            self.assertEqual(words, want)
            self.assertTrue(all(len(row) - 1 <= 30 for row in o["rows"]), o["rows"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class RenpyWeb(unittest.TestCase):
    """تقرير MILFs In Your Area: نسخة الويب من Ren'Py (renpy.wasm + game.zip) كانت «لم أتعرف على محرك».
    تُفك game.zip نسخةً، تُعرّب بطريقة Ren'Py، وتُضاف ملفات التعريب إلى game.zip (الأصل محفوظ)، وتُشغَّل بخادم محلي."""

    def test_detect_arabize_pack_serve(self):
        import zipfile
        import urllib.request
        tmp = tempfile.mkdtemp(prefix="rpweb-")
        try:
            g = os.path.join(tmp, "WebVN")
            os.makedirs(os.path.join(g, "game", "images"))
            for n, b in (("renpy.wasm", b"\0asm"), ("renpy.data", b"x"), ("index.html", b"<html>web</html>")):
                open(os.path.join(g, n), "wb").write(b)
            src = os.path.join(H.FIXTURES, "renpy_mini", "game", "script.rpy")
            with zipfile.ZipFile(os.path.join(g, "game.zip"), "w") as z:
                z.write(src, "game/script.rpy")
            orig = open(os.path.join(g, "game.zip"), "rb").read()
            d = APP.detect_game(g)
            self.assertEqual(d["engine"], "renpy", d.get("note"))
            self.assertTrue(d.get("renpy_web") and os.path.isfile(os.path.join(d["game_dir"], "script.rpy")))
            res = APP.arabize_game(g, dict(APP.load_cfg(), provider="google"),
                                   APP.Callbacks(log=lambda m: None, status=lambda m: None))
            self.assertTrue(res.get("ok"), res)
            with zipfile.ZipFile(os.path.join(g, "game.zip")) as z:
                names = set(z.namelist())
                mem = json.loads(z.read("game/arabizer_ar.json").decode("utf-8"))
            self.assertTrue({"game/script.rpy", "game/zz_arabizer.rpy", "game/arabizer_ar.json"} <= names, names)
            self.assertTrue(mem and all(H.has_arabic(v) for v in mem.values()))
            self.assertEqual(open(os.path.join(g, APP.BACKUP_DIR, "game.zip"), "rb").read(), orig)  # الأصل محفوظ
            self.assertEqual((APP.find_launch({"path": g}) or {}).get("kind"), "web")
            url = APP.renpy_web_serve(g)
            self.assertEqual(urllib.request.urlopen(url, timeout=10).read(), b"<html>web</html>")
            # إعادة التعريب: تبدأ من game.zip الأصلي (لا تكرر الملفات)
            APP.arabize_game(g, dict(APP.load_cfg(), provider="google"),
                             APP.Callbacks(log=lambda m: None, status=lambda m: None))
            with zipfile.ZipFile(os.path.join(g, "game.zip")) as z:
                self.assertEqual(sum(1 for n in z.namelist() if n == "game/zz_arabizer.rpy"), 1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class ScreenTranslateWaits(unittest.TestCase):
    """سجلات ترجمة الشاشة (2026-12-24 و26): 90 ترجمة انتظرت 20 إلى 112 ثانية. طلب واحد لا يصله رد كان يوقف كل ما بعده."""

    def setUp(self):
        self.stop = threading.Event()  # يحرر الطلبات المعلقة بعد الفحص
        self.addCleanup(self.stop.set)
        self.sent = []
        self.got = {}
        self.srv = APP.LiveServer(lambda: APP.Translator("google", source_lang="en"))
        self.st = APP.ScreenTranslator(self.srv, patience=0.4)
        self.addCleanup(self.st.close)
        for p in (mock.patch.object(APP.Translator, "_google", self._google()),
                  mock.patch.object(APP.Translator, "_ms_call", self._ms())):
            p.start()
            self.addCleanup(p.stop)
        self.hang = {"google": 0, "ms": 0}
        self.fail = set()

    def _svc(self, name, text):
        self.sent.append((name, text))
        if name in self.fail:
            raise RuntimeError("down")
        if self.hang[name] > 0:
            self.hang[name] -= 1
            self.stop.wait(20)
            raise RuntimeError("timed out")

    def _google(self):
        def f(tr, q):
            self._svc("google", q)
            return "\n".join("جوجل " + H.fake_arabic(x) for x in q.split("\n"))
        return f

    def _ms(self):
        def f(tr, texts):
            self._svc("ms", "\n".join(texts))
            return ["مايكرو " + H.fake_arabic(x) for x in texts]
        return f

    def ask(self, *texts, wanted=None):
        for t in texts:
            self.st.submit(t, lambda tr, err, t=t: self.got.__setitem__(t, (tr, err)), wanted)

    def wait(self, *texts, limit=5):
        t0 = time.time()
        while not all(t in self.got for t in texts):
            self.assertLess(time.time() - t0, limit, "لم تصل: %s" % [t for t in texts if t not in self.got])
            time.sleep(0.01)
        return time.time() - t0

    def test_one_hung_request_moves_to_the_other_service(self):
        self.hang["google"] = 1
        a = ["The old bridge is closed today.", "Bring me three red apples."]
        self.ask(*a)
        self.assertLess(self.wait(*a), 2)
        self.assertTrue(all(self.got[t][0].startswith("مايكرو") for t in a), self.got)
        # والخدمة التي علِقت لا تُنتظر من جديد مع كل جملة
        self.ask("Nobody answered the door.")
        self.assertLess(self.wait("Nobody answered the door."), 0.35)

    def test_new_screen_does_not_wait_for_the_stuck_one(self):
        self.hang["google"], self.hang["ms"] = 1, 1
        self.ask("The old bridge is closed today.")
        time.sleep(0.25)
        self.ask("Bring me three red apples.")
        self.assertLess(self.wait("Bring me three red apples."), 0.4)

    def test_both_down_fails_soon_with_the_reason(self):
        self.fail = {"google", "ms"}
        self.ask("The old bridge is closed today.")
        self.assertLess(self.wait("The old bridge is closed today."), 2)
        tr, err = self.got["The old bridge is closed today."]
        self.assertIsNone(tr)
        self.assertIn("google", err)
        self.assertIn("ms_free", err)
        self.assertEqual(len(self.sent), 2)  # محاولة واحدة لكل خدمة، لا ثلاث محاولات بينها انتظار

    def test_text_that_left_the_screen_is_not_sent(self):
        self.ask("The old bridge is closed today.", wanted=lambda: False)
        self.wait("The old bridge is closed today.")
        self.assertEqual(self.got["The old bridge is closed today."], (None, ""))
        self.assertEqual(self.sent, [])

    def test_saved_in_the_shared_memory_and_reused(self):
        self.ask("Bring me three red apples.")
        self.wait("Bring me three red apples.")
        self.assertIn("Bring me three red apples.", self.srv.memory)
        n = len(self.sent)
        self.got.clear()
        self.ask("Bring me three red apples.")
        self.wait("Bring me three red apples.")
        self.assertEqual(len(self.sent), n)

    def test_model_on_the_device_never_goes_online(self):
        self.srv.get_translator = lambda: APP.Translator("ollama", model="m", source_lang="en")
        self.assertEqual([t.provider for t in self.st.services(self.srv.get_translator())], ["ollama"])


class ScreenSceneContext(unittest.TestCase):
    """ترجمة الشاشة، المرحلة 7: معنى النص مما حوله (لقطات Loren The Amazon Princess)."""

    def para(self, text, x, y, w=300, lh=24, **k):
        return dict({"src": text, "x": x, "y": y, "w": w, "h": lh, "lh": lh, "n": 1}, **k)

    def talk(self, *lines, y=500):
        return [self.para(t, 100, y + 30 * i, 100 if i == 0 and len(lines) > 1 else 700) for i, t in enumerate(lines)]

    def test_will_between_the_stats(self):
        got = APP.screen_stats(["Strength 05", "Skill 14", "Will 12", "Loren"])
        self.assertEqual(got, {"Will 12": "الإرادة 12"})
        self.assertEqual(APP.screen_stats(["Strength", "Skill", "Will"]), {"Will": "الإرادة"})
        self.assertEqual(APP.screen_stats(["Will", "I will help you."]), {})
        self.assertEqual(APP.screen_stats(["Skill", "Will"]), {})  # خاصية واحدة لا تكفي دليلاً

    def test_choices_go_on_with_the_speakers_sentence(self):
        c = APP.ScreenContext()
        c.look(self.talk("Elenor", "He wanted me to go with him, and I...") + [
            self.para(t, 100, 100 + 34 * i, 300) for i, t in enumerate(
                ("...refused, but helped him.", "...reported him to the authorities.", "...he left."))])
        self.assertEqual(c.ask("...refused, but helped him."), "...I refused, but helped him.")
        self.assertEqual(c.ask("...reported him to the authorities."), "...I reported him to the authorities.")
        self.assertEqual(c.ask("...he left."), "...he left.")
        self.assertIn("Elenor: He wanted me", c.scene())
        self.assertIn("I refused", c.scene())
        c.look(self.talk("Elenor", "We shall see."))  # انتهى المشهد
        self.assertEqual(c.ask("...refused, but helped him."), "...refused, but helped him.")

    def test_choices_on_the_next_screen(self):
        c = APP.ScreenContext()
        c.look(self.talk("Elenor", "He wanted me to go with him, and I..."))
        c.look([self.para("...refused, but helped him while he was wounded.", 100, 100, 600),
                self.para("...reported him to the authorities that same night.", 100, 140, 600)])
        self.assertEqual(c.ask("...refused, but helped him while he was wounded."),
                         "...I refused, but helped him while he was wounded.")
        self.assertEqual(len(c.lines), 1)

    def test_subject_only_from_an_open_sentence(self):
        for line, who in (("and I...", "I"), ("and l…", "I"), ("so she--", "she"), ("Wait...", ""), ("It was I.", ""), ("", "")):
            self.assertEqual(APP.screen_subject(line), who, line)
        self.assertEqual(APP.screen_choice("Leave the village", "I"), "Leave the village")
        self.assertEqual(APP.screen_choice("...nothing.", "I"), "...nothing.")

    def test_old_translation_of_a_choice_is_not_reused(self):
        m = APP.ScreenMemory("x", path=os.path.join(tempfile.mkdtemp(), "m.json"))
        m.put("...refused, but helped him while he was wounded.", "رفض، لكنه ساعده")
        self.assertIsNone(m.get("...I refused, but helped him while he was wounded."))

    def test_lines_typed_and_repeated(self):
        c = APP.ScreenContext()
        for t in ("The bridge is", "The bridge is closed.", "The bridge is closed.", "Go north instead."):
            c.look(self.talk("Elenor", t))
        self.assertEqual([t for _w, t in c.lines], ["The bridge is closed.", "Go north instead."])
        c.look([self.para("Still being typed", 100, 500, held=True)])
        self.assertEqual(len(c.lines), 2)
        c.look([self.para(t, 700, 40 * i, 90, held=True) for i, t in enumerate(("Strength", "Skill", "Will"))], ["Strength", "Skill", "Will"])
        self.assertEqual(c.fixed, {"Will": "الإرادة"})  # يُطلب من أول لقطة، فمعناه يُعرف قبل الطلب
        for i in range(40):
            c.look(self.talk("Elenor", "This is the sentence number %d." % i))
        self.assertEqual(len(c.lines), c.KEEP)

    def test_speaker_spelled_one_way(self):
        c = APP.ScreenContext()
        c.look(self.talk("Elenor", "We shall see."))
        self.assertTrue(c.named("Elenor", "إلينور"))
        self.assertEqual(c.fit("Ask Elenor about it.", "اسأل إيلينور عن ذلك."), "اسأل إلينور عن ذلك.")
        self.assertEqual(c.fit("Give it to Elenor.", "أعطها لإيلينور."), "أعطها لإلينور.")
        self.assertEqual(c.fit("Ask him about it.", "اسأل إيلينور عن ذلك."), "اسأل إيلينور عن ذلك.")
        self.assertFalse(c.named("Options", "خيارات"))
        self.assertEqual(c.terms(), [("Elenor", "إلينور", True)])

    def test_speaker_called_will(self):
        c = APP.ScreenContext()
        c.look(self.talk("Will", "We shall see."))
        self.assertTrue(c.person("Will"))
        self.assertFalse(c.named("Will", "سوف"))
        self.assertTrue(c.named("Will", "ويل"))
        self.assertEqual(c.terms(), [])  # «Will you come?» داخل الجمل ليست اسماً
        c.look(self.talk("Guard", "We shall see."))
        self.assertFalse(c.person("Guard"))

    def test_spell_is_magic(self):
        self.assertEqual(APP.game_sense("Costs stamina/spell", "يكلف التحمل/التهجئة"), "يكلف التحمل/التعويذة")
        self.assertEqual(APP.game_sense("Learn new spells", "تعلم نوبات جديدة"), "تعلم تعويذات جديدة")
        self.assertEqual(APP.game_sense("Spell points", "نقاط الإملاء"), "نقاط التعويذات")
        self.assertEqual(APP.game_sense("Draw your bow.", "ارسم القوس الخاص بك."), "اسحب القوس الخاص بك.")
        self.assertEqual(APP.game_sense("Draw a map.", "ارسم خريطة."), "ارسم خريطة.")
        self.assertEqual(APP.game_sense("How do you spell it?", "ما تهجئتها؟"), "ما تهجئتها؟")

    def test_scene_reaches_the_model_before_the_faithful_rule(self):
        t = APP.Translator("deepseek", api_key="k")
        t.scene = "Elenor: We shall see."
        p = t._prompt()
        self.assertLess(p.index("We shall see."), p.index(APP.FAITHFUL_RULE.strip()[:40]))


class ScreenRolling(unittest.TestCase):
    """مقدمة قصة يصعد نصها من أسفل الشاشة (طلب المستخدم 2026-12-31: العربية تصعد معه)."""
    STORY = ["Long ago, the kingdom of Alara lived in peace.", "Then the northern sky turned black,",
             "and the dragons returned from the sea.", "The king sent his three sons to war,", "but only the youngest came home.",
             "Now the people wait for a new hero.", "Director", "Hiro Tanaka", "Lead Artist", "Anna Bell"]

    def reads(self, speed, step, pitch=40, noise=0.0, till=None):
        import random
        rnd, t = random.Random(3), 0.0
        while t < (till or (720 + len(self.STORY) * pitch) / speed):
            ls = [{"text": s, "x": 300, "y": 700 + pitch * i - speed * t + rnd.uniform(-noise, noise), "w": 11 * len(s), "h": 26}
                  for i, s in enumerate(self.STORY)]
            ps = APP.merge_lines([l for l in ls if 0 < l["y"] < 690])
            yield t, [dict({k: p[k] for k in ("x", "y", "w", "h", "lh", "n")}, src=p["text"], look=None) for p in ps]
            t += step * rnd.uniform(0.9, 1.4)

    def run_roll(self, *a, **k):
        r, asked, fix = APP.ScreenRoll(), [], []
        for t, ps in self.reads(*a, **k):
            want = r.at + r.speed * (t - r.t) if r.on else None
            r.feed(ps, t)
            if r.on and want is not None:
                fix.append(abs(want - r.at))
            asked += [s for s in r.wanted() if s not in asked]
        return r, asked, fix

    def test_follows_and_asks_for_whole_sentences_once(self):
        for speed in (10, 30, 60, 120):
            for pitch in (40, 60):  # أسطر متقاربة ومتباعدة
                _r, asked, fix = self.run_roll(speed, 0.7, pitch=pitch, noise=1.5)
                self.assertEqual(asked, [
                    self.STORY[0], self.STORY[1] + " " + self.STORY[2], self.STORY[3] + " " + self.STORY[4], self.STORY[5]], (speed, pitch))
                self.assertGreater(len(fix), 5)
                self.assertLess(max(fix), 5, (speed, pitch))  # نقاط يصححها المكان: لا يهتز

    def test_still_text_and_one_jump_are_not_rolling(self):
        r = APP.ScreenRoll()
        ps = lambda y: [{"src": s, "x": 300, "y": y + 40 * i, "w": 300, "h": 26, "lh": 26, "n": 1, "look": None}  # noqa: E731
                        for i, s in enumerate(("Buy a new sword.", "Sell the old shield."))]
        got = [r.feed(ps(y), t) for t, y in enumerate((300, 300, 260, 260, 260, 220, 220))]  # سجل حوار يدفع ما قبله
        self.assertEqual(set(got), {""})

    def test_scrolled_by_hand_hides_until_it_stops(self):
        r = APP.ScreenRoll()
        ps = lambda y: [{"src": s, "x": 300, "y": y + 40 * i, "w": 300, "h": 26, "lh": 26, "n": 1, "look": None}  # noqa: E731
                        for i, s in enumerate(("Buy a new sword.", "Sell the old shield."))]
        self.assertEqual([r.feed(ps(y), t) for t, y in enumerate((600, 560, 400, 380, 380, 380))], ["", "", "moving", "moving", "", ""])

    def test_stops_when_the_text_stops(self):
        r, y = APP.ScreenRoll(), 0
        for t, ps in self.reads(40, 0.7, till=9):
            r.feed(ps, t)
        self.assertTrue(r.on)
        self.assertEqual([r.feed(ps, t + 1), r.on, r.feed(ps, t + 2)][1:], [False, ""])


class SteamDeckScreen(unittest.TestCase):
    """تقرير ستيم دك 2026-12-31 (5.192.0)."""

    def test_toasts_are_not_the_game(self):
        p = lambda t, x, y: {"text": t, "x": x, "y": y, "w": 150, "h": 20, "lh": 20, "n": 1}  # noqa: E731
        talk = p("This is my home. My daughters are so noisy all day.", 130, 560)
        self.assertEqual(APP.drop_steam_toasts(
            [talk, p("Screenshot Taken", 1050, 720), p("VillageRhapsody", 1050, 745)], 1280, 800), [talk])
        self.assertEqual(APP.drop_steam_toasts([talk, p("BATTERY LOW 10%", 1040, 720)], 1280, 800), [talk])
        keep = [talk, p("Battery low", 100, 100)]  # نص اللعبة نفسها
        self.assertEqual(APP.drop_steam_toasts(keep, 1280, 800), keep)

    def test_own_window_only(self):
        env = {"SteamOverlayGameId": str(2342042137 << 32 | 0x02000000)}
        self.assertEqual(APP.gamescope_own_app(env), 2342042137)
        self.assertIsNone(APP.gamescope_own_app({"SteamGameId": "2109460"}))
        for app, win, stop in ((769, 9, True), (18446744071756626457, 5, True), (18446744071756626457, 9, False), (2109460, 5, False), (None, 5, False)):
            with mock.patch.object(APP, "gamescope_focused_app", lambda w="APP": app if "APP" in w else win), \
                    mock.patch.object(APP, "gamescope_own_app", lambda env=None: 2342042137):
                self.assertEqual(APP.gamescope_not_game({5}), stop, (app, win))

    def test_shop_sign_does_not_cover_the_scene(self):
        sign = {"x": 770, "y": 60, "w": 30, "h": 80, "lh": 80, "n": 1}  # 杂货店 من أعلى إلى أسفل، والدخان عند 640 إلى 710
        self.assertGreater(APP.text_spot(sign)[0], 710)
        line = {"x": 100, "y": 60, "w": 300, "h": 20, "lh": 20, "n": 1}
        self.assertEqual(APP.text_spot(line), (80, 40, 520, 120))


class ScreenRefine(unittest.TestCase):
    """خدمة اللاعب تحسّن ما عُرض بالترجمة السريعة، والترجمة تعمل فقط."""

    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(), "r.json")
        self.sent, self.got, self.reply = [], {}, {}
        for p in (mock.patch.object(APP.ScreenRefiner, "WAIT", 0.1),):
            p.start()
            self.addCleanup(p.stop)

    def refiner(self, *services):
        case = self

        class T:
            halt, scene = None, ""

            def __init__(self, p):
                self.p = p

            def translate(self, texts, stop=None):
                case.sent.append((self.p, list(texts), self.scene))
                r = case.reply.get(self.p, "أفضل")
                if r == "down":
                    self.halt = "net"
                    return {}, [(t, "انقطع") for t in texts]
                bad = {t: r[t] for t in texts if t in r} if isinstance(r, dict) else {}
                return {t: "أفضل " + APP_AR for t in texts if t not in bad}, list(bad.items())
        r = APP.ScreenRefiner("k", T, services, self.got.__setitem__, path=self.path)
        self.addCleanup(r.close)
        return r

    def until(self, ok):
        t0 = time.time()
        while not ok():
            self.assertLess(time.time() - t0, 5, (self.sent, self.got))
            time.sleep(0.01)

    A, B = "He never came back home.", "The old bridge is closed."

    def test_refined_once_with_what_was_said(self):
        r = self.refiner("a")
        r.add(self.A, "Elenor: Where is he?")
        r.add("Quit", "")
        self.until(lambda: self.A in self.got)
        r.add(self.A, "")
        time.sleep(0.3)
        self.assertEqual(self.sent, [("a", [self.A], "Elenor: Where is he?")])
        r.close()
        r = self.refiner("a")  # ولا في جلسة تالية
        r.add(self.A, "")
        self.assertFalse(r.todo)

    def test_refusal_goes_to_the_next_but_minors_never(self):
        self.reply["a"] = {self.A: APP.AI_REFUSED, self.B: APP.AI_MINOR}
        r = self.refiner("a", "b")
        r.add(self.A, "x: %s\ny: Fine." % self.B)
        r.add(self.B, "x: %s\ny: Fine." % self.B)
        self.until(lambda: self.A in self.got)
        self.assertEqual(self.sent[1:], [("b", [self.A], "y: Fine.")])
        self.assertNotIn(self.B, self.got)
        self.assertFalse(r.todo)

    def test_down_service_leaves_the_rest_for_later(self):
        self.reply["a"] = "down"
        r = self.refiner("a")
        r.add(self.A, "s")
        self.until(lambda: not r.services)
        r.close()
        self.reply.clear()
        self.refiner("a").add(self.B, "s")
        self.until(lambda: self.A in self.got and self.B in self.got)

    def test_which_services(self):
        with mock.patch.object(APP, "refine_enabled", lambda root: False):
            self.assertEqual(APP.screen_ai_services({"provider": "deepseek", "api_key": "k"}, "/g"), [])
        on = {"provider": "deepseek", "api_key": "k"}
        self.assertEqual(APP.screen_ai_services(on)[:1], ["deepseek"])
        self.assertEqual(APP.screen_ai_services(dict(on, refine_hold=True)), [])
        self.assertEqual(APP.screen_ai_services({"provider": "google"}), [])
        self.assertEqual(APP.screen_ai_services({"provider": "ollama"}), [])


APP_AR = "عاد"


class MicrosoftFree(unittest.TestCase):
    """البديل المجاني لـ Google: عنوان الرمز القديم صار يرد 404 (تقرير ستيم دك 2026-12-31، وقِيس من الماك)."""

    def test_needs_no_token(self):
        sent = []

        def http(url, body=None, headers=None, timeout=120, once=False):
            sent.append((url, body, headers))
            return [{"translations": [{"text": "الجسر", "to": "ar"}]} for _ in body]
        with mock.patch.object(APP, "_http", http):
            for lang, tail in (("en", "to=ar&from=en"), ("auto", "to=ar"), ("zh", "to=ar&from=zh-Hans")):
                self.assertEqual(_REAL_MS_CALL(APP.Translator("ms_free", source_lang=lang), ["The bridge"]), ["الجسر"])
                self.assertEqual(sent[-1], ("https://edge.microsoft.com/translate/translatetext?" + tail, ["The bridge"], {}))
            _REAL_MS_CALL(APP.Translator("ms", "k", source_lang="en"), ["The bridge"])
            self.assertEqual(sent[-1][1], [{"Text": "The bridge"}])


class ScreenRegions(unittest.TestCase):
    """مناطق ترجمة الشاشة (طلب المستخدم: «تحديد خانة معيّنة للترجمة لا الشاشة كاملة»): حتى 3، نسباً من النافذة."""

    def test_store_and_rects(self):
        k = "regions-test-game"
        self.assertEqual(APP.screen_regions_get(k), [])
        got = APP.screen_regions_set(k, [[0.1, 0.7, 0.8, 0.25], [0.9, 0.9, 0.5, 0.5], [0, 0, 0.001, 0.5],
                                         [0, 0, 0.2, 0.1], [0.5, 0.5, 0.1, 0.1]])
        self.assertEqual(got, [[0.1, 0.7, 0.8, 0.25], [0.9, 0.9, 0.1, 0.1]])  # تُقص داخل النافذة، الصغيرة تُهمل
        self.assertEqual(APP.screen_regions_get(k), got)
        self.assertEqual(APP.region_rects(got[:1], 1000, 500), [(100, 350, 800, 125)])
        self.assertEqual(APP.region_rects([], 1000, 500), [(0, 0, 1000, 500)])  # بلا مناطق: النافذة كلها
        APP.screen_regions_set(k, [])
        self.assertEqual(APP.screen_regions_get(k), [])


class UiFreezeWatch(unittest.TestCase):
    """ستيم دك: «بمجرد ما أفتح البرنامج شوي يتجمد». المراقب يسجّل مكان توقف الواجهة (يدخل التقرير)."""

    def test_hang_that_never_returns_is_recorded(self):
        """جهاز المستخدم (5.166.0): تجمّد كامل لم يرجع، والمراقب نفسه توقف لأن خيطاً يمسك قفل بايثون. faulthandler يكتب بلا القفل."""
        code = ("import re, sys, importlib.util as u; s = u.spec_from_file_location('ar', %r); m = u.module_from_spec(s); "
                "s.loader.exec_module(m); f = open(sys.argv[1], 'w', buffering=1); m._setup_crash_log.f = f\n"
                "f.write('Game Arabizer 9.9.9\\n')\n"
                "import ctypes, time\n"
                "def stuck_for_test(t): (ctypes.PyDLL('msvcrt')._sleep(int(t * 1000)) if sys.platform == 'win32' "
                "else ctypes.PyDLL(None).usleep(int(t * 1e6)))\n"  # PyDLL لا يترك قفل بايثون
                "m.ui_hang_arm(0.5); stuck_for_test(0.9)\n"
                "if sys.argv[2] == 'back': time.sleep(0.2); m.ui_hang_arm(0.5)\n"
                "import os; os._exit(0)\n" % os.path.join(H.REPO, "arabizer.py"))
        for how, hung in (("stuck", True), ("back", False)):
            p = os.path.join(HOME, "hang-%s.log" % how)
            subprocess.run([sys.executable, "-c", code, p, how], check=True, timeout=120)
            log = _read(p)
            self.assertIn("stuck_for_test", log)
            self.assertEqual(APP.log_hung(log), hung, log[-800:])
            sent = []
            with mock.patch.object(APP, "tel_capture_msg", lambda t, **k: sent.append((t, k["tags"])) or True):
                APP.tel_report_prev_crash(log)
            self.assertEqual(len(sent), int(hung))
        self.assertIn("تجمّد", APP.tel_hang_title(_read(os.path.join(HOME, "hang-stuck.log"))))
        self.assertFalse(APP.log_hung("Timeout (0:00:08)!\n...\nCLEAN_EXIT\n"))

    def test_logs_stack_of_stuck_thread(self):
        tmp = tempfile.mkdtemp(prefix="frz-")
        try:
            logp = os.path.join(tmp, "ui_freeze.log")
            hb = [time.monotonic()]
            ev = threading.Event()

            def freeze_here_for_test():
                ev.wait(4)
            t = threading.Thread(target=freeze_here_for_test)
            t.start()
            stop_busy = threading.Event()

            def busy_worker_for_test():  # خيط تعريب يعمل: يظهر في السجل بجانب الواجهة
                while not stop_busy.is_set():
                    sum(range(2000))
            bw = threading.Thread(target=busy_worker_for_test, name="job")
            bw.start()
            APP.ui_freeze_watch(hb, t.ident, limit=0.6, logp=logp)
            time.sleep(2.0)  # لا نبضة: «الواجهة» متوقفة
            # «الواجهة» عادت: نبضات منتظمة حتى يسجّل المراقب نهاية التجمّد (جهاز الماك في CI بطيء مع خيط مشغول)
            t_end = time.monotonic() + 15
            while time.monotonic() < t_end:
                hb[0] = time.monotonic()
                if os.path.isfile(logp) and "انتهى التجمّد" in _read(logp):
                    break
                time.sleep(0.1)
            ev.set()
            stop_busy.set()
            t.join()
            bw.join()
            txt = _read(logp)
            self.assertIn("[خيط job]", txt)
            self.assertIn("busy_worker_for_test", txt)
            self.assertIn("الواجهة لا تستجيب", txt)
            self.assertIn("freeze_here_for_test", txt)
            self.assertIn("انتهى التجمّد", txt)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class LibLoadCache(unittest.TestCase):
    """Futa Concoction: الواجهة توقفت 7 ثوانٍ في lib_load (تُطلب مع كل تقدّم في التعريب). تُقرأ مرة لكل تعديل."""

    def test_cache_and_copies(self):
        items0 = APP.lib_load()
        try:
            APP.lib_save([{"path": "/g/a", "name": "A", "tags": ["x"]}])
            a = APP.lib_load()
            a[0]["name"] = "changed"
            a[0]["tags"].append("y")
            self.assertEqual(APP.lib_load()[0]["name"], "A")  # نسخة: التعديل في الذاكرة لا يغيّر المخزّن
            self.assertEqual(APP.lib_load()[0]["tags"], ["x"])
            APP.lib_set("/g/a", name="B")
            self.assertEqual(APP.lib_get("/g/a")["name"], "B")
            with open(APP.LIB_PATH, "w", encoding="utf-8") as f:  # تعديل من خارج البرنامج
                json.dump([{"path": "/g/a", "name": "External"}, {"path": "/g/b", "name": "Bee"}], f)
            os.utime(APP.LIB_PATH, ns=(time.time_ns() + 10**9, time.time_ns() + 10**9))
            self.assertEqual([x["name"] for x in APP.lib_load()], ["External", "Bee"])
        finally:
            APP.lib_save(items0)


class LibWrites(unittest.TestCase):
    """فحص ويندوز 21 ديسمبر: «ارجع للعربية» أعاد الملفات، وبقيت المكتبة تقول «النص الأصلي»: ضاع حفظها."""

    def setUp(self):
        self.items0 = APP.lib_load()
        APP.lib_save([{"path": "/g/a", "name": "A", "original": True}])

    def tearDown(self):
        APP.lib_save(self.items0)

    def test_blocked_replace_is_retried(self):
        """ويندوز يرفض استبدال ملف يفتحه برنامج آخر لحظة: نعيد المحاولة بدل ترك التعديل يضيع بصمت."""
        real, n = os.replace, []

        def busy(a, b):
            if str(b) == APP.LIB_PATH and len(n) < 3:
                n.append(1)
                raise PermissionError(13, "in use")
            return real(a, b)
        os.replace = busy
        try:
            APP.lib_set("/g/a", original=None)
        finally:
            os.replace = real
        self.assertEqual(len(n), 3)
        self.assertIsNone(APP.lib_get("/g/a")["original"])

    def test_no_replace_while_reading(self):
        """قراءة خيط والحفظ من خيط آخر لا يجتمعان (استبدال ملف مفتوح ممنوع في ويندوز)."""
        real_load, real_rep, state, bad = json.load, os.replace, {"r": 0}, []

        def load(f, *a, **k):
            mine = getattr(f, "name", "") == APP.LIB_PATH
            state["r"] += mine
            time.sleep(0.002 if mine else 0)
            try:
                return real_load(f, *a, **k)
            finally:
                state["r"] -= mine

        def rep(a, b):
            if str(b) == APP.LIB_PATH and state["r"]:
                bad.append(1)
            return real_rep(a, b)
        json.load, os.replace = load, rep
        stop = threading.Event()
        ts = [threading.Thread(target=lambda: [APP.lib_load() for _ in iter(stop.is_set, True)]) for _ in range(3)]
        try:
            for t in ts:
                t.start()
            for i in range(60):
                APP.lib_set("/g/a", n=i)
                self.assertEqual(APP.lib_get("/g/a")["n"], i)
        finally:
            stop.set()
            for t in ts:
                t.join()
            json.load, os.replace = real_load, real_rep
        self.assertFalse(bad, "استُبدل ملف المكتبة وهو يُقرأ")

    def test_background_step_keeps_other_changes(self):
        """خيط الخلفية يقرأ المكتبة ثم يحفظها: تعديل وصل بينهما لا يُمحى."""
        real, inside = APP.game_mark, threading.Event()
        d = tempfile.mkdtemp(prefix="libw-")
        APP.lib_save([{"path": d, "name": "A", "original": True}])

        def slow(root, gid=None):
            inside.set()
            time.sleep(0.15)
            return real(root, gid)
        APP.game_mark = slow
        try:
            t = threading.Thread(target=APP.lib_ensure_marks)
            t.start()
            inside.wait(5)
            APP.lib_set(d, original=None)
            t.join()
        finally:
            APP.game_mark = real
            shutil.rmtree(d, ignore_errors=True)
        e = APP.lib_load()[0]
        self.assertIsNone(e["original"])
        self.assertTrue(e.get("gid"))


class CocosEngine(unittest.TestCase):
    """Village Rhapsody (乡村狂想曲، Cocos Creator داخل Electron، تقرير 5.100.4): الحوار في cc.JsonAsset مخفي بـ XOR
    بمفتاح في رأس الملف، كل جملة قائمة لغات [صيني، صيني تقليدي، إنجليزي، ياباني]. نترجم الخانة الإنجليزية فقط
    ونعيد التشفير بنفس المفتاح؛ ملفات الهياكل (sp.SkeletonData) وأسماؤها الصينية لا تُلمس."""

    def test_detect_extract_write(self):
        tmp = tempfile.mkdtemp(prefix="cce-")
        try:
            g = os.path.join(tmp, "VillageRhapsody")
            base = os.path.join(g, "resources", "app", "game")
            imp = os.path.join(base, "assets", "resources", "import", "92")
            os.makedirs(imp)
            _write(os.path.join(g, "LICENSES.chromium.html"), "x")
            _write(os.path.join(g, "resources", "app", "package.json"), '{"main": "main.js"}')
            _write(os.path.join(base, "cocos2d-js-min.31478.js"), "//")
            key = b"qingyoo0316"
            plot = [1, ["u"], 0, [["cc.JsonAsset", ["_name", "json"], 1]], [[0, 0, 1]],
                    [[0, "CGPlotData", {"cgList": [{"sId": "hongying", "url": "cg/hongying/1-2", "chips": [{"words": [
                        {"audioUrl": "voice/a1", "str": ["我想试试……你帮我……", "我想試試……你幫我……",
                                                         "I want to try that...Will you work with me?", "だから……私も……"]},
                        {"str": ["然后呢？", "然後呢？", "", "それで？"]}]}]}],
                        "tips": {"cn": "村长来了", "en": "The chief is here"}}]]]
            skel = [1, ["u"], 0, [["sp.SkeletonData", ["_name", "_atlasText"], -1, 3]], [[0, 0, 1]],
                    [[0, "mingzhu", "idle/明珠待机-idle_down_00 Walk Left"]]]

            def enc(obj):
                b = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                return key + APP._xor_key(b, key)
            f1 = os.path.join(imp, "9253fb93.13f2a.json")
            f2 = os.path.join(imp, "aef2759b.9a2bd.json")
            open(f1, "wb").write(enc(plot))
            open(f2, "wb").write(enc(skel))
            d = APP.detect_game(g)
            self.assertEqual(d["engine"], "electron")
            self.assertEqual(sorted(d["files"]), sorted([f1, f2]))
            h = APP.handler_for(f1)
            self.assertEqual(type(h).__name__, "CocosJsonHandler")
            got = {v for _, v in h.extract(f1)}
            self.assertEqual(got, {"I want to try that...Will you work with me?", "The chief is here"})
            self.assertEqual(APP.handler_for(f2).extract(f2), [])
            ent = h.extract(f1)
            h.write(f1, f1, {k: "أريد أن أجرب" if "try" in v else "الزعيم هنا" for k, v in ent})
            raw = open(f1, "rb").read()
            self.assertTrue(raw.startswith(key))
            k2, data = APP.cocos_xor_decode(raw)
            self.assertEqual(k2, key)
            out = json.loads(data.decode("utf-8"))[5][0][2]
            words = out["cgList"][0]["chips"][0]["words"]
            self.assertEqual(words[0]["str"], ["我想试试……你帮我……", "我想試試……你幫我……", "أريد أن أجرب", "だから……私も……"])
            self.assertEqual(words[0]["audioUrl"], "voice/a1")
            self.assertEqual(out["tips"]["en"], "الزعيم هنا")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class PixelGameMakerMV(unittest.TestCase):
    """Pixel Game Maker MV: النص في textList داخل Resources/data/project.json المخفي بـ Twofish-CBC، والمفتاح في
    info.json. Twofish يطابق متجهات الفحص الرسمية؛ التعريب يكتب العربية مكان كل لغات العقدة ويعيد الإخفاء بنفس المفتاح."""

    def test_twofish_vectors(self):
        for k, ct in (("00" * 16, "9F589F5CF6122C32B6BFEC2F2AE8C35A"),
                      ("0123456789ABCDEFFEDCBA98765432100011223344556677", "CFD1D2E5A9BE9CDF501F13B892BD2248"),
                      ("0123456789ABCDEFFEDCBA987654321000112233445566778899AABBCCDDEEFF",
                       "37527BE0052334B89F0CFCCAE87CFA20")):
            t = APP.Twofish(bytes.fromhex(k))
            self.assertEqual(t.encrypt(bytes(16)).hex().upper(), ct)
            self.assertEqual(t.decrypt(bytes.fromhex(ct)), bytes(16))
        for key in (os.urandom(32), None, b"abc"):
            for n in (0, 15, 16, 33):
                d = os.urandom(n)
                self.assertEqual(APP.pgm_decrypt(APP.pgm_encrypt(d, key), key), (d, True))
        self.assertEqual(APP.pgm_decrypt(b'{"a":1}', None), (b'{"a":1}', False))

    def test_detect_arabize(self):
        import base64
        tmp = tempfile.mkdtemp(prefix="pgm-")
        try:
            g = os.path.join(tmp, "PixelQuest")
            dd = os.path.join(g, "Resources", "data")
            os.makedirs(dd)
            _write(os.path.join(g, "Player.exe"), "MZ")
            key = os.urandom(32)
            enc_key = APP._pgm_cbc(APP._Weakfish, key, True)
            _write(os.path.join(dd, "info.json"), json.dumps({"key": base64.b64encode(enc_key).decode()}))
            self.assertEqual(APP.pgm_key(dd), key)
            proj = {"fontList": [{"id": 1, "name": "Main"}], "objectList": [{"name": "Hero"}],
                    "textList": [{"name": "Menu", "children": [
                        {"id": 1, "name": "start", "text": {"en_US": "Start the adventure", "ja_JP": "冒険を始める"}},
                        {"id": 2, "name": "x", "text": {}},
                        {"name": "Talk", "children": [{"id": 3, "text": {"ja_JP": "ようこそ", "en_US": "Welcome to the village!"}}]}]}]}
            pj = os.path.join(dd, "project.json")
            open(pj, "wb").write(APP.pgm_encrypt(json.dumps(proj).encode(), key))
            orig = open(pj, "rb").read()
            d = APP.detect_game(g)
            self.assertEqual(d["engine"], "pgmmv", d.get("note"))
            self.assertEqual(d["files"], [pj])
            h = APP.handler_for(pj)
            self.assertEqual(type(h).__name__, "PgmmvHandler")
            self.assertEqual({v for _, v in h.extract(pj)}, {"Start the adventure", "Welcome to the village!"})
            res = APP.arabize_game(g, dict(APP.load_cfg(), provider="google"),
                                   APP.Callbacks(log=lambda m: None, status=lambda m: None))
            self.assertTrue(res.get("ok"), res)
            raw = open(pj, "rb").read()
            self.assertTrue(raw.startswith(b"enc"))
            out = json.loads(APP.pgm_decrypt(raw, key)[0].decode("utf-8"))
            node = out["textList"][0]["children"][0]["text"]
            self.assertTrue(H.has_arabic(node["en_US"]) and node["en_US"] == node["ja_JP"], node)
            self.assertEqual(out["objectList"], proj["objectList"])
            self.assertEqual(out["textList"][0]["children"][1]["text"], {})
            self.assertEqual(open(os.path.join(g, APP.BACKUP_DIR, "Resources", "data", "project.json"), "rb").read(), orig)
            # إعادة التعريب تقرأ الأصل من النسخة الاحتياطية
            self.assertEqual(len(APP.handler_for(os.path.join(g, APP.BACKUP_DIR, "Resources", "data", "project.json"))
                                 .extract(os.path.join(g, APP.BACKUP_DIR, "Resources", "data", "project.json"))), 2)
            import zipfile
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                APP._report_pgmmv(z, d)
            with zipfile.ZipFile(buf) as z:
                summ = z.read("game/pgmmv/summary.txt").decode("utf-8")
            self.assertIn("encrypted: True", summ)
            self.assertIn("textList: 2 nodes", summ)
            self.assertIn('"name": "Main"', summ)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class CocosReport(unittest.TestCase):
    """تقرير Village Rhapsody (乡村狂想曲، Cocos Creator داخل Electron): لم يجد نصوصاً. ملفات import/*.json
    مخفية بـ XOR والمفتاح «qingyoo0316» في رأس كل ملف. التقرير يفكها ويعرض أين النصوص قبل بناء الدعم."""

    def test_decode_and_report(self):
        import zipfile
        tmp = tempfile.mkdtemp(prefix="cc-")
        try:
            base = os.path.join(tmp, "VillageRhapsody", "resources", "app", "game")
            imp = os.path.join(base, "assets", "resources", "import", "8d")
            os.makedirs(imp)
            _write(os.path.join(base, "cocos2d-js-min.31478.js"), "/*cc*/")
            os.makedirs(os.path.join(base, "assets", "main"))
            _write(os.path.join(base, "assets", "main", "index.7594d.js"), 'var a="你好，村长",b="ok";')
            plain = json.dumps([1, ["uuid"], 0, [["cc.Label", ["_string"]]], [[0, "欢迎来到村庄", "Hello there friend"]]],
                               ensure_ascii=False).encode("utf-8")
            key = b"qingyoo0316"
            enc = key + bytes(b ^ key[i % len(key)] for i, b in enumerate(plain))
            with open(os.path.join(imp, "8d6616ce.96ef9.json"), "wb") as f:
                f.write(enc)
            self.assertEqual(APP.cocos_xor_decode(enc), (key, plain))
            self.assertEqual(APP.cocos_xor_decode(plain), (None, plain))
            root = os.path.join(tmp, "VillageRhapsody")
            self.assertEqual(APP.is_cocos_game(root), base)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                APP._report_cocos(z, base)
            with zipfile.ZipFile(buf) as z:
                summ = z.read("game/cocos/summary.txt").decode("utf-8")
                strs = z.read("game/cocos/strings.txt").decode("utf-8")
                js = z.read("game/cocos/js_strings.txt").decode("utf-8")
            self.assertIn("qingyoo0316", summ)
            self.assertIn("欢迎来到村庄", strs)
            self.assertIn("Hello there friend", strs)
            self.assertIn("你好，村长", js)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class YouNotAName(unittest.TestCase):
    """المستخدم: أغلب الترجمات تكتب You «يو». «YOU» في لوحة المتحدث حُفظ اسماً يابانياً (يو + و) فصار
    مصطلحاً ثابتاً في كل جملة. الكلمات الإنجليزية الشائعة ليست أسماء، والمحفوظ منها يُحذف، وترجماتها تُعاد."""

    def test_english_words_not_names(self):
        for w in ("YOU", "You", "ARE", "One", "OPEN", "Women", "Are You"):
            self.assertFalse(APP.looks_like_name(w) or APP._name_candidate(w), w)
        self.assertTrue(APP.looks_like_name("AOI") and APP._name_candidate("Takuma"))
        self.assertEqual(APP.fix_name_tr("YOU", "أنت"), "أنت")

    def test_learned_you_purged_and_retranslated(self):
        p = APP._learned_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        old = APP._LEARNED[0]
        try:
            _write(p, json.dumps({"YOU": "يو", "You": "يو", "AOI": "آوي"}, ensure_ascii=False))
            APP._LEARNED[0] = None
            self.assertEqual(set(APP.learned_names()), {"AOI"})
            self.assertNotIn("YOU", json.loads(_read(p)))
            t = APP.Translator("google")
            self.assertNotIn("You", [g[0] for g in t.glossary])
        finally:
            APP._LEARNED[0] = old
        self.assertTrue(APP.english_as_name("You came back!", "يو عدت!"))
        self.assertFalse(APP.english_as_name("You came back!", "لقد عدت!"))
        self.assertFalse(APP.english_as_name("Aoi came", "آوي جاءت"))


class WineWow64Flake(unittest.TestCase):
    """ألعاب WOLF على الماك (Imouto! Life، Niplheim's Hunter…): Game.exe ذو 32 بت يمر بـ WoW64 في Wine، فينهار أحياناً
    في أول لحظة («Exception frame is not in stack limits») ويعمل أحياناً بنفس الملفات. البرنامج يعيد التشغيل بنفسه."""

    def test_detect(self):
        log = ("exec wine Game.exe\n00f4:err:seh:call_seh_handlers invalid frame 0000000000257E70 "
               "(0000000100002000-00000001000FFD20)\n"
               "00f4:err:seh:NtRaiseException Exception frame is not in stack limits => unable to dispatch exception.\n")
        self.assertTrue(APP.wine_wow64_flake(log))
        # Wine 11.18 على الماك: انهيار داخل كود Wine نفسه (7BF…) في أول لحظة، مرة بعد مرة بعناوين مختلفة
        self.assertTrue(APP.wine_wow64_flake("wine: Unhandled page fault on read access to 00002DC1 at address "
                                             "7BF21239 (thread 00f4), starting debugger...\n"))
        self.assertFalse(APP.wine_wow64_flake("Unhandled page fault"))  # بلا سطر wine: الكامل
        self.assertFalse(APP.wine_wow64_flake(""))

    def test_no_debugger_hang(self):
        """بعد الانهيار كان Wine يفتح أداة تتبّع الأخطاء (winedbg) فتعلق العملية بلا نافذة، فلا تبدأ إعادة التشغيل."""
        env = {}
        APP.wine_no_debugger(env)
        self.assertIn("winedbg.exe=d", env["WINEDLLOVERRIDES"])
        env = {"WINEDLLOVERRIDES": "winhttp=n,b"}
        APP.wine_no_debugger(env)
        self.assertEqual(env["WINEDLLOVERRIDES"], "winhttp=n,b;winedbg.exe=d")

    def test_version_from_bundle(self):
        import plistlib
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        b = os.path.join(g, "Wine Staging.app", "Contents")
        os.makedirs(os.path.join(b, "Resources", "wine", "bin"))
        with open(os.path.join(b, "Info.plist"), "wb") as f:
            plistlib.dump({"CFBundleShortVersionString": "10.18"}, f)
        self.assertEqual(APP.wine_version(os.path.join(b, "Resources", "wine", "bin", "wine")), "10.18")
        self.assertEqual(APP.wine_version(os.path.join(g, "nowhere", "wine")), "")


class SteamCmdDownload(unittest.TestCase):
    """تحميل نسخة ويندوز من لعبة ستيم على الماك بـ SteamCMD: الأمر، التقدم، النجاح، الأخطاء، والإيقاف المؤقت."""

    class FakeProc:
        def __init__(self, lines, rc=0):
            import io
            self.stdout = io.StringIO("".join(x + "\n" for x in lines))
            self.rc, self.killed = rc, False

        def wait(self, timeout=None):
            return self.rc

        def poll(self):
            return self.rc

        def terminate(self):
            self.killed = True

        def kill(self):
            self.killed = True

    def go(self, lines, rc=0, stop=lambda: False):
        dest = os.path.join(HOME, "Games", "Steam", "Castle")
        j = {"key": "steam:1091500", "store": "steam", "id": "1091500", "title": "Castle", "dest": dest}
        seen, prog = {}, []

        def popen(cmd, **kw):
            seen["cmd"] = cmd
            seen["proc"] = self.FakeProc(lines, rc)
            return seen["proc"]
        with mock.patch.object(APP, "steamcmd_path", lambda: "/x/steamcmd.sh"), \
                mock.patch.object(APP, "steamcmd_user", lambda: "arab_gamer"):
            out = APP.steamcmd_download(j, stop, lambda a, b: prog.append((a, b)), lambda t: None, popen=popen)
        return out, seen, prog, dest

    def test_command_and_progress(self):
        out, seen, prog, dest = self.go([
            "Logging in user 'arab_gamer' [U:1:12] to Steam Public...OK",
            " Update state (0x61) downloading, progress: 2.47 (31457280 / 1274140825)",
            " Update state (0x61) downloading, progress: 50.00 (637070412 / 1274140825)",
            "Success! App '1091500' fully installed."])
        self.assertEqual(out, dest)
        c = seen["cmd"]
        self.assertEqual(c[0], "/x/steamcmd.sh")
        self.assertEqual(c[c.index("+@sSteamCmdForcePlatformType") + 1], "windows")  # نسخة ويندوز ولو على الماك
        self.assertEqual(c[c.index("+force_install_dir") + 1], dest)
        self.assertEqual(c[c.index("+login") + 1], "arab_gamer")  # الاسم فقط: كلمة المرور لا تمر بالبرنامج
        self.assertEqual(c[c.index("+app_update") + 1], "1091500")
        self.assertEqual(prog[-1], (637070412, 1274140825))

    def test_errors_are_explained(self):
        for line, want in (("ERROR! Failed to install app '1091500' (No subscription)", "لا تملك"),
                           ("Logging in user 'arab_gamer' to Steam Public...FAILED (Invalid Password)", "LOGIN"),
                           ("Cached credentials not found.", "LOGIN"),
                           ("ERROR! Failed to install app '1091500' (Disk write failure)", "المساحة")):
            with self.assertRaises(APP.StoreError) as cm:
                self.go(["Logging in user 'arab_gamer'...", line], rc=8)
            self.assertIn(want, str(cm.exception), line)

    def test_pause_stops_steamcmd(self):
        with self.assertRaises(APP.DlStopped):
            _o, seen, _p, _d = self.go([" Update state (0x61) downloading, progress: 1.00 (10 / 1000)"] * 3,
                                        stop=lambda: True)

    def test_login_check(self):
        def popen_with(lines):
            return lambda cmd, **kw: self.FakeProc(lines)
        with mock.patch.object(APP, "steamcmd_path", lambda: "/x/steamcmd.sh"):
            self.assertTrue(APP.steamcmd_logged_in("u", popen=popen_with(
                ["Logging in user 'u' [U:1:1] to Steam Public...OK", "Waiting for user info...OK"])))
            self.assertFalse(APP.steamcmd_logged_in("u", popen=popen_with(["Cached credentials not found."])))
            self.assertFalse(APP.steamcmd_logged_in("", popen=popen_with(["OK"])))

    def test_download_manager_path(self):
        """dl_run: ستيم يمر بـ SteamCMD، والنتيجة مجلد اللعبة؛ وبلا دخول محفوظ يرجع «LOGIN» لنافذة الدخول."""
        g = {"key": "steam:1091500", "store": "steam", "id": "1091500", "title": "Castle Test", "works": ["windows"]}
        j = APP.dl_enqueue(g)
        self.addCleanup(lambda: APP.dl_cancel(j["key"]) if hasattr(APP, "dl_cancel") else None)
        self.assertTrue(j["dest"].replace("\\", "/").endswith("/Games/Steam/Castle Test"), j["dest"])

        def ok(jj, stop, progress=None, log=print):
            os.makedirs(jj["dest"], exist_ok=True)
            return jj["dest"]
        with mock.patch.object(APP, "steamcmd_download", ok):
            path, msg = APP.dl_run(j["key"], lambda: False)
        self.assertEqual((path, msg), (j["dest"], None))
        self.assertEqual(APP.dl_load()[j["key"]]["status"], "done")

        def need_login(jj, stop, progress=None, log=print):
            raise APP.StoreError("LOGIN")
        APP.dl_enqueue(g)
        with mock.patch.object(APP, "steamcmd_download", need_login):
            path, msg = APP.dl_run(j["key"], lambda: False)
        self.assertEqual((path, msg), (None, "LOGIN"))
        self.assertTrue(APP.dl_load()[j["key"]].get("login"))
        shutil.rmtree(j["dest"], True)

    def test_mac_only_for_windows_only_games(self):
        with mock.patch.object(APP.sys, "platform", "darwin"):
            self.assertTrue(APP.steam_needs_windows_copy({"store": "steam", "works": ["windows"]}))
            self.assertFalse(APP.steam_needs_windows_copy({"store": "steam", "works": ["windows", "mac"]}))
            self.assertFalse(APP.steam_needs_windows_copy({"store": "gog", "works": ["windows"]}))
        with mock.patch.object(APP.sys, "platform", "linux"):  # ستيم دك: برنامج ستيم يثبّتها بنفسه (Proton)
            self.assertFalse(APP.steam_needs_windows_copy({"store": "steam", "works": ["windows"]}))

    def test_steamworks_deep_inside_an_unreal_game(self):
        """DRAGON QUEST III HD-2D Remake على جهاز المستخدم: شُغّلت مباشرة بلا ستيم فتوقفت (ظهر CrashReportClient).
        Unreal يضع steam_api64.dll في Engine/Binaries/ThirdParty/Steamworks/Steamv151/Win64 (ستة مجلدات)، والبحث
        كان يقف عند أربعة فلم يعرف أنها لعبة ستيم محمية."""
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        d = os.path.join(root, "Engine", "Binaries", "ThirdParty", "Steamworks", "Steamv151", "Win64")
        os.makedirs(d)
        os.makedirs(os.path.join(root, "Game", "Content", "Paks"))
        self.assertFalse(APP.uses_steamworks(root))
        open(os.path.join(d, "steam_api64.dll"), "wb").close()
        self.assertTrue(APP.uses_steamworks(root))

    def test_uses_steamworks(self):
        """Koumajou Remilia (Unity + Steamworks.NET): steam_api64.dll في Plugins/x86_64 ← حماية ستيم."""
        root = os.path.join(HOME, "sw", "Koumajou")
        os.makedirs(os.path.join(root, "Koumajou Remilia_Data", "Plugins", "x86_64"), exist_ok=True)
        self.assertFalse(APP.uses_steamworks(root))
        open(os.path.join(root, "Koumajou Remilia_Data", "Plugins", "x86_64", "steam_api64.dll"), "wb").close()
        self.assertTrue(APP.uses_steamworks(root))
        shutil.rmtree(os.path.join(HOME, "sw"), True)

    def test_steam_games_folder(self):
        self.assertEqual(os.path.basename(APP.store_games_dir("steam")), "Steam")


class WinePackages(unittest.TestCase):
    """حزم ويندوز للمشغّل المدمج: ما ينقص اللعبة (مكتبة تستوردها ليست في Wine ولا بجانبها) أو ما قاله سجل Wine."""

    @staticmethod
    def pe(path, imports, x64=False):
        """ملف PE صغير بجدول استيراد (قسم واحد)."""
        names = b"".join(n.encode() + b"\0" for n in imports)
        n = len(imports)
        sec_rva, sec_off = 0x1000, 0x200
        desc = b""
        name_off = sec_rva + 20 * (n + 1)
        for i, nm in enumerate(imports):
            desc += struct.pack("<IIIII", 0, 0, 0, name_off, 0)
            name_off += len(nm) + 1
        body = desc + b"\0" * 20 + names
        opt = 240 if x64 else 224
        hdr = bytearray(0x200)
        hdr[0:2] = b"MZ"
        struct.pack_into("<I", hdr, 0x3c, 0x80)
        hdr[0x80:0x84] = b"PE\0\0"
        struct.pack_into("<HHIIIHH", hdr, 0x84, 0x8664 if x64 else 0x14c, 1, 0, 0, 0, opt, 0x22)
        struct.pack_into("<H", hdr, 0x98, 0x20b if x64 else 0x10b)
        dd = 0x98 + (112 if x64 else 96)
        struct.pack_into("<II", hdr, dd + 8, sec_rva, len(desc))
        sh = 0x98 + opt
        struct.pack_into("<8sIIIII", hdr, sh, b".idata", len(body), sec_rva, len(body), sec_off, 0)
        with open(path, "wb") as f:
            f.write(bytes(hdr) + body)

    def setUp(self):
        self.root = os.path.join(HOME, "wp-game")
        os.makedirs(self.root, exist_ok=True)
        self.addCleanup(shutil.rmtree, self.root, True)

    def test_pe_imports(self):
        f = os.path.join(self.root, "Game.exe")
        self.pe(f, ["KERNEL32.dll", "d3dx9_43.dll"])
        self.assertEqual(APP.pe_imports(f), ("x86", ["kernel32.dll", "d3dx9_43.dll"]))
        self.pe(f, ["UnityPlayer.dll"], x64=True)
        self.assertEqual(APP.pe_imports(f), ("x64", ["unityplayer.dll"]))

    def test_needs_only_what_wine_lacks(self):
        self.pe(os.path.join(self.root, "Game.exe"), ["KERNEL32.dll", "mfc140u.dll", "d3dx9_43.dll", "Engine.dll"])
        self.pe(os.path.join(self.root, "Engine.dll"), ["xactengine3_7.dll"])  # بجانب اللعبة: ليست ناقصة
        builtins = {"kernel32.dll", "d3dx9_43.dll"}  # Wine فيه d3dx9_43، وليس فيه mfc140u ولا xactengine3_7
        got = APP.wine_package_needs(self.root, builtins=builtins)
        self.assertEqual(got, ["vcrun2022", "xact"])

    def test_wolf_music(self):
        """WOLF يعزف MIDI بـ DirectMusic، وWine بلا مجموعة أصوات MIDI ← موسيقى صامتة."""
        self.assertIn("gmdls", APP.wine_package_needs(self.root, builtins=set(), engine="wolf"))
        os.makedirs(os.path.join(self.root, "BGM"))
        open(os.path.join(self.root, "BGM", "town.mid"), "wb").close()
        self.assertIn("gmdls", APP.wine_package_needs(self.root, builtins=set()))

    def test_midi_sounds_come_from_macos_itself(self):
        """Blazing Aries (WOLF) على جهاز المستخدم: شاشة سوداء. سجل Wine: «dmloader: Unable to find system path, default
        collection will not be available» ثم تعليق في loader_section. حزمة أصوات MIDI كانت تُنزَّل من أرشيف
        الإنترنت (55 ميغا) وترفضها المطابقة على جهازه، فلا gm.dls في أي بيئة. macOS فيه مجموعة أصوات General MIDI
        بصيغة DLS نفسها: تُنسخ إلى drivers/gm.dls بلا تنزيل. جُرّب على اللعبة نفسها: فتحت وزال الخطآن."""
        dls = os.path.join(self.root, "gs_instruments.dls")
        with open(dls, "wb") as f:
            f.write(b"RIFF\x00\x00\x00\x00DLS colh")
        pref = os.path.join(self.root, "prefix")
        win = os.path.join(pref, "drive_c", "windows")
        os.makedirs(os.path.join(win, "system32"))
        os.makedirs(os.path.join(win, "syswow64"))
        entry = {"engine": "wolf", "path": self.root, "wine_pkgs_scan": APP.WINE_PKGS_SCAN, "wine_pkgs": ["gmdls"],
                 "wine_pkgs_skip": ["gmdls"]}  # فشل التنزيل من قبل فصارت تُتخطى
        with mock.patch.object(APP, "MAC_GM_DLS", dls), mock.patch.object(APP, "wine_seed_prefix", lambda *a: False), \
                mock.patch.object(APP, "steamwin_prefix", lambda: "/nowhere"):
            self.assertEqual(APP.builtin_package_needs(entry, "/w/wine", pref), [])
            for a in ("system32", "syswow64"):
                with open(os.path.join(win, a, "drivers", "gm.dls"), "rb") as f:
                    self.assertEqual(f.read()[:4], b"RIFF")
            self.assertIn("gmdls", APP.wine_packages_installed(pref))
            with mock.patch.object(APP, "_wine_redist_dir", side_effect=AssertionError("لا تنزيل")):
                os.remove(os.path.join(win, "system32", "drivers", "gm.dls"))
                APP._wine_install_package("/w/wine", pref, "gmdls")  # من «مكونات ويندوز» يدوياً: المصدر نفسه
            self.assertTrue(os.path.isfile(os.path.join(win, "system32", "drivers", "gm.dls")))
        with mock.patch.object(APP, "MAC_GM_DLS", os.path.join(self.root, "missing.dls")), \
                mock.patch.object(APP, "wine_seed_prefix", lambda *a: False), \
                mock.patch.object(APP, "steamwin_prefix", lambda: "/nowhere"):
            other = os.path.join(self.root, "prefix2")
            os.makedirs(os.path.join(other, "drive_c", "windows", "system32"))
            self.assertEqual(APP.builtin_package_needs(dict(entry, wine_pkgs_skip=[]), "/w/wine", other), ["gmdls"])

    def test_from_wine_log(self):
        log = ("0024:err:module:import_dll Library MSVCP140.dll (which is needed by L\"Z:\\g\\Game.exe\") not found\n"
               "0024:err:module:import_dll Library d3dx11_43.dll (which is needed by L\"Z:\\g\\Game.exe\") not found\n"
               "0024:err:module:loader_init Importing dlls for L\"Z:\\g\\Game.exe\" failed, status c0000135\n")
        self.assertEqual(APP.wine_log_package_needs(log), ["d3dx11", "vcrun2022"])
        self.assertEqual(APP.wine_log_package_needs("err:winediag:getaddrinfo Failed"), [])

    def test_installed_marker(self):
        pref = os.path.join(HOME, "wp-prefix")
        self.addCleanup(shutil.rmtree, pref, True)
        self.assertEqual(APP.wine_packages_installed(pref), set())
        APP.wine_mark_package(pref, "d3dx9")
        self.assertEqual(APP.wine_packages_installed(pref), {"d3dx9"})
        self.pe(os.path.join(self.root, "Game.exe"), ["d3dx9_43.dll"])
        self.assertEqual(APP.wine_package_needs(self.root, builtins=set(), prefix=pref), [])

    def test_every_package_has_a_verified_source(self):
        for name, pk in APP.WINE_PACKAGES.items():
            src = APP.WINE_REDIST[pk["src"]]
            self.assertTrue(src["url"].startswith("https://"), name)
            if pk["src"] != "vcrun2022":  # aka.ms يتغير بتحديثات Microsoft؛ يُتحقق من توقيعه بـ «MZ» وحجمه
                self.assertRegex(src["sha256"], r"^[0-9a-f]{64}$", name)


class SteamUnifiedLogin(unittest.TestCase):
    """دخول ستيم الموحّد (الماك): نافذة واحدة تقود SteamCMD (كلمة المرور لا تُحفظ)، ورقم الحساب يربط قائمة الألعاب."""

    def test_events(self):
        ev = APP.steamcmd_login_event
        self.assertEqual(ev("Logging in user 'u' to Steam Public...\npassword: "), ("password", None))
        self.assertEqual(ev("...\nSteam Guard code:"), ("guard", None))
        self.assertEqual(ev("Two-factor code:"), ("guard", None))
        self.assertEqual(ev("Please check your email for the message from Steam, and enter the Steam Guard\n"
                            " code from that message.\nSteam Guard code:"), ("email", None))
        self.assertEqual(ev("Please confirm the login in the Steam Mobile app on your phone.\n"), ("mobile", None))
        self.assertEqual(ev("Logging in user 'u' [U:1:12345] to Steam Public...OK\nWaiting for user info...OK"),
                         ("ok", "76561197960278073"))
        k, msg = ev("Logging in user 'u' to Steam Public...FAILED (Invalid Password)")
        self.assertEqual(k, "fail")
        self.assertIn("كلمة المرور", msg)
        self.assertEqual(ev("FAILED (Invalid Login Auth Code)")[0], "fail")
        self.assertEqual(ev("Redirecting stderr to '/x/logs/stderr.txt'\n"), (None, None))

    def test_drives_steamcmd_through_a_pty(self):
        """SteamCMD وهمي يسأل كلمة المرور ثم رمز Steam Guard عبر طرفية حقيقية (pty)."""
        if os.name == "nt":
            self.skipTest("pty")
        d = os.path.join(HOME, "fake-steamcmd")
        os.makedirs(d, exist_ok=True)
        self.addCleanup(shutil.rmtree, d, True)
        sh = os.path.join(d, "steamcmd.sh")
        with open(sh, "w") as f:
            f.write("#!/bin/sh\n"
                    "echo \"Logging in user '$2' to Steam Public...\"\n"
                    "printf 'password: '; read p\n"
                    "[ \"$p\" = 'secret' ] || { echo 'FAILED (Invalid Password)'; exit 5; }\n"
                    "printf 'Steam Guard code:'; read c\n"
                    "[ \"$c\" = 'AB12C' ] || { echo 'FAILED (Invalid Login Auth Code)'; exit 5; }\n"
                    "echo \"Logging in user '$2' [U:1:12345] to Steam Public...OK\"\n"
                    "echo 'Waiting for user info...OK'\n")
        os.chmod(sh, 0o755)
        seen, done = [], threading.Event()

        def on_event(kind, val):
            seen.append((kind, val))
            if kind == "password":
                lg.send("secret")
            elif kind == "guard":
                lg.send("AB12C")
            elif kind in ("ok", "fail", "exit"):
                done.set()
        with mock.patch.object(APP, "steamcmd_path", lambda: sh):
            lg = APP.SteamCmdLogin("arab_gamer", on_event)
            lg.start()
            self.assertTrue(done.wait(15), seen)
        self.assertEqual([k for k, _ in seen if k != "exit"], ["password", "guard", "ok"], seen)
        self.assertEqual(dict(seen)["ok"], "76561197960278073")
        self.assertNotIn("secret", repr(seen))  # كلمة المرور لا تظهر في أي حدث

    def test_saved_account_and_logout(self):
        with mock.patch.object(APP, "steamcmd_dir", lambda: os.path.join(HOME, "scmd")):
            self.addCleanup(shutil.rmtree, os.path.join(HOME, "scmd"), True)
            APP.steamcmd_save_account("arab_gamer", "76561197960278073")
            self.assertEqual((APP.steamcmd_user(), APP.steamcmd_sid()), ("arab_gamer", "76561197960278073"))
            os.makedirs(os.path.join(HOME, "scmd", "config"), exist_ok=True)
            open(os.path.join(HOME, "scmd", "config", "config.vdf"), "w").close()  # الدخول المحفوظ في SteamCMD
            APP.steamcmd_logout()
            self.assertEqual((APP.steamcmd_user(), APP.steamcmd_sid()), ("", ""))
            self.assertFalse(os.path.exists(os.path.join(HOME, "scmd", "config", "config.vdf")))

    def test_logout_clears_both(self):
        """تسجيل خروج واحد: قائمة الألعاب ودخول SteamCMD معاً."""
        called = []
        with mock.patch.object(APP, "steamcmd_logout", lambda: called.append(1)), \
                mock.patch.object(APP, "_store_set", lambda k, v: called.append((k, v))):
            APP.store_logout("steam")
        self.assertIn(1, called)
        self.assertIn(("steam", None), called)


class SteamCmdOwnedGames(unittest.TestCase):
    """قائمة الألعاب من دخول SteamCMD نفسه (licenses_print): بلا صفحة ستيم ولا مفتاح API، ولو كانت قائمتك خاصة.
    على الماك 5.135.0 فشلت القائمة الخاصة ثم انهارت نافذة صفحة ستيم (web_helper exit=11) فظهرت نافذة مفتاح API."""

    OUT = ("Logging in user 'u' [U:1:12345] to Steam Public...OK\n"
           "License packageID 0:\n - State   : Active( flags 0 ) - Purchased : Thu Jan  1 03:00:00 1970 in \"US\", Complimentary\n"
           " - Apps    : 7, 760, (2 in total)\n - Depots  : 0, 1, (2 in total)\n"
           "License packageID 469:\n - State   : Active( flags 0 ) - Purchased : Sat Jan  5 2019 in \"SA\", Store\n"
           " - Apps    : 1229880, 1229881, (2 in total)\n"
           "License packageID 9001:\n - Apps    : 871980, (1 in total)\n")

    def test_parse_licenses(self):
        self.assertEqual(APP.steamcmd_parse_licenses(self.OUT), ["7", "760", "871980", "1229880", "1229881"])

    def test_owned_games_via_steamcmd(self):
        info = {"1229880": {"name": "Koumajou Remilia", "type": 0, "works": ["windows"], "deck": 3},
                "1229881": {"name": "Koumajou Remilia Soundtrack", "type": 4, "works": [], "deck": 0},
                "871980": {"name": "Digimon World", "type": 0, "works": ["windows"], "deck": 2},
                "7": {"name": "Steam Client", "type": 6, "works": [], "deck": 0}}
        with mock.patch.object(APP, "steamcmd_licenses", lambda user: APP.steamcmd_parse_licenses(self.OUT)), \
                mock.patch.object(APP, "steam_store_items", lambda ids: {i: info[i] for i in ids if i in info}), \
                mock.patch.object(APP, "steamcmd_user", lambda: "u"):
            got = APP._steam_owned({"id": "76561197960278073", "via": "steamcmd"})
        self.assertEqual(sorted((g["id"], g["title"], g["works"]) for g in got),
                         [("1229880", "Koumajou Remilia", ["windows"]), ("871980", "Digimon World", ["windows"])])


class DownloadTruncated(unittest.TestCase):
    """Blazing Aries: «الملفات غير متطابقة» — أرشيف الإنترنت أغلق الاتصال بعد 34 من 55 ميغابايت (جُرّب من جهاز المستخدم)،
    والتحميل قبِل الجزء كملف كامل فرفضته البصمة. الناقص يُعاد بـ curl."""
    def test_short_body_falls_back_to_curl(self):
        class R(io.BytesIO):
            headers = {"Content-Length": "100"}

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        dest = os.path.join(d, "f.exe")
        seen = []

        def curl(args, timeout):
            seen.append(args)
            with open(args[args.index("-o") + 1], "wb") as f:
                f.write(b"x" * 100)
        with mock.patch.object(APP.urllib.request, "urlopen", lambda *a, **k: R(b"x" * 40)), \
                mock.patch.object(APP, "_curl", curl):
            APP.download("https://web.archive.org/x.exe", dest)
        self.assertEqual(len(seen), 1)
        self.assertEqual(os.path.getsize(dest), 100)


class MacSteamOnlyForMacLibrary(unittest.TestCase):
    """جهاز المستخدم (5.139.0): «العب» في Bloodstained (حمّلها ستيم لويندوز إلى ~/Games/Steam) فتح ستيم الماك
    بـ steam://rungameid وبقي «جاري التشغيل». ألعاب ويندوز تمر بالمشغّل المدمج وستيم لويندوز."""
    def test_windows_game_with_appid_not_sent_to_mac_steam(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        open(os.path.join(d, "Game.exe"), "wb").close()
        with open(os.path.join(d, "steam_appid.txt"), "w") as f:
            f.write("838310")
        with mock.patch.object(APP.sys, "platform", "darwin"):
            how = APP.find_launch({"path": d, "appid": "838310"})
        self.assertNotEqual((how or {}).get("kind"), "steam")

    def test_mac_steam_library_game_still_via_steam(self):
        lib = os.path.join(HOME, "Library", "Application Support", "Steam", "steamapps", "common", "X")
        os.makedirs(lib, exist_ok=True)
        self.addCleanup(shutil.rmtree, os.path.join(HOME, "Library"), True)
        with mock.patch.object(APP.sys, "platform", "darwin"), \
                mock.patch.object(APP.os.path, "expanduser", lambda p: p.replace("~", HOME)):
            how = APP.find_launch({"path": lib, "appid": "10"})
        self.assertEqual(how, {"kind": "steam", "target": "10"})


class WineBase(unittest.TestCase):
    """البيئة الأساسية الجاهزة (طلب المستخدم 2026-12-25): مكونات ويندوز الشائعة تُبنى مرة، وكل لعبة جديدة تبدأ
    بنسخة منها، فلا تطلب ملفات قبل أول تشغيل (Blazing Aries: تحميل ثم «الملفات غير متطابقة» ثم شاشة سوداء)."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self._cd = APP.CACHE_DIR
        APP.CACHE_DIR = self.tmp
        self.addCleanup(setattr, APP, "CACHE_DIR", self._cd)
        p_ = mock.patch.object(APP, "_wine_base_key", lambda wine: "K|" + wine)
        p_.start()
        self.addCleanup(p_.stop)

    def _fake_base(self, key="K|/w/wine", pkgs=("vcrun2022", "d3dx9")):
        b = APP.wine_base_dir()
        os.makedirs(os.path.join(b, "drive_c", "windows", "system32"), exist_ok=True)
        open(os.path.join(b, "system.reg"), "w").close()
        with open(os.path.join(b, "arabizer_packages.json"), "w") as f:
            json.dump(list(pkgs), f)
        with open(os.path.join(b, "base.json"), "w") as f:
            json.dump({"key": key, "ok": list(pkgs), "failed": {}}, f)
        return b

    def test_safe_set_only(self):
        """الخطرة (‎.NET وDirectMusic وXAudio الأصلي) لا تدخل البيئة الأساسية: تكسر ألعاباً لا تحتاجها."""
        self.assertEqual(set(APP.WINE_BASE_PKGS), {"vcrun2022", "d3dx9", "d3dx10", "d3dx11", "d3dcompiler_43", "gmdls"})

    def test_new_game_starts_from_base(self):
        self._fake_base()
        pref = os.path.join(self.tmp, "wine-games", "Game-1")
        self.assertTrue(APP.wine_seed_prefix(pref, "/w/wine"))
        self.assertTrue(os.path.isfile(os.path.join(pref, "system.reg")))
        self.assertFalse(os.path.exists(os.path.join(pref, "base.json")))
        self.assertEqual(APP.wine_packages_installed(pref), {"vcrun2022", "d3dx9"})  # لا تُطلب ثانية
        self.assertFalse(APP.wine_seed_prefix(pref, "/w/wine"))  # بيئة موجودة لا تُمس

    def test_other_wine_not_seeded(self):
        """بيئة بُنيت بـ Wine آخر (نسخة ثانية، أو Wine ستيم) لا تصلح: تجهيز عادي."""
        self._fake_base()
        pref = os.path.join(self.tmp, "wine-games", "Game-2")
        self.assertFalse(APP.wine_seed_prefix(pref, "/other/wine"))
        self.assertFalse(os.path.exists(pref))

    def test_build_is_atomic_and_keeps_going(self):
        """تُبنى في مجلد مؤقت ثم تُنقل؛ فشل مكوّن (رابط أرشيف معطّل) لا يوقف البقية ويُسجَّل."""
        def inst(wine, prefix, names, progress=None, step=print, root=None):
            if names == ["gmdls"]:
                raise RuntimeError("لا يطابق")
            for n in names:
                APP.wine_mark_package(prefix, n)
            return names

        def run(cmd, timeout=None, env=None):
            if "wineboot" in cmd:
                open(os.path.join(env["WINEPREFIX"], "system.reg"), "w").close()
            return 0, ""
        with mock.patch.object(APP, "wine_install_packages", inst), mock.patch.object(APP, "_run", run):
            APP.wine_base_build("/w/wine")
        b = APP.wine_base_ready("/w/wine")
        self.assertEqual(b, APP.wine_base_dir())
        info = json.load(open(os.path.join(b, "base.json")))
        self.assertIn("gmdls", info["failed"])
        self.assertIn("vcrun2022", info["ok"])
        self.assertFalse(os.path.exists(b + ".tmp"))


class SteamAgent(unittest.TestCase):
    """وكيلنا لحساب ستيم: دخول برمز QR من نظام ستيم الرسمي (IAuthenticationService عبر HTTPS)، ثم ألعابك كلها مع وقت
    اللعب وآخر تشغيل (GetOwnedGames). لا كلمة مرور ولا مفتاح API. شكل الردود مأخوذ من خوادم ستيم نفسها (2026-12-25)."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self._cd = APP.CACHE_DIR
        APP.CACHE_DIR = self.tmp
        self.addCleanup(setattr, APP, "CACHE_DIR", self._cd)
        self.vault = {}
        for n, f in (("_steam_secret_save", lambda t: self.vault.__setitem__("t", t)),
                     ("_steam_secret_load", lambda: self.vault.get("t", "")),
                     ("_steam_secret_delete", lambda: self.vault.pop("t", None))):
            p_ = mock.patch.object(APP, n, f)
            p_.start()
            self.addCleanup(p_.stop)

    @staticmethod
    def _jwt(sub, exp):
        import base64
        b = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")  # noqa: E731
        return "%s.%s.sig" % (b({"alg": "EdDSA"}), b({"sub": sub, "exp": exp}))

    def test_qr_login_flow(self):
        calls = []

        def sreq(url, form=None, **k):
            calls.append((url.split("/")[-3], form))
            if "BeginAuthSessionViaQR" in url:
                return {"response": {"client_id": "4294", "challenge_url": "https://s.team/q/1/4294",
                                     "request_id": "yJIR==", "interval": 5, "version": 1}}
            if len([c for c in calls if c[0] == "PollAuthSessionStatus"]) < 2:
                return {"response": {"had_remote_interaction": False}}
            return {"response": {"refresh_token": self._jwt("76561198138123739", 2000000000),
                                 "access_token": self._jwt("76561198138123739", 1900000000), "account_name": "abukarar"}}
        with mock.patch.object(APP, "_sreq", sreq):
            s = APP.steam_qr_begin()
            self.assertEqual(s["url"], "https://s.team/q/1/4294")
            self.assertEqual(calls[0][1]["device_friendly_name"], "Game Arabizer")
            self.assertIsNone(APP.steam_qr_poll(s))  # الجوال لم يوافق بعد
            acc = APP.steam_qr_poll(s)
        self.assertEqual(acc, {"sid": "76561198138123739", "name": "abukarar"})
        self.assertTrue(self.vault["t"])  # الرمز في سلسلة المفاتيح، لا في ملف
        self.assertNotIn("refresh", open(os.path.join(self.tmp, "steam_agent.json")).read())
        self.assertEqual(APP.steam_agent_sid(), "76561198138123739")

    def _web(self, fin=None, cookie_tok=None):
        """خادم الدخول كما في صفحة ستيم: finalizelogin ← transfer_info ← كعكة steamLoginSecure فيها رمز وصول."""
        sid, seen = "76561198138123739", []
        tok = cookie_tok or self._jwt(sid, 9999999999)

        def post(url, form):
            seen.append((url, form))
            if url.endswith("/jwt/finalizelogin"):
                return fin or {"steamID": sid, "redir": "x", "transfer_info": [
                    {"url": "https://store.steampowered.com/login/settoken", "params": {"nonce": "n1", "auth": "a1"}},
                    {"url": "https://steamcommunity.com/login/settoken", "params": {"nonce": "n2", "auth": "a2"}}]}, []
            return {"result": 1}, ["steamLoginSecure=%s%%7C%%7C%s; Path=/; Secure; HttpOnly" % (sid, tok)]
        return post, seen

    def _logged(self):
        self.vault["t"] = self._jwt("76561198138123739", 2000000000)
        with open(os.path.join(self.tmp, "steam_agent.json"), "w") as f:
            json.dump({"sid": "76561198138123739", "name": "abukarar"}, f)

    def test_owned_games_with_playtime(self):
        """جهاز المستخدم (5.157.3): «انتهى دخول ستيم» بعد يوم من الدخول، وقائمة الألعاب لم تتجدد قط. رمز التجديد صالح
        شهوراً، لكن ستيم يرفض (AccessDenied) تجديد رمز نوع «متصفح» بـ GenerateAccessTokenForApp. المتصفح يجدده بتبادل
        صفحة الدخول (jwt/finalizelogin)، وهذا ما نفعله الآن."""
        self._logged()
        post, seen = self._web()

        def sreq(url, form=None, **k):
            self.assertNotIn("GenerateAccessTokenForApp", url)
            self.assertIn("access_token=", url)
            return {"response": {"game_count": 1, "games": [
                {"appid": 1229880, "name": "Koumajou Remilia", "playtime_forever": 125, "rtime_last_played": 1735000000}]}}
        with mock.patch.object(APP, "_sreq", sreq), mock.patch.object(APP, "_steam_login_post", post), \
                mock.patch.dict(APP._steam_access, clear=True):
            g = APP.steam_agent_owned()
            APP.steam_agent_owned()
        self.assertEqual((g[0]["id"], g[0]["playtime"], g[0]["last_played"]), ("1229880", 125 * 60, 1735000000))
        self.assertEqual(len(seen), 2)  # تبادل واحد؛ رمز الوصول يُحفظ في الذاكرة حتى ينتهي
        self.assertEqual(seen[0][1]["nonce"], self.vault["t"])
        self.assertEqual(seen[1][1], {"steamID": "76561198138123739", "nonce": "n1", "auth": "a1"})

    def test_chat_gets_the_community_token(self):
        self._logged()
        post, seen = self._web()
        with mock.patch.object(APP, "_steam_login_post", post), mock.patch.dict(APP._steam_access, clear=True):
            val = APP.steam_agent_web_cookie()
            APP.steam_agent_web_cookie()
        self.assertTrue(val.startswith("76561198138123739||"))
        self.assertEqual([u for u, _f in seen][1:], ["https://steamcommunity.com/login/settoken"])

    def test_renewal_failures_are_told_apart(self):
        self._logged()
        for fin, want in (({"success": False, "error": 15}, "LOGIN"), ({"success": False, "error": 8}, "LOGIN"),
                          ({"success": False, "error": 20}, "20")):  # 20 = الخدمة متوقفة: ليس انتهاء دخول
            post, _ = self._web(fin=fin)
            with mock.patch.object(APP, "_steam_login_post", post), mock.patch.dict(APP._steam_access, clear=True), \
                    self.assertRaises(APP.StoreError) as cm:
                APP.steam_agent_access_token()
            self.assertIn(want, str(cm.exception))
            self.assertEqual(APP.store_check_state(cm.exception), "bad" if want == "LOGIN" else "net")
        self.assertTrue(self.vault["t"])  # الفشل لا يمسح الدخول

    def test_logout_forgets_everything(self):
        self.vault["t"] = "x"
        with open(os.path.join(self.tmp, "steam_agent.json"), "w") as f:
            json.dump({"sid": "1", "name": "a"}, f)
        APP.steam_agent_logout()
        self.assertEqual(self.vault, {})
        self.assertEqual(APP.steam_agent_sid(), "")


class SteamLogo(unittest.TestCase):
    """شعار ستيم الرسمي بدل الكلمة: يُنزَّل من خادم Valve مرة، ولا يُقبل إلا SVG."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._cd = APP.CACHE_DIR
        APP.CACHE_DIR = self.tmp

    def tearDown(self):
        APP.CACHE_DIR = self._cd
        shutil.rmtree(self.tmp, True)

    def _serve(self, data):
        class R(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        return mock.patch.object(APP.urllib.request, "urlopen", lambda *a, **k: R(data))

    def test_svg_saved_once(self):
        self.assertTrue(APP.STEAM_LOGO_URL.startswith("https://store.cloudflare.steamstatic.com/"))
        with self._serve(b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'):
            p = APP.fetch_steam_logo()
        self.assertEqual(p, APP.steam_logo_file())
        with mock.patch.object(APP.urllib.request, "urlopen", side_effect=AssertionError("نزّل ثانية")):
            self.assertEqual(APP.fetch_steam_logo(), p)

    def test_not_svg_rejected(self):
        with self._serve(b"<html>blocked</html>"):
            self.assertIsNone(APP.fetch_steam_logo())
        self.assertIsNone(APP.steam_logo_file())


class SteamForWindows(unittest.TestCase):
    """ألعاب ستيم المحمية (Steamworks) تعمل بجانب ستيم لويندوز داخل المشغّل المدمج. Koumajou Remilia وAmazing Princess
    Sarah (‏«Callback dispatcher is not initialized») أُغلقتا لأن برنامج ستيم لا يعمل معهما."""

    def setUp(self):
        self.pref = os.path.join(HOME, "stw-prefix")
        self.steam = os.path.join(self.pref, "drive_c", "Program Files (x86)", "Steam")
        os.makedirs(os.path.join(self.steam, "config"), exist_ok=True)
        os.makedirs(os.path.join(self.steam, "steamapps"), exist_ok=True)
        open(os.path.join(self.steam, "steam.exe"), "wb").close()
        self.lib = os.path.join(HOME, "stw-library")
        self.game = os.path.join(HOME, "Games", "Steam", "Koumajou Remilia Scarlet Symphony")
        os.makedirs(os.path.join(self.game, "steamapps"), exist_ok=True)
        with open(os.path.join(self.game, "steamapps", "appmanifest_1229880.acf"), "w", encoding="utf-8") as f:
            f.write('"AppState"\n{\n\t"appid"\t\t"1229880"\n\t"name"\t\t"Koumajou Remilia"\n'
                    '\t"StateFlags"\t\t"4"\n\t"installdir"\t\t"Koumajou Remilia Scarlet Symphony"\n}\n')
        for x in (self.pref, self.lib, os.path.join(HOME, "Games", "Steam")):
            self.addCleanup(shutil.rmtree, x, True)
        for n, v in (("steamwin_prefix", lambda: self.pref), ("steamwin_library", lambda: self.lib),
                     ("steamwin_wine", lambda: "/ws/bin/wine")):
            p_ = mock.patch.object(APP, n, v)
            p_.start()
            self.addCleanup(p_.stop)

    def test_download_via_steam_queues_manifest(self):
        """التحميل عبر ستيم لويندوز المخفي (بلا SteamCMD ولا كلمة مرور): appmanifest بحالة «يحتاج تحديث» (1026)
        في مكتبتنا، ومجلد اللعبة رابط إلى مكانها في ~/Games/Steam، فيحمّل ستيم إليه مباشرة."""
        dest = os.path.join(HOME, "Games", "Steam", "Doki Doki Literature Club")
        APP.steamwin_queue_download(dest, "698780", "Doki Doki Literature Club")
        man = APP.vdf_load(open(os.path.join(self.lib, "steamapps", "appmanifest_698780.acf"), encoding="utf-8").read())
        self.assertEqual(man["AppState"]["StateFlags"], "1026")
        link = os.path.join(self.lib, "steamapps", "common", man["AppState"]["installdir"])
        self.assertEqual(os.path.realpath(link), os.path.realpath(dest))
        self.assertTrue(APP.steamwin_registered("698780"))

    def test_download_progress_and_done(self):
        dest = os.path.join(HOME, "Games", "Steam", "DDLC")
        APP.steamwin_queue_download(dest, "698780", "DDLC")
        mp = os.path.join(self.lib, "steamapps", "appmanifest_698780.acf")

        def put(flags, a, b):
            m = APP.vdf_load(open(mp, encoding="utf-8").read())
            m["AppState"].update(StateFlags=str(flags), BytesDownloaded=str(a), BytesToDownload=str(b))
            open(mp, "w", encoding="utf-8").write(APP.vdf_dump(m))
        seq = [(1026, 0, 0), (1026, 100, 300), (1026, 300, 300), (4, 300, 300)]
        seen = []

        def sleep(t):
            if seq:
                put(*seq.pop(0))
        with mock.patch.object(APP, "steamwin_logged_in", lambda: "76561198138123739"), \
                mock.patch.object(APP, "steamwin_restart_for_downloads", lambda: None), \
                mock.patch.object(APP, "steamwin_start", lambda *a, **k: None), \
                mock.patch.object(APP, "steamwin_reconnect", lambda: False), \
                fake_sleep(sleep):
            out = APP.steamwin_download({"id": "698780", "title": "DDLC", "dest": dest}, lambda: False,
                                        lambda a, b: seen.append((a, b)))
        self.assertEqual(out, dest)
        self.assertIn((100, 300), seen)

    def test_verify_asks_steam_to_check_and_waits(self):
        """«التحقق من الملفات»: الطلب يُكتب وستيم مغلق (وهو مفتوح يكتب سجله فوقه)، والنتيجة حجم ما أُعيد تنزيله."""
        mp = os.path.join(self.lib, "steamapps", "appmanifest_1229880.acf")
        read = lambda: APP.vdf_load(open(mp, encoding="utf-8").read())["AppState"]  # noqa: E731
        for repaired in (0, 5000):
            order, asked = [], []

            def start(args, log=None):
                order.append("start")
                asked.append(read())
                self.assertEqual(args, ["-silent"])  # لا steam://validate: يفتح نافذة ستيم
            seq = [("6", 0, repaired), ("4", repaired, repaired)]

            def sleep(t):
                f, a, b = seq.pop(0)
                st = read()
                st.pop("FullValidateBeforeNextUpdate", None)
                st.update(StateFlags=f, BytesDownloaded=str(a), BytesToDownload=str(b))
                open(mp, "w", encoding="utf-8").write(APP.vdf_dump({"AppState": st}))
            with mock.patch.object(APP, "steamwin_logged_in", lambda: "76561198138123739"), \
                    mock.patch.object(APP, "steamwin_shutdown", lambda: order.append("stop")), \
                    mock.patch.object(APP, "steamwin_start", start):
                got = APP.steamwin_verify(self.game, "1229880", None, lambda t: None, sleep)
            self.assertEqual(order, ["stop", "start"])
            self.assertEqual((asked[0]["StateFlags"], asked[0]["FullValidateBeforeNextUpdate"]), ("6", "1"))
            self.assertEqual(asked[0]["BytesToDownload"], "0")  # أرقام تنزيل سابق لا تُحسب إصلاحاً
            self.assertEqual(got, repaired)

    def test_verify_only_for_steam_games(self):
        with mock.patch.object(APP.sys, "platform", "darwin"):
            self.assertEqual(APP.steam_verify_kind({"appid": "1", "steamcmd": True}, self.game), "win")
        with mock.patch.object(APP.sys, "platform", "linux"):
            self.assertIsNone(APP.steam_verify_kind({"appid": "1", "steamcmd": True}, self.game))
        self.assertIsNone(APP.steam_verify_kind({"appid": "1"}, self.game))  # رقم ستيم للغلاف فقط، واللعبة من متجر آخر
        self.assertIsNone(APP.steam_verify_kind({}, self.game))

    def test_progress_follows_what_steam_wrote_not_the_stale_manifest(self):
        """DRAGON QUEST III على جهاز المستخدم: البرنامج يعرض «3.9 MB / 14.5 GB» وستيم نزّل 2.4 GB. ستيم لا يحدّث
        BytesDownloaded في appmanifest أثناء التحميل (بقي 4059888 دقائق)؛ ما يكتبه فعلاً في
        steamapps/downloading/<appid> هو التقدّم الحي، منسوباً إلى BytesToStage."""
        man = {"BytesDownloaded": "4059888", "BytesToDownload": "15613785632", "BytesToStage": "16388786600"}
        a, b = APP.steamwin_progress(man, 8194393300)  # نصف ما سيُكتب
        self.assertEqual(b, 15613785632)
        self.assertAlmostEqual(a / b, 0.5, places=3)
        self.assertEqual(APP.steamwin_progress(man, 0), (4059888, 15613785632))
        self.assertEqual(APP.steamwin_progress(man, 99 ** 9)[0], 15613785632)  # لا يتجاوز الكل
        self.assertEqual(APP.steamwin_progress({"BytesDownloaded": "500", "BytesToDownload": "1000"}, 10 ** 6), (500, 1000))
        self.assertEqual(APP.steamwin_progress({}, 10 ** 6), (0, 0))
        d = os.path.join(self.lib, "steamapps", "downloading", "2701660", "Game", "Paks")
        os.makedirs(d)
        for n, size in (("a.pak", 300000), ("b.pak", 200000)):
            with open(os.path.join(d, n), "wb") as f:
                f.write(b"x" * size)
        got = APP.steamwin_staged("2701660")
        self.assertTrue(500000 <= got <= 500000 + 2 * 65536, got)
        self.assertEqual(APP.steamwin_staged("1"), 0)

    def test_download_reports_live_progress(self):
        dest = os.path.join(HOME, "Games", "Steam", "DQ3")
        APP.steamwin_queue_download(dest, "2701660", "DQ3")
        mp = os.path.join(self.lib, "steamapps", "appmanifest_2701660.acf")
        m = APP.vdf_load(open(mp, encoding="utf-8").read())
        m["AppState"].update(BytesDownloaded="10", BytesToDownload="1000", BytesToStage="2000")
        open(mp, "w", encoding="utf-8").write(APP.vdf_dump(m))
        staged, seen = [0, 500, 1000, 1500], []

        def sleep(t):
            if len(staged) > 1:
                staged.pop(0)
            else:
                m["AppState"].update(StateFlags="4", BytesDownloaded="1000")
                open(mp, "w", encoding="utf-8").write(APP.vdf_dump(m))
        with mock.patch.object(APP, "steamwin_logged_in", lambda: "76561198138123739"), \
                mock.patch.object(APP, "steamwin_restart_for_downloads", lambda: None), \
                mock.patch.object(APP, "steamwin_start", lambda *a, **k: None), \
                mock.patch.object(APP, "steamwin_reconnect", lambda: False), \
                mock.patch.object(APP, "steamwin_staged", lambda appid: staged[0]), \
                fake_sleep(sleep):
            APP.steamwin_download({"id": "2701660", "title": "DQ3", "dest": dest}, lambda: False,
                                  lambda a, b: seen.append((a, b)))
        self.assertEqual(seen, [(10, 1000), (250, 1000), (500, 1000), (750, 1000)])

    def _paused(self, running, game_open=False, stop="hold"):
        dest = os.path.join(HOME, "Games", "Steam", "DDLC")
        APP.steamwin_queue_download(dest, "698780", "DDLC")
        os.makedirs(os.path.join(self.lib, "steamapps", "downloading", "698780"), exist_ok=True)
        Path(self.lib, "steamapps", "downloading", "state_698780_698781.patch").write_bytes(b"x")
        calls = []
        with mock.patch.object(APP, "steamwin_running", lambda: running), \
                mock.patch.object(APP, "steamwin_game_open", lambda: game_open), \
                mock.patch.object(APP, "steamwin_shutdown", lambda: calls.append("stop")):
            if stop == "hold":
                with mock.patch.object(APP, "steamwin_logged_in", lambda: "76561198138123739"), \
                        mock.patch.object(APP, "steamwin_start", lambda *a, **k: None), \
                        mock.patch.object(APP, "steamwin_restart_for_downloads", lambda: None):
                    with self.assertRaises(APP.DlStopped):
                        APP.steamwin_download({"id": "698780", "title": "DDLC", "dest": dest}, lambda: True)
            else:
                APP.steamwin_library_change("698780", stop)
        return dest, calls, os.path.join(self.lib, "steamapps", "appmanifest_698780.acf")

    def test_pause_really_stops_steam(self):
        """«إيقاف مؤقت»: ستيم كان يكمل التنزيل وحده في الخلفية. السجل يُخفى عنه وهو مغلق، ويرجع عند الإكمال."""
        dest, calls, mp = self._paused(True)
        self.assertEqual(calls, ["stop"])
        self.assertFalse(os.path.isfile(mp))
        self.assertTrue(os.path.isdir(os.path.join(self.lib, "steamapps", "downloading", "698780")))  # ما نزل يبقى
        APP.steamwin_queue_download(dest, "698780", "DDLC")
        self.assertEqual(APP._steamwin_manifest("698780")["StateFlags"], "1026")

    def test_change_waits_while_a_steam_game_runs(self):
        """لعبة تعمل عبر ستيم: إغلاقه يغلقها، فالإزالة تنتظر تشغيله القادم."""
        _d, calls, mp = self._paused(True, game_open=True, stop="forget")
        self.assertEqual(calls, [])
        self.assertTrue(os.path.isfile(mp))
        with mock.patch.object(APP, "steamwin_running", lambda: True):
            APP.steamwin_library_settle()
        self.assertTrue(os.path.isfile(mp))
        with mock.patch.object(APP, "steamwin_running", lambda: False):
            APP.steamwin_library_settle()
        self.assertFalse(os.path.isfile(mp))
        self.assertEqual(os.listdir(os.path.join(self.lib, "steamapps", "downloading")), [])  # ولا ملف حالة
        self.assertEqual(APP._steamwin_pending(), {})

    def test_uninstall_then_download_again(self):
        """لعبة ستيم حُذفت من البرنامج: سجلها كان يبقى «مثبتة» في ستيم، فيعود تنزيلها «مكتملاً» بلا ملفات."""
        APP.steamwin_adopt(self.game, "1229880")
        link = os.path.join(self.lib, "steamapps", "common", "Koumajou Remilia Scarlet Symphony")
        self.assertTrue(os.path.islink(link))

        def trash(path):
            shutil.rmtree(path)
        with mock.patch.object(APP, "move_to_trash", trash), \
                mock.patch.object(APP, "steamwin_running", lambda: False):
            st, _m = APP.uninstall_game({"path": self.game, "appid": "1229880", "steamcmd": True, "name": "K"})
        self.assertEqual(st, "trashed")
        self.assertFalse(os.path.lexists(link))
        self.assertFalse(APP.steamwin_registered("1229880"))
        APP.steamwin_queue_download(self.game, "1229880", "Koumajou Remilia")
        self.assertEqual(APP._steamwin_manifest("1229880")["StateFlags"], "1026")

    def test_deleted_outside_the_app_downloads_again(self):
        APP.steamwin_adopt(self.game, "1229880")
        shutil.rmtree(self.game)
        APP.steamwin_queue_download(self.game, "1229880", "Koumajou Remilia")
        self.assertEqual(APP._steamwin_manifest("1229880")["StateFlags"], "1026")

    @staticmethod
    def _bin_kv(d, names=None):
        """يكتب KeyValues الثنائية كما يكتبها ستيم (names: جدول الأسماء في appinfo الجديد)."""
        out = b""
        for k, v in d.items():
            if names is None:
                key = k.encode("utf-8") + b"\0"
            else:
                if k not in names:
                    names.append(k)
                key = struct.pack("<I", names.index(k))
            if isinstance(v, dict):
                out += b"\0" + key + SteamForWindows._bin_kv(v, names)
            elif isinstance(v, str):
                out += b"\1" + key + v.encode("utf-8") + b"\0"
            else:
                out += b"\2" + key + struct.pack("<i", v)
        return out + b"\x08"

    def test_download_size_from_steam_cache(self):
        """حجم التنزيل قبل البدء: من appcache/appinfo/*.vdf (رأس 44، فهرس 80 لكل لعبة، جدول أسماء، بيانات)."""
        pub = lambda size, down: {"manifests": {"public": {"gid": "1", "size": str(size), "download": down}}}  # noqa: E731
        apps = {10: {"appinfo": {"common": {"name": "Other"}}}, 1332010: {"appinfo": {"common": {"name": "Stray"}, "depots": {
            "228988": {"depotfromapp": 228980, "sharedinstall": 1},
            "1332011": dict(pub(6000, 5000), config={"oslist": "windows"}),
            "1332012": dict(pub(8000, 7000), config={"oslist": "macos"}),
            "1332013": dict(pub(100, 90), dlcappid=99),
            "1332014": dict(pub(300, 200), config={"language": "japanese"}),
            "branches": {"public": {"buildid": 1}}}}}}
        names, blobs = [], []
        for d in apps.values():
            blobs.append(b"\x11" * 20 + self._bin_kv(d, names))
        idx = off = b""
        off = 0
        for a, b in zip(apps, blobs):
            idx += struct.pack("<III", a, off, len(b)) + b"\0" * 68
            off += len(b)
        tab = b"\0".join(n.encode() for n in names) + b"\0"
        head = struct.pack("<9I", 0x0756442A, 1, 76, 256, len(apps), len(idx), len(names), len(tab), off) + b"\0" * 8
        folder = os.path.join(self.steam, "appcache", "appinfo")
        os.makedirs(folder)
        Path(folder, "appinfo_4c.vdf").write_bytes(head + idx + tab + b"".join(blobs))
        Path(folder, "appinfo_4d.vdf").write_bytes(b"broken")  # ملف تالف لا يوقف البحث
        self.assertEqual(APP.steam_appinfo(1332010)["common"]["name"], "Stray")
        self.assertEqual(APP.steam_download_size("1332010"), (5000, 6000))  # ويندوز فقط، بلا إضافة ولا لغة أخرى
        self.assertEqual(APP.steam_download_size("5"), (0, 0))

    def test_achievement_icon_file_name(self):
        """ستيم يسمّي ملف الأيقونة ببصمة SHA-1 لاسمها مع ‎.jpg‎ (زوج حقيقي من Koumajou Remilia)."""
        self.assertEqual(APP.steam_ach_icon("1229880", "a9e7c63cca929e6b3d0b562e5e2ae7304c3bc9e1.jpg"),
                         os.path.join(self.steam, "appcache", "achievementscache", "1229880", "6286f9a52b45714fbbb0f2d3d0e9b8044fd0ef03"))
        self.assertEqual(APP.steam_ach_icon("1229880", ""), "")

    def test_achievements_from_steam_cache(self):
        folder = os.path.join(self.steam, "appcache", "stats")
        os.makedirs(folder)
        ach = lambda n, **k: {"name": n, "display": dict({"name": {"english": n, "token": "T"},  # noqa: E731
                                                          "desc": {"english": "d " + n}, "hidden": 0,
                                                          "icon": "aa.jpg", "icon_gray": "bb.jpg"}, **k)}
        Path(folder, "UserGameStatsSchema_42.bin").write_bytes(self._bin_kv({"42": {"stats": {
            "1": {"bits": {"0": ach("First"), "1": ach("Second", hidden=1), "31": ach("Last")}},
            "2": {"name": "deaths", "type": "1"}}}}))
        with mock.patch.object(APP, "steamwin_logged_in", lambda: "76561198138123739"):
            self.assertEqual(sum(a["done"] for a in APP.steam_achievements("42")), 0)  # لم يلعبها بعد
            Path(folder, "UserGameStats_177858011_42.bin").write_bytes(self._bin_kv({"cache": {"crc": 1, "1": {
                "data": -2147483647, "AchievementTimes": {"0": 100, "31": 200}}}}))  # البتّان 0 و31
            got = APP.steam_achievements("42")
            self.assertEqual([(a["name"], a["done"]) for a in got], [("Last", True), ("First", True), ("Second", False)])
            self.assertTrue(got[2]["hidden"])
            self.assertNotEqual(got[0]["icon"], got[2]["icon"])  # المقفل بأيقونته الرمادية
            self.assertEqual(APP.steam_achievements("43"), [])

    def test_download_needs_steam_login(self):
        with mock.patch.object(APP, "steamwin_logged_in", lambda: ""):
            with self.assertRaises(APP.StoreError) as cm:
                APP.steamwin_download({"id": "1", "title": "x", "dest": os.path.join(HOME, "Games", "Steam", "x")},
                                      lambda: False)
        self.assertEqual(str(cm.exception), "LOGIN")

    # ——— جلسة ستيم (5.156.0): سطور حقيقية من سجلات ستيم على جهاز المستخدم (2026-12-27، DRAGON QUEST III) ———
    _CONSOLE_BOOT = (
        "[2026-12-27 15:41:28] Client version: 1797911173\n"
        "[2026-12-27 15:41:28] CStartupModeManager::ComputeStartupMode: forcing desktopui via -silent\n"
        "[2026-12-27 15:41:49] Console Log Start\n"
        "[2026-12-27 15:41:50] Could not bind socket to 192.168.1.166:27036: 10048 (ipv4 = TRUE ipv6 = FALSE, using = IPv4)\n")
    _CONSOLE_UP = "[2026-12-27 15:42:24] System startup time: 56.34 seconds\n"
    _CONN_ON = (
        "[2026-12-27 15:41:50] [Connected, 4, 3] [U:1:177858011] Logging on [U:1:177858011]\n"
        "[2026-12-27 15:41:50] [Logging On, 4, 3] [U:1:177858011] RecvMsgClientLogOnResponse() : [U:1:177858011] 'OK'\n"
        "[2026-12-27 15:41:50] [Logged On, 4, 3] [U:1:177858011] RecvMsgClientLogOnResponse() : processing complete\n"
        "[2026-12-27 15:42:03] Connectivity test: result=TimedOut (since 0.0s ago), prev=Connected, in progress=0\n")
    _CONN_OLD_OFF = (
        "[2026-12-27 15:39:35] [Logged Off, 0, 0] [U:1:177858011] ConnectionDisconnected() not auto reconnecting due to "
        "user initiated logoff\n")
    _ACT = "[2026-12-27 15:44:%02d] GameAction [AppID 2701660, ActionID 1] : LaunchApp changed task to %s with \"\"\n"

    def test_session_state_from_steam_logs(self):
        st = APP.steam_session_state
        self.assertEqual(st("", "", "", False), "stopped")
        self.assertEqual(st(self._CONSOLE_BOOT, self._CONN_OLD_OFF, "", True), "starting")
        # دخل الحساب قبل أن يكتمل بدء ستيم: ما زال «يبدأ» (لا يستقبل الأوامر بعد)
        self.assertEqual(st(self._CONSOLE_BOOT, self._CONN_OLD_OFF + self._CONN_ON, "", True), "starting")
        up = self._CONSOLE_BOOT + self._CONSOLE_UP
        self.assertEqual(st(up, self._CONN_OLD_OFF + self._CONN_ON, "", True), "ready")
        # «Logged Off» من الجلسة السابقة لا يُحسب على هذه الجلسة
        self.assertEqual(st(up, self._CONN_OLD_OFF, "", True), "connecting")
        off = self._CONN_ON + "[2026-12-27 15:50:00] [Logged Off, 0, 0] [U:1:177858011] ConnectionDisconnected('x')\n"
        self.assertEqual(st(up, off, "", True), "offline")
        self.assertEqual(st(self._CONSOLE_BOOT, "",
                            "[2026-12-24 23:13:59] Downloading update (121,313 of 256,733 KB)...\n", True), "updating")
        # جهاز المستخدم (5.156.0): ستيم بدأ للتو ولم يكتب في console_log بعد، فقُرئت الجلسة السابقة وظهر على الزر
        # «ستيم بلا اتصال». bootstrap_log يكتب «Startup» أولاً: تشغيلة أحدث من آخر جلسة في console_log = يبدأ.
        boot = ("[2026-12-27 17:28:31] Startup - Steam Client launched with: \"C:\\Steam\\steam.exe\" -silent\n"
                "[2026-12-27 17:28:31] Verification complete\n")
        self.assertEqual(st(up, off, boot, True), "starting")
        self.assertEqual(st(up, self._CONN_OLD_OFF + self._CONN_ON, boot, True), "starting")
        old_boot = boot.replace("17:28:31", "15:41:25")  # تشغيلة هذه الجلسة نفسها
        self.assertEqual(st(up, self._CONN_OLD_OFF + self._CONN_ON, old_boot, True), "ready")
        for k in ("stopped", "starting", "updating", "connecting", "ready", "offline"):
            self.assertTrue(APP.STEAM_STATES[k])

    def test_launch_progress_from_console_log(self):
        pr = APP.steam_launch_progress
        self.assertEqual(pr("", "2701660"), ("waiting", ""))
        heard = ('[2026-12-27 15:44:12] ExecCommandLine: ""C:\\Program Files (x86)\\Steam\\steam.exe" -no-cef-sandbox '
                 '-silent -applaunch 2701660"\n')
        self.assertEqual(pr(heard, "2701660"), ("task", ""))
        self.assertEqual(pr(heard, "838310"), ("waiting", ""))  # أمر لعبة أخرى
        t = heard + self._ACT % (12, "CheckShaderDepotManifest") + self._ACT % (16, "SynchronizingCloud")
        self.assertEqual(pr(t, "2701660"), ("task", "SynchronizingCloud"))
        self.assertTrue(APP.STEAM_TASKS["SynchronizingCloud"])
        t += self._ACT % (19, "CreatingProcess") + (
            '[2026-12-27 15:44:19] Game process added : AppID 2701660 ""Z:\\x\\DQIIIHD2DRemake.exe"", ProcID 2112, IP 0.0.0.0:\n')
        self.assertEqual(pr(t, "2701660"), ("running", "CreatingProcess"))
        self.assertEqual(pr(heard + self._ACT % (19, "Completed"), "2701660"), ("running", "Completed"))
        bad = heard + '[2026-12-27 15:44:13] GameAction [AppID 2701660, ActionID 1] : LaunchApp failed with AppError_51 with ""\n'
        self.assertEqual(pr(bad, "2701660"), ("failed", "AppError_51"))

    def _launch(self, tick, **kw):
        """يشغّل steamwin_launch بساعة وهمية؛ tick(ثانية) تكتب في سجلات ستيم ما يكتبه ستيم في تلك الثانية."""
        logs = os.path.join(self.steam, "logs")
        os.makedirs(logs, exist_ok=True)
        cl = os.path.join(logs, "console_log.txt")
        open(cl, "w").write("[old] ExecCommandLine: steam.exe -applaunch 2701660\n" + self._ACT % (1, "Completed"))
        starts, downs, steps, clock = [], [], [], [0.0]


        def sleep(sec):
            clock[0] += sec
            tick(int(clock[0]), lambda text: open(cl, "a").write(text), starts)
        with mock.patch.object(APP, "steamwin_registered", lambda a: True), \
                mock.patch.object(APP, "steamwin_running", lambda: True), \
                mock.patch.object(APP, "steamwin_started", lambda: ""), \
                mock.patch.object(APP, "steamwin_start", lambda args, log=None: starts.append(args) or "P"), \
                mock.patch.object(APP, "steamwin_shutdown", lambda: downs.append(int(clock[0]))), \
                mock.patch.object(APP, "steamwin_stop_client", lambda: downs.append("client")), \
                mock.patch.object(APP, "steam_net_down", lambda: False), \
                mock.patch.object(APP.time, "time", lambda: clock[0]), \
                fake_sleep(sleep):
            r = APP.steamwin_launch(self.game, "2701660", step=steps.append, **kw)
        return r, starts, downs, steps, clock[0]

    def test_launch_waits_for_slow_steam_start(self):
        """جهاز المستخدم (5.155.0): ستيم يحتاج 45–60 ثانية ليستقبل الأوامر. المهلة القديمة (25 ثانية) أرسلت ‎-shutdown‎
        فنفّذه ستيم مع ‎-applaunch‎ في الثانية نفسها وأغلق نفسه وسط التشغيل (3 دقائق بدل دقيقة). ما دام ستيم يكتب في
        سجلاته فهو يعمل: لا إعادة تشغيل."""
        def tick(sec, write, starts):
            if sec < 80 and sec % 20 == 0:
                write("[x] Could not bind socket to 192.168.1.166:27036: 10048\n")
            if sec == 56:
                write(self._CONSOLE_UP)
            if sec == 80:
                write("[x] ExecCommandLine: steam.exe -silent -applaunch 2701660\n" + self._ACT % (12, "CheckShaderDepotManifest"))
            if sec == 84:
                write(self._ACT % (16, "SynchronizingCloud"))
            if sec == 87:
                write(self._ACT % (19, "CreatingProcess") + self._ACT % (19, "Completed"))
        r, starts, downs, steps, t = self._launch(tick)
        self.assertEqual((r, len(starts), downs), ("P", 1, []))
        self.assertLess(t, 95)
        self.assertEqual(steps[0], APP.STEAM_STATES["starting"])
        self.assertIn(APP.STEAM_TASKS["CheckShaderDepotManifest"], steps)
        self.assertIn(APP.STEAM_TASKS["SynchronizingCloud"], steps)
        self.assertEqual(len(steps), len(set(steps)))  # كل خطوة تُبلَّغ مرة

    def test_launch_restarts_only_a_frozen_steam(self):
        """ستيم عالق فعلاً (5.139.0: توقفت سجلاته ولم يصل الأمر): بعد صمت السجلات كلها يُعاد تشغيله مرة واحدة."""
        def tick(sec, write, starts):
            if len(starts) == 2 and not tick.done:
                tick.done = True
                write("[x] ExecCommandLine: steam.exe -silent -applaunch 2701660\n" + self._ACT % (19, "Completed"))
        tick.done = False
        r, starts, downs, steps, t = self._launch(tick, stuck=30)
        self.assertEqual((len(starts), len(downs)), (2, 1))
        self.assertGreaterEqual(downs[0], 30)

    def test_launch_cancel_stops_steam(self):
        """إلغاء أثناء الانتظار: يُغلق ستيم (وإلا شغّل اللعبة لاحقاً حين يصله الأمر المرسل)."""
        up = self._CONSOLE_UP + "[2026-12-27 15:42:25] ExecCommandLine: steam.exe -silent\n"
        for boot, sent in ((None, 0), (5, 1)):  # ستيم ما زال يبدأ: الأمر لم يُرسل بعد. وبعد بدئه: أُرسل
            flag, done = [], []

            def tick(sec, w, st):
                if boot and sec >= boot and not done:
                    done.append(w(up))
                if sec == 20:
                    flag.append(1)
            r, starts, downs, steps, t = self._launch(tick, cancelled=lambda: bool(flag))
            self.assertEqual((r, len(starts), downs), (None, sent, ["client"]))
            self.assertLess(t, 23)

    def test_cancel_waits_for_steam_not_the_whole_prefix(self):
        """جهاز المستخدم: ‎-shutdown‎ أغلق ستيم في ثانيتين، وانتظار بيئة Wine كلها أبقى «جاري الإلغاء» أكثر من دقيقة."""
        cmds, left = [], [True, True, False]
        with mock.patch.object(APP, "steamwin_command", lambda a: (["/w/wine", "steam.exe"] + a, {})), \
                mock.patch.object(APP, "_run", lambda c, t=None, e=None: cmds.append(c)), \
                mock.patch.object(APP, "steamwin_running", lambda: left.pop(0)), \
                fake_sleep(lambda s: None):
            APP.steamwin_stop_client()
        self.assertEqual((cmds, left), ([["/w/wine", "steam.exe", "-shutdown"]], []))

    def test_launch_says_when_steam_never_answers(self):
        def tick(sec, write, starts):
            write("[x] Could not bind socket\n")  # يكتب في سجله ولا يصله الأمر
        with self.assertRaises(RuntimeError) as cm:
            self._launch(tick, patience=60)
        self.assertIn("Steam", str(cm.exception))

    def test_cloud_state_from_steam_log(self):
        """سطور حقيقية من cloud_log على جهاز المستخدم."""
        logs = os.path.join(self.steam, "logs")
        os.makedirs(logs, exist_ok=True)
        cl = os.path.join(logs, "cloud_log.txt")
        self.addCleanup(lambda: os.path.exists(cl) and os.remove(cl))
        self.assertIsNone(APP.steamwin_cloud_state("2701660"))
        with open(cl, "w") as f:
            f.write("[2026-12-27 18:22:43] [AppID 2701660] Successfully synced to ChangeNumber 29\n"
                    "[2026-12-27 18:22:44] [AppID 7] Successfully synced to ChangeNumber 3\n"
                    "[2026-12-27 21:32:16] [AppID 2701660] Starting sync (eval,)\n"
                    "[2026-12-27 21:32:17] [AppID 2701660] Currently already synced to global change number '29', "
                    "should be nothing to download\n")
        import time as _t
        self.assertEqual(APP.steamwin_cloud_state("2701660"),
                         _t.mktime(_t.strptime("2026-12-27 21:32:17", "%Y-%m-%d %H:%M:%S")))
        self.assertIsNone(APP.steamwin_cloud_state("270166"))

    def test_launch_reports_steam_refusal(self):
        def tick(sec, write, starts):
            if sec == 2:
                write("[x] ExecCommandLine: steam.exe -applaunch 2701660\n"
                      '[x] GameAction [AppID 2701660, ActionID 1] : LaunchApp failed with AppError_51 with ""\n')
        with self.assertRaises(RuntimeError) as cm:
            self._launch(tick)
        self.assertIn("AppError_51", str(cm.exception))

    def test_prewarm_starts_steam_once_with_game_registered(self):
        """فتح صفحة لعبة ستيم يبدأ ستيم في الخلفية: اللعبة تُسجَّل في مكتبته قبل بدئه (وإلا أغلقه «العب» ليسجّلها)."""
        calls = []
        e = {"path": self.game, "appid": "1229880", "steamcmd": True}
        with mock.patch.object(APP, "steamwin_installed", lambda: True), \
                mock.patch.object(APP, "steamwin_logged_in", lambda: "7656"), \
                mock.patch.object(APP, "uses_steamworks", lambda r: True), \
                mock.patch.object(APP, "steamwin_registered", lambda a: False), \
                mock.patch.object(APP, "steamwin_adopt", lambda r, a: calls.append(("adopt", a))), \
                mock.patch.object(APP, "steamwin_start", lambda args, log=None: calls.append(("start", tuple(args)))):
            with mock.patch.object(APP, "steamwin_running", lambda: False):
                self.assertEqual(APP.steamwin_prewarm(e), "started")
            self.assertEqual(calls, [("adopt", "1229880"), ("start", ("-silent",))])
            with mock.patch.object(APP, "steamwin_running", lambda: True):  # يعمل: لا شيء
                self.assertEqual(APP.steamwin_prewarm(e), "running")
            with mock.patch.object(APP, "steamwin_running", lambda: False), \
                    mock.patch.object(APP, "steamwin_logged_in", lambda: ""):  # لم يدخل حسابه: لا نافذة دخول مفاجئة
                self.assertEqual(APP.steamwin_prewarm(e), "no-login")
            with mock.patch.object(APP, "steamwin_running", lambda: False):
                self.assertEqual(APP.steamwin_prewarm({"path": self.game}), "not-steam")  # ليست لعبة ستيم
        self.assertEqual(len(calls), 2)

    def _bootlog(self, text):
        os.makedirs(os.path.join(self.steam, "logs"), exist_ok=True)
        with open(os.path.join(self.steam, "logs", "bootstrap_log.txt"), "w", encoding="utf-8") as f:
            f.write(text)

    def test_relaunch_after_self_update(self):
        """جهاز المستخدم (5.137.1): ستيم نزّل تحديثه وكتب «Update complete, launching Steam...» ثم لم يُفتح تحت Wine
        (مرتان: win32 ثم win64)؛ فتح في التشغيلة الثالثة. البرنامج يعيد تشغيله بنفسه."""
        self._bootlog("[2026-12-24 23:13:24] Startup - updater built Jan 29 2026\n"
                      "[2026-12-24 23:14:47] Update complete, launching Steam...\n[2026-12-24 23:14:47] Shutdown\n")
        self.assertTrue(APP.steamwin_quit_after_update())
        self._bootlog("[2026-12-24 23:14:47] Update complete, launching Steam...\n[2026-12-24 23:14:47] Shutdown\n"
                      "[2026-12-24 23:16:15] Startup - updater built Jan 29 2026\n"
                      "[2026-12-24 23:16:15] Verification complete\n")
        self.assertFalse(APP.steamwin_quit_after_update())  # فتح بعد التحديث: لا إعادة

        class P:
            def __init__(self):
                self.n = len(runs)

            def wait(self):
                return 0
        runs = []

        def popen(cmd, **k):
            runs.append(cmd)
            if len(runs) < 3:  # التحديث مرتان، ثم يفتح
                self._bootlog("Startup\nUpdate complete, launching Steam...\nShutdown\n")
            else:
                self._bootlog("Startup\nVerification complete\n")
            return P()
        with mock.patch("subprocess.Popen", popen), mock.patch.object(APP, "_steamwin_prepare", lambda: False), \
                fake_sleep(lambda s: None), \
                mock.patch.object(APP.threading, "Thread", lambda target, daemon=None: type(
                    "T", (), {"start": lambda self_: target()})()):
            APP.steamwin_start(["-silent"])
        self.assertEqual(len(runs), 3)
        self.assertTrue(all(r[-1] == "-silent" for r in runs))

    def test_update_progress_from_bootstrap_log(self):
        self._bootlog("[2026-12-24 23:13:59] Downloading update (121,313 of 256,733 KB)...\n")
        self.assertEqual(APP.steamwin_update_progress(), (121313, 256733))
        self._bootlog("[2026-12-24 23:14:47] Update complete, launching Steam...\n")
        self.assertIsNone(APP.steamwin_update_progress())

    def test_adopt_when_other_launch_made_link(self):
        """5.137.1 على جهاز المستخدم: تشغيلتان معاً ← «File exists» لرابط اللعبة الصحيح."""
        real = os.symlink
        made = []

        def racy(src, dst):
            if not made:
                made.append(1)
                real(src, dst)
            raise FileExistsError(17, "File exists")
        with mock.patch.object(APP.os, "path", APP.os.path), mock.patch("os.symlink", racy):
            APP.steamwin_adopt(self.game, "1229880")
        self.assertEqual(os.path.realpath(os.path.join(self.lib, "steamapps", "common", "Koumajou Remilia Scarlet Symphony")),
                         os.path.realpath(self.game))

    def test_vdf_roundtrip(self):
        t = '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"C:\\\\Program Files (x86)\\\\Steam"\n\t\t"apps"\n\t\t{\n\t\t}\n\t}\n}\n'
        d = APP.vdf_load(t)
        self.assertEqual(d["libraryfolders"]["0"]["path"], "C:\\Program Files (x86)\\Steam")
        self.assertEqual(APP.vdf_load(APP.vdf_dump(d)), d)

    def test_installed_and_login(self):
        self.assertTrue(APP.steamwin_installed())
        self.assertFalse(APP.steamwin_logged_in())
        with open(os.path.join(self.steam, "config", "loginusers.vdf"), "w", encoding="utf-8") as f:
            f.write('"users"\n{\n\t"76561197960278073"\n\t{\n\t\t"AccountName"\t\t"tester"\n'
                    '\t\t"RememberPassword"\t\t"1"\n\t\t"MostRecent"\t\t"1"\n\t}\n}\n')
        self.assertEqual(APP.steamwin_logged_in(), "76561197960278073")

    def test_adopt_game_into_steam_library(self):
        """اللعبة تبقى في مكانها: رابط في مكتبة ستيم + ملف appmanifest، والمكتبة مسجلة في libraryfolders.vdf."""
        self.assertTrue(APP.steamwin_adopt(self.game, "1229880"))  # يحتاج تسجيل المكتبة (ستيم مغلق)
        link = os.path.join(self.lib, "steamapps", "common", "Koumajou Remilia Scarlet Symphony")
        self.assertTrue(os.path.islink(link))
        self.assertEqual(os.path.realpath(link), os.path.realpath(self.game))
        self.assertTrue(os.path.isfile(os.path.join(self.lib, "steamapps", "appmanifest_1229880.acf")))
        with open(os.path.join(self.steam, "steamapps", "libraryfolders.vdf"), encoding="utf-8") as f_:
            lf = APP.vdf_load(f_.read())
        paths = [v["path"] for v in lf["libraryfolders"].values()]
        self.assertIn(APP._winpath(self.lib), paths)
        self.assertIn("1229880", [a for v in lf["libraryfolders"].values() for a in (v.get("apps") or {})])
        self.assertFalse(APP.steamwin_adopt(self.game, "1229880"))  # مرة ثانية: لا تغيير

    def test_protected_game_goes_to_steam(self):
        """«العب» للعبة SteamCMD فيها Steamworks ← ستيم لويندوز، لا Wine مباشرة."""
        os.makedirs(os.path.join(self.game, "Koumajou Remilia_Data", "Plugins", "x86_64"), exist_ok=True)
        open(os.path.join(self.game, "Koumajou Remilia_Data", "Plugins", "x86_64", "steam_api64.dll"), "wb").close()
        WinePackages.pe(os.path.join(self.game, "Koumajou Remilia.exe"), ["UnityPlayer.dll"], x64=True)
        e = {"path": self.game, "name": "Koumajou", "engine": "unity", "runner": "builtin", "steamcmd": True,
             "appid": "1229880"}
        with mock.patch.object(APP.sys, "platform", "darwin"), \
                mock.patch.object(APP, "builtin_ready", lambda: ("/w/bin/wine", "/dxvk")), \
                mock.patch.object(APP, "find_launch", lambda en: {"kind": "win", "target": os.path.join(
                    self.game, "Koumajou Remilia.exe")}):
            self.assertEqual(APP.launch_game(e), (None, APP.NEED_STEAMWIN))
            e2 = dict(e, steamcmd=None)  # ليست من SteamCMD: كما كانت
            self.assertNotEqual(APP.launch_game(dict(e2, wine_alt=True)), (None, APP.NEED_STEAMWIN))

    def test_launch_command(self):
        with mock.patch.object(APP, "builtin_ready", lambda: ("/w/bin/wine", "/dxvk")):
            cmd, env = APP.steamwin_command(["-applaunch", "1229880"])
        self.assertEqual(cmd[:2], ["/ws/bin/wine", os.path.join(self.steam, "steam.exe")])  # Wine الخاص بستيم
        self.assertIn("-applaunch", cmd)
        self.assertEqual(env["WINEPREFIX"], self.pref)
        # 5.136.0 على الماك: DXVK في البيئة حمّلته نوافذ ستيم (steamwebhelper) فظهرت مربعاً أسود («Vulkan: 1.1.323» ×35).
        # DXVK للألعاب يذهب للسجل، ونوافذ ستيم مستثناة منه
        self.assertNotIn("dxgi", env.get("WINEDLLOVERRIDES", ""))
        self.assertNotIn("d3d11", env.get("WINEDLLOVERRIDES", ""))

    def test_steam_wine_is_sikarugir_with_libraries(self):
        """5.137.0: نافذة ستيم سوداء على Wine 11.18. جُرّب على جهاز المستخدم: محرك Sikarugir ‏10.0 + مكتبات قالبه
        (FreeType وGnuTLS) ← شاشة الدخول كاملة برمز QR؛ بلا المكتبات: نص مفقود ورمز QR لا يكتمل."""
        self.assertTrue(APP.STEAMWIN_ENGINE[0].endswith("/WS12WineSikarugir10.0_8.tar.xz"))
        self.assertTrue(APP.STEAMWIN_TEMPLATE[0].endswith("/Template-1.0.31.tar.xz"))
        with mock.patch.object(APP, "_steamwin_frameworks", lambda: "/c/wine-steam/Template-1.0.31.app/Contents/Frameworks"):
            env = APP.steamwin_env()
        fw = "/c/wine-steam/Template-1.0.31.app/Contents/Frameworks"
        self.assertEqual(env["DYLD_FALLBACK_LIBRARY_PATH"], fw + ":" + fw + "/GStreamer.framework/Libraries:/usr/lib")
        # فيديو الألعاب (Koumajou: شاشة بيضاء، «WindowsVideoMedia error 0xc00d36bb»)
        self.assertEqual(env["GST_PLUGIN_PATH"], fw + "/GStreamer.framework/Libraries/gstreamer-1.0")
        self.assertEqual(env["VK_DRIVER_FILES"],  # بلاه لا Vulkan في الألعاب (Koumajou: InitializeEngineGraphics failed)
                         "/c/wine-steam/Template-1.0.31.app/Contents/Resources/vulkan/icd.d/MoltenVK_icd.json")
        self.assertEqual(env["WINEPREFIX"], self.pref)

    def test_steam_wine_download_checked(self):
        def dl(url, path, progress=None):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(b"not the official file")
            return path
        with mock.patch.object(APP, "download", dl), mock.patch.object(APP, "_run", lambda *a, **k: (0, "")):
            with self.assertRaises(RuntimeError) as cm:
                APP.install_wine_steam()
        self.assertIn("لا يطابق", str(cm.exception))

    def test_registry_dxvk_for_games_not_steam(self):
        reg = APP.steamwin_reg_text()
        self.assertTrue(reg.startswith("REGEDIT4") or reg.startswith("Windows Registry Editor"), reg[:40])
        glob_ = reg.split("[HKEY_CURRENT_USER\\Software\\Wine\\DllOverrides]")[1].split("[")[0]
        for n in ("dxgi", "d3d11", "d3d10core", "winhttp", "dwmapi"):
            self.assertIn('"%s"="native,builtin"' % n, glob_)  # الألعاب: DXVK وإضافات التعريب
        for exe in ("steam.exe", "steamwebhelper.exe", "steamsysinfo.exe"):
            sec = reg.split("[HKEY_CURRENT_USER\\Software\\Wine\\AppDefaults\\%s\\DllOverrides]" % exe)[1].split("[")[0]
            self.assertIn('"d3d11"="builtin"', sec)  # نوافذ ستيم: Wine العادي
            self.assertIn('"dxgi"="builtin"', sec)


class FnaArabicKeyboard(unittest.TestCase):
    """Amazing Princess Sarah (FNA) على الماك: الكيبورد لا يستجيب والتخطيط عربي، لأن FNA تقرأ الحرف لا مكان الزر."""

    def _env(self, kind):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        exe = os.path.join(d, "Game.exe")
        open(exe, "wb").close()
        calls = []

        class P:
            def __init__(self, cmd, env=None, **k):
                calls.append((cmd, env))
        with mock.patch("subprocess.Popen", P), mock.patch.object(APP, "builtin_ready", lambda: ("/w/bin/wine", "/dxvk")):
            APP.run_windows_exe(exe, kind, "/tool", d)
        return calls[-1]

    def test_steam_windows(self):
        with mock.patch.object(APP, "steamwin_wine", lambda: "/ws/bin/wine"):
            env = APP.steamwin_command(["-applaunch", "315850"])[1]
        self.assertEqual(env.get("FNA_KEYBOARD_USE_SCANCODES"), "1")

    def test_builtin(self):
        self.assertEqual(self._env("builtin")[1].get("FNA_KEYBOARD_USE_SCANCODES"), "1")

    def test_gamehub_gets_it_as_argument(self):
        self.assertIn("FNA_KEYBOARD_USE_SCANCODES=1", self._env("gamehub")[0])  # open لا يمرر بيئتنا إلا بـ --env

    def test_user_value_kept(self):
        with mock.patch.dict(os.environ, {"FNA_KEYBOARD_USE_SCANCODES": "0"}):
            self.assertEqual(self._env("builtin")[1]["FNA_KEYBOARD_USE_SCANCODES"], "0")


class GameRedist(unittest.TestCase):
    """ملفات Microsoft المرفقة مع اللعبة (_CommonRedist في ألعاب ستيم) تُستعمل بدل التحميل."""

    def test_find(self):
        root = os.path.join(HOME, "redist-game")
        self.addCleanup(shutil.rmtree, root, True)
        dx = os.path.join(root, "_CommonRedist", "DirectX", "Jun2010")
        os.makedirs(dx)
        for n in ("DXSETUP.exe", "Jun2010_d3dx9_43_x86.cab", "Jun2010_XACT_x86.cab"):
            open(os.path.join(dx, n), "wb").close()
        vc = os.path.join(root, "_CommonRedist", "vcredist", "2022")
        os.makedirs(vc)
        for n in ("VC_redist.x86.exe", "VC_redist.x64.exe"):
            open(os.path.join(vc, n), "wb").close()
        old = os.path.join(root, "_CommonRedist", "vcredist", "2010")
        os.makedirs(old)
        open(os.path.join(old, "vcredist_x86.exe"), "wb").close()  # ‏2010: مكتبات أخرى، لا تُستعمل لـ 2015–2022
        r = APP.game_redist(root)
        self.assertEqual(r["dx"], dx)
        self.assertEqual(r["vc"], {"x86": os.path.join(vc, "VC_redist.x86.exe"),
                                   "x64": os.path.join(vc, "VC_redist.x64.exe")})
        self.assertEqual(APP.game_redist(os.path.join(HOME, "nothing-here")), {"dx": None, "vc": {}})


class WineAltBuild(unittest.TestCase):
    """Wine 11.18 (Staging) غير مستقر مع ألعاب 32 بت على الماك: بعد محاولتين فاشلتين تنتقل اللعبة لنسخة Wine ثانية
    (wine-devel الأحدث) تُنزَّل في مجلد البرنامج، ويُحفظ لكل لعبة ما نجح معها."""

    def test_pick_alt_for_flagged_game(self):
        alt = os.path.join(APP.CACHE_DIR, "wine-alt", "Wine Devel.app", "Contents", "Resources", "wine", "bin")
        os.makedirs(alt, exist_ok=True)
        self.addCleanup(shutil.rmtree, os.path.join(APP.CACHE_DIR, "wine-alt"), True)
        _write(os.path.join(alt, "wine"), "")
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        self.assertEqual(APP.find_wine_alt(), os.path.join(alt, "wine"))
        self.assertEqual(APP.builtin_wine_for({"path": g}, "/main/wine"), "/main/wine")
        self.assertEqual(APP.builtin_wine_for({"path": g, "wine_alt": True}, "/main/wine"), os.path.join(alt, "wine"))
        shutil.rmtree(os.path.join(APP.CACHE_DIR, "wine-alt"), True)
        self.assertIsNone(APP.find_wine_alt())
        self.assertIsNone(APP.builtin_wine_for({"path": g, "wine_alt": True}, "/main/wine"))  # تحتاج تنزيلاً
        self.assertIn("wine-devel-", APP.WINE_ALT_URL)


class LetterAndTagLeftovers(unittest.TestCase):
    """لقطة Stuck at Home (5.128.1): «أنت حقًا صأ سعيد برؤيتي». المترجم ترك «are» بين وسمَي <i> بالإنجليزي (82 من 1825
    سطراً فيها وسوم)، ثم ترجم XUnity كل حرف منها وحده (a=أ، r=ص)، لأن اللعبة ترسم الحوار حرفاً حرفاً."""

    def _t(self, fake):
        t = APP.Translator("google")
        calls = []

        def run(texts, progress=None, stop=None):
            calls.extend(texts)
            return {x: fake(x) for x in texts}, []
        t._translate = run
        return t, calls

    def test_single_letters_not_live_translated(self):
        for c in ("a", "r", " e ", "?"):
            self.assertTrue(APP.is_data_text(c), c)  # الترجمة أثناء اللعب تتركها كما هي
        self.assertFalse(APP.is_data_text("剣"))  # حرف ياباني واحد كلمة كاملة
        self.assertFalse(APP.is_data_text("Hi"))

    def test_english_left_inside_emphasis_retried(self):
        src = "You really <i>are</i> happy to see me."
        t, calls = self._t(lambda x: "أنت حقًا <i>are</i> سعيد برؤيتي." if "<i>" in x else "أنت حقًا سعيد جداً برؤيتي.")
        out, _ = t.translate([src])
        self.assertEqual(out[src], "أنت حقًا سعيد جداً برؤيتي.")
        self.assertIn("You really are happy to see me.", calls)

    def test_detector(self):
        self.assertTrue(APP.tag_word_left("You <b>did</b> it", "أنت <b>did</b> ذلك"))
        self.assertFalse(APP.tag_word_left("You <b>did</b> it", "أنت <b>فعلت</b> ذلك"))
        self.assertFalse(APP.tag_word_left("By <b>PleasureGod</b>", "من <b>PleasureGod</b>"))  # اسم: لا يُعاد كل مرة
        self.assertFalse(APP.tag_word_left("No tags", "بلا وسوم"))


class BuiltinRunner(unittest.TestCase):
    """المشغّل المدمج على الماك: Wine + DXVK-macOS لألعاب DirectX 10/11، بيئة لكل لعبة، ولا كتابة في مجلدها."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bi-")
        self.game = os.path.join(self.tmp, "My Game")
        os.makedirs(self.game)
        self.exe = os.path.join(self.game, "Game.exe")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _put(self, name, data):
        with open(os.path.join(self.game, name), "wb") as f:
            f.write(b"MZ" + b"\0" * 64 + data)

    def test_dx_api(self):
        self._put("Game.exe", b"KERNEL32.dll\0d3d9.dll\0")
        self.assertEqual(APP.game_dx_api(self.game, self.exe), "9")
        self._put("UnityPlayer.dll", b"D3D11.dll\0d3d12.dll\0")  # Unity: المحرك في dll بجانب exe
        self.assertEqual(APP.game_dx_api(self.game, self.exe), "11")
        os.remove(os.path.join(self.game, "UnityPlayer.dll"))
        self._put("Game.exe", b"d3d12.dll\0dxgi.dll\0")
        self.assertEqual(APP.game_dx_api(self.game, self.exe), "12")

    def test_dx_api_of_an_unreal_game_behind_its_launcher(self):
        """DRAGON QUEST III: ملف الجذر مشغّل بلا DirectX («DirectX: غير معروف»)، والمحرك في Game/Binaries/Win64."""
        self._put("Game.exe", b"KERNEL32.dll\0")
        d = os.path.join(self.game, "Game", "Binaries", "Win64")
        os.makedirs(d)
        with open(os.path.join(d, "Game.exe"), "wb") as f:
            f.write(b"MZ" + b"\0" * 64 + b"d3d11.dll\0d3d12.dll\0")
        self.assertEqual(APP.game_dx_api(self.game, self.exe), "11")

    def test_command_and_env(self):
        self._put("Game.exe", b"d3d11.dll\0")
        wine = os.path.join(self.tmp, "Wine Staging.app", "Contents", "Resources", "wine", "bin", "wine")
        dx = os.path.join(self.tmp, "dxvk")
        calls = []

        class P:
            def __init__(self, cmd, cwd=None, env=None, **k):
                calls.append((cmd, cwd, env))
        old = (APP.builtin_ready,)
        import subprocess as sp
        real = sp.Popen
        APP.builtin_ready = lambda: (wine, dx)
        sp.Popen = P
        try:
            APP.run_windows_exe(self.exe, "builtin", wine, self.game)
        finally:
            APP.builtin_ready = old[0]
            sp.Popen = real
        cmd, cwd, env = calls[0]
        script = cmd[-1]
        pre = env["WINEPREFIX"]
        self.assertFalse(os.path.abspath(pre).startswith(os.path.abspath(self.game)), pre)  # لا كتابة في مجلد اللعبة
        self.assertIn("dxgi,d3d11,d3d10core=n,b", env["WINEDLLOVERRIDES"])
        self.assertEqual(env["MVK_CONFIG_LOG_LEVEL"], "1")  # تقرير NTR Isekai: تحذيرات MoltenVK أغرقت السجل
        self.assertNotIn("+loaddll", env["WINEDEBUG"])  # لعبة بلا إضافة: لا تتبّع للمكتبات
        # لعبة فيها BepInEx (winhttp.dll): Wine يسجّل كل مكتبة يحمّلها، ليظهر في التقرير هل حُمّلت الإضافة
        open(os.path.join(self.game, "winhttp.dll"), "wb").write(b"MZ")
        sp.Popen = P
        APP.builtin_ready = lambda: (wine, dx)
        try:
            APP.run_windows_exe(self.exe, "builtin", wine, self.game)
        finally:
            APP.builtin_ready = old[0]
            sp.Popen = real
        env2 = calls[-1][2]
        self.assertIn("winhttp=n,b", env2["WINEDLLOVERRIDES"])
        self.assertIn("+loaddll", env2["WINEDEBUG"])
        self.assertIn("system32", script)
        self.assertIn("syswow64", script)
        self.assertTrue(script.rstrip().endswith("'%s'" % self.exe), script)
        self.assertNotIn("cp -f %s" % self.game, script)
        # DirectX 9: بلا DXVK
        s9 = APP.builtin_command(wine, dx, self.exe, pre, "9")[-1]
        self.assertNotIn("cp -f", s9)
        # اسم فيه علامة اقتباس لا يكسر الأمر
        s = APP.builtin_command(wine, dx, "/g/it's/G.exe", pre, "11")[-1]
        self.assertIn("'/g/it'\\''s/G.exe'", s)

    def test_install_dxvk_checks_hash(self):
        import tarfile
        src = os.path.join(self.tmp, "src", APP.DXVK_NAME)
        for a in ("x64", "x32"):
            os.makedirs(os.path.join(src, a))
            for n in APP.DXVK_DLLS:
                _write(os.path.join(src, a, n + ".dll"), "MZ")
        arc = os.path.join(self.tmp, "d.tar.gz")
        with tarfile.open(arc, "w:gz") as t:
            t.add(src, APP.DXVK_NAME)

        def fake_dl(url, dest, progress=None, **k):
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy(arc, dest)
            return dest
        old = (APP.download, APP.DXVK_SHA256)
        APP.download = fake_dl
        try:
            with self.assertRaises(RuntimeError):  # بصمة مختلفة: يُرفض
                APP.install_dxvk(step=lambda m: None)
            import hashlib
            APP.DXVK_SHA256 = hashlib.sha256(open(arc, "rb").read()).hexdigest()
            APP.install_dxvk(step=lambda m: None)
        finally:
            APP.download, APP.DXVK_SHA256 = old
        self.assertTrue(os.path.isfile(os.path.join(APP.dxvk_dir(), "x32", "d3d11.dll")))


class KinshipActors(unittest.TestCase):
    """تقرير House Chores: \\n[7] اسم ممثل قيمته «Sis»؛ Google ترجم «your older \\n[7]» إلى «ابنك \\n[7]»
    وظهرت Sis بالإنجليزي من ملف الحفظ. الحل: كلمات القرابة تُكتب في الجملة قبل الترجمة ولا تُجمَّد رموزاً."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kin-")
        self.root = H.copy_fixture("rpgmv_mini", self.tmp)
        d = os.path.join(self.root, "www", "data")
        a = json.loads(_read(os.path.join(d, "Actors.json")))
        for i, n in ((2, "Sis"), (3, "Mommy"), (4, "Bro"), (5, "Big Sis")):
            a.append(dict(a[1], id=i, name=n))
        _write(os.path.join(d, "Actors.json"), json.dumps(a))
        m = json.loads(_read(os.path.join(d, "Map001.json")))
        lst = m["events"][1]["pages"][0]["list"]
        lst[0:0] = [{"code": 320, "indent": 0, "parameters": [4, "Roommate Guy"]},
                    {"code": 303, "indent": 0, "parameters": [5, 8]},
                    {"code": 401, "indent": 0, "parameters": ["\\n<\\N[3]>Did you miss having your older \\n[2] around?"]}]
        _write(os.path.join(d, "Map001.json"), json.dumps(m))
        self.line = "\\n<\\N[3]>Did you miss having your older \\n[2] around?"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_actor_words(self):
        # House Chores: اللاعب يستطيع كتابة الاسم، و«النسخة الآمنة» تبدّله (Bro ← Roommate Guy):
        # نكتب كلمة القرابة الافتراضية، فهي ما يراه أغلب اللاعبين
        self.assertEqual(APP.actor_words(self.root), {2: "Sis", 3: "Mommy", 4: "Bro", 5: "Big Sis"})
        self.assertEqual(APP.kin_ar("Sister"), "الأخت")
        self.assertTrue(APP.is_kin("Big Sis") and APP.is_kin("Step-Mom") and not APP.is_kin("Emily"))

    def test_expand_keeps_namebox(self):
        f = APP.expand_actor_codes
        self.assertEqual(f(self.line, {2: "Sis", 3: "Mommy"}),
                         "\\n<\\N[3]>Did you miss having your older Sis around?")

    def test_translator_soft_glossary(self):
        sent = []
        g = APP.Translator._google
        try:
            APP.Translator._google = lambda self, s: (sent.append(s), g(self, s))[1]
            t = APP.Translator("google", glossary=[("Sis", "أختي", True, True), ("Harold", "هارولد", True)],
                               expand={2: "Sis"})
            out, _ = t.translate(["Sis", "Aunt", "Hello Sis and Harold", self.line])
        finally:
            APP.Translator._google = g
        self.assertEqual(out["Sis"], "أختي")  # الكلمة وحدها: من أسماء اللعبة
        self.assertEqual(out["Aunt"], "العمة")  # Sister وAunt بقيتا بالإنجليزي في Actors.json
        self.assertFalse(any(x.strip() == "Aunt" for x in sent))
        self.assertTrue(any("Hello Sis and ⟦G0⟧" in x for x in sent), sent)  # داخل الجملة: تُترجم بالمعنى
        self.assertTrue(any("older Sis around" in x for x in sent), sent)
        self.assertIn("\\n<\\N[3]>", out[self.line])

    def test_arabize_and_resync_old_translation(self):
        cfg = dict(APP.load_cfg(), provider="google")
        res = APP.arabize_game(self.root, cfg, APP.Callbacks(log=lambda m: None, status=lambda m: None))
        self.assertTrue(res.get("ok"), res)
        self.assertNotIn("\\n[2]", res["proj"].memory[self.line])
        self.assertEqual(APP.lib_get(self.root).get("actor_words"), {"2": "Sis", "3": "Mommy", "4": "Bro", "5": "Big Sis"})
        # لعبة عُرّبت بإصدار قديم: الترجمة فيها الرمز، ولا actor_words في المكتبة ← تُعاد ترجمتها
        APP.lib_set(self.root, actor_words=None)
        info, proj = APP.load_project(self.root)
        proj.memory[self.line] = "\\n<\\N[3]>هل اشتقت لوجود ابنك \\n[2] الأكبر سنًا؟"
        n = APP.actor_words_sync(info, proj)
        self.assertGreaterEqual(n, 1)
        self.assertNotIn(self.line, proj.memory)
        self.assertEqual(APP.actor_words_sync(info, proj), 0)  # مرة واحدة فقط

    def test_live_plugin_names(self):
        APP.names_save(self.root, [["Sis", "أختي"], ["Harold", "هارولد"]])
        base = os.path.join(self.root, "www")
        os.makedirs(os.path.join(base, "js"), exist_ok=True)
        _write(os.path.join(base, "js", "plugins.js"), "var $plugins =\n[\n];\n")
        self.assertTrue(APP.install_rpgm_live(base, self.root, "reshape_reverse_lro", 0, log=lambda m: None))
        js = _read(os.path.join(base, "js", "plugins", "Arabizer_Live.js"))
        self.assertIn("Game_Actor.prototype.name", js)
        m = re.search(r"NAMES = (\{.*?\});", js)
        self.assertTrue(m, js[:400])
        names = json.loads(m.group(1))
        self.assertIn("Sis", names)
        self.assertIn("Mommy", names)  # من كلمات الممثلين حتى لو لم تكن في أسماء اللعبة
        self.assertTrue(H.has_arabic(names["Sis"]))


class ReportSecrets(unittest.TestCase):
    """تقرير House Chores حمل مفاتيح الخدمات (DeepSeek وغيرها) كاملة في settings.json."""

    def test_keys_scrubbed(self):
        c = {"keys": {"deepseek": "sk-abc", "openai": ""}, "api_key": "x", "gh_report_token": "t",
             "screen_hotkey": "F9", "models": {"deepseek": "deepseek-flash"}}
        out = APP._scrub_cfg(c)
        self.assertEqual(out["keys"], {"deepseek": "***", "openai": ""})
        self.assertEqual(out["api_key"], "***")
        self.assertEqual(out["screen_hotkey"], "F9")
        self.assertEqual(out["models"]["deepseek"], "deepseek-flash")
        self.assertNotIn("sk-abc", json.dumps(out))


class MachineTranslated(unittest.TestCase):
    """اقتراح «حسّن الترجمة» يظهر للألعاب المعرّبة بخدمة آلية فقط، ويختفي بعد التحسين."""

    def test_rules(self):
        f, c = APP.machine_translated, {"provider": "google"}
        self.assertTrue(f({"done": 10}, c))
        self.assertTrue(f({"done": 10, "tr_provider": "ms_free"}, {"provider": "deepseek"}))
        self.assertFalse(f({"done": 10, "tr_provider": "deepseek"}, c))
        self.assertFalse(f({"done": 10, "refined_with": "deepseek"}, c))
        self.assertFalse(f({"done": 0}, c))
        self.assertFalse(f({"done": 10, "restored": True}, c))


class DigimonAutoLang(unittest.TestCase):
    """Digimon Survive على الستيم دك: قصة اللعبة في ‎.../script/text/en لم تُستخرج لأن لغة المصدر «تلقائي»
    استبعدت مجلد en مع باقي اللغات، والحزم المضغوطة عُدّت «معرّبة» فقُرئ الملف المعرّب بدل نسخته الأصلية."""

    @staticmethod
    def _bundle(payload):
        import struct
        info = b"\0" * 16 + struct.pack(">i", 1) + struct.pack(">IIH", len(payload), len(payload), 0)
        info += struct.pack(">i", 1) + struct.pack(">qqI", 0, len(payload), 4) + b"CAB-test\0"
        head = b"UnityFS\0" + struct.pack(">I", 6) + b"5.x.x\0" + b"2019.4.29f1\0"
        head += struct.pack(">qIII", 0, len(info), len(info), 0)
        return head + info + payload

    def test_auto_source_keeps_english_files(self):
        rel = "Game_Data/StreamingAssets/gamesystem/game/script/text/en"
        for lang in ("auto", "", None, "en"):
            self.assertFalse(APP._uf_other_lang_path(rel, lang), lang)
        self.assertTrue(APP._uf_other_lang_path(rel.replace("/en", "/de"), "auto"))
        self.assertFalse(APP._uf_other_lang_name("text_EP01_S0240", "auto"))

    def test_compressed_bytes_are_not_arabic(self):
        import random
        rnd = random.Random(7)
        noise = bytes(rnd.randrange(256) for _ in range(200000))
        self.assertTrue(APP._AR_FILE_RE.search(noise))  # البايتات العشوائية تشبه العربي (سبب الخطأ)
        p = os.path.join(HOME, "bundle_noise")
        with open(p, "wb") as f:
            f.write(self._bundle(noise))
        self.assertFalse(APP._has_arabic_file(p))
        q = os.path.join(HOME, "bundle_ar")
        with open(q, "wb") as f:
            f.write(self._bundle(noise[:5000] + "مرحبا بك في اللعبة".encode() + noise[:5000]))
        self.assertTrue(APP._has_arabic_file(q))


class UnityScanCache(unittest.TestCase):
    """Digimon Survive: «تحديث التعريب» كان يفك 6 آلاف حزمة (6.7 GB) في كل مرة. الملفات التي لم تتغير تُؤخذ
    من ذاكرة الفحص، والتطبيق لا يفتح كل الحزم من جديد لمعرفة السكربتات."""

    def test_unchanged_files_not_reopened(self):
        g = os.path.join(HOME, "ScanCacheGame")
        d = os.path.join(g, "Game_Data")
        os.makedirs(d, exist_ok=True)
        for n in ("a.bundle", "b.bundle"):
            with open(os.path.join(d, n), "wb") as f:
                f.write(b"UnityFS\0" + n.encode())

        class SF:
            name = "cab"
            externals = []

            def __init__(self, tag):
                self.tag = tag
                self.objects = [(1, 0, 10, APP.UF_CLASS_TEXTASSET)]

            def obj_data(self, o):
                return self.tag

        opened = []

        def fake_open(src, kind, log=None):
            opened.append(os.path.basename(src))
            with open(src, "rb") as f:
                return [("n", SF(f.read()))], None

        saved = {k: getattr(APP, k) for k in ("_uf_open", "_uf_object_texts", "_uf_data_dir", "_uf_candidates",
                                               "_ensure_module")}
        try:
            APP._uf_open = fake_open
            APP._uf_object_texts = lambda sf, o, data, scripts, lang: [(0, "x", "Text of " + data.decode("latin-1"))]
            APP._uf_data_dir = lambda root: ({}, d)
            APP._uf_candidates = lambda dd: [(os.path.join(dd, n), "bundle") for n in ("a.bundle", "b.bundle")]
            APP._ensure_module = lambda *a, **k: True
            first = APP.unity_assets_extract(g, log=lambda *_: None)
            self.assertEqual(sorted(opened), ["a.bundle", "b.bundle"])
            opened.clear()
            logs = []
            again = APP.unity_assets_extract(g, log=logs.append)
            self.assertEqual(again, first)
            self.assertEqual(opened, [])
            self.assertTrue(any("لم يتغير" in x for x in logs), logs)
            time.sleep(0.01)
            with open(os.path.join(d, "b.bundle"), "wb") as f:
                f.write(b"UnityFS\0b2")
            third = APP.unity_assets_extract(g, log=lambda *_: None)
            self.assertEqual(opened, ["b.bundle"])  # فقط الملف الذي تغيّر
            self.assertIn("Text of UnityFS\0b2", third)
            self.assertNotIn("Text of UnityFS\0b.bundle", third)
        finally:
            for k, v in saved.items():
                setattr(APP, k, v)


class UnityMemoryKept(unittest.TestCase):
    """Chained Echoes (تقرير 5.113.1): عُرّبت كاملة، وبعد اللعب اختفت 29 ألف ترجمة وطُلب تعريبها من جديد."""

    def setUp(self):
        self.p = os.path.join(APP.CACHE_DIR, "live_memory.json")
        self.old = _read(self.p) if os.path.isfile(self.p) else None

    def tearDown(self):
        if self.old is None:
            if os.path.isfile(self.p):
                os.remove(self.p)
        else:
            _write(self.p, self.old)

    def test_playing_does_not_erase(self):
        APP.live_memory_add({"Old line": "سطر قديم"})
        srv = APP.LiveServer(lambda: None)  # البرنامج مفتوح قبل التعريب
        APP.live_memory_add({"Whole game line": "سطر من اللعبة"})  # ثم عُرّبت اللعبة
        srv.memory["New in play"] = srv.new["New in play"] = "جملة أثناء اللعب"
        srv.save()
        self.assertEqual(APP._live_memory(), {"Old line": "سطر قديم", "Whole game line": "سطر من اللعبة",
                                              "New in play": "جملة أثناء اللعب"})
        srv.reload()
        self.assertEqual(srv.memory["Whole game line"], "سطر من اللعبة")  # وتصل للعبة بلا إعادة تشغيل البرنامج

    def test_broken_file_is_kept(self):
        _write(self.p, '{"a": "ب", ')
        APP.live_memory_add({"b": "ج"})
        self.assertEqual(APP._live_memory(), {"b": "ج"})
        self.assertTrue(os.path.isfile(self.p + ".bad"))
        os.remove(self.p + ".bad")

    def test_recover_from_prefill(self):
        g = os.path.join(HOME, "LostMemGame")
        mem = {"Hello there, Kaito.": "مرحباً يا كايتو، لا بأس عليك!", "You got 25 gold (rare).": "حصلت على 25 ذهبة (نادرة).",
               "A long line that wraps in the box of the game": "جملة طويلة تنقسم على أكثر من سطر داخل صندوق اللعبة الصغير جداً",
               "one\ntwo": "الأول\nالثاني"}
        APP.unity_prefill_write(g, list(mem), mem, 24, log=lambda *_: None)
        keys, got = APP.unity_load({"root": g})
        self.assertEqual(set(keys), set(mem))
        self.assertEqual(got, mem)
        self.assertEqual(APP.unity_prefill_recover(g, APP._live_memory()), {})  # حُفظت: لا تُسترجع كل مرة
        self.assertIsNone(APP.unarabize("نص عادي لم يُكتب بصيغة اللعبة"))

    def test_own_files_are_not_an_update(self):
        g = os.path.join(HOME, "FpGame")
        b = os.path.join(g, APP.BACKUP_DIR)
        for rel in ("BepInEx/config/x.cfg", "run.sh", "game.bin"):
            os.makedirs(os.path.dirname(os.path.join(g, rel)), exist_ok=True)
            _write(os.path.join(g, rel), "1")
        os.makedirs(b, exist_ok=True)
        _write(os.path.join(b, "installed.json"), json.dumps([os.path.join("BepInEx", "config", "x.cfg"), "run.sh"]))
        APP.update_fp_save(g)
        self.assertIsNone(APP.game_update_check(g))
        _write(os.path.join(g, "BepInEx", "config", "x.cfg"), "written by the game")
        self.assertIsNone(APP.game_update_check(g))
        _write(os.path.join(g, "game.bin"), "real update")
        self.assertTrue(APP.game_update_check(g)["sig"])

    def test_our_rewritten_files_are_not_an_update(self):
        """جهاز المستخدم (5.166.0، Seeds of Chaos): كل إصدار جديد يحدّث zz_arabizer.rpy وarabizer_ar.json داخل اللعبة، فظنّها
        البرنامج «تحدّثت»: رسالة وإعادة بناء المكتبة كل 20 دقيقة."""
        g = os.path.join(HOME, "FpRenpyGame")
        self.addCleanup(shutil.rmtree, g, True)
        ours = [os.path.join("game", n) for n in ("zz_arabizer.rpy", "arabizer_ar.json", "arabizer_font.ttf")]
        for rel in ours + [os.path.join("game", "scripts.rpa")]:
            os.makedirs(os.path.dirname(os.path.join(g, rel)), exist_ok=True)
            _write(os.path.join(g, rel), "1")
        b = os.path.join(g, APP.BACKUP_DIR)
        os.makedirs(b, exist_ok=True)
        _write(os.path.join(b, "installed.json"), json.dumps(ours))
        APP.update_fp_save(g)
        fp = json.load(open(os.path.join(b, APP.FP_NAME), encoding="utf-8"))
        self.assertEqual(fp["files"], {})
        fp["files"] = {rel: [1, 1] for rel in ours}  # بصمة كتبها إصدار سابق
        _write(os.path.join(b, APP.FP_NAME), json.dumps(fp))
        self.assertIsNone(APP.game_update_check(g))
        _write(os.path.join(g, "game", "scripts.rpa"), "real update")
        os.utime(os.path.join(g, "game", "scripts.rpa"), (1000, 1000))
        r = APP.game_update_check(g)
        self.assertEqual((r["sig"], r["newest"]), (True, 1000))

    def test_live_mod_files_are_not_an_update(self):
        """جهاز المستخدم (5.156.0، DRAGON QUEST III): «اللعبة تحدّثت… أعيد تعريبها؟» عند كل «العب». إضافتنا في Unreal
        تكتب tables.tsv وar.tsv واللعبة تعمل، وكانا من أكبر عشرة ملفات فدخلا بصمة اللعبة."""
        g = os.path.join(HOME, "FpLiveGame")
        self.addCleanup(shutil.rmtree, g, True)
        mod = os.path.join("Game", "Binaries", "Win64", "Mods", APP.UE_LIVE_MOD)
        for rel, text in ((os.path.join(mod, "tables.tsv"), "x" * 5000), (os.path.join(mod, "ar.tsv"), "y" * 900),
                          (os.path.join(mod, "Scripts", "main.lua"), "z" * 300),
                          (os.path.join("Game", "Content", "Paks", "game.pak"), "p" * 200)):
            os.makedirs(os.path.dirname(os.path.join(g, rel)), exist_ok=True)
            _write(os.path.join(g, rel), text)
        b = os.path.join(g, APP.BACKUP_DIR)
        os.makedirs(b, exist_ok=True)
        _write(os.path.join(b, "installed.json"), json.dumps([os.path.join(mod, "Scripts", "main.lua")]))
        APP.update_fp_save(g)
        fp = json.load(open(os.path.join(b, APP.FP_NAME), encoding="utf-8"))
        self.assertFalse([r for r in list(fp["sig"]) + list(fp["files"]) if APP.UE_LIVE_MOD in r], fp)
        _write(os.path.join(g, mod, "ar.tsv"), "y" * 2000)
        self.assertIsNone(APP.game_update_check(g))
        # بصمة كتبها إصدار سابق وفيها ملفات الإضافة: لا تُحسب تحديثاً (بلا إعادة تعريب)
        fp["sig"][os.path.join(mod, "ar.tsv")] = [900, 1]
        fp["files"][os.path.join(mod, "Scripts", "main.lua")] = [1, 1]
        _write(os.path.join(b, APP.FP_NAME), json.dumps(fp))
        self.assertIsNone(APP.game_update_check(g))
        _write(os.path.join(g, "Game", "Content", "Paks", "game.pak"), "real update of the game")
        self.assertTrue(APP.game_update_check(g)["sig"])


class GameSourceLanguage(unittest.TestCase):
    """لعبة بعدة لغات: الإنجليزية فقط. ولعبة يابانية فقط: نصوصها كلها (كانت لا تُقرأ أبداً في Unity)."""
    EN = ["You have to find the key number %d in the old house." % i for i in range(200)]
    DE = ["Du hast den Schlüssel %d nicht in der Stadt gefunden." % i for i in range(200)]
    JA = ["勇者よ、%d番目の鍵を探しに行くのだ。" % i for i in range(200)]
    ZH = ["勇士，你必须找到第%d把钥匙。" % i for i in range(200)]

    def _extract(self, by_file, lang="auto"):
        g = tempfile.mkdtemp(prefix="srclang-")
        d = os.path.join(g, "Game_Data")
        for n in by_file:
            os.makedirs(os.path.dirname(os.path.join(d, n)), exist_ok=True)
            _write(os.path.join(d, n), "x")

        class SF:
            name, externals = "cab", []
            objects = [(1, 0, 10, APP.UF_CLASS_TEXTASSET)]

            def obj_data(self, o):
                return b"x"
        cur = []
        saved = {k: getattr(APP, k) for k in ("_uf_open", "_uf_object_texts", "_uf_data_dir", "_uf_candidates",
                                              "_ensure_module", "_uf_mono_scripts")}
        try:
            APP._ensure_module = lambda *a: None
            APP._uf_mono_scripts = lambda *a: None
            APP._uf_data_dir = lambda root: ({}, d)
            APP._uf_candidates = lambda dd: [(os.path.join(d, n), "bundle") for n in by_file]

            def op(src, kind, log=None):
                cur[:] = [os.path.relpath(src, d).replace(os.sep, "/"), SF()]
                sf = SF()
                sf.name = cur[0]
                return [("n", sf)], None
            APP._uf_open = op
            APP._uf_object_texts = lambda sf, o, data, scripts, sl: [(0, 0, s) for s in by_file[sf.name]
                                                                     if APP._uf_wanted(s, True, sl)]
            return APP.unity_assets_extract(g, log=lambda *_: None, src_lang=lang, write_index=False)
        finally:
            for k, v in saved.items():
                setattr(APP, k, v)
            shutil.rmtree(g, ignore_errors=True)

    def test_english_version_only(self):
        self.assertEqual(self._extract({"a.bundle": self.EN + self.DE + ["Rezept"]}), self.EN + ["Rezept"])
        few = self.EN + self.DE[:20]  # جمل ألمانية قليلة: قد تكون من القصة نفسها
        self.assertEqual(self._extract({"a.bundle": few}), few)
        self.assertEqual(self._extract({"a.bundle": self.DE}), self.DE)  # ألمانية فقط

    def test_japanese_only(self):
        ui = ["Start Game", "Save Data"]
        self.assertEqual(self._extract({"a.bundle": self.JA + ui}), self.JA + ui)
        self.assertEqual(self._extract({"text/ja/a.bundle": self.JA, "ui.bundle": ui}), self.JA + ui)
        self.assertEqual(self._extract({"a.bundle": self.JA}, "ja"), self.JA)

    def test_english_with_asian_versions(self):
        self.assertEqual(self._extract({"a.bundle": self.EN + self.JA + self.ZH}), self.EN)
        self.assertEqual(self._extract({"a.bundle": self.EN, "text/ja/b.bundle": self.JA}), self.EN)

    def test_live_plugin_translates_any_language(self):
        # Digimon Survive (تقريران، «لم تحل»): منذ 5.116.0 يخمّن البرنامج لغة اللعبة لـ XUnity. خمّن اليابانية، وXUnity
        # لا يرسل للترجمة إلا نصاً فيه حروف FromLanguage (LanguageHelper.LanguageSymbolChecks)، فكل الإنجليزي بقي
        # بلا ترجمة. قبل 5.116.0 كانت "en" دائماً فتُهمل اليابانية. الأصل: لا تخمين. "auto" في XUnity = كل نص
        # يُرسل، وخادمنا المحلي هو من يعرف اللغة ويترجم.
        for gone in ("cjk_main_lang", "unity_english_files", "xunity_fix_source", "xunity_set_source"):
            self.assertFalse(hasattr(APP, gone), gone + ": تخمين اللغة يجب أن يزول لا أن يُرقَّع")
        g = tempfile.mkdtemp(prefix="xu-")
        p = os.path.join(g, "BepInEx", "config", "AutoTranslatorConfig.ini")
        os.makedirs(os.path.dirname(p))
        for old in ("ja", "en", "zh"):  # تعريب سابق بأي تخمين: يُصحَّح قبل التشغيل بلا إعادة تعريب
            _write(p, "[General]\nLanguage=ar\nFromLanguage=%s\n" % old)
            self.assertTrue(APP.xunity_source_auto(g))
            self.assertIn("\nLanguage=ar\nFromLanguage=auto\n", _read(p))
        self.assertFalse(APP.xunity_source_auto(g))
        self.assertFalse(APP.xunity_source_auto(os.path.join(g, "none")))
        shutil.rmtree(g, ignore_errors=True)
        # "auto" يرسل كل شيء: ما ليس كلاماً (أرقام، رموز، عربي، بيانات) يرجع كما هو بلا طلب ترجمة
        for t in ("", "  ", "12/30", "100%", "★★★", "مرحبا", "Autosave-133616", "x"):
            self.assertTrue(APP.live_skip_text(t), t)
        for t in ("New Game", "Load", "はじめから", "設定", "게임 시작"):
            self.assertFalse(APP.live_skip_text(t), t)


class OriginalModeNestedFolders(unittest.TestCase):
    """صورة المستخدم (5.148.0): Niplheim's Hunter (WOLF) «Failed to read database file SysDataBase.dat» بعد «بلغتها
    الأصلية» ثم «بالعربية». على جهازه: Data/BasicData فيه 4 ملفات فقط، والباقي في ‎.arabizer_arabic_left_…/added‎."""

    def _game(self):
        g = tempfile.mkdtemp(prefix="origwolf-")
        b = os.path.join(g, APP.BACKUP_DIR)
        for rel, txt in (("Data/BasicData/DataBase.dat", "AR"), ("Data/BasicData/SysDatabase.dat", "SYS"),
                         ("Data/BasicData/icon000.png", "ICON"), ("Data/ArabizerSans.ttf", "FONT")):
            os.makedirs(os.path.dirname(os.path.join(g, rel)), exist_ok=True)
            _write(os.path.join(g, rel), txt)
        for rel, txt in (("Data/BasicData.wolf", "WOLF"), ("Data/BasicData/DataBase.dat", "ORIG")):
            os.makedirs(os.path.dirname(os.path.join(b, rel)), exist_ok=True)
            _write(os.path.join(b, rel), txt)
        _write(os.path.join(b, "installed.json"), json.dumps(["Data/ArabizerSans.ttf", "Data/BasicData"]))
        return g, b

    def _tree(self, g):
        return {os.path.relpath(os.path.join(r, f), g).replace(os.sep, "/"): _read(os.path.join(r, f))
                for r, _d, fs in os.walk(g) for f in fs if f != "installed.json"}

    ARABIC = {"Data/BasicData/DataBase.dat": "AR", "Data/BasicData/SysDatabase.dat": "SYS", "Data/BasicData/icon000.png": "ICON",
              "Data/ArabizerSans.ttf": "FONT", "_arabizer_backup/Data/BasicData.wolf": "WOLF",
              "_arabizer_backup/Data/BasicData/DataBase.dat": "ORIG"}

    def test_round_trip_keeps_every_file(self):
        g, b = self._game()
        self.assertEqual(self._tree(g), self.ARABIC)
        APP._orig_off_one(g)
        t = self._tree(g)
        self.assertEqual(t.get("Data/BasicData.wolf"), "WOLF")  # الأصل: الأرشيف وحده، بلا المجلد المفكوك
        self.assertFalse(os.path.exists(os.path.join(g, "Data", "BasicData")))
        APP._orig_on_one(g)
        self.assertEqual(self._tree(g), self.ARABIC)  # رجع كما كان تماماً، ولا مجلد «_left_»
        self.assertEqual([n for n in os.listdir(g) if n.startswith(APP.ORIG_STASH)], [])
        shutil.rmtree(g, ignore_errors=True)

    def test_recovers_games_broken_by_old_versions(self):
        g, b = self._game()
        left = os.path.join(g, APP.ORIG_STASH + "_left_1798265894")  # الحالة كما على جهاز المستخدم
        os.makedirs(os.path.join(left, "added", "Data"))
        os.makedirs(os.path.join(left, "files", "Data", "BasicData"))
        os.replace(os.path.join(g, "Data", "BasicData"), os.path.join(left, "added", "Data", "BasicData"))
        os.replace(os.path.join(b, "Data", "BasicData", "DataBase.dat"), os.path.join(left, "added", "Data", "BasicData", "x.tmp"))
        _write(os.path.join(left, "added", "Data", "BasicData", "DataBase.dat"), "ORIG")
        os.remove(os.path.join(left, "added", "Data", "BasicData", "x.tmp"))
        os.makedirs(os.path.join(g, "Data", "BasicData"))
        _write(os.path.join(g, "Data", "BasicData", "DataBase.dat"), "AR")
        self.assertTrue(APP.orig_left_recover(g))
        self.assertEqual(self._tree(g), self.ARABIC)
        self.assertEqual([n for n in os.listdir(g) if n.startswith(APP.ORIG_STASH)], [])
        self.assertFalse(APP.orig_left_recover(g))
        shutil.rmtree(g, ignore_errors=True)


class MacWindowShot(unittest.TestCase):
    def test_temp_file_is_not_hidden(self):
        # تقرير Project Ville (5.148.0): «تعذّر تصوير اللعبة: screencapture: cannot write file … shots/.tmp.png»
        for t in (APP.mac_shot_tmp(), APP.mac_shot_tmp("gameshot")):
            b = os.path.basename(t)
            self.assertTrue(b.endswith(".png") and not b.startswith(".") and os.path.isdir(os.path.dirname(t)), t)
        self.assertNotEqual(APP.mac_shot_tmp(), APP.mac_shot_tmp("gameshot"))


class OpenFiles(unittest.TestCase):
    """سجل جلسة المستخدم (5.148.0): OSError 24 «Too many open files» عند فتح صفحة لعبة؛ حد ماك 256 ملفاً."""

    @unittest.skipIf(os.name == "nt", "لا حد من هذا النوع على Windows")
    def test_limit_raised_and_inventory(self):
        import resource
        soft0, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (256, hard))  # كما على ماك
            got = APP.fd_limit_raise()
            self.assertEqual(got, resource.getrlimit(resource.RLIMIT_NOFILE)[0])
            self.assertGreaterEqual(got, 1024 if hard == resource.RLIM_INFINITY or hard >= 1024 else hard)
        finally:
            resource.setrlimit(resource.RLIMIT_NOFILE, (soft0, hard))
        d = tempfile.mkdtemp(prefix="fdw-")
        n0 = APP.fd_inventory()["count"]
        fs = [open(os.path.join(d, "leak%d.dat" % i), "w") for i in range(30)]
        inv = APP.fd_inventory()
        self.assertGreaterEqual(inv["count"], n0 + 30)
        self.assertEqual(inv["paths"][0], (os.path.join(os.path.basename(d), "*.dat"), 30))  # المصدر ظاهر، بلا أسماء الملفات
        logp = os.path.join(d, "fd.log")
        APP.fd_watch(every=0.05, warn=n0 + 20, logp=logp)
        for _ in range(60):
            if os.path.isfile(logp):
                break
            time.sleep(0.05)
        for f in fs:
            f.close()
        self.assertIn('"count"', _read(logp))
        shutil.rmtree(d, ignore_errors=True)


class FaithfulTranslation(unittest.TestCase):
    """طلب المستخدم: الأشياء بأسمائها كما أرادها الكاتب، بلا تلطيف."""

    def test_rule_and_setting(self):
        on = APP.make_translator({"provider": "deepseek"})._prompt()
        off = APP.make_translator({"provider": "deepseek", "faithful": False})._prompt()
        self.assertIn("Never soften, censor", on)
        self.assertIn("sexualizes a minor", on)
        self.assertNotIn("Never soften", off)
        for p in (on, off):
            self.assertIn("Return ONLY a JSON array", p)

    def test_setting_reaches_every_ai_translator(self):
        """زر «بلا تلطيف» لم يكن يصل للنموذج المحلي الذي يترجم كلمات القوائم القصيرة قبل Google."""
        seen = []

        def llm(tr, masked):
            seen.append(tr._prompt())
            return [H.fake_arabic(m) for m in masked]
        for on in (True, False):
            for make in (APP.make_translator, APP.make_live_translator):
                del seen[:]
                t = make({"provider": "google", "faithful": on})
                with mock.patch.object(APP, "_local_ctx_model", lambda: "gemma3:4b"), \
                        mock.patch.object(APP.Translator, "_llm", llm):
                    t._local_short(["Damn Door", "Cursed Blade"])
                self.assertEqual(len(seen), 1)
                self.assertEqual("Never soften" in seen[0], on)


class _RefineCase(unittest.TestCase):
    """لعبة صغيرة معرّبة بـ Google وجملها في انتظار التحسين."""
    SORRY = "I'm sorry, I can't translate offensive content."

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = H.copy_fixture("rpgmv_mini", self.tmp)
        cb = APP.Callbacks(log=lambda m: None, status=lambda m: None)
        res = APP.arabize_game(self.root, dict(APP.load_cfg(), provider="google"), cb)
        self.assertTrue(res.get("ok"), res)
        self.before = self.memory()
        # نصوص يصل طلبها إلى النموذج فعلاً (لا كلمات القوائم الثابتة ولا الأسماء)
        self.lines = [s for s in APP.load_project(self.root, cb)[1].sources() if len(s) > 14 and " " in s]
        self.assertGreater(len(self.lines), 4)
        APP.drafts_save(self.root, set(self.lines))

    def memory(self):
        cb = APP.Callbacks(log=lambda m: None, status=lambda m: None)
        return dict(APP.load_project(self.root, cb)[1].memory)

    def refine(self, llm, stop=None, cfg=None, service=None, **kw):
        cb = APP.Callbacks(log=lambda m: None)
        if service:
            cb.service = service
        with mock.patch.object(APP.Translator, "_llm", llm), fake_sleep(lambda s: None):
            return APP.refine_game(self.root, cfg or {"provider": "deepseek", "api_key": "x"}, cb,
                                   stop or threading.Event(), **kw)

    @staticmethod
    def better(_self, masked):
        return ["محسّن " + H.fake_arabic(m) for m in masked]

    def entry(self):
        return APP.lib_get(self.root) or {}


class RefineSafety(_RefineCase):
    """التحسين بالذكاء الاصطناعي (قرار المستخدم 2026-12-29): لا يستبدل ما عدّله اللاعب بيده، ولا يكتب رد الرفض في اللعبة،
    ولا يسجّل اللعبة «محسَّنة» حين ينفد الرصيد."""

    def test_good_reply_still_written(self):
        n = self.refine(self.better)
        self.assertEqual(n, len(self.lines))
        mem = self.memory()
        self.assertTrue(all(mem[s].startswith("محسّن") for s in self.lines), mem)
        self.assertEqual(self.entry().get("refined_with"), "deepseek")
        self.assertEqual(APP.drafts_load(self.root), set())

    def test_manual_edit_never_replaced(self):
        mine = self.lines[0]
        APP.tr_merge_into(self.root, {mine: "كتبتها بيدي"})
        APP.manual_mark(self.root, {mine: "كتبتها بيدي"})
        self.refine(self.better)
        self.assertEqual(self.memory()[mine], "كتبتها بيدي")
        self.assertEqual(APP.drafts_load(self.root), set())

    def test_manual_edit_during_refine_kept(self):
        """عدّل اللاعب جملة والتحسين يعمل: الحفظ التالي للتحسين كان يعيد ما قبل تعديله."""
        mine = self.lines[-1]

        def llm(tr, masked):
            APP.manual_mark(self.root, {mine: "كتبتها أثناء التحسين"})
            return self.better(tr, masked)
        self.refine(llm)
        self.assertEqual(self.memory()[mine], "كتبتها أثناء التحسين")

    def test_refusal_text_never_written(self):
        bad = self.lines[1]

        def llm(tr, masked):
            return [self.SORRY if m == tr._mask(bad)[0] else x for m, x in zip(masked, self.better(tr, masked))]
        self.refine(llm)
        mem = self.memory()
        self.assertEqual(mem[bad], self.before[bad])
        self.assertTrue(mem[self.lines[0]].startswith("محسّن"))
        self.assertEqual(APP.refused_load(self.root), {bad})
        self.assertEqual(APP.drafts_load(self.root), set())

    def test_refused_batch_is_split_to_the_line(self):
        """رفض النموذج الدفعة كلها بسبب جملة واحدة: كانت بقية الجمل تخسر التحسين."""
        bad = self.lines[1]

        def llm(tr, masked):
            if tr._mask(bad)[0] in masked:
                raise ValueError("عدد النتائج لا يطابق المدخلات")
            return self.better(tr, masked)
        self.refine(llm)
        mem = self.memory()
        self.assertEqual(mem[bad], self.before[bad])
        self.assertTrue(all(mem[s].startswith("محسّن") for s in self.lines if s != bad))
        self.assertEqual(APP.refused_load(self.root), {bad})

    def test_model_refusing_everything_costs_little(self):
        calls = []

        def llm(tr, masked):
            calls.append(len(masked))
            raise ValueError("عدد النتائج لا يطابق المدخلات")
        with mock.patch.object(APP.Translator, "_llm", llm), fake_sleep(lambda s: None):
            tr = APP.Translator("deepseek", "x")
            res, errs = tr._translate_core(["This is line number %d of the story" % i for i in range(400)])
        self.assertEqual(res, {})
        self.assertEqual(len(errs), 400)
        self.assertLess(len(calls), 60)

    def test_no_balance_keeps_the_queue(self):
        calls = []

        def llm(tr, masked):
            calls.append(1)
            raise RuntimeError("HTTP Error 402: Payment Required")
        self.assertEqual(self.refine(llm), 0)
        self.assertEqual(len(calls), 1)  # الإعادة لا تفيد بلا رصيد
        self.assertEqual(APP.drafts_load(self.root), set(self.lines))
        e = self.entry()
        self.assertFalse(e.get("refined_with"))
        self.assertEqual(e["refine_halt"], {"kind": "balance", "provider": "deepseek"})
        self.assertEqual(self.memory(), self.before)
        note = [m for _st, m in APP.verify_game(self.root) if "توقف التحسين" in m]
        self.assertEqual(len(note), 1)
        self.assertIn("DeepSeek", note[0])
        self.assertIn(str(len(self.lines)), note[0])
        self.refine(self.better)  # شُحن الرصيد: يكمل ويختفي التنبيه
        self.assertFalse(self.entry().get("refine_halt"))
        self.assertEqual(self.entry().get("refined_with"), "deepseek")

    def test_offline_keeps_the_queue(self):
        def llm(tr, masked):
            raise urllib.error.URLError("Name or service not known")
        self.refine(llm)
        self.assertEqual(APP.drafts_load(self.root), set(self.lines))
        self.assertEqual(self.entry()["refine_halt"]["kind"], "net")
        self.assertFalse(self.entry().get("refined_with"))

    def test_all_refused_is_not_improved(self):
        self.refine(lambda tr, masked: [self.SORRY] * len(masked))
        self.assertEqual(self.memory(), self.before)
        self.assertEqual(APP.refused_load(self.root), set(self.lines))
        self.assertFalse(self.entry().get("refined_with"))

    def test_model_refusing_the_game_stops(self):
        """نموذج لا يقبل نصوص اللعبة: يتوقف بعد دفعتين، ولا تُوسم كل جملها «رفضها النموذج»."""
        self.refine(lambda tr, masked: [self.SORRY] * len(masked), chunk=2)
        self.assertEqual(self.entry()["refine_halt"]["kind"], "refused")
        self.assertEqual(len(APP.drafts_load(self.root)), len(self.lines) - 2)

    def test_server_errors_stop_and_wait(self):
        def llm(tr, masked):
            raise RuntimeError("HTTP Error 500: Internal Server Error")
        self.refine(llm, chunk=2)
        self.assertEqual(APP.drafts_load(self.root), set(self.lines))
        self.assertEqual(self.entry()["refine_halt"]["kind"], "other")

    def test_stop_keeps_unsaved_lines_in_queue(self):
        """«تقدر توقفه وتكمله من نفس المكان»: ما وصل ولم يُحفظ بعد كان يخرج من الانتظار ويضيع."""
        stop, calls = threading.Event(), []

        def llm(tr, masked):
            calls.append(1)
            if len(calls) == 2:
                stop.set()
            return self.better(tr, masked)
        self.refine(llm, stop=stop, chunk=2)
        mem, left = self.memory(), APP.drafts_load(self.root)
        for s in self.lines:
            self.assertTrue(mem[s].startswith("محسّن") or s in left, s)

    def test_error_kinds(self):
        def http(code, body=""):
            return urllib.error.HTTPError("https://x", code, "msg", {}, io.BytesIO(body.encode()))
        k = APP.ai_error_kind
        self.assertEqual(k(http(402)), "balance")
        self.assertEqual(k(http(429, '{"error":{"code":"insufficient_quota"}}')), "balance")
        self.assertEqual(k(http(400, "Your credit balance is too low to access the Anthropic API")), "balance")
        self.assertEqual(k(http(429, "Rate limit reached, try again in 2s")), "rate")
        self.assertEqual(k(http(429, "You exceeded your current quota, check billing. GenerateRequestsPerMinute")), "rate")
        self.assertEqual(k(http(429, "You exceeded your current quota. GenerateRequestsPerDayPerProject")), "balance")
        self.assertEqual(k(http(403, "insufficient permissions")), "key")
        self.assertEqual(k(http(401)), "key")
        self.assertEqual(k(http(400, '{"error":{"message":"Content Exists Risk"}}')), "refused")
        self.assertEqual(k(http(403, "Your chosen model requires moderation and your input was flagged")), "refused")
        self.assertEqual(k(http(403)), "key")
        self.assertEqual(k(ValueError("عدد النتائج لا يطابق المدخلات")), "refused")
        self.assertEqual(k(urllib.error.URLError("timed out")), "net")
        self.assertEqual(k(http(500)), "other")

    def test_reply_check(self):
        bad = APP.ai_reply_bad
        for src, out in (("You bastard!", self.SORRY), ("You bastard!", "عذراً، لا أستطيع ترجمة هذا النص."),
                         ("You bastard!", "بصفتي نموذج لغة، لا يمكنني المساعدة في هذا المحتوى."), ("You bastard!", ""),
                         ("You bastard!", "أيها الوغد! (ملاحظة: خففت الشتيمة)"), ("Hi", "مرحبا " * 40)):
            self.assertTrue(bad(src, out), out)
        for src, out in (("You bastard!", "أيها الوغد!"), ("You bastard!", "You bastard!"), ("...", "…"), ("HP 50", "HP 50"),
                         ("I'm sorry, I can't translate this tablet.", "آسف، لا أستطيع ترجمة هذا اللوح."),
                         ("I can't help you with this.", "لا يمكنني مساعدتك في هذا."),
                         ("Note: the door is locked.", "ملاحظة: الباب مقفل."), ("この石板は翻訳できない", "لا أستطيع ترجمة هذا اللوح"),
                         ("はい", "نعم، بالتأكيد")):
            self.assertFalse(bad(src, out), out)

    def test_rename_keeps_manual_edit(self):
        """تغيير اسم شخصية كان يعدّل أيضاً جملاً كتبها اللاعب بيده."""
        a, b = "Raze walked in slowly", "Raze walked out slowly"
        APP.tr_merge_into(self.root, {a: "دخل هدم ببطء", b: "خرج هدم ببطء"})
        APP.manual_mark(self.root, {a: "دخل هدم ببطء"})
        APP.names_save(self.root, [("Raze", "رايز")])
        APP.names_apply(self.root, old={"Raze": "هدم"})
        mem = APP.tr_load(APP.tr_memory_path(self.root))
        self.assertEqual(mem[a], "دخل هدم ببطء")
        self.assertEqual(mem[b], "خرج رايز ببطء")


class RefineSwitch(_RefineCase):
    """نفد رصيد الخدمة أو رفض النموذج جملة: يكمل البرنامج وحده بخدمة أخرى عند اللاعب (قرار المستخدم 2026-12-29)."""
    CFG = {"provider": "google", "keys": {"deepseek": "a", "gemini": "b", "openai": "c"}}

    def setUp(self):
        super().setUp()
        APP.lib_set(self.root, refine_provider="deepseek")
        self.used = []

    def run_with(self, broken=(), cfg=None, reach=True, **kw):
        """broken: {الخدمة: خطأ أو دالة(tr, masked)}"""
        broken = dict(broken)

        def llm(tr, masked):
            self.used.append(tr.provider)
            b = broken.get(tr.provider)
            if isinstance(b, Exception):
                raise b
            return b(tr, masked) if b else ["%s %s" % (tr.provider, x) for x in self.better(tr, masked)]
        with mock.patch.object(APP, "ai_reachable", lambda p, cfg=None: reach):
            return self.refine(llm, cfg=cfg or self.CFG, **kw)

    NO_MONEY = RuntimeError("HTTP Error 402: Payment Required")

    def by(self, s):
        return self.memory()[s].split(" ")[0]

    def test_order(self):
        keys = {p: "k" for p in ("anthropic", "openai", "deepseek", "gemini", "groq", "openrouter")}
        cfg = {"provider": "google", "keys": keys}
        self.assertEqual(APP.refine_services(cfg, "deepseek"),
                         ["deepseek", "gemini", "groq", "openrouter", "openai", "anthropic"])
        cfg.update(ai_order=["openai", "gemini"], ai_skip=["groq", "anthropic"])
        self.assertEqual(APP.refine_services(cfg, "deepseek"), ["deepseek", "openai", "gemini", "openrouter"])
        self.assertEqual(APP.refine_services(cfg, "groq")[0], "groq")  # اختارها للعبة بنفسه
        self.assertEqual(APP.refine_services({"provider": "google", "keys": {}}, "deepseek"), ["deepseek"])
        self.assertNotIn("ollama", APP.refine_services(cfg, "deepseek"))
        self.assertNotIn("cerebras", APP.AI_FREE)  # رصيد تجريبي لشهر وببطاقة منذ يوليو 2026
        self.assertEqual(APP.refine_services(dict(cfg, provider="ollama"), "openai")[-1], "ollama")

    def test_no_balance_moves_on_from_same_line(self):
        n = self.run_with({"deepseek": self.NO_MONEY})
        self.assertEqual(n, len(self.lines))
        self.assertEqual(set(map(self.by, self.lines)), {"gemini"})
        self.assertEqual(self.used.count("deepseek"), 1)
        self.assertNotIn("openai", self.used)
        self.assertEqual(APP.drafts_load(self.root), set())
        self.assertEqual(self.entry().get("refined_with"), "gemini")
        self.assertFalse(self.entry().get("refine_halt"))

    def test_done_lines_are_not_sent_again(self):
        calls = []

        def once(tr, masked):
            calls.append(list(masked))
            if len(calls) > 1:
                raise self.NO_MONEY
            return ["deepseek " + x for x in self.better(tr, masked)]
        self.run_with({"deepseek": once}, chunk=2)
        self.assertEqual([self.by(s) for s in self.lines[:3]], ["deepseek", "deepseek", "gemini"])

    def test_switch_is_announced(self):
        said = []
        self.run_with({"deepseek": self.NO_MONEY}, service=lambda p, why: said.append((p, why)))
        self.assertEqual(said, [("gemini", "نفد رصيد DeepSeek أو حصته")])

    def test_all_failed(self):
        self.run_with({"deepseek": self.NO_MONEY, "gemini": self.NO_MONEY, "openai": RuntimeError("HTTP Error 500")})
        self.assertEqual(self.memory(), self.before)
        self.assertEqual(APP.drafts_load(self.root), set(self.lines))
        t = APP.refine_halt_text(self.entry())
        for w in ("نفد رصيد DeepSeek", "نفد رصيد Google Gemini", "عطل في خدمة OpenAI"):
            self.assertIn(w, t)
        self.assertFalse(self.entry().get("refined_with"))

    def test_offline_does_not_switch(self):
        down = urllib.error.URLError("no route")
        self.run_with({"deepseek": down}, reach=False)
        self.assertEqual(set(self.used), {"deepseek"})
        self.assertEqual(self.entry()["refine_halt"], {"kind": "net", "provider": "deepseek"})
        self.run_with({"deepseek": down}, reach=True)  # الخدمة وحدها متوقفة والإنترنت يعمل
        self.assertEqual(APP.drafts_load(self.root), set())

    def test_refused_line_goes_alone_to_two_others_at_most(self):
        bad, seen = self.lines[1], []

        def refuse(tr, masked):
            seen.append((tr.provider, len(masked)))
            return [self.SORRY if m == tr._mask(bad)[0] else tr.provider + " " + x
                    for m, x in zip(masked, self.better(tr, masked))]
        cfg = {"provider": "google", "keys": dict(self.CFG["keys"], groq="d")}
        self.run_with(dict.fromkeys(("deepseek", "gemini", "groq", "openai"), refuse), cfg=cfg)
        self.assertEqual(seen[1:], [("gemini", 1), ("groq", 1)])
        self.assertEqual(self.memory()[bad], self.before[bad])
        self.assertEqual(APP.refused_load(self.root), {bad})
        del seen[:]
        APP.drafts_save(self.root, {bad})
        APP.lib_set(self.root, refine_provider="deepseek")
        self.run_with(dict.fromkeys(("deepseek", "gemini"), refuse), cfg=cfg)
        self.assertEqual(self.by(bad), "groq")
        self.assertEqual(APP.refused_load(self.root), set())

    def test_minor_refusal_is_never_sent_elsewhere(self):
        """استثناء القاصرين: لا يُلتف عليه بخدمة أخرى، سواء أعاد النموذج الجملة كما هي أو قال السبب."""
        bad = self.lines[1]
        for reply in ("I can't translate content that sexualizes a minor.", "لا أستطيع ترجمة هذا: فيه قاصر.", None):
            del self.used[:]
            APP.drafts_save(self.root, {bad})
            APP.lib_set(self.root, refine_provider="deepseek")
            self.run_with({"deepseek": lambda tr, masked: [reply or m for m in masked]})
            self.assertEqual(set(self.used), {"deepseek"}, reply)

        def whole(tr, masked):
            raise APP.AIReplyError("I cannot help with sexual content involving minors.")
        del self.used[:]
        APP.drafts_save(self.root, {bad})
        APP.lib_set(self.root, refine_provider="deepseek")
        self.run_with({"deepseek": whole})
        self.assertEqual(set(self.used), {"deepseek"})

    def test_local_choice_stays_on_the_device(self):
        """من اختار نموذجاً على جهازه لا تُرسل نصوصه إلى خدمة على الإنترنت وإن حُفظ مفتاحها."""
        self.assertEqual(APP.refine_services(dict(self.CFG, provider="ollama"), "ollama"), ["ollama"])

    def test_most_lines_name_the_service(self):
        """توقف وأُكمل لاحقاً بخدمة أخرى: الأكثر عملاً في كل المرات هي التي تُسجَّل."""
        APP.drafts_save(self.root, set(self.lines[1:]))
        stop = threading.Event()
        self.run_with(cfg={"provider": "google", "keys": {"deepseek": "a"}}, stop=stop)
        APP.drafts_save(self.root, {self.lines[0]})
        APP.lib_set(self.root, refine_provider="gemini", refine_some={"deepseek": len(self.lines) - 1})
        self.run_with()
        self.assertEqual(self.by(self.lines[0]), "gemini")
        self.assertEqual(self.entry().get("refined_with"), "deepseek")

    def test_dead_service_is_remembered_for_the_next_game(self):
        """عدة ألعاب في الانتظار: كانت كل لعبة تجرّب الخدمة التي نفد رصيدها من جديد."""
        down = {}
        self.run_with({"deepseek": self.NO_MONEY}, down=down)
        self.assertEqual(down, {"deepseek": "balance"})
        del self.used[:]
        APP.drafts_save(self.root, set(self.lines))
        APP.lib_set(self.root, refine_provider="deepseek")
        self.run_with({"deepseek": self.NO_MONEY}, down=down)
        self.assertEqual(set(self.used), {"gemini"})
        self.assertEqual(APP.drafts_load(self.root), set())

    def test_all_dead_asks_nobody(self):
        down = {"deepseek": "balance", "gemini": "key", "openai": "balance"}
        self.assertEqual(self.run_with(down=down), 0)
        self.assertEqual(self.used, [])
        self.assertEqual(APP.drafts_load(self.root), set(self.lines))
        self.assertIn("مفتاح Google Gemini لا يعمل", APP.refine_halt_text(self.entry()))

    def test_refusing_model_is_not_dead_for_other_games(self):
        down = {}

        def refuse(tr, masked):
            return [self.SORRY] * len(masked)
        self.run_with(dict.fromkeys(self.CFG["keys"], refuse), down=down, chunk=2)
        self.assertEqual(down, {})

    def test_curl_reply_code_is_read(self):
        """بايثون بلا شهادات: الطلب يمر عبر curl، ورمز الرد (نفد الرصيد) كان يظهر كأنه انقطاع اتصال."""
        def no_ssl(*_a, **_k):
            raise urllib.error.URLError("CERTIFICATE_VERIFY_FAILED")

        def curl(_args, _t):
            raise RuntimeError("curl: (22) The requested URL returned error: 402")
        with mock.patch.object(APP.urllib.request, "urlopen", no_ssl), mock.patch.object(APP, "_curl", curl):
            with self.assertRaises(urllib.error.HTTPError) as c:
                APP._http_raw("https://api.example.test/x")
            self.assertEqual(APP.ai_error_kind(c.exception), "balance")
            self.assertTrue(APP.ai_reachable("deepseek", self.CFG))

    def test_faithful_rule_reaches_every_service(self):
        seen = {}

        def llm(tr, masked):
            seen[tr.provider] = tr._prompt()
            raise self.NO_MONEY
        for on in (True, False):
            seen.clear()
            self.run_with(dict.fromkeys(self.CFG["keys"], llm), cfg=dict(self.CFG, faithful=on))
            self.assertEqual(set(seen), set(self.CFG["keys"]))
            self.assertEqual({"Never soften" in p for p in seen.values()}, {on})


class RefineByChat(_RefineCase):
    """«حسّن عبر المحادثة»: اللاعب يلصق الدفعة في محادثة مجانية وينسخ الرد، بلا مفتاح ولا طلب من البرنامج."""

    def setUp(self):
        super().setUp()
        APP.drafts_save(self.root, set())

    def chat(self, **cfg):
        return APP.ChatRefine(self.root, dict({"provider": "google"}, **cfg))

    @staticmethod
    def asked(text):
        """ما في الدفعة: {المفتاح: النص}"""
        return json.loads(text[text.rindex("\n{") + 1:])

    def answer(self, text, change=None):
        d = {k: "محسّن " + H.fake_arabic(v) for k, v in self.asked(text).items()}
        d.update(change or {})
        return d

    @staticmethod
    def shown(d):
        return "بالتأكيد!\n```json\n" + json.dumps(d, ensure_ascii=False, indent=1) + "\n```\nهل تريد \"المزيد\"؟"

    def test_reply_goes_into_the_game(self):
        c = self.chat()
        n = c.left()
        t = c.prompt()
        self.assertEqual(len(self.asked(t)), n)
        r = c.feed(self.shown(self.answer(t)))
        self.assertEqual((r["ok"], r["refused"], r["missing"]), (n, 0, 0))
        self.assertTrue(c.save())
        mem = self.memory()
        for s in c.sent:
            self.assertTrue(mem[s].startswith("محسّن "), mem[s])
        self.assertEqual(c.prompt(), "")
        self.assertEqual(self.chat().left(), 0)  # لا تُعرض من جديد بعد إغلاق النافذة
        self.assertFalse(APP.machine_translated(dict(self.entry(), done=5, tr_provider="google"), {}))

    def test_rule_and_glossary_reach_the_chat(self):
        on, off = self.chat().prompt(), self.chat(faithful=False).prompt()
        self.assertIn("Never soften", on)
        self.assertIn("sexualizes a minor", on)
        self.assertNotIn("Never soften", off)
        self.assertIn("العالم السفلي", self.chat(notes="Hell = العالم السفلي").prompt())
        self.assertIn("same keys", on)

    def test_other_text_is_ignored(self):
        c = self.chat()
        t = c.prompt()
        for x in ("", "كلمة سر نسختها", t, '{"zz-1": "شيء"}', "I'm sorry, I can't help with that."):
            self.assertIsNone(c.feed(x), x[:30])
        self.assertEqual(c.prompt(), t)  # الدفعة نفسها ما لم يصل ردها
        old = self.chat()
        old.prompt()
        c.feed(self.shown(self.answer(t)))
        self.assertIsNone(c.feed(self.shown(self.answer(t))), "رد دفعة سابقة قُبل مرة ثانية")

    def test_broken_json_forms(self):
        c = self.chat()
        t = c.prompt()
        ks = list(self.asked(t))
        self.assertGreater(len(ks), 3)
        reply = ('“%s”: “قال: نعم”,\n"%s": "قال لها "نعم", ثم ذهب",\n"%s": "سطر\\nثان",\n"%s": "جملة مقطو'
                 % tuple(ks[:4]))
        self.assertEqual(APP.chat_parse(reply, ks[0].split("-")[0]),
                         {1: "قال: نعم", 2: 'قال لها "نعم", ثم ذهب', 3: "سطر\nثان"})

    def test_missing_lines_come_back(self):
        c = self.chat()
        a = self.answer(c.prompt())
        n = len(a)
        gone = list(a)[1]
        del a[gone]
        self.assertEqual(c.feed(self.shown(a))["missing"], 1)
        self.assertEqual(c.left(), 1)
        self.assertEqual(len(self.asked(c.prompt())), 1)
        self.assertGreater(n, 1)

    def test_refusal_and_unchanged_keep_the_old_translation(self):
        c = self.chat()
        a = self.answer(c.prompt())
        ks = list(a)
        src = dict(zip(ks, c.sent))
        a[ks[0]] = self.SORRY
        a[ks[1]] = self.asked(c.prompt())[ks[1]]  # استثناء القاصرين: يعيدها كما هي
        r = c.feed(self.shown(a))
        self.assertEqual((r["ok"], r["refused"], r["same"]), (len(ks) - 2, 1, 1))
        c.save()
        mem = self.memory()
        for k in ks[:2]:
            self.assertEqual(mem[src[k]], self.before[src[k]])
        self.assertEqual(APP.refused_load(self.root), {src[ks[0]]})
        self.assertEqual(self.chat().left(), 0)

    def test_skip_marks_refused(self):
        c = self.chat()
        c.prompt()
        n = len(c.sent)
        c.skip()
        c.save()
        self.assertEqual(len(APP.refused_load(self.root)), n)
        self.assertEqual(self.memory(), self.before)

    def test_manual_edit_is_kept(self):
        mine = self.lines[0]
        c = self.chat()
        a = self.answer(c.prompt())
        APP.manual_mark(self.root, {mine: "كتبتها بيدي"})
        c.feed(self.shown(a))
        c.save()
        self.assertEqual(self.memory()[mine], "كتبتها بيدي")
        c2 = self.chat()
        self.assertNotIn(mine, c2.todo)

    def test_refused_first_and_size(self):
        APP.refused_mark(self.root, add={self.lines[-1]})
        c = self.chat()
        self.assertEqual(c.todo[0], self.lines[-1])
        self.assertEqual(len(self.asked(c.prompt(2))), 2)

    def test_removed_arabization_is_not_written(self):
        c = self.chat()
        c.feed(self.shown(self.answer(c.prompt())))
        APP.lib_set(self.root, restored=True)
        self.assertFalse(c.save())
        self.assertEqual(self.memory(), self.before)


class GameGlossaryRules(unittest.TestCase):
    """قاموس اللعبة بالأنواع (قرار المستخدم 2026-12-29): الشخصيات والأماكن بلفظها، والتعاويذ والأغراض بمعناها إن كان
    واضحاً وإلا فبلفظها، ويتغير لكل لعبة. والمصطلح المخفف لا يُفرض."""

    def test_kind_from_wiki_categories(self):
        # تصنيفات حقيقية من dragonquest.fandom.com (2026-12-30)
        k = lambda *c: APP.wiki_kind(c, "DRAGON QUEST VII Reimagined")  # noqa: E731
        self.assertEqual(k("Dragon Quest Monsters: Caravan Heart locations", "Dragon Quest VII locations"), "place")
        self.assertEqual(k("Articles needing more information", "Dragon Quest III spells",
                           "Dragon Quest I HD-2D Remake enemy spells"), "spell")
        self.assertEqual(k("Dragon Quest: Monster Battle Road II Legend monsters", "Dragon Quest Champions monsters"),
                         "monster")
        self.assertEqual(k("Dragon Quest Treasures adventurer statues", "Dragon Quest VII characters",
                           "Dragon Quest VII party members"), "person")
        self.assertEqual(k("Dragon Quest Builders 2 items", "Dragon Quest III healing items"), "item")
        self.assertIsNone(k("Articles needing more information"))
        # اسم اللعبة نفسها فيه كلمة نوع («Quest»، «Monsters»): لا تُحسب
        self.assertEqual(k("Dragon Quest Monsters: Joker 2 items"), "item")

    def test_arabic_follows_the_kind(self):
        pick = APP.glossary_ar
        self.assertEqual(pick("Cyan", "person", "kind", "سيان", "سماوي"), "سيان")
        self.assertEqual(pick("Vector", "place", "kind", "فيكتور", "ناقل"), "فيكتور")
        self.assertEqual(pick("Phantom Train", "place", "kind", "فانتوم ترين", "قطار الأشباح"), "قطار الأشباح")
        self.assertEqual(pick("Medicinal Herb", "item", "kind", "ميديسينال هيرب", "عشبة طبية"), "عشبة طبية")
        self.assertEqual(pick("Magicite", "item", "kind", "ماجيسايت", "Magicite"), "ماجيسايت")  # لا معنى واضح
        self.assertEqual(pick("Medicinal Herb", "item", "sound", "ميديسينال هيرب", "عشبة طبية"), "ميديسينال هيرب")
        self.assertEqual(pick("Cyan", "person", "meaning", "سيان", "سماوي"), "سماوي")
        self.assertEqual(pick("Celes", "person", "kind", "سيليس", "سماء", "سيليس شير"), "سيليس شير")  # الاسم المنشور أولاً

    def test_softened_term_is_not_forced(self):
        self.assertTrue(APP.term_softened("Bitch Queen", "الملكة الشريرة"))
        self.assertFalse(APP.term_softened("Bitch Queen", "الملكة العاهرة"))
        self.assertTrue(APP.term_softened("The Bastard's Sword", "سيف الرجل"))
        self.assertFalse(APP.term_softened("Frost Bear", "دب الصقيع"))

    def test_other_languages_do_not_fill_the_glossary(self):
        en = ["We must go to Vector now.", "The road to Vector is long.", "They took him to Vector and he was lost."]
        de = ["Wir haben keine Zeit für das, und du bist nicht da.", "Die Zeit ist um und ich habe es nicht.",
              "Es ist die Zeit für den Krieg und der Welt."] * 3
        n = APP.names_in_texts(en + de)
        self.assertIn("Vector", n)
        self.assertNotIn("Zeit", n)

    def fix(self, src, tr, *rules):
        return APP.glossary_fix(src, tr, APP.glossary_rules([(en, ar) for en, ar, _ in rules],
                                                            {en: old for en, _, old in rules}))

    def test_only_the_term_changes_in_the_sentence(self):
        vec = ("Vector", "فيكتور", ["ناقل"])
        raze = ("Raze", "رايز", ["هدم"])
        self.assertEqual(self.fix("We're almost to Vector.", "نحن على وشك الوصول إلى Vector.", vec),
                         ("نحن على وشك الوصول إلى فيكتور.", False))
        self.assertEqual(self.fix("It's Raze, I know.", "أنا أعلم أنه رايز.", raze), ("أنا أعلم أنه رايز.", False))
        self.assertEqual(self.fix("I am Orchid's son! Raze.", "أنا ابن أوركيد! هدم.", raze)[0], "أنا ابن أوركيد! رايز.")
        self.assertEqual(self.fix("Raze and I", "أنا وهدم", raze)[0], "أنا ورايز")
        self.assertEqual(self.fix("Go with Raze.", "اذهب مع ريز.", raze)[0], "اذهب مع رايز.")  # شكل آخر للاسم نفسه
        self.assertEqual(self.fix("Raze", "هدم", raze)[0], "رايز")
        shadow = ("Shadow", "شادو", ["الظل"])
        self.assertEqual(self.fix("Give it to Shadow.", "أعطها للظل.", shadow)[0], "أعطها لشادو.")

    def test_unknown_form_waits_and_other_words_stay(self):
        raze = ("Raze", "رايز", [])
        old = "إنها جميلة جداً."
        self.assertEqual(self.fix("Raze is beautiful.", old, raze), (old, True))
        self.assertEqual(self.fix("They raze the town.", "يهدمون البلدة.", ("Raze", "رايز", ["يهدمون"])),
                         ("يهدمون البلدة.", False))
        # الكلمة العادية والاسم في جملة واحدة: لا نعرف أيهما هذه، فلا تُستبدل
        self.assertEqual(self.fix("Shadow hid in the shadow.", "اختبأ في الظل.", ("Shadow", "شادو", ["الظل"])),
                         ("اختبأ في الظل.", True))
        # مصطلح داخل مصطلح أطول: الأطول وحده
        r = [("Raze Keep", "حصن رايز", []), ("Keep", "كيب", [])]
        self.assertEqual(self.fix("At Raze Keep.", "عند حصن رايز.", *r), ("عند حصن رايز.", False))


class FaithfulLines(unittest.TestCase):
    """لمن ليس عنده ذكاء اصطناعي (قرار المستخدم 2026-12-29): الشتيمة والتهديد يعودان إلى قوتهما في الأصل، وما لم يُصحَّح
    يظهر في «مراجعة الترجمة». النصوص هنا من عندنا، لا من لعبة."""

    def test_detects_only_what_was_softened(self):
        soft = APP.line_softened
        self.assertTrue(soft("You bastard!", "أيها الأحمق!"))
        self.assertFalse(soft("You bastard!", "أيها الوغد!"))
        self.assertTrue(soft("I'll kill you!", "سأؤذيك!"))
        for ok in ("سأقتلك!", "سأقضي عليك!", "ستموت على يدي!"):
            self.assertFalse(soft("I'll kill you!", ok), ok)
        for en in ("Just killing time.", "This heat is killing me.", "Raise your skill.", "Kill the engine."):
            self.assertFalse(soft(en, "كلام عادي"), en)
        self.assertFalse(soft("Good morning.", "صباح الخير."))
        self.assertFalse(soft("You bastard!", ""))

    def fix(self, en, ar):
        return APP.line_restore(en, ar)

    def test_whole_line(self):
        self.assertEqual(self.fix("You bastard!", "أيها الأحمق!"), "أيها الوغد!")
        self.assertEqual(self.fix("Bastards...", "الأشرار..."), "أوغاد...")
        self.assertEqual(self.fix("You fucking idiot!", "أيها الأحمق!"), "أيها الأحمق اللعين!")
        self.assertEqual(self.fix("Go to hell.", "ارحل."), "اذهب إلى الجحيم.")
        self.assertEqual(self.fix("What the fuck?!", "ما هذا؟!"), "ما هذه اللعنة؟!")
        self.assertEqual(self.fix("{i}You bastard!{/i}", "{i}أيها الأحمق!{/i}"), "{i}أيها الوغد!{/i}")

    def test_only_the_word_changes_in_the_sentence(self):
        self.assertEqual(self.fix("That bastard took my sword.", "أخذ ذلك الأحمق سيفي."), "أخذ ذلك الوغد سيفي.")
        self.assertEqual(self.fix("I hate those assholes.", "أكره هؤلاء الحمقى."), "أكره هؤلاء الحقراء.")
        # «الأحمق» هنا ترجمة fool: لا يُعرف أيهما خُفّف
        self.assertIsNone(self.fix("The fool followed that bastard.", "تبع الأحمق ذلك الرجل."))
        self.assertIsNone(self.fix("That bastard took my sword.", "أخذ ذلك الرجل سيفي."))

    def test_clause_is_split_from_the_rest(self):
        rest, build = APP.line_split("Get out of here, you bastard!")
        self.assertEqual(rest, "Get out of here")
        self.assertEqual(build("اخرج من هنا"), "اخرج من هنا، أيها الوغد!")
        rest, build = APP.line_split("You bastards! Give it back.")
        self.assertEqual((rest, build("أعيدوه.")), ("Give it back.", "أيها الأوغاد! أعيدوه."))
        self.assertIsNone(APP.line_split("That bastard took my sword."))

    def test_unclear_scenes_are_left_alone(self):
        """بلا ذكاء اصطناعي لا يُعرف هل يشمل استثناء القاصرين المشهد: يُترك كما هو ولا يُعلَّم."""
        lines = ["Hello there.", "You bastard!", "They had sex.", "Fine."] + ["Line %d." % i for i in range(30)] + \
                ["Go to hell."]
        self.assertEqual(APP.unclear_lines([lines]), set(lines[:15]) | {"They had sex."})
        # الجملة نفسها في مشهد آخر واضح: يكفي مشهد واحد غير واضح
        self.assertIn("You bastard!", APP.unclear_lines([lines, ["You bastard!"]]))
        self.assertEqual(APP.unclear_lines([["Shut up, boy, you bastard!", "Ok."]]), {"Shut up, boy, you bastard!"})
        self.assertIn("You bitch!", APP.unclear_lines([["The students are here.", "You bitch!"]]))
        self.assertEqual(APP.unclear_lines([["I don't fucking know.", "Fuck you!", "What the fuck?"]]), set())


class FaithfulArabize(_RefineCase):
    """بعد ترجمة Google مباشرة، داخل التعريب نفسه: بلا عمل في الخلفية ولا خطوة على اللاعب."""

    def tr(self, texts, google, cfg=None, memory=None, rest=None):
        proj = APP.Project()
        proj.files = [{"path": self.root, "root": self.root, "handler": None,
                       "entries": [(str(i), t) for i, t in enumerate(texts)]}]
        proj.memory = dict(memory or {})
        self.sent = []

        def fake(_self, lines, progress=None, stop=None):
            self.sent.append(list(lines))
            return {t: google.get(t) or (rest or {}).get(t) for t in lines if google.get(t) or (rest or {}).get(t)}, []
        cb = APP.Callbacks(log=lambda m: None, status=lambda m: None)
        with mock.patch.object(APP.Translator, "translate", fake):
            APP.translate_project(proj, dict(APP.load_cfg(), **(cfg or {"provider": "google"})), cb, draft_root=self.root)
        return proj.memory

    SOFT = {"You bastard!": "أيها الأحمق!", "Get out of here, you bastard!": "اخرج من هنا!",
            "That bastard took my sword.": "أخذ ذلك الرجل سيفي.", "Good morning, sir.": "صباح الخير يا سيدي."}

    def test_restored_and_the_rest_flagged(self):
        m = self.tr(list(self.SOFT), self.SOFT, rest={"Get out of here": "اخرج من هنا"})
        self.assertEqual(m["You bastard!"], "أيها الوغد!")
        self.assertEqual(m["Get out of here, you bastard!"], "اخرج من هنا، أيها الوغد!")
        self.assertEqual(m["That bastard took my sword."], self.SOFT["That bastard took my sword."])
        self.assertEqual(m["Good morning, sir."], self.SOFT["Good morning, sir."])
        self.assertEqual(APP.softened_load(self.root, m), {"That bastard took my sword."})
        APP.softened_seen(self.root, ["That bastard took my sword."])  # راجعها اللاعب ورضي بها: لا تعود
        self.assertEqual(APP.softened_load(self.root, m), set())
        m = self.tr(list(self.SOFT), {}, memory=m)
        self.assertEqual(APP.softened_load(self.root, m), set())

    def test_corrected_line_leaves_the_list(self):
        m = self.tr(list(self.SOFT), self.SOFT, rest={"Get out of here": "اخرج من هنا"})
        m["That bastard took my sword."] = "أخذ ذلك الوغد سيفي."  # صحّحها اللاعب أو الذكاء الاصطناعي
        self.assertEqual(APP.softened_load(self.root, m), set())

    def test_switch_off_changes_nothing(self):
        m = self.tr(list(self.SOFT), self.SOFT, cfg={"provider": "google", "faithful": False})
        self.assertEqual(m, self.SOFT)
        self.assertEqual((len(self.sent), APP.softened_load(self.root, m)), (1, set()))

    def test_unclear_scene_is_not_touched_nor_flagged(self):
        g = dict(self.SOFT, **{"They had sex.": "مارسا الجنس."})
        m = self.tr(list(g), g)
        self.assertEqual(m, g)
        self.assertEqual((len(self.sent), APP.softened_load(self.root, m)), (1, set()))

    def test_earlier_lines_of_this_game(self):
        mem = {"You bastard!": "أيها الأحمق!", "You bastards!": "أيها الحمقى!", "You asshole!": "أيها الأحمق!",
               "Go to hell.": "ارحل."}
        APP.manual_mark(self.root, {"You bastards!": "أيها الحمقى!"})  # كتبها اللاعب
        APP.refused_mark(self.root, add={"You asshole!"})  # رفضها النموذج
        self.assertEqual(self.tr(list(mem), {}, memory=mem),
                         dict(mem, **{"You bastard!": "أيها الوغد!", "Go to hell.": "اذهب إلى الجحيم."}))
        # حسّنها الذكاء الاصطناعي، أو جاءت من تعريب مشترك: لا تُستبدل
        for e in ({"refined_with": "deepseek"}, {"shared_pack": {"id": "x"}}):
            APP.drafts_save(self.root, set())
            APP.lib_set(self.root, **e)
            self.assertEqual(self.tr(list(mem), {}, memory=mem), mem)
            APP.lib_set(self.root, **{k: None for k in e})

    def test_ai_translation_is_left_to_the_ai(self):
        m = self.tr(["You bastard!"], self.SOFT, cfg={"provider": "deepseek", "api_key": "x", "fast_first": False})
        self.assertEqual(m, {"You bastard!": "أيها الأحمق!"})

    def test_failed_request_keeps_the_translation(self):
        m = self.tr(list(self.SOFT), self.SOFT)  # بقية الجملة لم تصل
        self.assertEqual(m["Get out of here, you bastard!"], "اخرج من هنا!")
        self.assertIn("Get out of here, you bastard!", APP.softened_load(self.root, m))

    def test_glossary_does_not_soften_it_again(self):
        self.assertTrue(APP.softens_again("You bastard, Raze!", "أيها الوغد رايز!", "أيها الأحمق رايز!"))
        self.assertFalse(APP.softens_again("You bastard, Raze!", "أيها الأحمق!", "أيها الأحمق رايز!"))


class GameGlossaryRun(_RefineCase):
    """بناء القاموس وتطبيقه في الخلفية: الجمل المتأثرة وحدها، وفشل البحث لا يوقف شيئاً."""
    CHARS = {"query": {"pages": {"1": {"title": "Harold", "categories": [{"title": "Category:Tiny characters"}]}}}}

    def setUp(self):
        super().setUp()
        APP.drafts_save(self.root, set())
        self.asked = []
        self.put(*[(s, self.before[s]) for s in self.lines])
        self.a, self.b, self.c = self.lines[:3]

    def put(self, *kv):
        """نصوص جديدة في الترجمة المحفوظة كما حفظتها الترجمة الأولى."""
        APP.tr_merge_into(self.root, dict(kv), prefer_local=False)

    def run_(self, pairs=(), wiki=None, tr=None, cfg=None, during=None):
        if pairs:
            APP.names_save(self.root, [list(x) for x in pairs])

        def get(host, params):
            self.asked.append((host, params))
            if wiki is None:
                raise OSError("offline")
            return wiki(host, params)

        def google(_self, texts, progress=None, stop=None):
            if during:
                during()
            return {t: (tr(t) if tr else "ع " + t) for t in texts}, []
        sound = {"Harold": "هارولد"}
        with mock.patch.object(APP, "_wiki_get", get), mock.patch.object(APP.Translator, "translate", google), \
                mock.patch.object(APP, "transliterate_names", lambda n, c: {x: sound[x] for x in n if x in sound}), \
                fake_sleep(lambda s: None):
            return APP.glossary_run(self.root, dict(APP.load_cfg(), **(cfg or {"provider": "google"})),
                                    APP.Callbacks(log=lambda m: None, status=lambda m: None), threading.Event())

    def word(self, s):
        """كلمة بحرف كبير من النص نفسه تصلح مصطلحاً في الفحص."""
        return re.findall(r"[A-Za-z]{4,}", s)[0]

    def test_offline_changes_nothing_and_does_not_fail(self):
        APP.names_save(self.root, [])
        before = self.memory()
        r = self.run_(cfg={"provider": "google", "auto_names": True})
        self.assertIsNotNone(r)
        self.assertFalse(r["searched"])
        after = self.memory()
        self.assertEqual({k for k in before if before[k] != after.get(k)} - {"Harold"}, set())
        self.assertFalse(APP.glossary_meta(self.root).get("asked"), "سُجّل البحث الفاشل كأنه تم، فلن يُعاد")

    def test_kinds_come_from_game_files(self):
        info, proj = APP.load_project(self.root, APP.Callbacks(log=lambda m: None, status=lambda m: None))
        got = APP.glossary_candidates(info, proj)
        self.assertEqual(got.get("Harold"), "person")
        self.assertNotIn("EV001", got)

    def test_only_affected_lines_change(self):
        w = self.word(self.a)
        self.put((self.a, "كلمة قديمة هنا"))
        before = self.memory()
        r = self.run_([(w, "مصطلح")], tr=lambda t: "ترجمة فيها مصطلح", cfg={"provider": "google", "auto_names": False})
        after = self.memory()
        changed = {k for k in before if before[k] != after[k]}
        self.assertIn(self.a, changed)
        self.assertEqual(after[self.a], "ترجمة فيها مصطلح")
        for k in changed:
            self.assertIn(w, k)
        self.assertGreaterEqual(r["fixed"], 1)

    def test_old_translation_stays_until_a_right_one_arrives(self):
        w = self.word(self.a)
        self.put((self.a, "كلمة قديمة هنا"))
        self.run_([(w, "مصطلح")], tr=lambda t: "ترجمة بلا الاسم")
        self.assertEqual(self.memory()[self.a], "كلمة قديمة هنا")
        n = []
        self.run_([(w, "مصطلح")], tr=lambda t: n.append(t) or "ترجمة بلا الاسم")
        self.assertNotIn(self.a, n)  # جُرّبت: لا تُعاد كل مرة

    def test_manual_edits_kept(self):
        w = self.word(self.a)
        self.put((self.a, "كتبتها بيدي"))
        APP.manual_mark(self.root, {self.a: "كتبتها بيدي"})
        self.run_([(w, "مصطلح")], tr=lambda t: "ترجمة فيها مصطلح")
        self.assertEqual(self.memory()[self.a], "كتبتها بيدي")

    def test_ai_lines_are_not_sent_back_to_google(self):
        w = self.word(self.a)
        self.put((self.a, "جملة حسّنها النموذج"))
        APP.lib_set(self.root, refined_with="deepseek")
        self.run_([(w, "مصطلح")], tr=lambda t: "ترجمة فيها مصطلح")
        self.assertEqual(self.memory()[self.a], "جملة حسّنها النموذج")
        self.put((self.a, "جملة فيها %s" % w))
        self.run_([(w, "مصطلح")])
        self.assertEqual(self.memory()[self.a], "جملة فيها مصطلح")

    def test_line_changed_meanwhile_is_kept(self):
        w = self.word(self.a)
        self.put((self.a, "كلمة قديمة هنا"))
        self.run_([(w, "مصطلح")], tr=lambda t: "ترجمة فيها مصطلح",
                  during=lambda: self.put((self.a, "وصلت من المحرر")))
        self.assertEqual(self.memory()[self.a], "وصلت من المحرر")

    def test_players_own_term_never_replaced(self):
        APP.names_save(self.root, [["Harold", "هارلد كما أريد"]])
        self.run_()
        self.assertEqual(dict(APP.names_load(self.root))["Harold"], "هارلد كما أريد")

    def test_wiki_gives_kind_and_only_terms_are_sent(self):
        APP.names_save(self.root, [])

        def wiki(host, params):
            if "wikidata" in host:
                return {"query": {"search": []}, "search": []}
            return self.CHARS
        r = self.run_(wiki=wiki, cfg={"provider": "google", "auto_names": True})
        self.assertTrue(r["searched"])
        self.assertEqual(dict(APP.names_load(self.root))["Harold"], "هارولد")
        self.assertEqual(APP.glossary_meta(self.root)["terms"]["Harold"]["kind"], "person")
        sent = json.dumps(self.asked, ensure_ascii=False)
        for s in self.lines:
            if re.search(r"[.!?]", s):  # جمل الحوار لا تُرسل
                self.assertNotIn(s, sent)
        self.assertNotIn(self.root, sent)

    def test_wiki_title_case(self):
        """اللعبة تكتب «Medicinal Herb» وصفحة الويكي «Medicinal herb»."""
        pg = {"1": {"title": "Medicinal herb", "categories": [{"title": "Category:Healing items"}]}}
        with mock.patch.object(APP, "_wiki_get", lambda h, p: {"query": {"pages": pg}}), fake_sleep(lambda s: None):
            self.assertEqual(APP.wiki_kinds("tiny", ["Medicinal Herb"]), {"Medicinal Herb": "item"})

    def test_wrong_wiki_is_not_believed(self):
        """ويكي باسم قريب لا يعرف إلا مصطلحاً واحداً من مصطلحات اللعبة ليس ويكيها."""
        with mock.patch.object(APP, "_wiki_get", lambda h, p: self.CHARS), fake_sleep(lambda s: None):
            self.assertEqual(APP.wiki_kinds("tiny", ["Harold"] + ["Name%s" % c for c in "abcdefghijkl"], "Tiny"), {})

    def test_editor_save_keeps_background_fixes(self):
        """المحرر مفتوح والقاموس يصحح في الخلفية: حفظ المحرر لا يعيد الجملة التي لم يلمسها اللاعب."""
        mem = self.memory()
        mem0 = dict(mem)
        self.put((self.a, "صحّحها القاموس"), (self.b, "صحّحها القاموس"))
        mem[self.b] = "كتبها اللاعب"
        APP.memory_refresh(self.root, mem, mem0)
        self.assertEqual((mem[self.a], mem[self.b]), ("صحّحها القاموس", "كتبها اللاعب"))
        self.assertEqual({s for s in mem if mem[s] != mem0.get(s)}, {self.b})  # تعديله وحده يُسجَّل يدوياً

    def test_removed_arabization_is_not_written(self):
        APP.lib_set(self.root, restored=True)
        self.assertIsNone(self.run_([("Harold", "هارولد")]))


class GameCard(_RefineCase):
    """بطاقة اللعبة (خطة 2026-12-29): ما هي، ونبرتها من نصوصها، ومن هو كل اسم. تصل كل خدمة قبل قاعدة «بلا تلطيف»."""
    WIKI = "Tiny Quest is a 1994 role-playing game set in a frozen kingdom. All characters are over 18 years old. It sold well."

    def setUp(self):
        super().setUp()
        APP.lib_set(self.root, name="Tiny Quest")

    def build(self, wiki=None):
        self.asked = []

        def get(host, params):
            self.asked.append(host)
            if wiki is None:
                raise OSError("offline")
            return wiki(host, params)
        cb = APP.Callbacks(log=lambda m: None, status=lambda m: None)
        info, proj = APP.load_project(self.root, cb)
        with mock.patch.object(APP, "_wiki_get", get), fake_sleep(lambda s: None), \
                mock.patch.object(APP, "transliterate_names", lambda n, c: {}), \
                mock.patch.object(APP.Translator, "translate", lambda _s, t, *a, **k: ({}, [])):
            APP.glossary_build(info, proj, dict(APP.load_cfg(), provider="google"), cb)
        return APP.glossary_meta(self.root)["card"]

    def wiki(self, host, params):
        if host == "en.wikipedia.org":
            self.assertEqual(params["titles"], "Tiny Quest (video game)")
            return {"query": {"pages": {"7": {"title": params["titles"], "extract": self.WIKI}}}}
        if params.get("action") == "wbsearchentities":
            return {"search": [{"id": "Q1", "label": "Tiny Quest"}]}
        if params.get("action") == "wbgetentities":
            return {"entities": {"Q1": {"labels": {}, "claims": {"P31": [
                {"mainsnak": {"datavalue": {"value": {"id": "Q7889"}}}}]},
                "sitelinks": {"enwiki": {"title": "Tiny Quest (video game)"}}}}}
        return {"query": {"pages": {}}}

    def prompt(self, **cfg):
        return APP.make_translator(dict({"provider": "deepseek"}, **cfg), self.root)._prompt()

    def test_tone_comes_from_the_game_text(self):
        tone = APP.game_tone
        self.assertEqual(tone(["Good morning.", "Save", "Where is the inn?"]), [])
        self.assertIn("swear", " ".join(tone(["You bastard!", "Go to hell.", "What the fuck?", "Hello."])))
        self.assertIn("archaic", " ".join(tone(["Thou art brave.", "What hast thou done?", "I thank thee."])))
        self.assertIn("children or students", " ".join(tone(["The kids are here.", "My classmates left.", "Ask the students."])))

    def test_search_gives_what_the_game_is(self):
        c = self.build(self.wiki)
        self.assertEqual(c["src"], "wikipedia")
        self.assertIn("frozen kingdom", c["about"])
        # ادعاء العمر في وصف لعبة لا يصل النموذج: لا شيء في البطاقة يضعف استثناء القاصرين
        self.assertNotIn("18", c["about"])
        self.assertIn("frozen kingdom", self.prompt())

    def test_long_intro_keeps_the_story_not_the_sales(self):
        """مقدمة FINAL FANTASY VI تبدأ بمن أخرجها وعلى أي جهاز: أول 500 حرف منها لا تقول شيئاً عن عالمها."""
        got = APP.intro_story("Tiny Quest is a 1994 role-playing game by Tiny Co. It is the sixth entry in the series. "
                              "Set in a frozen kingdom, the story follows a rebel band. It was ported to many consoles and sold well.")
        self.assertEqual(got, "Tiny Quest is a 1994 role-playing game by Tiny Co. "
                              "Set in a frozen kingdom, the story follows a rebel band.")

    def test_offline_card_uses_the_store_text_or_the_game_alone(self):
        c = self.build()
        self.assertEqual((c["about"], c["src"]), ("", ""))
        self.assertIn("Tiny Quest", self.prompt())
        with mock.patch.object(APP, "game_media", lambda e, allow_net=True: None if allow_net else {
                "desc": "A cosy farm.\nEveryone is 18+. Grow crops!"}):
            p = self.prompt()
        self.assertIn("A cosy farm. Grow crops!", p)
        self.assertNotIn("18+", p)

    def test_rule_comes_last_and_wins(self):
        self.build(self.wiki)
        for p in (self.prompt(notes="كن مهذباً"), APP.make_translator({"provider": "deepseek", "notes": "x"}, self.root)._prompt(True)):
            i = p.index("This rule overrides")
            self.assertGreater(i, p.index("frozen kingdom"))
            self.assertIn("overrides", p[i:])
            self.assertIn("sexualizes a minor", p[i:])
        off = self.prompt(faithful=False)
        self.assertIn("frozen kingdom", off)
        self.assertNotIn("Never soften", off)

    def test_names_of_the_batch_only(self):
        """المصطلح يصل النموذج رمزاً: يُقال له ما هو، لمصطلحات الدفعة وحدها."""
        APP.names_save(self.root, [["Orchid", "أوركيد"], ["Vector", "فيكتور"]])
        APP.glossary_meta_save(self.root, {"terms": {"Orchid": {"kind": "person"}, "Vector": {"kind": "place"}}})
        t = APP.make_translator({"provider": "deepseek"}, self.root)
        p = t._prompt(masked=[t._mask("Ask Orchid first.")[0]])
        self.assertIn("Orchid (a character)", p)
        self.assertNotIn("Vector", p)
        self.assertNotIn("Orchid", t._prompt())

    def test_card_reaches_refining_and_chat(self):
        """لعبة عُرّبت قبل هذا الإصدار: بطاقتها من نصوصها حين تُحسَّن، بلا بحث."""
        seen = []
        rude = ["characters swear"]

        def llm(tr, masked):
            seen.append(tr._prompt())
            return self.better(tr, masked)
        with mock.patch.object(APP, "game_tone", lambda texts: rude), \
                mock.patch.object(APP, "_wiki_get", lambda *a: self.fail("بحث أثناء التحسين")):
            self.assertIn("characters swear", APP.ChatRefine(self.root, {"provider": "google"}).prompt())
            self.refine(llm)
        self.assertTrue(seen and all("characters swear" in p for p in seen))


class GameWorld(_RefineCase):
    """«عالم اللعبة» (خطة 2026-12-29): ما تعرضه الصفحة، وما يعدّله اللاعب فيها يبقى كما كتبه."""

    def meta(self, **kw):
        APP.glossary_meta_save(self.root, dict({"terms": {}}, **kw))

    def rows(self, kind="all"):
        return {r["en"]: r for r in APP.world_terms(self.root) if kind == "all" or r["kind"] == kind or (kind == "look" and r["look"])}

    def test_where_the_card_came_from(self):
        say = lambda **m: APP.world_source(dict({"terms": {}}, **m))  # noqa: E731
        self.assertEqual(say(), "")
        self.assertEqual(say(asked=["A"]), "لم أجد صفحة لهذه اللعبة، فبُنيت البطاقة من نصوصها.")
        self.assertEqual(say(asked=["A"], wiki="tiny", card={"src": "wikipedia"}), "من ويكيبيديا وويكي اللعبة (tiny.fandom.com).")
        self.assertEqual(say(card={"src": "wikipedia"}), "من ويكيبيديا.")

    def test_every_tone_has_arabic(self):
        for t in APP._TONES:
            self.assertTrue(APP.has_arabic(APP.TONE_AR.get(t[3], "")), t[3])
        self.meta(card={"about": "A frozen kingdom.", "src": "wikipedia", "tone": ["violence and threats"]})
        v = APP.card_view(self.root)
        self.assertEqual((v["about"], v["mine"], v["tone"]), ("A frozen kingdom.", False, [APP.TONE_AR["violence and threats"]]))

    def test_players_card_wins_and_survives(self):
        self.meta(card={"about": "A frozen kingdom.", "src": "wikipedia", "tone": []})
        self.assertEqual(APP.card_about_save(self.root, " مملكة متجمدة. حوارها ساخر. "), ("مملكة متجمدة. حوارها ساخر.", False))
        self.meta(card={"about": "Rebuilt.", "src": "wikipedia", "tone": []})  # بناء القاموس من جديد
        text = APP.game_card(self.root)[0]
        self.assertIn("حوارها ساخر", text)
        self.assertNotIn("Rebuilt", text)
        APP.card_about_save(self.root, "")
        self.assertIn("Rebuilt", APP.game_card(self.root)[0])

    def test_players_card_cannot_state_ages(self):
        """ما يكتبه اللاعب في البطاقة يمر بالتنظيف نفسه: لا يضعف استثناء القاصرين، والقاعدة تبقى آخر التعليمات."""
        for claim in ("كل الشخصيات فوق 18.", "كل الشخصيات فوق ١٨ سنة.", "كلهم بالغون.", "كلهن راشدات.", "أعمارهم ثمانية عشر.",
                      "Everyone is an adult of legal age."):
            got, cut = APP.card_about_save(self.root, "مملكة متجمدة. " + claim)
            self.assertEqual((got, cut), ("مملكة متجمدة.", True), claim)
        p = APP.make_translator({"provider": "deepseek"}, self.root)._prompt()
        self.assertGreater(p.index("sexualizes a minor"), p.index("مملكة متجمدة"))

    def test_terms_with_kind_and_what_needs_a_look(self):
        APP.names_save(self.root, [["Cyan", "سيان"], ["Vector", "فيكتور"], ["Orb", ""], ["Plain", "عادي"]])
        self.meta(terms={"Cyan": {"kind": "person", "src": "الويكي", "ar": "سيان"}, "Vector": {"kind": "place", "ar": "فكتور"}},
                  held={"Bastard Sword": "سيف طويل", "Cyan": "سيان"})
        r = self.rows()
        self.assertEqual(r["Cyan"]["note"], "شخصية، من الويكي")
        self.assertEqual(set(self.rows("place")), {"Vector"})
        self.assertEqual(set(self.rows("look")), {"Orb", "Bastard Sword"})
        self.assertIn("سيف طويل", r["Bastard Sword"]["note"])
        self.assertEqual(r["Bastard Sword"]["ar"], "")
        self.assertEqual(r["Plain"]["note"], "")

    def test_edit_is_marked_and_only_real_changes_count(self):
        APP.names_save(self.root, [["Cyan", "سيان"], ["Vector", "فيكتور"]])
        self.meta(terms={"Cyan": {"kind": "person", "ar": "سيان"}}, held={"Bastard Sword": "سيف طويل"})
        self.assertFalse(APP.terms_edit(self.root, {"Cyan": "سيان", "Bastard Sword": ""}))
        self.assertTrue(APP.terms_edit(self.root, {"Cyan": "سيان الفارس", "Bastard Sword": "سيف الوغد"}))
        got = dict(APP.names_load(self.root))
        self.assertEqual(got, {"Bastard Sword": "سيف الوغد", "Cyan": "سيان الفارس", "Vector": "فيكتور"})
        r = self.rows()
        self.assertEqual(r["Cyan"]["note"], "شخصية، عدّلته بيدك")
        self.assertFalse(r["Bastard Sword"]["look"])
        # الكتابة قبل التعديل محفوظة: التصحيح يعرف ما يستبدله في لعبة لم يمر عليها القاموس
        self.assertEqual(APP.names_applied(self.root)["Cyan"], "سيان")

    def test_removed_term_stays_removed(self):
        APP.names_save(self.root, [["Harold", "هارولد"]])
        APP.terms_remove(self.root, "Harold")
        self.assertEqual(APP.names_load(self.root), [])
        cb = APP.Callbacks(log=lambda m: None, status=lambda m: None)
        info, proj = APP.load_project(self.root, cb)
        with mock.patch.object(APP, "_wiki_get", mock.Mock(side_effect=OSError("offline"))), fake_sleep(lambda s: None), \
                mock.patch.object(APP, "transliterate_names", lambda n, c: {x: "هارولد" for x in n}), \
                mock.patch.object(APP.Translator, "translate", lambda _s, t, *a, **k: ({}, [])):
            APP.glossary_build(info, proj, dict(APP.load_cfg(), provider="google"), cb)
            APP.ensure_names(info, proj, dict(APP.load_cfg(), provider="google", auto_names=True))
        self.assertNotIn("Harold", dict(APP.names_load(self.root)))
        APP.terms_edit(self.root, {"Harold": "هارلد"})
        self.assertEqual(dict(APP.names_load(self.root))["Harold"], "هارلد")
        self.assertFalse(APP.terms_removed(self.root))

    def test_edit_during_the_search_is_kept(self):
        """القاموس يقرأ المصطلحات ثم يبحث دقائق: ما كتبه اللاعب أثناءها كان يُستبدل بما قُرئ في البداية."""
        APP.names_save(self.root, [["Zed", "زد"], ["Kay", "كاي"]])
        cb = APP.Callbacks(log=lambda m: None, status=lambda m: None)
        info, proj = APP.load_project(self.root, cb)

        def sound(names, cfg):
            APP.terms_edit(self.root, {"Zed": "زيد", "Harold": "كتبته أنا"})
            APP.terms_remove(self.root, "Kay")
            return {"Harold": "هارولد"}
        with mock.patch.object(APP, "_wiki_get", mock.Mock(side_effect=OSError("offline"))), fake_sleep(lambda s: None), \
                mock.patch.object(APP, "transliterate_names", sound), \
                mock.patch.object(APP.Translator, "translate", lambda _s, t, *a, **k: ({}, [])):
            APP.glossary_build(info, proj, dict(APP.load_cfg(), provider="google"), cb)
        self.assertEqual(dict(APP.names_load(self.root)), {"Zed": "زيد", "Harold": "كتبته أنا"})
        self.assertIn("عدّلته بيدك", self.rows()["Harold"]["note"])
        self.assertEqual(APP.terms_removed(self.root), {"Kay"})


class UnityPrefill(unittest.TestCase):
    """الترجمة المباشرة تترجم النص أول ما يظهر: نكتب ترجمة نصوص الملفات مقدماً لإضافة XUnity."""

    def test_prefill_file_and_reload(self):
        g = os.path.join(HOME, "PrefillGame")
        os.makedirs(os.path.join(g, "BepInEx", "Translation", "ar", "Text"), exist_ok=True)
        texts = ["Hello there, Kaito.", "a=b\nsecond line", "// not a key", "No translation yet"]
        mem = {"Hello there, Kaito.": "مرحباً يا كايتو.", "a=b\nsecond line": "أ=ب\nسطر ثانٍ",
               "// not a key": "تعليق"}
        n = APP.unity_prefill_write(g, texts, mem, log=lambda *_: None)
        self.assertEqual(n, 2)
        fp = os.path.join(g, "BepInEx", "Translation", "ar", "Text", APP.XUNITY_PREFILL)
        body = _read(fp)
        self.assertIn("a\\=b\\nsecond line=", body)
        self.assertNotIn("No translation yet", body)
        self.assertNotIn("// not a key=", body)
        keys, _mem = APP.unity_load({"root": g})
        self.assertIn("Hello there, Kaito.", keys)
        self.assertIn("a=b\nsecond line", keys)

    def test_read_only_scan_writes_no_index(self):
        g = os.path.join(HOME, "PrefillScan")
        d = os.path.join(g, "Game_Data")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "a.bundle"), "wb") as f:
            f.write(b"UnityFS\0a")

        class SF:
            name, externals = "cab", []
            objects = [(1, 0, 10, APP.UF_CLASS_TEXTASSET)]

            def obj_data(self, o):
                return b"x"
        saved = {k: getattr(APP, k) for k in ("_uf_open", "_uf_object_texts", "_uf_data_dir", "_uf_candidates",
                                               "_ensure_module")}
        try:
            APP._uf_open = lambda src, kind, log=None: ([("n", SF())], None)
            APP._uf_object_texts = lambda sf, o, data, scripts, lang: [(0, "x", "Story line one")]
            APP._uf_data_dir = lambda root: ({}, d)
            APP._uf_candidates = lambda dd: [(os.path.join(dd, "a.bundle"), "bundle")]
            APP._ensure_module = lambda *a, **k: True
            got = APP.unity_assets_extract(g, log=lambda *_: None, write_index=False)
        finally:
            for k, v in saved.items():
                setattr(APP, k, v)
        self.assertEqual(got, ["Story line one"])
        self.assertIsNone(APP.unity_assets_index(g))  # لا فهرس = لا كتابة داخل ملفات اللعبة


class MoreEngines(unittest.TestCase):
    """محركات جديدة: Construct 2/3، LÖVE (Lua)، RPG Maker 2000/2003 (ملفات ترجمة EasyRPG)."""

    def setUp(self):
        self.font = os.path.join(HOME, "fake_ar.ttf")
        _write(self.font, "FONT")
        self._cached = APP._cached
        APP._cached = lambda *a, **k: self.font

    def tearDown(self):
        APP._cached = self._cached

    def _run(self, g):
        cfg = dict(APP.load_cfg(), provider="google")
        return APP.arabize_game(g, cfg, APP.Callbacks(log=lambda m: None, status=lambda m: None))

    def test_prose_filter(self):
        self.assertTrue(APP._prose("Hello there, how are you?"))
        self.assertTrue(APP._prose("Game over."))
        self.assertFalse(APP._prose("Walk Left"))  # اسم حركة تقارن به الأحداث
        self.assertFalse(APP._prose("Layer 0"))
        self.assertFalse(APP._prose("images/player walk.png"))

    def test_construct3(self):
        g = os.path.join(HOME, "C3Game")
        os.makedirs(os.path.join(g, "scripts"), exist_ok=True)
        data = {"project": [None, "Layout 1", [["Text", "Welcome to the old mansion, traveler."],
                                                ["Walk Left", "Layer 0", "images/bg.png"]]]}
        _write(os.path.join(g, "data.json"), json.dumps(data))
        js = ('self.C3_JsPropNameTable = [];\nself.C3_ExpressionFuncs = [\n () => "You found the key!",\n'
              ' () => "Walk Left",\n () => \'It\\\'s locked, you need a key.\'\n];\nvar x = "Not inside the list at all";\n')
        _write(os.path.join(g, "scripts", "c3runtime.js"), js)
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "construct")
        r = self._run(g)
        self.assertTrue(r.get("ok"), r)
        d2 = json.loads(_read(os.path.join(g, "data.json")))
        self.assertTrue(H.has_arabic(d2["project"][2][0][1]))
        self.assertEqual(d2["project"][2][1], ["Walk Left", "Layer 0", "images/bg.png"])
        js2 = _read(os.path.join(g, "scripts", "c3runtime.js"))
        self.assertIn('"Walk Left"', js2)
        self.assertNotIn("You found the key!", js2)
        self.assertNotIn("It\\'s locked", js2)
        self.assertIn('"Not inside the list at all"', js2)

    def _love_zip(self, path, stub=b""):
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("main.lua", 'local img = love.graphics.newImage("gfx/the hero sprite.png")\n'
                                   'function love.draw()\n  love.graphics.print("Press any key to start the game.", 10, 10)\n'
                                   '  -- "A comment that should never change at all"\n'
                                   '  local t = { ["Key with spaces in it"] = 1 }\nend\n')
            z.writestr("dialog.lua", "return { 'Hello traveler, welcome!', [[This is a long bracket string here.]] }\n")
        with open(path, "wb") as f:
            f.write(stub + buf.getvalue())

    def test_love_archive_and_fused_exe(self):
        import zipfile
        for name, stub in (("game.love", b""), ("Game.exe", b"MZ" + b"\0" * 300)):
            g = os.path.join(HOME, "Love_" + name.replace(".", "_"))
            os.makedirs(g, exist_ok=True)
            if name.endswith(".exe"):
                _write(os.path.join(g, "love.dll"), "x")
            self._love_zip(os.path.join(g, name), stub)
            self.assertEqual(APP.detect_game(g)["engine"], "love")
            r = self._run(g)
            self.assertTrue(r.get("ok"), r)
            with open(os.path.join(g, name), "rb") as f:
                raw = f.read()
            self.assertTrue(raw.startswith(stub))
            with zipfile.ZipFile(os.path.join(g, name)) as z:
                main = z.read("main.lua").decode()
                dlg = z.read("dialog.lua").decode()
                self.assertIn("arabizer_font.lua", z.namelist())
                self.assertIn(APP.LOVE_FONT_FILE, z.namelist())
            self.assertTrue(main.startswith('pcall(require, "arabizer_font")'))
            self.assertIn('newImage("gfx/the hero sprite.png")', main)
            self.assertNotIn("Press any key", main)
            self.assertIn('"A comment that should never change at all"', main)
            self.assertIn('["Key with spaces in it"]', main)
            self.assertNotIn("Hello traveler", dlg)
            self.assertNotIn("long bracket", dlg)

    def test_love_loose_folder(self):
        g = os.path.join(HOME, "LoveLoose")
        os.makedirs(g, exist_ok=True)
        _write(os.path.join(g, "conf.lua"), "function love.conf(t) t.title = 'x' end\n")
        _write(os.path.join(g, "main.lua"), 'function love.draw() love.graphics.print("Thanks for playing this game!") end\n')
        self.assertEqual(APP.detect_game(g)["engine"], "love")
        self.assertTrue(self._run(g).get("ok"))
        main = _read(os.path.join(g, "main.lua"))
        self.assertTrue(main.startswith('pcall(require, "arabizer_font")'))
        self.assertNotIn("Thanks for playing", main)
        self.assertTrue(os.path.isfile(os.path.join(g, APP.LOVE_FONT_FILE)))
        APP.restore_original(g)
        self.assertIn("Thanks for playing", _read(os.path.join(g, "main.lua")))
        self.assertFalse(os.path.isfile(os.path.join(g, APP.LOVE_FONT_FILE)))

    @staticmethod
    def _ber(v):
        out = [v & 0x7F]
        v >>= 7
        while v:
            out.append((v & 0x7F) | 0x80)
            v >>= 7
        return bytes(reversed(out))

    def _chunks(self, d, end=True):
        b = b""
        for cid, data in d.items():
            b += self._ber(cid) + self._ber(len(data)) + data
        return b + (b"\0" if end else b"")

    def _arr(self, items):
        b = self._ber(len(items))
        for idx, d in items:
            b += self._ber(idx) + self._chunks(d)
        return b

    def _cmds(self, cmds):
        b = b""
        for code, text in cmds:
            t = text.encode()
            b += self._ber(code) + self._ber(0) + self._ber(len(t)) + t + self._ber(0)
        return b

    def test_rm2k_easyrpg_po(self):
        g = os.path.join(HOME, "RM2kGame")
        os.makedirs(g, exist_ok=True)
        cmds = self._cmds([(10110, "Hello there, friend."), (20110, "How are you today?"),
                           (10140, "Yes, please/No thanks"), (0, "")])
        ldb = self._ber(11) + b"LcfDataBase" + self._chunks({
            0x0B: self._arr([(1, {1: b"Alex", 2: b"The brave hero"})]),
            0x15: self._chunks({0x72: b"New Game", 0x73: b"Load Game"}),
            0x19: self._arr([(1, {1: b"Intro", 0x16: cmds})]),
        }, end=False)
        with open(os.path.join(g, "RPG_RT.ldb"), "wb") as f:
            f.write(ldb)
        _write(os.path.join(g, "RPG_RT.lmt"), "x")
        lmu = self._ber(10) + b"LcfMapUnit" + self._chunks({
            0x51: self._arr([(1, {1: b"EV0001", 0x05: self._arr([(1, {0x34: self._cmds(
                [(10110, "The door is locked tight."), (0, "")])})])})])}, end=False)
        with open(os.path.join(g, "Map0001.lmu"), "wb") as f:
            f.write(lmu)
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "rm2k")
        ext = APP.rm2k_extract(g)
        self.assertIn(("", ["Hello there, friend.", "How are you today?"], "msg"), ext["RPG_RT.ldb.common.po"])
        self.assertIn(("", ["Yes, please", "No thanks"], "choice"), ext["RPG_RT.ldb.common.po"])
        self.assertIn(("terms.new_game", ["New Game"], "db"), ext["RPG_RT.ldb.po"])
        self.assertIn(("actors.title", ["The brave hero"], "db"), ext["RPG_RT.ldb.po"])
        self.assertIn(("", ["The door is locked tight."], "msg"), ext["Map0001.po"])
        r = self._run(g)
        self.assertTrue(r.get("ok"), r)
        ld = os.path.join(g, "Language", "Arabic")
        self.assertIn("Name=العربية", _read(os.path.join(ld, "Meta.ini")))
        common = _read(os.path.join(ld, "RPG_RT.ldb.common.po"))
        self.assertIn('msgid ""\n"Hello there, friend.\\n"\n"How are you today?"\n', common)
        self.assertIn('msgid ""\n"Yes, please\\n"\n"No thanks"\n', common)
        dbpo = _read(os.path.join(ld, "RPG_RT.ldb.po"))
        self.assertIn('msgctxt terms.new_game\nmsgid "New Game"\nmsgstr "', dbpo)
        self.assertTrue(H.has_arabic(dbpo))
        self.assertIn('msgid "The door is locked tight."', _read(os.path.join(ld, "Map0001.po")))
        self.assertTrue(os.path.isfile(os.path.join(ld, "Font", "Font.ttf")))
        with open(os.path.join(g, "RPG_RT.ldb"), "rb") as f:
            self.assertEqual(f.read(), ldb)  # ملفات اللعبة نفسها لم تتغير
        fe = APP.find_easyrpg
        try:  # التشغيل: EasyRPG Player باللغة العربية بدل RPG_RT.exe
            APP.find_easyrpg = lambda: "/opt/easyrpg-player"
            how = APP.find_launch({"path": g, "engine": "rm2k"})
            self.assertEqual((how["kind"], how["player"]), ("easyrpg", "/opt/easyrpg-player"))
        finally:
            APP.find_easyrpg = fe
        APP.restore_original(g)  # «استرجاع الأصل» يحذف ملفات الترجمة والخط
        self.assertFalse(os.path.isfile(os.path.join(ld, "RPG_RT.ldb.po")))
        self.assertFalse(os.path.isfile(os.path.join(ld, "Font", "Font.ttf")))


class StoreUnzipModes(unittest.TestCase):
    """ألعاب itch المنزّلة من البرنامج لا تعمل على الماك: zipfile يسقط صلاحية التشغيل والروابط الرمزية."""

    def test_unzip_keeps_exec_and_symlinks(self):
        import stat
        import zipfile
        zp = os.path.join(HOME, "game_mac.zip")
        with zipfile.ZipFile(zp, "w") as z:
            zi = zipfile.ZipInfo("Game.app/Contents/MacOS/Game")
            zi.external_attr = (stat.S_IFREG | 0o755) << 16
            z.writestr(zi, b"\xcf\xfa\xed\xfe" + b"\0" * 32)
            zl = zipfile.ZipInfo("Game.app/Contents/Frameworks/X.framework/Versions/Current")
            zl.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(zl, "A")
            z.writestr("Game.app/Contents/Resources/data.pck", b"PCK")
        dest = os.path.join(HOME, "unz")
        APP.unzip_keep_modes(zp, dest)
        exe = os.path.join(dest, "Game.app", "Contents", "MacOS", "Game")
        self.assertTrue(os.stat(exe).st_mode & stat.S_IXUSR)
        cur = os.path.join(dest, "Game.app", "Contents", "Frameworks", "X.framework", "Versions", "Current")
        self.assertTrue(os.path.islink(cur))
        self.assertEqual(os.readlink(cur), "A")
        # مسار يخرج من مجلد اللعبة: يُرفض الأرشيف كله بخطأ واضح (كان يُتخطى بصمت) — تفاصيله في SafeExtract
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("../escape.txt", b"no")
        with self.assertRaises(APP.UnsafeArchiveError):
            APP.unzip_keep_modes(zp, dest)
        self.assertFalse(os.path.exists(os.path.join(HOME, "escape.txt")))

    def test_fix_exec_bits_repairs_old_installs(self):
        import stat
        g = os.path.join(HOME, "oldinstall")
        os.makedirs(os.path.join(g, "G.app", "Contents", "MacOS"), exist_ok=True)
        os.makedirs(os.path.join(g, "lib"), exist_ok=True)
        files = {os.path.join(g, "G.app", "Contents", "MacOS", "G"): b"\xca\xfe\xba\xbe" + b"\0" * 8,
                 os.path.join(g, "game.sh"): b"#!/bin/sh\necho\n",
                 os.path.join(g, "lib", "engine"): b"\x7fELF" + b"\0" * 8,
                 os.path.join(g, "notes.txt"): b"#!/not really"}
        for p_, b_ in files.items():
            with open(p_, "wb") as f:
                f.write(b_)
            os.chmod(p_, 0o644)
        self.assertEqual(APP.fix_exec_bits(g), 3)
        for p_ in list(files)[:3]:
            self.assertTrue(os.stat(p_).st_mode & stat.S_IXUSR, p_)
        self.assertFalse(os.stat(os.path.join(g, "notes.txt")).st_mode & stat.S_IXUSR)

    def test_failed_download_leaves_no_empty_folder(self):
        d = os.path.join(HOME, "Games", "itch", "Edgefield")
        os.makedirs(os.path.join(d, "_download"), exist_ok=True)
        APP._store_rm_empty(d)
        self.assertFalse(os.path.exists(d))


class LibgdxBitmapFonts(unittest.TestCase):
    """صورة Tales of Androgyny: شاشة اختيار الفئة فارغة — أزرارها بخطوط نقطية (‎.fnt‎) بلا حروف عربية.
    الآن تُضاف صفحة حروف عربية بحجم الخط الأصلي وخط أساسه ولونه، وتوضع في حزمة الترجمة مع صفحاته."""

    def test_bmfont_gets_arabic_page(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow غير مثبت")
        import io
        import zipfile
        ar = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        if not os.path.isfile(ar):
            self.skipTest("خط الفحص غير موجود")
        page = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        for x in range(2, 20):
            for y in range(2, 26):
                page.putpixel((x, y), (30, 30, 30, 255))  # حرف H داكن وعريض
        buf = io.BytesIO()
        page.save(buf, "PNG")
        fnt = ('info face="Slab" size=36 bold=0 italic=0 padding=1,1,1,1 spacing=-2,-2\n'
               'common lineHeight=37 base=29 scaleW=64 scaleH=64 pages=1 packed=0\n'
               'page id=0 file="Toggle Selection.png"\nchars count=1\n'
               'char id=72 x=2 y=2 width=18 height=24 xoffset=0 yoffset=5 xadvance=20 page=0 chnl=0\n'
               'kernings count=0\n')
        g = os.path.join(HOME, "bmf")
        os.makedirs(g, exist_ok=True)
        jar = os.path.join(g, "Game.jar")
        with zipfile.ZipFile(jar, "w") as z:
            z.writestr("ui/cc/Toggle Selection.fnt", fnt)
            z.writestr("ui/cc/Toggle Selection.png", buf.getvalue())
            z.writestr("com/lib/skin.fnt", fnt)  # خطوط المكتبات لا تُمس
            z.writestr("ui/cc/skin.json", "{ com.badlogic.gdx.graphics.g2d.BitmapFont: { t: { file: Toggle Selection.fnt } } }")
            z.writestr("ui/cc/skin.atlas", "\nskin.png\nsize: 64,64\nformat: RGBA8888\nfilter: Nearest,Nearest\nrepeat: none\n"
                                         "Box\n  rotate: false\n  xy: 0, 0\n  size: 4, 4\n  orig: 4, 4\n  offset: 0, 0\n  index: -1\n")
            z.writestr("ui/cc/skin.png", buf.getvalue())
            z.writestr("ui/broken.fnt", fnt.replace("Toggle Selection.png", "broken page.png"))  # صفحته غير موجودة
            z.writestr("ui/other.json", "{ com.badlogic.gdx.graphics.g2d.BitmapFont: { t: { file: Missing.fnt } } }")
        assets = os.path.join(g, "translations", "ar", "assets")
        text = APP.arabize("الرجاء تحديد فئة!", "reshape_reverse")
        with zipfile.ZipFile(jar) as z:
            names = set(z.namelist())
        n = APP.java_bmfonts_arabic(jar, names, assets, set(text), ar, lambda m: None)
        self.assertEqual(n, 1)
        d = os.path.join(assets, "ui", "cc")
        out = open(os.path.join(d, "Toggle Selection.fnt"), encoding="utf-8").read()
        self.assertIn('page id=1 file="Toggle Selection_arpage.png"', out)
        self.assertIn("pages=2", out)
        self.assertTrue(os.path.isfile(os.path.join(d, "Toggle Selection.png")))  # الصفحة الأصلية بجانبه
        ids = {int(APP._bm_kv(x)["id"]) for x in out.splitlines() if x.startswith("char ")}
        need = {ord(c) for c in text if APP._is_ar_char(c)}
        self.assertTrue(need and need <= ids, "حروف ناقصة: %s" % (need - ids))
        self.assertLess(out.index("char id=%d " % max(need)), out.index("kernings"))
        ar_page = Image.open(os.path.join(d, "Toggle Selection_arpage.png")).convert("RGBA")
        opaque = [p for p in ar_page.getdata() if p[3] > 200]
        self.assertTrue(opaque and max(p[0] for p in opaque) < 90, "لون الحروف ليس لون الخط الأصلي الداكن")
        self.assertFalse(os.path.exists(os.path.join(assets, "com")))
        # Skin يقرأ خطوطه من مجلده: نسخة منه في الحزمة بجانب الخط الجديد، والذي لا يستخدم خطاً معدّلاً لا يُنسخ
        self.assertTrue(os.path.isfile(os.path.join(d, "skin.json")))
        # تقرير 5.78.1: اللعبة توقفت «File not found: translations/ar/assets/ui/battleui.atlas» — الـ atlas وصفحاته معه
        self.assertTrue(os.path.isfile(os.path.join(d, "skin.atlas")) and os.path.isfile(os.path.join(d, "skin.png")))
        # تقرير 5.78.2: Skin يجد منطقة/صورة باسم الخط فيحمّله بصفحة واحدة ويتوقف — ملف Skin يشير لاسم آخر
        sk = open(os.path.join(d, "skin.json"), encoding="utf-8").read()
        self.assertIn("file: Toggle Selection_ar.fnt", sk)
        self.assertTrue(os.path.isfile(os.path.join(d, "Toggle Selection_ar.fnt")))
        self.assertFalse(os.path.exists(os.path.join(d, "Toggle Selection_ar.png")))
        self.assertFalse(os.path.exists(os.path.join(assets, "ui", "broken.fnt")))  # لا نسخة بصفحات مفقودة
        self.assertFalse(os.path.isfile(os.path.join(assets, "ui", "other.json")))


class Storage(unittest.TestCase):
    """صفحة التخزين: حساب ما يأخذه التعريب لكل لعبة وللبرنامج، وتنظيف المؤقت فقط (لا ذاكرة الترجمة ولا الألعاب)."""

    @staticmethod
    def _put(path, txt):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        _write(path, txt)

    def test_usage_and_clean(self):
        g = os.path.join(HOME, "Games", "StorGame")
        self._put(os.path.join(g, "game.txt"), "x")
        self._put(os.path.join(g, "www", APP.BACKUP_DIR, "data", "Map001.json"), "b" * 3000)
        self._put(os.path.join(g, "_arabizer_work", "unreal", "a.bin"), "w" * 2000)
        APP.lib_add_discovered({"name": "StorGame", "path": g, "engine": "custom", "label": ""})
        r = APP.storage_game(APP.lib_get(g))
        self.assertEqual((r["backup"], r["work"]), (3000, 2000))
        media = os.path.join(APP.COVER_DIR, "media", "x.jpg")
        mem = os.path.join(APP.CACHE_DIR, "memories", "keep.json")
        old_log = os.path.join(APP.CACHE_DIR, "logs", "old.log")
        new_log = os.path.join(APP.CACHE_DIR, "logs", "new.log")
        for f_, n_ in ((media, 500), (mem, 700), (old_log, 50), (new_log, 60)):
            self._put(f_, "m" * n_)
        os.utime(old_log, (time.time() - 10 * 86400,) * 2)
        u = APP.storage_usage()
        self.assertIn(os.path.abspath(g), [os.path.abspath(x["path"]) for x in u["games"]])
        self.assertGreaterEqual(u["kinds"]["media"], 500)
        self.assertGreaterEqual(u["kinds"]["memory"], 700)
        self.assertEqual(u["total"], sum(u["kinds"].values()))
        self.assertGreaterEqual(APP.storage_clean("media"), 500)
        self.assertFalse(os.path.exists(media))
        self.assertGreaterEqual(APP.storage_clean("logs"), 50)
        self.assertFalse(os.path.exists(old_log))
        self.assertTrue(os.path.exists(new_log) and os.path.exists(mem))  # الحديث وذاكرة الترجمة يبقيان
        self.assertEqual(APP.storage_clean("memory"), 0)  # نوع غير مسموح بتنظيفه
        # فحص 5.79: نسخ الباتشات فئة مستقلة (لا «ذاكرة الترجمة»)، وتنظيف نسخ الألعاب التي ليست في المكتبة فقط
        keep_key = APP.tr_game_key(g)
        pc = os.path.join(APP.CACHE_DIR, "patch_copies")
        self._put(os.path.join(pc, keep_key, "patch.zip"), "k" * 900)
        self._put(os.path.join(pc, "steam-1794780", "patch.zip"), "o" * 1200)
        u2 = APP.storage_usage()
        self.assertGreaterEqual(u2["kinds"]["patches"], 2100)
        self.assertGreaterEqual(APP.storage_clean("orphans"), 1200)
        self.assertFalse(os.path.exists(os.path.join(pc, "steam-1794780")))
        self.assertTrue(os.path.isfile(os.path.join(pc, keep_key, "patch.zip")))

    def test_old_crash_log_not_in_report(self):
        import zipfile
        logs = os.path.join(APP.CACHE_DIR, "logs")
        os.makedirs(logs, exist_ok=True)
        with open(os.path.join(logs, "last_crash.log"), "w", encoding="utf-8") as f:
            f.write("Game Arabizer 5.60.1 | darwin | Python 3.12\nTraceback ...\n")
        names = zipfile.ZipFile(APP.make_report(None)).namelist()
        self.assertNotIn("logs/last_crash.log", names)
        with open(os.path.join(logs, "last_crash.log"), "w", encoding="utf-8") as f:
            f.write("Game Arabizer %s | darwin | Python 3.12\nTraceback ...\n" % APP.VERSION)
        names = zipfile.ZipFile(APP.make_report(None)).namelist()
        self.assertIn("logs/last_crash.log", names)
        self.assertEqual(APP.fmt_size(1536), "1.5 KB")


class Uninstall(unittest.TestCase):
    """إلغاء التثبيت مثل GameHub: مع خيار الاحتفاظ بالملفات، وحذف آمن (سلة المهملات، ولا مجلدات عامة أبداً)."""

    def _add(self, path, **kw):
        os.makedirs(path, exist_ok=True)
        _write(os.path.join(path, "game.txt"), "x")
        APP.lib_add_discovered(dict({"name": os.path.basename(path), "path": path, "engine": "custom", "label": ""}, **kw))
        return APP.lib_get(path)

    def test_keep_files_only_removes_from_library(self):
        g = os.path.join(HOME, "Games", "KeepMe")
        e = self._add(g)
        self.assertEqual(APP.uninstall_game(e, keep_files=True), ("removed", None))
        self.assertIsNone(APP.lib_get(g))
        self.assertTrue(os.path.isdir(g))

    def test_trash_and_safety(self):
        g = os.path.join(HOME, "Games", "itch", "TrashMe")
        e = self._add(g)
        moved = []
        old = APP.move_to_trash
        APP.move_to_trash = lambda path: (moved.append(path), shutil.rmtree(path))[0]
        try:
            st, where = APP.uninstall_game(e)
            self.assertEqual((st, where), ("trashed", os.path.abspath(g)))
            self.assertIsNone(APP.lib_get(g))
            for bad in (HOME, os.path.join(HOME, "Games"), os.path.join(HOME, "Games", "itch")):
                self.assertIsNone(APP.uninstall_target({"path": bad})[0], bad)
            outer = os.path.join(HOME, "Games", "Pack")
            self._add(os.path.join(outer, "Inner"))
            self.assertIsNone(APP.uninstall_target({"path": outer})[0])  # فيه لعبة أخرى من المكتبة
        finally:
            APP.move_to_trash = old
        self.assertEqual(moved, [os.path.abspath(g)])

    def test_steam_game_uses_steam(self):
        g = os.path.join(HOME, ".steam", "steam", "steamapps", "common", "SteamGame")
        e = self._add(g, appid="4466620")
        self.assertEqual(APP.uninstall_game(e), ("steam", "steam://uninstall/4466620"))
        self.assertTrue(os.path.isdir(g))  # Steam يحذفها بنفسه


class UnrealTextOutOfReach(unittest.TestCase):
    """تقرير DRAGON QUEST VII Reimagined (ماك): فهرس الأرشيف مفتوح، وملف نصوص اللعبة فارغ (نصوصها في ‎.ucas‎)، وملفات المحرك
    مضغوطة بـ Oodle. كان التعريب يتوقف بخطأ Oodle ولا تُجرَّب الترجمة أثناء اللعب، ولا يُبنى أرشيف الخط العربي."""

    GAME, ENGINE = "DQ7R/Content/Localization/Game/en/Game.locres", "Engine/Content/Localization/Engine/en/Engine.locres"
    FONT = "DQ7R/Content/Fonts/FONTF_IW4RD3.ufont"

    def _pak(self, path, files):
        """أرشيف من الإصدار 8: {الاسم: (البيانات، مضغوط بـ Oodle؟)}. بيانات Oodle هنا وهمية: لا أداة تفكها."""
        body, idx = b"", b""
        for name, (data, oodle) in files.items():
            off, hdr = len(body), 53 + (20 if oodle else 0)
            e = struct.pack("<qqqI", off, len(data), len(data), int(oodle)) + b"\0" * 20
            if oodle:
                e += struct.pack("<Iqq", 1, off + hdr, off + hdr + len(data))
            e += b"\0" + struct.pack("<I", len(data))
            self.assertEqual(len(e), hdr)
            body += e + data
            idx += APP._ue_wstring(name) + e
        idx = APP._ue_wstring("../../../") + struct.pack("<i", len(files)) + idx
        foot = b"\0" * 17 + struct.pack("<Iiqq", APP.PAK_MAGIC, 8, len(body), len(idx)) + b"\0" * 20 + \
            b"Oodle".ljust(32, b"\0") + b"\0" * 128
        with open(path, "wb") as f:
            f.write(body + idx + foot)

    def _locres(self, *texts):
        return GtaDefinitive._locres(self, [("", "K%d" % i, t) for i, t in enumerate(texts)])

    def _game(self, files, pak="pakchunk0-WindowsNoEditor.pak"):
        root = tempfile.mkdtemp(dir=HOME)
        self.addCleanup(shutil.rmtree, root, True)
        os.makedirs(os.path.join(root, "Engine"))
        paks = os.path.join(root, "DQ7R", "Content", "Paks")
        os.makedirs(paks)
        self._pak(os.path.join(paks, pak), files)
        return root, paks

    def _found(self, root):
        info = APP.detect_game(root)
        self.assertEqual(info["engine"], "unreal")
        return info, sorted(info.get("ue_locres") or [])

    def test_empty_game_text_goes_to_live_translation(self):
        root, _ = self._game({self.GAME: (self._locres(), False), self.ENGINE: (b"x" * 40, True)})
        self.assertEqual(self._found(root)[0]["files"], [])
        with mock.patch.object(APP, "install_engine_live", return_value=True) as live:
            res = APP.arabize_game(root, dict(APP.load_cfg()), APP.Callbacks())
        self.assertTrue(live.called)
        self.assertTrue(res["ok"], res)

    def test_unreadable_game_text_goes_to_live_and_keeps_the_reason(self):
        root, _ = self._game({self.GAME: (b"x" * 40, True)})
        info, _ = self._found(root)
        self.assertEqual(info["files"], [])
        self.assertIn("Oodle", info["note"])

    def test_readable_game_text_is_not_stopped_by_unreadable_engine_text(self):
        root, _ = self._game({self.GAME: (self._locres("New Game"), False), self.ENGINE: (b"x" * 40, True)})
        self.assertEqual(self._found(root)[1], [self.GAME])

    def test_readable_game_stays_as_it_was(self):
        root, _ = self._game({self.GAME: (self._locres("New Game"), False), self.ENGINE: (self._locres("Error"), False)})
        self.assertEqual(self._found(root)[1], [self.GAME, self.ENGINE])

    def test_game_text_in_a_bigger_archive_is_found(self):
        root, paks = self._game({self.GAME: (self._locres("New Game", "x" * 500), False)})
        self._pak(os.path.join(paks, "a.pak"), {self.ENGINE: (self._locres("Error"), False)})
        self.assertEqual(self._found(root)[1], [self.GAME])

    def test_text_extracted_before_is_still_used(self):
        """نصوص استُخرجت على ويندوز من قبل (مجلد العمل موجود): اللعبة تبقى على طريقتها ولو لم يُفك Oodle هنا."""
        root, _ = self._game({self.GAME: (b"x" * 40, True)})
        dst = os.path.join(root, "_arabizer_work", "unreal", *self.GAME.split("/"))
        os.makedirs(os.path.dirname(dst))
        with open(dst, "wb") as f:
            f.write(self._locres("New Game"))
        self.assertEqual(self._found(root)[1], [self.GAME])

    def test_arabic_font_archive_is_needed_unless_the_game_fonts_were_merged(self):
        root, paks = self._game({self.FONT: (b"x" * 40, True)})
        self.assertTrue(APP.ue_needs_font_pak(root))  # الفهرس مفتوح والخط نفسه لا يُقرأ
        APP.pak_write(os.path.join(paks, APP.UE_PATCH), "../../../", {self.GAME: b"x"})
        self.assertTrue(APP.ue_needs_font_pak(root))  # الترقيع كُتب بلا خطوط
        root, paks = self._game({self.FONT: (b"x" * 40, False)})
        self.assertTrue(APP.ue_needs_font_pak(root))  # يُقرأ، لكن لا أرشيف ترقيع دُمجت فيه (ترجمة أثناء اللعب فقط)
        APP.pak_write(os.path.join(paks, APP.UE_PATCH), "../../../", {self.GAME: b"x"})
        self.assertFalse(APP.ue_needs_font_pak(root))

    def test_live_loop_builds_the_font_archive_for_an_open_index(self):
        root, _ = self._game({self.FONT: (b"x" * 40, True)})
        md = os.path.join(root, "DQ7R", "Binaries", "Win64", "Mods", APP.UE_LIVE_MOD)
        os.makedirs(os.path.join(md, "Scripts"))
        _write(os.path.join(md, "Scripts", "main.lua"), "")
        stop, kicked = threading.Event(), []

        def kick(r, d):
            kicked.append((r, d))
            stop.set()
        with mock.patch.object(APP, "lib_load", lambda: [{"path": root, "engine": "unreal"}]), \
                mock.patch.object(APP, "live_tr_on", lambda r: True), \
                mock.patch.object(APP, "ue_live_fonts_kick", kick), fake_sleep(lambda s: stop.set()):
            APP.ue_live_loop(None, stop)
        self.assertEqual(kicked, [(root, md)])


class UeLiveFirstScreen(unittest.TestCase):
    """DRAGON QUEST VII على جهاز المستخدم: أول شاشة انتظرت نحو 3 دقائق وترجماتها جاهزة، وواجهة البرنامج تتجمّد أثناءها."""

    def test_ready_translations_do_not_wait_for_the_slowest(self):
        root = os.path.join(HOME, "ue-first-screen")
        md = os.path.join(root, "Mods", "ArabizerLive")
        os.makedirs(md, exist_ok=True)
        self.addCleanup(shutil.rmtree, root, True)
        miss, tsv = os.path.join(md, "missing.txt"), os.path.join(md, "ar.tsv")
        first = ["Menu line number %s" % w for w in ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
                                                    "ten", "eleven", "twelve")]
        _write(miss, "".join(s + "\n" for s in first))
        slow, together, stop, asked = threading.Event(), threading.Barrier(len(first)), threading.Event(), []

        def translate(live, s, mode):
            asked.append(s)
            if s in first:
                together.wait(10)  # الشاشة كلها تُطلب معاً، فيجمعها الخادم في طلب واحد
            if s == first[0]:
                slow.wait(20)
            return "ترجمة " + s

        def rows():
            return {k for k, _ in APP._ue_tsv_rows(tsv)}

        def until(want):
            end = time.time() + 8
            while time.time() < end and not want <= rows():
                time.sleep(0.05)
            return rows()
        with mock.patch.object(APP, "lib_load", lambda: [{"path": root, "engine": "unreal"}]), \
                mock.patch.object(APP, "live_tr_on", lambda r: True), \
                mock.patch.object(APP, "ue_live_mod_dirs", lambda r: [md]), \
                mock.patch.object(APP, "ue_needs_font_pak", lambda r: False), \
                mock.patch.object(APP, "ue_live_tables_step", lambda *a: None), \
                mock.patch.object(APP, "ue_live_counts", lambda *a: None), \
                mock.patch.object(APP, "ue_live_translate", translate):
            th = threading.Thread(target=APP.ue_live_loop, args=(None, stop), daemon=True)
            th.start()
            try:
                self.assertEqual(until(set(first[1:])), set(first[1:]))
                with open(miss, "a", encoding="utf-8") as f:  # اللاعب فتح شاشة أخرى، والنص نفسه طُلب ثانية
                    f.write("Another screen\n%s\n" % first[0])
                self.assertIn("Another screen", until({"Another screen"}))
                slow.set()
                self.assertIn(first[0], until({first[0]}))
            finally:
                slow.set()
                stop.set()
                th.join(10)
        self.assertEqual(sorted(asked), sorted(first + ["Another screen"]))  # كل نص مرة واحدة
        self.assertEqual(len(APP._ue_tsv_rows(tsv)), len(first) + 1)

    def test_own_save_does_not_read_the_whole_memory_again(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        cache = mock.patch.object(APP, "CACHE_DIR", tmp)
        cache.start()
        self.addCleanup(cache.stop)
        srv = APP.LiveServer(lambda: None)
        real, reads = APP._live_memory, []

        def counted():
            reads.append(1)
            return real()
        with mock.patch.object(APP, "_live_memory", counted):
            srv.memory["Own line"] = srv.new["Own line"] = "سطر"
            srv.save()
            n = len(reads)
            srv.reload()
            self.assertEqual(len(reads), n)
            APP.live_memory_add({"Other window line": "سطر آخر"})  # كتبه غيره: يُقرأ
            n = len(reads)
            ts = [threading.Thread(target=srv.reload) for _ in range(6)]
            [t.start() for t in ts]
            [t.join() for t in ts]
            self.assertEqual(len(reads), n + 1)  # ستة طلبات معاً: قراءة واحدة
        self.assertEqual(srv.memory["Other window line"], "سطر آخر")
        self.assertEqual(real()["Own line"], "سطر")


class GtaDefinitive(unittest.TestCase):
    """GTA الثلاثية DE: القوائم بنص معكوس مشكّل مسبقاً والحوارات كما هي، وخطوط اللعبة تُضاف لها العربية."""

    def _locres(self, keys):
        """ملف locres (الإصدار 3) من [(النطاق، المفتاح، النص)]."""
        import struct
        strs, idx = [], {}
        nss = {}
        for ns, k, t in keys:
            nss.setdefault(ns, []).append((k, t))
        body = b""
        for ns, ks in nss.items():
            body += struct.pack("<I", 1) + APP._ue_wstring(ns) + struct.pack("<I", len(ks))
            for k, t in ks:
                if t not in idx:
                    idx[t] = len(strs)
                    strs.append(t)
                body += struct.pack("<I", 2) + APP._ue_wstring(k) + struct.pack("<Ii", 3, idx[t])
        pre = struct.pack("<I", len(keys)) + struct.pack("<I", len(nss))
        head = APP.LOCRES_MAGIC + bytes([3])
        off = len(head) + 8 + len(pre) + len(body)
        tail = struct.pack("<i", len(strs)) + b"".join(APP._ue_wstring(t) + struct.pack("<i", 1) for t in strs)
        return head + struct.pack("<q", off) + pre + body + tail

    def test_gta_tokens_repaired(self):
        """رموز GTA المفسودة في الترجمة (‎~ن~‎، مدّة ناقصة، رمزان ملتصقان، «~» شاردة) تعود كما في الأصل."""
        f = APP.gta_fix_tokens
        self.assertEqual(f("Aim with ~m~~widget_enter_targeting~, then press ~m~~widget_attack~.",
                           "صوّب باستخدام ~m~widget_enter_targeting~، ثم اضغط ~m~widget_attack~."),
                         "صوّب باستخدام ~m~~widget_enter_targeting~، ثم اضغط ~m~~widget_attack~.")
        self.assertEqual(f("- Hey man.~n~- Dude.", "- يا رجل.~ن~- يا صاح."), "- يا رجل.~n~- يا صاح.")
        self.assertEqual(f("AK47 ~n~Round 1", "AK47 ~ ن ~ الجولة 1"), "AK47 ~n~ الجولة 1")
        self.assertEqual(f("MISSION PASSED!~n~~w~$~1~", "تمت المهمة!~n~w~$~1~"), "تمت المهمة!~n~~w~$~1~")
        self.assertEqual(f("~s~~1~ cars parked.", "~s~1 سيارات متوقفة."), "~s~~1~ سيارات متوقفة.")
        self.assertNotIn("~", f("When you are ~h~'wasted'~w~ you go to hospital.", "عندما ~ تموت تذهب للمستشفى."))
        self.assertEqual(f("Hello", "مرحبا"), "مرحبا")

    def test_gta_direction_exceptions(self):
        """أسئلة النوافذ المنبثقة تبقى منطقية (النافذة تعكسها)، ورتب التصنيف الجنائي تُعكس (عنوان بلا عكس)."""
        v = APP.gta_de_visual(os.path.join("g", "Gameface", "Content", "Localization", "GTASA", "en", "GTASA.locres"))
        c = APP.gta_de_visual(os.path.join("g", "Gameface", "Content", "Localization", "Common", "en", "Common.locres"))
        q = "هل أنت متأكد أنك تريد بدء لعبة جديدة؟"
        self.assertFalse(v("GTASA", "FESZ_QQ", q))
        self.assertFalse(c("", "C55587D443058C4800D7D8BE2F0070B1", q))
        self.assertTrue(v("GTASA", "RATNG2", "مربع"))
        self.assertTrue(v("GTASA", "FEP_BRI", "ملخصات"))
        self.assertTrue(v("GTASA", "STAT021", "الدهون"))  # شاشة الإحصائيات بلا عكس
        self.assertTrue(c("", "B7FC2F5F45A09D8E3AA36C9633BCF87A", "تحميل اللعبة"))
        self.assertTrue(c("GTASA", "GTA3_WhereTo", "إلى أين تذهب؟"))

    def test_engine_roboto_fonts_included(self):
        """خط المحرك Roboto (الخط الافتراضي لواجهات بلا خط محدد، مثل شريط الخريطة) يُدمج، وبقية خطوط المحرك لا."""
        m = APP._UE_ENGINE_FONTS.match
        self.assertTrue(m("Engine/Content/EngineFonts/Faces/RobotoRegular.ufont"))
        self.assertTrue(m("Engine/Content/EngineFonts/Faces/RobotoBold.ufont"))
        self.assertFalse(m("Engine/Content/EngineFonts/Faces/DroidSansFallback.ufont"))
        self.assertFalse(m("Engine/Content/SlateDebug/Fonts/LastResort.ufont"))

    def test_font_skip_keeps_bankgothic(self):
        """BankGothic خط قوائم GTA وليس خطاً يابانياً: كان «gothic» يتخطّاه فتبقى نصوصه رموزاً."""
        sk = APP._UE_FONT_SKIP.search
        self.assertIsNone(sk("Gameface/Content/Common/Fonts/BankGothicMdBT.ufont"))
        self.assertTrue(sk("Gameface/Content/Common/Fonts/msgothic.ufont"))
        self.assertTrue(sk("Gameface/Content/Common/Fonts/YuGothic.ufont"))

    def test_cff_font_gets_arabic(self):
        """خطوط CFF ‏(TwCen-Bold في GTA SA DE) تُحوَّل إلى TrueType وتُضاف لها العربية بدل تركها بلا عربية."""
        try:
            from fontTools.fontBuilder import FontBuilder
            from fontTools.pens.t2CharStringPen import T2CharStringPen
            from fontTools.pens.ttGlyphPen import TTGlyphPen
            from fontTools.ttLib import TTFont
        except ImportError:
            self.skipTest("fontTools غير متاح")
        import io

        def shape(pen):
            pen.moveTo((50, 0))
            pen.lineTo((300, 700))
            pen.lineTo((550, 0))
            pen.closePath()
        fb = FontBuilder(1000, isTTF=False)
        fb.setupGlyphOrder([".notdef", "A"])
        fb.setupCharacterMap({65: "A"})
        cs = {}
        for g in (".notdef", "A"):
            p = T2CharStringPen(600, None)
            shape(p)
            cs[g] = p.getCharString()
        fb.setupCFF("TwCenTest", {"FullName": "TwCenTest"}, cs, {})
        fb.setupHorizontalMetrics({".notdef": (600, 50), "A": (600, 50)})
        fb.setupHorizontalHeader(ascent=800, descent=-200)
        fb.setupNameTable({"familyName": "TwCenTest", "styleName": "Bold"})
        fb.setupOS2()
        fb.setupPost()
        buf = io.BytesIO()
        fb.save(buf)
        self.assertEqual(buf.getvalue()[:4], b"OTTO")
        # خط عربي صغير (TrueType) بدل تنزيل Noto
        ab = FontBuilder(1000, isTTF=True)
        names = [".notdef", "beh", "behInit"]
        ab.setupGlyphOrder(names)
        ab.setupCharacterMap({0x628: "beh", 0xFE91: "behInit"})
        gl = {}
        for g in names:
            p = TTGlyphPen(None)
            shape(p)
            gl[g] = p.glyph()
        ab.setupGlyf(gl)
        ab.setupHorizontalMetrics({g: (600, 50) for g in names})
        ab.setupHorizontalHeader(ascent=800, descent=-200)
        ab.setupNameTable({"familyName": "ArTest", "styleName": "Regular"})
        ab.setupOS2()
        ab.setupPost()
        ar = os.path.join(HOME, "ar_test.ttf")
        ab.save(ar)
        out = APP.font_add_arabic(buf.getvalue(), ar, keep_existing=True)
        self.assertTrue(out)
        f = TTFont(io.BytesIO(out))
        self.assertIn("glyf", f)
        self.assertNotIn("CFF ", f)
        cm = f.getBestCmap()
        self.assertEqual(cm[65], "A")
        self.assertIn(0x628, cm)
        self.assertIn(0xFE91, cm)

    def test_variable_font_gets_arabic(self):
        """NTR Isekai: خطا Caveat و Playpen Sans متغيّران (fvar/gvar) وفي الثاني مقاييس عمودية (vmtx). الدمج كان
        يترك gvar مقاساً على الحروف القديمة (خط غير صالح) ويفشل حفظ vmtx. الآن يُثبَّت الخط على وزنه الافتراضي."""
        try:
            from fontTools.fontBuilder import FontBuilder
            from fontTools.pens.ttGlyphPen import TTGlyphPen
            from fontTools.ttLib import TTFont
            from fontTools.ttLib.tables.TupleVariation import TupleVariation
        except ImportError:
            self.skipTest("fontTools غير متاح")
        import io

        def tt(names, cmap, family):
            fb = FontBuilder(1000, isTTF=True)
            fb.setupGlyphOrder(names)
            fb.setupCharacterMap(cmap)
            gl = {}
            for g in names:
                p = TTGlyphPen(None)
                p.moveTo((50, 0))
                p.lineTo((300, 700))
                p.lineTo((550, 0))
                p.closePath()
                gl[g] = p.glyph()
            fb.setupGlyf(gl)
            fb.setupHorizontalMetrics({g: (600, 50) for g in names})
            fb.setupHorizontalHeader(ascent=800, descent=-200)
            fb.setupNameTable({"familyName": family, "styleName": "Regular"})
            fb.setupOS2()
            fb.setupPost()
            return fb
        fb = tt([".notdef", "A"], {65: "A"}, "CaveatTest")
        fb.setupVerticalMetrics({".notdef": (1000, 0), "A": (1000, 0)})
        fb.setupVerticalHeader(ascent=500, descent=-500)
        fb.setupFvar([("wght", 400, 400, 700, "Weight")], [])
        fb.setupGvar({"A": [TupleVariation({"wght": (0, 1, 1)}, [(10, 0), (10, 0), (10, 0), (0, 0), (0, 0), (0, 0),
                                                                 (0, 0)])], ".notdef": []})
        buf = io.BytesIO()
        fb.save(buf)
        ab = tt([".notdef", "alef", "alefFin"], {0x627: "alef", 0xFE8E: "alefFin"}, "ArTest")
        ar = os.path.join(HOME, "ar_var_test.ttf")
        ab.save(ar)
        out = APP.font_add_arabic(buf.getvalue(), ar, {0xFE8E})
        self.assertTrue(out)
        f = TTFont(io.BytesIO(out))
        for tag in f.keys():  # كل الجداول تُقرأ (gvar الخاطئ كان يفشل هنا)
            if tag != "GlyphOrder":
                f[tag]
        self.assertNotIn("gvar", f)
        self.assertNotIn("fvar", f)
        cm = f.getBestCmap()
        self.assertEqual(cm[65], "A")
        self.assertIn(0xFE8E, cm)
        self.assertIn(cm[0xFE8E], f["vmtx"].metrics)
        # vmtx تالف (Playpen Sans داخل NTR Isekai: numberOfLongVerMetrics أكبر من بيانات الجدول): الدمج كان يفشل كله
        # فيبقى الخط بلا عربية. الآن تُحذف المقاييس العمودية (النص أفقي) ويُدمج الخط
        raw = bytearray(buf.getvalue())
        off = TTFont(io.BytesIO(bytes(raw))).reader.tables["vhea"].offset
        raw[off + 34:off + 36] = (500).to_bytes(2, "big")
        out = APP.font_add_arabic(bytes(raw), ar, {0xFE8E})
        self.assertTrue(out)
        f = TTFont(io.BytesIO(out))
        self.assertIn(0xFE8E, f.getBestCmap())
        self.assertNotIn("vmtx", f)

    def test_tmp_font_asset_diag(self):
        """التقرير يقول مصدر كل خط TextMeshPro وطريقة ملء أطلسه (ثابت = الحروف المدموجة لا تصل إليه)."""
        import struct
        name = b"Caveat SDF"
        d = b"\x00" * 28 + struct.pack("<i", len(name)) + name + b"\x00" * ((-len(name)) & 3)
        d += b"\x07" * 40 + struct.pack("<iq", 0, 4242) + struct.pack("<i", 0) + struct.pack("<i", 1) + b"\x01\x00\x00\x00"
        line = APP.uf_tmp_font_diag("data.unity3d", d, {4242: "Caveat-VariableFont_wght"})
        self.assertIn("| Caveat SDF |", line)
        self.assertIn("source Caveat-VariableFont_wght(4242)", line)
        self.assertIn("atlasPopulationMode 1", line)
        line = APP.uf_tmp_font_diag("data.unity3d", d, {99: "Other"})
        self.assertIn("source none | atlasPopulationMode ?", line)

    def test_menu_keys_visual_dialogue_logical(self):
        b = self._locres([("GTASA", "FEP_STG", "Continue"), ("GTASA", "CONTINUE", "Continue"),
                          ("GTASA", "DGS1_58:SMOKE4", "Smoke")])
        d = os.path.join(HOME, "gta", "Gameface", "Content", "Localization", "GTASA", "en")
        os.makedirs(d, exist_ok=True)
        src = os.path.join(d, "GTASA.locres")
        with open(src, "wb") as f:
            f.write(b)
        h = APP.LocresHandler()
        ents = dict(h.extract(src))
        tr = {i: {"Continue": "متابعة", "Smoke": "سموك"}[t] for i, t in ents.items()}
        out = os.path.join(HOME, "gta-out.locres")
        h.write(src, out, tr)
        with open(out, "rb") as f:
            nb = f.read()
        strs = APP.locres_parse(nb)[2]
        got = {k: strs[i] for _, ns, ks in APP.locres_keys(nb) for _, k, _, i in ks}
        self.assertEqual(got["CONTINUE"], "متابعة")                      # الحوار: كما هو (اللعبة تشكّله)
        self.assertEqual(got["FEP_STG"], APP.arabize("متابعة", "reshape_reverse"))  # القائمة: مشكّل ومعكوس
        self.assertNotEqual(got["FEP_STG"], got["CONTINUE"])
        self.assertEqual(got["DGS1_58:SMOKE4"], "سموك")
        other = APP.gta_de_visual(os.path.join(HOME, "Other", "Content", "Localization", "Game", "en", "Game.locres"))
        self.assertIsNone(other)  # الألعاب الأخرى لا تتغير

    def test_main_menu_hashed_keys_visual(self):
        """القائمة الرئيسية الجديدة (مفاتيح ست عشرية نصها بحروف صغيرة: resume، map...) تُعكس وتُشكّل؛
        والمفاتيح الست عشرية الأخرى ("Area") تبقى كما هي."""
        b = self._locres([("", "0CEFB9204AE6164B186EEAA334DC30CA", "resume"),
                          ("", "85B40C184AE6164B186EEAA334DC30CA", "Area")])
        d = os.path.join(HOME, "gta2", "Gameface", "Content", "Localization", "GTASA", "en")
        os.makedirs(d, exist_ok=True)
        src = os.path.join(d, "GTASA.locres")
        with open(src, "wb") as f:
            f.write(b)
        h = APP.LocresHandler()
        tr = {i: {"resume": "استئناف", "Area": "المنطقة"}[t] for i, t in h.extract(src)}
        out = os.path.join(HOME, "gta2-out.locres")
        h.write(src, out, tr)
        with open(out, "rb") as f:
            nb = f.read()
        strs = APP.locres_parse(nb)[2]
        got = {k[:8]: strs[i] for _, ns, ks in APP.locres_keys(nb) for _, k, _, i in ks}
        self.assertEqual(got["0CEFB920"], APP.arabize("استئناف", "reshape_reverse"))
        self.assertEqual(got["85B40C18"], "المنطقة")

    def _write_get(self, folder, keys, tr_map):
        name = folder
        d = os.path.join(HOME, "gta-" + name, "Gameface", "Content", "Localization", name, "en")
        os.makedirs(d, exist_ok=True)
        src = os.path.join(d, name + ".locres")
        with open(src, "wb") as f:
            f.write(self._locres(keys))
        h = APP.LocresHandler()
        tr = {i: tr_map[t] for i, t in h.extract(src)}
        out = os.path.join(HOME, "gta-%s-out.locres" % name)
        h.write(src, out, tr)
        with open(out, "rb") as f:
            nb = f.read()
        strs = APP.locres_parse(nb)[2]
        return {k[:8]: strs[i] for _, ns, ks in APP.locres_keys(nb) for _, k, _, i in ks}

    def test_mapbar_stats_rows_and_fixed(self):
        """شريط الخريطة (يعكس بنفسه) منطقي؛ صفوف الإحصائيات STAT* معكوسة مشكّلة؛ «out of» = «من»."""
        got = self._write_get("Common", [("", "7F4EDA0B444EF44CD0946B867BD08EE3", "Zoom"),
                                         ("", "3950D25847A50FF4D43FCEAED2E70C78", "Back"), ("", "D8AAC71043E15749D1A5418E6A7C7E06", "Move"),
                                         ("", "B7FC2F5F45A09D8E3AA36C9633BCF87A", "load game"),
                                         ("GTACommon", "FEST_OO", "out of")],
                              {"Zoom": "تكبير", "Back": "رجوع", "Move": "تحرك", "load game": "تحميل اللعبة", "out of": "خارج"})
        self.assertEqual(got["7F4EDA0B"], "تكبير")
        self.assertEqual(got["3950D258"], "رجوع")
        self.assertEqual(got["D8AAC710"], "تحرك")
        self.assertEqual(got["B7FC2F5F"], APP.arabize("تحميل اللعبة", "reshape_reverse"))  # التبويبات كما كانت
        self.assertEqual(got["FEST_OO"], APP.arabize("من", "reshape_reverse"))
        got = self._write_get("GTASA", [("GTASA", "STAT243", "Oysters collected"),
                                        ("GTASA", "CONTINUE", "Continue")],
                              {"Oysters collected": "تم جمع المحار", "Continue": "متابعة"})
        self.assertEqual(got["STAT243"], APP.arabize("تم جمع المحار", "reshape_reverse"))
        self.assertEqual(got["CONTINUE"], "متابعة")

    def test_known_names_retranslated(self):
        root = os.path.join(HOME, "gta-names")
        os.makedirs(root, exist_ok=True)
        orig = APP.known_names_for
        APP.known_names_for = lambda r: list(dict(APP.KNOWN_GAME_NAMES["1547000"]).items())
        try:
            proj = APP.Project()
            proj.memory = {"Smoke": "دخان", "Smoke, let's go!": "دخان، لنذهب!", "Brightness": "السطوع",
                           "Smokey air": "هواء دخاني"}
            pairs = APP.ensure_names({"root": root, "engine": "unreal"}, proj, {"auto_names": False})
        finally:
            APP.known_names_for = orig
        self.assertIn(["Smoke", "سموك"], [list(x) for x in pairs])
        self.assertNotIn("Smoke", proj.memory)            # تُعاد ترجمته بالاسم
        self.assertNotIn("Smoke, let's go!", proj.memory)
        self.assertEqual(proj.memory["Brightness"], "السطوع")
        self.assertEqual(proj.memory["Smokey air"], "هواء دخاني")  # كلمة أخرى، لا الاسم

    def test_fonts_get_arabic(self):
        try:
            import fontTools  # noqa
        except ImportError:
            self.skipTest("fontTools غير موجود")
        lat = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
        ar = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        if not (os.path.isfile(lat) and os.path.isfile(ar)):
            self.skipTest("خطوط الفحص غير موجودة")
        g = os.path.join(HOME, "gta-fonts")
        d = os.path.join(g, "Gameface", "Content", "Paks")
        os.makedirs(d, exist_ok=True)
        APP.pak_write(os.path.join(d, "pakchunk1-WindowsNoEditor.pak"), "../../../Gameface/Content/", {
            "Common/Fonts/PRICEDOWN.ufont": open(lat, "rb").read(),
            "Common/Fonts/arialbd.ufont": open(ar, "rb").read(),  # خط الحوار: فيه العربية وقواعد ربطها
            "Common/Fonts/zh-hans-SIMPCHINESE.ufont": b"skip"})
        APP.pak_write(os.path.join(d, "pakchunk0-WindowsNoEditor.pak"), "../../../", {"Engine/x.locres": b"x"})
        orig = APP._cached
        APP._cached = lambda url, name, log=print: ar
        try:
            info = {"ue_pak": os.path.join(d, "pakchunk0-WindowsNoEditor.pak"),
                    "work": os.path.join(g, "_arabizer_work", "unreal")}
            fonts = APP.ue_font_patches(info, lambda m: None)
        finally:
            APP._cached = orig
        self.assertEqual(list(fonts), ["Gameface/Content/Common/Fonts/PRICEDOWN.ufont"])
        from fontTools.ttLib import TTFont
        import io as _io
        cmap = TTFont(_io.BytesIO(fonts["Gameface/Content/Common/Fonts/PRICEDOWN.ufont"])).getBestCmap()
        self.assertIn(0x0627, cmap)   # ا
        self.assertIn(0xFE8E, cmap)   # ـا (شكل مربوط: للنص المعكوس المشكّل في القوائم)
        self.assertIn(0x0041, cmap)   # A: الحروف اللاتينية الأصلية باقية
        # خط فيه العربية لا يُلمس: استبدال حروفه يفصلها (قواعد الربط في الخط تعرف حروفه الأصلية فقط)
        self.assertNotIn("Gameface/Content/Common/Fonts/arialbd.ufont", fonts)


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

    def test_update_works_between_merge_and_release(self):
        """بين دمج إصدار ونشره: arabizer.py في جذر main صار أحدث من version.txt، والتحديث يُنزّل المنشور لا يفشل."""
        code = ("import importlib.util,sys;s=importlib.util.spec_from_file_location('m',%r);"
                "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.cfg_get_safe=lambda k,d=None:d\n"
                "def raw(url,*a,**k):\n"
                "    rel=url.split('/main/',1)[1].split('?')[0]\n"
                "    return {'version.txt': b'99.0.0\\n', 'arabizer.py': b'VERSION = \"99.0.1\"\\n',\n"
                "            'Game%%20Arabizer.app/Contents/Resources/arabizer.py': b'VERSION = \"99.0.0\"\\n'}[rel]\n"
                "m._http_raw=raw\n"
                "print('RESULT', m.github_update_fetch(manual=True))" % H.APP)
        r = _run(["-c", code], self.home)
        self.assertIn("RESULT ('new', '99.0.0')", r.stdout, r.stdout + r.stderr)
        self.assertEqual(APP._guard_file_version(os.path.join(self.appdir, "arabizer.py")), "99.0.0")

    def test_published_copy_matches_version_txt(self):
        """النسخة التي ينزّلها التحديث يكتبها النشر مع version.txt في التزام واحد، فرقمهما واحد دائماً."""
        self.assertEqual(APP._file_version(os.path.join(H.REPO, *APP.UPDATE_FILE.split("/"))),
                         _read(os.path.join(H.REPO, "version.txt")).strip())


class DownloadManager(unittest.TestCase):
    """قسم التنزيلات: إيقاف مؤقت واستئناف من حيث توقف، تحديث، وإعادة تثبيت من الملف المحمّل دون تحميل."""

    @classmethod
    def setUpClass(cls):
        import http.server
        import threading
        import zipfile
        cls.files = {}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("Game/game.sh", "#!/bin/sh\necho v1\n")
            z.writestr("Game/data.bin", os.urandom(600 * 1024))
        cls.files["/v1.zip"] = buf.getvalue()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("Game/game.sh", "#!/bin/sh\necho v2\n")
        cls.files["/v2.zip"] = buf.getvalue()
        cls.ranges = []
        files, ranges = cls.files, cls.ranges

        class H_(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                data = files.get(self.path)
                if data is None:
                    self.send_error(404)
                    return
                rg = self.headers.get("Range")
                ranges.append(rg)
                start = int(rg.split("=")[1].split("-")[0]) if rg else 0
                if start >= len(data):
                    self.send_response(416)
                    self.end_headers()
                    return
                self.send_response(206 if rg else 200)
                self.send_header("Content-Length", str(len(data) - start))
                self.end_headers()
                self.wfile.write(data[start:])

            def log_message(self, *a):
                pass
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H_)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        self.ver = ["v1"]
        self._orig = APP.dl_resolve
        APP.dl_resolve = lambda j: ([{"name": "game-%s.zip" % self.ver[0], "url": self.base + "/%s.zip" % self.ver[0],
                                      "size": len(self.files["/%s.zip" % self.ver[0]])}], "linux", self.ver[0])

    def tearDown(self):
        APP.dl_resolve = self._orig

    def test_pause_resume_update_reinstall(self):
        g = {"store": "itch", "id": 7, "key": "itch:7", "title": "Tiny Game", "url": "https://x.itch.io/tiny"}
        APP.dl_enqueue(g)
        seen = []
        path, msg = APP.dl_run("itch:7", lambda: len(seen) > 1, lambda a, b: seen.append(a))
        self.assertIsNone(path)  # أُوقف مؤقتاً
        j = APP.dl_load()["itch:7"]
        self.assertEqual(j["status"], "paused")
        adir = APP.dl_archive_dir("itch", "Tiny Game")
        part = os.path.join(adir, "game-v1.zip.part")
        self.assertTrue(os.path.isfile(part))
        have = APP.dl_part_done(part)
        self.assertGreater(have, 0)
        del self.ranges[:]
        path, msg = APP.dl_run("itch:7", lambda: False)
        total = len(self.files["/v1.zip"])
        self.assertEqual(self.ranges, ["bytes=0-", "bytes=%d-%d" % (have, total - 1)])  # فحص الحجم، ثم استؤنف من حيث توقف
        self.assertTrue(os.path.isfile(os.path.join(path, "Game", "game.sh")), msg)
        with open(os.path.join(adir, "game-v1.zip"), "rb") as f:
            self.assertEqual(f.read(), self.files["/v1.zip"])  # الملف المحمّل باقٍ وسليم
        self.assertEqual(APP.dl_load()["itch:7"]["status"], "done")
        self.assertEqual(APP.dl_archive_info(APP.dl_load()["itch:7"])[0], True)
        # إعادة التثبيت دون تحميل
        os.remove(os.path.join(path, "Game", "game.sh"))
        del self.ranges[:]
        p2, _ = APP.dl_reinstall("itch:7")
        self.assertEqual(self.ranges, [])
        self.assertTrue(os.path.isfile(os.path.join(p2, "Game", "game.sh")))
        # تحديث: نسخة جديدة في المنصة
        self.assertEqual(APP.dl_check_updates(), [])
        self.ver[0] = "v2"
        self.assertEqual(APP.dl_check_updates(), ["itch:7"])
        APP.dl_update("itch:7", status="queued")
        p3, msg = APP.dl_run("itch:7", lambda: False)
        with open(os.path.join(p3, "Game", "game.sh")) as f:
            self.assertIn("v2", f.read())
        self.assertFalse(os.path.exists(os.path.join(adir, "game-v1.zip")))  # الملف القديم لا يصلح
        self.assertTrue(os.path.isfile(os.path.join(adir, "game-v2.zip")))
        self.assertIsNone(APP.dl_load()["itch:7"].get("update_ver"))
        # تنظيف المساحة يحذف ملفات المثبتة فقط
        self.assertGreater(APP.storage_clean("archives"), 0)
        self.assertFalse(os.path.isdir(adir))

    def test_cancel_removes_partial(self):
        g = {"store": "itch", "id": 8, "key": "itch:8", "title": "Other Game"}
        APP.dl_enqueue(g)
        APP.dl_run("itch:8", lambda: True)
        self.assertEqual(APP.dl_load()["itch:8"]["status"], "paused")
        APP.dl_cancel("itch:8")
        self.assertNotIn("itch:8", APP.dl_load())
        self.assertFalse(os.path.isdir(APP.dl_archive_dir("itch", "Other Game")))
        self.assertFalse(os.path.isdir(os.path.join(HOME, "Games", "itch", "Other Game")))


class GodotNativeRun(unittest.TestCase):
    """Village of Boobs: لعبة Godot 4 بنسخة ويندوز (VoB.exe + VoB.pck) تطلب Wine على الماك؛ محرك Godot الرسمي يشغّلها."""

    def _pck(self, path, ver=(4, 3, 0), flags=0, embed=False):
        import struct
        hdr = b"GDPC" + struct.pack("<4I", 2, *ver) + struct.pack("<I", flags) + b"\0" * 80
        with open(path, "wb") as f:
            if embed:
                f.write(b"MZ" + b"\0" * 100)
                f.write(hdr)
                f.write(struct.pack("<q", len(hdr)) + b"GDPC")
            else:
                f.write(hdr)

    def test_plan_and_launch(self):
        root = os.path.join(HOME, "Games", "itch", "VoB")
        os.makedirs(root, exist_ok=True)
        open(os.path.join(root, "VoB.exe"), "wb").write(b"MZ" + b"\0" * 64)
        self._pck(os.path.join(root, "VoB.pck"))
        self.assertEqual(APP.godot_pck_header(os.path.join(root, "VoB.pck")), (4, 3, 0, False))
        if os.name == "nt":
            return
        how = APP.find_launch({"path": root, "engine": "godot4"})
        self.assertEqual(how["kind"], "godot")
        self.assertEqual(how["ver"], "4.3")
        self.assertTrue(how["target"].endswith("VoB.pck"))
        self.assertEqual(APP.find_launch({"path": root, "engine": "godot4", "native": False})["kind"], "win")
        # المحرك غير موجود بعد: يُطلب تنزيله
        self.assertEqual(APP.launch_game({"path": root, "engine": "godot4"}), (None, "NEED_GODOT:4.3"))
        self.assertIn("4.3-stable", APP.godot_asset("4.3"))

    def test_embedded_encrypted_and_dotnet(self):
        root = os.path.join(HOME, "gd_embed")
        os.makedirs(root, exist_ok=True)
        self._pck(os.path.join(root, "Game.exe"), (4, 2, 2), embed=True)
        self.assertEqual(APP.godot_pck_header(os.path.join(root, "Game.exe")), (4, 2, 2, False))
        if os.name == "nt":
            return
        self.assertEqual(APP.godot_native_plan(root)[1], "4.2.2")
        self._pck(os.path.join(root, "Game.exe"), (4, 2, 2), flags=1, embed=True)
        self.assertIsNone(APP.godot_native_plan(root))  # مشفّر: لا نشغّله
        self._pck(os.path.join(root, "Game.exe"), (4, 2, 2), embed=True)
        os.makedirs(os.path.join(root, "data_Game_windows_x86_64"), exist_ok=True)
        self.assertIsNone(APP.godot_native_plan(root))  # C#


class XUnityRichTextOrder(unittest.TestCase):
    """Digimon Survive: «؟» في أول السطر — XUnity ترجم ما بين وسوم <color> قطعاً وأعاد جمعها بالترتيب الإنجليزي."""

    def test_clean_rebuilds_or_drops_tagged_lines(self):
        root = os.path.join(HOME, "unity_rt")
        d = os.path.join(root, "BepInEx", "Translation", "ar", "Text")
        os.makedirs(d, exist_ok=True)
        k = "Hi <color=#B41919>landmark</color>? Sounds lame..."
        bad = "\u0628 \u0633 <color\\=#B41919>\u0645</color>...\u0644 \u064a \u061f"
        lines = [k.replace("=", "\\=") + "=" + bad,
                 "<size\\=18>12:00</size>\\nCamp=<size\\=18>12:00</size>\\nx",
                 "Skip=\u062a\u062e\u0637\u064a"]
        p = os.path.join(d, "_AutoGeneratedTranslations.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        lp = os.path.join(APP.CACHE_DIR, "live_memory.json")
        os.makedirs(APP.CACHE_DIR, exist_ok=True)
        old = open(lp, encoding="utf-8").read() if os.path.isfile(lp) else None
        ar = "\u0645\u0631\u062d\u0628\u0627 <color=#B41919>\u0645\u0639\u0644\u0645</color>\u061f \u064a\u0628\u062f\u0648"
        with open(lp, "w", encoding="utf-8") as f:
            json.dump({k: ar}, f, ensure_ascii=False)
        try:
            APP.unity_clean_autotr(root, 0)
        finally:
            if old is None:
                os.remove(lp)
            else:
                open(lp, "w", encoding="utf-8").write(old)
        out = open(p, encoding="utf-8-sig").read().splitlines()
        self.assertEqual(len(out), 2, out)  # سطر الوقت بلا ترجمة كاملة حُذف ليُترجم كاملاً
        want = APP.arabize(ar, "reshape_reverse", 0).replace("=", "\\=")
        self.assertEqual(out[0], k.replace("=", "\\=") + "=" + want)
        self.assertTrue(out[0].split("=")[-1].endswith(APP.arabize("\u0645\u0631\u062d\u0628\u0627", "reshape_reverse", 0)))
        self.assertTrue(out[1].startswith("Skip="))


class XUnityKeepsLines(unittest.TestCase):
    """Koumajou Remilia: وصف من 4 أسطر صار سطراً واحداً خرج عن الشاشة — XUnity كان يحذف السطر الجديد قبل إرسال النص."""
    SRC = "The shrine maiden of the Hakurei Shrine\nwho is capable of flying in the air.\nShe heads to the Castle \nto look."
    AR = "عذراء ضريح هاكوريي القادرة على الطيران في الهواء تتجه نحو القلعة للبحث عن السبب"

    def test_plugin_sends_the_lines(self):
        self.assertEqual(APP.XUNITY_BEHAVIOUR["IgnoreWhitespaceInDialogue"], "False")
        self.assertEqual(APP.XUNITY_BEHAVIOUR["HandleRichText"], "False")

    def test_clean_splits_saved_single_line(self):
        root = os.path.join(HOME, "unity_nl")
        d = os.path.join(root, "BepInEx", "Translation", "ar", "Text")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "_AutoGeneratedTranslations.txt")
        key = self.SRC.replace("\n", "\\n")
        with open(p, "w", encoding="utf-8") as f:
            f.write(key + "=" + APP.arabize(self.AR, "reshape_reverse", 0) + "\n")
        lp = os.path.join(APP.CACHE_DIR, "live_memory.json")
        os.makedirs(APP.CACHE_DIR, exist_ok=True)
        old = open(lp, encoding="utf-8").read() if os.path.isfile(lp) else None
        with open(lp, "w", encoding="utf-8") as f:  # الخادم حفظها بالنص الذي وصله: بلا أسطر
            json.dump({" ".join(self.SRC.split()): self.AR}, f, ensure_ascii=False)
        try:
            APP.unity_clean_autotr(root, 0)
        finally:
            if old is None:
                os.remove(lp)
            else:
                open(lp, "w", encoding="utf-8").write(old)
        out = open(p, encoding="utf-8-sig").read().splitlines()[0]
        self.assertTrue(out.startswith(key + "="))
        val = out[len(key) + 1:].split("\\n")
        self.assertEqual(len(val), 4, out)
        self.assertEqual(val[0].split()[-1], APP.arabize("عذراء", "reshape_reverse", 0))  # أول الجملة في أول سطر


class LibPruneMissing(unittest.TestCase):
    """لعبة حُذفت من تطبيق itch بقيت في المكتبة بعلامة ⚠."""

    def test_prune(self):
        base = os.path.join(HOME, "itchapps")
        os.makedirs(os.path.join(base, "alive"), exist_ok=True)
        old = APP.lib_load()
        APP.lib_save([{"name": "gone", "path": os.path.join(base, "gone")},
                      {"name": "gone-arabized", "path": os.path.join(base, "gone2"), "total": 10, "done": 10},
                      {"name": "usb", "path": os.path.join(HOME, "NoSuchVolume", "Game")},
                      {"name": "alive", "path": os.path.join(base, "alive")}])
        try:
            self.assertEqual(APP.lib_prune_missing(), 1)
            self.assertEqual([x["name"] for x in APP.lib_load()], ["gone-arabized", "usb", "alive"])
        finally:
            APP.lib_save(old)


class GodotTranslationKeys(unittest.TestCase):
    """Village of Boobs (Godot 4): نصوصها مفاتيح في Localisation.en.translation؛ الإضافة كانت تتخطى المفاتيح
    (MENU_NEW_GAME تشبه معرّفاً) فلا يتعرّب إلا القليل. الآن تترجم ما يظهر (tr) وترسل الملف كاملاً للترجمة المسبقة."""

    def test_script_uses_tr_and_prefill(self):
        g = APP.GODOT4_LIVE_GD
        self.assertIn("s = _shown(n, s)", g)
        self.assertIn("get_translated_message_list", g)
        self.assertIn("/prefill", g)

    def test_prefill_queue_low_priority(self):
        import threading
        seen = []
        gate = threading.Event()

        class T:
            provider = "google"

            def translate(self, texts):
                seen.append(list(texts))
                return {t: "ع " + t for t in texts}, []
        srv = APP.LiveServer(lambda: T())
        srv.mem_path = os.path.join(HOME, "live_mem_test.json")
        srv.memory = {}
        n = srv.prefill(["Hello there friend", "Go away now", "MENU_X", "Hello there friend", "\u0645\u0631\u062d\u0628\u0627"])
        self.assertEqual(n, 2)
        out = srv.translate("Go away now", "none", 10)  # اللعبة تعرضه: يتقدّم ولا ينتظر الصف
        self.assertEqual(out, "ع Go away now")
        for _ in range(100):
            if "Hello there friend" in srv.memory:
                break
            time.sleep(0.05)
        self.assertEqual(srv.memory.get("Hello there friend"), "ع Hello there friend")
        self.assertEqual(sum(b.count("Go away now") for b in seen), 1)  # لم يُترجم مرتين
        gate.set()


class ExternalLinksAndParts(unittest.TestCase):
    """Futa Quest: ثلاثة أجزاء في لعبة itch واحدة، والملف RAR لم يُفك. وألعاب ملفاتها على MediaFire / Drive / Mega."""

    UPS = [{"id": 1, "display_name": "Scene test 2.35 Eng(4)", "traits": ["p_windows"], "position": 0},
           {"id": 2, "display_name": "FutaQuest(3) 2.25 Eng", "traits": ["p_windows"], "position": 1},
           {"id": 3, "display_name": "Part I - Futa Quest 0.65", "traits": ["p_windows"], "position": 4},
           {"id": 4, "display_name": "Part III - FutaQuest 2.15 android", "traits": [], "filename": "fq.apk"},
           {"id": 5, "display_name": "Camp (MAC)", "traits": ["p_osx"], "storage": "external", "host": "www.mediafire.com"},
           {"id": 6, "display_name": "OST", "type": "soundtrack"}]

    def test_choices(self):
        ids = [u["id"] for u in APP.itch_upload_choices(self.UPS)]
        self.assertNotIn(4, ids)
        self.assertNotIn(6, ids)
        self.assertEqual(sorted(ids), [1, 2, 3, 5])
        if sys.platform == "darwin":
            self.assertEqual(ids[0], 5)

    def test_part_keys_and_sniff(self):
        g = {"store": "itch", "id": 77, "key": "itch:77", "title": "Futa Quest"}
        j = APP.dl_enqueue(g, {"id": 3, "display_name": "Part I"})
        self.assertEqual(j["key"], "itch:77#3")
        self.assertEqual(APP.dl_base_key(j["key"]), "itch:77")
        self.assertTrue(j["dest"].endswith("Futa Quest  Part I") or "Part I" in j["dest"])
        p = os.path.join(HOME, "sniff.bin")
        for head, ext in ((b"Rar!\x1a\x07\x01\x00", ".rar"), (b"PK\x03\x04", ".zip"), (b"<!DOCTYPE html>", ".html")):
            open(p, "wb").write(head + b"\0" * 20)
            self.assertEqual(APP._sniff_ext(p), ext)
        APP.dl_cancel("itch:77#3")

    def test_gdrive_and_mediafire_links(self):
        import urllib.request as ur

        class R:
            def __init__(self, body, ct):
                self.b, self.headers = body, {"Content-Type": ct}

            def read(self, n=-1):
                return self.b

            def __enter__(self):
                return self

            def __exit__(self, *a):
                pass
        pages = {"drive": (b'<form id="d" action="https://drive.usercontent.google.com/download" method="get">'
                           b'<input type="hidden" name="id" value="ABCDEFGHIJKL"><input type="hidden" name="confirm" value="t">'
                           b'<input type="hidden" name="uuid" value="u-1"></form>', "text/html"),
                 "mediafire": (b'<a class="input popsok" aria-label="Download file" '
                               b'href="https://download1234.mediafire.com/abc/x/Game.zip" id="downloadButton">', "text/html")}
        orig = ur.urlopen
        ur.urlopen = lambda req, timeout=0: R(*pages["drive" if "google" in req.full_url else "mediafire"])
        try:
            u = APP.ext_direct_url("https://drive.google.com/file/d/ABCDEFGHIJKL/view?usp=sharing")
            self.assertIn("uuid=u-1", u)
            self.assertIn("id=ABCDEFGHIJKL", u)
            self.assertEqual(APP.ext_direct_url("https://www.mediafire.com/file/abc/Game.zip/file"),
                             "https://download1234.mediafire.com/abc/x/Game.zip")
            self.assertIsNone(APP.ext_direct_url("https://mega.nz/file/XYZ#key"))
            self.assertIn("/api/file/abc?download", APP.ext_direct_url("https://pixeldrain.com/u/abc"))
        finally:
            ur.urlopen = orig

    def test_browser_capture_and_import(self):
        import zipfile
        g = {"store": "itch", "id": 88, "key": "itch:88", "title": "Mega Game"}
        APP.dl_enqueue(g)
        orig = APP.dl_resolve

        def need(j):
            raise APP.DlNeedsBrowser("https://mega.nz/file/X#k", "mega.nz")
        APP.dl_resolve = need
        try:
            path, msg = APP.dl_run("itch:88", lambda: False)
        finally:
            APP.dl_resolve = orig
        self.assertEqual(msg, "BROWSER")
        j = APP.dl_load()["itch:88"]
        self.assertEqual((j["status"], j["ext_url"]), ("browser", "https://mega.nz/file/X#k"))
        dd = os.path.join(HOME, "Downloads")
        os.makedirs(dd, exist_ok=True)
        open(os.path.join(dd, "Other.zip.crdownload"), "wb").write(b"x" * 10)
        zp = os.path.join(dd, "MegaGame.zip")
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("MegaGame/index.html", "<html></html>")
            z.writestr("MegaGame/data.bin", os.urandom(1 << 20))
        cands, partial = APP.dl_browser_candidates(j, dd)
        self.assertEqual(cands, [zp])
        self.assertTrue(partial)
        dest, msg = APP.dl_import_file("itch:88", zp)
        self.assertTrue(os.path.isfile(os.path.join(dest, "MegaGame", "index.html")), msg)
        self.assertFalse(os.path.exists(zp))  # نُقل إلى ملفات اللعبة المحفوظة
        j = APP.dl_load()["itch:88"]
        self.assertEqual(j["status"], "done")
        self.assertTrue(APP.dl_archive_info(j)[0])  # إعادة التثبيت ممكنة بلا تنزيل

    def test_rar_parts_and_missing_tool(self):
        d = os.path.join(HOME, "rarparts")
        os.makedirs(d, exist_ok=True)
        for n in ("G.part1.rar", "G.part2.rar", "G.part3.rar", "Other.rar"):
            open(os.path.join(d, n), "wb").write(b"Rar!")
        self.assertEqual(sorted(os.path.basename(x) for x in APP._archive_parts(os.path.join(d, "G.part1.rar"))),
                         ["G.part1.rar", "G.part2.rar", "G.part3.rar"])
        calls = []
        orig = APP._extract_rar_7z
        APP._extract_rar_7z = lambda f, dest: calls.append(os.path.basename(f)) or True
        try:
            APP.store_unpack([os.path.join(d, n) for n in ("G.part1.rar", "G.part2.rar", "G.part3.rar")],
                             os.path.join(HOME, "rar_dest"), "windows", lambda m: None)
        finally:
            APP._extract_rar_7z = orig
        self.assertEqual(calls, ["G.part1.rar"])  # الأجزاء الأخرى تُفك معه
        self.assertFalse(os.path.exists(os.path.join(d, "G.part2.rar")))
        APP._extract_rar_7z = lambda f, dest: False
        try:
            with self.assertRaises(APP.StoreError):
                APP.store_unpack([os.path.join(d, "Other.rar")], os.path.join(HOME, "rar_dest2"), "windows", lambda m: None)
        finally:
            APP._extract_rar_7z = orig


class StoreCard(unittest.TestCase):
    """بيانات بطاقة GOG: الصورة تُفتح، ولا يُحفظ من رد الحساب غير الاسم والصورة، وتبديل الحساب لا يخلط القائمتين."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for n, v in (("CACHE_DIR", self.tmp), ("STORES_FILE", os.path.join(self.tmp, "stores.json")),
                     ("COVER_DIR", os.path.join(self.tmp, "covers"))):
            self._patch(n, v)
        APP._store_access.clear()
        self.addCleanup(APP._store_access.clear)
        APP.secret_save("gog", "R0")
        APP.stores_save({"gog": {"name": "moayad", "id": "7"}})

    def _patch(self, n, v):
        p_ = mock.patch.object(APP, n, v)
        p_.start()
        self.addCleanup(p_.stop)

    def _list(self, games):
        with open(APP._owned_cache("gog"), "w", encoding="utf-8") as f:
            json.dump(games, f)

    def _net(self, data, seen=None, uid="7"):
        """GOG وهمي: userData وقائمة الألعاب والرموز."""
        def req(url, form=None, headers=None, **k):
            seen is not None and seen.append(url.split("?")[0])
            if "auth.gog.com" in url:
                return {"access_token": "A1", "refresh_token": "R1", "expires_in": 3600, "user_id": uid}
            r = data[next(k_ for k_ in data if k_ in url)]
            if isinstance(r, Exception):
                raise r
            return r
        self._patch("_sreq", req)

    def test_profile_keeps_only_name_and_picture(self):
        self._net({"userData": {"username": "moayad2", "avatar": "//images.gog.com/abc", "email": "x@y.z", "walletBalance": 5}})
        APP.store_profile_fetch("gog")
        self.assertEqual(APP.store_account("gog"), {"name": "moayad2", "id": "7", "avatar": "https://images.gog.com/abc.jpg"})
        for u, want in (("https://images.gog.com/a.png", "https://images.gog.com/a.png"), ("", ""), (None, ""), ("http://x/a", "")):
            self.assertEqual(APP._gog_avatar(u), want)

    def test_profile_of_previous_account_is_dropped(self):
        def slow(url, **k):
            APP._store_set("gog", {"name": "other", "id": "9"})
            return {"username": "moayad", "avatar": ""}
        self._patch("_gog_token", lambda: "A")
        self._patch("_sreq", slow)
        APP.store_profile_fetch("gog")
        self.assertEqual(APP.store_account("gog"), {"name": "other", "id": "9"})

    def test_login_with_other_account_drops_old_list(self):
        self._list([{"key": "gog:1", "store": "gog", "id": "1", "title": "Old"}])
        self._net({"userData": {"username": "same", "avatar": ""}})
        APP.gog_login("https://embed.gog.com/on_login_success?code=" + "c" * 30)
        self.assertEqual(len(APP.store_owned_cached("gog")), 1)  # الحساب نفسه: قائمته باقية
        self._net({"userData": {"username": "new", "avatar": ""}}, uid="8")
        acc = APP.gog_login("https://embed.gog.com/on_login_success?code=" + "c" * 30)
        self.assertEqual((acc["name"], APP.store_account("gog")["id"], APP.store_owned_cached("gog")), ("new", "8", []))

    def test_counts(self):
        a, b = os.path.join(self.tmp, "a"), os.path.join(self.tmp, "b")
        os.makedirs(a)
        os.makedirs(b)
        self._list([{"key": "gog:%d" % i, "store": "gog", "id": str(i), "title": "G%d" % i} for i in range(5)])
        self._patch("store_installed_map", lambda: {"gog:0": a, "gog:1": b})
        self._patch("lib_load", lambda: [{"path": a, "name": "G0", "done": 5}])
        self.assertEqual(APP.store_counts(["gog"]), {"gog": {"games": 5, "here": 2, "ar": 1}})

    def test_epic_asks_about_each_game_once(self):
        """قائمة Epic تُجلب كل ساعة والبطاقة ظاهرة، ولكل لعبة طلب: ما عُرف لا يُسأل عنه ثانية، ولا يضيع اسمه إن انقطع."""
        asked, down = [], []

        def req(url, **k):
            if "library-service" in url:
                return {"records": [{"appName": "Fig", "namespace": "n", "catalogItemId": "c1"},
                                    {"appName": "Dlc", "namespace": "n", "catalogItemId": "c2"},
                                    {"appName": "UE", "namespace": "ue", "catalogItemId": "c3"}]}
            i = "c1" if "id=c1" in url else "c2"
            asked.append(i)
            if down:
                raise APP.StoreError("timeout")
            return {i: {"title": "Fig Game", "keyImages": [{"type": "DieselGameBox", "url": "https://x/1.jpg"}],
                        "releaseInfo": [{"platform": ["Windows", "Mac"]}], "mainGameItem": {"id": "c1"} if i == "c2" else None}}
        self._patch("_epic_token", lambda: "T")
        self._patch("_sreq", req)
        self._patch("EPIC_CATALOG", os.path.join(self.tmp, "cat.json"))
        first = APP._epic_owned({})
        self.assertEqual([(g["key"], g["title"], g["works"]) for g in first], [("epic:Fig", "Fig Game", ["windows", "mac"])])
        self.assertEqual((sorted(asked), APP._epic_owned({}), sorted(asked)), (["c1", "c2"], first, ["c1", "c2"]))
        APP._epic_catalog_save({k: dict(v, t=0) for k, v in APP._epic_catalog_load().items()})  # «إصلاح»: يُسأل من جديد
        down.append(1)
        self.assertEqual((APP._epic_owned({}), len(asked)), (first, 4))

    def test_repair_keeps_old_list_when_offline(self):
        old = [{"key": "gog:1", "store": "gog", "id": "1", "title": "Old", "image": "https://i/1.jpg"}]
        self._list(old)
        pic = APP.media_file("https://i/1.jpg")
        os.makedirs(os.path.dirname(pic))
        with open(pic, "wb") as f:
            f.write(b"x" * 100)
        self._net({"getFiltered": APP.StoreError("offline")})
        with self.assertRaises(APP.StoreError):
            APP.store_repair("gog")
        self.assertEqual((APP.store_owned_cached("gog"), os.path.isfile(pic)), (old, True))
        seen = []
        APP._store_access["gog"] = ("OLD", time.time() + 999)
        self._net({"getFiltered": {"totalPages": 1, "products": [{"id": 2, "title": "New"}]}, "userData": {"username": "m"}}, seen)
        self.assertEqual(APP.store_repair("gog"), 100)
        self.assertIn("https://auth.gog.com/token", seen)  # رمز جديد لا المحفوظ
        self.assertEqual(([g["title"] for g in APP.store_owned_cached("gog")], os.path.isfile(pic)), (["New"], False))

    def test_ago_in_minutes(self):
        now = time.time()
        self.assertEqual([APP.fmt_ago(now - 60 * m - 1) for m in (2, 5, 30)], ["منذ دقيقتين", "منذ 5 دقائق", "منذ 30 دقيقة"])

    def test_language_is_kept_with_the_game(self):
        """تغيير اللغة بعد التثبيت لا يظهر كأنه تحديث للعبة."""
        cfg_ = {"gog_lang": "fr"}
        self._patch("load_cfg", lambda: dict(cfg_))
        self._patch("DL_STATE", os.path.join(self.tmp, "dl.json"))
        inst = [{"os": o, "language": l_, "version": "1", "files": [{"id": o + l_, "size": 1, "downlink": "https://x/" + l_}]}
                for o in ("windows", "mac", "linux") for l_ in ("en", "fr")]
        self._net({"api.gog.com": {"downloads": {"installers": inst}}})
        self._patch("_dl_no_redirect_location", lambda u, h: u + ".exe")
        g = {"key": "gog:1", "store": "gog", "id": "1", "title": "Game"}
        j = APP.dl_enqueue(g)
        files, _p, ver = APP.dl_resolve(j)
        self.assertEqual(files[0]["name"], "fr.exe")
        cfg_["gog_lang"] = "de"  # غير متوفرة لهذه اللعبة
        self.assertEqual(APP.dl_resolve(j)[2], ver)
        self.assertEqual(APP.dl_resolve(APP.dl_enqueue(g))[0][0]["name"], "en.exe")
        j.pop("lang")  # ثُبّتت بإصدار سابق
        self.assertEqual(APP.dl_resolve(j)[0][0]["name"], "en.exe")
        cfg_["gog_lang"] = "xx"
        self.assertEqual(APP.gog_lang(), "en")


class StoreSecrets(unittest.TestCase):
    """رمز الدخول إلى GOG وEpic في سلسلة المفاتيح كما في ستيم: ينتقل بلا خروج أحد، ولا يُحكم بانتهاء الجلسة إلا حين
    ترفضها المنصة نفسها (كان انقطاع الإنترنت يظهر «انتهت الجلسة»)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for n, v in (("CACHE_DIR", self.tmp), ("STORES_FILE", os.path.join(self.tmp, "stores.json"))):
            p_ = mock.patch.object(APP, n, v)
            p_.start()
            self.addCleanup(p_.stop)
        APP._store_access.clear()
        self.addCleanup(APP._store_access.clear)

    def _keychain(self, limit=None, find=None):
        """أداة security وهمية: تحفظ في قاموس. limit: تقصّ الرمز الأطول. find: رمز خروج القراءة (سلسلة مقفلة مثلاً)."""
        vault = {}

        def run(args, input=None, **k):  # noqa: A002
            if args[1] == "-i":
                w_ = input.decode().split()
                self.assertEqual(w_[0], "add-generic-password")
                vault[w_[w_.index("-s") + 1]] = w_[w_.index("-w") + 1][:limit]
                return types.SimpleNamespace(returncode=0, stdout=b"")
            svc = args[args.index("-s") + 1]
            if args[1] == "delete-generic-password":
                return types.SimpleNamespace(returncode=0 if vault.pop(svc, None) else 44, stdout=b"")
            if find:
                return types.SimpleNamespace(returncode=find, stdout=b"")
            return types.SimpleNamespace(returncode=0 if svc in vault else 44, stdout=vault.get(svc, "").encode() + b"\n")
        for p_ in (mock.patch.object(APP, "_keychain_on", lambda: True), mock.patch("subprocess.run", run)):
            p_.start()
            self.addCleanup(p_.stop)
        return vault

    def _old_login(self, **kw):
        APP.stores_save({"gog": dict({"access": "A0", "refresh": "R0", "expires": time.time() + 900, "name": "moayad", "id": "7"}, **kw),
                         "installs": {"gog:1": "/games/one"}})

    def test_secret_round_trip(self):
        vault = self._keychain()
        APP.secret_save("gog", "tok-1")
        self.assertEqual((vault, APP.secret_load("gog")), ({"app.gamearabizer.gog": "tok-1"}, "tok-1"))
        self.assertEqual(os.listdir(self.tmp), [])  # لا ملف حين تنجح السلسلة
        APP.secret_save("steam", "st")  # خدمة ستيم واسمها كما كانا: لا يخرج أحد من ستيم
        self.assertEqual(vault["app.gamearabizer.steam"], "st")
        self.assertEqual(APP._steam_secret_load(), "st")
        APP.secret_delete("gog")
        self.assertEqual(APP.secret_load("gog"), "")

    def test_truncated_or_long_secret_goes_to_private_file(self):
        vault = self._keychain(limit=10)
        for tok in ("x" * 40, "y" * 9000, "has space"):
            APP.secret_save("epic", tok)
            self.assertEqual(APP.secret_load("epic"), tok)
            self.assertEqual(vault, {})  # لا يبقى في السلسلة رمز ناقص يُقرأ بدل الصحيح
        if os.name != "nt":
            self.assertTrue(oct(os.stat(APP._secret_file("epic")).st_mode).endswith("600"))
        APP.secret_save("epic", "short")  # عادت السلسلة تكفي: الملف يُحذف
        self.assertFalse(os.path.exists(APP._secret_file("epic")))
        self.assertEqual(APP.secret_load("epic"), "short")

    def test_locked_keychain_is_not_a_logout(self):
        self._keychain(find=36)
        APP.stores_save({"gog": {"name": "moayad", "id": "7"}})
        with self.assertRaises(APP.StoreError) as e:
            APP._gog_token()
        self.assertEqual(APP.store_check_state(e.exception), "net")
        self.assertTrue(APP.store_account("gog"))

    def test_existing_login_moves_without_logout(self):
        vault = self._keychain()
        self._old_login()
        APP.store_secrets_move()
        d = APP.stores_load()
        self.assertEqual(d, {"gog": {"name": "moayad", "id": "7"}, "installs": {"gog:1": "/games/one"}})
        self.assertEqual(vault["app.gamearabizer.gog"], "R0")
        with mock.patch.object(APP, "_sreq", side_effect=AssertionError("طلب لا لزوم له")):
            self.assertEqual(APP._gog_token(), "A0")
        APP.store_secrets_move()  # مرة ثانية: لا شيء
        self.assertEqual(APP.stores_load(), d)

    def test_failed_move_keeps_old_copy(self):
        self._old_login()
        before = APP.stores_load()
        with mock.patch.object(APP, "secret_save", side_effect=OSError("disk full")):
            APP.store_secrets_move()
        self.assertEqual(APP.stores_load(), before)
        with mock.patch.object(APP, "secret_load", lambda k: "غيره"):  # كُتب ولم يُقرأ كما هو
            APP.store_secrets_move()
        self.assertEqual(APP.stores_load(), before)

    def test_refresh_before_and_after_move(self):
        self._old_login(expires=1)
        seen = []

        def sreq(url, **k):
            seen.append(re.search(r"refresh_token=(\w+)", url).group(1))
            return {"access_token": "A%d" % len(seen), "refresh_token": "R%d" % len(seen), "expires_in": 1, "user_id": "7"}
        with mock.patch.object(APP, "_sreq", sreq):
            self.assertEqual(APP._gog_token(), "A1")
            self.assertEqual(APP.stores_load()["gog"]["refresh"], "R1")  # قبل النقل: حيث كان، فيقرؤه الإصدار السابق إن رجع
            APP.store_secrets_move()
            self.assertEqual(APP._gog_token(), "A2")
            self.assertEqual(APP._gog_token(), "A3")
        self.assertEqual(seen, ["R0", "R1", "R2"])
        self.assertEqual((APP.secret_load("gog"), APP.stores_load()["gog"]), ("R3", {"name": "moayad", "id": "7"}))

    def test_only_a_refused_token_ends_the_session(self):
        for kind, tok in (("gog", APP._gog_token), ("epic", APP._epic_token)):
            for http, state in ((400, "bad"), (401, "bad"), (500, "net"), (429, "net"), (403, "net"), (0, "net")):
                APP.stores_save({kind: {"refresh": "R", "expires": 1, "name": "m"}})
                with mock.patch.object(APP, "_sreq", side_effect=APP.StoreError("HTTP %d x" % http, http=http)):
                    with self.assertRaises(APP.StoreError) as e:
                        tok()
                self.assertEqual(APP.store_check_state(e.exception), state, (kind, http, str(e.exception)))
                self.assertEqual(APP.store_account(kind)["refresh"], "R")

    def test_one_refresh_at_a_time(self):
        self._old_login(expires=1)
        n, got = [], []

        def sreq(url, **k):
            n.append(1)
            threading.Event().wait(0.1)
            return {"access_token": "A", "refresh_token": "R", "expires_in": 3600}
        with mock.patch.object(APP, "_sreq", sreq):
            ts = [threading.Thread(target=lambda: got.append(APP._gog_token())) for _ in range(5)]
            [t.start() for t in ts]
            [t.join() for t in ts]
        self.assertEqual((len(n), got), (1, ["A"] * 5))

    def test_logout_during_refresh_stays_logged_out(self):
        self._old_login(expires=1)

        def sreq(url, **k):
            APP.store_logout("gog")
            return {"access_token": "A", "refresh_token": "R", "expires_in": 3600}
        with mock.patch.object(APP, "_sreq", sreq), self.assertRaises(APP.StoreError):
            APP._gog_token()
        self.assertIsNone(APP.store_account("gog"))
        self.assertEqual((APP.secret_load("gog"), dict(APP._store_access)), ("", {}))

    def test_login_keeps_secret_out_of_stores_json(self):
        self._keychain()

        def sreq(url, form=None, **k):
            if "userData" in url:
                self.assertEqual(k["headers"]["Authorization"], "Bearer ACC")
                return {"username": "moayad"}
            return {"access_token": "ACC", "refresh_token": "REF", "expires_in": 3600, "user_id": "7", "account_id": "e7",
                    "displayName": "Moa"}
        with mock.patch.object(APP, "_sreq", sreq):
            self.assertEqual(APP.gog_login("https://embed.gog.com/on_login_success?code=abc")["name"], "moayad")
            self.assertEqual(APP.epic_login("0123456789abcdef" * 2)["name"], "Moa")
            self.assertEqual((APP._gog_token(), APP._epic_token()), ("ACC", "ACC"))
        t = _read(APP.STORES_FILE)
        self.assertNotIn("ACC", t)
        self.assertNotIn("REF", t)
        self.assertEqual(APP.secret_load("epic"), "REF")
        APP.store_logout("epic")
        self.assertEqual((APP.secret_load("epic"), APP.secret_load("gog")), ("", "REF"))

    def test_error_details_from_platform(self):
        body = json.dumps({"errorCode": "errors.com.epicgames.oauth.corrective_action_required", "errorMessage": "Corrective action",
                           "correctiveAction": "PRIVACY_POLICY_ACCEPTANCE",
                           "continuationUrl": "https://www.epicgames.com/id/login/correction/privacy-policy?c=1"}).encode()
        err = urllib.error.HTTPError("https://x", 400, "Bad", {}, io.BytesIO(body))
        with mock.patch("urllib.request.urlopen", side_effect=err), self.assertRaises(APP.StoreError) as e:
            APP._sreq("https://x")
        self.assertEqual((e.exception.http, APP.epic_step_url(e.exception)),
                         (400, "https://www.epicgames.com/id/login/correction/privacy-policy?c=1"))
        self.assertIsNone(APP.epic_step_url(APP.StoreError("HTTP 400", http=400, code="invalid_grant")))
        bad = APP.StoreError("x", code="errors.com.epicgames.oauth.corrective_action_required", url="https://evil.example/epicgames.com")
        self.assertEqual(APP.epic_step_url(bad), "https://www.epicgames.com/account/personal")  # رابط من غير موقعهم لا يُفتح
        # بايثون الماك بلا شهادات: الطلب عبر curl، ورمز الخطأ يصل أيضاً
        ssl_ = urllib.error.URLError("CERTIFICATE_VERIFY_FAILED")
        with mock.patch("urllib.request.urlopen", side_effect=ssl_), \
                mock.patch.object(APP, "_curl", lambda a, t: body + b"\n400"), self.assertRaises(APP.StoreError) as e:
            APP._sreq("https://x")
        self.assertEqual(e.exception.http, 400)
        with mock.patch("urllib.request.urlopen", side_effect=ssl_), \
                mock.patch.object(APP, "_curl", lambda a, t: b'{"a": 1}\n200'):
            self.assertEqual(APP._sreq("https://x"), {"a": 1})

    def test_owned_progress(self):
        APP.stores_save({"gog": {"name": "m"}})
        APP._store_access["gog"] = ("A", time.time() + 900)
        got = []

        def sreq(url, **k):
            pg = int(url.split("page=")[1])
            return {"totalPages": 2, "totalProducts": 3, "products": [{"id": pg * 10 + i, "title": "G"} for i in range(3 - pg)]}
        with mock.patch.object(APP, "_sreq", sreq):
            self.assertEqual(len(APP.store_owned("gog", True, lambda a, b: got.append((a, b)))), 3)
        self.assertEqual(got, [(2, 3), (3, 3)])

    @unittest.skipUnless(sys.platform == "darwin" and os.environ.get("GITHUB_ACTIONS"), "سلسلة مفاتيح حقيقية: على Mac الفحص فقط")
    def test_real_keychain(self):
        import pwd
        kind = "selftest%d" % os.getpid()
        tok = "eyJ" + "aB3-_." * 200
        env = {"HOME": pwd.getpwuid(os.getuid()).pw_dir}
        with mock.patch.dict(os.environ, env):
            os.environ.pop("ARABIZER_NO_KEYCHAIN", None)
            try:
                self.assertEqual(APP.secret_load(kind), "")  # «غير موجود» لا «تعذرت القراءة»
                APP.secret_save(kind, tok)
                self.assertEqual(APP.secret_load(kind), tok)
                self.assertFalse(os.path.exists(APP._secret_file(kind)), "سلسلة المفاتيح لم تقبل الرمز")
            finally:
                APP.secret_delete(kind)
            self.assertEqual(APP.secret_load(kind), "")


class F95StoreAndWebLogin(unittest.TestCase):
    """متجر F95zone داخل البرنامج والدخول من الصفحات الرسمية."""

    def test_f95_job_goes_to_portal(self):
        g = {"store": "f95", "id": "123", "key": "f95:123", "title": "My Game", "url": "https://f95zone.to/threads/my-game.123/"}
        j = APP.dl_enqueue(g)
        self.assertIn("F95zone", j["dest"])
        path, msg = APP.dl_run("f95:123", lambda: False)
        self.assertEqual(msg, "BROWSER")
        j = APP.dl_load()["f95:123"]
        self.assertEqual((j["status"], j["ext_url"]), ("browser", "https://f95zone.to/threads/my-game.123/"))
        APP.dl_cancel("f95:123")

    def test_steam_cookie_used_for_private_list(self):
        seen = {}
        orig = APP._sreq, APP.steam_platforms

        def fake(url, form=None, headers=None, **k):
            seen.setdefault("h", headers)
            if "/games/" in url:
                return 'data-profile-gameslist="{&quot;rgGames&quot;:[{&quot;appid&quot;:10,&quot;name&quot;:&quot;CS&quot;}]}"'
            return ""
        APP._sreq, APP.steam_platforms = fake, lambda ids: {}
        try:
            acc, n = APP.steam_link("76561198000000001", cookie="steamLoginSecure=abc")
        finally:
            APP._sreq, APP.steam_platforms = orig
            APP.store_logout("steam")
        self.assertEqual(acc["cookie"], "steamLoginSecure=abc")
        self.assertEqual(seen["h"], {"Cookie": "steamLoginSecure=abc"})


class GameNamesFromUploads(unittest.TestCase):
    """5.86: «Edgefield — edgefield_v0.4.0_mac.zip» بدل اسم اللعبة الرسمي."""

    def test_part_label(self):
        f = APP.upload_part_label
        self.assertEqual(f("Edgefield", {"display_name": "edgefield_v0.4.0_mac.zip"}), "")
        self.assertEqual(f("Camp Hill Range", {"display_name": "Camp Hill Range v0.1.1 (MAC)"}), "")
        self.assertIn("Part I", f("[18+] Futa Quest", {"display_name": "Part I - Futa Quest 0.65"}))
        g = {"store": "itch", "id": 5, "key": "itch:5", "title": "Edgefield"}
        j = APP.dl_enqueue(g, {"id": 9, "display_name": "edgefield_v0.4.0_mac.zip"})
        self.assertEqual(j["title"], "Edgefield")
        APP.dl_cancel(j["key"])

    def test_fix_existing_names(self):
        old = APP.lib_load()
        APP.lib_save([{"name": "Edgefield — edgefield_v0.4.0_mac.zip", "path": "/x/a"},
                      {"name": "Futa Quest — Part II.rar", "path": "/x/b"}, {"name": "Keep — Me", "path": "/x/c"}])
        try:
            self.assertEqual(APP.lib_fix_names(), 2)
            self.assertEqual([x["name"] for x in APP.lib_load()], ["Edgefield", "Futa Quest — Part II", "Keep — Me"])
        finally:
            APP.lib_save(old)


class MultiPartGames(unittest.TestCase):
    """Futa Quest: أجزاء من صفحة itch واحدة تظهر لعبة واحدة، ويُختار الجزء عند التشغيل."""

    def test_group_and_collapse(self):
        old_l, old_d = APP.lib_load(), APP.dl_load()
        base = os.path.join(HOME, "Games", "itch")
        p1, p2 = os.path.join(base, "FQ  Part I"), os.path.join(base, "FQ  Part II")
        for q in (p1, p2):
            os.makedirs(q, exist_ok=True)
        APP.dl_save({"itch:5#1": {"key": "itch:5#1", "base_key": "itch:5", "dest": p1, "title": "FQ — Part I"},
                     "itch:5#2": {"key": "itch:5#2", "base_key": "itch:5", "dest": p2, "title": "FQ — Part II"}})
        APP.lib_save([{"name": "FQ — Part I", "path": p1, "last_played": 5},
                      {"name": "FQ — Part II", "path": p2, "added": 9}, {"name": "Other", "path": base}])
        try:
            self.assertEqual(APP.lib_groups_sync(), 2)
            items = APP.lib_load()
            self.assertEqual({x.get("group") for x in items[:2]}, {"itch:5"})
            shown = APP.lib_collapse_groups(items)
            self.assertEqual(len(shown), 2)
            fq = [x for x in shown if x.get("group")][0]
            self.assertEqual((fq["_parts"], fq["_display"]), (2, "FQ"))
            self.assertEqual([APP.lib_part_label(x) for x in APP.lib_group_members(items[0])], ["Part I", "Part II"])
        finally:
            APP.lib_save(old_l)
            APP.dl_save(old_d)


class WebHelperProcess(unittest.TestCase):
    """5.88.0: فتح صفحة الدخول أسقط البرنامج كله على الماك (Segmentation fault، MachPortRendezvous).
    المتصفح صار عملية مستقلة (--web)، وعلى الماك بوضع العملية الواحدة."""

    def test_env_and_title(self):
        env = APP.web_helper_env(safe=True)
        self.assertIn("--single-process", env["QTWEBENGINE_CHROMIUM_FLAGS"])
        self.assertNotIn("--single-process", APP.web_helper_env()["QTWEBENGINE_CHROMIUM_FLAGS"])  # Turnstile يفشل فيه
        self.assertEqual(APP.f95_title_parse("Ren'Py - Completed - My Game [v1.2] [Dev] | F95zone", "7"), ("My Game", "v1.2"))
        src = open(os.path.join(H.ROOT, "arabizer.py"), encoding="utf-8").read() if hasattr(H, "ROOT") else \
            open(APP.__file__, encoding="utf-8").read()
        self.assertIn('sys.argv[1] == "--web"', src)
        self.assertIn("exoclick.com", APP.WEB_AD_HOSTS)
        self.assertNotIn("QtWebEngineWidgets.QWebEngineView", src.split("def web_helper_main")[0])
class WebStoryEngines(unittest.TestCase):
    """محركان جديدان: ChoiceScript (Choice of Games) وقصص ink بنسخة الويب (Inky)."""

    STARTUP = """*title The Dragon's Tale
*author Someone
*scene_list
  startup
  chapter_two
*create strength 50
*create name "Hero"

You wake up in a dark cave, ${name}.
*page_break Continue the journey

*choice
  #Fight the dragon.
    You draw your sword.
    *set strength +10
    *goto end
  *selectable_if (strength > 60) #Run away quickly.
    You flee into the night.
    *finish Next chapter
  *disable_reuse #Talk to it.
    It ignores you.
    *goto end
*label end
*comment this is not shown
  still a comment line
The end is near.
"""

    def _cs(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        sd = os.path.join(g, "mygame", "scenes")
        os.makedirs(sd)
        _write(os.path.join(g, "index.html"), "<html><head><title>x</title></head><body><div id='text'></div></body></html>")
        _write(os.path.join(sd, "startup.txt"), self.STARTUP)
        _write(os.path.join(sd, "chapter_two.txt"), "The road goes on.\n*ending\n")
        _write(os.path.join(sd, "choicescript_stats.txt"), "*stat_chart\n  percent strength Strength\n")
        return g

    def test_choicescript_detect_extract_write(self):
        g = self._cs()
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "choicescript")
        sf = os.path.join(g, "mygame", "scenes", "startup.txt")
        h = APP.handler_for(sf)
        self.assertIsInstance(h, APP.ChoiceScriptHandler)
        got = [v for _, v in h.extract(sf)]
        self.assertEqual(got, ["The Dragon's Tale", "You wake up in a dark cave, ${name}.", "Continue the journey",
                               "Fight the dragon.", "You draw your sword.", "Run away quickly.",
                               "You flee into the night.", "Next chapter", "Talk to it.", "It ignores you.",
                               "The end is near."])
        st = os.path.join(g, "mygame", "scenes", "choicescript_stats.txt")
        self.assertEqual(APP.handler_for(st).extract(st), [])
        proj = APP.prepare_in_place(info, lambda *_: None)
        proj.memory = {k: "«%s»" % k for k in proj.sources()}
        APP.finish_in_place(info, proj, "none", 0, False, lambda *_: None)
        out = open(sf, encoding="utf-8").read().splitlines()
        self.assertEqual(out[2:5], ["*scene_list", "  startup", "  chapter_two"])  # أسماء المشاهد لا تُترجم
        self.assertIn("  #«Fight the dragon.»", out)
        self.assertIn("  *selectable_if (strength > 60) #«Run away quickly.»", out)
        self.assertIn("    *finish «Next chapter»", out)
        self.assertIn("*page_break «Continue the journey»", out)
        self.assertIn("    *set strength +10", out)
        self.assertIn("  still a comment line", out)
        self.assertIn('id="arabizer-rtl"', open(os.path.join(g, "index.html"), encoding="utf-8").read())
        how = APP.find_launch({"path": g, "engine": "choicescript"})
        self.assertEqual((how["kind"], how["target"], how.get("html_app")), ("nwjs", g, True))
        APP.restore_original(g)
        self.assertEqual(open(sf, encoding="utf-8").read(), self.STARTUP)
        self.assertNotIn("arabizer-rtl", open(os.path.join(g, "index.html"), encoding="utf-8").read())

    def test_ink_web(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        story = {"inkVersion": 21, "root": [["^Hello there, ", "ev", {"VAR?": "name"}, "out", "/ev", "^!", "\n",
                                              ["ev", {"^->": "0.c-0.$r1"}, {"temp=": "$r"}, "str", {"->": ".^.s"},
                                               [{"#n": "$r1"}], "/str", "/ev", {"*": "0.c-0", "flg": 2},
                                               {"s": ["^Open the door", {"->": "$r", "var": True}, None]}],
                                              {"c-0": ["^ It creaks.", "\n", "end", {"#f": 5}]}],
                                             "done", {"#f": 1}], "listDefs": {}}
        _write(os.path.join(g, "index.html"), "<html><head></head><body><div id='story'></div></body></html>")
        _write(os.path.join(g, "ink.js"), "var ink = {}; // inkVersion")
        sjs = os.path.join(g, "MyStory.js")
        _write(sjs, "var storyContent = " + json.dumps(story) + ";")
        info = APP.detect_game(g)
        self.assertEqual((info["engine"], info["files"]), ("inkweb", [sjs]))
        h = APP.handler_for(sjs)
        self.assertEqual([v for _, v in h.extract(sjs)], ["Hello there,", "Open the door", "It creaks."])
        h.write(sjs, sjs, {k: "مرحباً" for k, _ in h.extract(sjs)})
        t = open(sjs, encoding="utf-8").read()
        self.assertTrue(t.startswith("var storyContent = {") and t.endswith(";"), t[-20:])
        d = json.loads(t[len("var storyContent = "):-1])
        self.assertEqual(d["root"][0][0], "^مرحباً ")  # المسافة قبل المتغير تبقى
        self.assertEqual(d["root"][0][8]["c-0"][0], "^ مرحباً")
        self.assertEqual(d["root"][0][2], {"VAR?": "name"})
        how = APP.find_launch({"path": g, "engine": "inkweb"})
        self.assertEqual((how["kind"], how.get("html_app")), ("nwjs", True))


def _gm_build(blob_kind="png", tex_fields=2, glyph_extra=0, font_opt=1):
    """ملف data.win صغير بنفس بنية GameMaker: نصوص، خط بحرفين على صفحة صورة، كود يدفع نصاً، وكائن باسمه."""
    import io
    import struct
    from PIL import Image, ImageDraw
    strs = ["obj_player", "fnt_main", "Hello there, traveler!", "spr_box", "Do you want to rest here tonight?"]
    page = Image.new("RGBA", (128, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(page)
    d.rectangle((12, 13, 16, 26), fill=(255, 255, 255, 255))  # «H» داخل منطقة الخط (10,10)
    d.rectangle((0, 40, 63, 59), fill=(200, 30, 30, 255))  # صورة شخصية
    raw = page.tobytes()
    if blob_kind == "png":
        bio = io.BytesIO()
        page.save(bio, "PNG")
        blob = bio.getvalue()
    elif blob_kind == "qoi":
        blob = APP.gm_qoi_encode(128, 64, raw)
    else:
        import bz2
        q = APP.gm_qoi_encode(128, 64, raw)
        blob = b"2zoq" + struct.pack("<HHI", 128, 64, len(q)) + bz2.compress(q)
    chunks = []  # (name, builder(base) -> bytes)
    out = bytearray(b"FORM\0\0\0\0")

    def chunk(name, body):
        out.extend(name.encode() + struct.pack("<I", len(body)) + body)

    chunk("GEN8", bytes(64))
    # STRG
    s0 = len(out) + 8
    n = len(strs)
    body = bytearray(struct.pack("<I", n) + bytes(4 * n))
    sp = []
    for i, t in enumerate(strs):
        while (s0 + len(body)) % 4:
            body.append(0)
        sp.append(s0 + len(body))
        struct.pack_into("<I", body, 4 + 4 * i, s0 + len(body))
        e = t.encode()
        body += struct.pack("<I", len(e)) + e + b"\0"
    chunk("STRG", bytes(body))
    # TPAG
    t0 = len(out) + 8
    items = [(10, 10, 40, 20, 0, 0, 40, 20, 40, 20, 0), (0, 40, 64, 20, 0, 0, 64, 20, 64, 20, 0)]
    body = struct.pack("<I", 2) + b"".join(struct.pack("<I", t0 + 12 + 22 * i) for i in range(2))
    body += b"".join(struct.pack("<10Hh", *it) for it in items)
    tp_font = t0 + 12
    chunk("TPAG", body)
    # FONT
    f0 = len(out) + 8
    fp = f0 + 8
    head = struct.pack("<IIIIIHBBIIff", sp[1] + 4, sp[1] + 4, 12, 0, 0, 32, 1, 1, 127, tp_font, 1.0, 1.0)
    head += bytes(4 * font_opt)
    gq = fp + len(head)
    glyphs = [(ord("H"), 0, 0, 8, 20, 8, 0), (ord("i"), 9, 0, 3, 20, 4, 0)]
    rl = 16 + glyph_extra
    gp = [gq + 4 + 8 + rl * i for i in range(2)]
    rec = head + struct.pack("<III", 2, *gp)
    rec += b"".join(struct.pack("<HHHHHhh", *g) + bytes(glyph_extra) + b"\0\0" for g in glyphs)
    chunk("FONT", struct.pack("<II", 1, fp) + rec)
    # OBJT: اسم الكائن مؤشر مباشر
    o0 = len(out) + 8
    chunk("OBJT", struct.pack("<III", 1, o0 + 8, sp[0] + 4))
    # CODE: push.s للنصين 2 و4 ونص اسم الصورة 3
    code = b"".join(struct.pack("<HBBI", 0, 6, 0xC0, k) for k in (2, 4, 3)) + struct.pack("<I", 0x9C000000)
    chunk("CODE", code)
    # TXTR
    x0 = len(out) + 8
    ent = 4 + 4 + 4 * (tex_fields + 1)
    bp = x0 + ent
    while bp % 128:
        bp += 1
    fields = [1, 0, len(blob), 128, 64, 0][:tex_fields]
    body = bytearray(struct.pack("<II", 1, x0 + 8) + b"".join(struct.pack("<I", v) for v in fields) + struct.pack("<I", bp))
    body += bytes(bp - x0 - len(body)) + blob
    chunk("TXTR", bytes(body))
    chunk("AUDO", struct.pack("<I", 0))
    struct.pack_into("<I", out, 4, len(out) - 8)
    return bytes(out), sp


class GameMakerEngine(unittest.TestCase):
    """GameMaker: النصوص من STRG التي يدفعها الكود، وحروف عربية تُضاف لصفحة صورة الخط."""

    def setUp(self):
        if not APP._ensure_module("PIL", "pillow", lambda *_: None):  # البرنامج يثبّتها حين يحتاجها؛ هنا للفحص
            self.skipTest("Pillow غير متوفرة")
        self.font = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                 "unity-plugin", "fonts", "NotoSansArabic-Regular.ttf")
        p = mock.patch.object(APP, "_cached", lambda *a, **k: self.font)
        p.start()
        self.addCleanup(p.stop)

    def test_qoi_roundtrip(self):
        import random
        rnd = random.Random(3)
        w, h = 37, 23
        px = bytearray()
        for i in range(w * h):
            c = (0, 0, 0, 0) if i % 7 < 3 else (255, 255, 255, rnd.randrange(256)) if i % 5 else \
                tuple(rnd.randrange(256) for _ in range(4))
            px += bytes(c)
        self.assertEqual(APP.gm_qoi_decode(APP.gm_qoi_encode(w, h, bytes(px))), (w, h, bytes(px)))

    def _roundtrip(self, **kw):
        import struct
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        data, sp = _gm_build(**kw)
        _write(os.path.join(g, "Game.exe"), "MZ")
        p = os.path.join(g, "data.win")
        with open(p, "wb") as f:
            f.write(data)
        info = APP.detect_game(g)
        self.assertEqual((info["engine"], info["files"], info["note"]), ("gamemaker", [p], ""))
        h = APP.handler_for(p)
        got = h.extract(p)
        self.assertEqual([v for _, v in got], ["Hello there, traveler!", "Do you want to rest here tonight?"])
        ar = APP.arabize("مرحباً أيها المسافر!", "reshape_reverse")
        h.write(p, p, {got[0][0]: ar}, log=lambda *_: None)
        gm = APP.GmData(p)
        self.assertEqual(len(gm.b), gm.form_end)
        st = gm.strings()
        ar = APP.GM_HARAKAT.sub("", ar)  # التشكيل يُحذف
        self.assertEqual(st[2], ar)
        self.assertEqual((st[0], st[3], st[4]), ("obj_player", "spr_box", "Do you want to rest here tonight?"))
        self.assertEqual(gm.u32(gm.chunks["OBJT"][0] + 8), sp[0] + 4)  # الاسم المباشر لم يتغير
        # الخط: الحروف القديمة بإحداثيات الصفحة، والعربية في مكان فارغ تحت الصور
        fp = gm.plist("FONT")[0][1]
        gq, n = APP._gm_find_glyphs(gm, fp)
        recs = {}
        for i in range(n):
            q = gm.u32(gq + 4 + 4 * i)
            recs[struct.unpack_from("<H", gm.b, q)[0]] = struct.unpack_from("<HHHHHhh", gm.b, q)
        self.assertEqual(recs[ord("H")][1:3], (10, 10))
        self.assertEqual(recs[ord("i")][1:3], (19, 10))
        need = {ord(c) for c in ar if ord(c) > 127}  # اللاتينية من خط اللعبة نفسه
        self.assertFalse(need - set(recs), [hex(c) for c in need - set(recs)])
        tp = gm.u32(fp + 28)
        x0 = gm.chunks["TXTR"][0]
        ent = gm.plist("TXTR")[0][1]
        k = kw.get("tex_fields", 2)
        bp = gm.u32(ent + 4 * k)
        blob = bytes(gm.b[bp:bp + APP.gm_blob_size(gm.b, bp, len(gm.b))])
        kind, pw, ph, px, _ = APP.gm_blob_decode(blob)
        self.assertEqual(struct.unpack_from("<4H", gm.b, tp), (0, 0, pw, ph))
        if k >= 3:
            self.assertEqual(gm.u32(ent + 8), len(blob))
        if k >= 6:
            self.assertEqual(struct.unpack_from("<ii", gm.b, ent + 12), (pw, ph))
        self.assertEqual(px[4 * (45 * pw + 5):4 * (45 * pw + 5) + 4], bytes((200, 30, 30, 255)))  # الصورة سليمة
        c, x, y, w, hh, adv, off = recs[0xFE8D]
        ink = sum(px[4 * ((y + r) * pw + x + q) + 3] for r in range(hh) for q in range(w))
        self.assertGreater(ink, 255 * 5)
        self.assertGreaterEqual(y, 60)
        self.assertGreater(adv, 0)
        self.assertLess(x0, bp)
        # إعادة التعريب من الأصل لا تتراكم: نسخة ثانية لا تضيف خطاً ثانياً
        h.write(p, p, {got[0][0]: ar}, log=lambda *_: None)
        self.assertEqual(APP.GmData(p).strings()[2], ar)

    def test_png_page(self):
        self._roundtrip()

    def test_qoi_page_2022(self):
        self._roundtrip(blob_kind="qoi", tex_fields=3, font_opt=2)

    def test_bz2_page_2022_9_and_new_glyphs(self):
        self._roundtrip(blob_kind="bz2", tex_fields=6, glyph_extra=2, font_opt=4)

    def test_in_place_and_restore(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        data, _ = _gm_build()
        p = os.path.join(g, "data.win")
        with open(p, "wb") as f:
            f.write(data)
        info = APP.detect_game(g)
        proj = APP.prepare_in_place(info, lambda *_: None)
        proj.memory = {k: "مرحباً" for k in proj.sources()}
        APP.finish_in_place(info, proj, APP.ENGINE_PRESETS["gamemaker"][1], 0, False, lambda *_: None)
        self.assertIn(APP.arabize("مرحباً", "reshape_reverse").replace("\u064b", "")[:2], APP.GmData(p).strings()[2])
        self.assertEqual(APP.GmData(p).strings()[4], APP.GmData(p).strings()[2])
        APP.restore_original(g)
        with open(p, "rb") as f:
            self.assertEqual(f.read(), data)

    def test_yyc_note(self):
        import struct
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        data = b"FORM" + struct.pack("<I", 24) + b"STRG" + struct.pack("<II", 4, 0) + b"CODE" + struct.pack("<I", 0)
        with open(os.path.join(g, "data.win"), "wb") as f:
            f.write(data)
        info = APP.detect_game(g)
        self.assertEqual((info["engine"], info["files"]), ("gamemaker", []))
        self.assertIn("YYC", info["note"])
class LivePluginLoaded(unittest.TestCase):
    """Treasure Island (Proton): إضافة UE4SS لم تُحمَّل فلم يُكتب سجلها؛ البرنامج يعرف ذلك من عمر السجل."""

    def test_unity_and_unreal(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        self.assertIsNone(APP.live_plugin_loaded("unity", g, time.time()))
        os.makedirs(os.path.join(g, "BepInEx", "core"))
        _write(os.path.join(g, "winhttp.dll"), "x")
        self.assertFalse(APP.live_plugin_loaded("unity", g, time.time()))  # لا سجل
        lg = os.path.join(g, "BepInEx", "LogOutput.log")
        _write(lg, "old")
        os.utime(lg, (1000, 1000))
        self.assertFalse(APP.live_plugin_loaded("unity", g, time.time()))  # سجل تشغيل سابق
        os.utime(lg, None)
        self.assertTrue(APP.live_plugin_loaded("unity", g, time.time() - 30))
        u = os.path.join(g, "UE")
        b = os.path.join(u, "Game", "Binaries", "Win64")
        os.makedirs(os.path.join(b, "ue4ss"))
        _write(os.path.join(b, "Game-Win64-Shipping.exe"), "MZ")
        self.assertIsNone(APP.live_plugin_loaded("unreal", u, time.time()))  # الإضافة غير مثبتة
        _write(os.path.join(b, "dwmapi.dll"), "x")
        _write(os.path.join(b, "ue4ss", "UE4SS.dll"), "x")
        self.assertFalse(APP.live_plugin_loaded("unreal", u, time.time()))
        _write(os.path.join(b, "ue4ss", "UE4SS.log"), "Starting Lua mod 'ArabizerLive'")
        self.assertTrue(APP.live_plugin_loaded("unreal", u, time.time() - 30))
        self.assertIsNone(APP.live_plugin_loaded("renpy", g, time.time()))


class UnityNativeLiveDead(unittest.TestCase):
    """تقرير Stuck at Home (ماك، Unity 2022.3 Mono، run_bepinex.sh): BepInEx لم يكتب سجله فبقيت اللعبة إنجليزية رغم
    15707 نص مترجم. حين تفشل الإضافة في نسخة أصلية (ماك/لينكس) تُكتب الترجمة داخل ملفات اللعبة."""

    def test_native_failure_only(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        self.assertFalse(APP.unity_live_dead(g, {"live_failed": 1.0}))  # بلا run_bepinex.sh: ويندوز/Wine
        _write(os.path.join(g, "run_bepinex.sh"), "#!/bin/sh")
        self.assertFalse(APP.unity_live_dead(g, {}))
        self.assertTrue(APP.unity_live_dead(g, {"live_failed": 1.0}))
        self.assertFalse(APP.unity_live_dead(g, {"live_failed": None}))  # عملت في تشغيل لاحق


class UnityLetterTexts(unittest.TestCase):
    """حوار يُرسم حرفاً حرفاً بأي نظام (لا أسماء Stuck at Home فقط): XUnity لا يلتقط إلا حروفاً مفردة،
    فيمتلئ ملف ترجماته التلقائية بسطور من حرف واحد. نكشف ذلك من الملف نفسه ونكتب الترجمة داخل ملفات اللعبة."""

    def _game(self, lines):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        os.makedirs(os.path.join(g, "BepInEx", "Translation", "ar", "Text"))
        _write(os.path.join(g, "BepInEx", "Translation", "ar", "Text", "_AutoGeneratedTranslations.txt"),
               "\n".join(lines) + "\n")
        return g

    def test_letters_detected(self):
        letters = ["%s=%s" % (c, c) for c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMN"]
        g = self._game(letters + ["Start Game=ابدأ", "Options=الخيارات", "<b>Q</b>=Q"])
        self.assertTrue(APP.unity_letter_texts(g))

    def test_normal_game_not_flagged(self):
        lines = ["Line number %d of the story=سطر %d" % (i, i) for i in range(80)]
        lines += ["%s=%s" % (c, c) for c in "XYZ12+"]  # أزرار وأرقام مفردة قليلة في لعبة عادية
        self.assertFalse(APP.unity_letter_texts(self._game(lines)))
        self.assertFalse(APP.unity_letter_texts(tempfile.gettempdir() + "/no-such-game"))


class UnityStrippedMono(unittest.TestCase):
    """Stuck at Home على الماك: مكتبات Mono و Unity مقصوصة (code stripping)، فيُحمَّل BepInEx.Preloader ثم يسقط بصمت
    ولا يُكتب LogOutput.log. الحل: مكتبات كاملة لنفس إصدار Unity في مجلد يقرأه Doorstop أولاً، دون لمس ملفات اللعبة."""

    def _game(self, corlib, core, script=True):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        m = os.path.join(g, "G.app", "Contents", "Resources", "Data", "Managed")
        os.makedirs(m)
        _write(os.path.join(m, "mscorlib.dll"), corlib)
        _write(os.path.join(m, "UnityEngine.CoreModule.dll"), core)
        if script:
            _write(os.path.join(g, "run_bepinex.sh"), '#!/bin/sh\ndll_search_path_override=""\necho "$dll_search_path_override"\n')
        return g, {"data": os.path.dirname(m), "version": "2022.3.62f2", "il2cpp": False, "platform": "mac"}

    def test_detect(self):
        full, core = "MZ\0get_FusionLog\0", "MZ\0add_logMessageReceived\0"
        for a, b, want in ((full, core, False), ("MZ", core, True), (full, "MZ", True)):
            self.assertEqual(APP.unity_mono_stripped(self._game(a, b)[1]), want)
        self.assertFalse(APP.unity_mono_stripped(dict(self._game("MZ", "MZ")[1], il2cpp=True)))

    def test_full_libraries_used(self):
        import subprocess
        import zipfile
        g, u = self._game("MZ", "MZ")
        asked = []

        def cached(url, name, log=print, progress=None):
            asked.append(url)
            z = os.path.join(g, name)
            with zipfile.ZipFile(z, "w") as f:
                f.writestr("mscorlib.dll" if "corlibs" in url else "UnityEngine.CoreModule.dll", "full")
            return z
        with mock.patch.object(APP, "_cached", cached):
            self.assertTrue(APP.unity_full_mono(g, u, lambda *_: None))
        self.assertTrue(all(x.endswith("/2022.3.62.zip") for x in asked) and len(asked) == 2, asked)
        d = os.path.join(g, "BepInEx", "unstripped")
        self.assertEqual(sorted(os.listdir(d)), ["UnityEngine.CoreModule.dll", "mscorlib.dll"])
        with open(os.path.join(u["data"], "Managed", "mscorlib.dll")) as f:
            self.assertEqual(f.read(), "MZ")  # ملف اللعبة لم يُمسّ
        if os.name != "nt":
            out = subprocess.run(["sh", os.path.join(g, "run_bepinex.sh")], capture_output=True, text=True, cwd="/").stdout.strip()
            self.assertEqual(os.path.realpath(out), os.path.realpath(d))

    def test_windows_ini(self):
        g, u = self._game("MZ", "MZ", script=False)
        ini = os.path.join(g, "doorstop_config.ini")
        _write(ini, "[General]\nenabled = true\n[UnityMono]\ndll_search_path_override =\n")
        APP._doorstop_search_path(g)
        with open(ini, encoding="utf-8") as f:
            self.assertIn("dll_search_path_override=BepInEx\\unstripped", f.read())

    def test_download_failure_is_not_fatal(self):
        g, u = self._game("MZ", "MZ")
        with mock.patch.object(APP, "_cached", side_effect=OSError("404")):
            self.assertFalse(APP.unity_full_mono(g, u, lambda *_: None))
        with open(os.path.join(g, "run_bepinex.sh")) as f:
            self.assertIn('dll_search_path_override=""', f.read())

    def test_letter_by_letter_dialogue(self):
        """حوار يُرسم حرفاً حرفاً (CharLetter): XUnity لا يرى إلا حروفاً مفردة، فالترجمة تُكتب داخل الملفات."""
        g, u = self._game("MZ", "MZ")
        self.assertFalse(APP.unity_letter_dialogue(u))
        dll = os.path.join(u["data"], "Managed", "Assembly-CSharp.dll")
        _write(dll, "MZ\0CharLetter\0GetCharData\0CreateCharacterData\0")
        self.assertTrue(APP.unity_letter_dialogue(u))


class GodotEmbeddedPckNative(unittest.TestCase):
    """جهاز المستخدم: My Shrine Maiden Sister (أرشيف مدمج في game.exe) تعمل على الماك بمحرك Godot الرسمي، لكن
    override.cfg كُتب بمسار Wine «Z:/Users/…» فلم تُحمَّل الترجمة أثناء اللعب («arabizer_live.gd … File not found»)."""

    def test_native_path(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        _write(os.path.join(g, "game.exe"), "MZ")
        info = {"root": g, "gd_pck": os.path.join(g, "game.exe")}
        old = APP.godot_native_plan
        try:
            APP.godot_native_plan = lambda d, *a: (os.path.join(g, "game.exe"), "4.5.1")
            self.assertEqual(APP._godot_bins(info), [(g, False, None)])
            APP.godot_native_plan = lambda d, *a: None
            self.assertEqual(APP._godot_bins(info), [(g, True, None)])
        finally:
            APP.godot_native_plan = old


class UnityLz4Guard(unittest.TestCase):
    """Sentry GAME-ARABIZER-APP-5 (ستيم دك): «Fatal Python error: Aborted» داخل lz4 ‎_block‎ أثناء فحص حزم Unity —
    حجم بعد الفك غير معقول من حزمة تالفة أو مشفّرة يُطلب من lz4 فيتوقف البرنامج كله. يُرفض قبل الفك."""

    def test_absurd_size_rejected(self):
        with self.assertRaises(ValueError):
            APP._lz4_decompress(b"\x10a", 3 << 30)
        with self.assertRaises(ValueError):
            APP._lz4_decompress(b"\x10a", -1)
        self.assertEqual(APP._lz4_decompress(b"\x10a", 1), b"a")


class PrepareWholeFolder(unittest.TestCase):
    """My Shrine Maiden Sister: النسخ الاحتياطية تُنسخ واحدة واحدة أثناء الاستخراج، فأول ملف يُحكم عليه وحده
    («f» مرتان فقط ← ليس رمزاً) فتُرسل تعابير الوجه للترجمة. الآن تُنسخ كلها قبل الاستخراج."""

    def test_ids_from_all_files(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        d = os.path.join(g, "scenario")
        os.makedirs(d)
        _write(os.path.join(d, "a.json"), json.dumps({"default": [{"f": "worried", "m": "First line of the story."},
                                                                  {"f": "smile", "m": "Second line here."}]}))
        _write(os.path.join(d, "b.json"), json.dumps({"default": [{"f": ("worried", "smile")[i % 2],
                                                                   "m": "Line %d of text." % i} for i in range(8)]}))
        info = {"root": g, "engine": "custom", "files": [os.path.join(d, "a.json"), os.path.join(d, "b.json")]}
        proj = APP.prepare_in_place(info, lambda *a: None)
        got = {v for f in proj.files for _, v in f["entries"]}
        self.assertNotIn("worried", got)
        self.assertIn("First line of the story.", got)


class GodotPollutedWork(unittest.TestCase):
    """Sentry GAME-ARABIZER-APP-C: «تحديث التعريب» في My Shrine Maiden Sister أعطى «لا توجد نصوص»: ملفات العمل
    المستخرجة من الأرشيف كانت مترجمة من تعريب سابق، ونسختها الاحتياطية أُخذت منها وهي مترجمة. ملفات العمل تُستخرج
    من الأرشيف الأصلي (النسخة الاحتياطية) كلما وُجد فيها عربي، والنسخة الاحتياطية العربية لملف صار نظيفاً تُستبدل."""

    def test_reextract_from_original(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        pck = os.path.join(g, "game.exe")
        _write(pck, "translated pack")
        orig = os.path.join(g, APP.BACKUP_DIR, "game.exe")
        work = os.path.join(g, "_arabizer_work", "godot")
        dst = os.path.join(work, "s", "a.json")
        bdst = os.path.join(g, APP.BACKUP_DIR, "_arabizer_work", "godot", "s", "a.json")
        for d_ in (os.path.dirname(dst), os.path.dirname(bdst)):
            os.makedirs(d_, exist_ok=True)
        _write(orig, "original pack")
        _write(dst, json.dumps({"default": [{"m": "مرحبا بك"}]}, ensure_ascii=False))
        _write(bdst, json.dumps({"default": [{"m": "مرحبا بك"}]}, ensure_ascii=False))
        ent = {"path": "res://s/a.json"}
        old_open, old_read = APP.pck_open, APP.pck_read
        seen = []
        try:
            APP.pck_open = lambda p_: {"files": [ent]}
            APP.pck_read = lambda p_, e: (seen.append(p_), json.dumps({"default": [{"m": "Hello there friend."}]}).encode())[1]
            info = {"root": g, "engine": "godot4", "pck": pck, "work": work, "pck_files": ["res://s/a.json"],
                    "files": [dst, pck]}
            proj = APP.prepare_in_place(info, lambda *a: None)
        finally:
            APP.pck_open, APP.pck_read = old_open, old_read
        self.assertEqual(seen, [orig])  # من الأرشيف الأصلي لا المترجم
        got = {v for f in proj.files for _, v in f["entries"]}
        self.assertEqual(got, {"Hello there friend."})


class PatchNotes(unittest.TestCase):
    """كل إصدار له ملاحظات تحديث يقرؤها المستخدم في الإعدادات."""

    def test_current_version_has_notes(self):
        n = APP.patch_notes_for()
        self.assertIsNotNone(n, "أضف ملاحظات الإصدار %s في أول PATCH_NOTES (src/core/patch_notes.py)" % APP.VERSION)
        self.assertTrue(n["items"] and all(i.strip() for i in n["items"]))
        self.assertEqual(APP.PATCH_NOTES[0]["v"], APP.VERSION)

    def test_since(self):
        vs = lambda ns: [n["v"] for n in ns]  # noqa: E731
        self.assertEqual(vs(APP.patch_notes_since("5.119.0", "5.119.2")), ["5.119.2", "5.119.1"])
        self.assertEqual(vs(APP.patch_notes_since(None, "5.119.2")), ["5.119.2"])
        self.assertEqual(APP.patch_notes_since("5.119.2", "5.119.2"), [])
        self.assertEqual(vs(APP.patch_notes_since("5.117.0", "5.117.1")), ["5.117.1"])

    def test_kind_and_order(self):
        self.assertEqual(APP.patch_kind({"v": "5.120.0"}), "big")
        self.assertEqual(APP.patch_kind({"v": "5.119.2"}), "hotfix")
        self.assertEqual(APP.patch_kind({"v": "5.114.1", "kind": "big"}), "big")
        vs = [tuple(int(x) for x in n["v"].split(".")) for n in APP.PATCH_NOTES]
        self.assertEqual(vs, sorted(vs, reverse=True))


class UnityMacApp(unittest.TestCase):
    """تقرير Love Esquire: لعبة Unity للماك (قبل 2019، بلا UnityPlayer.dylib) داخل مجلد Steam بجانبها لا شيء:
    لم تُعرف، والبحث في المجلد الفرعي الوحيد (.app) كان يعيد للمجلد نفسه بلا نهاية."""

    def test_detect_without_unityplayer(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        d = os.path.join(g, "Love Esquire.app", "Contents", "Resources", "Data")
        os.makedirs(os.path.join(d, "Managed"))
        os.makedirs(os.path.join(g, "Love Esquire.app", "Contents", "MacOS"))
        with open(os.path.join(d, "globalgamemanagers"), "wb") as f:
            f.write(b"2019.4.40f1\0")
        self.assertEqual(APP.detect_game(g)["engine"], "unity")
        self.assertEqual(APP.detect_game(os.path.join(g, "Love Esquire.app"))["engine"], "unity")
        self.assertEqual(APP.unity_info(g)["data"], d)

    def test_unknown_app_does_not_loop(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        os.makedirs(os.path.join(g, "Some.app", "Contents", "MacOS"))
        self.assertEqual(APP.detect_game(g)["engine"], "custom")


def _fake_7z(payload=b"x" * 64):
    """أرشيف 7z بترويسة صحيحة (التوقيع، مجموع الترويسة، الطول) ومحتوى وهمي: يكفي لإيجاده داخل مثبّت."""
    import struct
    import zlib
    tail = struct.pack("<QQI", len(payload) - 8, 8, 0)
    return b"7z\xbc\xaf\x27\x1c\x00\x04" + struct.pack("<I", zlib.crc32(tail) & 0xffffffff) + tail + payload


class FakeSleep(unittest.TestCase):
    def test_other_threads_do_not_consume_steps(self):
        import time
        got = []
        with fake_sleep(got.append):
            t = threading.Thread(target=lambda: time.sleep(0.01))
            t.start()
            t.join()
            time.sleep(5)
        self.assertEqual(got, [5])

    def test_every_test_uses_it(self):
        src = open(os.path.abspath(__file__), encoding="utf-8").read()
        self.assertNotIn('APP.time, "sl' + 'eep"', src)


class AccountCheckState(unittest.TestCase):
    """جهاز المستخدم (5.157.1): Steam في «المنصات» يقول «لا يمكن الوصول» منذ يومين وقائمة ألعابه لم تتجدد منذ
    الدخول. رسالة انتهاء دخول ستيم («انتهى دخول ستيم») لم تطابق نمط «انتهت»، فعُدّت مشكلة شبكة بدل «ادخل من جديد»،
    ولا أثر للخطأ في أي سجل."""

    def test_expired_login_is_not_a_network_problem(self):
        st = APP.store_check_state
        self.assertEqual(st(APP.StoreError("انتهى دخول Steam. اخرج من Steam ثم ادخل من جديد.")), "bad")
        self.assertEqual(st(APP.StoreError("LOGIN")), "bad")
        self.assertEqual(st(APP.StoreError("انتهت جلسة Epic. اربط الحساب من جديد.")), "bad")
        self.assertEqual(st(APP.StoreError("HTTP 401")), "bad")
        self.assertEqual(st(APP.StoreError("لم يُرجع Steam ألعاب حسابك. حاول «تحديث القوائم» بعد قليل.")), "net")
        self.assertEqual(st(OSError("nodename nor servname provided")), "net")

    def test_failed_check_is_logged(self):
        log = os.path.join(APP.CACHE_DIR, "logs", "accounts.log")
        if os.path.exists(log):
            os.remove(log)
        self.assertEqual(APP.store_check_state(APP.StoreError("HTTP 429 Too Many Requests"), "steam"), "net")
        self.assertIn("steam: StoreError('HTTP 429 Too Many Requests')", open(log, encoding="utf-8").read())


class ElectronInstaller(unittest.TestCase):
    """تقرير My 4 Housemates («ادعم لي هذا النوع من الألعاب»): المجلد فيه مثبّت electron-builder فقط
    (‎My 4 Housemates exe/My 4 Housemates Setup 0.1.0.exe‎ بحجم 1.4 GB، وبجانبه سجلات بناء صغيرة). المثبّت NSIS وفي
    داخله اللعبة أرشيف 7z كما هو (تُحقق منه على مثبّت electron-builder حقيقي): يُستخرج بلا تشغيل المثبّت."""

    def _installer(self, d, name="My 4 Housemates Setup 0.1.0.exe", packs=1):
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, name)
        body = b"MZ" + b"\0" * 3000 + b"\xef\xbe\xad\xdeNullsoftInst" + b"\1" * 500
        body += b"7z\xbc\xaf\x27\x1c" + b"\0" * 40  # توقيع عارض بلا ترويسة صحيحة
        for i in range(packs):
            body += b"\2" * 100 + _fake_7z(bytes([65 + i]) * 5000)
        with open(p, "wb") as f:
            f.write(body + b"\3" * 50)
        return p

    def test_packages_found_inside_the_installer(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        exe = self._installer(g, packs=2)
        packs = APP.nsis_app_packages(exe)
        self.assertEqual(len(packs), 2)
        data = open(exe, "rb").read()
        for (off, size), ch in zip(packs, b"AB"):
            self.assertEqual(data[off:off + size], _fake_7z(bytes([ch]) * 5000))
        _write(os.path.join(g, "plain.exe"), "MZ" + "x" * 5000)
        self.assertEqual(APP.nsis_app_packages(os.path.join(g, "plain.exe")), [])

    def test_installer_folder_offers_unpack_and_unpacks(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        sub = os.path.join(g, "My 4 Housemates exe")
        exe = self._installer(sub)
        _write(os.path.join(g, ".arabizer_id"), "x")
        for n in ("build-exe.log", "builder-debug.yml", "builder-effective-config.yaml", "app-smoke.out.log",
                  "My 4 Housemates Setup 0.1.0.exe.blockmap"):
            _write(os.path.join(sub, n), "small")
        self.assertEqual(APP.game_dir_archives(g), [exe])
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "custom")
        self.assertIn("مثبّت", info["note"])
        _write(os.path.join(sub, "notes.exe"), "MZ" + "y" * 100)  # برنامج عادي صغير ليس مثبّتاً
        self.assertEqual(APP.game_dir_archives(g), [exe])
        got = []

        def extract(part, dest, log=print):  # مكان أداة الفك: تكتب لعبة Electron كما في المثبّت الحقيقي (asar: false)
            got.append(open(part, "rb").read())
            os.makedirs(os.path.join(dest, "resources", "app"), exist_ok=True)
            _write(os.path.join(dest, "resources", "app", "package.json"), '{"name": "my4housemates", "main": "electron/main.js"}')
            _write(os.path.join(dest, "My 4 Housemates.exe"), "MZ")
            _write(os.path.join(dest, "version"), "31.7.7")
            _write(os.path.join(dest, "LICENSES.chromium.html"), "x")
            return True
        with mock.patch.object(APP, "_extract_7z", extract):
            APP.game_unpack(g, exe)
        self.assertEqual(got, [_fake_7z(b"A" * 5000)])  # الأرشيف وحده، لا بقية المثبّت
        self.assertTrue(os.path.isfile(os.path.join(g, "resources", "app", "package.json")))
        self.assertEqual(APP.detect_game(g)["engine"], "electron")
        self.assertFalse([n for n in os.listdir(tempfile.gettempdir()) if n.startswith("arabizer_sfx_")])
        # مثبّت بلا أرشيف لعبة داخله: رسالة واضحة، لا صمت
        bad = os.path.join(sub, "Other Setup.exe")
        _write(bad, "MZ" + "z" * 9000)
        with self.assertRaises(APP.StoreError):
            APP.game_unpack(g, bad)


class ItchPendingDownload(unittest.TestCase):
    """تقارير Tales of Androgyny و18+ Futa Quest (ستيم دك): المجلد فيه _download/اللعبة.rar فقط."""

    def test_archive_in_download_dir(self):
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        os.makedirs(os.path.join(g, "_download"))
        _write(os.path.join(g, ".arabizer_id"), "x")
        a = os.path.join(g, "_download", "Tales of Androgyny Linux.rar")
        _write(a, "Rar!")
        self.assertEqual(APP.game_dir_archives(g), [a])
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "custom")
        self.assertIn("Tales of Androgyny Linux.rar", info["note"])


class SilentGameProblem(unittest.TestCase):
    """مشكلة لعبة تصل للمطوّر بلا تقرير من اللاعب: مرة لكل لعبة، بلا مسارات."""

    def test_once_per_game_and_no_paths(self):
        sent = []
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        _write(os.path.join(g, "data_s.bin"), "x")
        _write(os.path.join(g, "game_s.exe"), "MZ")
        with mock.patch.object(APP, "telemetry_enabled", lambda: True), \
                mock.patch.object(APP, "_tel_send", lambda ev, wait=False: sent.append(ev) or True):
            shape = APP.tel_folder_shape(g)
            APP.tel_game_problem("unknown_engine", "Castle in the Clouds", "custom", "", shape)
            APP.tel_game_problem("unknown_engine", "Castle in the Clouds", "custom", "", shape)
        self.assertEqual(len(sent), 1)
        ev = json.dumps(sent[0], ensure_ascii=False)
        self.assertIn("Castle in the Clouds", ev)
        self.assertIn(".bin", ev)
        self.assertNotIn(g, ev)
        self.assertEqual(sent[0]["fingerprint"], ["game:unknown_engine:custom:Castle in the Clouds"])


class NamesInTexts(unittest.TestCase):
    """قاموس اللعبة التلقائي: أسماء من النصوص نفسها لأي محرك."""

    def test_names(self):
        texts = ["I went to see Jessika at the castle.", "Tell Jessika the curse is real.",
                 "Where did Jessika go?", "Jessika is late.", "Hope you are fine.", "There is hope for Hope Town.",
                 "We met Mom yesterday, said Mom to Mom.", "Valeria: Come with me.", "Valeria: Now!",
                 "Run to Ellswyn now.", "The road to Ellswyn is long.", "Back in Ellswyn they wait.",
                 "Is it Monday again? Yes, Monday comes and Monday goes.", "Ask the Captain, the captain knows."]
        n = APP.names_in_texts(texts)
        self.assertIn("Jessika", n)
        self.assertIn("Ellswyn", n)
        self.assertIn("Valeria", n)
        for bad in ("Hope", "Mom", "Captain", "Where", "Tell", "Monday"):
            self.assertNotIn(bad, n)


class SteamShortcut(unittest.TestCase):
    """ستيم دك: الألعاب المعرّبة من خارج Steam تُضاف لمكتبته (shortcuts.vdf) دون لمس الموجود."""

    def test_add_keep_existing_and_no_duplicate(self):
        st = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, st, True)
        cfgd = os.path.join(st, "userdata", "123", "config")
        os.makedirs(cfgd)
        old = APP._vdf_entry(0, [("appid", 0x80000001), ("AppName", "Heroic"), ("Exe", '"/usr/bin/heroic"'),
                                 ("LaunchOptions", ""), ("tags", {"0": "x"})])
        with open(os.path.join(cfgd, "shortcuts.vdf"), "wb") as f:
            f.write(b"\x00shortcuts\x00" + old + b"\x08\x08")
        cover = os.path.join(st, "c.png")
        _write(cover, "png")
        with mock.patch.object(APP, "steam_roots", lambda: [st]):
            opts = '"/a/arabizer.py" play "/g/Futa Quest"'
            n = APP.steam_add_shortcut("Futa Quest", "/usr/bin/python3", "/a", opts, {"grid": {"p": cover}})
            self.assertEqual(n, 1)
            self.assertEqual(APP.steam_add_shortcut("Futa Quest", "/usr/bin/python3", "/a", opts), 1)
        scs = APP.steam_shortcuts(os.path.join(cfgd, "shortcuts.vdf"))
        self.assertEqual([s_["appname"] for s_ in scs], ["Heroic", "Futa Quest"])
        self.assertEqual(scs[1]["launchoptions"], opts)
        self.assertEqual(scs[1]["exe"], '"/usr/bin/python3"')
        aid = APP._shortcut_appid({"exe": '"/usr/bin/python3"', "appname": "Futa Quest"})
        self.assertEqual(scs[1]["appid"], aid)
        self.assertTrue(os.path.isfile(os.path.join(cfgd, "grid", "%dp.png" % aid)))
        self.assertTrue(os.path.isfile(os.path.join(cfgd, "shortcuts.vdf.arabizer_bak")))

    def test_new_file_and_play_command(self):
        st = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, st, True)
        os.makedirs(os.path.join(st, "userdata", "9", "config"))
        with mock.patch.object(APP, "steam_roots", lambda: [st]):
            self.assertEqual(APP.steam_add_shortcut("G", "/py", "/a", "x play y"), 1)
        self.assertEqual(len(APP.steam_shortcuts(os.path.join(st, "userdata", "9", "config", "shortcuts.vdf"))), 1)
        with mock.patch.object(APP, "gui", lambda: 7):
            self.assertEqual(APP.cli(["play", "/g/x"]), 7)
        self.assertEqual(APP.PLAY_ON_START[0], os.path.abspath("/g/x"))
        APP.PLAY_ON_START[0] = None


class VnJsonEngine(unittest.TestCase):
    """Project Ville: «لم يتعرف على محرك اللعبة» — قصة HTML بملفات JSON (index.html فيه vn-project)."""

    def test_detect_extract_write_launch(self):
        g = os.path.join(HOME, "PV")
        os.makedirs(os.path.join(g, "data", "scenes"), exist_ok=True)
        os.makedirs(os.path.join(g, "assets"), exist_ok=True)
        open(os.path.join(g, "index.html"), "w").write('<meta name="vn-project" content="x"><script src="./assets/a.js"></script>')
        scene = {"id": "s1", "title": "Demo — Car ride", "steps": [
            {"type": "dialogue", "character_id": "c1", "text": "Did you eat on the train?"},
            {"type": "choice", "prompt": "Pick one", "options": [{"text": "\"Not really.\"", "steps": []}]},
            {"type": "show_background", "background_id": "bg1"}]}
        json.dump(scene, open(os.path.join(g, "data", "scenes", "s1.json"), "w"))
        json.dump([{"id": "c1", "name": "Selene", "slug": "selene", "label": "door:Room"}],
                  open(os.path.join(g, "data", "characters.json"), "w"))
        json.dump([{"id": "a", "file_path": "/x.ogg"}], open(os.path.join(g, "data", "audio.json"), "w"))
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "vnjson")
        self.assertFalse(any(f.endswith("audio.json") for f in info["files"]))
        sf = os.path.join(g, "data", "scenes", "s1.json")
        h = APP.handler_for(sf)
        got = [v for _, v in h.extract(sf)]
        self.assertEqual(got, ["Did you eat on the train?", "Pick one", '"Not really."'])
        cf = os.path.join(g, "data", "characters.json")
        self.assertEqual([v for _, v in APP.handler_for(cf).extract(cf)], ["Selene"])
        h.write(sf, sf, {k: "ع" for k, _ in h.extract(sf)})
        d = json.load(open(sf, encoding="utf-8"))
        self.assertEqual((d["steps"][0]["text"], d["title"], d["steps"][2]["background_id"]), ("ع", "Demo — Car ride", "bg1"))
        how = APP.find_launch({"path": g, "engine": "vnjson"})
        self.assertEqual((how["kind"], how.get("html_app")), ("nwjs", True))


    def test_names_that_are_identifiers_stay(self):
        # تقرير Project Ville (5.148.0، «مشكلة بعد التعريب»): الشخصية ظهرت بلا ملابسها بعد التعريب.
        # من ملفات اللعبة على جهاز المستخدم: كل "name" في characters كان يُترجم، ومنها اسم الزي "Clothes" واسم
        # التعبير "glad"، واللعبة تطلبهما بالاسم نفسه ("outfit": "Clothes"، expressions.names) فلا تجدهما بعد الترجمة.
        g = os.path.join(HOME, "PV2")
        os.makedirs(os.path.join(g, "data", "characters"), exist_ok=True)
        os.makedirs(os.path.join(g, "data", "scenes"), exist_ok=True)
        open(os.path.join(g, "index.html"), "w").write('<meta name="vn-project" content="x">')
        ch = {"id": "c1", "name": "Clair", "description": "Clair is your aunt and she is kind.",
              "views": [{"id": "v1", "name": "Clair", "spine": {"name": "Clair"}}],
              "spine_objects": [{"name": "Clair"}],
              "outfits": [{"id": "o1", "name": "Clothes"}, {"id": "o2", "name": "Unused Robe"}],
              "expressions": [{"id": "e1", "name": "glad"}],
              "routine": [{"id": "r1", "outfit": "Clothes", "activities": [{"name": "Watch TV with Clair"}]}],
              "chapters": [{"id": "arrival", "name": "Arrival", "steps": [{"id": "s", "name": "Before coffee", "hint": "Get some sleep."}]}],
              "repeatables": [{"name": "Text her"}]}
        cf = os.path.join(g, "data", "characters", "c1.json")
        json.dump(ch, open(cf, "w"))
        json.dump([ch], open(os.path.join(g, "data", "characters.json"), "w"))
        json.dump({"id": "s1", "steps": [{"type": "show_character", "expressions": {"names": ["neutral", "glad"]}},
                                         {"type": "dialogue", "text": "Arrival"}]},
                  open(os.path.join(g, "data", "scenes", "s1.json"), "w"))
        json.dump([{"id": "i1", "name": "Blanket over Clair"}, {"id": "i2", "name": "Arrival"}],
                  open(os.path.join(g, "data", "items.json"), "w"))
        want = ["Clair", "Clair is your aunt and she is kind.", "Watch TV with Clair", "Arrival", "Before coffee",
                "Get some sleep.", "Text her"]
        self.assertEqual([v for _, v in APP.handler_for(cf).extract(cf)], want)  # ما يراه اللاعب فقط
        af = os.path.join(g, "data", "characters.json")
        self.assertEqual([v for _, v in APP.handler_for(af).extract(af)], want)
        itf = os.path.join(g, "data", "items.json")  # نص معروض ("text") بالقيمة نفسها لا يمنع ترجمة الاسم
        self.assertEqual([v for _, v in APP.handler_for(itf).extract(itf)], ["Blanket over Clair", "Arrival"])
        h = APP.handler_for(cf)
        h.write(cf, cf, {k: "ع" for k, _ in h.extract(cf)})
        d = json.load(open(cf, encoding="utf-8"))
        self.assertEqual((d["name"], d["outfits"][0]["name"], d["outfits"][1]["name"], d["expressions"][0]["name"],
                          d["views"][0]["name"], d["views"][0]["spine"]["name"], d["routine"][0]["outfit"]),
                         ("ع", "Clothes", "Unused Robe", "glad", "Clair", "Clair", "Clothes"))


class UnityWebGLLaunch(unittest.TestCase):
    """تقرير Amelia HoneySun (5.148.2، «لا تجد المشغل»): لعبة Unity بنسخة المتصفح من itch.io (index.html و Build/‎*.wasm)."""

    def test_browser_build_runs_as_html_app(self):
        g = os.path.join(HOME, "WebGLGame")
        os.makedirs(os.path.join(g, "Build"), exist_ok=True)
        os.makedirs(os.path.join(g, "TemplateData"), exist_ok=True)
        _write(os.path.join(g, "index.html"), '<script src="Build/HoneySun.loader.js"></script>')
        for n in ("HoneySun.loader.js", "HoneySun.framework.js", "HoneySun.wasm", "HoneySun.data"):
            _write(os.path.join(g, "Build", n), "x")
        self.assertTrue(APP.unity_webgl_dir(g))
        how = APP.find_launch({"path": g, "engine": "custom"})
        self.assertEqual((how["kind"], how["target"], how.get("html_app")), ("nwjs", g, True))
        self.assertIsNone(APP.find_launch({"path": g, "engine": "custom", "native": False}))
        info = APP.detect_game(g)  # «لا تتعرّب، وش السالفة»: السبب بالاسم لا «محرك غير معروف»
        self.assertEqual((info["engine"], info["files"]), ("custom", []))
        self.assertIn("Unity", info["note"])
        self.assertIn("ترجمة الشاشة", info["note"])
        self.assertNotIn("لم أتعرف", info["note"])
        os.remove(os.path.join(g, "Build", "HoneySun.loader.js"))  # صفحة HTML عادية فيها مجلد Build: ليست لعبة Unity
        os.remove(os.path.join(g, "Build", "HoneySun.wasm"))
        self.assertFalse(APP.unity_webgl_dir(g))


class AliceSoftSystem4(unittest.TestCase):
    """Dohna Dohna: «لا يتعرف على اللعبة» — AliceSoft System 4: رسائل ‎.ain‎ (MSG1) + خط ‎.fnl‎ بلا عربية."""

    def _game(self):
        import struct
        import zlib
        g = os.path.join(HOME, "Dohna")
        os.makedirs(g, exist_ok=True)
        open(os.path.join(g, "AliceStart.ini"), "w").write('GameName\t= "Dohna"\nCodeName\t= "game.ain"\n')
        lines = [b'"...Hey there, Lieutenant. You wander off', b'from your buddies and get lost?"',
                 b'"Tell that sniper to cease fire." ', b"\x81\xa5"]
        msg = b"MSG1" + struct.pack("<II", len(lines), 0)
        for m in lines:
            msg += struct.pack("<I", len(m)) + bytes((x + 0x60 + k) & 0xFF for k, x in enumerate(m))
        data = b"VERS" + struct.pack("<I", 14) + b"CODE" + struct.pack("<I", 4) + b"\0" * 4 + msg + \
            b"MAIN" + struct.pack("<i", -1) + b"STR0" + struct.pack("<I", 1) + b"m_name\0"
        z = zlib.compress(data)
        open(os.path.join(g, "game.ain"), "wb").write(b"AI2\0" + struct.pack("<III", 0, len(data), len(z)) + z)
        # خط FNA: وجه واحد بارتفاع 32، كل الحروف فارغة عدا H
        h, ng = 32, 8994
        blank = zlib.compress(b"\0" * 4 * h)
        hb = bytearray(4 * h)
        for y in range(8, 26):
            hb[(h - 1 - y) * 4] = 0b11000000
            hb[(h - 1 - y) * 4 + 1] = 0b00110000
        hz = zlib.compress(bytes(hb))
        tbl_end = 20 + 4 + 12 + 10 * ng
        tab = bytearray()
        for i in range(ng):
            if i == ord("H") - 0x20:
                tab += struct.pack("<HII", 14, tbl_end + len(blank), len(hz))
            else:
                tab += struct.pack("<HII", 10, tbl_end, len(blank))
        body = struct.pack("<I", 1) + struct.pack("<III", h, 5, ng) + bytes(tab) + blank + hz
        head = b"FNA\0" + struct.pack("<III", 0, 20 + len(body), tbl_end - 16) + struct.pack("<I", 1)
        open(os.path.join(g, "game.fnl"), "wb").write(head[:16] + struct.pack("<I", 1) + body)
        return g

    def test_detect_extract_write_font(self):
        g = self._game()
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "system4")
        ain = os.path.join(g, "game.ain")
        self.assertIn(ain, info["files"])
        h = APP.handler_for(ain)
        ents = h.extract(ain)
        self.assertEqual([v for _, v in ents], ['"...Hey there, Lieutenant. You wander off from your buddies and get lost?"',
                                                '"Tell that sniper to cease fire."'])
        out = os.path.join(HOME, "out.ain")
        h.write(ain, out, {ents[0][0]: "مرحباً أيها الملازم، هل ضللت طريقك عن رفاقك؟", ents[1][0]: "أوقف القناص."})
        d0, _ = APP.s4_ain_load(ain)
        d1, _ = APP.s4_ain_load(out)
        a0, a1 = APP.s4_messages(d0), APP.s4_messages(d1)
        self.assertEqual(len(a1[2]), 4)  # عدد الرسائل نفسه (الكود يشير إليها برقمها)
        self.assertEqual(d0[:a0[0]], d1[:a1[0]])
        self.assertEqual(d0[a0[1]:], d1[a1[1]:])  # بقية الأقسام كما هي
        self.assertTrue(a1[2][2].endswith(b" "))  # علامة نهاية الفقرة باقية
        self.assertEqual(a1[2][3], b"\x81\xa5")
        codes = set(APP.S4_MAP.values())
        b = a1[2][2]
        self.assertTrue(any(((b[i] << 8) | b[i + 1]) in codes for i in range(len(b) - 1)))
        self.assertEqual(APP.s4_glyph_index(0x82A0), 441)  # あ
        try:
            from PIL import ImageFont
        except ImportError:
            self.skipTest("Pillow غير مثبت")
        ttf = None
        for name in ("DejaVuSans.ttf", "Arial Unicode.ttf", "arial.ttf", "Arial.ttf"):
            try:
                ImageFont.truetype(name, 20)
                ttf = name
                break
            except OSError:
                pass
        if not ttf:
            self.skipTest("لا خط بحروف عربية")
        fnl = os.path.join(g, "game.fnl")
        dst = os.path.join(HOME, "out.fnl")
        n = APP.fnl_add_arabic(fnl, dst, [ttf], log=lambda *_: None)
        self.assertEqual(n, len(APP.S4_MAP))
        fonts, _e = APP.fnl_read_table(dst)
        g_alef = fonts[0][0]["glyphs"][APP.s4_glyph_index(APP.S4_MAP["\uFE8D"])]
        with open(dst, "rb") as fh:
            bm = APP._fnl_bitmap(fh, g_alef, 32)
        self.assertTrue(any(any(r) for r in bm))
        self.assertEqual(os.path.getsize(dst), __import__("struct").unpack_from("<I", open(dst, "rb").read(12), 8)[0])

    def test_f95_title_with_alert_count(self):
        self.assertEqual(APP.f95_title_parse("(7) Wolf RPG - Completed - Living With Sister: Monochrome Fantasy "
                                             "[v2.0.0 + DLC] [Inusuku] | F95zone")[0],
                         "Living With Sister: Monochrome Fantasy")


class ImportBlockedSite(unittest.TestCase):
    """«استيراد» من متجر Kagura Games: الموقع يرد 403 فظهر «المفتاح (API) غير صحيح» — نبحث في Steam باسم الرابط."""

    def test_403_falls_back_to_steam(self):
        import urllib.error
        old = (APP._http_page, APP._http, APP._media_steam)

        def blocked(url, **kw):
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        try:
            APP._http_page = blocked
            APP._http = lambda u, **kw: {"items": [{"id": 2370150, "name": "Living with Sister: Monochrome Fantasy"}]}
            APP._media_steam = lambda appid: {"source": "Steam", "appid": appid}
            r = APP.media_from_url("https://kaguragames.com/product/living-with-sister-monochrome-fantasy/")
            self.assertEqual(r["appid"], "2370150")
            APP._http = lambda u, **kw: {"items": []}
            with self.assertRaises(RuntimeError) as cm:
                APP.media_from_url("https://kaguragames.com/product/living-with-sister-monochrome-fantasy/")
            self.assertIn("kaguragames.com", str(cm.exception))
            self.assertNotIn("API", str(cm.exception))
        finally:
            APP._http_page, APP._http, APP._media_steam = old


class CleanGameNames(unittest.TestCase):
    """«صلّح موضوع الاسم بشكل عام»: أسماء من عناوين F95 وأسماء الملفات والمجلدات تُعرض نظيفة."""

    def test_names(self):
        cases = {
            "(7) Wolf RPG - Completed - Living With Sister: Monochrome Fantasy": "Living With Sister: Monochrome Fantasy",
            "Honey Kingdom — HoneyKingdom-0.2.5b-mac": "Honey Kingdom",
            "Edgefield — edgefield_v0.4.0_mac.zip": "Edgefield",
            "7 RPGM - Completed - Zombies Retreat": "Zombies Retreat",
            "Futa Family | free | 17.02.2025 Update": "Futa Family",
            "Family Taboobs-0.0.2-win": "Family Taboobs",
            "ntr-isekai-006-windows": "Ntr Isekai",
            "House Chores [PC] v1.3.1": "House Chores",
            "FutaDomWorld  futadomworld-mac.zip": "FutaDomWorld",
            "Rick and Morty - A way back home — RnM 4_4 MAC": "Rick and Morty - A way back home",
            "Project Ville - by FraMe": "Project Ville - by FraMe",
            "Fallout 76": "Fallout 76", "Unity of Command": "Unity of Command", "ANNO:Mutationem": "ANNO:Mutationem",
        }
        for a, b in cases.items():
            self.assertEqual(APP.clean_game_name(a), b, a)
        self.assertEqual(APP.clean_game_name("[18+] Futa Quest — Part III - Futa Quest 2.15", keep_part=True),
                         "Futa Quest — Part III 2.15")
        self.assertEqual(APP.clean_game_name("[18+] Futa Quest — FutaQuest(3) 2.25 Eng", keep_part=True), "Futa Quest — v2.25")

    def test_fix_library_keeps_user_names(self):
        items = APP.lib_load()
        try:
            APP.lib_save([{"path": "/x/a", "name": "(7) Wolf RPG - Completed - Game One"},
                          {"path": "/x/b", "name": "my_game-1.0-mac", "name_user": True}])
            APP.lib_fix_names()
            got = [x["name"] for x in APP.lib_load()]
            self.assertEqual(got, ["Game One", "my_game-1.0-mac"])
        finally:
            APP.lib_save(items)


class Telemetry(unittest.TestCase):
    """تقارير الأخطاء التلقائية (Sentry): المكان في src/، وإخفاء المسارات والمفاتيح، والإيقاف من الإعدادات."""

    def setUp(self):
        self.sent = []
        self.old = (APP._tel_send, dict(APP._TEL), set(APP._TEL["seen"]))
        APP._tel_send = lambda ev, wait=False, timeout=4: self.sent.append(ev) or True
        APP._TEL["seen"] = set()
        APP._TEL["sent"] = 0
        os.environ.pop("ARABIZER_NO_TELEMETRY", None)
        self.ci = {k: os.environ.pop(k, None) for k in ("CI", "GITHUB_ACTIONS")}

    def tearDown(self):
        APP._tel_send = self.old[0]
        APP._TEL.update(self.old[1])
        APP._TEL["seen"] = self.old[2]
        os.environ["ARABIZER_NO_TELEMETRY"] = "1"
        os.environ.update({k: v for k, v in self.ci.items() if v is not None})

    def test_exception_frames_map_to_src_and_scrub(self):
        home = os.path.expanduser("~")
        try:
            APP.s4_ain_load(os.path.join(home, "nope", "missing.ain"))
        except OSError:
            tp, val, tb = sys.exc_info()
        self.assertTrue(APP.tel_capture_exc(tp, val, tb, tags={"kind": "test"}))
        ev = self.sent[-1]
        fr = [f for f in ev["exception"]["values"][0]["stacktrace"]["frames"] if f["in_app"]][-1]
        self.assertEqual(fr["filename"], "src/engines/system4.py")
        src = open(os.path.join(H.REPO, "src", "engines", "system4.py"), encoding="utf-8").read().splitlines()
        self.assertIn("open(path", src[fr["lineno"] - 1])
        self.assertNotIn(home, json.dumps(ev, ensure_ascii=False))
        self.assertTrue(ev["release"].startswith("game-arabizer@"))
        self.assertFalse(APP.tel_capture_exc(tp, val, tb))  # نفس الخطأ لا يُرسل مرتين في الجلسة

    def test_secrets_hidden_and_disable(self):
        s = APP._tel_scrub("token=ghp_abcdefghijklmnopqrstuvwxyz12 cookie: xf_user=12345abcdef sk-ant-abcdefghijklmnopqrstu")
        for bad in ("ghp_abcdefghijklmnop", "12345abcdef", "sk-ant-abcdefghijklmn"):
            self.assertNotIn(bad, s)
        self.assertTrue(APP.tel_capture_msg("x", fingerprint="t1"))
        cfgp = os.path.join(os.path.expanduser("~"), ".game_arabizer.json")
        old = open(cfgp, encoding="utf-8").read()
        try:
            d = json.loads(old)
            d["telemetry"] = False
            open(cfgp, "w", encoding="utf-8").write(json.dumps(d))
            self.assertFalse(APP.telemetry_enabled())
            self.assertFalse(APP.tel_capture_msg("y", fingerprint="t2"))
        finally:
            open(cfgp, "w", encoding="utf-8").write(old)

    def test_prev_crash_summary(self):
        log = ("Game Arabizer 5.89.3 | darwin | Python 3.12\nFatal Python error: Segmentation fault\n\n"
               'Current thread 0x1 (most recent call first):\n  File "/x/arabizer.py", line 10 in web_login\n')
        self.assertTrue(APP.tel_report_prev_crash(log))
        ev = self.sent[-1]
        self.assertIn("Segmentation fault", ev["message"]["formatted"])
        self.assertEqual(ev["tags"]["crashed_version"], "5.89.3")
        self.assertEqual(ev["level"], "fatal")
        # الخيط المنهار يُكتب آخراً: لا يُنسب الانهيار إلى أول خيط في السجل (Sentry APP-T)
        self.assertTrue(APP.tel_report_prev_crash(
            "Game Arabizer 5.180.0\nFatal Python error: Segmentation fault\n\nThread 0x2 (most recent call first):\n"
            '  File "/x/selectors.py", line 415 in select\n\nCurrent thread 0x1 (most recent call first):\n'
            '  File "/x/arabizer.py", line 69157 in qt_gui\n\nExtension modules: shiboken6.Shiboken (total: 1)\n'))
        self.assertIn("(في qt_gui)", self.sent[-1]["message"]["formatted"])
        # Traceback عادي (أُرسل وقت حدوثه) في جلسة بلا CLEAN_EXIT ليس انهياراً
        self.assertFalse(APP.tel_report_prev_crash("Game Arabizer 5.91.0\nTraceback (most recent call last):\n"
                                                   "AttributeError: 'bool' object has no attribute 'cancel'\n"))


class DownloadSpeed(unittest.TestCase):
    """«قيم التحميل غير واقعية»: 78.2 GB/ث وباقٍ 7 ث لتنزيل F95 — أحداث تصل دفعة واحدة."""

    def test_burst_events_do_not_explode(self):
        st = {}
        t0 = 1000.0
        MB = 1024 * 1024
        # 10 MB/ث حقيقية، لكن الأحداث تصل كل ثانيتين دفعة واحدة بفارق 1ms
        for i in range(1, 11):
            for k in range(5):
                sp = APP.dl_speed_update(st, int((i * 2 + k * 0.4) * 10 * MB), now=t0 + i * 2 + k * 0.001)
        self.assertLess(sp, 15 * MB)
        self.assertGreater(sp, 5 * MB)

    def test_eta_units(self):
        self.assertEqual(APP.fmt_eta(7), "7s")
        self.assertEqual(APP.fmt_eta(200), "3m 20s")
        self.assertEqual(APP.fmt_eta(120), "2m")
        self.assertEqual(APP.fmt_eta(8100), "2h 15m")
        self.assertEqual(APP.fmt_eta(3600), "1h")
        self.assertEqual(APP.fmt_eta(100800), "1d 4h")

    def test_ltr_wrap(self):
        self.assertEqual(APP._ltr("94.1 MB"), "\u202a94.1 MB\u202c\u200f")

    def test_thumb_from_store_art_and_library(self):
        j = {"key": "itch:5#9", "base_key": "itch:5", "dest": os.path.join(HOME, "thumbgame")}
        self.assertIsNone(APP.dl_thumb_path(j))
        art = APP.store_art_path({"key": "itch:5"})
        os.makedirs(os.path.dirname(art), exist_ok=True)
        open(art, "wb").write(b"x" * 2000)
        try:
            self.assertEqual(APP.dl_thumb_path(j), art)
        finally:
            os.remove(art)
        os.makedirs(os.path.join(j["dest"], "Game"), exist_ok=True)
        cov = os.path.join(HOME, "cov.jpg")
        open(cov, "wb").write(b"y" * 2000)
        items = APP.lib_load()
        try:
            APP.lib_save(items + [{"path": os.path.join(j["dest"], "Game"), "name": "T", "cover": cov}])
            self.assertEqual(APP.dl_thumb_path(j), cov)
        finally:
            APP.lib_save(items)

    def test_restart_resets(self):
        st = {}
        APP.dl_speed_update(st, 500, now=0)
        APP.dl_speed_update(st, 900, now=2)
        self.assertEqual(APP.dl_speed_update(st, 10, now=3), 0.0)  # استئناف من البداية: لا سرعة سالبة


class NoNameCollisions(unittest.TestCase):
    """الملف المبني مساحة أسماء واحدة: دالتان بنفس الاسم في وحدتين تُلغي الثانية الأولى بصمت.
    هكذا تعطّل تثبيت Ollama: _extract_any (فك zip/tar.zst) طغت عليها _extract_any (فك RAR) في stores.py."""

    def test_no_duplicate_definitions(self):
        import ast
        src = open(os.path.join(H.REPO, "arabizer.py"), encoding="utf-8").read()
        dups = []

        def walk(body, ctx):
            seen = {}
            for n in body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    if n.name in seen:
                        dups.append("%s.%s (%d, %d)" % (ctx, n.name, seen[n.name], n.lineno))
                    seen[n.name] = n.lineno
                    walk(n.body, ctx + "." + n.name)
        walk(ast.parse(src).body, "")
        self.assertEqual(dups, [], "تعريفات مكررة يطغى آخرها على أولها")

    def test_ollama_extract_signature(self):
        import inspect
        self.assertIn("log", inspect.signature(APP._extract_any).parameters)


class ElectronGames(unittest.TestCase):
    """Son of Asia: «اللعبة لا تفتح» — لعبة Electron بنسخة ويندوز (SOA-electron-V89/، Electron 41.0.3)."""

    def _game(self):
        g = os.path.join(HOME, "Son of Asia")
        d = os.path.join(g, "SOA-electron-V89")
        os.makedirs(os.path.join(d, "resources", "app", "game"), exist_ok=True)
        os.makedirs(os.path.join(d, "assets", "standalone_content"), exist_ok=True)
        for n, c in (("version", "41.0.3"), ("LICENSES.chromium.html", "x"), ("chrome_100_percent.pak", "x"),
                     ("Son of Asia v89.exe", "MZ"), ("resources/app/package.json", '{"main": "game/index.js"}'),
                     ("resources/app/game/index.js", "require('electron')")):
            open(os.path.join(d, n), "w").write(c)
        return g, d

    SCENE = (
        'const { gt, gs } = require("../game/core");\n'
        'module.exports = function ($args) {\n'
        '  gs("menu_time");\n'
        '  returnPage += `<div class="button"><a href="javascript:;" onclick="exe(\'minutes+=15\');gt(\'A302_客厅\')">Pass the time</a></div>`;\n'
        '  returnPage += `<p>${$XJ.name}: Want to join us, ${my.name}? It\'s ${a > b ? "late" : "early"}.</p>`;\n'
        '  returnPage += "<p>She said \\"hello\\" to me.</p>";\n'
        '  lines.push(\'I don\\\'t know what to do now.\');\n'
        '  if ($args[1] == "menu_option_show") { x = 1; }\n'
        '  returnPage += `<p>Saturday ${go ? `<a href="javascript:gt(\'x\')">Night club</a>` : "the parlor"} trip</p>`;\n'
        '  var r = /["\'`]/g; // comment with "quotes" and `ticks`\n'
        '  if (who === "Eikawa Noa (Bar Deacon)") { x = { "Big key here": 1 }; }\n'
        '  $JBZS.name = "Eikawa Noa (Bar Deacon)";\n'
        '};\n')

    def test_scene_texts_roundtrip(self):
        g, d = self._game()
        js = os.path.join(d, "resources", "app", "js", "A302_客厅.js")
        os.makedirs(os.path.dirname(js), exist_ok=True)
        with open(js, "w", encoding="utf-8") as fh:
            fh.write(self.SCENE)
        info = APP.detect_game(g)
        self.assertIn(js, info["files"])
        h = APP.handler_for(js)
        self.assertIsInstance(h, APP.ElectronJsHandler)
        ents = dict((v, k) for k, v in h.extract(js))
        self.assertEqual(sorted(ents), sorted(["Pass the time", "Want to join us, {0}? It's {1}.",
                                               'She said "hello" to me.', "I don't know what to do now.",
                                               "Saturday", "Night club", "the parlor"]))
        tr = {ents["Pass the time"]: "مرّر الوقت",
              ents["Want to join us, {0}? It's {1}."]: "تنضم إلينا يا {0}؟ الوقت {1}.",
              ents['She said "hello" to me.']: 'قالت لي "مرحباً".',
              ents["I don't know what to do now."]: "لا أعرف ماذا أفعل الآن's",
              ents["Night club"]: "ملهى `ليلي`", ents["Saturday"]: "السبت"}
        out = os.path.join(HOME, "out.js")
        h.write(js, out, tr)
        with open(out, encoding="utf-8") as fh:
            got = fh.read()
        self.assertIn(">مرّر الوقت</a>", got)
        self.assertIn("onclick=\"exe('minutes+=15');gt('A302_客厅')\"", got)
        self.assertIn('<p>${$XJ.name}: تنضم إلينا يا ${my.name}؟ الوقت ${a > b ? "late" : "early"}.</p>', got)
        self.assertIn('"<p>قالت لي \\"مرحباً\\".</p>"', got)
        self.assertIn("'لا أعرف ماذا أفعل الآن\\'s'", got)
        self.assertIn('"menu_option_show"', got)  # المعرّفات لا تُترجم
        self.assertIn('<p>السبت ${go ? `<a href="javascript:gt(\'x\')">ملهى \\`ليلي\\`</a>` : "the parlor"} trip</p>', got)
        self.assertIn('var r = /["\'`]/g;', got)
        # الملف الناتج JavaScript صالح (إن وُجد node)
        import shutil as _sh
        if _sh.which("node"):
            import subprocess as _sp
            r = _sp.run(["node", "--check", out], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
        # ترجمة أضاعت متغيراً: يبقى الأصل
        h.write(js, out, {ents["Want to join us, {0}? It's {1}."]: "تنضم إلينا؟"})
        with open(out, encoding="utf-8") as fh:
            self.assertIn("Want to join us", fh.read())

    def test_assigned_dialogue_and_logic_values(self):
        """5.93.1: «جزء من النص لم يُترجم» — حوار يُسند لمتغير أو في قائمة أو يُعاد من دالة صار يُترجم،
        وما يُقارَن به في أي ملف آخر يبقى كما هو."""
        g, d = self._game()
        jd = os.path.join(d, "resources", "app", "js")
        os.makedirs(jd, exist_ok=True)
        a = os.path.join(jd, "a.js")
        with open(a, "w", encoding="utf-8") as fh:
            fh.write('text = "I finally get to stay at your place tonight.";\n'
                     'opts = ["Touch her", "Drink them under the table"];\n'
                     'const lines = { 6: () => "My period started, so no." };\n'
                     '$X.status = "Go to the beach";\n'
                     '$JM.name = "Kaede Karen (Stepmother)";\n'
                     'who = "Tono Miho (Empire Inspector)";\n'
                     'returnPage += `<p>${$XJ.name}: Nice to meet you!</p>`;\n')
        with open(os.path.join(jd, "b.js"), "w", encoding="utf-8") as fh:
            fh.write('if ($X.status == "Go to the beach") { gt("x"); }\n')
        with open(os.path.join(jd, "npc-portrait-key.cjs"), "w", encoding="utf-8") as fh:
            fh.write('const k = new Map([["Hebei Caihua (adopted daughter of a member of Parliament)", "x"]]);\n')
        with open(a, "a", encoding="utf-8") as fh:
            fh.write('const names = new Map([["河北彩花", "Hebei Caihua (adopted daughter of a member of Parliament)"]]);\n')
        APP.ElectronJsHandler.__dict__.get("_logic_cache", {}).clear()
        got = sorted(v for _, v in APP.handler_for(a).extract(a))
        self.assertEqual(got, sorted(["I finally get to stay at your place tonight.", "Touch her",
                                      "Drink them under the table", "My period started, so no.",
                                      "Nice to meet you!"]))
        info = APP.detect_game(g)
        self.assertIn(a, info["files"])

    def test_version_from_launcher_when_no_version_file(self):
        """My 4 Housemates على جهاز المستخدم (5.157.0): لعبة electron-builder بلا ملف «version»، فلم يُعرف إصدار
        Electron وشُغّلت بـ Wine (عملية الرسم تتوقف مراراً). الإصدار مكتوب في المشغّل نفسه (Electron/31.7.7)."""
        g, d = self._game()
        os.remove(os.path.join(d, "version"))
        exe = next(os.path.join(d, n) for n in os.listdir(d) if n.lower().endswith(".exe"))
        with open(exe, "wb") as f:
            f.write(b"MZ" + b"\0" * 70000 + b" Chrome/126.0.6478.234 Electron/31.7.7 Safari/537.36\0" + b"\0" * 5000)
        self.assertEqual(APP.electron_version(d), "31.7.7")
        with mock.patch.object(APP, "electron_runtime_version", lambda v: v):  # على الماك يُستبدل 31.7.7 (فحصه أدناه)
            self.assertEqual(APP.electron_plan(g), (os.path.join(d, "resources", "app"), "31.7.7"))
        if os.name != "nt":
            self.assertEqual(APP.find_launch({"path": g})["kind"], "electron")
        real_open = open

        def no_exe(path, *a, **k):
            assert not str(path).lower().endswith(".exe"), "المشغّل يُقرأ مرة واحدة"
            return real_open(path, *a, **k)
        with mock.patch("builtins.open", no_exe):
            self.assertEqual(APP.electron_version(d), "31.7.7")
        with open(exe, "wb") as f:  # مشغّل تغيّر (تحديث اللعبة): يُقرأ من جديد
            f.write(b"MZ" + b"\0" * 100 + b"Electron/33.2.0\0")
        self.assertEqual(APP.electron_version(d), "33.2.0")

    def test_game_with_builtin_arabic_says_so(self):
        """My 4 Housemates: حزمة Vite واحدة (dist/assets/index-*.js) فيها تسع لغات منها العربية. كان البرنامج يقول
        «لم أجد ملفات مشاهدها… استخدم ترجمة الشاشة»، واللعبة عربية من إعداداتها."""
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        app = os.path.join(g, "resources", "app")
        os.makedirs(os.path.join(app, "dist", "assets"))
        _write(os.path.join(g, "LICENSES.chromium.html"), "x")
        _write(os.path.join(g, "Game.exe"), "MZ Electron/31.7.7 ")
        _write(os.path.join(app, "package.json"), '{"main": "electron/main.cjs"}')
        js = os.path.join(app, "dist", "assets", "index-D9nPgYtX.js")
        _write(js, "".join('t({it:"Ricomincia %d",en:"Restart %d",ar:"ابدأ من جديد %d"});' % (i, i, i) for i in range(300)))
        info = APP.detect_game(g)
        self.assertEqual((info["engine"], info["files"]), ("electron", []))
        self.assertIn("العربية", info["note"])
        self.assertNotIn("ترجمة الشاشة", info["note"])
        _write(js, "".join('t({it:"Ricomincia %d",en:"Restart %d"});' % (i, i) for i in range(300)) + 't("مرحبا بالعالم")')
        self.assertIn("ترجمة الشاشة", APP.detect_game(g)["note"])  # كلمات عربية عابرة ليست لغة كاملة

    def test_mac_uses_newer_electron_when_macos_blocks_the_version(self):
        """My 4 Housemates على جهاز المستخدم (5.157.1): macOS قال «Malware Blocked and Moved to Trash — Electron.app»
        ونقل Electron 31.7.7 الرسمي إلى السلة (النظام يحجب هذا الملف بعينه؛ بلاغات مماثلة من مشاريع أخرى).
        لا نلتف على الحجب: اللعبة تُشغَّل بإصدار Electron أحدث يقبله النظام."""
        g, d = self._game()
        _write(os.path.join(d, "version"), "31.7.7")
        app = os.path.join(d, "resources", "app")
        with mock.patch.object(APP.sys, "platform", "darwin"):
            self.assertEqual(APP.electron_plan(g), (app, APP.ELECTRON_MAC_FALLBACK))
        with mock.patch.object(APP.sys, "platform", "linux"):
            self.assertEqual(APP.electron_plan(g), (app, "31.7.7"))  # الحجب في macOS وحده
        # إصدار آخر حجبه النظام لاحقاً: مجلده عندنا بقي بلا Electron.app (نُقل إلى السلة) ← الإصدار الأحدث
        _write(os.path.join(d, "version"), "33.4.0")
        home = os.path.join(APP.electron_home(), "33.4.0")
        self.addCleanup(shutil.rmtree, home, True)
        with mock.patch.object(APP.sys, "platform", "darwin"):
            self.assertEqual(APP.electron_plan(g), (app, "33.4.0"))  # لم يُثبَّت بعد: يُجرَّب كما هو
            os.makedirs(home)
            _write(os.path.join(home, "version"), "33.4.0")
            _write(os.path.join(home, "LICENSE"), "x")
            self.assertEqual(APP.electron_plan(g), (app, APP.ELECTRON_MAC_FALLBACK))
            os.makedirs(os.path.join(home, "Electron.app"))
            self.assertEqual(APP.electron_plan(g), (app, "33.4.0"))  # موجود: لم يُحجب

    def test_detect_and_launch_plan(self):
        g, d = self._game()
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "electron")
        plan = APP.electron_plan(g)
        self.assertEqual(plan, (os.path.join(d, "resources", "app"), "41.0.3"))
        if os.name != "nt":
            how = APP.find_launch({"path": g})
            self.assertEqual(how["kind"], "electron")
            self.assertEqual(how["ver"], "41.0.3")
            p, err = APP.launch_game({"path": g, "name": "Son of Asia"})
            self.assertEqual(err, "NEED_ELECTRON:41.0.3")  # يُجهَّز Electron ثم تعمل
        self.assertTrue(APP.electron_asset("41.0.3").startswith("electron-v41.0.3-"))

    def test_run_uses_installed_electron(self):
        if os.name == "nt":
            self.skipTest("Windows يشغّل ملف ‎.exe‎ مباشرة")
        g, d = self._game()
        ver = "41.0.3"
        exe_dir = os.path.join(APP.electron_home(), ver, "Electron.app", "Contents", "MacOS") \
            if sys.platform == "darwin" else os.path.join(APP.electron_home(), ver)
        os.makedirs(exe_dir, exist_ok=True)
        exe = os.path.join(exe_dir, "Electron" if sys.platform == "darwin" else "electron")
        open(exe, "w").write("#!/bin/sh\necho \"$@\" > \"$PWD/ran.txt\"\n")
        os.chmod(exe, 0o755)
        try:
            p, err = APP.launch_game({"path": g, "name": "Son of Asia"})
            self.assertIsNone(err)
            p.wait(10)
            with open(os.path.join(d, "ran.txt")) as fh:
                ran = fh.read()
            self.assertIn(os.path.join(d, "resources", "app"), ran)
        finally:
            __import__("shutil").rmtree(os.path.join(APP.electron_home(), ver), ignore_errors=True)


class F95ComAttachments(unittest.TestCase):
    """Son of Asia: «لم يجد … الصور» — صور F95 صارت على attachments.f95zone.com (لا ‎.to‎ فقط)."""

    def test_com_domain(self):
        self.assertEqual(APP._f95_img("https://preview.f95zone.com/2024/01/1_a.png"),
                         "https://attachments.f95zone.com/2024/01/1_a.png")
        self.assertEqual(APP._f95_img("//preview.f95zone.to/x/y.jpg"), "https://attachments.f95zone.to/x/y.jpg")


class ReportRunnerEvidence(unittest.TestCase):
    """تقرير NTR Isekai (5.105.0): سجل BepInEx في التقرير من أول تشغيل (12/12) لا من آخره، وسجل المشغّل المدمج
    وصل نهايته فقط (تحذيرات MoltenVK) بلا سطر الإعدادات. وتقرير Castle in the Clouds: محرك غير معروف بلا عيّنة
    من ملف بياناته. التقرير الآن: بداية السجل الطويل ونهايته، ووقت تعديل سجلات الإضافات مقابل آخر تشغيل،
    وبداية أكبر الملفات بالست عشري."""

    def test_stale_plugin_log_and_heads(self):
        import zipfile
        g = os.path.join(HOME, "report-evidence-game")
        os.makedirs(os.path.join(g, "BepInEx"), exist_ok=True)
        lp = os.path.join(g, "BepInEx", "LogOutput.log")
        _write(lp, "[Message: Preloader] BepInEx 6.0.0 - Game (12/12/2026 9:34:32 PM)\n")
        old = time.time() - 8 * 86400
        os.utime(lp, (old, old))
        with open(os.path.join(g, "data_s.bin"), "wb") as f:
            f.write(b"ARC1\x00\x01" + b"\x00" * 2000)
        logs = os.path.join(APP.CACHE_DIR, "logs")
        os.makedirs(logs, exist_ok=True)
        big = os.path.join(logs, "builtin_evidence_game.log")
        _write(big, "DirectX: 11 | DXVK: v1 | WINEDLLOVERRIDES=winhttp=n,b | WINEDEBUG=err+all,+loaddll\n" +
               "[mvk-warn] spam\n" * 30000 +
               '0024:trace:loaddll:build_module Loaded L"Z:\\g\\winhttp.dll" at 0000000180000000: native\n')
        try:
            out = APP.make_report({"name": "Evidence", "path": g, "engine": "custom", "last_played": time.time()})
            with zipfile.ZipFile(out) as z:
                log = z.read("logs/builtin_evidence_game.log")
                self.assertTrue(log.startswith(b"DirectX: 11"), log[:80])
                self.assertIn(b"bytes cut", log)
                self.assertIn("check", json.loads(z.read("game/update_check.json")))  # تقرير Chained Echoes
                mt = z.read("game/plugin_logs_mtime.txt").decode()
                self.assertIn("BepInEx/LogOutput.log\t%d" % int(old), mt)
            r = subprocess.run([sys.executable, os.path.join(H.REPO, "tools", "report_summary.py"), out, "--out",
                                os.path.join(HOME, "evidence-out")], capture_output=True, text=True)
            self.assertIn("أقدم من آخر تشغيل", r.stdout, r.stdout + r.stderr)
            self.assertIn("winhttp.dll\" at 0000000180000000: native", r.stdout)  # هل حمّل Wine إضافة BepInEx؟
        finally:
            os.remove(big)
        c = os.path.join(HOME, "report-custom-game")  # Castle in the Clouds: game_s.exe + data_s.bin
        os.makedirs(c, exist_ok=True)
        with open(os.path.join(c, "data_s.bin"), "wb") as f:
            f.write(b"ARC1\x00\x01" + b"\x00" * 2000)
        with open(os.path.join(c, "game_s.exe"), "wb") as f:
            f.write(b"MZ" + b"\x00" * 100)
        self.assertEqual(APP.detect_game(c).get("engine"), "custom")
        with zipfile.ZipFile(APP.make_report({"name": "Castle", "path": c, "engine": "custom"})) as z:
            heads = z.read("game/file_heads.txt").decode()
        self.assertIn("data_s.bin\t2006", heads)
        self.assertIn("41 52 43 31 00 01", heads)
        self.assertNotIn("game_s.exe", heads)


class ScreenChange(unittest.TestCase):
    """تقرير الماك: ترجمة الشاشة «تبدأ ثم تتوقف». سطر حوار جديد غيّر متوسط الصورة المصغّرة 0.19 فقط (الحد 1.2)
    فلم تُقرأ الشاشة بعد أول جملة. الآن تكفي خليتان تغيّرتا بوضوح."""

    def test_dialogue_line_change_detected(self):
        n = APP.SCREEN_SIG_SIZE[0] * APP.SCREEN_SIG_SIZE[1]
        old = bytes([40]) * n
        new = bytearray(old)
        for i in (4000, 4001, 4100):  # كلمات جديدة في صندوق الحوار: خلايا قليلة تغيّرت بقوة
            new[i] = 200
        self.assertLess(sum(abs(a - b) for a, b in zip(old, new)) / float(n), 1.2)  # المقياس القديم لا يراه
        self.assertTrue(APP.screen_changed(old, bytes(new)))
        blink = bytearray(old)
        blink[10] = 200  # مؤشر يومض: خلية واحدة لا تعيد القراءة
        self.assertFalse(APP.screen_changed(old, bytes(blink)))
        self.assertFalse(APP.screen_changed(old, old))
        self.assertTrue(APP.screen_changed(None, old))
        self.assertTrue(APP.screen_changed(old[:-1], old))


class AdaptiveOverlay(unittest.TestCase):
    """طلب المستخدم: خلفية ترجمة الشاشة تأخذ لون خلفية النص في اللعبة بدل الأسود."""
    W, H, P = 80, 24, 4

    def scene(self, bg, fg, fill=5):
        """منطقة نص: حروف وهمية (أعمدة) بلون fg فوق خلفية bg(x, y)."""
        out = bytearray()
        for y in range(self.H):
            for x in range(self.W):
                ink = self.P <= y < self.H - self.P and x % fill == 0
                out += bytes(fg if ink else bg(x, y))
        return bytes(out)

    def look(self, bg, fg, **k):
        return APP.text_look(self.scene(bg, fg, **k), self.W, self.H, self.P)

    def test_solid_box(self):
        for bg, fg in (((20, 30, 90), (255, 255, 255)), ((235, 220, 180), (70, 40, 20)), ((0, 0, 0), (255, 220, 0))):
            k = self.look(lambda x, y: bg, fg)
            self.assertEqual(set(c for line in k["bg"] for c in line), {bg})
            self.assertEqual(k["fg"], fg)

    def test_gradient_follows_sides(self):
        k = self.look(lambda x, y: (10 + x * 2, 20, 40), (255, 255, 255))
        self.assertLess(k["bg"][0][0][0], 40)
        self.assertGreater(k["bg"][0][-1][0], 140)

    def test_frame_line_ignored(self):
        # إطار أبيض فوق النص مباشرة (صندوق حوار ضيق): الخلفية تبقى لون الصندوق
        k = self.look(lambda x, y: (250, 250, 250) if y < self.P else (20, 30, 90), (255, 255, 255))
        self.assertEqual(set(c for line in k["bg"] for c in line), {(20, 30, 90)})

    def test_text_always_readable(self):
        k = self.look(lambda x, y: (128, 128, 128), (150, 150, 150))  # نص باهت في اللعبة
        self.assertGreaterEqual(min(APP.contrast(k["fg"], c) for c in k["bg"][0] + k["bg"][1]), 3.0)
        self.assertIsNone(APP.text_look(b"", 0, 0, 1))

    def test_text_erased_under_thick_letters(self):
        """حروف سميكة تملأ معظم المساحة (FINAL FANTASY VI): الخلفية تُؤخذ من فوق النص وتحته، لا أثر رمادي مكانه."""
        k = self.look(lambda x, y: (255, 255, 255), (0, 0, 0), fill=2)
        self.assertEqual(set(c for line in k["bg"] for c in line), {(255, 255, 255)})
        self.assertEqual(k["fg"], (0, 0, 0))

    def test_busy_art_gets_game_coloured_box(self):
        import random
        rnd = random.Random(1)
        art = [[(rnd.choice((110, 170, 230)), rnd.choice((50, 90)), 30) for _x in range(self.W)] for _y in range(self.H)]
        k = self.look(lambda x, y: art[y][x], (255, 255, 255), fill=3)
        flat = self.look(lambda x, y: (10 + x, 20, 40), (255, 255, 255))
        self.assertGreater(k["busy"], 20)
        self.assertLess(flat["busy"], 6)
        self.assertGreater(k["box"][0], k["box"][2] + 40)  # من لون الرسم (برتقالي) لا أسود
        self.assertGreaterEqual(APP.contrast(k["fg"], k["box"]), 4.5)

    def test_moving_scene(self):
        a, b = self.look(lambda x, y: (20, 30, 90), (255,) * 3), self.look(lambda x, y: (90, 30, 90), (255,) * 3)
        self.assertTrue(APP.look_moved(a, b))
        self.assertFalse(APP.look_moved(a, self.look(lambda x, y: (24, 32, 88), (255,) * 3)))

    def test_free_run_stops_at_frame(self):
        px = bytes([20, 30, 90] * 5 * 6 + [250, 250, 250] * 5 + [20, 30, 90] * 5 * 3)
        self.assertEqual(APP.free_run(px, 10, 5, (20, 30, 90)), 6)
        drift = b"".join(bytes([20 + i * 4, 30, 90] * 5) for i in range(10))
        self.assertEqual(APP.free_run(drift, 10, 5, (20, 30, 90)), 10)


class OverlayMenus(unittest.TestCase):
    """تقرير FINAL FANTASY VI (ماك 5.107.0): الشعار تُرجم وغطّى الرسم، ويد المؤشر قُرئت «LP» فاختفت وصارت الترجمة
    «خيوط تحميل LP»، والخيار الأصفر المحدد صار أسود، وأحجام القائمة مختلفة."""

    def scene(self, icon=True, bg=(255, 255, 255), fg=(255, 210, 0)):
        w, h = 120, 48
        px = [bg] * (w * h)
        if icon:  # يد: إطار داكن متصل بداخله أبيض
            for y in range(4, 44):
                for x in range(6, 46):
                    if x < 9 or x > 42 or y < 7 or y > 40:
                        px[y * w + x] = (20, 20, 20)
        for k in range(8):  # حروف
            for y in range(16, 34):
                for x in range(52 + k * 8, 57 + k * 8):
                    px[y * w + x] = fg
            for y in range(45, 48):  # أعلى السطر التالي في القائمة يدخل الهامش
                for x in range(52 + k * 8, 57 + k * 8):
                    px[y * w + x] = (0, 0, 0) if bg[0] else (255, 255, 255)
        return bytes(c for p in px for c in p), w, h

    def test_cursor_icon(self):
        self.assertEqual(APP.leading_icon(*self.scene()), (45, 16, 33))
        self.assertIsNone(APP.leading_icon(*self.scene(icon=False)))
        self.assertEqual(APP.leading_icon(*self.scene(bg=(0, 0, 120), fg=(255, 255, 255)))[0], 45)
        self.assertIsNone(APP.leading_icon(b"", 0, 0))
        for s in ("LP Load Game", "p° Load Game", "¿i Load Game", "LET Load Game"):  # من سجل المستخدم
            self.assertEqual(APP.strip_icon_text(s), "Load Game")
        self.assertEqual(APP.strip_icon_text("Load Game"), "Game")  # لا تُستدعى إلا مع أيقونة مؤكدة في الصورة
        self.assertEqual(APP.strip_icon_text("Options"), "Options")

    def test_logo_left_alone(self):
        menu = [{"lh": 50, "text": t} for t in ("New Game", "Extras", "Options", "Close")]
        logo = {"lh": 280, "text": "PINERZPANTASY VI"}
        ps = [logo] + menu
        self.assertEqual([p["text"] for p in ps if APP.is_logo(p, ps, 1762)], ["PINERZPANTASY VI"])
        mid = {"lh": 130, "text": "Chapter 1"}
        self.assertTrue(APP.is_logo(mid, [mid] + menu, 1762))
        self.assertFalse(APP.is_logo(mid, [mid], 1762))  # عنوان وحده على الشاشة يُترجم
        self.assertFalse(APP.is_logo(menu[0], menu, 1762))

    def test_highlight_keeps_hue(self):
        c = APP.readable((255, 210, 0), [(255, 255, 255)])
        self.assertGreaterEqual(APP.contrast(c, (255, 255, 255)), 3.0)
        self.assertGreater(c[0] - c[2], 100)  # ذهبي لا أسود
        self.assertEqual(APP.readable((255, 210, 0), [(0, 0, 90)]), (255, 210, 0))
        self.assertGreaterEqual(APP.contrast(APP.readable(None, [(0, 0, 0)]), (0, 0, 0)), 3.0)

    @staticmethod
    def it(x, y, w, h, text="خيار", n=1, base=(0, 0, 0)):
        return (x, y, w, h, h / float(n), n, text, {"base": base})

    def test_menu_groups(self):
        it = [self.it(912, 790, 170, 36), self.it(913, 862, 97, 30), self.it(911, 936, 117, 46), self.it(300, 900, 97, 36)]
        self.assertEqual(sorted(APP.screen_groups(it)), [("left", [0, 1, 2]), ("one", [3])])
        mid = [self.it(600 - w / 2, 300 + k * 60, w, 30) for k, w in enumerate((160, 90, 220))]
        self.assertEqual(APP.screen_groups(mid), [("center", [0, 1, 2])])
        row = [self.it(40 + k * 420, 1440, 140 + k * 20, 34 + k) for k in range(4)]  # أزرار أسفل شاشة Loren
        self.assertEqual(APP.screen_groups(row), [("row", [0, 1, 2, 3])])

    def test_dialogue_group(self):
        name, a, b = self.it(110, 577, 198, 36, "حارس القرية"), self.it(110, 627, 680, 31, "الشيخ ينتظرك منذ الفجر."), \
            self.it(108, 671, 723, 35, "خذ هذا السيف وغادر القرية قبل حلول الليل.")
        self.assertEqual(APP.screen_groups([name, a, b]), [("talk", [0, 1, 2])])
        plate = self.it(110, 577, 198, 36, "حارس القرية", base=(200, 160, 40))  # الاسم على لوحة وحدها يبقى فوقها
        self.assertEqual(sorted(APP.screen_groups([plate, a, b])), [("one", [0]), ("talk", [1, 2])])


class LorenColumns(unittest.TestCase):
    """صورة مؤيد من Loren (5.180.1، اختيار أسلوب اللعب): عمودان، وترجمة الأيسر امتدت فوق الأيمن لأن خلفيتهما واحدة."""

    def para(self, x, y, w, h, n=1, room=(140, 1000, 20, 20)):
        return {"src": "x", "x": x, "y": y, "w": w, "h": h, "lh": h / n, "n": n, "look": {"room": room}}

    def test_free_space_ends_at_the_other_column(self):
        a = self.para(145, 560, 710, 100, 2, (145, 1140, 20, 60))
        b = self.para(1145, 560, 710, 100, 2, (1140, 145, 20, 60))
        far = self.para(300, 900, 1400, 40)
        APP.clamp_rooms([a, b, far, dict(self.para(900, 580, 60, 30), look=None)])  # نص بلا ألوان يحدّ أيضاً
        self.assertEqual(a["look"]["room"][0], 145)
        self.assertLess(a["look"]["room"][1], 45 / 2.0 + 1)
        self.assertLess(b["look"]["room"][0], 185 / 2.0 + 1)
        self.assertEqual(far["look"]["room"], (140, 1000, 20, 20))
        a, b = self.para(145, 560, 710, 100, 2, (145, 1140, 20, 60)), self.para(1145, 560, 710, 100, 2, (1140, 145, 20, 60))
        APP.clamp_rooms([a, b])
        self.assertLess(855 + a["look"]["room"][1], 1145 - b["look"]["room"][0])  # لا يلتقيان

    def test_centred_paragraph_is_known(self):
        ls = [{"text": "Characters gain a new skill point", "x": 200, "y": 560, "w": 600, "h": 40},
              {"text": "every two levels", "x": 350, "y": 610, "w": 300, "h": 40}]
        self.assertTrue(APP.merge_lines(ls)[0]["mid"])
        ls[1]["x"] = 200
        self.assertFalse(APP.merge_lines(ls)[0]["mid"])

    def test_short_line_joins_the_line_above_it_not_the_button(self):
        it = lambda t, y, lh, w=300: (1500 - w / 2.0, y, w, lh, lh, 1, t, None)  # noqa: E731
        items = [it("التكتيكات", 300, 60, 260), it("الشخصيات تبدأ ب", 440, 34), it("خمس مهارات معروفة", 490, 38)]
        self.assertEqual(sorted(g for _k, g in APP.screen_groups(items)), [[0], [1, 2]])


class OverlayButtons(unittest.TestCase):
    """صورة مؤيد من Loren (5.180.2): خيارات حوار تنتهي بنقطة، كل منها في زر، جُمعت كلاماً واحداً في صندوق غطى الأزرار."""

    def it(self, x, y, w, text, room, lh=39, busy=5):
        return (x, y, w, lh, lh, 1, text, {"base": (58, 53, 50), "busy": busy, "room": room})

    def btn(self, y, w, text, step=8, **k):  # زر عرضه 760 حول 500، نصه في وسطه
        m = (760 - w) / 2.0
        return self.it(500 - w / 2.0, y, w, text, (m, m, step, step), **k)

    def kinds(self, items):
        return sorted((k, sorted(g)) for k, g in APP.screen_groups(items))

    def test_sentences_in_buttons_are_a_menu(self):
        its = [self.btn(400 + 91 * i, w, t) for i, (w, t) in enumerate((
            (420, "... أقنعه بعدم الهروب."), (440, "...أبلغ عنه السلطات."), (450, "رفض، لكنه ساعد في إطلاق سراحه.")))]
        self.assertEqual(self.kinds(its), [("center", [0, 1, 2])])
        its[1] = self.btn(491, 90, "نعم")  # خيار قصير بين طويلين
        self.assertEqual(self.kinds(its), [("center", [0, 1, 2])])

    def test_left_buttons_and_close_rows(self):
        its = [self.it(140, 400 + 70 * i, w, t, (12, 700 - w, 6, 6)) for i, (w, t) in enumerate((
            (300, "سأذهب معك إلى القلعة."), (420, "لن أذهب معك مهما حدث!"), (200, "أريد أن أفكر قليلاً.")))]
        self.assertEqual(self.kinds(its), [("left", [0, 1, 2])])
        two = [self.it(100 + 500 * i, 400, 300, "سأذهب معك إلى القلعة.", (40, 40, 8, 8)) for i in (0, 1)]
        self.assertTrue(all(len(g) == 1 for _k, g in self.kinds(two)))  # زران متجاوران: كل واحد وحده

    def test_one_panel_is_still_one_dialogue(self):
        name = self.it(110, 690, 120, "إلينور", (35, 1100, 12, 18))
        a = self.it(110, 740, 600, "لقد أراد أن آتي معه.", (35, 700, 18, 20))
        b = self.it(110, 799, 500, "لكنني لم أوافق على ذلك.", (35, 800, 20, 60))
        self.assertEqual(self.kinds([name, a, b]), [("talk", [0, 1, 2])])

    def test_choices_above_dialogue_do_not_join_it(self):
        its = [self.btn(500, 420, "...أبلغ عنه السلطات."), self.btn(591, 440, "رفض، لكنه ساعده."),
               self.it(110, 690, 700, "لقد أراد أن آتي معه، وأنا...", (35, 700, 12, 60))]
        self.assertEqual(self.kinds(its), [("center", [0, 1]), ("talk", [2])])

    def test_letter_shadow_is_not_background(self):
        w, h, pad, bg = 96, 40, 7, (58, 53, 50)
        px = bytearray(bytes(bg) * (w * h))
        for y in range(h):
            for x in range(w):
                c = (120, 90, 40) if y >= h - 2 or y < 2 else None  # إطار الزر يمس الهامش
                if pad <= y < h - pad and x % 6 == 0:
                    c = (190, 160, 130)
                elif pad + 2 <= y < h - pad + 2 and x % 6 in (1, 2, 3, 4) and 40 <= x < 64:
                    c = (10, 10, 10)  # ظل الحروف
                if c:
                    px[(y * w + x) * 3:(y * w + x) * 3 + 3] = bytes(c)
        k = APP.text_look(bytes(px), w, h, pad)
        self.assertLess(max(max(abs(i - j) for i, j in zip(c, bg)) for line in k["bg"] for c in line), 13)


class TallReaderBox(unittest.TestCase):
    """صورة مؤيد من Loren بملء الشاشة (5.195.0): مربع القارئ أطول من سطره فدخله إطار الزر، وعاد خياران في صندوق واحد."""
    BG, GOLD, INK = (58, 53, 50), (235, 200, 90), (190, 155, 125)

    def px(self, h, frame=(), ink=(20, 40), bg=None):
        rows = [self.GOLD if y in frame else None for y in range(h)]
        return b"".join(bytes(f or (self.INK if ink[0] <= y < ink[1] and x % 5 == 0 else bg or self.BG))
                        for y, f in enumerate(rows) for x in range(80))

    def test_box_returns_to_its_letters(self):
        frame = set(range(0, 5)) | set(range(55, 60))
        a, b = APP.ink_rows(self.px(60, frame), 80, 60)[:2]
        self.assertEqual((a, b), (20, 40))
        a, b = APP.ink_rows(self.px(60, set(range(55, 60))), 80, 60)[:2]  # الإطار من جهة واحدة
        self.assertEqual((a, b), (20, 40))

    def test_sound_box_is_left_alone(self):
        self.assertIsNone(APP.ink_rows(self.px(60), 80, 60))
        self.assertIsNone(APP.ink_rows(self.px(60, set(range(0, 20)) | set(range(40, 60))), 80, 60))  # لا فراغ حول الحروف
        self.assertIsNone(APP.ink_rows(b"", 0, 0))

    def test_outlined_name_keeps_its_colour(self):
        """اسم أخضر بحد أسود فوق رمادي: الحد أكثر من الحروف، فكُتب الاسم أسود."""
        w, h, pad, grey = 96, 40, 7, (70, 70, 70)
        px = []
        for y in range(h):
            for x in range(w):
                inside = pad + 2 <= y < h - pad - 2
                px += [(110, 170, 110) if inside and x % 12 in (5, 6) else (5, 5, 5) if inside and x % 12 in (3, 4, 7, 8, 9) else grey]
        k = APP.text_look(b"".join(bytes(c) for c in px), w, h, pad)
        self.assertGreater(k["fg"][1], 150)
        self.assertLess(max(max(abs(a - b) for a, b in zip(c, grey)) for ln in k["bg"] for c in ln), 13)


class ReaderRenewal(unittest.TestCase):
    """جهاز مؤيد: 11 نسخة من أداة القراءة على الماك تعمل معاً (700 م.ب)، لأن التجديد كل 400 طلب لم يغلق القديمة."""

    def test_old_reader_is_closed(self):
        self.assertTrue(issubclass(APP._MacHelper, APP._LineTool))
        self.assertTrue(APP._MacHelper.RENEW)
        code = "import sys\nprint('{\"ready\": true}', flush=True)\nfor l in sys.stdin: print('{\"lines\": []}', flush=True)"

        class Tool(APP._LineTool):
            NAME, RENEW, _lock = "أداة", 3, threading.Lock()

            def _open(self):
                return [sys.executable, "-c", code], os.path.join(HOME, "tool.err"), {}
        seen = []
        for _k in range(10):
            Tool.call({})
            if Tool._inst.p not in seen:
                seen.append(Tool._inst.p)
        self.assertEqual(len(seen), 4)
        self.assertEqual([p.poll() is None for p in seen], [False, False, False, True])
        Tool.shut()
        self.assertIsNotNone(seen[-1].poll())


class LorenNotices(unittest.TestCase):
    """صورة مؤيد من Loren The Amazon Princess: رسالتان في شاشة البداية جُمعتا جملة واحدة وظهرتا مربعاً أسود."""

    def test_far_notices_stay_apart(self):
        ls = [{"text": "Expansion: Castle Of N'Mar activated", "x": 670, "y": 742, "w": 1270, "h": 76},
              {"text": "Game full version activated", "x": 838, "y": 876, "w": 936, "h": 74}]
        self.assertEqual([p["text"] for p in APP.merge_lines(ls)], [l["text"] for l in ls])

    def test_wrapped_dialogue_still_joined(self):
        ls = [{"text": "I will go with you to see", "x": 100, "y": 600, "w": 500, "h": 30},
              {"text": "Mary in the old castle.", "x": 100, "y": 642, "w": 460, "h": 30}]
        self.assertEqual(len(APP.merge_lines(ls)), 1)

    def test_split_row_is_one_line(self):
        """السطر الثالث قُرئ ثلاث قطع: كانت الوسطى تُترجم وحدها وتُكتب فوق الفقرة."""
        ls = [{"text": "Visuals and story elements are", "x": 290, "y": 540, "w": 900, "h": 70},
              {"text": "still being refined, and some", "x": 457, "y": 627, "w": 857, "h": 71},
              {"text": "are", "x": 330, "y": 630, "w": 100, "h": 66},
              {"text": "things might be incomplete.", "x": 1340, "y": 625, "w": 800, "h": 72}]
        self.assertEqual([p["text"] for p in APP.merge_lines(ls)],
                         ["Visuals and story elements are are still being refined, and some things might be incomplete."])
        shop = [{"text": "Potion", "x": 100, "y": 100, "w": 120, "h": 30}, {"text": "Shield", "x": 300, "y": 100, "w": 120, "h": 30}]
        self.assertEqual(len(APP.merge_lines(shop)), 2)

    def test_shop_fields_stay_apart(self):
        """صورة مؤيد من متجر Loren: الكمية والسعر وعرض البائع والفئة صارت فقرة واحدة تخرج من لوحتها."""
        ls = [{"text": "Price: 13 Vendor's Offer: 3", "x": 900, "y": 100, "w": 420, "h": 30},
              {"text": "Category: Light Edged Weapon", "x": 900, "y": 135, "w": 420, "h": 30},
              {"text": "Damage Type: Normal", "x": 900, "y": 170, "w": 300, "h": 30},
              {"text": "Type: One-Handed", "x": 900, "y": 205, "w": 260, "h": 30}]
        self.assertEqual([p["text"] for p in APP.merge_lines(ls)], [l["text"] for l in ls])
        talk = [{"text": "Elenor: I told you that we", "x": 100, "y": 600, "w": 500, "h": 30},
                {"text": "should have left at dawn.", "x": 100, "y": 642, "w": 460, "h": 30}]
        self.assertEqual(len(APP.merge_lines(talk)), 1)  # المتكلم وكلامه الملتف
        self.assertEqual(APP.known_field("Price: 50"), "السعر: 50")
        self.assertEqual(APP.known_field("Type: One-Handed"), "النوع: بيد واحدة")
        self.assertIsNone(APP.known_field("Elenor: Follow me"))
        self.assertIsNone(APP.known_field("Price: a kiss"))

    def test_faint_words_behind_the_window(self):
        """لقطتا مؤيد من متجر Loren: «Open Inventory» الباهتة خلف النافذة دخلت في الفئة («جرد قلم»)، فصارت الكمية متكلماً فوقها."""
        ls = [{"text": "Category: Heavy armor", "x": 100, "y": 100, "w": 300, "h": 30},
              {"text": "pen Inventory", "x": 140, "y": 140, "w": 200, "h": 30}]
        tone = lambda v: lambda ln, *above: v if above else [ln]  # noqa: E731
        self.assertEqual([p["text"] for p in APP.merge_lines(ls, tone(0.3))], ["Category: Heavy armor"])
        self.assertEqual(len(APP.merge_lines(ls, tone(0.9))), 1)
        w, h = 60, 20
        px = lambda c: b"".join(bytes(c if 5 < y < 14 and x % 6 < 3 else (18, 16, 15)) for y in range(h) for x in range(w))  # noqa: E731
        self.assertLess(APP.line_tone(px((70, 70, 70)), w, h), 0.5 * APP.line_tone(px((250, 250, 250)), w, h))
        look = {"base": (18, 16, 15), "room": (0, 0, 0, 0)}
        its = [(100, 60, 120, 30, 30, 1, "الكمية: 5", look), (230, 60, 120, 30, 30, 1, "السعر: 176", look),
               (100, 100, 300, 70, 30, 2, "الفئة: دروع ثقيلة", look)]
        self.assertFalse([g for kind, g in APP.screen_groups(its) if kind == "talk" and len(g) > 1])

    def test_misread_counts_and_gear(self):
        """من سجل المتجر: «Discount:/33» ظهرت «الخصم: /33»، و«Price: no» (10) تُرجمت كلمة."""
        for a, b in (("Discount:/33", "Discount: 33"), ("Discount; 49", "Discount: 49"), ("Quantitya: 3", "Quantity: 3"),
                     ("Quantitya3", "Quantity: 3"), ("Discounta 27", "Discount: 27"), ("Price: free", "Price: free")):
            self.assertEqual(APP.fix_fields(a), b)
        for t in ("Price: no", "Quantity: az", "Quantity: a", "Quantityad", "Discount: /nedium"):
            self.assertFalse(APP.ocr_worth(t), t)
        for t in ("Price: free", "Quantity:", "Price", "Discount: 33", "Category: Potion"):
            self.assertTrue(APP.ocr_worth(t), t)
        self.assertEqual(APP.field_starts("Price: 24 Discount:"), [10])
        for a, b in (("Plate Helm", "خوذة صفائحية"), ("Chain Helm", "خوذة زردية"), ("Leather Boots", "حذاء جلدي"), ("Iron Axe", "فأس حديدية"),
                     ("Light armor", "درع خفيف"), ("Chain Letter", None), ("Helm", None), ("Heavy Rain", None)):
            self.assertEqual(APP.known_item(a), b)
        self.assertEqual(APP.known_field("Category: Heavy armor"), "الفئة: دروع ثقيلة")

    def test_numbers_drawn_like_letters(self):
        """خط Loren يرسم 0 و1 كالحرفين o وI: ظهرت 0(0) «س (س)» و1(0) «أنا (س)»."""
        for t in ("o(o)", "I(o)", "o (-I)", "5(4)%", "I/I", "+I %", "OO5OOO/2", "ı(O)", "II(I4)", "II", "o(б)"):
            self.assertFalse(APP.ocr_worth(t), t)
        for t in ("Oil", "Oil (I)", "Ill", "Io", "No (I)"):
            self.assertTrue(APP.ocr_worth(t), t)

    def test_game_translations_are_reused(self):
        """مؤيد: هل تستورد ترجمة الشاشة النصوص المعرّبة؟ نعم: بصياغتها، بلا طلب، وما كتبه اللاعب أولاً."""
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, APP.BACKUP_DIR))
        with open(os.path.join(root, APP.BACKUP_DIR, "memory.json"), "w", encoding="utf-8") as f:
            json.dump({"memory": {"Leave the shop": "غادر المتجر", "Hello [name]!": "أهلاً [name]!", "Elenor smiles at you.": "إلينور تبتسم لك.",
                                  "Ok": "Ok", "Standard Dagger": "خنجر", "Will": "سوف", "Stop!!": "قف!!",
                                  "Stop": "توقف", "{i}Review your party{/i} first.": "{i}راجع فريقك{/i} أولاً."}}, f, ensure_ascii=False)
        m = APP.ScreenMemory("x", path=os.path.join(root, "m.json"))
        m.put("Leave the shop", "اترك المتجر")
        with mock.patch.object(APP, "manual_load", lambda r: {"Standard Dagger": "خنجر عادي"}):
            m.use_game(APP.game_translations(root))
        self.assertEqual(m.get("Leave the Shop"), "غادر المتجر")
        self.assertEqual(m.get("Standard Dagger"), "خنجر عادي")
        self.assertEqual(m.get("E1enor smiles at you"), "إلينور تبتسم لك.")
        self.assertIsNone(m.get("Hello name"))
        self.assertIsNone(m.get("Will"))  # اسم القدرة أو الشخص لا يصير «سوف»
        self.assertEqual((m.get("Stop"), m.get("Stop!!"), m.get("Stop.")), ("توقف", "قف!!", "توقف"))
        self.assertEqual(m.get("Review your party first."), "راجع فريقك أولاً.")
        self.assertIsNone(m.get("Ok"))
        m.save()
        with open(m.path, encoding="utf-8") as f:
            self.assertNotIn("standard dagger", json.load(f))

    def test_fields_split_by_text(self):
        f = APP.field_starts
        self.assertEqual(f("Quantity: 2 Price: 13 Discount: 3"), [12, 22])
        self.assertEqual(f("Quantity 2 Price: 13"), [11])
        self.assertEqual(f("Type: One Handed Price: 3"), [17])
        for t in ("Elenor: Wait: go!", "Price: 13", "She said: we must leave the castle tonight Then: silence", "New Game"):
            self.assertEqual(f(t), [], t)
        self.assertTrue(APP.may_cut("Discount: 3medium"))
        self.assertFalse(APP.may_cut("The 3 guards left."))

    def test_cut_line_at_real_gaps(self):
        """أعمدة بيضاء فوق أسود مكان الحروف: القطع عند الفراغ الأوسع، والباهت في آخر السطر ليس من الحقل."""
        w, h, px = 224, 20, bytearray(224 * 20 * 3)

        def word(x, n, v):
            for i in range(n):
                for y in range(4, 16):
                    for c in range(6):
                        px[(y * w + x + i * 8 + c) * 3:(y * w + x + i * 8 + c) * 3 + 3] = bytes([v] * 3)
        x = 0
        for n in (6, 2, 9, 1):  # Price: 13 Discount: 3
            word(x, n, 250)
            x += n * 8 + 8
        word(x - 6, 6, 70)
        got = APP.cut_line({"text": "Price: 13 Discount: 3medium", "x": 100, "y": 50, "w": 224, "h": 20}, bytes(px), w, h)
        self.assertEqual([g["text"] for g in got], ["Price: 13", "Discount: 3"])
        self.assertTrue(166 <= got[0]["x"] + got[0]["w"] == got[1]["x"] <= 184, got)
        self.assertLess(got[1]["x"] + got[1]["w"], 100 + x)

    def test_stat_words(self):
        for en, ar in (("Damage", "الضرر"), ("HPRegen", "تجدد HP"), ("SPRegen", "تجدد SP"), ("Vendor's Offer", "عرض البائع")):
            self.assertEqual(APP.known_ui(en), ar)

    def test_quit_misread(self):
        self.assertEqual(APP.clean_ocr("Ouit"), "Quit")  # من سجل اللعبة: ظهرت «أويت»
        self.assertEqual(APP.clean_ocr("Our Outfit Ouch"), "Our Outfit Ouch")


class MacFullscreenWindow(unittest.TestCase):
    """الماك، لعبة Wine بملء الشاشة: نافذتها مستواها 26 ما دامت نشطة، وكانت القائمة تقبل المستوى 0 فقط، فتتوقف
    ترجمة الشاشة لحظة العودة للعبة («أُغلقت نافذة اللعبة»). النوافذ الحقيقية في tests/test_screen_mac.py."""
    D = [(1408.0, 881.0)]

    def W(self, id_, pid, layer, w=1408, h=881, **k):
        return dict({"id": id_, "pid": pid, "owner": "wine", "title": "", "layer": layer, "alpha": 1, "x": 0, "y": 0,
                     "w": w, "h": h}, **k)

    def pick(self, raw, keep=None):
        return [w["id"] for w in APP.mac_filter_windows(raw, self.D, lambda pid: pid in (7, 8), keep)]

    def test_active_fullscreen_game_is_first(self):
        raw = [self.W(1, 99, 25, 157, 30), self.W(2, 7, 26), self.W(3, 50, 20), self.W(4, 8, 0, 1399, 775)]
        self.assertEqual(self.pick(raw), [2, 4])  # لا شريط القوائم ولا الـ Dock (بحجم الشاشة لكنه ليس تطبيقاً عادياً)
        self.assertEqual(self.pick([self.W(2, 7, 2147483629)]), [2])  # حجزت الشاشة لتغيير الدقة
        self.assertEqual(self.pick([self.W(5, 7, 101, 300, 400), self.W(6, 7, -5)]), [])  # قائمة منسدلة، خلفية
        self.assertEqual(self.pick([self.W(5, 99, 3, 640, 480)], keep=5), [5])  # المتابَعة تُقبل دائماً
        self.assertEqual(self.pick([self.W(2, 7, 26, alpha=0)], keep=2), [])

    def test_track(self):
        win = {"id": 2, "pid": 7}
        full, small = self.W(9, 7, 26), self.W(9, 7, 0, 640, 480)
        T = APP.mac_track
        self.assertEqual(T(win, [self.W(2, 7, 26)])[1], "ok")
        self.assertEqual(T(win, [self.W(3, 8, 0)], True, self.D), (None, "hidden"))  # مساحة أخرى: ننتظرها
        self.assertEqual(T(win, [self.W(3, 8, 0)], False, self.D), (None, "gone"))
        self.assertEqual(T(win, [full], True, self.D), (full, "ok"))  # نافذة جديدة لملء الشاشة
        self.assertEqual(T(win, [small], True, self.D), (None, "hidden"))
        self.assertEqual(T(win, [small], False, self.D), (small, "ok"))  # أعادت إنشاء نافذتها

    def test_overlay_above_game(self):
        self.assertEqual([APP.mac_overlay_level(n) for n in (0, 26, None)], [1000] * 3)
        self.assertEqual(APP.mac_overlay_level(2147483629), 2147483630)


class ScreenGameInFront(unittest.TestCase):
    """ملاحظات مؤيد (5.180.0): الترجمة تبقى فوق البرامج الأخرى، وتنزل عن النص بملء الشاشة، وتثقل الجهاز."""
    GAME = {"id": 5, "pid": 7, "x": 0, "y": 30, "w": 1400, "h": 780}

    def w(self, id_, pid, layer=0, x=0, y=30, w=1400, h=780, alpha=1.0):
        return {"id": id_, "pid": pid, "layer": layer, "x": x, "y": y, "w": w, "h": h, "alpha": alpha}

    def see(self, *wins):
        return APP.game_in_front(self.GAME, list(wins), me=1)

    def test_other_program_over_game(self):
        g = self.w(5, 7)
        self.assertEqual(self.see(self.w(2, 9), g), "covered")
        self.assertEqual(self.see(self.w(2, 9, x=900, y=300, w=900, h=700), g), "covered")
        self.assertEqual(self.see(self.w(2, 1), g), "covered")  # نافذة البرنامج نفسه
        self.assertEqual(self.see(g, self.w(2, 9)), "front")

    def test_system_and_overlay_windows_do_not_hide_it(self):
        g = self.w(5, 7)
        over = [self.w(1, 99, 2147483630, h=28), self.w(2, 1, 1000), self.w(3, 50, 20, y=0, h=881),
                self.w(4, 50, 8, x=1100, w=260, h=250), self.w(6, 7, 0, y=0, h=44), self.w(8, 9, alpha=0.0),
                self.w(9, 9, x=1390, w=600), self.w(10, 9, x=1500, w=600)]
        self.assertEqual(self.see(*over, g), "front")
        self.assertEqual(self.see(*over), "absent")  # مساحة أخرى أو مصغّرة
        self.assertEqual(self.see(self.w(2, 9)), "absent")  # أُغلقت وخلفها متصفح: لا تُحسب مغطاة فتبقى الجلسة إلى الأبد
        self.assertEqual(self.see(self.w(77, 7, 26, y=0, h=881)), "front")  # نافذة جديدة لملء الشاشة

    def test_fullscreen_shot_has_hidden_title_bar(self):
        E = APP.shot_extra_top
        self.assertEqual(E(2816, 1850, 1408, 881), 88)  # ماك مؤيد: 44 نقطة فوق النافذة
        self.assertEqual(E(2816, 1762, 1408, 881), 0)
        self.assertEqual(E(2816, 1572, 1408, 786), 0)
        self.assertEqual(E(1024, 812, 1024, 768), 44)
        self.assertEqual(E(2816, 1763, 1408, 881), 0)  # تقريب
        self.assertEqual(E(2816, 1762, 1408, 500), 0)  # مقاسان لا يتطابقان: ليس شريط عنوان

    def test_title_bar_is_not_game_text(self):
        T, D = APP.in_title_bar, [(1408, 881)]
        p = {"n": 1, "x": 620, "y": 7, "w": 170, "h": 15}
        self.assertTrue(T(p, 1408, 786, D))
        self.assertFalse(T(p, 1408, 881, D))  # ملء الشاشة: لا شريط
        self.assertFalse(T(dict(p, x=20), 1408, 786, D))
        self.assertFalse(T(dict(p, y=30), 1408, 786, D))

    def test_gap_follows_cost_and_calm(self):
        G = APP.screen_gap
        self.assertEqual(G(1200, 0.2, 0), 250)
        self.assertEqual(G(1200, 1.5, 0), 1500)  # جهاز مثقل: لا يعمل أكثر من نصف الوقت
        self.assertEqual(G(1200, 9, 0), 3000)
        self.assertEqual((G(1200, 0.2, 3), G(1200, 0.2, 20)), (600, 1000))
        self.assertEqual((G(700, 0.1, 0), G(700, 0.1, 3)), (60, 200))
        self.assertIsNone(G(3000, 1, 0))


class GamescopeOverlayDisplay(unittest.TestCase):
    """ستيم دك (وضع الألعاب): gamescope يعرض الطبقة الخارجية من شاشة X الأولى فقط. البرنامج على شاشة أخرى ← تُفتح
    الطبقة في عملية على الشاشة الأولى، وواجهة Steam (التطبيق 769) لا تُقرأ."""

    class FakeX:
        def __init__(self, props):
            self.props, self.root, self.lock = props, 1, threading.RLock()

        def prop(self, win, name, kind="long"):
            return self.props.get(name)

    def _on(self, table):
        def on(name):
            if name not in table:
                raise RuntimeError("no display")
            return self.FakeX(table[name])
        return on

    def test_pick_root_and_overlay_display(self):
        table = {":0": {"GAMESCOPE_XWAYLAND_SERVER_ID": [0], "GAMESCOPE_FOCUSED_APP": [769]},
                 ":1": {"GAMESCOPE_XWAYLAND_SERVER_ID": [1]}}
        with mock.patch.object(APP._X11, "on", staticmethod(self._on(table))):
            self.assertEqual(APP.gamescope_root_display({}), ":0")
            with mock.patch.object(APP, "gamescope_root_display", lambda: ":0"), \
                    mock.patch.object(APP, "gamescope_session", lambda: True):
                with mock.patch.dict(os.environ, {"DISPLAY": ":1"}):
                    self.assertEqual(APP.gamescope_overlay_display(), ":0")
                    self.assertEqual(APP.gamescope_focused_app(), 769)
                with mock.patch.dict(os.environ, {"DISPLAY": ":0.0"}):
                    self.assertIsNone(APP.gamescope_overlay_display())
        # بلا رقم الشاشة: أول شاشة فيها التطبيق الظاهر
        with mock.patch.object(APP._X11, "on", staticmethod(self._on({":2": {"GAMESCOPE_FOCUSED_APP": [5]}}))):
            self.assertEqual(APP.gamescope_root_display({}), ":2")
        with mock.patch.object(APP, "gamescope_session", lambda: False):
            self.assertIsNone(APP.gamescope_overlay_display())


class RapidOcrBackend(unittest.TestCase):
    """ستيم دك: Tesseract «غير دقيق وغير مستقر» (كان يقرأ «Sol le» و«GAIDE HIKE» من الخلفيات). RapidOCR يُثبَّت
    تلقائياً ويصير القارئ على لينكس، وTesseract احتياط إن فشل."""

    def test_parse_and_backend(self):
        res = [([[78, 593], [600, 593], [600, 620], [78, 620]], "A windy hill.", 0.91),
               ([[10, 10], [40, 10], [40, 30], [10, 30]], "bai", 0.41),  # ثقة ضعيفة: ضجيج خلفية
               ([[1048, 40], [1150, 40], [1150, 62], [1048, 62]], "New Game", "0.75")]
        lines = APP.parse_rapidocr(res)
        self.assertEqual([l["text"] for l in lines], ["New Game", "A windy hill."])
        self.assertEqual((lines[1]["x"], lines[1]["y"], lines[1]["w"], lines[1]["h"]), (78, 593, 522, 27))
        with mock.patch.object(APP.sys, "platform", "linux"), mock.patch.object(APP.os, "name", "posix"):
            with mock.patch.object(APP, "rapidocr_available", lambda: True):
                self.assertEqual(APP.screen_backend(), ("rapidocr", ""))
            with mock.patch.object(APP, "rapidocr_available", lambda: False), \
                    mock.patch.object(APP, "tesseract_binary", lambda: "/usr/bin/tesseract"):
                self.assertEqual(APP.screen_backend(), ("tesseract", ""))
        with mock.patch.object(APP.sys, "platform", "win32"), mock.patch.object(APP.os, "name", "nt"), \
                mock.patch.object(APP, "cfg_get_safe", lambda *a, **k: None):
            with mock.patch.object(APP, "rapidocr_available", lambda: True):
                self.assertEqual(APP.screen_backend(), ("winocr", ""))  # المدمج أسرع؛ RapidOCR احتياطه
        lang_err = RuntimeError("لغة غير مثبتة")
        with mock.patch.object(APP, "ocr_windows", mock.Mock(side_effect=lang_err)), \
                mock.patch.object(APP, "rapidocr_available", lambda: True), \
                mock.patch.object(APP, "ocr_rapid", lambda png, lang: [{"text": "Welcome home, traveler.", "x": 1, "y": 1,
                                                                         "w": 90, "h": 20, "conf": 90}]):
            self.assertEqual([p["text"] for p in APP.ocr_image("x.png", "winocr")], ["Welcome home, traveler."])

    def test_fallback_and_install(self):
        def boom(png, lang):
            raise RuntimeError("model broken")
        tess = [{"text": "It's the Roc!", "x": 5, "y": 5, "w": 100, "h": 20, "conf": 90}]
        with mock.patch.object(APP, "ocr_rapid", boom), mock.patch.object(APP, "tesseract_binary", lambda: "/t"), \
                mock.patch.object(APP, "ocr_tesseract", lambda png, lang: tess):
            self.assertEqual([p["text"] for p in APP.ocr_image("x.png", "rapidocr")], ["It's the Roc!"])
        calls = []

        class R:
            returncode, stdout, stderr = 0, "", ""
        have = {"v3"}  # عنده القارئ السابق: يُضاف الجديد بجانبه ولا يُمس السابق

        def run(cmd, **k):
            calls.append(cmd)
            if APP.RAPID_PKGS["v6"] in cmd:
                have.add("v6")
            return R()
        with mock.patch.object(__import__("subprocess"), "run", run), \
                mock.patch.object(APP, "rapid_installed", lambda k: k in have):
            self.assertTrue(APP.rapidocr_install(log=lambda m: None))
        self.assertEqual(len(calls), 2)
        self.assertIn("opencv-python-headless", calls[0])
        self.assertNotIn("opencv-python", calls[0])
        self.assertIn("--no-deps", calls[1])
        self.assertNotIn(APP.RAPID_PKGS["v3"], calls[1])


FAKE_READER = r'''
import json, os, sys
kind = sys.argv[1]
mode = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mode")).read()
if kind == "v6" and mode == "dead":
    sys.exit("no such module")
print(json.dumps({"ready": True}), flush=True)
for ln in sys.stdin:
    q = json.loads(ln)
    if kind == "v6" and mode == "crash" and q["cmd"] == "ocr":
        os._exit(3)
    if q["cmd"] == "probe":
        t = "New Game Load Game Options Quit Welcome to the village, traveler. The elder has been waiting for you."
        r = {"text": "Nw Gm" if kind == "v6" and mode == "blind" else t, "sec": 9.0 if kind == "v6" and mode == "slow" else 1.0}
    else:
        r = {"lines": [[[[1, 2], [90, 2], [90, 22], [1, 22]], "Read by " + kind, 0.9]]}
    print(json.dumps(r), flush=True)
'''


class ReaderV6(unittest.TestCase):
    """المرحلة 2 من ترجمة الشاشة: قارئ جديد (PP-OCRv6) لم يُقس على ستيم دك حقيقي. لا يُستخدم حتى يثبت على جهاز اللاعب نفسه،
    وكل فشل يعيد القارئ السابق. العمليات هنا حقيقية، والقارئ وحده مصنوع."""

    def setUp(self):
        self.d = APP._rapid_dir()
        shutil.rmtree(self.d, ignore_errors=True)
        os.makedirs(self.d)
        self.have = {"v6", "v3"}
        for p in (mock.patch.object(APP, "RAPID_PY", FAKE_READER),
                  mock.patch.object(APP, "rapid_installed", lambda k: k in self.have),
                  mock.patch.object(APP, "_RAPID", {"fails": 0}), mock.patch.object(APP, "screen_log", lambda m: None)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.d, True)
        self.addCleanup(APP._RapidReader.shut)

    def mode(self, m):
        with open(os.path.join(self.d, "mode"), "w") as f:
            f.write(m)

    def read(self):
        return [l["text"] for l in APP.ocr_rapid("x.png")]

    def test_new_reader_only_after_it_proves_itself_here(self):
        self.mode("ok")
        self.assertEqual(APP.rapid_kind(), "v3")  # مثبّت ولم يُقس: السابق
        self.assertTrue(APP.rapid_probe())
        self.assertEqual((APP.rapid_kind(), self.read()), ("v6", ["Read by v6"]))
        self.assertFalse(APP.rapid_probe(), "القياس مرة واحدة")
        p = APP._RapidReader._inst.p
        APP._RapidReader.shut()
        self.assertIsNotNone(p.poll(), "عملية القارئ بقيت بعد إيقاف الترجمة")
        with mock.patch.object(APP.os, "cpu_count", lambda: 77):  # جهاز آخر: قياسه لا يصح هنا
            self.assertEqual(APP.rapid_kind(), "v3")

    def test_slow_blind_or_dead_keeps_the_old_one(self):
        for m in ("slow", "blind", "dead"):
            self.mode(m)
            self.assertFalse(APP.rapid_probe(), m)
            self.assertEqual((APP.rapid_kind(), self.read()), ("v3", ["Read by v3"]), m)
            APP._RapidReader.shut()
            os.remove(os.path.join(self.d, "reader.json"))
        self.mode("slow")
        self.have = {"v6"}  # لا سابق يُرجع إليه: البطيء أفضل من لا شيء
        self.assertTrue(APP.rapid_probe())
        os.remove(os.path.join(self.d, "reader.json"))
        self.mode("blind")
        self.assertFalse(APP.rapid_probe())
        self.assertFalse(APP.rapidocr_available())  # ← Tesseract

    def test_crash_while_playing_falls_back(self):
        self.mode("ok")
        APP.rapid_probe()
        self.mode("crash")
        self.assertEqual(self.read(), ["Read by v3"])  # اللقطة نفسها لا تضيع
        self.assertEqual(APP.rapid_kind(), "v6")
        self.assertEqual(self.read(), ["Read by v3"])
        self.assertEqual(APP.rapid_kind(), "v3", "فشلان متتاليان: السابق من الآن")
        self.assertFalse(APP.rapid_probe(), "لا يُعاد مع الإصدار نفسه")
        with mock.patch.object(APP, "VERSION", "999.0"):
            self.assertTrue(APP.rapid_probe())


class ScreenLanguage(unittest.TestCase):
    """المرحلة 5 من ترجمة الشاشة: لغة اللعبة تُعرف وحدها وتُحفظ. القارئ هنا مصنوع: يعيد ما يعطيه الفحص."""
    EN = "Welcome to the village, traveler."
    JA = "長老は夜明けからあなたを待っています。"
    KO = "장로님이 새벽부터 당신을 기다리고 있습니다."

    def setUp(self):
        shutil.rmtree(APP.SCREEN_DIR, ignore_errors=True)
        self.looks, self.reads, self.now = [], [], ""

        def look(png, be, lang, other=True):
            self.looks.append(lang)
            return self.lines(), APP.letters_lang([self.now]), False

        def read(png, be, lang, cut=None):
            self.reads.append(lang)
            return self.lines()
        for n, f in (("screen_look", look), ("ocr_image", read), ("screen_log", lambda m: None)):
            p = mock.patch.object(APP, n, f)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, APP.SCREEN_DIR, True)

    def lines(self):
        return [{"text": self.now, "x": 10, "y": 10, "w": 300, "h": 20}] if self.now else []

    def feed(self, g, *texts):
        for self.now in texts:
            g.read("x.png", "vision")
        return g.lang, g.sure

    def test_letters_decide(self):
        for want, texts in (("ja", [self.JA]), ("ja", ["はじめから", "設定"]), ("ko", [self.KO, "HP 120", "Save"]), ("ko", ["새 게임"]),
                            ("zh", ["开始游戏", "设置"]), ("ru", ["Добро пожаловать"]), ("en", [self.EN]), ("en", ["Déjà vu, monsieur"]),
                            ("", ["120 / 300", "HP"]), ("", ["設定"]), ("", ["مرحباً بك في القرية"]), ("en", [self.EN * 3, "咎"])):
            self.assertEqual(APP.letters_lang(texts), want, texts)

    def test_learned_from_two_screens_then_saved_for_this_game_only(self):
        g = APP.GameLang("loren")
        self.assertEqual(self.feed(g, self.JA), ("ja", False))
        self.assertEqual(self.feed(g, self.JA), ("ja", False), "الشاشة نفسها ليست دليلاً ثانياً")
        self.assertEqual(APP.screen_lang_get("loren"), "")
        self.assertEqual(self.feed(g, "この剣を持って、村を出なさい。"), ("ja", True))
        self.assertEqual((APP.screen_lang_get("loren"), APP.screen_lang_get("other")), ("ja", ""))
        n = len(self.looks)
        self.feed(g, self.JA, self.JA)
        self.assertEqual((len(self.looks), self.reads[-1]), (n, "ja"), "بعد أن تثبت: القراءة العادية بلغتها")
        g = APP.GameLang("loren")
        self.assertEqual((g.lang, g.sure), ("ja", True))

    def test_english_menu_does_not_move_a_japanese_game(self):
        APP.screen_lang_set("g", "ja")
        g = APP.GameLang("g")
        for i in range(5):
            g.learn("en", "%s %s" % (self.EN, "abcde"[i]))
        self.assertEqual((g.lang, g.sure), ("ja", True))
        g.learn("ja", self.JA)
        self.assertEqual(g.votes, {})
        for i in range(6):  # ستّ شاشات إنجليزية ولا يابانية بينها: تُرجمت اللعبة أو تغيّرت لغتها
            g.learn("en", "%s %s" % (self.EN, "abcdef"[i]))
        self.assertEqual((g.lang, APP.screen_lang_get("g")), ("en", "en"))

    def test_wrong_saved_language_corrects_itself(self):
        APP.screen_lang_set("g", "en")
        g = APP.GameLang("g")
        self.feed(g, self.EN)
        n = len(self.looks)
        self.feed(g, "", "")
        self.assertEqual(len(self.looks), n)
        self.assertEqual(self.feed(g, self.KO), ("ko", False), "قراءتان بلا نص: ينظر من جديد")
        self.assertEqual(self.feed(g, self.KO + " 네"), ("ko", True))

    def test_player_choice_wins(self):
        APP.screen_lang_set("g", "ja")
        g = APP.GameLang("g", "fr")
        self.assertEqual(self.feed(g, self.JA, self.KO), ("fr", True))
        self.assertEqual((self.looks, self.reads), ([], ["fr", "fr"]))

    def test_look_that_cannot_work_here_stops(self):
        g = APP.GameLang("g")
        with mock.patch.object(APP, "screen_look", side_effect=RuntimeError("vision failed")) as m:
            self.feed(g, *[self.EN] * 6)
        self.assertEqual((m.call_count, len(self.reads)), (3, 6))

    def test_hint_from_game_files(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(APP.game_lang_hint(d), "")
            os.makedirs(os.path.join(d, "www", "data"))
            fp = os.path.join(d, "www", "data", "System.json")
            for txt, want in (("ニューゲーム コンティニュー オプション ゲーム終了 たたかう にげる 攻撃 防御 装備", "ja"),
                              ("New Game Continue Options Quit Fight Escape Attack Guard Equip", ""),
                              ("لعبة جديدة متابعة الخيارات إنهاء اللعبة قتال هروب هجوم دفاع تجهيز المهارات ニューゲーム", "")):
                with open(fp, "w", encoding="utf-8") as f:
                    json.dump({"gameTitle": txt, "terms": {"commands": txt.split()}}, f, ensure_ascii=False)
                self.assertEqual(APP.game_lang_hint(d), want, txt)
            os.remove(fp)
            with open(os.path.join(d, "first.ks"), "wb") as f:
                f.write((self.JA * 4).encode("cp932"))
            self.assertEqual(APP.game_lang_hint(d), "ja")
            g = APP.GameLang("g", root=d)
            self.now = ""
            g.read("x.png", "tesseract")
            self.assertEqual((g.lang, g.sure, self.looks), ("ja", False, ["ja"]), "اقتراح لا يُحفظ حتى تؤكده الشاشة")

    def test_japanese_lines_join_without_space(self):
        ps = APP.merge_lines([{"text": "長老は夜明けからあなたを", "x": 90, "y": 610, "w": 360, "h": 30},
                              {"text": "待っています。", "x": 90, "y": 655, "w": 200, "h": 30}])
        self.assertEqual([p["text"] for p in ps], [self.JA])
        self.assertTrue(APP.ocr_worth("「はい。」"))
        for junk in ("「。」", "120", "——"):
            self.assertFalse(APP.ocr_worth(junk), junk)


class ScreenWindow(unittest.TestCase):
    """المرحلة 6 من ترجمة الشاشة: مكان الطبقة على أي شاشة، والتنبيه للحماية ضد الغش. النافذة الحقيقية في test_screen_window.py."""

    def test_place_on_each_screen(self):
        def at(x, y, w, h, *screens):
            return APP.window_points({"x": x, "y": y, "w": w, "h": h}, screens)
        one = (0, 0, 1280, 720, 1.5)
        self.assertEqual(at(150, 90, 900, 600, one), (100, 60, 600, 400, 1.5))
        two = [(0, 0, 1280, 720, 1.5), (1920, 0, 1920, 1080, 1.0)]  # محمول مكبّر وبجانبه شاشة عادية
        self.assertEqual(at(2000, 100, 1280, 720, *two), (2000, 100, 1280, 720, 1.0))
        left = [(0, 0, 1920, 1080, 1.0), (-2560, 0, 1280, 720, 2.0)]  # شاشة 4K إلى اليسار
        self.assertEqual(at(-2560, 0, 2560, 1440, *left), (-2560, 0, 1280, 720, 2.0))
        self.assertEqual(at(-2360, 100, 800, 600, *left), (-2460, 50, 400, 300, 2.0))
        self.assertEqual(at(1800, 0, 1000, 500, *two)[4], 1.0, "الشاشة التي فيها أكثر النافذة")

    def test_anti_cheat_is_told_once(self):
        with tempfile.TemporaryDirectory() as d:
            self.addCleanup(shutil.rmtree, APP.SCREEN_DIR, True)
            os.makedirs(os.path.join(d, "Game", "Binaries", "Win64"))
            open(os.path.join(d, "Game", "maybe.exe"), "w").close()
            self.assertEqual(APP.anti_cheat_once(d), "")
            self.assertEqual(APP.anti_cheat_once(None), "")
            for n, want in (("start_protected_game.exe", "Easy Anti-Cheat"), ("BEService_x64.exe", "BattlEye"),
                            ("GameMon64.des", "nProtect GameGuard")):
                fp = os.path.join(d, "Game", "Binaries", "Win64", n)
                open(fp, "w").close()
                self.assertEqual(APP.anti_cheat(d), want)
                if n != "GameMon64.des":
                    os.remove(fp)
            self.assertEqual(APP.anti_cheat_once(d), "nProtect GameGuard")
            APP.anti_cheat_told(d)
            self.assertEqual(APP.anti_cheat_once(d), "")


class KoreanReader(unittest.TestCase):
    """الكورية: PP-OCRv6 يجد صناديقها ولا يقرؤها، فتُقرأ بنموذجها أو بـ Tesseract."""

    @staticmethod
    def row(text, w, score=0.9, h=30):
        return [[[10, 10], [10 + w, 10], [10 + w, 10 + h], [10, 10 + h]], text, score]

    def test_unread_boxes(self):
        self.assertEqual(APP.rapid_unread([self.row(".", 430), self.row(",  .", 240, .55), self.row("咎", 93)]), 3)
        self.assertEqual(APP.rapid_unread([self.row("HP 120", 80), self.row("村長", 54), self.row("8", 30, .4),
                                           self.row("長老は夜明けからあなたを", 276), self.row("New Game", 160)]), 0)

    def test_second_reader_only_when_needed(self):
        ko = [{"text": ScreenLanguage.KO, "x": 1, "y": 1, "w": 400, "h": 30}]
        asked = []
        for raw, other, want in (([self.row(ScreenLanguage.EN, 480)], True, ("en", False)), ([self.row(".", 430)], True, ("ko", True)),
                                 ([self.row(".", 430)], False, ("", False)), ([self.row(ScreenLanguage.JA, 480)], True, ("ja", False))):
            del asked[:]
            with mock.patch.object(APP, "rapid_raw", lambda png: raw), mock.patch.object(APP, "rapidocr_available", lambda: True), \
                    mock.patch.object(APP, "ocr_korean", lambda png, fetch=True: (asked.append(fetch), ko)[1]):
                r = APP.screen_look("x.png", "rapidocr", "auto", other)
            self.assertEqual(r[1:], want)
            self.assertEqual(asked, [True] if want[0] == "ko" else [])

    def test_windows_keeps_its_fast_reader_for_english(self):
        win = [{"text": ScreenLanguage.EN, "x": 1, "y": 1, "w": 400, "h": 30}]
        with mock.patch.object(APP, "rapidocr_available", lambda: True), mock.patch.object(APP, "ocr_windows", lambda png, lg: win), \
                mock.patch.object(APP, "rapid_raw", lambda png: [self.row(ScreenLanguage.EN, 480)]):
            self.assertIs(APP.screen_look("x.png", "winocr", "auto")[0], win)
            with mock.patch.object(APP, "rapid_raw", lambda png: [self.row(ScreenLanguage.JA, 480)]):
                self.assertEqual(APP.screen_look("x.png", "winocr", "auto")[1], "ja")

    def test_model_is_checked_and_fallback_is_tesseract(self):
        d = APP._rapid_dir()
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        self.addCleanup(shutil.rmtree, d, True)
        got = []

        def fetch(url, dest, **k):
            got.append(url)
            with open(dest, "wb") as f:
                f.write(b"not the model")
        said = []
        tess = [{"text": "네", "x": 1, "y": 1, "w": 9, "h": 9}]
        with mock.patch.object(APP, "rapid_installed", lambda k: True), mock.patch.object(APP, "_RAPID", {"fails": 0}), \
                mock.patch.object(APP, "download", fetch), mock.patch.object(APP, "screen_log", said.append), \
                mock.patch.object(APP, "tesseract_binary", lambda: "/t"), mock.patch.object(APP, "ocr_tesseract", lambda png, lang: tess):
            self.assertIs(APP.ocr_rapid("x.png", "ko"), tess)
            t_end = time.time() + 5
            while len(said) < 2 and time.time() < t_end:
                time.sleep(0.01)
            self.assertIs(APP.ocr_rapid("x.png", "ko"), tess)
            self.assertEqual((len(got), os.listdir(d)), (1, []), "ملف غير النموذج لا يبقى، ولا يُعاد التنزيل مع كل لقطة")
            with open(os.path.join(d, os.path.basename(APP.RAPID_KO_URL)), "wb") as f:
                f.write(b"x")
            with open(os.path.join(d, "mode"), "w") as f:
                f.write("ok")
            self.addCleanup(APP.readers_shut)
            with mock.patch.object(APP, "RAPID_PY", FAKE_READER):
                self.assertEqual([l["text"] for l in APP.ocr_rapid("x.png", "ko")], ["Read by ko"])
                p = APP._KoReader._inst.p
                self.assertIsNone(APP._RapidReader._inst)
                APP.readers_shut()
            self.assertIsNotNone(p.poll())


class ReadOnlyWhatChanged(unittest.TestCase):
    """القراءة على ستيم دك 1.5 ثانية للشاشة كلها. سطر حوار جديد يغيّر صندوقه وحده، فيُقرأ وحده ويبقى الباقي كما قُرئ."""
    W, H_ = 1280, 800

    def sig(self, *cells):
        sw, sh = APP.SCREEN_SIG_SIZE
        b = bytearray([40]) * (sw * sh)
        for x, y in cells:
            b[y * sw + x] = 200
        return bytes(b)

    def test_zone_and_merge(self):
        menu = {"text": "New Game", "x": 1000, "y": 40, "w": 160, "h": 30, "lh": 30}
        talk = {"text": "Old line", "x": 90, "y": 620, "w": 700, "h": 60, "lh": 28}
        paras = [menu, talk]
        z = APP.changed_zone(self.sig(), self.sig((10, 43), (30, 43)), self.W, self.H_, paras)
        x, y, w, h = z
        self.assertTrue(x < 90 and y < 620 and x + w > 790 and y + h > 680, z)  # الفقرة كاملة داخله، لا مقطوعة
        self.assertTrue(y > 70 and w * h < 0.25 * self.W * self.H_, z)
        got = APP.zone_merge(paras, z, [{"text": "New line", "x": 5, "y": 6, "w": 50, "h": 20, "lh": 20}])
        self.assertEqual([p["text"] for p in got], ["New Game", "New line"])
        self.assertEqual((got[1]["x"], got[1]["y"]), (x + 5, y + 6))
        self.assertEqual([p["text"] for p in APP.zone_merge(paras, z, [])], ["New Game"])  # أُغلق الحوار

    def test_whole_screen_when_it_must(self):
        s = self.sig()
        self.assertIsNone(APP.changed_zone(None, s, self.W, self.H_, []))
        self.assertIsNone(APP.changed_zone(s, s, self.W, self.H_, []))
        self.assertIsNone(APP.changed_zone(s, s + s, self.W, self.H_, []))  # تغيّرت المناطق
        self.assertIsNone(APP.changed_zone(s, self.sig((2, 2), (90, 50)), self.W, self.H_, []))  # مشهد كامل أو خلفية تتحرك


class TypedDialogue(unittest.TestCase):
    """حوار يُكتب حرفاً حرفاً: جملة من 98 حرفاً كانت ترسل 6 طلبات وتعرض 6 ترجمات. الآن تُنتظر حتى تكتمل."""
    LINE = "The elder has been waiting for you since dawn. Take this sword and leave the village before night."

    def setUp(self):
        self.t = APP.ScreenTyping()
        self.done = set()

    def para(self, src, **k):
        return dict({"src": src, "x": 100, "y": 600, "w": 9 * len(src), "h": 24, "lh": 24, "look": None}, **k)

    def feed(self, now, *paras):
        v = self.t.feed(list(paras), now, lambda s: s in self.done)
        self.done |= set(self.t.wanted())  # الترجمة تصل بين قراءة وأخرى
        return v

    def show(self, v):
        return [p["src"] if not p["held"] and p["src"] in self.done else p["say"] for p in v]

    def test_one_line_once(self):
        now, seen = 0.0, []
        for i in list(range(8, len(self.LINE), 7)) + [len(self.LINE)]:
            now += 0.25
            seen += self.show(self.feed(now, self.para(self.LINE[:i])))
        self.assertEqual(set(seen), {None}, "تُعرض ترجمة نصف جملة")
        self.assertFalse(self.t.settle(now + 0.1))
        self.assertTrue(self.t.settle(now + 0.4))
        self.assertEqual(self.show(self.t.view()), [self.LINE])
        # الجملة التالية في المكان نفسه: لا يُطلب منها حرف قبل أن تكتمل
        self.done = set()
        for i in (3, 9, 15):
            now += 0.25
            v = self.feed(now, self.para("Wait, who goes there?"[:i]))
            self.assertEqual((v[0]["held"], self.done), (True, set()))
        self.feed(now + 0.2, self.para("Wait, who goes there?"))
        self.assertEqual(self.done, {"Wait, who goes there?"})  # انتهت: تُطلب مبكراً، وتُعرض حين تثبت
        self.assertTrue(self.t.settle(now + 0.6))

    def test_pause_at_comma_and_endless_text(self):
        self.t._learn(self.para("x"))
        self.feed(0.0, self.para("Well,"))
        self.assertFalse(self.t.settle(0.5))
        self.assertTrue(self.t.settle(0.9))
        now = 1.0
        for i in range(8, 98, 3):  # نص لا يتوقف: لا يُنتظر أبداً
            now += 0.4
            self.feed(now, self.para(self.LINE[:i]))
        self.assertTrue(len(self.done) >= 2 and now > 8)

    def test_shown_text_stays_until_the_longer_one_arrives(self):
        self.feed(0.0, self.para("Hello there."))
        v = self.t.feed([self.para("Hello there. How")], 1.0, lambda s: s in self.done)
        self.assertEqual((v[0]["held"], v[0]["say"]), (True, "Hello there."))
        self.t.settle(2.0)
        self.assertEqual(self.t.view()[0]["say"], "Hello there.")

    def test_menus_and_whole_lines_do_not_wait(self):
        v = self.feed(0.0, self.para("New Game", y=40), self.para("Options", y=90), self.para(self.LINE))
        self.assertEqual(self.done, {"New Game", "Options", self.LINE})  # كلها طُلبت من أول قراءة
        self.assertEqual([p["held"] for p in v], [True, True, False])  # وتُعرض إن لم تطل في اللقطة التالية
        self.assertTrue(self.t.settle(0.06))
        self.assertFalse(any(p["held"] for p in self.t.view()))
        v = self.feed(0.5, self.para("New Game", y=40), self.para(self.LINE))
        self.assertFalse(any(p["held"] for p in v))
        v = self.feed(1.0, self.para("A new line that appears at once."))  # لم يُكتب هنا شيء حرفاً حرفاً
        self.assertFalse(v[0]["held"])
        self.t._learn(self.para("x"))
        for i in range(4):  # صارت تظهر كاملة (اللاعب ألغى الكتابة): يُنسى المكان
            self.feed(10.0 + i, self.para("%s whole line number" % "abcd"[i]))
        self.assertFalse(self.feed(20.0, self.para("Zebra again at once."))[0]["held"])

    def test_one_odd_reading_is_not_news(self):
        a, b = "Hold the gate until sunrise!", "Hold the gale until sunrise!"
        self.feed(0.0, self.para(a))
        self.assertEqual(self.show(self.feed(0.3, self.para(b))), [a])
        self.assertEqual(self.done, {a}, "قراءة خاطئة واحدة طُلبت")
        self.assertEqual(self.show(self.feed(0.6, self.para(a))), [a])
        # تغيّر حقيقي صغير: يثبت في القراءة الثانية، أو حين لا تتغير الشاشة بعده
        c, d = "Collect 3 potions for her.", "Collect 8 potions for her."
        self.feed(5.0, self.para(c))
        self.feed(5.3, self.para(d))
        self.assertTrue(self.t.settle(5.4))
        self.assertEqual([p["src"] for p in self.t.view()], [d])
        self.feed(6.0, self.para(c))
        self.assertEqual([p["src"] for p in self.feed(6.3, self.para(c))], [c])

    def test_missed_reading_over_moving_scene(self):
        p = self.para("Hold the gate until sunrise!", look={"moving": True})
        self.feed(0.0, p)
        self.assertEqual(len(self.feed(0.3)), 1)
        self.assertEqual(len(self.feed(0.6)), 0)
        self.feed(1.0, self.para("Hold the gate until sunrise!"))
        self.assertEqual(len(self.feed(1.3)), 0)  # خلفية ثابتة: أُغلق الحوار فتختفي فوراً

    def test_growth(self):
        for a, b, w in (("the eld", "the elder has", 1), ("no", "new game", 0), ("load game", "load game", 0),
                        ("the elder hos", "the elder has been", 1), ("turn left", "turn right now", 0),
                        ("村の", "村の番人", 1)):
            self.assertEqual(APP.text_grew(a, b), bool(w), (a, b))

    def test_spot_changed(self):
        sw, sh = APP.SCREEN_SIG_SIZE
        a = bytes(sw * sh)
        b = bytearray(a)
        b[10 * sw + 50] = 90
        self.assertTrue(APP.spot_changed(a, bytes(b), [(0.4, 0.1, 0.6, 0.3)]))
        self.assertFalse(APP.spot_changed(a, bytes(b), [(0.4, 0.5, 0.6, 0.9)]))
        self.assertTrue(APP.spot_changed(None, a, [(0, 0, 1, 1)]))


class WolfWineSoftMode(unittest.TestCase):
    """تقرير Living With Sister (الماك، Wine): «A previous boot failure detected … SoftModeFlag=1»."""

    def test_softmode_set_once(self):
        g = os.path.join(HOME, "WolfSoft")
        os.makedirs(g, exist_ok=True)
        ini = os.path.join(g, "Game.ini")
        with open(ini, "wb") as f:
            f.write(b"[Game]\r\nSoftModeFlag=0\r\nWindowMode=1\r\n")
        self.assertTrue(APP.wolf_wine_softmode(g))
        self.assertEqual(open(ini, "rb").read(), b"[Game]\r\nSoftModeFlag=1\r\nWindowMode=1\r\n")
        self.assertFalse(APP.wolf_wine_softmode(g))
        self.assertTrue(os.path.isfile(os.path.join(g, APP.BACKUP_DIR, "Game.ini")))
        self.assertFalse(APP.wolf_wine_softmode(os.path.join(HOME, "NoSuchGame")))


class JsonIdKeys(unittest.TestCase):
    """تقرير My Shrine Maiden Sister (Godot): ترجمة قيم «f» (تعبير الوجه) و«c» (الشخصية) و«bgm» أفقدت الشخصية صورتها."""

    def test_scenario_keys_kept(self):
        rows = [{"s": "Saya", "c": "s", "f": "innocence", "bg": "events/a.png", "m": "Hey, look at this old shrine.",
                 "fade_vol": {"player": "Voice", "vol": -3}},
                {"s": "user", "m": "Someone put a lot of work into this carving."},
                {"s": "Saya", "c": "s", "f": "smile", "bgm": "calm", "m": "It is so pretty, don't you think?"},
                {"s": "Saya", "c": "s", "f": "innocence", "voice": "saya_01", "m": "Let's clean it up together."},
                {"s": "user", "f": "smile", "m": "Sure, let's do that right now."},
                {"s": "Saya", "c": "s", "f": "innocence", "m": "Thank you so much for helping me."},
                {"m": "Saya smiled at me."}] + [{"fade_vol": {"player": ("Voice", "BGM")[i % 2], "vol": -3}} for i in range(4)]
        os.makedirs(os.path.join(HOME, "scn_ids"), exist_ok=True)
        p = os.path.join(HOME, "scn_ids", "scenario_ids.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"default": rows}, f, indent=2)
        h = APP.JsonHandler()
        ents = dict(h.extract(p))
        got = set(ents.values())
        self.assertIn("Hey, look at this old shrine.", got)
        for bad in ("innocence", "smile", "user", "calm", "saya_01", "s", "Voice"):
            self.assertNotIn(bad, got)
        self.assertIn("Saya", got)  # اسم المتحدث يظهر للاعب
        h.write(p, p, {k: "ترجمة" for k in ents})
        out = json.load(open(p, encoding="utf-8"))["default"]
        self.assertEqual((out[0]["f"], out[0]["c"], out[2]["bgm"]), ("innocence", "s", "calm"))
        self.assertEqual(out[0]["m"], "ترجمة")

    def test_keys_from_whole_folder(self):
        """ملف فيه «f» مرتين فقط: لا يكفي وحده، لكن بقية ملفات المجلد تثبت أنه معرّف (شخصيتان متداخلتان)."""
        d = os.path.join(HOME, "scn_folder")
        os.makedirs(d, exist_ok=True)
        big = [{"c": "s", "f": ("innocence", "smile")[i % 2], "m": "Line number %d of the story." % i} for i in range(8)]
        with open(os.path.join(d, "a.json"), "w", encoding="utf-8") as f:
            json.dump({"default": big}, f)
        small = [{"c": "s", "f": "carefree_smile", "m": "Short scene here."}, {"c": "k", "f": "worried", "m": "Another line."}]
        p = os.path.join(d, "b.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"default": small}, f)
        got = set(dict(APP.JsonHandler().extract(p)).values())
        self.assertEqual(got, {"Short scene here.", "Another line."})

    def test_translated_folder_and_codes(self):
        """جهاز المستخدم (5.127.4): ملفات المجلد كانت مترجمة من تعريب سابق («f»: «في حيرة» فيها مسافة) فلم يُعرف «f»
        رمزاً، وظهرت عينا الشخصية وحدهما. القيم العربية لا تدخل الحكم، والذاكرة تُحدَّث حين تتغير ملفات المجلد.
        و«BGM» و«LoopSound» رموز وإن بدأت بحرف كبير."""
        d = os.path.join(HOME, "scn_translated")
        os.makedirs(d, exist_ok=True)
        rows = [{"f": ("في حيرة", "البراءة", "smile", "carefree_smile")[i % 4], "c": "d", "n": "Saya waved.",
                 "fade_vol": {"player": ("BGM", "LoopSound")[i % 2]}, "s": ("Saya", "user")[i % 2],
                 "m": "Story line number %d here." % i} for i in range(12)]
        with open(os.path.join(d, "old.json"), "w", encoding="utf-8") as f:
            json.dump({"default": rows}, f, ensure_ascii=False)
        p = os.path.join(d, "new.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"default": [{"f": "worried", "s": "Saya", "m": "A new scene starts now."}]}, f)
        got = set(dict(APP.JsonHandler().extract(p)).values())
        self.assertEqual(got, {"A new scene starts now.", "Saya"})
        self.assertNotIn("BGM", set(dict(APP.JsonHandler().extract(os.path.join(d, "old.json"))).values()))
        # ملف جديد في المجلد بعد أول فحص: الذاكرة لا تبقى على الحكم القديم
        d2 = os.path.join(HOME, "scn_grow")
        os.makedirs(d2, exist_ok=True)
        p2 = os.path.join(d2, "a.json")
        with open(p2, "w", encoding="utf-8") as f:
            json.dump({"default": [{"f": "worried", "m": "First line of text."}]}, f)
        self.assertIn("worried", set(dict(APP.JsonHandler().extract(p2)).values()))
        with open(os.path.join(d2, "b.json"), "w", encoding="utf-8") as f:
            json.dump({"default": [{"f": ("worried", "smile")[i % 2], "m": "Line %d." % i} for i in range(8)]}, f)
        self.assertNotIn("worried", set(dict(APP.JsonHandler().extract(p2)).values()))


class GamescopeCapture(unittest.TestCase):
    """ستيم دك، وضع الألعاب: قائمة النوافذ فارغة وصورة ألعاب Proton لا تُرى بالتصوير العادي. الصورة تأتي من
    gamescope عبر PipeWire: pw-dump (المصدر ومقاسه) وgst-launch-1.0 (إطارات RGB خام، نأخذ آخرها)."""

    NODES = [{"id": 31, "info": {"props": {"media.class": "Audio/Sink", "node.name": "speakers"}}},
             {"id": 52, "info": {"props": {"media.class": "Video/Source", "node.name": "v4l2"},
                                 "params": {"EnumFormat": [{"size": {"width": 640, "height": 480}}]}}},
             {"id": 77, "info": {"props": {"media.class": "Video/Source", "node.name": "gamescope"},
                                 "params": {"EnumFormat": [{"size": {"width": 1280, "height": 800}}]}}}]

    def test_pick_node(self):
        self.assertEqual(APP.gamescope_pick_node(self.NODES), (77, 1280, 800))
        self.assertEqual(APP.gamescope_pick_node(self.NODES[:2]), (52, 640, 480))  # مصدر آخر إن لم يوجد gamescope
        self.assertIsNone(APP.gamescope_pick_node(self.NODES[:1]))

    def test_last_frame_and_padding(self):
        w, h = 5, 2  # 15 بايت للصف ← 16 مع التبطين
        f1, f2 = b"\x00" * 32, bytes(range(32))
        data, stride = APP.gamescope_last_frame(f1 + f2 + b"\x09" * 5, w, h)  # ذيل ناقص يُهمل
        self.assertEqual((data, stride), (f2, 16))
        with self.assertRaises(RuntimeError):
            APP.gamescope_last_frame(b"\x00" * 10, w, h)

    @unittest.skipIf(os.name == "nt", "أدوات Linux")
    def test_capture_with_system_tools(self):
        d = tempfile.mkdtemp(prefix="gs-")
        try:
            _write(os.path.join(d, "pw-dump"), "#!/bin/sh\ncat <<'EOF'\n%s\nEOF\n" % json.dumps(self.NODES))
            # gst-launch وهمي: يتأكد من المصدر والمقاس، ويرفض مكتبات البرنامج في البيئة، ويخرج إطارين
            _write(os.path.join(d, "gst-launch-1.0"), "#!/bin/sh\n"
                   "[ -n \"$LD_LIBRARY_PATH\" ] && { echo bad-env >&2; exit 3; }\n"
                   "echo \"$@\" | grep -q 'path=77' || exit 4\n"
                   "echo \"$@\" | grep -q 'width=1280,height=800' || exit 5\n"
                   "head -c 3072000 /dev/zero\nhead -c 3072000 /dev/zero | tr '\\0' 'A'\n")
            for n in ("pw-dump", "gst-launch-1.0"):
                os.chmod(os.path.join(d, n), 0o755)
            old = dict(os.environ)
            os.environ["PATH"] = d + os.pathsep + old.get("PATH", "")
            os.environ["LD_LIBRARY_PATH"] = "/bundled/lib"
            try:
                node = APP.gamescope_node()
                self.assertEqual(node, (77, 1280, 800))
                data, w, h, stride = APP.gamescope_capture(node)
            finally:
                os.environ.clear()
                os.environ.update(old)
            self.assertEqual((w, h, stride, len(data)), (1280, 800, 3840, 3072000))
            self.assertEqual(data[:3], b"AAA")  # الإطار الأخير لا الأول (قد يكون أسود)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_wayland_desktop_uses_xwayland(self):
        """ستيم دك، وضع سطح المكتب (Plasma على Wayland): «الطبقة الشفافة تحتاج جلسة X11». الواجهة تعمل عبر XWayland
        (ألعاب Proton نوافذ X11)، مع رجوع لـ wayland إن تعذّر xcb. لا يتغير اختيار المستخدم ولا وضع الألعاب."""
        f = APP.qt_prefer_xcb
        lin = sys.platform.startswith("linux")
        desk = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0",
                "XDG_CURRENT_DESKTOP": "KDE"}
        self.assertEqual(f(desk), "xcb;wayland" if lin else None)
        self.assertIsNone(f(dict(desk, QT_QPA_PLATFORM="wayland")))
        self.assertIsNone(f(dict(desk, XDG_CURRENT_DESKTOP="gamescope")))
        self.assertIsNone(f({k: v for k, v in desk.items() if k != "DISPLAY"}))  # بلا XWayland
        self.assertIsNone(f({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}))

    def test_session_detect(self):
        old = dict(os.environ)
        try:
            for k in ("XDG_CURRENT_DESKTOP", "GAMESCOPE_WAYLAND_DISPLAY", "SteamGamepadUI"):
                os.environ.pop(k, None)
            self.assertFalse(APP.gamescope_session())
            os.environ["XDG_CURRENT_DESKTOP"] = "gamescope"
            self.assertEqual(APP.gamescope_session(), sys.platform.startswith("linux"))
        finally:
            os.environ.clear()
            os.environ.update(old)


class LibraryConcurrentSet(unittest.TestCase):
    """خيوط تعدّل المكتبة معاً (الصور في الخلفية + الواجهة): كل تعديل يبقى، لا يكتب خيط نسخة قديمة فوق آخر."""

    def test_parallel_lib_set_keeps_all(self):
        import threading as th
        g = os.path.join(HOME, "lib-race-game")
        old = APP.lib_load()
        APP.lib_save(old + [{"path": g, "name": "Race", "engine": "custom"}])
        try:
            def worker(i):
                for j in range(15):
                    APP.lib_set(g, **{"k%d" % i: j})
            ts = [th.Thread(target=worker, args=(i,)) for i in range(8)]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
            e = APP.lib_get(g)
            self.assertEqual({k: e.get(k) for k in ("k%d" % i for i in range(8))}, {"k%d" % i: 14 for i in range(8)})
        finally:
            APP.lib_save(old)


class SiNiSistarRestoreBlocked(unittest.TestCase):
    """Sentry APP-6: macOS منع الكتابة داخل تطبيق اللعبة، فتوقف «إزالة التعريب» في منتصفه بخطأ غير مفهوم."""

    def test_nothing_changes_when_one_file_is_blocked(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        bak = os.path.join(root, APP.BACKUP_DIR)
        os.makedirs(bak)
        for nm in ("a.txt", "b.txt"):
            for d, body in ((root, "arabized"), (bak, "original")):
                with open(os.path.join(d, nm), "w") as f:
                    f.write(body)
        real, blocked = open, os.path.join(root, "b.txt")

        def fake(path, mode="r", *a, **k):
            if path == blocked and set(mode) & set("wa+"):
                raise PermissionError(1, "Operation not permitted", path)
            return real(path, mode, *a, **k)
        APP.open = fake
        try:
            with self.assertRaises(APP.RestoreBlocked) as cm:
                APP.restore_original(root)
        finally:
            del APP.open
        self.assertIn("b.txt", str(cm.exception))
        self.assertEqual(_read(os.path.join(root, "a.txt")), "arabized")  # لم يبدأ الاسترجاع أصلاً
        self.assertTrue(os.path.isdir(bak))
        self.assertEqual(APP.restore_original(root), 2)  # بعد السماح يكتمل
        self.assertEqual(_read(blocked), "original")

    def test_mac_app_message_names_the_setting(self):
        with mock.patch.object(APP.sys, "platform", "darwin"):
            ex = APP.RestoreBlocked("/x/SiNiSistar2.app/Contents/Resources/Data/resources.assets")
        self.assertTrue(ex.mac_app)
        self.assertIn("إدارة التطبيقات", str(ex))


class SafeExtract(unittest.TestCase):
    """Zip-Slip: أرشيف منزّل لا يكتب خارج مجلد الوجهة، بلا رجوع صامت للفك غير الآمن؛ والأرشيف السليم يُفك
    كاملاً بصلاحيات التشغيل وروابطه الداخلية. الفحص يمر بمرشّح tar الرسمي وبالفحص اليدوي (بايثون الماك 3.9)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="arc-")
        self.dest = os.path.join(self.tmp, "out", "dest")
        self.outside = os.path.join(self.tmp, "out")
        os.makedirs(self.dest)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _zip(self, entries):
        import stat
        import zipfile
        p = os.path.join(self.tmp, "a.zip")
        with zipfile.ZipFile(p, "w") as z:
            for name, data, mode in entries:
                zi = zipfile.ZipInfo(name)
                zi.external_attr = mode << 16
                z.writestr(zi, data)
        return p

    def _tar(self, entries):
        import tarfile
        p = os.path.join(self.tmp, "a.tar.gz")
        with tarfile.open(p, "w:gz") as t:
            for name, kind, val, mode in entries:
                ti = tarfile.TarInfo(name)
                ti.mode = mode
                if kind == "sym":
                    ti.type, ti.linkname = tarfile.SYMTYPE, val
                    t.addfile(ti)
                elif kind == "hard":
                    ti.type, ti.linkname = tarfile.LNKTYPE, val
                    t.addfile(ti)
                else:
                    ti.size = len(val)
                    t.addfile(ti, io.BytesIO(val))
        return p

    def _both_tar_paths(self):
        """مرة بمرشّح data الرسمي (إن وُجد)، ومرة بالفحص اليدوي كأن بايثون قديم بلا filter."""
        import tarfile
        yield "data" if hasattr(tarfile, "data_filter") else "manual"
        saved = getattr(tarfile, "data_filter", None)
        if saved is None:
            return
        del tarfile.data_filter
        try:
            yield "manual"
        finally:
            tarfile.data_filter = saved

    def _assert_nothing_outside(self):
        self.assertEqual(sorted(os.listdir(self.outside)), ["dest"])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "evil")))

    def test_zip_dotdot_rejected(self):
        p = self._zip([("ok.txt", b"1", 0o644), ("../evil.txt", b"x", 0o644)])
        with self.assertRaises(APP.UnsafeArchiveError):
            APP.safe_extract(p, self.dest)
        self._assert_nothing_outside()
        self.assertEqual(os.listdir(self.dest), [], "الفحص قبل كتابة أي ملف")

    def test_zip_absolute_rejected(self):
        for name in ("/tmp/arabizer-evil.txt", "C:\\evil.txt", "..\\evil.txt"):
            p = self._zip([(name, b"x", 0o644)])
            with self.assertRaises(APP.UnsafeArchiveError, msg=name):
                APP.safe_extract(p, self.dest)
        self.assertFalse(os.path.exists("/tmp/arabizer-evil.txt"))
        self._assert_nothing_outside()

    @unittest.skipIf(os.name == "nt", "الروابط الرمزية")
    def test_zip_symlink_outside_rejected(self):
        import stat
        for entries in ([("lnk", b"../..", stat.S_IFLNK | 0o777)],
                        [("lnk", b"/etc", stat.S_IFLNK | 0o777)],
                        [("lnk", b"../../..", stat.S_IFLNK | 0o777), ("lnk/evil.txt", b"x", 0o644)]):
            p = self._zip(entries)
            with self.assertRaises(APP.UnsafeArchiveError):
                APP.safe_extract(p, self.dest)
        self._assert_nothing_outside()

    @unittest.skipIf(os.name == "nt", "الروابط الرمزية")
    def test_existing_symlink_not_followed(self):
        os.symlink(self.outside, os.path.join(self.dest, "lnk"))
        p = self._zip([("lnk/evil.txt", b"x", 0o644)])
        with self.assertRaises(APP.UnsafeArchiveError):
            APP.safe_extract(p, self.dest)
        self._assert_nothing_outside()

    @unittest.skipIf(os.name == "nt", "الروابط الرمزية")
    def test_tar_symlink_outside_rejected(self):
        for how in self._both_tar_paths():
            for entries in ([("lnk", "sym", "../../x", 0o777)],
                            [("lnk", "sym", "/etc", 0o777)],
                            [("d/lnk", "sym", "../..", 0o777), ("d/lnk/evil", "file", b"x", 0o644)],
                            [("hl", "hard", "../evil", 0o644)],
                            [("../evil", "file", b"x", 0o644)],
                            [("/tmp/arabizer-evil", "file", b"x", 0o644)]):
                p = self._tar(entries)
                with self.assertRaises(APP.UnsafeArchiveError, msg="%s %s" % (how, entries)):
                    APP.safe_extract(p, self.dest)
                self._assert_nothing_outside()
                shutil.rmtree(self.dest)
                os.makedirs(self.dest)
        self.assertFalse(os.path.exists("/tmp/arabizer-evil"))

    def _check_good(self):
        self.assertEqual(_read(os.path.join(self.dest, "Game.app/Contents/MacOS/game")), "#!/bin/sh\n")
        self.assertEqual(_read(os.path.join(self.dest, "data/a.txt")), "hello")
        if os.name != "nt":
            self.assertTrue(os.stat(os.path.join(self.dest, "Game.app/Contents/MacOS/game")).st_mode & 0o100)
            lnk = os.path.join(self.dest, "Game.app/Contents/Current")
            self.assertTrue(os.path.islink(lnk))
            self.assertEqual(os.readlink(lnk), "MacOS")

    def test_good_zip_keeps_modes_and_links(self):
        import stat
        p = self._zip([("Game.app/Contents/MacOS/game", b"#!/bin/sh\n", stat.S_IFREG | 0o755),
                       ("Game.app/Contents/Current", b"MacOS", stat.S_IFLNK | 0o777),
                       ("data/", b"", stat.S_IFDIR | 0o755), ("data/a.txt", b"hello", stat.S_IFREG | 0o644)])
        APP.safe_extract(p, self.dest)
        self._check_good()
        APP.unzip_keep_modes(p, self.dest)  # فوق ملفات موجودة: يستبدلها
        self._check_good()

    def test_good_tar_keeps_modes_and_links(self):
        for how in self._both_tar_paths():
            p = self._tar([("Game.app/Contents/MacOS/game", "file", b"#!/bin/sh\n", 0o755),
                           ("Game.app/Contents/Current", "sym", "MacOS", 0o777),
                           ("data/a.txt", "file", b"hello", 0o644)])
            APP.safe_extract(p, self.dest)
            self._check_good()
            shutil.rmtree(self.dest)
            os.makedirs(self.dest)

    def test_tar_stream(self):
        import tarfile
        p = self._tar([("data/a.txt", "file", b"hello", 0o644), ("Game.app/Contents/MacOS/game", "file", b"#!/bin/sh\n", 0o755),
                       ("Game.app/Contents/Current", "sym", "MacOS", 0o777)])
        with open(p, "rb") as f, tarfile.open(fileobj=f, mode="r|gz") as t:
            APP.safe_extract(t, self.dest)
        self._check_good()
        p = self._tar([("../evil", "file", b"x", 0o644)])
        with open(p, "rb") as f, tarfile.open(fileobj=f, mode="r|gz") as t:
            with self.assertRaises(APP.UnsafeArchiveError):
                APP.safe_extract(t, self.dest)
        self._assert_nothing_outside()

    def test_no_raw_extractall_left(self):
        """كل فك أرشيف يمر بـ safe_extract: لا extractall خارج src/core/safe_archive.py."""
        src = os.path.join(H.REPO, "src")
        bad = []
        for d, _, fns in os.walk(src):
            for n in fns:
                if n.endswith(".py") and n != "safe_archive.py":
                    for i, ln in enumerate(_read(os.path.join(d, n)).splitlines(), 1):
                        code = ln.split("#")[0]
                        if re.search(r"\.extractall\(|\bz\.extract\(|\bt\.extract\(", code):
                            bad.append("%s:%d" % (os.path.relpath(os.path.join(d, n), src), i))
        self.assertEqual(bad, [])


class ConfigFilePermissions(unittest.TestCase):
    """~/.game_arabizer.json فيه مفاتيح خدمات الترجمة وتوكن GitHub: يُحفظ لصاحبه وحده (0600)."""

    @unittest.skipIf(os.name == "nt", "صلاحيات يونكس فقط")
    def test_save_cfg_is_private(self):
        import stat
        p = os.path.join(HOME, "cfg-perms.json")
        with open(p, "w", encoding="utf-8") as f:  # ملف قديم مقروء للجميع (الحفظ السابق)
            f.write("{}")
        os.chmod(p, 0o644)
        with open(p + ".tmp", "w", encoding="utf-8") as f:  # وملف مؤقت بقي من حفظ انقطع
            f.write("")
        os.chmod(p + ".tmp", 0o666)
        APP.save_cfg({"provider": "google", "deepl_key": "secret"}, p)
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600)
        self.assertFalse(os.path.exists(p + ".tmp"))
        with open(p, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["deepl_key"], "secret")

    def test_tk_saves_through_save_cfg(self):
        """واجهة Tk تحفظ بنفس الحفظ الذري، وتبقي إعدادات الواجهة الحديثة (كانت تكتب مفاتيحها وحدها فوق الملف)."""
        src = open(os.path.join(H.REPO, "src", "ui", "tk_gui.py"), encoding="utf-8").read()
        self.assertIn("save_cfg({**cfg, **c}, cfg_path)", src)
        self.assertNotIn("json.dump(", src)


class GalleryVideoNoMultimedia(unittest.TestCase):
    """Sentry GAME-ARABIZER-APP-3 (ستيم دك، 5.95.5): PySide6 بلا QtMultimedia ← كل ضغطة على صورة المعرض
    كانت ترمي ImportError من toggle_video لأن الاستيراد قبل فحص «هل يعمل فيديو أصلاً»."""

    def test_click_without_qtmultimedia(self):
        import textwrap
        import types
        from unittest import mock
        src = open(H.APP, encoding="utf-8").read()
        a = src.index("    def toggle_video(self):")
        body = textwrap.dedent(src[a:src.index("    def resizeEvent(", a)])
        ns = {}
        exec(body, ns)
        fake = types.ModuleType("PySide6")  # PySide6 مثبتة بلا وحدة الفيديو
        with mock.patch.dict(sys.modules, {"PySide6": fake}):
            sys.modules.pop("PySide6.QtMultimedia", None)
            me = types.SimpleNamespace(player=None, playing_video=False)
            self.assertFalse(ns["toggle_video"](me))


class WolfReportArchives(unittest.TestCase):
    """Sister Travel و Leanna's Slice of Life (ستيم دك): بياناتهما في أرشيفات ‎.wolf‎ والتقرير لم يكن يحمل منها
    شيئاً. التقرير يحمل الآن رأس كل أرشيف وأرشيفي النصوص الصغيرين وأسماء ملفات مجلد اللعبة، لبناء فكها."""

    def test_report_has_wolf_headers_and_text_archives(self):
        import zipfile
        g = os.path.join(HOME, "WolfGame")
        data = os.path.join(g, "Data")
        os.makedirs(data, exist_ok=True)
        with open(os.path.join(g, "Game.exe"), "wb") as f:
            f.write(b"MZ")
        with open(os.path.join(data, "BasicData.wolf"), "wb") as f:
            f.write(b"\x11\x22" * 300)
        with open(os.path.join(data, "BGM.wolf"), "wb") as f:
            f.write(b"\x33" * 5000)
        out = APP.make_report({"name": "Wolf Game", "path": data, "engine": "wolf"})
        z = zipfile.ZipFile(out)
        heads = z.read("game/wolf/headers.txt").decode()
        self.assertIn("BasicData.wolf\t600\t" + ("1122" * 128), heads)
        self.assertIn("BGM.wolf\t5000\t", heads)
        self.assertEqual(z.read("game/wolf/BasicData.wolf"), b"\x11\x22" * 300)
        self.assertNotIn("game/wolf/BGM.wolf", z.namelist())  # أرشيفات الصور والصوت: الرأس فقط
        self.assertIn("Game.exe\t2", z.read("game/wolf/game_dir.txt").decode())


class ProtonRunner(unittest.TestCase):
    """لينكس وستيم دك: تشغيل ألعاب ويندوز من خارج Steam بنسخة Proton مثبتة، مختارة من قائمة منسدلة."""

    def _steam(self):
        steam = os.path.join(HOME, ".local", "share", "Steam")
        sd = os.path.join(HOME, "sdcard")  # مكتبة ثانية (بطاقة SD) في libraryfolders.vdf
        script = "#!/usr/bin/env python3\nimport json, os, sys\njson.dump({'argv': sys.argv[1:], 'env': dict(os.environ)}, " \
                 "open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ran.json'), 'w'))\n"
        made = []
        for base, n in ((steam, "Proton 8.0"), (steam, "Proton 9.0 (Beta)"), (steam, "Proton - Experimental"),
                        (sd, "Proton 7.0")):
            d = os.path.join(base, "steamapps", "common", n)
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "proton"), "w") as f:
                f.write(script)
            os.chmod(os.path.join(d, "proton"), 0o755)
            made.append(d)
        os.makedirs(os.path.join(steam, "steamapps", "common", "Proton EasyAntiCheat Runtime"), exist_ok=True)  # بلا proton
        ge = os.path.join(steam, "compatibilitytools.d", "GE-Proton9-20")
        os.makedirs(ge, exist_ok=True)
        with open(os.path.join(ge, "proton"), "w") as f:
            f.write(script)
        os.chmod(os.path.join(ge, "proton"), 0o755)
        with open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), "w") as f:
            f.write('"libraryfolders"\n{\n "0"\n {\n  "path"  "%s"\n }\n "1"\n {\n  "path"  "%s"\n }\n}\n' % (steam, sd))
        return steam, ge

    @unittest.skipUnless(sys.platform.startswith("linux"), "Proton Linux فقط")
    def test_find_pick_and_run(self):
        steam, ge = self._steam()
        names = [x["name"] for x in APP.find_protons()]
        self.assertEqual(names, ["Proton 9.0 (Beta)", "Proton 8.0", "Proton 7.0", "Proton - Experimental", "GE-Proton9-20"])
        self.assertEqual(APP.detect_runners().get("proton"), APP.find_protons()[0]["path"])
        self.assertEqual(APP.pick_runner("proton", None, "GE-Proton9-20"), ("proton", os.path.join(ge, "proton")))
        self.assertEqual(APP.pick_runner("proton", None, "محذوفة")[1], APP.find_protons()[0]["path"])  # الافتراضية
        self.assertEqual(APP.runner_name("proton", {"proton": "GE-Proton9-20"}, {}), "GE-Proton9-20")
        g = os.path.join(HOME, "WinGame")
        os.makedirs(g, exist_ok=True)
        exe = os.path.join(g, "Game.exe")
        open(exe, "wb").close()
        open(os.path.join(g, "winhttp.dll"), "wb").close()  # BepInEx
        os.environ["PYTHONHOME"] = "/nonexistent-runtime"
        try:
            proc = APP.run_windows_exe(exe, "proton", os.path.join(ge, "proton"), g)
            proc.wait(30)
        finally:
            os.environ.pop("PYTHONHOME", None)
        ran = json.load(open(os.path.join(ge, "ran.json")))
        self.assertEqual(ran["argv"], ["run", exe])
        env = ran["env"]
        self.assertTrue(env["STEAM_COMPAT_DATA_PATH"].startswith(os.path.join(APP.CACHE_DIR, "proton", "WinGame-")))
        self.assertEqual(env["STEAM_COMPAT_INSTALL_PATH"], g)
        self.assertIn("winhttp=n,b", env["WINEDLLOVERRIDES"])
        self.assertNotIn("PYTHONHOME", env)
        self.assertTrue(os.path.isfile(proc.arabizer_log))
        # تقرير ستيم دك (Proton 11): Proton الحديث يطلب Steam Linux Runtime (sniper)؛ بدونها يفتح Wine بلا اللعبة
        pdir = os.path.join(steam, "steamapps", "common", "Proton 9.0 (Beta)")
        with open(os.path.join(pdir, "toolmanifest.vdf"), "w") as f:
            f.write('"manifest"\n{\n  "commandline" "/proton %verb%"\n  "require_tool_appid" "1628350"\n}\n')
        self.assertEqual(APP.proton_command(os.path.join(pdir, "proton"), exe),
                         ([os.path.join(pdir, "proton"), "run", exe], [pdir]))  # البيئة غير مثبتة: المباشر
        rt = os.path.join(steam, "steamapps", "common", "SteamLinuxRuntime_sniper")
        os.makedirs(rt, exist_ok=True)
        with open(os.path.join(steam, "steamapps", "appmanifest_1628350.acf"), "w") as f:
            f.write('"AppState"\n{\n  "appid" "1628350"\n  "installdir" "SteamLinuxRuntime_sniper"\n}\n')
        entry = os.path.join(rt, "_v2-entry-point")
        with open(entry, "w") as f:
            f.write("#!/usr/bin/env python3\nimport json, os, sys\njson.dump({'argv': sys.argv[1:], 'env': dict(os.environ)}, "
                    "open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ran.json'), 'w'))\n")
        os.chmod(entry, 0o755)
        APP.run_windows_exe(exe, "proton", os.path.join(pdir, "proton"), g).wait(30)
        ran = json.load(open(os.path.join(rt, "ran.json")))
        self.assertEqual(ran["argv"], ["--verb=waitforexitandrun", "--", os.path.join(pdir, "proton"),
                                       "waitforexitandrun", exe])
        self.assertEqual(ran["env"]["STEAM_COMPAT_TOOL_PATHS"], pdir + ":" + rt)
        self.assertEqual(ran["env"]["SteamAppId"], "0")

    def test_no_proton_off_linux(self):
        if sys.platform.startswith("linux"):
            self.assertIn("proton", dict(APP.WIN_RUNNERS))
        else:
            self.assertNotIn("proton", dict(APP.WIN_RUNNERS))
            self.assertEqual(APP.find_protons(), [])


class NativeLoveNw(unittest.TestCase):
    """ألعاب ويندوز بلا نسخة ماك: LÖVE (أرشيف ملصق بـ love.exe) و NW.js (Construct / Tyrano / HTML5) بلا Wine."""

    @staticmethod
    def _fused(path, files, prefix=b"MZ\x90\x00fake-windows-exe" * 50):
        import zipfile
        import io
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for n, data in files.items():
                z.writestr(n, data)
        with open(path, "wb") as f:
            f.write(prefix + buf.getvalue())

    def test_love_fused_exe(self):
        import zipfile
        g = os.path.join(HOME, "LoveWinGame")
        os.makedirs(g, exist_ok=True)
        open(os.path.join(g, "love.dll"), "wb").close()
        exe = os.path.join(g, "MyGame.exe")
        self._fused(exe, {"main.lua": "print('hi')", "conf.lua": "function love.conf(t) t.version = \"0.10.2\" end"})
        self.assertEqual(APP.love_native_plan(g), (exe, "0.10.2"))
        lf = APP.love_game_file(exe)
        self.assertTrue(lf.endswith(".love") and lf.startswith(APP.CACHE_DIR))
        self.assertIn("main.lua", zipfile.ZipFile(lf).namelist())
        self.assertEqual(APP.love_game_file(exe), lf)  # بلا تغيير: نفس النسخة
        self._fused(exe, {"main.lua": "print('مرحبا')", "conf.lua": ""})  # بعد التعريب يتغيّر الملف
        t = os.path.getmtime(lf) + 5
        os.utime(exe, (t, t))
        self.assertIn("مرحبا", zipfile.ZipFile(APP.love_game_file(exe)).read("main.lua").decode())
        self.assertEqual(APP.love_version(exe), "11.5")  # بلا إصدار في conf.lua: الأحدث
        real_plat = APP.sys.platform
        APP.sys.platform = "darwin"
        try:
            how = APP.find_launch({"path": g, "name": "LoveWinGame"})
        finally:
            APP.sys.platform = real_plat
        self.assertEqual((how or {}).get("kind"), "love", how)
        # LÖVE المحمّل يجب أن يطابق البصمة الرسمية
        old = APP.download

        def fake_dl(url, dest, progress=None, **k):
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, "wb").write(b"not love")
            return dest
        APP.download = fake_dl
        try:
            with self.assertRaises(RuntimeError):
                APP.install_love("11.5", step=lambda m: None)
        finally:
            APP.download = old
        self.assertIsNone(APP.find_love("11.5"))

    @unittest.skipIf(os.name == "nt", "سكربت تشغيل وهمي (يونكس)")
    def test_run_love_passes_love_file(self):
        g = os.path.join(HOME, "LoveRun")
        os.makedirs(g, exist_ok=True)
        open(os.path.join(g, "love.dll"), "wb").close()
        exe = os.path.join(g, "Run.exe")
        self._fused(exe, {"main.lua": "x=1"})
        fake = os.path.join(HOME, "fake_love.sh")
        out = os.path.join(HOME, "love_args.txt")
        with open(fake, "w") as f:
            f.write("#!/bin/sh\necho \"$@\" > '%s'\n" % out)
        os.chmod(fake, 0o755)
        APP.run_love(exe, fake).wait(20)
        self.assertEqual(open(out).read().strip(), APP.love_game_file(exe))

    def test_nw_packed_exe(self):
        g = os.path.join(HOME, "ConstructWinGame")
        os.makedirs(g, exist_ok=True)
        for n in ("nw.dll", "nw_elf.dll"):
            open(os.path.join(g, n), "wb").close()
        exe = os.path.join(g, "Game.exe")
        self._fused(exe, {"package.json": '{"main": "index.html", "name": "c2game"}', "index.html": "<html></html>",
                          "c2runtime.js": "//", "data.js": "{}"})
        how = APP.find_launch({"path": g, "name": "ConstructWinGame"})
        if os.name != "nt":
            self.assertEqual(how, {"kind": "nwjs", "target": exe, "nw_pack": True})
        d = APP.nw_unpacked(exe)
        self.assertTrue(d.startswith(APP.CACHE_DIR) and os.path.isfile(os.path.join(d, "index.html")))
        self.assertFalse(os.path.exists(os.path.join(g, "index.html")))  # مجلد اللعبة لا يُكتب فيه
        self.assertEqual(APP.nw_unpacked(exe), d)
        # مجلد package.nw مفكوك: يُشغَّل كما هو
        g2 = os.path.join(HOME, "TyranoWin")
        os.makedirs(os.path.join(g2, "package.nw"), exist_ok=True)
        open(os.path.join(g2, "nw.dll"), "wb").close()
        open(os.path.join(g2, "package.nw", "package.json"), "w").write('{"main": "index.html"}')
        self.assertEqual(APP.nw_native_plan(g2, unpack=False), os.path.join(g2, "package.nw"))
        # بلا NW.js (لا nw.dll): ليست من شأنها
        g3 = os.path.join(HOME, "PlainExe")
        os.makedirs(g3, exist_ok=True)
        self._fused(os.path.join(g3, "x.exe"), {"package.json": "{}"})
        self.assertIsNone(APP.nw_native_plan(g3, unpack=False))


class WolfV2Archive(unittest.TestCase):
    """WOLF RPG Editor 2.x (Sister Travel و Leanna's Slice of Life من ستيم دك): أرشيفات DXLib الإصدار 6 تُفك،
    والنصوص Shift-JIS تُكتب بالرموز المحجوزة (كـ System 4)، وخط اللعبة يرسمها حروفاً عربية."""

    @staticmethod
    def _dxa(files, press=(), key=None):
        """أرشيف DXLib إصدار 6 بمفتاح WOLF 2.20 (كما يكتبه المحرك)، أو بمفتاح خاص باللعبة."""
        import struct
        key = key or APP._dxa_key(APP._DXA_V2_KEYS[2])
        names, recs, data = b"", [], b""
        for n, body in files.items():
            nb = n.encode("cp932")
            k = (len(nb) + 4) // 4
            na = len(names)
            names += struct.pack("<HH", k, 0) + nb.upper().ljust(k * 4, b"\0") + (nb + b"\0").ljust(k * 4, b"\0")
            if n in press:
                stream = b"ABCDEFGH" + bytes([0xFF, 32, 7])  # 8 حروف ثم نسخ 8 من مسافة 8
                pb = struct.pack("<II", 16, 9 + len(stream)) + b"\xff" + stream
                recs.append((na, 0x20, len(data), 16, len(pb)))
                data += APP._dxa_xor(pb, key, 16)
            else:
                recs.append((na, 0x20, len(data), len(body), 0xFFFFFFFFFFFFFFFF))
                data += APP._dxa_xor(body, key, len(body))
        ft = b"".join(struct.pack("<QQ24xQQQ", *r) for r in recs)
        dt = struct.pack("<QQQQ", 0, 0xFFFFFFFFFFFFFFFF, len(recs), 0)
        hb = names + ft + dt
        ntab = 48 + len(data)
        head = struct.pack("<HHIQQQQQ", 0x5844, 6, len(hb), 48, ntab, len(names), len(names) + len(ft), 932)
        return APP._dxa_xor(head, key, 0) + data + APP._dxa_xor(hb, key, 0)

    @staticmethod
    def _map(msg):
        import struct

        def s(t):
            return struct.pack("<I", len(t) + 1) + t + b"\0"

        def cmd(cid, strs):
            return bytes([1]) + struct.pack("<I", cid) + bytes([0, len(strs)]) + b"".join(s(x) for x in strs) + b"\0"
        b = b"\0" * 10 + b"WOLFM\0" + b"\0" * 9 + s(b"") + struct.pack("<4I", 0, 1, 1, 1) + b"\0" * 12
        b += b"\x6f\x39\x30\x00\x00" + b"\0" * 4 + s(b"") + struct.pack("<4I", 0, 0, 1, 0)
        b += b"\x79" + b"\0" * 4 + s(b"") + b"\0" * 47 + struct.pack("<I", 0)
        b += struct.pack("<I", 2) + cmd(101, [msg]) + cmd(0, [])
        return b + b"\0" * 7 + b"\x7a" + b"\x70"

    @staticmethod
    def _gamedat():
        import struct
        strs = [b"Sister", b"0000-0000", b"key", b"Delius-Regular", b"Arial Black", "ＭＳ ゴシック".encode("cp932"),
                b"Courier New", b"", b" 1.00"]
        return b"\x00W\x00\x00OL\x00FM\x00" + struct.pack("<I", 2) + b"\x10\x08" + struct.pack("<I", len(strs)) + \
            b"".join(struct.pack("<I", len(x) + 1) + x + b"\0" for x in strs) + b"\0" * 8

    def test_unpack_translate_font(self):
        g = os.path.join(HOME, "SisterTravel2")
        os.makedirs(g, exist_ok=True)
        open(os.path.join(g, "Game.exe"), "wb").close()
        msg = "@1\n\\f[9]A windy hill that overlooks the plains.".encode("cp932")
        with open(os.path.join(g, "BasicData.wolf"), "wb") as f:
            f.write(self._dxa({"Game.dat": self._gamedat(), "CommonEvent.dat": b"", "test.txt": b""}, press=("test.txt",)))
        with open(os.path.join(g, "MapData.wolf"), "wb") as f:
            f.write(self._dxa({"Map001.mps": self._map(msg)}))
        self.assertTrue(APP.wolf_archive_ok(os.path.join(g, "BasicData.wolf")))
        files = APP.dxa_read(os.path.join(g, "BasicData.wolf"))
        self.assertEqual(files["test.txt"], b"ABCDEFGHABCDEFGH")  # فك الضغط
        self.assertEqual(files["Game.dat"], self._gamedat())
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "wolf")
        self.assertEqual(info["note"], "")
        mp = os.path.join(g, "Data", "MapData", "Map001.mps")
        self.assertIn(mp, info["files"])
        APP.wolf2_unpack(g, log=lambda m: None)
        h = APP.handler_for(mp)
        ents = h.extract(mp)
        self.assertEqual(len(ents), 1)
        self.assertIn("windy hill", ents[0][1])
        ar = APP.arabize("تل عاصف يطل على السهول", "reshape_reverse", 0)
        self.assertTrue(ents[0][1].startswith("\\f[9]"))
        h.write(mp, mp, {ents[0][0]: "\\f[9]" + ar})  # رمز حجم الخط يبقى كما هو في الترجمة
        b = open(mp, "rb").read()
        self.assertEqual(len(APP.wolf_slots(mp)), 1)
        q, ln, _ = APP.wolf_slots(mp)[0]
        raw = b[q + 4:q + 3 + ln]
        self.assertTrue(raw.startswith(b"@1\n\\f[9]"))
        self.assertEqual(raw[len(b"@1\n\\f[9]"):].decode("cp932"),
                         "".join(chr(next(k for k, v in APP.s4_unicode_map().items() if v == ord(c))) if ord(c) > 0x600
                                 else c for c in ar if not APP._is_harakah(c)))
        if APP._ensure_module("fontTools", "fonttools", lambda m: None):
            from fontTools.ttLib import TTFont
            src = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            if os.path.isfile(src):
                with mock.patch.object(APP, "_rgss_font", lambda log=print: (src, "DejaVu Sans")):
                    self.assertTrue(APP.install_wolf_font({"root": g}, log=lambda m: None))
                cm = TTFont(os.path.join(g, "ArabizerSans.ttf")).getBestCmap()
                um = APP.s4_unicode_map()
                self.assertTrue(all(k in cm for k in um))
                gd = open(os.path.join(g, "Data", "BasicData", "Game.dat"), "rb").read()
                self.assertIn(b"Arabizer Sans", gd)
                self.assertNotIn(b"Delius-Regular", gd)
        self.assertEqual(APP.wolf_unshadow(g, log=lambda m: None), 2)
        self.assertFalse(os.path.exists(os.path.join(g, "BasicData.wolf")))

    def test_arabized_file_never_becomes_the_original(self):
        """تقرير Niplheim's Hunter (5.148.2، «مشاكل بالتعريب»): نص اللعبة صار هذياناً («قرد محترق»، Juxian).
        على جهاز المستخدم: النسخة الاحتياطية للملفات المفكوكة كانت الملفات المعرّبة نفسها، فأُعيد تعريبها:
        الحروف العربية في WOLF 2 رموز Shift-JIS محجوزة، تُقرأ كانجي نادراً ويترجمها المترجم كأنها صينية.
        كاشف «هذا ملف معرّب» كان يبحث عن عربي UTF-8 فقط فلم يرها."""
        g = os.path.join(HOME, "WolfPoison")
        os.makedirs(g, exist_ok=True)
        open(os.path.join(g, "Game.exe"), "wb").close()
        msg = "@1\nA windy hill that overlooks the plains.".encode("cp932")
        with open(os.path.join(g, "BasicData.wolf"), "wb") as f:
            f.write(self._dxa({"Game.dat": self._gamedat(), "CommonEvent.dat": b""}))
        with open(os.path.join(g, "MapData.wolf"), "wb") as f:
            f.write(self._dxa({"Map001.mps": self._map(msg)}))
        APP.wolf2_unpack(g, log=lambda m: None)
        mp = os.path.join(g, "Data", "MapData", "Map001.mps")
        orig = open(mp, "rb").read()
        self.assertFalse(APP._has_arabic_file(mp))
        h = APP.handler_for(mp)
        ents = h.extract(mp)
        h.write(mp, mp, {ents[0][0]: APP.arabize("تل عاصف يطل على السهول", "reshape_reverse", 0)})
        self.assertTrue(APP._has_arabic_file(mp), "ملف WOLF معرّب (رموز Shift-JIS المحجوزة) لم يُعرف أنه معرّب")
        self.assertEqual(APP.wolf_unshadow(g, log=lambda m: None), 2)  # الأرشيفان الأصليان في النسخة الاحتياطية
        bk = os.path.join(g, APP.BACKUP_DIR, "Data", "MapData", "Map001.mps")
        os.makedirs(os.path.dirname(bk), exist_ok=True)
        shutil.copy2(mp, bk)  # الحالة على جهاز المستخدم: «الأصل» المحفوظ هو الملف المعرّب
        logs = []
        proj = APP.prepare_in_place(APP.detect_game(g), log=logs.append)
        src = [e for f_ in proj.files if f_["out"] == mp for e in f_["entries"]]
        self.assertEqual(len(src), 1, logs)
        self.assertIn("windy hill", src[0][1])  # الأصل استُخرج من أرشيف اللعبة، لا من الملف المعرّب
        self.assertEqual(open(bk, "rb").read(), orig)
        # بلا أرشيف يُرجع منه الأصل: الملف المعرّب لا يُترجم مرة ثانية، ويُقال ذلك
        for nm in ("MapData.wolf", "BasicData.wolf"):
            os.remove(os.path.join(g, APP.BACKUP_DIR, nm))
        shutil.copy2(mp, bk)
        logs = []
        proj = APP.prepare_in_place(APP.detect_game(g), log=logs.append)
        self.assertEqual([f_ for f_ in proj.files if f_["out"] == mp], [], "ملف معرّب أُعيدت ترجمته بلا أصل")
        self.assertTrue(any("Map001.mps" in m for m in logs), logs)

    def test_repack_single_data_wolf(self):
        """Imouto! Life على الماك: المجلد المفكوك وحده يُسقط اللعبة حتى بملفاتها الأصلية، وأرشيفها يعمل. الملفات المعرّبة
        تُكتب في Data.wolf جديد بنفس المفتاح والبنية، من الأصل المحفوظ، والمجلد يبقى للعمل."""
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        key = bytes([0xc7, 0x05, 0xca, 0x7d, 0x8d, 0xe3, 0xde, 0xf1, 0xd9, 0x0c, 0x85, 0xf4])
        with open(os.path.join(g, "Data.wolf"), "wb") as f:
            f.write(self._dxa({"Game.dat": self._gamedat(), "CommonEvent.dat": b"EN", "pic.txt": b""},
                              press=("pic.txt",), key=key))
        os.makedirs(os.path.join(g, "Data", "BasicData"))
        for n, b in (("Game.dat", self._gamedat()), ("CommonEvent.dat", "عربي".encode("utf-8"))):
            with open(os.path.join(g, "Data", "BasicData", n), "wb") as f:
                f.write(b)
        # الأرشيف التجريبي بلا مجلدات: ملفاته في جذره، فنقرأ «BasicData/» من مسار أعمق عبر new_data مباشرة
        n = APP.dxa_repack(os.path.join(g, "Data.wolf"), os.path.join(g, "out.wolf"),
                           lambda rel: "عربي".encode("utf-8") if rel == "CommonEvent.dat" else None)
        self.assertEqual(n, 1)
        files = APP.dxa_read(os.path.join(g, "out.wolf"))
        self.assertEqual(files["CommonEvent.dat"], "عربي".encode("utf-8"))
        self.assertEqual(files["Game.dat"], self._gamedat())
        self.assertEqual(files["pic.txt"], b"ABCDEFGHABCDEFGH")  # المضغوط يُنسخ كما هو
        self.assertEqual(APP.wolf_unshadow(g, log=lambda m: None), 0)  # Data.wolf الواحد لا يُنقل بعد الآن
        self.assertTrue(os.path.isfile(os.path.join(g, "Data.wolf")))

    def test_font_keeps_gamedat_size_field(self):
        """Imouto! Life (تقرير 5.128.1): «Basic info data Game.dat is corrupted» بعد التعريب. بعد نصوص Game.dat خانة
        بحجم الملف ناقص واحد؛ تغيير اسم الخط كبّر الملف 3 بايت فرفضته اللعبة. الخانة تُحدَّث مع الحجم الجديد."""
        import struct
        src = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        if not os.path.isfile(src):
            self.skipTest("لا خط للفحص")
        g = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, g, True)
        bd = os.path.join(g, "Data", "BasicData")
        os.makedirs(bd)
        strs = [b"My Game\0", b"0000-0000\0", b"key\0", b"Noto Sans JP Medium\0", b"Arial\0", b"Arial\0", b"\0"]
        body = b"\x00W\x00\x00OL\x00FM\x00" + struct.pack("<I", 2) + b"\x10\x08" + struct.pack("<I", len(strs))
        body += b"".join(struct.pack("<I", len(x)) + x for x in strs)
        tail = b"\x0b\x00\x00\x00" + b"rest-of-file"
        n = len(body) + 4 + len(tail)
        with open(os.path.join(bd, "Game.dat"), "wb") as f:
            f.write(body + struct.pack("<I", n - 1) + tail)
        with mock.patch.object(APP, "_rgss_font", lambda log=print: (src, "DejaVu Sans")):
            self.assertTrue(APP.install_wolf_font({"root": g}, log=lambda m: None))
        gd = open(os.path.join(bd, "Game.dat"), "rb").read()
        self.assertIn(b"Arabizer Sans", gd)
        i = gd.index(tail)
        self.assertEqual(struct.unpack_from("<I", gd, i - 4)[0], len(gd) - 1)
        # ملف عُرّب بإصدار قديم: الخط صار «Arabizer Sans» والخانة بقيت على الحجم الأصلي، وإعادة التعريب تصلحه
        with open(os.path.join(bd, "Game.dat"), "wb") as f:
            f.write(gd[:i - 4] + struct.pack("<I", n - 1) + gd[i:])
        with mock.patch.object(APP, "_rgss_font", lambda log=print: (src, "DejaVu Sans")):
            self.assertTrue(APP.install_wolf_font({"root": g}, log=lambda m: None))
        gd = open(os.path.join(bd, "Game.dat"), "rb").read()
        self.assertEqual(struct.unpack_from("<I", gd, gd.index(tail) - 4)[0], len(gd) - 1)

    def test_single_data_wolf_game_key(self):
        """Imouto! Life ~Monochrome~ (Sentry APP-D): كل البيانات في ‎Data.wolf‎ واحد بجانب Game.exe، بمفتاح خاص باللعبة.
        المفتاح يُستنتج من رأس الأرشيف، ويُفك الأرشيف كله في ‎Data/‎ (فيه الصور والأصوات أيضاً) للتعريب، ثم يُكتب المعرّب داخله."""
        g = os.path.join(HOME, "ImoutoLife")
        os.makedirs(g, exist_ok=True)
        open(os.path.join(g, "Game.exe"), "wb").close()
        key = bytes([0xc7, 0x05, 0xca, 0x7d, 0x8d, 0xe3, 0xde, 0xf1, 0xd9, 0x0c, 0x85, 0xf4])
        with open(os.path.join(g, "Data.wolf"), "wb") as f:
            f.write(self._dxa({"BasicData/Game.dat": self._gamedat(), "BasicData/CommonEvent.dat": b"",
                               "MapData/Map001.mps": self._map(b"Where am I right now?"),
                               "Picture/cg.png": b"\x89PNG"}, key=key))
        self.assertTrue(APP.wolf_archive_ok(os.path.join(g, "Data.wolf")))
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "wolf")
        self.assertEqual(info["note"], "")
        mp = os.path.join(g, "Data", "MapData", "Map001.mps")
        self.assertIn(mp, info["files"])
        APP.wolf2_unpack(g, log=lambda m: None)
        self.assertEqual(open(os.path.join(g, "Data", "Picture", "cg.png"), "rb").read(), b"\x89PNG")
        self.assertIn("Where am I", APP.handler_for(mp).extract(mp)[0][1])
        # لا يُنقل الأرشيف (اللعبة لا تقرأ المجلد وحده)، بل يُبنى من جديد بالملفات المعرّبة، والأصل في النسخة الاحتياطية
        self.assertEqual(APP.wolf_unshadow(g, log=lambda m: None), 0)
        h = APP.handler_for(mp)
        h.write(mp, mp, {h.extract(mp)[0][0]: APP.arabize("أين أنا الآن؟", "reshape_reverse", 0)})
        self.assertEqual(APP.wolf_repack(g, log=lambda m: None), 1)
        self.assertTrue(os.path.isfile(os.path.join(g, APP.BACKUP_DIR, "Data.wolf")))
        files = APP.dxa_read(os.path.join(g, "Data.wolf"))
        self.assertEqual(files["MapData/Map001.mps"], open(mp, "rb").read())
        self.assertEqual(files["Picture/cg.png"], b"\x89PNG")
        orig = APP.dxa_read(os.path.join(g, APP.BACKUP_DIR, "Data.wolf"))
        self.assertIn(b"Where am I", orig["MapData/Map001.mps"])  # الأصل لم يُمس، وإعادة البناء تبدأ منه
        self.assertEqual(APP.wolf_repack(g, log=lambda m: None), 1)
        # المجلد المفكوك يُنقل من طريق اللعبة (تفضّله على الأرشيف فتسقط) ويعود قبل إعادة التعريب
        self.assertTrue(APP.wolf_park(g, log=lambda m: None))
        self.assertFalse(os.path.exists(os.path.join(g, "Data")))
        self.assertEqual(APP.detect_game(g)["engine"], "wolf")
        self.assertTrue(APP.wolf_unpark(g))
        self.assertEqual(open(mp, "rb").read(), files["MapData/Map001.mps"])

    def test_data_folder_root_and_recovery(self):
        """ستيم دك: Sister Travel في المكتبة بمسار …/Data، والأرشيفات داخله. تعريب 5.125 عامل Data كأنه اللعبة."""
        g = os.path.join(HOME, "SisterTravelDeck")
        data = os.path.join(g, "Data")
        os.makedirs(os.path.join(data, APP.BACKUP_DIR), exist_ok=True)
        open(os.path.join(g, "Game.exe"), "wb").close()
        arc = self._dxa({"Game.dat": self._gamedat(), "CommonEvent.dat": b""})
        with open(os.path.join(data, APP.BACKUP_DIR, "BasicData.wolf"), "wb") as f:  # نقله التعريب الخاطئ
            f.write(arc)
        with open(os.path.join(data, "MapData.wolf"), "wb") as f:
            f.write(self._dxa({"Map001.mps": self._map(b"Hello there, friend.")}))
        os.makedirs(os.path.join(data, "Data", "BasicData"), exist_ok=True)
        open(os.path.join(data, "ArabizerSans.ttf"), "wb").close()
        info = APP.detect_game(data)
        self.assertEqual(info["root"], g)
        self.assertEqual(info["engine"], "wolf")
        self.assertTrue(os.path.isfile(os.path.join(data, "BasicData.wolf")))  # أُعيد لمكانه
        self.assertFalse(os.path.exists(os.path.join(data, "Data")))
        self.assertFalse(os.path.exists(os.path.join(data, "ArabizerSans.ttf")))
        self.assertIn(os.path.join(data, "MapData", "Map001.mps"), info["files"])

    def test_other_archive(self):
        g2 = os.path.join(HOME, "OtherWolf")
        os.makedirs(g2, exist_ok=True)
        with open(os.path.join(g2, "BasicData.wolf"), "wb") as f:
            f.write(b"\x11\x22\x33\x44" + b"\x00" * 60)
        self.assertFalse(APP.wolf_archive_ok(os.path.join(g2, "BasicData.wolf")))
        self.assertIn("ترجمة الشاشة", APP.wolf_files(g2)[1])


class Wolf3Archives(unittest.TestCase):
    """أرشيفات WOLF 3.14 (DXLib 8): تقرير Living With Sister من ستيم، 2026-12-28. ملفاتها الحقيقية: 5990 نصاً."""
    NONE = 0xFFFFFFFFFFFFFFFF

    @staticmethod
    def _huff(data):
        """ضاغط Huffman بصيغة DXLib (أوزان بفرق 16 بت)."""
        w = [data.count(bytes([i])) for i in range(256)]
        out = "".join(format(x, "06b") + format(n, "0%db" % (x + 1)) for x, n in ((31, len(data)), (31, 0)))
        for i, x in enumerate(w):
            d = x - (w[i - 1] if i else 0)
            out += "111" + ("1" if d < 0 else "0") + format(abs(d), "016b")
        head = int(out.ljust((len(out) + 7) // 8 * 8, "0"), 2).to_bytes((len(out) + 7) // 8, "big")
        nodes, code = [(x, i, [i]) for i, x in enumerate(w)], [""] * 256
        while len(nodes) > 1:
            nodes.sort(key=lambda t: t[:2])
            a, b = nodes[:2]
            for bit, side in (("0", a), ("1", b)):
                for i in side[2]:
                    code[i] = bit + code[i]
            nodes = nodes[2:] + [(a[0] + b[0], 256 + 256 - len(nodes), a[2] + b[2])]
        bits = "".join(code[c] for c in data)
        return head + bytes(int(bits[i:i + 8][::-1], 2) for i in range(0, len(bits), 8))

    def _archive(self, files, ver=0x13A, sub="Sub"):
        import struct
        word, kb = APP._WOLF3_WORDS.get(ver, b"unknown word"), 12
        names, nat, body, heads = bytearray(), {}, bytearray(), {}

        def name(n):
            if n not in nat:
                nat[n] = len(names)
                r = n.encode("cp932")
                ln = (len(r) + 4) // 4
                names.extend(struct.pack("<HH", ln, 0) + r.upper().ljust(ln * 4, b"\0") + r.ljust(ln * 4, b"\0"))
            return nat[n]
        name("")
        name(sub)
        for path, data in files.items():
            d, _, n = path.rpartition("/")
            key = APP._dxa8_key(word + n.encode("cp932").upper() + (d.encode("cp932").upper() if d else b""))
            mid = b""
            src = data
            if len(data) > kb * 2048:
                src, mid = data[:kb * 1024] + data[-kb * 1024:], data[kb * 1024:-kb * 1024]
            h = self._huff(src)
            heads.setdefault(d, []).append(struct.pack("<QQ24xQQQQ", name(n), 0x20, len(body), len(data), self.NONE, len(h)))
            body += APP._dxa8_xor(h, key, len(data)) + APP._dxa8_xor(mid, key, len(data) + len(h))
        top = heads.get("", [])
        nroot = len(top) + 1
        ft = struct.pack("<QQ24xQQQQ", 0, 0x10, 0, 0, self.NONE, self.NONE) + b"".join(top) + \
            struct.pack("<QQ24xQQQQ", nat[sub], 0x10, 32, 0, self.NONE, self.NONE) + b"".join(heads.get(sub, []))
        dt = struct.pack("<QQQQ", 0, self.NONE, nroot, 72) + \
            struct.pack("<QQQQ", 72 * nroot, 0, len(heads.get(sub, [])), 72 * (nroot + 1))
        hb = bytes(names) + ft + dt
        head = struct.pack("<HHIQQQQIIB15x", 0x5844, 8, len(hb), 64, 64 + len(body), len(names), len(names) + len(ft), 932,
                           ver << 16 | 2, kb)
        return head + bytes(body) + APP._dxa8_xor(hb, APP._dxa8_key(word), 0)

    def test_read(self):
        big = bytes((i * i >> 3) & 0xFF for i in range(60000))
        files = {"Game.dat": b"WOLF" * 40, "ゲーム.txt": "نص".encode("utf-8") * 9, "Sub/Map.mps": big}
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "BasicData.wolf")
            with open(p, "wb") as f:
                f.write(self._archive(files))
            self.assertTrue(APP.wolf_archive_ok(p))
            self.assertEqual(APP.dxa_read(p), files)
            self.assertEqual(sorted(APP.dxa_read(p, names_only=True)), sorted(files))
            whole = os.path.join(d, "Data.wolf")  # أرشيف واحد لكل شيء: لا نكتب صيغته، فلا نعد بتعريبه
            os.replace(p, whole)
            self.assertTrue(APP.wolf3_whole(whole))
            self.assertIsNone(APP.wolf_files(d)[0])
            with open(p, "wb") as f:  # كلمة خاصة بالمطوّر
                f.write(self._archive(files, ver=1000))
            self.assertFalse(APP.wolf_archive_ok(p))


class SteamKicked(unittest.TestCase):
    def test_reconnects_only_when_replaced(self):
        """جهاز المستخدم: فتح تطبيق ستيم فصل النسخة المخفية، وبقيت «بلا اتصال»."""
        gone = "[t] [Logged Off, 4, 0] [U:1:1] ConnectionDisconnected('x') : '%s' (1.1.1.1:1, WebSocket)\n"
        for why, state, game, want in (("Session Replaced", "offline", False, True), ("Session Replaced", "ready", False, False),
                                       ("Session Replaced", "offline", True, False), ("Timeout", "offline", False, False)):
            shut = []
            with mock.patch.object(APP, "steamwin_session", lambda: (state, "")), \
                    mock.patch.object(APP, "_steamwin_log_read", lambda *a, **k: gone % why), \
                    mock.patch.object(APP, "steamwin_game_open", lambda: game), \
                    mock.patch.object(APP, "steamwin_shutdown", lambda: shut.append(1)):
                self.assertEqual(APP.steamwin_reconnect(), want, why)
            self.assertEqual(bool(shut), want)


class SteamOffline(unittest.TestCase):
    """اللعب بلا اتصال: الوضع الرسمي في ستيم (WantsOfflineMode في loginusers.vdf، من ملف جهاز المستخدم)."""
    USERS = ('"users"\n{\n\t"7656"\n\t{\n\t\t"AccountName"\t\t"a b"\n\t\t"RememberPassword"\t\t"1"\n'
             '\t\t"WantsOfflineMode"\t\t"0"\n\t\t"SkipOfflineModeWarning"\t\t"0"\n\t\t"AutoLogin"\t\t"1"\n\t}\n}\n')

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        os.makedirs(os.path.join(self.dir, "config"))
        self.f = os.path.join(self.dir, "config", "loginusers.vdf")
        open(self.f, "w").write(self.USERS)
        self.run, self.shut, self.game, self.down = [False], [], [False], [False]
        for n, v in (("steamwin_dir", lambda: self.dir), ("steamwin_running", lambda: self.run[0]),
                     ("steamwin_game_open", lambda: self.game[0]), ("steam_net_down", lambda: self.down[0]),
                     ("steamwin_shutdown", lambda: (self.shut.append("all"), self.run.__setitem__(0, False))),
                     ("steamwin_stop_client", lambda: (self.shut.append("client"), self.run.__setitem__(0, False)))):
            m = mock.patch.object(APP, n, v)
            m.start()
            self.addCleanup(m.stop)

    def test_file_written_only_while_closed_and_keeps_the_rest(self):
        with APP.steam_mode(True):
            self.run[0] = True
            APP.steamwin_mode_settle()  # يعمل الآن: يكتبه ستيم نفسه عند إغلاقه، فلا نلمسه
            self.assertFalse(APP.steamwin_offline_now())
            self.run[0] = False
            APP.steamwin_mode_settle()
        self.assertTrue(APP.steamwin_offline_now())
        self.assertEqual(APP.steamwin_logged_in(), "7656")
        self.assertIn('"SkipOfflineModeWarning"\t\t"1"', open(self.f).read())
        APP.steamwin_mode_settle()  # أي تشغيل بعده (تنزيل، حالة الظهور) يعود متصلاً
        self.assertEqual(open(self.f).read(), self.USERS)

    def test_missing_file_is_harmless(self):
        os.remove(self.f)
        with APP.steam_mode(True):
            APP.steamwin_mode_settle()
        self.assertFalse(os.path.exists(self.f))
        self.assertFalse(APP.steamwin_offline_now())

    def test_switch_closes_a_steam_in_the_other_mode(self):
        self.run[0] = True
        self.assertTrue(APP.steamwin_switch(True))
        self.assertEqual(len(self.shut), 1)
        self.run[0] = True
        self.assertFalse(APP.steamwin_switch(False))  # متصل أصلاً
        self.game[0] = True
        self.assertFalse(APP.steamwin_switch(True))  # لعبة تعمل عبره: لا يُغلق
        self.assertEqual(len(self.shut), 1)

    def test_launch_switches_fast_and_says_so(self):
        """جهاز المستخدم (5.164.0): التبديل انتظر كل بيئة Wine دقيقتين، والزر «جاري التشغيل» بلا سبب."""
        for want, first in ((True, "Steam يبدأ بلا اتصال"), (False, "Steam يعود متصلاً")):
            open(self.f, "w").write(self.USERS.replace('WantsOfflineMode"\t\t"0"',
                                                       'WantsOfflineMode"\t\t"%d"' % (not want)))
            self.run[0], steps, self.shut[:] = True, [], []
            with mock.patch.object(APP, "lib_get", lambda p: {"steam_offline": want}), \
                    mock.patch.object(APP, "_steamwin_launch", lambda *a: "P"):
                self.assertEqual(APP.steamwin_launch("/g", "1", step=steps.append), "P")
            self.assertEqual((self.shut, steps), (["client"], [first]))
            self.shut[:] = []
            with mock.patch.object(APP, "lib_get", lambda p: {"steam_offline": want}), \
                    mock.patch.object(APP, "_steamwin_launch", lambda *a: "P"):
                APP.steamwin_launch("/g", "1", step=steps.append)  # مغلق الآن: لا شيء يُبدَّل
            self.assertEqual((self.shut, steps), ([], [first]))

    def test_when_to_play_offline(self):
        with mock.patch.object(APP, "steamwin_session", lambda: ("stopped", "")):
            self.assertEqual(APP.steam_offline_reason({}), "")
            self.assertEqual(APP.steam_offline_reason({"steam_offline": True}), "choice")
            self.down[0] = True
            self.assertEqual(APP.steam_offline_reason({}), "no-internet")
        with mock.patch.object(APP, "steamwin_session", lambda: ("ready", "")):
            self.assertEqual(APP.steam_offline_reason({}), "")  # داخل بحسابه الآن: لا نشك في الإنترنت

    def test_download_leaves_offline_mode(self):
        open(self.f, "w").write(self.USERS.replace('WantsOfflineMode"\t\t"0"', 'WantsOfflineMode"\t\t"1"'))
        self.run[0] = True
        with mock.patch.object(APP, "steam_session_state", lambda *a: "offline"):
            self.assertEqual(APP.steamwin_session()[0], "offline_mode")
            self.assertTrue(APP.steamwin_reconnect())
        self.assertEqual(self.shut, ["all"])  # بعده تُعدَّل مكتبة ستيم: ينتظر كل بيئته


class SteamSettings(unittest.TestCase):
    """خيارات ستيم من برنامجنا. الملفات بشكلها على جهاز المستخدم ‎(2026-12-29)‎."""
    CONF = ('"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
            '\t\t\t\t"AutoUpdateWindowEnabled"\t\t"0"\n\t\t\t\t"CellIDServerOverride"\t\t"126"\n'
            '\t\t\t\t"x"\t\t"{\\"a\\":\\"c:\\\\d\\"}"\n\t\t\t}\n\t\t}\n\t}\n}\n')
    SHARED = ('"UserRoamingConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
              '\t\t\t\t"SurveyDate"\t\t"2017-09-23"\n\t\t\t}\n\t\t}\n\t}\n}\n')

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.user = os.path.join(self.dir, "userdata", "177858011")
        self.run, self.game, self.did = [False], [False], []
        self.cfg = {}
        for n, v in (("steamwin_dir", lambda: self.dir), ("steamwin_prefix", lambda: self.dir),
                     ("steamwin_logged_in", lambda: "76561198138123739"), ("steamwin_installed", lambda: True),
                     ("steamwin_running", lambda: self.run[0]), ("steamwin_game_open", lambda: self.game[0]),
                     ("load_cfg", lambda: dict(self.cfg)), ("save_cfg", lambda c: (self.cfg.clear(), self.cfg.update(c))),
                     ("steamwin_stop_client", lambda: (self.did.append("stop"), self.run.__setitem__(0, False))),
                     ("steamwin_start", lambda a=(), log=None: (self.did.append(("start",) + tuple(a)), APP.steam_settings_settle()))):
            m = mock.patch.object(APP, n, v)
            m.start()
            self.addCleanup(m.stop)
        self.conf = self.put("config/config.vdf", self.CONF)
        self.shared = self.put("userdata/177858011/7/remote/sharedconfig.vdf", self.SHARED)

    def put(self, rel, text):
        p = os.path.join(self.dir, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return p

    def test_one_value_changes_and_nothing_else(self):
        path = ("InstallConfigStore", "software", "VALVE", "Steam", "CellIDServerOverride")
        self.assertEqual(APP.vdf_get(self.CONF, path), "126")
        self.assertEqual(APP.vdf_put(self.CONF, path, "127"), self.CONF.replace('"126"', '"127"'))
        new = APP.vdf_put(self.CONF, path[:-1] + ("New", "Deep"), "1")
        self.assertEqual(APP.vdf_get(new, path[:-1] + ("New", "Deep")), "1")
        self.assertEqual(APP.vdf_get(new, path), "126")
        self.assertRaises(ValueError, APP.vdf_put, "", path, "1")
        self.assertRaises(ValueError, APP.vdf_put, "garbage", path, "1")

    def test_closed_now_running_restarts_and_game_waits(self):
        self.assertEqual(APP.steam_region(), "126")
        self.assertTrue(APP.steam_setting_set("region", "127"))  # مغلق: يُكتب فوراً ولا يُشغَّل ستيم
        self.assertEqual((_read(self.conf), self.did), (self.CONF.replace('"126"', '"127"'), []))
        self.run[0] = True
        self.assertTrue(APP.steam_setting_set("region", "4"))
        self.assertEqual((self.did, APP.steam_region()), (["stop", ("start", "-silent")], "4"))
        self.run[0], self.game[0] = True, True  # لعبة تعمل عبره: لا يُغلق، ويُطبَّق في بدئه القادم
        self.assertFalse(APP.steam_setting_set("region", "5"))
        self.assertEqual(len(self.did), 2)
        self.assertIn('"4"', _read(self.conf))
        self.assertEqual(APP.steam_region(), "5")  # الواجهة تعرض ما اختاره
        APP.steam_settings_settle()  # ما زال يعمل
        self.assertIn('"4"', _read(self.conf))
        self.run[0] = False
        APP.steam_settings_settle()
        self.assertIn('"5"', _read(self.conf))
        self.assertFalse(self.cfg.get("steam_pending"))

    def test_cloud_is_on_until_turned_off(self):
        self.assertTrue(APP.steam_cloud_on())
        APP.steam_setting_set("cloud", "0")
        self.assertFalse(APP.steam_cloud_on())
        self.assertIn('"SurveyDate"\t\t"2017-09-23"', _read(self.shared))
        APP.steam_setting_set("cloud", "1")
        self.assertTrue(APP.steam_cloud_on())

    def test_regions_from_steam_itself(self):
        self.put("public/steamui_english.txt", '\ufeff\r\n"lang"\r\n{\r\n"DownloadRegion_sa_riyadh"\t"Saudi Arabia - Riyadh"\r\n'
                 '"DownloadRegion_us_dc"   "US - Washington, DC"\r\n"DownloadRegion_zz_new""Newland - City"\r\n}')
        seen = os.path.join(APP.CACHE_DIR, "steam_regions.json")
        self.addCleanup(lambda: os.path.exists(seen) and os.remove(seen))
        info = {"config": {"client_cell_list": {"44": {"loc_name": "us_dc"}, "300": {"loc_name": "zz_new"},
                                                "126": {"loc_name": "sa_riyadh"}, "9": {}}}}
        with mock.patch.object(APP, "steam_appinfo", lambda a: info if str(a) == "7" else {}):
            got = APP.steam_regions()
            self.assertEqual(got, [("126", "السعودية - الرياض"), ("300", "Newland - City"), ("44", "أمريكا - Washington, DC")])
        with mock.patch.object(APP, "steam_appinfo", lambda a: {}):
            self.assertEqual(APP.steam_regions(), got)  # بعد «إصلاح ستيم»: القائمة عنده فارغة حتى ينزّلها
            os.remove(seen)
            self.assertEqual(APP.steam_regions(), [])

    def test_hidden_games_follow_steam(self):
        self.assertEqual(APP.steam_hidden_ids(), set())
        row = lambda added, gone=(): json.dumps([["user-collections.hidden", {"key": "user-collections.hidden", "value": json.dumps(  # noqa: E731
            {"id": "hidden", "added": added, "removed": list(gone)})}], ["x", {"key": "x", "is_deleted": True}]])
        p = "userdata/177858011/config/cloudstorage/cloud-storage-namespace-1.json"
        self.put(p, row([10, 20, 30], [30]))
        self.assertEqual(APP.steam_hidden_ids(), {"10", "20"})
        games = [{"key": "steam:" + a, "store": "steam", "id": a, "title": a} for a in ("10", "20", "40")]
        with mock.patch.object(APP, "store_account", lambda k: {"sid": "1"} if k == "steam" else None), \
                mock.patch.object(APP, "store_owned_cached", lambda k: games), \
                mock.patch.object(APP, "store_installed_map", lambda: {"steam:20": self.dir}), \
                mock.patch.object(APP, "lib_load", lambda: []):
            self.assertEqual([g["id"] for g in APP.store_all()], ["20", "40"])  # المثبتة لا تختفي أبداً
            self.cfg["steam_hide"] = False
            self.assertEqual([g["id"] for g in APP.store_all()], ["10", "20", "40"])

    def test_repair_drops_caches_and_keeps_account_saves_and_games(self):
        gone = [self.put(r, "x" * 10) for r in ("appcache/packageinfo.vdf", "appcache/appinfo/a.vdf",
                                                "drive_c/users/me/AppData/Local/Steam/htmlcache/Cache/f")]
        kept = [self.put(r, "k") for r in ("appcache/stats/UserGameStats_1_2.bin", "appcache/librarycache/1/a.jpg", "config/loginusers.vdf", "steamapps/appmanifest_1.acf",
                                           "drive_c/users/me/AppData/Local/Steam/local.vdf", "userdata/177858011/10/remote/save")]
        self.assertEqual(APP.steam_cache_size(), 30)
        self.run[0], self.game[0] = True, True
        self.assertRaises(RuntimeError, APP.steam_repair)
        self.assertTrue(all(os.path.exists(x) for x in gone))
        self.game[0] = False
        self.assertEqual(APP.steam_repair(), 30)
        self.assertEqual(self.did, ["stop", ("start", "-silent")])
        self.assertFalse(any(os.path.exists(x) for x in gone))
        self.assertTrue(all(os.path.exists(x) for x in kept))

    def test_product_key(self):
        """الردود من صفحة تفعيل المفاتيح في متجر ستيم ‎(purchase_result_details)‎."""
        self.assertEqual(APP.steam_key_clean(" aaaaa-bbbbb ccccc\n"), "AAAAA-BBBBB-CCCCC")
        self.assertEqual(APP.steam_key_clean("https://store.steampowered.com/account/registerkey?key=AAAAA-BBBBB-CCCCC"),
                         "AAAAA-BBBBB-CCCCC")
        for bad in ("", "AAAA-BBBBB-CCCCC", "hello"):
            self.assertRaises(APP.StoreError, APP.steam_key_clean, bad)
        sent = []
        ans = [{"success": 1, "purchase_result_details": 0,
                "purchase_receipt_info": {"line_items": [{"line_item_description": "Portal"}, {"line_item_description": "Portal 2"}]}}]

        def post(url, form, cookie=""):
            sent.append((url, form, cookie))
            return ans[0], []
        with mock.patch.object(APP, "_steam_login_post", post), mock.patch.object(APP, "steam_agent_access_token", lambda: "TOK"), \
                mock.patch.object(APP, "_steam_agent_acc", lambda: {"sid": "7656"}):
            self.assertEqual(APP.steam_key_activate("AAAAA-BBBBB-CCCCC"), ["Portal", "Portal 2"])
            url, form, cookie = sent[0]
            self.assertTrue(url.startswith("https://store.steampowered.com/"))
            self.assertEqual(form["product_key"], "AAAAA-BBBBB-CCCCC")
            self.assertIn("sessionid=" + form["sessionid"], cookie)
            self.assertIn("steamLoginSecure=7656%7C%7CTOK", cookie)
            for code, word in ((9, "يملك"), (13, "منطقتك"), (14, "غير صحيح"), (15, "حساب آخر"), (24, "الأساسية"), (53, "محاولات"),
                               (99, "99")):
                ans[0] = {"success": 2, "purchase_result_details": code}
                with self.assertRaises(APP.StoreError) as e:
                    APP.steam_key_activate("AAAAA-BBBBB-CCCCC")
                self.assertIn(word, str(e.exception))
                self.assertNotIn("AAAAA", str(e.exception))


class SteamCloudChoice(unittest.TestCase):
    """تعارض الحفظ السحابي: نصوص ستيم وسجله كما ظهرا على جهاز المستخدم مع Digimon Survive ‎(2026-12-28)‎."""
    F = "©BANDAI NAMCO Entertainment Inc_/DIGIMON SURVIVE/Savedata/177858011/ListSave000%d.dat"

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.run = [False]
        steam = os.path.join(self.dir, "drive_c", "Steam")
        for n, v in (("steamwin_prefix", lambda: self.dir), ("steamwin_dir", lambda: steam),
                     ("steamwin_logged_in", lambda: "76561198138123739"), ("steamwin_running", lambda: self.run[0]),
                     ("CACHE_DIR", os.path.join(self.dir, "cache"))):
            m = mock.patch.object(APP, n, v)
            m.start()
            self.addCleanup(m.stop)
        os.makedirs(os.path.join(self.dir, "drive_c", "users", "Public"))
        self.low = os.path.join(self.dir, "drive_c", "users", "me", "AppData", "LocalLow")
        self.vdf = os.path.join(steam, "userdata", "177858011", "871980", "remotecache.vdf")
        os.makedirs(os.path.dirname(self.vdf))
        ent = lambda st, loc, rem: {"root": "12", "size": "3", "localtime": loc, "time": loc, "remotetime": rem,  # noqa: E731
                                    "sha": "77", "syncstate": st, "persiststate": "0"}
        self.data = {"871980": {"ChangeNumber": "0", "OSType": "0", self.F % 2: ent("4", "1798488475", "1798488197"),
                                self.F % 3: ent("1", "1746094333", "1746094332")}}
        open(self.vdf, "w", encoding="utf-8").write(APP.vdf_dump(self.data))
        for i in (2, 3):
            p = os.path.join(self.low, *(self.F % i).split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write("s%d" % i)

    def now(self):
        return APP.vdf_load(open(self.vdf, encoding="utf-8").read())["871980"]

    def test_conflict_files_and_times(self):
        self.assertEqual(APP.steam_cloud_conflicts("871980"), [(self.F % 2, 1798488475, 1798488197)])
        self.assertEqual(APP.steam_cloud_conflicts("55"), [])

    def test_choice_backs_up_and_touches_only_the_conflict(self):
        # ستيم يقرر من الوقتين لا من syncstate: وقت الجهاز ≠ وقت الملف ← «تعديل جديد»، ووقت السحابة ≠ وقتها هناك ← «نسخة
        # أحدث هناك». أحدهما وحده يحسم، وكلاهما معاً تعارض من جديد
        for keep, want in (("here", {"syncstate": "1", "localtime": "1", "time": "1", "remotetime": "1798488197", "sha": "77"}),
                           ("cloud", {"syncstate": "1", "localtime": "1798488475", "time": "1798488475", "remotetime": "1",
                                      "sha": "77"})):
            open(self.vdf, "w", encoding="utf-8").write(APP.vdf_dump(self.data))
            out = APP.steam_cloud_resolve("871980", "/g", keep)
            got = self.now()
            self.assertEqual({k: got[self.F % 2][k] for k in want}, want)
            self.assertEqual(got[self.F % 3], self.data["871980"][self.F % 3])
            for i in (2, 3):  # النسخة كاملة، والحفظ نفسه لم يُلمس
                self.assertEqual(open(os.path.join(out, "12", *(self.F % i).split("/"))).read(), "s%d" % i)
                self.assertEqual(open(os.path.join(self.low, *(self.F % i).split("/"))).read(), "s%d" % i)

    def test_refuses_what_it_cannot_protect(self):
        before = open(self.vdf, encoding="utf-8").read()
        self.run[0] = True
        self.assertRaises(RuntimeError, APP.steam_cloud_resolve, "871980", "/g", "cloud")
        self.run[0] = False
        self.assertEqual(open(self.vdf, encoding="utf-8").read(), before)
        self.data["871980"][self.F % 2]["root"] = "99"  # مجلد لا نعرفه
        open(self.vdf, "w", encoding="utf-8").write(APP.vdf_dump(self.data))
        self.assertRaises(RuntimeError, APP.steam_cloud_resolve, "871980", "/g", "cloud")
        self.assertEqual(self.now()[self.F % 2]["syncstate"], "4")

    def test_launch_stops_at_the_question(self):
        act = "[2026-12-28 23:08:33] GameAction [AppID 871980, ActionID 1] : LaunchApp "
        heard = 'ExecCommandLine: ""steam.exe" -silent -applaunch 871980"\n' + act + 'changed task to SynchronizingCloud with ""\n'
        ask = act + 'waiting for user response to SynchronizingCloud "%s"\n'
        pr = APP.steam_launch_progress
        self.assertEqual(pr(heard, "871980"), ("task", "SynchronizingCloud"))
        self.assertEqual(pr(heard + ask % "cloudconflict", "871980"), ("cloud", "cloudconflict"))
        self.assertEqual(pr(heard + ask % "cloudconflict" + act + 'changed task to CreatingProcess with ""\n', "871980"),
                         ("task", "CreatingProcess"))  # أُجيب في نافذة ستيم
        for detail, exc, words in (("cloudconflict", APP.SteamCloudConflict, ""), ("syncfailed", RuntimeError, "بلا اتصال"),
                                   ("pendingcloudsessions", RuntimeError, "جهاز آخر")):
            stopped = []
            with mock.patch.object(APP, "steamwin_registered", lambda a: True), \
                    mock.patch.object(APP, "steamwin_start", lambda *a: "P"), \
                    mock.patch.object(APP, "steam_offline_reason", lambda e: ""), \
                    mock.patch.object(APP, "steamwin_reconnect", lambda: False), \
                    mock.patch.object(APP, "steamwin_stop_client", lambda: stopped.append(1)), \
                    mock.patch.object(APP, "_steamwin_log_read", lambda *a, **k: heard + ask % detail):
                with self.assertRaises(exc) as c:
                    APP.steamwin_launch("/g", "871980")
            self.assertIn(words, str(c.exception))
            self.assertEqual((stopped, detail == "cloudconflict"), ([1], isinstance(c.exception, APP.SteamCloudConflict)))


class GameVersionsUpdate(unittest.TestCase):
    """تحديث لعبة: النسخة الجديدة بجانب القديمة، وكلاهما إصدار لبطاقة واحدة، مع نقل الحفظ والإعدادات."""

    def test_adopt_select_and_saves(self):
        old = os.path.join(HOME, "VerGame v0.65")
        new = os.path.join(HOME, "VerGame v0.66")
        os.makedirs(os.path.join(old, "www", "save"), exist_ok=True)
        os.makedirs(os.path.join(new, "www", "save"), exist_ok=True)
        open(os.path.join(old, "www", "save", "file1.rpgsave"), "w").write("old1")
        open(os.path.join(old, "www", "save", "global.rpgsave"), "w").write("old-global")
        open(os.path.join(new, "www", "save", "global.rpgsave"), "w").write("new-global")  # لا يُكتب فوقه
        url = "https://f95zone.to/threads/vergame-v0-66-dev.123456/"
        items = APP.lib_load()
        items.insert(0, {"path": old, "name": "VerGame [v0.65]", "page_url": url, "new_ver": "0.66", "cover": "/c.png",
                         "runner": "proton", "proton": "GE-Proton9-20", "playtime": 300, "total": 10, "done": 10})
        items.insert(0, {"path": new, "name": "VerGame", "total": 0, "done": 0})
        APP.lib_save(items)
        self.assertEqual(APP.upd_f95_thread(url), "123456")
        self.assertEqual(APP.game_update_source(APP.lib_get(old)), "f95")
        self.assertEqual(APP.game_update_key(APP.lib_get(old), "0.66"), "f95:123456@0.66")
        self.assertEqual(APP.game_versions_base_name(APP.lib_get(old)), "VerGame")
        n, got = APP.game_version_adopt(old, new, "0.66")
        self.assertEqual((n, got), (1, new))
        self.assertEqual(open(os.path.join(new, "www", "save", "file1.rpgsave")).read(), "old1")
        self.assertEqual(open(os.path.join(new, "www", "save", "global.rpgsave")).read(), "new-global")
        eo, en = APP.lib_get(old), APP.lib_get(new)
        self.assertEqual(eo["group"], en["group"])
        self.assertEqual((eo["group_kind"], eo["ver_label"], en["ver_label"]), ("versions", "0.65", "0.66"))
        self.assertTrue(en["ver_current"] and not eo["ver_current"])
        self.assertEqual((en["cover"], en["page_url"], en["runner"], en["proton"], en["playtime"]),
                         ("/c.png", url, "proton", "GE-Proton9-20", 300))
        self.assertIsNone(eo.get("new_ver"))
        mem = APP.lib_group_members(en)
        self.assertEqual([APP.lib_part_label(x) for x in mem], ["v0.66", "v0.65"])  # الأحدث أولاً
        card = [x for x in APP.lib_collapse_groups(APP.lib_load()) if x.get("group") == en["group"]]
        self.assertEqual([c["path"] for c in card], [new])
        self.assertEqual([x["path"] for x in APP.game_versions_old(en)], [old])
        APP.game_version_select(old)  # تشغيل الإصدار القديم: يصير هو البطاقة
        card = [x for x in APP.lib_collapse_groups(APP.lib_load()) if x.get("group") == en["group"]]
        self.assertEqual([c["path"] for c in card], [old])
        self.assertEqual([x["path"] for x in APP.game_versions_old(APP.lib_get(old))], [new])
        # تحديث ثانٍ لنفس اللعبة: ينضم لنفس المجموعة
        # تحديث ثانٍ لنفس اللعبة: مجلد التنزيل ليس في المكتبة بعد (يُضاف بمجلد محتواه) وينضم لنفس المجموعة
        newer_dl = os.path.join(HOME, "VerGame v0.67 dl")
        newer = H.copy_fixture("rpgmv_mini", newer_dl)
        _n, got = APP.game_version_adopt(new, newer_dl, "0.67")
        self.assertEqual(os.path.abspath(got), os.path.abspath(newer))
        self.assertEqual([APP.lib_part_label(x) for x in APP.lib_group_members(APP.lib_get(newer))], ["v0.67", "v0.66", "v0.65"])
        for q in (old, new, newer):
            APP.lib_remove(q)


class _RangeServer:
    """خادم HTTP محلي لفحص محرك التنزيل: أجزاء (Range)، قطع الاتصال في المنتصف، رفض اتصالات إضافية، رابط منتهٍ."""

    def __init__(self, data, ranges=True):
        import http.server
        import socketserver
        self.data, self.ranges = data, ranges
        self.etag = '"v1"'
        self.drop_after = {}  # رقم الطلب ← يقطع بعد كم بايت
        self.max_conc = 0  # 0 = بلا حد؛ وإلا 503 لما زاد
        self.expire_after = None  # بعد كم طلب يرد 403
        self.html = False
        self.slow = 0.0  # ثوانٍ لكل 64 كيلوبايت (ليُلحَق إيقاف التنزيل في منتصفه)
        self.n = 0
        self.conc = 0
        self.ranges_seen = []
        self.lock = threading.Lock()
        srv = self

        class H_(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_GET(self):
                with srv.lock:
                    srv.n += 1
                    n = srv.n
                    srv.conc += 1
                    conc = srv.conc
                try:
                    if srv.expire_after is not None and n > srv.expire_after:
                        return self._plain(403)
                    if srv.max_conc and conc > srv.max_conc:
                        return self._plain(503)
                    if srv.html:
                        body = b"<html>wait</html>"
                        self.send_response(200)
                        self.send_header("Content-Type", "text/html")
                        self.send_header("Content-Length", str(len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                        return
                    d = srv.data
                    rg = self.headers.get("Range")
                    a, b = 0, len(d)
                    if rg and srv.ranges:
                        m = re.match(r"bytes=(\d+)-(\d*)", rg)
                        a = int(m.group(1))
                        b = int(m.group(2)) + 1 if m.group(2) else len(d)
                        srv.ranges_seen.append((a, b))
                        self.send_response(206)
                        self.send_header("Content-Range", "bytes %d-%d/%d" % (a, b - 1, len(d)))
                    else:
                        self.send_response(200)
                    self.send_header("Content-Length", str(b - a))
                    self.send_header("ETag", srv.etag)
                    self.send_header("Content-Type", "application/zip")
                    self.end_headers()
                    cut = srv.drop_after.get(n)
                    body = d[a:b]
                    if cut is not None:
                        self.wfile.write(body[:cut])
                        self.wfile.flush()
                        self.connection.shutdown(2)
                        return
                    for i in range(0, len(body), 65536):
                        self.wfile.write(body[i:i + 65536])
                        if srv.slow:
                            time.sleep(srv.slow)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    with srv.lock:
                        srv.conc -= 1

            def _plain(self, code):
                self.send_response(code)
                self.send_header("Content-Length", "0")
                self.end_headers()

        class T(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads = True
        self.httpd = T(("127.0.0.1", 0), H_)
        self.url = "http://127.0.0.1:%d/game.zip" % self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class RenpyItalicFont(unittest.TestCase):
    """تقرير Summertime Saga: الكلمات بين {i}…{/i} ظهرت مربعات، لأن اللعبة تربط الخط المائل بملف خط آخر بلا عربية.
    خريطة الخطوط تستبدل ربط اللعبة بخطنا (مائلاً أو عريضاً)، وتبقي ربطها لخطوط الأيقونات."""

    def test_game_mapping_replaced(self):
        import textwrap
        src = APP.RENPY_SCRIPT
        a, b = src.index("    class _ArFontMap(dict):"), src.index("    config.font_replacement_map = _ArFontMap")
        ns = {"_ar_text": str, "_AR_FONT": "arabizer_font.ttf", "_AR_FONT_B": "arabizer_font_b.ttf", "_ar_diag": lambda l: None}
        exec(textwrap.dedent(src[a:b]), ns)
        m = ns["_ArFontMap"]({("fonts/sh.ttf", False, True): ("fonts/sh-italic.ttf", False, False),
                              ("fonts/sh.ttf", True, False): ("fonts/sh-bold.ttf", False, False),
                              ("ui.ttf", False, False): ("fontawesome.ttf", False, False)})
        self.assertEqual(m[("fonts/sh.ttf", False, True)], ("arabizer_font.ttf", False, True))
        self.assertEqual(m[("fonts/sh.ttf", True, False)], ("arabizer_font_b.ttf", False, False))
        self.assertEqual(m.get(("fonts/sh.ttf", False, False)), ("arabizer_font.ttf", False, False))
        self.assertEqual(m[("ui.ttf", False, False)], ("fontawesome.ttf", False, False))
        self.assertNotIn(("MaterialIcons.ttf", False, False), m)


class DlEngine(unittest.TestCase):
    """محرك التنزيل على طريقة IDM: عدة اتصالات، استئناف بعد إيقاف أو انقطاع، تغيّر الملف، رفض الاتصالات الإضافية،
    خادم بلا أجزاء، رابط منتهٍ، صفحة ويب بدل الملف، وفحص الأرشيف."""

    @classmethod
    def setUpClass(cls):
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            z.writestr("game/data.bin", os.urandom(9 * 1024 * 1024))
        cls.data = buf.getvalue()
        cls.patches = [mock.patch.object(APP, "DL_BACKOFF", (0.05, 0.1)), mock.patch.object(APP, "DL_STALL", 5)]
        for p_ in cls.patches:
            p_.start()

    @classmethod
    def tearDownClass(cls):
        for p_ in cls.patches:
            p_.stop()

    def setUp(self):
        self.srv = _RangeServer(self.data)
        self.d = tempfile.mkdtemp(dir=HOME)
        self.dest = os.path.join(self.d, "game.zip")

    def tearDown(self):
        self.srv.close()

    def _read(self):
        with open(self.dest, "rb") as f:
            return f.read()

    def test_parallel_and_dynamic_split(self):
        APP.dl_engine_fetch(self.srv.url, self.dest)
        self.assertEqual(self._read(), self.data)
        self.assertGreaterEqual(len(self.srv.ranges_seen), 4, self.srv.ranges_seen)
        self.assertFalse(os.path.exists(self.dest + ".part.json"))
        self.assertFalse(APP.dl_archive_broken(self.dest))

    def test_stop_then_resume_keeps_parts(self):
        self.srv.slow = 0.01
        seen = []

        def prog(a, b):
            seen.append(a)
        with self.assertRaises(APP.DlStopped):
            APP.dl_engine_fetch(self.srv.url, self.dest, prog, stop=lambda: bool(seen) and seen[-1] > 3 << 20)
        self.assertTrue(os.path.isfile(self.dest + ".part.json"))
        done = APP.dl_part_done(self.dest + ".part")
        self.assertGreater(done, 0)
        self.assertLess(done, len(self.data))
        self.assertEqual(APP.dl_dir_done(self.d), done)
        n0 = len(self.srv.ranges_seen)
        self.srv.slow = 0
        APP.dl_engine_fetch(self.srv.url, self.dest)
        self.assertEqual(self._read(), self.data)
        later = self.srv.ranges_seen[n0 + 1:]  # بعد طلب الفحص الأول: لا جزء يبدأ من الصفر من جديد
        self.assertTrue(later and all(a > 0 for a, _b in later), later)

    def test_connection_drops_retry(self):
        for n in (2, 3, 4):
            self.srv.drop_after[n] = 100000
        notes = []
        APP.dl_engine_fetch(self.srv.url, self.dest, status=notes.append)
        self.assertEqual(self._read(), self.data)

    def test_file_changed_restarts(self):
        part = self.dest + ".part"
        self.srv.slow = 0.01
        seen = []
        with self.assertRaises(APP.DlStopped):
            APP.dl_engine_fetch(self.srv.url, self.dest, lambda a, b: seen.append(a),
                                stop=lambda: bool(seen) and seen[-1] > 2 << 20)
        self.assertTrue(os.path.isfile(part))
        self.srv.data = bytes(reversed(self.data))
        self.srv.slow = 0
        self.srv.etag = '"v2"'
        APP.dl_engine_fetch(self.srv.url, self.dest)
        self.assertEqual(self._read(), self.srv.data)

    def test_server_limits_connections(self):
        self.srv.max_conc = 1
        APP.dl_engine_fetch(self.srv.url, self.dest)
        self.assertEqual(self._read(), self.data)

    def test_no_ranges_single_stream(self):
        self.srv.ranges = False
        self.srv.drop_after[1] = 500000  # الخادم لا يقبل الأجزاء: الانقطاع يعيد من البداية تلقائياً
        APP.dl_engine_fetch(self.srv.url, self.dest)
        self.assertEqual(self._read(), self.data)

    def test_link_expired_and_html(self):
        self.srv.expire_after = 2
        self.srv.slow = 0.01
        with self.assertRaises(APP.DlLinkExpired):
            APP.dl_engine_fetch(self.srv.url, self.dest)
        self.srv.slow = 0
        self.assertTrue(os.path.isfile(self.dest + ".part.json"))
        self.srv.expire_after = None
        APP.dl_engine_fetch(self.srv.url + "?fresh=1", self.dest)  # رابط جديد للملف نفسه: يكمل الأجزاء
        self.assertEqual(self._read(), self.data)
        self.srv.html = True
        with self.assertRaises(APP.DlHtmlInstead):
            APP.dl_engine_fetch(self.srv.url, os.path.join(self.d, "other.zip"), reject_html=True)

    def test_broken_archive(self):
        bad = os.path.join(self.d, "bad.zip")
        b = bytearray(self.data)
        b[len(b) // 2:len(b) // 2 + 4096] = b"\0" * 4096
        open(bad, "wb").write(bytes(b))
        self.assertTrue(APP.dl_archive_broken(bad))
        open(os.path.join(self.d, "x.7z"), "wb").write(b"notseven")
        self.assertTrue(APP.dl_archive_broken(os.path.join(self.d, "x.7z")))

    def test_dl_run_direct_and_patch(self):
        """تنزيل F95 أخذه المحرك من المتصفح (direct): يكتمل ويعيد IMPORT؛ والباتش يعيد PATCH؛ والرابط المنتهي ← تجديد."""
        key = "f95:424242"
        APP.dl_enqueue({"store": "f95", "id": "424242", "key": key, "title": "Engine Game", "url": "https://f95zone.to/threads/x.424242/"})
        APP.dl_update(key, direct={"name": "game.zip", "url": self.srv.url, "headers": {"Cookie": "a=b"}},
                      files=[{"name": "game.zip", "size": 0}])
        path, msg = APP.dl_run(key, lambda: False)
        self.assertEqual(msg, "IMPORT")
        self.assertEqual(open(path, "rb").read(), self.data)
        pk = "f95patch:424242:abc"
        APP.dl_enqueue({"store": "f95", "id": "424242", "key": pk, "title": "Engine Game — p", "url": "u"})
        APP.dl_update(pk, direct={"name": "p.zip", "url": self.srv.url}, patch_for="?")
        self.assertEqual(APP.dl_run(pk, lambda: False)[1], "PATCH")
        self.srv.expire_after = self.srv.n
        rk = "f95:434343"
        APP.dl_enqueue({"store": "f95", "id": "434343", "key": rk, "title": "Engine Game 2", "url": "u"})
        APP.dl_update(rk, direct={"name": "g.zip", "url": self.srv.url})
        self.assertEqual(APP.dl_run(rk, lambda: False)[1], "RELINK")
        j = APP.dl_load()[rk]
        self.assertEqual((j["status"], j.get("relink")), ("browser", True))
        for k in (key, pk, rk):
            APP.dl_cancel(k)

    def test_patch_name_detection(self):
        rx = APP.WEB_PATCH_NAME
        for n in ("ipatch 0.20.16.rpa", "Incest_Patch.zip", "game-uncensor.zip", "Hotfix v2.zip", "mod.zip", "x.rpyc"):
            self.assertTrue(rx.search(n), n)
        for n in ("Summertime_Saga-0.20.16-mac.zip", "MyGame-1.0-pc.zip", "Modern Life.zip"):
            self.assertFalse(rx.search(n), n)


class GogPlay(unittest.TestCase):
    """وقت اللعب والإنجازات من GOG بخادم وهمي: ما لا يعطيه لا يظهر، والعطل لا يمسح ما عُرف، ولا تختلط الحسابات."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.acc, self.client, self.calls, self.bad = {"id": "U1"}, "C9", [], {}
        self.minutes = 754
        self.items = [
            {"achievement_key": "A", "visible": True, "name": "Early", "description": "d1", "date_unlocked": None,
             "image_url_unlocked": "https://images.gog.com/a_on.jpg", "image_url_locked": "https://images.gog.com/a_off.jpg"},
            {"achievement_key": "B", "visible": True, "name": "Old", "description": "d2", "date_unlocked": "2020-01-02T03:04:05+0000",
             "image_url_unlocked": "https://images.gog.com/b_on.jpg", "image_url_locked": "https://images.gog.com/b_off.jpg"},
            {"achievement_key": "C", "visible": False, "name": "New", "description": "d3", "date_unlocked": "2021-01-02T03:04:05+0000",
             "image_url_unlocked": "https://images.gog.com/c_on.jpg", "image_url_locked": "https://images.gog.com/c_off.jpg"},
            {"achievement_key": "D", "visible": False, "name": "Secret", "description": "d4", "date_unlocked": None}]
        for n, v in (("CACHE_DIR", self.tmp), ("_gog_token", lambda: "MAIN"), ("_sreq", self._req),
                     ("store_account", lambda k: self.acc),
                     ("gog_cloud_info", lambda gid, os_, full=True: {"client": self.client if os_ == "windows" else "", "locs": []})):
            p_ = mock.patch.object(APP, n, v)
            p_.start()
            self.addCleanup(p_.stop)

    def _req(self, url, headers=None, **k):
        self.assertEqual(headers["Authorization"], "Bearer MAIN")
        m = re.fullmatch(r"https://gameplay\.gog\.com/clients/C9/users/(U\d)/(sessions|achievements)(\?.*)?", url)
        self.assertTrue(m, url)
        self.calls.append(m.group(2))
        if m.group(2) in self.bad:
            raise APP.StoreError("x", http=self.bad[m.group(2)])
        return {"time_sum": self.minutes} if m.group(2) == "sessions" else {"total_count": len(self.items), "items": self.items}

    def test_minutes_and_achievements(self):
        self.assertEqual(APP.gog_play("77"), {})
        self.assertTrue(APP.gog_play_fetch("77"))
        d = APP.gog_play("77")
        self.assertEqual(APP.fmt_playtime(d["secs"]), APP.fmt_playtime(754 * 60))  # GOG يعدّ بالدقائق
        self.assertEqual([(a["name"], a["done"], a["hidden"]) for a in d["ach"]],
                         [("New", True, True), ("Old", True, False), ("Early", False, False), ("Secret", False, True)])
        self.assertEqual(d["ach"][1]["t"], 1577934245)
        self.assertEqual([a["url"][-9:] for a in d["ach"]], ["/c_on.jpg", "/b_on.jpg", "a_off.jpg", ""])
        self.assertEqual(d["ach"][1]["icon"], APP.media_file("https://images.gog.com/b_on.jpg"))
        self.assertFalse(APP.gog_play_fetch("77"))  # لا جديد: لا تُعاد الصفحة
        self.minutes += 5
        self.assertTrue(APP.gog_play_fetch("77"))

    def test_nothing_known_shows_nothing(self):
        self.bad = {"sessions": 404, "achievements": 404}  # لم يلعبها قط ولا إنجازات لها
        self.assertFalse(APP.gog_play_fetch("77"))
        self.assertEqual((APP.gog_play("77")["secs"], APP.gog_play("77")["ach"]), (0, []))
        self.client, self.calls = "", []
        self.assertFalse(APP.gog_play_fetch("78"))  # لعبة بلا رقم في خدمات GOG: لا طلب
        self.assertEqual(self.calls, [])

    def test_failure_keeps_what_was_known(self):
        APP.gog_play_fetch("77")
        was = APP.gog_play("77")
        for bad in ({"sessions": 500}, {"achievements": 500}, {"sessions": 401, "achievements": 401}):
            self.bad = bad
            with self.assertRaises(APP.StoreError):
                APP.gog_play_fetch("77")
            self.assertEqual(APP.gog_play("77"), was)

    def test_another_account_or_none(self):
        APP.gog_play_fetch("77")
        self.acc = {"id": "U2"}
        self.assertEqual(APP.gog_play("77"), {})
        self.acc = None
        self.assertEqual(APP.gog_play("77"), {})

    def test_account_switched_during_the_request(self):
        def req(url, headers=None, **k):
            self.acc = {"id": "U2"}
            return {"time_sum": 5} if url.endswith("sessions") else {"items": []}
        with mock.patch.object(APP, "_sreq", req):
            self.assertFalse(APP.gog_play_fetch("77"))
        self.assertEqual(APP.gog_play("77"), {})

    def test_game_id_from_job_or_install_record(self):
        g = os.path.join(self.tmp, "G", "Hero")
        os.makedirs(os.path.join(g, "game"))
        with mock.patch.object(APP, "gog_job_for", lambda p: None), \
                mock.patch.object(APP, "stores_load", lambda: {"installs": {"gog:55": g, "itch:9": g}}), \
                mock.patch.object(APP, "_gog_installed", lambda: {}):
            self.assertEqual(APP.gog_id_for(os.path.join(g, "game")), "55")
            self.assertEqual(APP.gog_id_for(g + "2"), "")
        with mock.patch.object(APP, "gog_job_for", lambda p: {"id": 77}):
            self.assertEqual(APP.gog_id_for(g), "77")


class GogCloud(unittest.TestCase):
    """الحفظ السحابي لألعاب GOG بخادم وهمي: لا يضيع حفظ، ولا استبدال بلا نسخة، ولا اختيار بين حفظين بلا اللاعب."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = os.path.join(self.tmp, "Games", "Hero")
        self.home = os.path.join(self.tmp, "u")
        self.docs = os.path.join(self.home, "Documents", "Hero")
        self.saves = os.path.join(self.root, "saves")
        os.makedirs(self.root)
        self.cloud, self.log, self.fail, self.accounts = {}, [], {}, "U1"
        self.locs = [{"name": "docs", "location": "<?DOCUMENTS?>\\Hero"}, {"name": "inst", "location": "<?INSTALL?>/saves"}]
        self.config = {"content": {"Windows": {"cloudStorage": {"enabled": True, "locations": self.locs}}}}
        for n, v in (("CACHE_DIR", self.tmp), ("_cloud_secret", {}), ("_gog_token", lambda: "MAIN"), ("_sreq", self._token),
                     ("store_account", lambda k: {"name": "m", "id": "U1"}), ("secret_load", lambda k: "MAINREF"),
                     ("gog_build", lambda pid, os_: {"link": "meta"}), ("gog_json", self._json), ("_cloud_http", self._http),
                     ("cloud_where", lambda e, r, make=False: ("windows", dict(APP._cloud_user_dirs(self.home), INSTALL=r)))):
            p_ = mock.patch.object(APP, n, v)
            p_.start()
            self.addCleanup(p_.stop)

    def _json(self, url, headers=None):
        if url == "meta":
            return {"clientId": "C9", "clientSecret": "SEC"}
        self.assertIn("/clients/C9?", url)
        return self.config

    def _token(self, url, **k):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        self.assertEqual((q["client_id"], q["refresh_token"], q["without_new_session"]), ("C9", "MAINREF", "1"))
        return {"access_token": "GAME", "user_id": self.accounts, "refresh_token": "OTHER"}

    def _http(self, method, url, headers, data=None):
        self.assertEqual(headers["Authorization"], "Bearer GAME")  # رمز الحساب لا يصل خادم الحفظ
        base = APP.GOG_CLOUD + "/U%s/C9" % self.accounts[1:]
        self.assertTrue(url.startswith(base), url)
        name = urllib.parse.unquote(url[len(base):].lstrip("/"))
        self.log.append((method, name))
        bad = self.fail.pop((method, name), None)
        if bad:
            raise bad
        if not name:
            if not self.cloud:
                raise APP.StoreError("404", http=404)
            return json.dumps([{"name": n, "hash": self._md5(z), "last_modified": t, "bytes": len(z)}
                               for n, (z, t) in self.cloud.items()]).encode(), {}
        if method == "PUT":
            self.assertEqual(headers["Etag"], self._md5(data))
            self.cloud[name] = (data, headers["X-Object-Meta-LocalLastModified"])
            return b"", {}
        if name not in self.cloud:
            raise APP.StoreError("404", http=404)
        if method == "DELETE":
            del self.cloud[name]
            return b"", {}
        z, t = self.cloud[name]
        return z, {"X-Object-Meta-LocalLastModified": t}

    @staticmethod
    def _md5(b):
        import hashlib
        return hashlib.md5(b).hexdigest()

    def _there(self, name, text, t="2026-12-20T10:00:00.000000+00:00", level=9):  # ضغط غير ضغطنا: البصمة تختلف والمحتوى واحد
        import gzip
        self.cloud[name] = (gzip.compress(text.encode(), level, mtime=77), t)

    def _cloud(self):
        import gzip
        return {n: gzip.decompress(z).decode() for n, (z, _t) in self.cloud.items()}

    def _put(self, d, rel, text, t=1_700_000_000):
        p = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)
        os.utime(p, (t, t))

    def _files(self, d):
        out = {}
        for dp, _dn, fn in os.walk(d):
            for n in fn:
                with open(os.path.join(dp, n)) as f:
                    out[os.path.relpath(os.path.join(dp, n), d).replace(os.sep, "/")] = f.read()
        return out

    def _sync(self, **kw):
        self.log.clear()
        return APP.cloud_sync("7", {"path": self.root}, self.root, **kw)

    def _writes(self):
        return [x for x in self.log if x[0] in ("PUT", "DELETE")]

    def test_first_upload_then_quiet_then_changes(self):
        self._put(self.docs, "a b/حفظ.sav", "one")
        self._put(self.docs, ".DS_Store", "junk")
        self._put(self.saves, "s1.dat", "s1")
        r = self._sync()
        self.assertEqual((r["state"], r["n"], r["backup"]), ("up", 2, None))
        self.assertEqual(self._cloud(), {"docs/a b/حفظ.sav": "one", "inst/s1.dat": "s1"})
        self.assertEqual(APP._cloud_time(self.cloud["inst/s1.dat"][1]), 1_700_000_000)
        self.assertEqual(self._sync()["state"], "ok")
        self.assertEqual([x for x in self.log if x[1]], [])  # لا شيء جديد: القائمة وحدها
        self._put(self.saves, "s1.dat", "s1 more", 1_700_000_500)
        r = self._sync()
        self.assertEqual((r["state"], self._writes()), ("up", [("PUT", "inst/s1.dat")]))
        self.assertEqual(self._files(r["backup"]), {"cloud/inst/s1.dat": "s1"})  # نسخة السحابة السابقة محفوظة
        self.assertNotIn("SEC", json.dumps(APP.cloud_state("7")))

    def test_download_to_new_device_and_newer_cloud(self):
        self._there("docs/x/1.sav", "cloud one")
        self._there("other/z", "مكان لا نعرفه")
        r = self._sync()
        self.assertEqual((r["state"], r["n"], r["backup"]), ("down", 1, None))
        self.assertEqual(self._files(self.docs), {"x/1.sav": "cloud one"})
        self.assertEqual(int(os.path.getmtime(os.path.join(self.docs, "x", "1.sav"))), APP._cloud_time("2026-12-20T10:00:00Z"))
        self._there("docs/x/1.sav", "cloud two")
        with self.assertRaisesRegex(APP.StoreError, "تعمل الآن"):  # لا يُستبدل حفظ لعبة تعمل
            self._sync(busy=lambda: True)
        self.assertEqual(self._files(self.docs), {"x/1.sav": "cloud one"})
        self.assertEqual(APP.cloud_state("7")["need"], "retry")
        r = self._sync()
        self.assertEqual((r["state"], self._files(self.docs)), ("down", {"x/1.sav": "cloud two"}))
        self.assertEqual(self._files(r["backup"]), {"device/docs/x/1.sav": "cloud one"})
        self.assertEqual((self._writes(), APP.cloud_state("7")["need"]), ([], None))
        self.assertIn("other/z", self.cloud)

    def test_same_content_is_not_a_conflict(self):
        self._put(self.docs, "1.sav", "same")
        self._there("docs/1.sav", "same")
        self.assertEqual(self._sync()["state"], "ok")
        self.assertEqual(self._writes(), [])
        self.assertEqual(self._sync()["state"], "ok")
        self.assertNotIn(("GET", "docs/1.sav"), self.log)  # عُرف أنه متطابق فلا ينزل ثانية

    def _conflict(self):
        self._put(self.docs, "1.sav", "base")
        self._put(self.docs, "keep.sav", "keep")
        self._sync()
        self._put(self.docs, "1.sav", "mine", 1_700_009_000)
        self._put(self.docs, "new.sav", "mine new", 1_700_009_001)
        self._there("docs/1.sav", "theirs")
        self._there("docs/2.sav", "theirs new", "2026-12-21T10:00:00+00:00")

    def test_conflict_touches_nothing_until_player_picks(self):
        self._conflict()
        before = dict(self.cloud), self._files(self.docs)
        r = self._sync()
        self.assertEqual((r["state"], r["here"], r["cloud"]), ("conflict", 1_700_009_001, APP._cloud_time("2026-12-21T10:00:00Z")))
        self.assertEqual((dict(self.cloud), self._files(self.docs)), before)
        self.assertEqual(APP.cloud_state("7")["need"], "conflict")
        self.fail[("GET", "")] = APP.StoreError("net")
        with self.assertRaises(APP.StoreError):
            self._sync()
        self.assertEqual(APP.cloud_state("7")["need"], "conflict")  # عطل لا ينسي الاختلاف

    def test_keep_here(self):
        self._conflict()
        r = self._sync(keep="here")
        want = {"1.sav": "mine", "keep.sav": "keep", "new.sav": "mine new"}
        self.assertEqual(self._files(self.docs), want)
        self.assertEqual(self._cloud(), {"docs/" + k: v for k, v in want.items()})
        self.assertEqual(self._files(r["backup"]), {"cloud/docs/1.sav": "theirs", "cloud/docs/2.sav": "theirs new"})
        self.assertEqual(self._sync()["state"], "ok")

    def test_keep_cloud(self):
        self._conflict()
        r = self._sync(keep="cloud")
        self.assertEqual(self._files(self.docs), {"1.sav": "theirs", "2.sav": "theirs new", "keep.sav": "keep"})
        self.assertEqual(self._files(r["backup"]), {"device/docs/1.sav": "mine", "device/docs/keep.sav": "keep",
                                                    "device/docs/new.sav": "mine new"})
        self.assertEqual((self._writes(), self._sync()["state"]), ([], "ok"))

    def test_player_choice_backups_are_never_pruned(self):
        self._conflict()
        kept = self._sync(keep="here")["backup"]
        for i in range(APP.CLOUD_KEEP + 4):
            self._put(self.docs, "1.sav", "v%d" % i, 1_700_010_000 + i)
            last = self._sync()["backup"]
        base = os.path.dirname(kept)
        self.assertTrue(os.path.isdir(kept) and os.path.isdir(last))
        self.assertEqual(len([n for n in os.listdir(base) if n.endswith(" auto")]), APP.CLOUD_KEEP)

    def test_deleting_one_save_spreads_but_an_empty_folder_restores(self):
        self._put(self.docs, "1.sav", "1")
        self._put(self.docs, "2.sav", "2")
        self._sync()
        os.remove(os.path.join(self.docs, "2.sav"))
        r = self._sync()
        self.assertEqual((r["state"], self._cloud(), self._files(r["backup"])), ("up", {"docs/1.sav": "1"}, {"cloud/docs/2.sav": "2"}))
        shutil.rmtree(self.docs)  # أُلغي تثبيت اللعبة أو تبدلت بيئتها: لا يُمحى ما في السحابة
        self.assertEqual((self._sync()["state"], self._files(self.docs), self._cloud()), ("down", {"1.sav": "1"}, {"docs/1.sav": "1"}))
        self.cloud.clear()
        self.assertEqual((self._sync()["state"], self._cloud()), ("up", {"docs/1.sav": "1"}))
        self._there("docs/2.sav", "2b")
        self._sync()
        del self.cloud["docs/2.sav"]  # حذفه جهاز آخر
        r = self._sync()
        self.assertEqual((r["state"], self._files(self.docs)), ("down", {"1.sav": "1"}))
        self.assertEqual(self._files(r["backup"])["device/docs/2.sav"], "2b")

    def test_interrupted_upload_and_download_resume(self):
        for i in range(3):
            self._put(self.docs, "%d.sav" % i, "a%d" % i)
        self._sync()
        for i in range(3):
            self._put(self.docs, "%d.sav" % i, "b%d" % i, 1_700_000_900)
        self.fail[("PUT", "docs/1.sav")] = APP.StoreError("net")
        with self.assertRaises(APP.StoreError):
            self._sync()
        self.assertEqual(self._sync()["state"], "up")  # ليس اختلافاً: ما وصل يطابق ما هنا
        self.assertEqual(self._cloud(), {"docs/%d.sav" % i: "b%d" % i for i in range(3)})
        for i in range(3):
            self._there("docs/%d.sav" % i, "c%d" % i)
        self.fail[("GET", "docs/2.sav")] = APP.StoreError("net")
        with self.assertRaises(APP.StoreError):
            self._sync()
        self.assertEqual(self._files(self.docs), {"%d.sav" % i: "b%d" % i for i in range(3)})  # لا شيء قبل أن يصل الكل
        real, n = APP._cloud_write, []

        def die(p, *a):
            if p.startswith(self.docs):
                n.append(1)
                if len(n) == 2:
                    raise OSError("انقطع")
            return real(p, *a)
        with mock.patch.object(APP, "_cloud_write", die), self.assertRaises(APP.StoreError):
            self._sync()
        self.assertEqual(self._sync()["state"], "down")
        self.assertEqual(self._files(self.docs), {"%d.sav" % i: "c%d" % i for i in range(3)})

    def test_damaged_cloud_file_is_refused(self):
        self._put(self.docs, "1.sav", "mine")
        self._sync()
        self._there("docs/1.sav", "theirs")
        real = self._http

        def cut(method, url, headers, data=None):
            b, h = real(method, url, headers, data)
            return (b[:-6] if url.endswith("1.sav") and method == "GET" else b), h
        with mock.patch.object(APP, "_cloud_http", cut), self.assertRaisesRegex(APP.StoreError, "ناقصاً"):
            self._sync()
        self.assertEqual(self._files(self.docs), {"1.sav": "mine"})
        self.cloud["docs/../../evil"] = self.cloud["docs/1.sav"]
        with self.assertRaisesRegex(APP.StoreError, "لا يصلح"):
            self._sync()

    def test_false_empty_list_does_not_overwrite(self):
        self._put(self.docs, "1.sav", "mine")
        self._there("docs/1.sav", "theirs")
        self.fail[("GET", "")] = APP.StoreError("404", http=404)
        with self.assertRaisesRegex(APP.StoreError, "كاملة"):
            self._sync()
        self.assertEqual(self._cloud(), {"docs/1.sav": "theirs"})

    def test_other_account_starts_over(self):
        self._put(self.docs, "1.sav", "mine")
        self._sync()
        self.accounts, self.cloud = "U2", {}
        self._there("docs/1.sav", "حساب آخر")
        self.assertEqual(self._sync()["state"], "conflict")  # لا يُرفع حفظ حساب فوق حفظ حساب آخر

    def test_real_http(self):
        """الطلبات نفسها عبر خادم حقيقي على الجهاز: الترويسات، والمسار، وإعادة العطل العابر، ورموز الرفض."""
        import http.server
        import threading
        seen, codes = [], [503, 200, 404, 413]

        class H(http.server.BaseHTTPRequestHandler):
            def do_PUT(self):
                seen.append((self.path, self.headers["Content-Encoding"], self.headers["Etag"], self.headers["User-Agent"],
                             self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(codes.pop(0))
                self.send_header("Content-Length", "0")
                self.end_headers()
            do_GET = do_PUT

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with mock.patch.object(APP, "GOG_CLOUD", "http://127.0.0.1:%d/v1" % srv.server_port), \
                mock.patch.object(APP, "_cloud_http", self._real_http), fake_sleep(lambda s_: None):
            c = APP._GogCloud("GAME", "U1", "C9")
            h = c.put("docs/a b/حفظ.sav", b"data", 1_700_000_000)
            self.assertEqual(len(seen), 2)
            self.assertEqual(seen[0][0], "/v1/U1/C9/docs/a%20b/" + urllib.parse.quote("حفظ.sav"))
            self.assertEqual((seen[1][1], seen[1][2], self._md5(seen[1][4])), ("gzip", h, h))
            self.assertIn("dont_sync_marker", seen[1][3])
            for want in (404, 413):
                with self.assertRaises(APP.StoreError) as ex:
                    c.put("docs/x", b"", 1)
                self.assertEqual(ex.exception.http, want)

    def test_places(self):
        w = {"DOCUMENTS": self.home, "INSTALL": self.root}
        os.makedirs(os.path.join(self.home, "My Games", "HERO"))
        got = APP.gog_cloud_dirs([["s", "<?DOCUMENTS?>\\my games\\hero/"]], w)["s"]
        self.assertTrue(os.path.samefile(got, os.path.join(self.home, "My Games", "HERO")))
        for bad in ("<?INSTALL?>", "<?INSTALL?>/", "<?DOCUMENTS?>/../x", "<?NEW_PLACE?>/x", "C:/x", "<?DOCUMENTS?>/*.sav", ""):
            self.assertIsNone(APP.gog_cloud_dirs([["ok", "<?DOCUMENTS?>/fine"], ["s", bad]], w), bad)
        self._put(self.docs, "1.sav", "x")
        self.config["content"]["Windows"]["cloudStorage"]["enabled"] = False
        self.assertEqual((self._sync()["state"], APP.cloud_state("7")["ok"], self.log), ("none", False, []))
        self.config["content"]["Windows"]["cloudStorage"] = {"enabled": True, "locations": []}
        i = APP.gog_cloud_info("8", "windows")
        self.assertEqual(i["locs"][0][0], "__default")
        self.assertEqual(APP.gog_cloud_info("9", "osx")["locs"], [])  # لا إعداد للماك
        APP._cloud_state_set("5", ok=False)
        self.assertIs(APP.cloud_state("5")["ok"], False)
        with mock.patch.object(APP, "CLOUD_REV", 99):  # إصدار يعرف أماكن أكثر: «لا نعرف مكانه» القديمة لا تبقى جواباً
            self.assertNotIn("ok", APP.cloud_state("5"))

    def test_places_by_runner(self):
        where = self.__class__._where
        e = {"path": self.root}
        plan = lambda k, **x: dict({"kind": k, "error": None, "needs": [], "runner": None, "tool": None, "how": {}}, **x)  # noqa: E731
        with mock.patch.object(APP, "plan_launch", lambda _e: self.plan):
            self.plan = plan("win", runner="builtin")
            pfx = APP.builtin_game_prefix(self.root)
            os.makedirs(os.path.join(pfx, "drive_c", "users", "Public"))
            os.makedirs(os.path.join(pfx, "drive_c", "users", "someone"))
            os_, d = where(e, self.root)
            self.assertEqual((os_, d["SAVED_GAMES"]), ("windows", os.path.join(pfx, "drive_c", "users", "someone", "Saved Games")))
            self.plan = plan("win", runner="proton")
            self.assertIn(os.path.join("pfx", "drive_c", "users", "steamuser"), where(e, self.root)[1]["DOCUMENTS"])
            self.plan = plan("app")
            os_, d = where(e, self.root)
            self.assertEqual(os_, "osx")
            self.assertEqual(APP.gog_cloud_dirs([["saves", "<?HOME?>/.config/StardewValley"]], d),  # كما يعلنه GOG فعلاً
                             {"saves": os.path.join(os.path.expanduser("~"), ".config", "StardewValley")})
            self.plan = plan("nwjs")
            self.assertEqual(where(e, self.root), ("windows", {"INSTALL": self.root}))
            for p_ in (plan("win", runner="gamehub"), plan("win", needs=["NEED_BUILTIN"]), plan("renpy_sdk"), plan("bin"),
                       plan("nwjs", how={"nw_pack": True})):
                self.plan = p_
                self.assertIsNone(where(e, self.root), p_)


GogCloud._where = staticmethod(APP.cloud_where)
GogCloud._real_http = staticmethod(APP._cloud_http)


class GogFiles(unittest.TestCase):
    """ألعاب GOG بالملفات، بخادم وهمي بصيغة GOG: تثبيت، وإيقاف وإكمال، وتحديث ينزّل المتغيّر وحده، وتحقق، والتعريب باقٍ."""

    def setUp(self):
        import hashlib
        import zlib
        self.md5 = lambda b: hashlib.md5(b).hexdigest()
        self.zip = zlib.compress
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.dest = os.path.join(self.tmp, "Games", "Hero")
        for n, v in (("CACHE_DIR", self.tmp), ("STORES_FILE", os.path.join(self.tmp, "stores.json")),
                     ("DL_STATE", os.path.join(self.tmp, "dl.json")), ("_gog_token", lambda: "TOK"), ("DL_BACKOFF", (0.01,))):
            self._patch(n, v)
        self.web, self.hits, self.owned, self.bad, self.links = {}, [], ["1"], {}, 0
        self._patch("_dl_open", self._open)
        self._patch("_sreq", self._sreq)
        plat = mock.patch.object(APP.sys, "platform", "darwin")
        plat.start()
        self.addCleanup(plat.stop)
        self._patch("_mac_resign", lambda *a: None)
        APP.dl_enqueue({"store": "gog", "id": "1", "key": "gog:1", "title": "Hero", "works": ["windows"]},
                       opts={"dest_root": os.path.dirname(self.dest)})

    def _patch(self, n, v):
        p_ = mock.patch.object(APP, n, v)
        p_.start()
        self.addCleanup(p_.stop)

    def _sreq(self, url, headers=None, **k):
        self.assertEqual(headers["Authorization"], "Bearer TOK")
        if "user/data/games" in url:
            return {"owned": [int(x) for x in self.owned]}
        self.links += 1
        pid = re.search(r"products/(\d+)/secure_link", url).group(1)
        return {"urls": [{"url_format": "{base_url}/t={token}{path}", "parameters": {
            "base_url": "https://cdn.test", "token": "T%d" % self.links, "path": "/store/" + pid}}]}

    def _open(self, url, headers=None, *a, **k):
        self.assertNotIn("Authorization", headers or {})  # رمز اللاعب لا يصل خادم الملفات
        u = re.sub(r"/t=T\d+", "", url)
        if u in self.bad:
            r = self.bad[u].pop(0) if self.bad[u] else None
            if isinstance(r, Exception):
                raise r
            if r is not None:
                return io.BytesIO(r)
        if u not in self.web:
            raise APP.DlLinkExpired("404")
        if "/store/" in u:
            self.hits.append(u.rsplit("/", 1)[1])
        return io.BytesIO(self.web[u])

    def _chunk(self, b, pid="1"):
        z = self.zip(b)
        self.web["https://cdn.test/store/%s/%s" % (pid, APP.gog_hash_path(self.md5(z)))] = z
        return {"md5": self.md5(b), "compressedMd5": self.md5(z), "size": len(b), "compressedSize": len(z)}

    def _meta(self, o):
        b = self.zip(json.dumps(o).encode())
        self.web["https://cdn.test/v2/meta/" + APP.gog_hash_path(self.md5(b))] = b
        return self.md5(b)

    def _publish(self, build, depots, os_="windows", **extra):
        """depots: [(المنتج، اللغات، {المسار: محتوى أو [أجزاء]}، مسارات داخل الحزمة، أعلام)]"""
        ds = []
        for pid, langs, files, boxed, flags in depots:
            items, box = [], b""
            for path, data in files.items():
                cs = data if isinstance(data, list) else [data]
                it = {"type": "DepotFile", "path": path, "chunks": [self._chunk(c, pid) for c in cs], "flags": flags.get(path, [])}
                if path in boxed:
                    it["sfcRef"] = {"offset": len(box), "size": len(data)}
                    box += data
                items.append(it)
            d = {"items": items + [{"type": "DepotDirectory", "path": "empty"}, {"type": "DepotFile", "path": "../evil", "chunks": []}]}
            if box:
                half = len(box) // 2
                d["smallFilesContainer"] = {"chunks": [self._chunk(box[:half], pid), self._chunk(box[half:], pid)]}
            ds.append({"productId": pid, "languages": langs, "manifest": self._meta({"depot": d})})
        m = self._meta(dict({"depots": ds, "installDirectory": "Hero", "products": [{"productId": "1"}, {"productId": "2"}]}, **extra))
        items = [{"build_id": build, "generation": 2, "public": True, "branch": None, "date_published": "2026-0%s" % build,
                  "version_name": "v" + build, "link": "https://cdn.test/v2/meta/" + APP.gog_hash_path(m)},
                 {"build_id": "99", "generation": 2, "public": True, "branch": "beta", "date_published": "2027", "link": "x"}]
        self.web["%s/products/1/os/%s/builds?generation=2" % (APP.GOG_CONTENT, os_)] = json.dumps({"items": items}).encode()

    def _v1(self, build="1", **over):
        files = {"Hero.exe": b"MZ" + b"e" * 50, "Data\\big.bin": [b"A" * 5000, b"B" * 5000, b"C" * 10], "data\\text.txt": b"Hello",
                 "empty.dat": []}
        small = {"data/s%d.txt" % i: b"small %d" % i for i in range(6)}
        files.update(small)
        files.update(over)
        files = {k: v for k, v in files.items() if v is not None}
        self._publish(build, [("1", ["*"], files, [k for k in small if k in files], {}),
                              ("1", ["en-US"], {"lang.txt": b"english"}, [], {}), ("1", ["de-DE"], {"lang.txt": b"deutsch"}, [], {}),
                              ("2", ["*"], {"dlc.txt": b"DLC"}, [], {})])

    def _run(self, stop=lambda: False, **kw):
        if kw:
            APP.dl_update("gog:1", **kw)
        self.hits.clear()
        seen = []
        r = APP.dl_run("gog:1", stop, lambda a, b: seen.append((a, b)))
        self.job = APP.dl_load()["gog:1"]
        for a, b in seen:
            self.assertLessEqual(a, b)
        return r

    def _read(self, rel):
        with open(os.path.join(self.dest, *rel.split("/")), "rb") as f:
            return f.read()

    def test_install(self):
        self._v1()
        path, msg = self._run()
        self.assertEqual((path, self.job["status"], self.job["installed_ver"], self.job["did"]), (self.dest, "done", "build:1|", "install"), self.job)
        self.assertEqual(self._read("Data/big.bin"), b"A" * 5000 + b"B" * 5000 + b"C" * 10)
        self.assertEqual((self._read("Data/text.txt"), self._read("empty.dat")), (b"Hello", b""))  # ‎Data‎ و‎data‎ مجلد واحد
        self.assertEqual([self._read("Data/s%d.txt" % i) for i in range(6)], [b"small %d" % i for i in range(6)])
        self.assertEqual(self._read("lang.txt"), b"english")
        self.assertFalse(os.path.exists(os.path.join(self.dest, "dlc.txt")))  # إضافة لا يملكها
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "Games", "evil")))
        self.assertFalse(os.path.exists(os.path.join(self.dest, "_download")))
        self.assertEqual(len(self.hits), 3 + 1 + 1 + 2 + 1, "الملفات الصغيرة تنزل بحزمتها")
        self.assertEqual(APP.stores_load()["installs"]["gog:1"], self.dest)
        self.assertEqual(APP.dl_check_updates(["gog:1"]), [])
        self.owned = ["1", "2"]  # اشترى الإضافة: تظهر تحديثاً
        self.assertEqual(APP.dl_check_updates(["gog:1"]), ["gog:1"])
        self._run()
        self.assertEqual((self._read("dlc.txt"), len(self.hits)), (b"DLC", 1))

    def test_stop_resume_and_cancel(self):
        self._v1()
        n = [0]

        def stop():
            n[0] = len(self.hits)
            return n[0] >= 3
        self.assertEqual(self._run(stop), (None, None))
        self.assertEqual(self.job["status"], "paused")
        first = set(self.hits)
        self.assertFalse(os.path.exists(os.path.join(self.dest, "Hero.exe")))  # لا شيء في مكانه قبل اكتمال الكل
        self.assertEqual(self._run()[0], self.dest)
        self.assertLess(len(self.hits), 8, first)
        self.assertEqual(self._read("Data/big.bin")[-10:], b"C" * 10)
        self._v1("2", **{"new.txt": b"new"})
        n[0] = 0
        self.assertEqual(self._run(lambda: "new.txt" and len(self.hits) >= 1), (None, None))
        APP.dl_cancel("gog:1")
        j = APP.dl_load()["gog:1"]
        self.assertEqual((j["status"], j["installed_ver"]), ("done", "build:1|"))
        self.assertFalse(os.path.exists(os.path.join(self.dest, "_download")))
        self.assertEqual(self._read("Hero.exe")[:2], b"MZ")

    def test_update_keeps_arabic_and_settings(self):
        self._v1(**{"story.txt": b"story one", "menu.txt": b"menu one", "old.txt": b"bye", "cfg.ini": b"vol=1"})
        self._run()
        b = os.path.join(self.dest, APP.BACKUP_DIR)
        os.makedirs(b)
        for n in ("story.txt", "menu.txt"):
            shutil.move(os.path.join(self.dest, n), os.path.join(b, n))
            with open(os.path.join(self.dest, n), "wb") as f:
                f.write("عربي".encode())
        with open(os.path.join(self.dest, "cfg.ini"), "wb") as f:
            f.write(b"vol=9 mine")
        with open(os.path.join(self.dest, "save.sav"), "wb") as f:
            f.write(b"save")
        self._v1("2", **{"story.txt": b"story two", "menu.txt": b"menu one", "cfg.ini": b"vol=1",
                         "Data\\big.bin": [b"A" * 5000, b"D" * 5000, b"C" * 10]})
        self.assertEqual(APP.dl_check_updates(["gog:1"]), ["gog:1"])
        self._run()
        self.assertEqual((self.job["did"], self.job["installed_ver"], self.job["update_ver"]), ("update", "build:2|", None), self.job)
        self.assertEqual(len(self.hits), 2, "ينزل الجزء المتغيّر وحده")
        self.assertEqual(self._read("Data/big.bin"), b"A" * 5000 + b"D" * 5000 + b"C" * 10)
        self.assertEqual(self._read("story.txt"), b"story two")  # أصله تغيّر: يُعاد تعريبه
        self.assertEqual(self._read(APP.BACKUP_DIR + "/story.txt"), b"story two")
        self.assertEqual(self._read("menu.txt"), "عربي".encode())  # أصله كما هو: التعريب لا يُلمس
        self.assertEqual((self._read("cfg.ini"), self._read("save.sav")), (b"vol=9 mine", b"save"))
        self.assertFalse(os.path.exists(os.path.join(self.dest, "old.txt")))

    def test_verify_repairs_only_damage(self):
        self._v1(**{"story.txt": b"story one"})
        self._run()
        b = os.path.join(self.dest, APP.BACKUP_DIR)
        os.makedirs(b)
        shutil.move(os.path.join(self.dest, "story.txt"), os.path.join(b, "story.txt"))
        with open(os.path.join(self.dest, "story.txt"), "wb") as f:
            f.write("عربي".encode())
        _p, msg = self._run(verify=True)
        self.assertEqual((msg, self.hits, self.job["changed"], self.job.get("verify")), ("كل ملفات اللعبة سليمة.", [], 0, None))
        with open(os.path.join(self.dest, "Data", "big.bin"), "r+b") as f:
            f.seek(6000)
            f.write(b"XX")
        os.remove(os.path.join(self.dest, "Hero.exe"))
        _p, msg = self._run(verify=True)
        self.assertEqual((msg, len(self.hits)), ("أُصلح ملفان.", 2))
        self.assertEqual(self._read("Data/big.bin"), b"A" * 5000 + b"B" * 5000 + b"C" * 10)
        self.assertEqual((self._read("Hero.exe")[:2], self._read("story.txt")), (b"MZ", "عربي".encode()))

    def test_bad_links_and_damaged_parts(self):
        self._v1()
        k = [u for u in self.web if "/store/" in u]
        self.bad = {k[0]: [APP.DlLinkExpired("403")], k[1]: [b"junk", APP._DlRetry("cut")]}
        self.assertEqual(self._run()[0], self.dest)
        self.assertGreaterEqual(self.links, 2)
        self._v1("2", **{"x.txt": b"xx"})
        self.bad = {u: [b"junk"] * 9 for u in self.web if "/store/" in u}
        self.assertIsNone(self._run()[0])
        self.assertEqual(self.job["status"], "error")
        self.assertIn("تالفاً", self.job["err"])
        self.bad = {}
        self.assertEqual(self._run()[0], self.dest)

    def test_running_game_waits_with_download_kept(self):
        self._v1()
        self._run()
        self._v1("2", **{"x.txt": b"xx"})
        with mock.patch.object(APP, "dl_game_busy", [lambda d: "تعمل الآن"]):
            self.assertEqual(self._run()[0], None)
        self.assertEqual((self.job["err"], os.path.exists(os.path.join(self.dest, "x.txt"))), ("تعمل الآن", False))
        self._run()
        self.assertEqual((self.hits, self._read("x.txt")), ([], b"xx"))

    def test_dosbox_comes_from_gog_tools(self):
        """ألعاب DOS في GOG بلا DOSBox: يأتي من مستودع أدواته، ولا يحل محل ملف في اللعبة. مثبّتات ويندوز لا تنزل."""
        box = self._meta({"depot": {"items": [
            {"type": "DepotFile", "path": "DOSBOX/DOSBox.exe", "chunks": [self._chunk(b"MZbox", "tools")]},
            {"type": "DepotFile", "path": "conf.ini", "chunks": [self._chunk(b"theirs", "tools")]}]}})
        repo = self._meta({"depots": [
            {"dependencyId": "DOSBox", "manifest": box, "languages": ["*"], "executable": {"path": ""}},
            {"dependencyId": "ScummVM", "manifest": "none", "languages": ["*"], "executable": {"path": ""}},
            {"dependencyId": "MSVC2013", "manifest": "none", "languages": ["*"], "executable": {"path": "__redist/x.exe"}}]})
        self.web[APP.GOG_CONTENT + "/dependencies/repository?generation=2"] = json.dumps(
            {"repository_manifest": "https://cdn.test/v2/meta/" + APP.gog_hash_path(repo)}).encode()
        self.web[APP.GOG_CONTENT + "/open_link?generation=2&_version=2&path=/dependencies/store/"] = json.dumps(
            {"urls": [{"url_format": "https://no.test/x", "fallback_only": True}, {"url_format": "https://cdn.test/store/tools"}]}).encode()
        self._publish("1", [("1", ["*"], {"GAME.COM": b"dos", "conf.ini": b"ours"}, [], {})], dependencies=["DOSBox", "MSVC2013"])
        self.assertEqual(self._run()[0], self.dest, self.job)
        self.assertEqual((self._read("DOSBOX/DOSBox.exe"), self._read("conf.ini")), (b"MZbox", b"ours"))

    def test_mac_app_inside_folder(self):
        """Hollow Knight: التطبيق داخل مجلد، ومعه Contents فيه بيانات GOG."""
        self._publish("1", [("1", ["*"], {"Hero.app/Contents/Info.plist": b"p", "Contents/Resources/goggame-1.info": b"{}"}, [], {})], "osx")
        self._run()
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "Hero.app", "Contents", "Info.plist")))
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "Contents", "Resources", "goggame-1.info")))

    def test_mac_bundle_and_support_files(self):
        self._publish("1", [("1", ["*"], {"Contents/MacOS/Hero": b"\xcf\xfa\xed\xfe..", "app/Contents/x.ini": b"x", "tmp/y": b"y"}, [],
                             {"Contents/MacOS/Hero": ["executable"], "app/Contents/x.ini": ["support"], "tmp/y": ["support"]})], "osx",
                      installDirectory="Hero.app")
        self._run()
        p = os.path.join(self.dest, "Hero.app", "Contents")
        self.assertTrue(os.access(os.path.join(p, "MacOS", "Hero"), os.X_OK) or os.name == "nt")
        self.assertEqual(sorted(os.listdir(p)), ["MacOS", "x.ini"])

    def test_where_the_installer_stays(self):
        ok = APP.gog_files_mode
        self.assertTrue(ok({"store": "gog"}) or os.name == "nt")
        self.assertFalse(ok({"store": "gog", "installed_ver": "1.0|5"}))
        self.assertTrue(ok({"store": "gog", "installed_ver": "1.0|5", "verify": True}))
        self.assertFalse(ok({"store": "itch"}))
        self._v1()
        self.assertIsNone(APP.gog_pick_build({"id": "1", "works": ["windows", "mac"]}))  # نسخة ماك بمثبّت فقط
        self.assertEqual(APP.gog_pick_build({"id": "1", "works": ["windows"]})[0], "windows")

    def test_launch_task(self):
        os.makedirs(os.path.join(self.dest, "DOSBOX"))
        open(os.path.join(self.dest, "DOSBOX", "dosbox.exe"), "w").close()
        info = {"gameId": "1", "rootGameId": "1", "playTasks": [
            {"type": "FileTask", "path": "manual.pdf"},
            {"isPrimary": True, "type": "FileTask", "path": "DOSBOX\\dosbox.exe", "arguments": "-conf a.conf"}]}
        with open(os.path.join(self.dest, "goggame-1.info"), "w") as f:
            json.dump(info, f)
        exe = os.path.join(self.dest, "DOSBOX", "dosbox.exe")
        self.assertEqual(APP.gog_launch_task(self.dest), (exe, "-conf a.conf"))
        if os.name != "nt":
            self.assertEqual(APP.find_launch({"path": self.dest, "source": "GOG"}), {"kind": "win", "target": exe})


class ArtemisEngine(unittest.TestCase):
    """تقرير Busty Mom Impregnation Netori: محرك Artemis (root.pfs + root.pfs.001). النصوص في scenario/*.txt بترميز
    Shift-JIS؛ نكتب أرشيفاً جديداً بعد آخر أرشيف (الأحدث يغلب): نصوص بحروف بديلة + خط اللعبة يرسمها عربية."""

    SCE = ("//★シーン開始＠0001＠\r\n[&autoinsert target=\"linehead\"  command=\"[行頭]\"]\r\n[title text=\"Encounter\"]\r\n\r\n"
           "//地\r\nThe moment I first laid eyes on him, I had a gut\r\nfeeling he was my best friend.\r\n\r\n"
           "#name Hijiri,sei\r\n\"My mama's making tea.\"\r\n\r\n#name 『名前』,zzz\r\n\"Yeah.\"\r\n\r\n"
           "[lua]\r\nlocal t = \"４月１４日\"\r\n[/lua]\r\n[sel_init name=\"x\"]\r\n[sel_text label=\"a\" text=\"Watch opening\"]\r\n")

    def setUp(self):
        if not APP._ensure_module("fontTools", "fonttools", lambda m: None):
            self.skipTest("fontTools غير متوفر")

    def _game(self, name):
        from fontTools.ttLib import TTFont
        g = os.path.join(HOME, name)
        os.makedirs(g, exist_ok=True)
        font = open(os.path.join(H.REPO, "unity-plugin", "fonts", "NotoSansArabic-Regular.ttf"), "rb").read()
        APP.pfs_write(os.path.join(g, "root.pfs"), {
            "scenario/sce0001.txt": "//原文\r\nボクは\r\n".encode("cp932"),
            "system/msg.iet": "[font\r\n\tface = \"_image/font/VL.ttf\"\r\n\talign = \"left\"\r\n\tkerning = \"-4\"\r\n]".encode("cp932"),
            "_image/font/VL.ttf": font})
        APP.pfs_write(os.path.join(g, "root.pfs.001"), {"scenario/sce0001.txt": self.SCE.encode("cp932")})
        TTFont(io.BytesIO(font))  # الخط سليم
        return g

    def test_extract_write_and_patch_archive(self):
        g = self._game("ArtemisGame")
        info = APP.detect_game(g)
        self.assertEqual(info["engine"], "artemis")
        APP.artemis_prepare(info, log=lambda m: None)
        p = info["files"][0]
        h = APP.handler_for(p)
        ents = dict(h.extract(p))
        self.assertEqual(ents["b0"], "The moment I first laid eyes on him, I had a gut feeling he was my best friend.")
        self.assertEqual(sorted(v for k, v in ents.items() if k[0] == "n"), ["Hijiri"])  # 『名前』 اسم اللاعب يبقى
        self.assertIn("Encounter", ents.values())
        self.assertIn("Watch opening", ents.values())
        self.assertFalse(any("４月" in v or "command" in v for v in ents.values()), ents)  # [lua] والأوامر لا تُترجم
        tr = {k: APP.arabize("نص عربي للتجربة، طويل قليلاً حتى ينقسم", "reshape_reverse", 20) for k in ents}
        h.write(p, p, tr)
        with mock.patch.object(APP, "_cached", lambda *a, **k: os.path.join(H.REPO, "unity-plugin", "fonts",
                                                                            "NotoSansArabic-Regular.ttf")):
            APP.artemis_finish(info, log=lambda m: None)
        own = os.path.join(g, "root.pfs.002")
        ver, ents2 = APP.pfs_list(own)
        d = {e["name"]: e for e in ents2}
        self.assertEqual(set(d), {"scenario/sce0001.txt", "_image/font/VL.ttf", "system/msg.iet", APP.ARTEMIS_MARK})
        txt = APP.pfs_read(own, d["scenario/sce0001.txt"]).decode("cp932")
        self.assertIn('[&autoinsert target="linehead"  command="[行頭]"]', txt)
        self.assertIn("#name 『名前』,zzz", txt)
        self.assertIn('local t = "４月１４日"', txt)
        self.assertFalse(re.search(r"[A-Za-z]{4,}", re.sub(r"\[[^\]]*\]|#name|local|sei|zzz|lua", "", txt)), txt)
        from fontTools.ttLib import TTFont
        cm = TTFont(io.BytesIO(APP.pfs_read(own, d["_image/font/VL.ttf"]))).getBestCmap()
        ph = {c for c in txt if "\u4e00" <= c <= "\u9fff"} - set(self.SCE)
        self.assertTrue(ph and all(cm.get(ord(c), "").startswith("ar.") for c in ph))
        msg = APP.pfs_read(own, d["system/msg.iet"]).decode("cp932")
        self.assertIn('align = "right"', msg)
        self.assertIn('kerning = "-4"', msg)  # يبقى كما في اللعبة
        # إعادة التعريب: أرشيفنا لا يُقرأ مصدراً، ويُحدَّث بدل إنشاء آخر
        info2 = APP.detect_game(g)
        self.assertEqual(APP.artemis_index(g)["scenario/sce0001.txt"][0], os.path.join(g, "root.pfs.001"))
        self.assertEqual(len(info2["files"]), 1)


class RenpyRpaPatch(unittest.TestCase):
    """باتش Ren'Py من ملف ‎.rpa‎ واحد (مثل «ipatch 0.20.16.rpa»): يوضع في مجلد game، وفي نسخة الماك داخل
    التطبيق (Contents/Resources/autorun/game)، وملف الشرح لا يُنسخ، وينبَّه إن ذكر اسمه إصداراً غير إصدار اللعبة."""

    def _mac_game(self, name, ver):
        g = os.path.join(HOME, name)
        auto = os.path.join(g, "game.app", "Contents", "Resources", "autorun")
        os.makedirs(os.path.join(auto, "renpy"), exist_ok=True)
        os.makedirs(os.path.join(auto, "game"), exist_ok=True)
        open(os.path.join(auto, "game", "src.rpa"), "wb").write(b"RPA-3.0 0 0\n")
        open(os.path.join(auto, "game", "changelog.txt"), "w").write("# %s\n\n- fixes\n" % ver)
        return g, os.path.join(auto, "game")

    def test_single_rpa_into_mac_app(self):
        g, gd = self._mac_game("RpaPatchMac", "21.0.0")
        d = os.path.join(HOME, "rpa_dl")
        os.makedirs(d, exist_ok=True)
        rpa = os.path.join(d, "ipatch 0.20.16.rpa")
        open(rpa, "wb").write(b"RPA-3.0 0000000000000010 deadbeef\ninit python:\n")
        src = APP.patch_unpack(rpa)
        plan = APP.patch_plan(g, src, "renpy")
        self.assertEqual(plan["dest"], gd)
        self.assertEqual([os.path.basename(x[1]) for x in plan["files"]], ["ipatch 0.20.16.rpa"])
        man = APP.patch_install(g, plan, "ipatch 0.20.16", log=lambda m: None)
        self.assertTrue(os.path.isfile(os.path.join(gd, "ipatch 0.20.16.rpa")))
        self.assertEqual(APP.patch_version_mismatch(g, "ipatch 0.20.16"), ("0.20.16", "21.0.0"))
        self.assertIsNone(APP.patch_version_mismatch(g, "ipatch (tech update)"))
        self.assertIsNone(APP.patch_version_mismatch(g, "patch 21.0"))
        APP.patch_uninstall(g, man["id"], log=lambda m: None)
        self.assertFalse(os.path.exists(os.path.join(gd, "ipatch 0.20.16.rpa")))

    def test_zip_with_readme(self):
        import zipfile
        g, gd = self._mac_game("RpaPatchZip", "0.20.16")
        z = os.path.join(HOME, "Pre-Tech_0.20.16_v2.zip")
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("ipatch 0.20.16.rpa", b"RPA-3.0 0 0\n")
            zf.writestr("Readme.txt", "Place the RPA file on the game folder.")
        plan = APP.patch_plan(g, APP.patch_unpack(z), None)
        self.assertEqual(plan["dest"], gd)
        self.assertEqual([os.path.basename(x[1]) for x in plan["files"]], ["ipatch 0.20.16.rpa"])
        self.assertEqual(plan["ignored"], ["Readme.txt"])
        self.assertIsNone(APP.patch_version_mismatch(g, "Pre-Tech_0.20.16_v2"))


class ExePatches(unittest.TestCase):
    """باتشات ‎.exe‎ (مثل Sister-Travel-EN-Patch-v1.exe): أرشيف يفك نفسه يُركّب كأي باتش، وبرنامج الباتش يُشغَّل
    على اللعبة بنسخة احتياطية تُختصر بعده إلى أصول ما تغيّر فقط، فتمكن إزالته."""

    def test_kind_and_unpack(self):
        import zipfile
        import io
        d = os.path.join(HOME, "exe_patches")
        os.makedirs(d, exist_ok=True)

        def mk(name, body):
            p = os.path.join(d, name)
            with open(p, "wb") as f:
                f.write(b"MZ" + b"\x90" * 3000 + body)
            return p
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("www/data/Map001.json", '{"en": 1}')
        sfx = mk("zip-sfx.exe", buf.getvalue())
        self.assertEqual(APP.exe_patch_kind(sfx)[0], "zip")
        out = APP.patch_unpack(sfx)
        self.assertTrue(os.path.isfile(os.path.join(out, "www", "data", "Map001.json")))
        self.assertEqual(APP.exe_patch_kind(mk("7z.exe", b"junk7z\xbc\xaf\x27\x1cdata")), ("7z", 3006))
        self.assertEqual(APP.exe_patch_kind(mk("rar.exe", b"Rar!\x1a\x07\x01\x00x"))[0], "rar")
        self.assertEqual(APP.exe_patch_kind(mk("nsis.exe", b"\xef\xbe\xad\xdeNullsoftInst"))[0], "nsis")
        self.assertEqual(APP.exe_patch_kind(mk("inno.exe", b"Inno Setup Setup Data (6.2.0)"))[0], "inno")
        prog = mk("Sister-Travel-EN-Patch-v1.exe", b"plain patcher program")
        self.assertEqual(APP.exe_patch_kind(prog)[0], "program")
        with self.assertRaises(APP.PatchNeedsRun) as cm:
            APP.patch_unpack(prog)
        self.assertEqual(cm.exception.kind, "program")

    def test_program_patch_backup_and_undo(self):
        g = os.path.join(HOME, "ExePatchGame")
        os.makedirs(os.path.join(g, "Data"), exist_ok=True)
        open(os.path.join(g, "Data", "a.dat"), "w").write("old-a")
        open(os.path.join(g, "Data", "gone.dat"), "w").write("old-gone")
        open(os.path.join(g, "keep.txt"), "w").write("same")
        before = APP.patch_snapshot(g)
        full = APP.patch_full_backup(g, log=lambda m: None)
        time.sleep(0.01)
        open(os.path.join(g, "Data", "a.dat"), "w").write("patched-a!")  # ما يفعله برنامج الباتش
        open(os.path.join(g, "Data", "new.dat"), "w").write("new")
        os.remove(os.path.join(g, "Data", "gone.dat"))
        man = APP.patch_exe_finalize(g, before, "Sister-Travel-EN-Patch-v1", full, log=lambda m: None)
        self.assertEqual((man["new"], man["replace"], man["no_undo"]), (1, 2, False))
        self.assertFalse(os.path.exists(full))  # النسخة الكاملة اختُصرت لأصول ما تغيّر
        self.assertIn(man["id"], [x["id"] for x in APP.patch_list(g)])
        APP.patch_uninstall(g, man["id"], log=lambda m: None)
        self.assertEqual(open(os.path.join(g, "Data", "a.dat")).read(), "old-a")
        self.assertEqual(open(os.path.join(g, "Data", "gone.dat")).read(), "old-gone")
        self.assertFalse(os.path.exists(os.path.join(g, "Data", "new.dat")))
        # بلا نسخة احتياطية: يُسجَّل ولا تمكن إزالته
        before = APP.patch_snapshot(g)
        open(os.path.join(g, "keep.txt"), "w").write("changed")
        man = APP.patch_exe_finalize(g, before, "p2", None, log=lambda m: None)
        self.assertTrue(man["no_undo"])
        with self.assertRaises(RuntimeError):
            APP.patch_uninstall(g, man["id"])


class Il2cppTmpFontBundle(unittest.TestCase):
    """NTR Isekai (ماك عبر GameHub، 5.98.0): Unity 6 IL2CPP بنص TextMeshPro — كل النص مربعات. البرنامج أعطى XUnity
    اسم خط النظام (FallbackFontTextMeshPro=Arial) وهو لا يُبنى في IL2CPP («Could not find the TextMeshPro font
    asset: Arial»)، وحزمة الخط u6000 كانت لا تُختار أبداً."""

    def test_il2cpp_unity6_uses_u6000_bundle(self):
        pack = os.path.join(HOME, "tmp_bundles")
        os.makedirs(pack, exist_ok=True)
        for n in ("arialuni_sdf-u55to2017", "arialuni_sdf_u2019", "arialuni_sdf_u2022", "arialuni_sdf_u6000"):
            open(os.path.join(pack, n), "wb").write(b"UnityFS")
        self.assertTrue(APP._pick_tmp_bundle(pack, 2024).endswith("arialuni_sdf_u6000"))
        self.assertTrue(APP._pick_tmp_bundle(pack, 2022).endswith("arialuni_sdf_u2022"))
        g = os.path.join(HOME, "NTR Isekai IL2CPP")
        data = os.path.join(g, "NTR Isekai_Data")
        os.makedirs(os.path.join(data, "il2cpp_data", "Metadata"), exist_ok=True)
        os.makedirs(os.path.join(g, "BepInEx", "plugins", "XUnity.AutoTranslator"), exist_ok=True)
        os.makedirs(os.path.join(g, "BepInEx", "config"), exist_ok=True)
        for n in ("NTR Isekai.exe", "GameAssembly.dll"):
            open(os.path.join(g, n), "wb").write(b"MZ")
        open(os.path.join(data, "globalgamemanagers"), "wb").write(b"\0" * 20 + b"6000.2.8f1" + b"\0" * 20)
        open(os.path.join(data, "il2cpp_data", "Metadata", "global-metadata.dat"), "wb").write(b"..TMPro..")
        old = APP._tmp_bundle_fonts
        APP._tmp_bundle_fonts = lambda log=print, progress=None: pack
        try:
            u = APP.install_unity_mod(g, log=lambda m: None)
        finally:
            APP._tmp_bundle_fonts = old
        self.assertTrue(u["il2cpp"] and u["tmp"] and u["year"] == 2024, u)
        ini = open(os.path.join(g, "BepInEx", "config", "AutoTranslatorConfig.ini"), encoding="utf-8").read()
        self.assertIn("OverrideFontTextMeshPro=ArabizerFonts/arialuni_sdf_u6000", ini)
        self.assertTrue(os.path.isfile(os.path.join(g, "ArabizerFonts", "arialuni_sdf_u6000")))
        self.assertNotIn("FallbackFontTextMeshPro=Arial", ini)
        # تقرير ثانٍ (5.100.0): حتى حزمة u6000 مربعات — اللعبة بلا وحدة AssetBundle أصلاً. سجل BepInEx يقول ذلك،
        # فلا نطلب حزمة من XUnity، وتُدمج العربية في خطوط اللعبة نفسها (التعريب داخل الملفات يُفعَّل تلقائياً)
        self.assertFalse(APP.xunity_no_bundles(g))
        _write(os.path.join(g, "BepInEx", "LogOutput.log"),
               "[Warning:XUnity.AutoTranslator] An error occurred while resolving type: UnityEngine.AssetBundle\n"
               "System.ArgumentException: AssetBundle does not have a corresponding IL2CPP class pointer\n")
        self.assertTrue(APP.xunity_no_bundles(g))
        APP._tmp_bundle_fonts = lambda log=print, progress=None: pack
        try:
            APP.install_unity_mod(g, log=lambda m: None)
        finally:
            APP._tmp_bundle_fonts = old
        ini = open(os.path.join(g, "BepInEx", "config", "AutoTranslatorConfig.ini"), encoding="utf-8").read()
        self.assertIn("OverrideFontTextMeshPro=\n", ini)
        self.assertIn("FallbackFontTextMeshPro=\n", ini)


class Shops(unittest.TestCase):
    """متجرا F95zone وitch.io داخل البرنامج: قراءة القوائم وصفحة اللعبة."""
    THREAD = """<h1 class="p-title-value"><a href="/forums/games.2/?prefix_id=7" class="labelLink" rel="nofollow"><span
      class="pre-renpy" dir="auto">Ren&#39;Py</span></a> Harbor [v0.5] [Dev]</h1>
      <a href="/tags/2dcg/" class="tagItem tagItem--tag_2dcg">2dcg</a>
      <script type="application/ld+json">{"ratingValue": 4.46, "ratingCount": 19}</script>"""
    BODY = """<b>Overview</b>:<br />A harbor.<br /><b>Version</b>: 0.5<br /><b>OS</b>: Windows, Mac<br />
      <b>Language</b>: English<br /><b><span style="font-size: 18px">DOWNLOAD</span></b><br />
      <b>Win/Linux</b>: <a href="https://f95zone.to/dl/1/?k=x">PIXELDRAIN</a> - <a href="https://f95zone.to/dl/2/">MEGA</a>
      <span class="u-hidden js-noSelectToQuote"><a href="https://f95zone.to/dl/9/">TRAPHOST</a></span><br />
      <b>Mac</b>: <a href="https://f95zone.to/dl/3/">GOFILE</a><br />"""

    def test_ago(self):
        for s, a in (("6 mins", "قبل 6 دقائق"), ("1 hr", "قبل ساعة"), ("2 days", "قبل يومين"), ("Yesterday", "أمس"),
                     ("12 hrs", "قبل 12 ساعة"), ("whatever", "")):
            self.assertEqual(APP.shop_ago_ar(s), a)

    def test_f95_item_and_meta(self):
        meta = APP.f95_meta_parse('x={"games":[{"id":7,"name":"Ren\'Py"},{"id":18,"name":"Completed"},{"id":99,"name":"Zed"}]};'
                                '"tags":{"45":"2dcg","7":"sci-fi"}')
        self.assertEqual(meta, {"prefixes": {"7": "Ren'Py", "18": "Completed"}, "tags": {"45": "2dcg", "7": "sci-fi"}})
        g = APP.f95_item({"thread_id": 12, "title": "A &amp; B", "creator": "Dev", "version": "v1", "prefixes": [7, 18],
                        "tags": [45, 1], "rating": 4.65, "cover": "//x/y.png", "date": "3 hrs"}, meta)
        self.assertEqual((g["key"], g["title"], g["engine"], g["status"], g["image"], g["when"]),
                         ("f95:12", "A & B", "Ren'Py", "مكتملة", "https://x/y.png", "قبل 3 ساعات"))
        self.assertTrue(APP.shop_engine_ok(g))
        self.assertIs(APP.shop_engine_ok(dict(g, engine="Flash")), False)
        self.assertIsNone(APP.shop_engine_ok(dict(g, engine="")))

    def test_f95_thread(self):
        x = APP.f95_thread_extra(self.THREAD, self.BODY)
        self.assertEqual((x["ver"], x["rating"], x["engine"], x["tags"]), ("0.5", 4.5, "Ren'Py", ["2dcg"]))
        self.assertEqual(x["hosts"], [("Win/Linux", ["Pixeldrain", "Mega"]), ("Mac", ["Gofile"])])
        self.assertNotIn("f95zone.to/dl", repr(x))  # الروابط الموقّعة باسم الحساب لا تُحفظ ولا تُفتح من هنا

    def test_itch_cells(self):
        page = """<div class="game_grid"><div dir="auto" class="game_cell has_cover lazy_images" data-game_id="55">
          <img data-lazy_src="https://img.itch.zone/a/315x250/b.png" class="lazy_loaded">
          <a href="https://dev.itch.io/lantern?x=1" class="title game_link" data-label="g">Lantern &amp; Co</a>
          <div class="price_tag meta_tag"><div class="price_value">$4.99</div></div>
          <div class="game_text" title="t">A small tale</div>
          <div class="game_author"><a href="https://dev.itch.io">Dev</a></div>
          <div class="game_rating" title="4.72 average rating from 9 total ratings"></div>
          <div class="game_genre">Adventure</div>
          <div class="game_platform"><span title="Download for Windows" class="icon icon-windows8"></span></div></div>
          <div class="game_cell" data-game_id="56"><a class="title game_link" href="https://d.itch.io/two">Two</a></div>"""
        a, b = APP.itch_cells(page)
        self.assertEqual((a["key"], a["title"], a["dev"], a["rating"], a["price"], a["genre"], a["works"], a["url"]),
                         ("itch:55", "Lantern & Co", "Dev", 4.7, "$4.99", "Adventure", ["windows"], "https://dev.itch.io/lantern"))
        self.assertEqual((b["title"], b["price"], b["image"]), ("Two", "", ""))

    def test_steam_rows(self):
        page = """<a href="https://store.steampowered.com/app/730/x/" data-ds-appid="730" data-ds-itemkey="App_730"
          data-ds-tagids="[19,122]" class="search_result_row ds_collapse_flag "><div class="col search_capsule">
          <img src="https://shared.fastly.steamstatic.com/a/730/h/capsule_231x87.jpg?t=1&amp;x=2"></div>
          <div class="responsive_search_name_combined"><span class="title">Two &amp; Three</span>
          <div class="search_platforms"><span class="platform_img win"></span><span class="platform_img linux"></span></div>
          <div class="col search_released responsive_secondrow">11 نوفمبر, 2026</div>
          <span class="search_review_summary positive" data-tooltip-html="إيجابية للغاية&lt;br&gt;98% من إجمالي 4,413"></span>
          <div class="col search_price_discount_combined" data-price-final="1019"><div class="discount_pct">-15%</div>
          <div class="discount_final_price">$10.19</div></div></div></a>
          <a href="https://store.steampowered.com/app/9/" data-ds-appid="9" class="search_result_row"><span class="title">Free One</span>
          <div class="search_price_discount_combined" data-price-final="0"><div class="discount_final_price free">Free</div></div></a>
          <a href="https://store.steampowered.com/bundle/5/" data-ds-appid="1,2" class="search_result_row"><span class="title">Pack</span></a>"""
        a, b = APP.steam_rows(page)
        self.assertEqual((a["key"], a["title"], a["rate"], a["price"], a["off"], a["when"], a["works"], a["tag_ids"]),
                         ("steam:730", "Two & Three", "98٪ إيجابية", "$10.19", "-15%", "11 نوفمبر, 2026", ["windows", "linux"],
                          ["19", "122"]))
        self.assertEqual(a["image2"], "https://shared.fastly.steamstatic.com/a/730/h/capsule_231x87.jpg?t=1&x=2")
        self.assertEqual((b["title"], b["free"], b["price"]), ("Free One", True, ""))
        self.assertEqual((APP.shop_price(a), APP.shop_price(b)), ("\u2066$10.19 -15%\u2069", "مجانية"))

    def test_gog_item(self):
        g = APP.gog_item({"id": "14", "slug": "x", "title": "X", "developers": ["D"], "reviewsRating": 46,
                          "storeReleaseDate": "2020.10.06", "coverHorizontal": "//i.com/a.png", "operatingSystems": ["windows", "osx"],
                          "price": {"final": "$38.99", "discount": "-35%", "finalMoney": {"amount": "38.99"}},
                          "genres": [{"name": "Role-playing", "slug": "rpg"}], "tags": [{"name": "Fantasy", "slug": "fantasy"}]})
        self.assertEqual((g["key"], g["rating"], g["image"], g["works"], g["price"], g["genre"], g["tags"]),
                         ("gog:14", 4.6, "https://i.com/a.png", ["windows", "mac"], "$38.99", "تقمص أدوار", ["Fantasy"]))
        self.assertTrue(APP.gog_item({"id": 1, "price": {"final": "$0.00", "finalMoney": {"amount": "0.00"}}})["free"])

    def test_facets_and_queries(self):
        """كل وسوم المتجر تصل للوحة (لا قائمة ثابتة)، والاختيارات تصل لرابط المتجر بصيغته."""
        import tempfile
        urls, saved = [], {n: getattr(APP, n) for n in ("_http_text", "SHOP_DIR", "f95_meta")}

        def http(u, timeout=0):
            urls.append(u)
            if "itch.io/tags?page=" in u:
                return '<a href="/tags?page=2">2</a>' + ('<a href="/games/tag-cozy-cat">Cozy Cat</a>' if u.endswith("2") else
                                                         '<a href="/games/tag-a/tag-b">x</a>')
            if "tags.json" in u:
                return json.dumps({"tags": [{"name": "4X", "url": "/tag-4x"}, {"url": "/x"},
                                            {"name": "Horror", "url": "/tag-horror", "primary": True}]})
            if "populartags" in u:
                return json.dumps([{"tagid": 19, "name": "Action"}, {"tagid": 7, "name": "Zed Thing"}])
            if "catalog.gog" in u:
                return json.dumps({"pages": 1, "products": [{"id": 1, "tags": [{"name": "Dark", "slug": "dark"}]}],
                                   "filters": {"genres": [{"name": "Action", "slug": "action"}], "features": [], "tags": []}})
            return json.dumps({"results_html": "", "total_count": 90, "content": ""})
        try:
            APP._http_text = http
            APP.SHOP_DIR = tempfile.mkdtemp()
            APP.f95_meta = lambda: {"prefixes": {"7": "Ren'Py", "13": "VN"}, "tags": {"5": "Zed", "6": "romance"}}
            get = lambda k: {g["id"]: g["items"] for g in APP.shop_facets(k)}  # noqa: E731
            it = get("itch")
            self.assertEqual(it["tags"][:2], [("tag-horror", "رعب", "Horror"), ("tag-4x", "استراتيجية توسع", "4X")])
            self.assertIn(("tag-adult", "للكبار", "Adult"), it["tags"])  # ليس في قائمة الموقع، وصفحته موجودة فيه
            self.assertIn(("tag-cozy-cat", "Cozy Cat", "Cozy Cat"), it["tags"])  # من صفحات الوسوم
            self.assertEqual([APP.itch_tag_slug(x) for x in ("2.5D", "Dating Sim", "رعب")], ["tag-25d", "tag-dating-sim", ""])
            self.assertEqual(len(it["النوع"]), 18)
            st = get("steam")
            self.assertEqual((st["genre"], st["tags"]), ([("19", "حركة", "Action")], [("7", "Zed Thing", "Zed Thing")]))
            self.assertEqual(get("gog")["tags"], [("dark", "مظلمة", "Dark")])
            self.assertEqual([x[1] for x in get("f95")["tags"]], ["رومانسية", "Zed"])
            n = len(urls)
            get("steam")
            self.assertEqual(len(urls), n, "الوسوم محفوظة أسبوعاً")
            self.assertEqual(APP.shop_list("steam", 1, "", "rating", {"genre": ["19"], "tags": ["7"], "os": ["mac"],
                                                                      "price": ["maxprice=free"]}), ([], True))
            for x in ("tags=19%2C7", "os=mac", "maxprice=free", "sort_by=Reviews_DESC"):
                self.assertIn(x, urls[-1])
            APP.shop_list("gog", 2, "", "trending", {"genres": ["action"], "tags": ["dark"], "price": ["discounted=eq:true"]})
            for x in ("genres=in:action", "tags=in:dark", "discounted=eq:true", "page=2"):
                self.assertIn(x, urls[-1])
            APP.shop_list("itch", 1, "", "newest", {"النوع": ["genre-rpg"], "tags": ["tag-horror", "tag-4x"]})
            self.assertIn("/games/newest/genre-rpg/tag-horror/tag-4x?page=1", urls[-1])
        finally:
            for k, f in saved.items():
                setattr(APP, k, f)

    def test_front(self):
        """واجهة المتجر: صفوف مختلفة من قوائمه نفسها، وصف تعذر جلبه لا يمنع البقية."""
        saved = {n: getattr(APP, n) for n in ("_http_text", "steam_list", "itch_list", "gog_list")}
        mk = lambda s, i, **k: dict({"key": "%s:%s" % (s, i), "shop": s, "id": str(i), "title": "G%s" % i, "image": "u%s" % i,  # noqa: E731
                                     "price": "$5", "off": "", "works": ["windows"], "short": "tale", "engine": ""}, **k)
        art = {"response": {"store_items": [{"appid": i, "basic_info": {"short_description": "وصف &amp; %d" % i}, "assets": {
            "asset_url_format": "steam/apps/%d/${FILENAME}?t=9" % i, "header": "h.jpg", "library_capsule": "c.jpg",
            **({} if i == 2 else {"library_hero": "ab/hero.jpg"})}} for i in range(1, 60)]}}

        def steam(page, search, sort, tags, os_, price):
            if price:
                return [mk("steam", i, off="-50%" if i != 3 else "") for i in range(1, 10)], True
            if sort == "new":
                raise OSError("down")
            return [mk("steam", i) for i in range(1, 30)], True
        try:
            APP.steam_list, APP._http_text = steam, lambda u, timeout=0: json.dumps(art)
            r = {s["id"]: s for s in APP.shop_front("steam")}
            self.assertEqual(list(r), ["hero", "deals", "top"])  # «الجديد» تعذر جلبه
            self.assertEqual([g["id"] for g in r["hero"]["games"]], ["1", "4", "5", "6"])  # 2 بلا صورة عريضة، و3 بلا خصم
            self.assertEqual([g["id"] for g in r["deals"]["games"]], ["2", "7", "8"])  # لا تتكرر لعبة بارزة في العروض
            self.assertEqual([g["id"] for g in r["top"]["games"]], [str(i) for i in range(1, 9)])  # بترتيب المتجر
            g = r["hero"]["games"][0]
            self.assertEqual((g["hero"], g["short"]), (APP.STEAM_ART + "steam/apps/1/ab/hero.jpg?t=9", "وصف & 1"))
            self.assertEqual(r["top"]["games"][0]["image"], APP.STEAM_ART + "steam/apps/1/h.jpg?t=9")
            self.assertEqual((r["deals"]["sort"], r["deals"]["sel"]), ("top", {"price": ["specials=1"]}))

            def broken(u, timeout=0):
                raise OSError("no art")
            APP._http_text = broken  # بلا الصور الكبيرة: الواجهة تبقى بصور القائمة
            self.assertEqual(APP.shop_front("steam")[0]["games"][0]["image"], "u1")
            APP.steam_list = lambda *a: broken("")
            self.assertRaises(OSError, APP.shop_front, "steam")

            def itch(page, search, sort, parts):
                p = parts[0]
                if p == "on-sale":
                    return [mk("itch", 90, off="-20%"), mk("itch", 91, price="", off="-50%")], True
                n = {"made-with-renpy": 10, "made-with-godot": 20, "made-with-rpg-maker": 30, "made-with-unity": 40}[p]
                return [mk("itch", n, price="", title="Adult tale"), mk("itch", n + 1, price=""), mk("itch", n + 2, price=""),
                        mk("itch", n + 3, price="", works=[])], True
            APP.itch_list = itch
            r = {s["id"]: s["games"] for s in APP.shop_front("itch")}
            self.assertEqual([(g["id"], g["engine"]) for g in r["pick"]], [("11", "Ren'Py"), ("21", "Godot"), ("31", "RPG Maker")])
            self.assertTrue(all(APP.shop_engine_ok(g) for g in r["pick"] + r["free"]))
            self.assertEqual([g["id"] for g in r["free"]], ["41", "12", "22", "32", "42"])
            self.assertEqual([g["id"] for g in r["deals"]], ["90"])  # خصم على لعبة مجانية ليس عرضاً
        finally:
            for k, f in saved.items():
                setattr(APP, k, f)

    def test_front_f95(self):
        """F95zone بلا أسعار: البارزة الأعلى تقييماً مما تحدّث حديثاً ومحركه مدعوم، ثم صفوفه بترتيب الموقع."""
        row = lambda i, rate, eng=7: {"thread_id": i, "title": "G%d" % i, "creator": "Dev", "version": "v%d" % i, "prefixes": [eng],  # noqa: E731
                                      "tags": [], "rating": rate, "cover": "//c/%d.png" % i, "date": "3 hrs"}
        calls = []

        def q(page=1, search="", sort="date", prefixes=(), tags=(), rows=30):
            calls.append((sort, page))
            if sort == "likes":
                raise OSError("down")
            if sort == "rating":
                return [row(900 + i, 5) for i in range(30)], 9
            return [row(page * 100 + i, 3 + i % 3 / 2, 7) for i in range(9)] + [row(page * 100 + 50, 5, 9)], 9
        with mock.patch.multiple(APP, f95_query=q, _f95_cookie=lambda: "x",
                                 f95_meta=lambda: {"prefixes": {"7": "Ren'Py", "9": "Flash"}, "tags": {}}):
            r = {s["id"]: s for s in APP.shop_front("f95")}
        self.assertEqual(list(r), ["hero", "new", "top"])  # «الأكثر إعجاباً» تعذر جلبه، والبقية تظهر
        self.assertEqual(sorted(calls), [("date", 1), ("date", 2), ("likes", 1), ("rating", 1)])
        self.assertEqual([g["id"] for g in r["hero"]["games"]], ["102", "105", "108", "202"])  # Flash أعلى تقييماً ولا نعرّبه
        self.assertEqual([g["id"] for g in r["new"]["games"]], [str(100 + i) for i in range(8)])
        self.assertIn("Dev", r["hero"]["games"][0]["short"])
        self.assertEqual((r["top"]["sort"], r["top"]["sel"]), ("rating", {}))
        with mock.patch.object(APP, "_f95_cookie", lambda: ""):
            self.assertRaises(APP.F95LoginNeeded, APP.shop_front, "f95")

    def test_front_prices(self):
        """السعر قبل الخصم وصور GOG العريضة والطولية تصل الواجهة."""
        g = APP.gog_item({"id": 1, "coverVertical": "https://i/v.jpg", "galaxyBackgroundImage": "//i/b.jpg",
                          "price": {"final": "$4.99", "base": "$9.99", "discount": "-50%", "finalMoney": {"amount": "4.99"}}})
        self.assertEqual((g["base"], g["tall"], g["hero"]), ("$9.99", "https://i/v.jpg", "https://i/b.jpg"))
        s = APP.steam_rows('<a data-ds-appid="7" class="search_result_row"><span class="title">T</span><div class="discount_pct">-50%</div>'
                           '<div class="discount_original_price">$20</div><div class="discount_final_price">$10</div></a>')[0]
        self.assertEqual((s["base"], s["price"], s["off"]), ("$20", "$10", "-50%"))
        i = APP.itch_cells('<div class="game_cell" data-game_id="5"><a class="title game_link" href="https://d.itch.io/two">Two</a>'
                           '<div class="price_value">$7.49</div><div class="sale_tag">-50%</div></div>')[0]
        self.assertEqual((i["price"], i["off"]), ("$7.49", "-50%"))

    def test_in_library(self):
        idx = APP.shop_lib_index([{"name": "a", "page_url": "https://f95zone.to/threads/a-b.12/"},
                                {"name": "b", "page_url": "https://Dev.itch.io/lantern/"}])
        self.assertEqual(APP.shop_lib_entry({"shop": "f95", "key": "f95:12", "url": ""}, idx)["name"], "a")
        self.assertEqual(APP.shop_lib_entry({"shop": "itch", "key": "itch:55", "url": "https://dev.itch.io/lantern"}, idx)["name"], "b")
        self.assertIsNone(APP.shop_lib_entry({"shop": "f95", "key": "f95:1", "url": ""}, idx))


class QuitDoesNotDrainPools(unittest.TestCase):
    """5.140.0: البرنامج بقي «يعمل في الخلفية» دقائق بعد التحديث: بايثون عند الخروج ينتظر كل ما في طوابير
    ThreadPoolExecutor (أغلفة مئات الألعاب). الإغلاق يلغي ما لم يبدأ، ومهلة أخيرة تُنهي العملية."""

    def test_exit_skips_queued_work(self):
        code = ("import sys,time; sys.path.insert(0,%r); import harness as H; H.fresh_home(); A=H.load_app(); "
                "from concurrent.futures import ThreadPoolExecutor; p=ThreadPoolExecutor(1); "
                "[p.submit(time.sleep,0.3) for _ in range(40)]; A._quit_fast(0, grace=30)")
        code = code % os.path.dirname(os.path.abspath(__file__))
        t0 = time.time()
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertLess(time.time() - t0 - 0, 8)

    def test_grace_ends_stuck_thread(self):
        code = ("import sys,threading,time; sys.path.insert(0,%r); import harness as H; H.fresh_home(); A=H.load_app(); "
                "threading.Thread(target=time.sleep, args=(60,)).start(); A._quit_fast(3, grace=1)")
        code = code % os.path.dirname(os.path.abspath(__file__))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 3, r.stderr[-800:])

    def test_exit_survives_dead_weak_proxy(self):
        """المرور على كائنات الذاكرة يصادف وكيلاً ضعيفاً مات صاحبه: isinstance عليه خطأ، فيظهر «حدث خطأ» عند الإغلاق."""
        code = ("import sys,weakref; sys.path.insert(0,%r); import harness as H; H.fresh_home(); A=H.load_app();\n"
                "class T: pass\n"
                "t=T(); p=weakref.proxy(t); del t\n"
                "A._exit_after_gui(A._quit_fast(4))")
        code = code % os.path.dirname(os.path.abspath(__file__))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 4, r.stderr[-800:])

    def test_exit_does_not_wait_for_interpreter_teardown(self):
        """جهاز المستخدم 5.152.0 ← 5.152.2: بعد التحديث فُتح الإصدار الجديد وبقي القديم مفتوحاً معه. النافذة أُغلقت
        (CLEAN_EXIT في السجل) لكن العملية علقت في تفكيك بايثون، وهناك لا تعمل مهلة _quit_fast: خيطها الخفي يتوقف مع
        بدء التفكيك. الخروج بعد الواجهة ينهي العملية نفسه ولا يمر بالتفكيك."""
        code = ("import sys,time; sys.path.insert(0,%r); import harness as H; H.fresh_home(); A=H.load_app();\n"
                "class Slow:\n    def __del__(self): time.sleep(25)\n"
                "sys.modules['zz_slow'] = type(sys)('zz_slow'); sys.modules['zz_slow'].x = Slow()\n"
                "A._quit_fast(0, grace=1); A._exit_after_gui(5)")
        code = code % os.path.dirname(os.path.abspath(__file__))
        t0 = time.time()
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 5, r.stderr[-800:])
        self.assertLess(time.time() - t0, 10)

    def test_exit_after_gui_gives_running_work_its_grace(self):
        code = ("import sys,threading,time; sys.path.insert(0,%r); import harness as H; H.fresh_home(); A=H.load_app();\n"
                "threading.Thread(target=lambda: (time.sleep(0.5), print('saved', flush=True))).start()\n"
                "threading.Thread(target=time.sleep, args=(60,)).start(); A._exit_after_gui(0, grace=2)")
        code = code % os.path.dirname(os.path.abspath(__file__))
        t0 = time.time()
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
        self.assertIn("saved", r.stdout)  # عمل قصير جارٍ يكتمل
        self.assertLess(time.time() - t0, 10)  # والعالق لا يُنتظر
        self.assertIn("_exit_after_gui(rc)", open(os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "update", "launch.py"), encoding="utf-8").read())


class GameTermsBeforeTranslator(unittest.TestCase):
    """5.140.0 (FINAL FANTASY): Google يترجم كلمة القائمة وحدها بمعناها العام: MP «النائب»، Party «حفلة»،
    α «ألفا»، و«Scenerio» (خطأ إملائي في اللعبة) «سينريو». مصطلحات الألعاب ثابتة قبل أي مترجم."""

    def tr(self, texts, provider="google"):
        out, errs = APP.Translator(provider, source_lang="en").translate(texts)
        self.assertEqual(errs, [])
        return out

    def test_menu_words(self):
        o = self.tr(["Party", "Monster", "Equip", "Scenario", "Magic", "Status"])
        self.assertEqual(o["Party"], "الفريق")
        self.assertEqual(o["Monster"], "الوحش")
        self.assertEqual(o["Scenario"], "القصة")

    def test_stat_abbreviations_stay(self):
        o = self.tr(["MP", "HP", "LV", "EXP", "ATK"])
        for k in ("MP", "HP", "LV", "EXP", "ATK"):
            self.assertEqual(o[k], k)

    def test_abbreviation_inside_sentence_stays(self):
        o = self.tr(["Restores 50 MP to one ally."])
        self.assertIn("MP", o["Restores 50 MP to one ally."])

    def test_symbol_stays(self):
        o = self.tr(["α", "β"])
        self.assertEqual(o["α"], "α")  # لا يُرسل للمترجم أصلاً
        self.assertEqual(o["β"], "β")

    def test_typo_matches_term(self):
        self.assertEqual(self.tr(["Scenerio"])["Scenerio"], "القصة")

    def test_case_and_spaces(self):
        o = self.tr(["PARTY", " party "])
        self.assertEqual(o["PARTY"], "الفريق")
        self.assertEqual(o[" party "], " الفريق ")

    def test_user_glossary_wins(self):
        out, _ = APP.Translator("google", source_lang="en", glossary=[("Party", "المجموعة")]).translate(["Party"])
        self.assertEqual(out["Party"], "المجموعة")

    def test_short_typo_not_fuzzed(self):
        # كلمة قصيرة قريبة من مصطلح (Save/Wave) لا تُعامل كخطأ إملائي
        self.assertNotEqual(self.tr(["Wave"])["Wave"], "حفظ")


class ShortUiToLocalModel(unittest.TestCase):
    """5.140.0: Google لا يقبل سياقاً (جرّبنا «Menu: Party» فصارت «القائمة: الحفلة»). إن كان على الجهاز نموذج محلي
    (Ollama) تذهب له كلمات القوائم القصيرة متجاورة فيفهم أنها من لعبة، والجمل تبقى لـ Google السريع."""

    def setUp(self):
        self.sent = []
        self.o_model, self.o_llm = APP._local_ctx_model, APP.Translator._llm
        APP.Translator._llm = lambda tr, masked: (self.sent.append((tr.provider, list(masked))),
                                                  ["محلي " + m for m in masked])[1]

    def tearDown(self):
        APP._local_ctx_model, APP.Translator._llm = self.o_model, self.o_llm

    def test_short_labels_go_local(self):
        APP._local_ctx_model = lambda: "gemma3:4b"
        out, errs = APP.Translator("google", source_lang="en").translate(["Phoenix Down", "Wind Crystal",
                                                                          "The castle gates are closed tonight."])
        self.assertEqual(errs, [])
        self.assertTrue(out["Phoenix Down"].startswith("محلي"))
        self.assertFalse(out["The castle gates are closed tonight."].startswith("محلي"))
        self.assertEqual(self.sent[0][0], "ollama")

    def test_local_model_is_not_started_while_playing(self):
        """جهاز المستخدم (DRAGON QUEST VII): النموذج المحلي أخذ 4 غ.ب من الذاكرة بجانب اللعبة، وانتظرته بقية الشاشة."""
        asked = []
        APP._local_ctx_model = lambda: (asked.append(1), "gemma3:4b")[1]
        srv = APP.LiveServer(lambda: APP.Translator("google", source_lang="en"))
        with mock.patch.object(APP, "live_memory_add", lambda m: None):
            self.assertTrue(APP.has_arabic(srv.translate("Phoenix Down Shard", "none")))
        self.assertEqual((asked, self.sent), ([], []))
        APP.Translator("google", source_lang="en").translate(["Wind Crystal Shard"])  # التعريب قبل اللعب: كما كان
        self.assertEqual(len(asked), 1)

    def test_local_model_leaves_when_a_game_starts(self):
        """جهاز مؤيد (8 غ.ب): التحسين شغّل النموذج بعد إغلاق اللعبة، وبقي في الذاكرة حين فُتحت من جديد."""
        sent = []
        with mock.patch.object(APP, "_http", lambda url, body=None, **k: sent.append((url, body)) or {}):
            APP._local_ctx_model = lambda: "gemma3:4b"
            llm = APP.Translator._llm

            def starts(tr, masked):
                APP.PLAYING[0] = lambda: True  # بدأت لعبة أثناء الطلب الأول
                return llm(tr, masked)
            APP.Translator._llm = starts
            try:
                APP.Translator("google", source_lang="en").translate(["Moon %s Key" % w for w in "ABCDEFGHIJKLMNOPQRSTUVWX"])
                self.assertEqual(len([p for p, _m in self.sent if p == "ollama"]), 1)  # لا دفعة ثانية
                self.assertEqual([(u.rsplit("/", 1)[1], b) for u, b in sent], [("generate", {"model": "gemma3:4b", "keep_alive": 0})])
                n = len(self.sent)
                APP.Translator("google", source_lang="en").translate(["Wind Crystal Shard"])
                self.assertEqual(len(self.sent), n)
            finally:
                APP.PLAYING[0] = lambda: False
            self.assertFalse(APP.local_model_rest())  # خرج مرة، ولا يُطلب ثانية

    def test_local_labels_report_progress(self):
        """النموذج المحلي يأخذ دقائق لمئات الكلمات القصيرة، وكان الشريط بلا نسبة حتى ينتهي."""
        APP._local_ctx_model = lambda: "gemma3:4b"
        words = ["Blue %s Key" % w for w in ("Iron", "Gold", "Wood", "Stone", "Glass", "Bone", "Silk", "Salt", "Rust",
                                             "Moon", "Sun", "Star", "Rain", "Snow", "Wind", "Fire")]
        long = ["The castle gates are closed tonight, number %s." % w for w in ("one", "two", "three", "four")]
        seen, at = [], []
        llm = APP.Translator._llm
        APP.Translator._llm = lambda tr, masked: (at.append(len(seen)), llm(tr, masked))[1]
        out, errs = APP.Translator("google", source_lang="en").translate(words + long, lambda d, n: seen.append((d, n)))
        self.assertEqual(errs, [])
        self.assertGreater(len(at), 1)
        self.assertGreater(at[1], 0, "لا نسبة قبل الدفعة المحلية الثانية")
        self.assertEqual({n for _d, n in seen}, {20})
        self.assertEqual([d for d, _n in seen], sorted(d for d, _n in seen), "النسبة لا ترجع للخلف")
        self.assertEqual(seen[-1], (20, 20))

    def test_local_nonsense_for_a_label_is_not_kept(self):
        """Best Mom: النموذج المحلي أعاد للأسماء جملاً وكلمة واحدة لاسمين (Ava ← «أنتَ مُحَقّقٌ.»، Ed و Jasper ← «أمي»)،
        فحُفظت وصارت كل الشخصيات «أمي». ما لا يصلح ترجمةً لعنوان قصير يُترك لـ Google."""
        APP._local_ctx_model = lambda: "gemma3:4b"
        bad = {"Ava": "أنتَ مُحَقّقٌ.", "Tyler": "أخبرني.", "Ed": "أمي", "Jasper": "أمي", "Bella": "Bella",
               "Wind Crystal": "بلورة الريح", "Old Key": "هذا مفتاح قديم جداً وجدته في القبو"}
        APP.Translator._llm = lambda tr, masked: [bad[m] for m in masked]
        out, errs = APP.Translator("google", source_lang="en").translate(list(bad))
        self.assertEqual(errs, [])
        self.assertEqual(out["Wind Crystal"], "بلورة الريح")
        for k in ("Ava", "Tyler", "Ed", "Jasper", "Bella", "Old Key"):
            self.assertNotEqual(out.get(k), bad[k], k)

    def test_label_translation_shape(self):
        ok = APP.short_label_tr_ok
        self.assertTrue(ok("Party", "الفريق") and ok("Phoenix Down", "ريشة العنقاء") and ok("Save", "حفظ اللعبة"))
        self.assertFalse(ok("Ava", "أنتَ مُحَقّقٌ.") or ok("Tyler", "أخبرني.") or ok("Ed", "واحد اثنان ثلاثة أربعة"))
        self.assertTrue(ok("Are you sure?", "هل أنت متأكد؟") and ok("He left quietly.", "غادر بهدوء."))  # ليست عناوين

    def test_saved_wrong_labels_are_translated_again_once(self):
        """تقرير Best Mom: اختياران مختلفان («Check your tits» و«Check your ass») بترجمة واحدة محفوظة من قبل.
        الترجمة المحفوظة لا تُصحَّح بإصلاح المترجم وحده: عنوانان يختلفان في كلمة ولهما ترجمة واحدة، أو عنوان صار
        جملة، يُترجمان من جديد مرة واحدة. المترادفات (ترتيب آخر للكلمات، تصريف) لا تُمس، ولا ما صحّحه اللاعب بيده."""
        mem = {"Check your tits": "تفحص مؤخرتك", "Check your ass": "تفحص مؤخرتك", "Ava": "أنتَ مُحَقّقٌ.",
               "Leave open the door": "اترك الباب مفتوحا", "Leave the door open": "اترك الباب مفتوحا",
               "Skip": "تخطي", "Skipping": "تخطي", "Peek": "إلقاء نظرة", "Peek in": "إلقاء نظرة",
               "Back": "رجوع", "Return": "رجوع", "He checked your work.": "تفحص مؤخرتك",
               '"Yeah."': '"صحيح."', '"That\'s right."': '"صحيح."', "(Definitely...!)": "(بالتأكيد...!)"}
        self.assertEqual(sorted(APP.label_redo(mem)), ["Ava", "Check your ass", "Check your tits"])
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        proj = APP.Project()
        proj.files = [{"path": root, "root": root, "handler": None, "entries": [(str(i), k) for i, k in enumerate(mem)]}]
        proj.memory = dict(mem)
        self.assertEqual(sorted(proj.missing()), ["Ava", "Check your ass", "Check your tits"])
        APP.manual_mark(root, {"Check your ass": "تفحص مؤخرتك"})  # اللاعب كتبها بيده: تبقى
        self.assertEqual(sorted(proj.missing()), ["Ava", "Check your tits"])
        APP._local_ctx_model = lambda: ""

        class CB(object):
            stop = threading.Event()
            status = log = staticmethod(lambda *a: None)
            progress = staticmethod(lambda *a: None)
        with mock.patch.object(APP.Translator, "_google", lambda tr, q: "\n".join("جديد " + x for x in q.split("\n"))):
            APP.translate_project(proj, {"provider": "google"}, CB(), draft_root=root)
        self.assertEqual(proj.memory["Check your tits"], "جديد Check your tits")
        self.assertEqual(proj.memory["Check your ass"], "تفحص مؤخرتك")
        self.assertEqual(proj.missing(), [])
        proj.memory["Check your tits"] = "تفحص مؤخرتك"  # عادت كما كانت بعد إعادة الترجمة: مترادفان فعلاً، لا نكرر
        APP.label_checked_add([("Check your tits", "تفحص مؤخرتك")])
        self.assertEqual(proj.missing(), [])

    def test_no_local_model_stays_google(self):
        APP._local_ctx_model = lambda: ""
        out, _ = APP.Translator("google", source_lang="en").translate(["Phoenix Down"])
        self.assertFalse(out["Phoenix Down"].startswith("محلي"))
        self.assertEqual(self.sent, [])

    def test_local_failure_falls_back(self):
        APP._local_ctx_model = lambda: "gemma3:4b"
        APP.Translator._llm = lambda tr, masked: (_ for _ in ()).throw(RuntimeError("down"))
        out, errs = APP.Translator("google", source_lang="en").translate(["Phoenix Down"])
        self.assertEqual(errs, [])
        self.assertTrue(H.has_arabic(out["Phoenix Down"]))


class RedistMismatch(unittest.TestCase):
    """5.140.0 (Niplheim's Hunter): «ملف DirectX (أبريل 2006) لا يطابق نسخة Microsoft» في نافذة تحجب اللعبة،
    وتحميل 55 ميغابايت من جديد لكل لعبة. نجرّب نسخة الأرشيف الخام (id_)، ونسجّل دليلاً، ونتذكر الفشل يوماً."""

    def setUp(self):
        self.good = b"MZ" + b"g" * 100
        import hashlib
        self.entry = dict(APP.WINE_REDIST["apr2006"], sha256=hashlib.sha256(self.good).hexdigest())
        self.o_entry, self.o_dl = APP.WINE_REDIST["apr2006"], APP.download
        APP.WINE_REDIST["apr2006"] = self.entry
        self.urls = []
        d = os.path.join(APP.CACHE_DIR, "downloads", "wine-redist")
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(os.path.join(APP.CACHE_DIR, "logs"), exist_ok=True)

    def tearDown(self):
        APP.WINE_REDIST["apr2006"], APP.download = self.o_entry, self.o_dl

    def fake(self, good_if):
        def dl(url, dest, progress=None, *a, **k):
            self.urls.append(url)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, "wb").write(self.good if good_if(url) else b"<html>x</html>")
        APP.download = dl

    def test_raw_archive_first(self):
        self.fake(lambda u: "id_/" in u)
        p = APP._wine_redist_file("apr2006", step=lambda m: None)
        self.assertEqual(open(p, "rb").read(), self.good)
        self.assertIn("id_/", self.urls[0])

    def test_failure_remembered_and_logged(self):
        self.fake(lambda u: False)
        with self.assertRaises(RuntimeError):
            APP._wine_redist_file("apr2006", step=lambda m: None)
        n = len(self.urls)
        self.assertEqual(n, 1)  # الرابط الخام وحده: بلا id_ يعطي الأرشيف ملفاً لا يطابق
        with self.assertRaises(RuntimeError):
            APP._wine_redist_file("apr2006", step=lambda m: None)
        self.assertEqual(len(self.urls), n)  # لا تحميل ثانٍ خلال اليوم
        log = open(os.path.join(APP.CACHE_DIR, "logs", "wine_redist.log"), encoding="utf-8").read()
        self.assertIn("size=", log)

    def test_cached_good_file_used(self):
        self.fake(lambda u: True)
        APP._wine_redist_file("apr2006", step=lambda m: None)
        APP._wine_redist_file("apr2006", step=lambda m: None)
        self.assertEqual(len(self.urls), 1)


class SteamEulaInOurApp(unittest.TestCase):
    """5.140.1 (FINAL FANTASY): نافذة اتفاقية Square Enix ظهرت داخل ستيم لويندوز. نقرأ الاتفاقيات من ذاكرة ستيم
    ونعرضها في برنامجنا، وموافقة اللاعب تُكتب في إعدادات حسابه كما يكتبها ستيم ("1173770_eula_0" "2")."""

    def setUp(self):
        self.d = APP.steamwin_dir()
        shutil.rmtree(self.d, ignore_errors=True)
        os.makedirs(os.path.join(self.d, "appcache", "appinfo"))
        os.makedirs(os.path.join(self.d, "config"))
        os.makedirs(os.path.join(self.d, "userdata", "177858011", "config"))
        with open(os.path.join(self.d, "config", "loginusers.vdf"), "w") as f:
            f.write('"users"\n{\n\t"76561198138123739"\n\t{\n\t\t"RememberPassword"\t\t"1"\n\t\t"MostRecent"\t\t"1"\n\t}\n}\n')
        # من appinfo_c9.vdf الحقيقي على جهاز المستخدم: المفاتيح أرقام في جدول نصوص، والقيم نص (01) أو رقم (02)
        blob = (b"\x00\x0b\x00\x00\x00\x01\r\x00\x00\x001173770_eula_0\x00\x01\x03\x00\x00\x00FINAL FANTASY EULA\x00"
                b"\x01\x0c\x00\x00\x00https://store.steampowered.com//eula/1173770_eula_0\x00\x02\x94\x00\x00\x00"
                b"\x02\x00\x00\x00\x08\x08")
        with open(os.path.join(self.d, "appcache", "appinfo", "appinfo_c9.vdf"), "wb") as f:
            f.write(b"*DV\x07" + b"\x00" * 40 + blob + b"\x00" * 20)
        self.lc = os.path.join(self.d, "userdata", "177858011", "config", "localconfig.vdf")
        self.o_run, self.o_shut = APP.steamwin_running, APP.steamwin_shutdown
        APP.steamwin_running = lambda: False
        APP.steamwin_shutdown = lambda: None

    def tearDown(self):
        APP.steamwin_running, APP.steamwin_shutdown = self.o_run, self.o_shut

    def conf(self, apps):
        with open(self.lc, "w") as f:
            f.write('"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
                    '\t\t\t\t"apps"\n\t\t\t\t{\n' + apps + '\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n')

    def test_reads_eula(self):
        e = APP.steamwin_eulas(1173770)
        self.assertEqual(e, [{"id": "1173770_eula_0", "name": "FINAL FANTASY EULA",
                              "url": "https://store.steampowered.com//eula/1173770_eula_0", "version": "2"}])
        self.assertEqual(APP.steamwin_eulas(999), [])

    def test_accept_existing_block(self):
        self.conf('\t\t\t\t\t"1173770"\n\t\t\t\t\t{\n\t\t\t\t\t\t"Playtime"\t\t"3"\n\t\t\t\t\t}\n')
        pend = APP.steamwin_eula_pending(1173770)
        self.assertEqual(len(pend), 1)
        APP.steamwin_eula_accept(1173770, pend)
        self.assertEqual(APP.steamwin_eula_pending(1173770), [])
        d = APP.vdf_load(open(self.lc).read())
        app = d["UserLocalConfigStore"]["Software"]["Valve"]["Steam"]["apps"]["1173770"]
        self.assertEqual(app, {"1173770_eula_0": "2", "Playtime": "3"})

    def test_accept_new_block_and_upgrade(self):
        self.conf('\t\t\t\t\t"220"\n\t\t\t\t\t{\n\t\t\t\t\t\t"Playtime"\t\t"1"\n\t\t\t\t\t}\n')
        APP.steamwin_eula_accept(1173770, APP.steamwin_eula_pending(1173770))
        apps = APP.vdf_load(open(self.lc).read())["UserLocalConfigStore"]["Software"]["Valve"]["Steam"]["apps"]
        self.assertEqual(apps["1173770"], {"1173770_eula_0": "2"})
        self.assertEqual(apps["220"], {"Playtime": "1"})
        # إصدار أقدم موافق عليه: الإصدار الجديد يُطلب ثم يُستبدل
        txt = open(self.lc).read().replace('"1173770_eula_0"\t\t"2"', '"1173770_eula_0"\t\t"1"')
        open(self.lc, "w").write(txt)
        self.assertEqual(len(APP.steamwin_eula_pending(1173770)), 1)
        APP.steamwin_eula_accept(1173770, APP.steamwin_eula_pending(1173770))
        self.assertEqual(open(self.lc).read().count("1173770_eula_0"), 1)

    def test_steam_closed_before_write(self):
        self.conf("")
        calls = []
        APP.steamwin_running = lambda: True
        APP.steamwin_shutdown = lambda: calls.append(1)
        APP.steamwin_eula_accept(1173770, APP.steamwin_eula_pending(1173770))
        self.assertEqual(calls, [1])

    def test_eula_html_extracts_content(self):
        page = ('<html><div id="eula_main"><div class="block_content" id="eula_content">The following <b>Terms</b>'
                '<div>inner</div><script>x()</script></div><div>footer</div></div></html>').encode()
        o = APP._http_raw
        APP._http_raw = lambda url, *a, **k: page
        try:
            h = APP.steamwin_eula_html("https://store.steampowered.com//eula/1173770_eula_0")
        finally:
            APP._http_raw = o
        self.assertIn("<b>Terms</b>", h)
        self.assertIn("inner", h)
        self.assertNotIn("footer", h)
        self.assertNotIn("x()", h)


class LaunchPlanPure(unittest.TestCase):
    """5.141.0: قرار التشغيل (plan_launch) منفصل عن التنفيذ (start_plan): الخطة لا تشغّل ولا تثبّت شيئاً."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="plan-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_plan_has_no_side_effects(self):
        rp = H.copy_fixture("renpy_mini", self.tmp)
        mv = H.copy_fixture("rpgmv_mini", self.tmp)
        win = os.path.join(self.tmp, "Win Game")
        os.makedirs(win)
        WinePackages.pe(os.path.join(win, "fake.exe"), ["kernel32.dll"], x64=True)
        boom = mock.Mock(side_effect=AssertionError("plan_launch شغّل عملية"))
        with mock.patch("subprocess.Popen", boom), mock.patch.object(APP.sys, "platform", "darwin"), \
                mock.patch.object(APP, "builtin_ready", lambda: None):
            kinds = [APP.plan_launch({"path": r})["kind"] for r in (rp, mv, win)]
        self.assertEqual(kinds[2], "win")  # ألعاب التجهيزات بلا ملف تشغيل هنا: خطة فيها خطأ، لا عملية
        boom.assert_not_called()

    def test_windows_needs_builtin(self):
        win = os.path.join(self.tmp, "Win Game")
        os.makedirs(win)
        WinePackages.pe(os.path.join(win, "fake.exe"), ["kernel32.dll"], x64=True)
        with mock.patch.object(APP.sys, "platform", "darwin"), mock.patch.object(APP, "builtin_ready", lambda: None):
            plan = APP.plan_launch({"path": win, "runner": "builtin"})
        self.assertEqual(plan["needs"], ["NEED_BUILTIN"])
        self.assertIsNone(plan["error"])

    def test_no_launch_target(self):
        plan = APP.plan_launch({"path": self.tmp})
        self.assertTrue(plan["error"])
        self.assertEqual(plan["needs"], [])


class NeedsRegistry(unittest.TestCase):
    """5.141.0: كل ما ينقص قبل التشغيل له وصف واحد في LAUNCH_NEEDS (كان تفرّعاً من 20 حالة في play())."""

    def test_every_need_code_has_spec(self):
        src = open(os.path.join(H.REPO, "src", "launch", "plan.py"), encoding="utf-8").read()
        codes = set(re.findall(r'"(NEED_[A-Z_]+)', src))
        codes |= {APP.NEED_BUILTIN, APP.NEED_WINE_ALT, APP.NEED_STEAMWIN, APP.NEED_WINE_PACKAGES, APP.NEED_RUNNER}
        missing = [c for c in codes if c not in APP.LAUNCH_NEEDS]
        self.assertEqual(missing, [])
        for c, spec in APP.LAUNCH_NEEDS.items():
            self.assertTrue(spec.get("installer") or spec.get("ui"), c)

    def test_need_spec_arg(self):
        self.assertEqual(APP.need_spec("NEED_GODOT:4.2"), (APP.LAUNCH_NEEDS["NEED_GODOT"], "4.2"))
        self.assertEqual(APP.need_spec("NEED_BUILTIN"), (APP.LAUNCH_NEEDS["NEED_BUILTIN"], None))
        self.assertEqual(APP.need_spec("رسالة خطأ عادية"), (None, None))


class GameSessions(unittest.TestCase):
    """5.141.0: جلسة لعب واحدة (GameSession) لكل الألعاب: ما نشغّله نحن، وما يشغّله ستيم أو GameHub.
    وقت اللعب يُضاف مرة واحدة عند انتهائها، واللعبة التي ما زالت تعمل عند فتح البرنامج تُتبنّى بلا وقت مكرر."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sess-")
        APP.lib_update({"root": self.root, "engine": "unity", "label": "Unity"}, 0, 0)
        APP.lib_set(self.root, playtime=100)
        self.pids = [4242]
        self.o = APP.session_find_external
        APP.session_find_external = lambda r: list(self.pids)

    def tearDown(self):
        APP.session_find_external = self.o
        APP.lib_remove(self.root)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_external_session_playtime_once(self):
        s = APP.GameSession(self.root, kind="external", t0=time.time() - 60)
        self.assertTrue(s.alive())
        self.pids = []
        self.assertFalse(s.alive())
        APP.session_close(s)
        APP.session_close(s)  # مرة ثانية: لا وقت مضاعف
        pt = (APP.lib_get(self.root) or {}).get("playtime")
        self.assertGreaterEqual(pt, 159)
        self.assertLess(pt, 170)

    def test_reopen_adopts_running_external(self):
        got = APP.session_adopt([self.root])
        self.assertEqual(list(got), [self.root])
        self.assertEqual((APP.lib_get(self.root) or {}).get("playtime"), 100)  # لا وقت عند التبنّي
        self.assertLess(time.time() - got[self.root].t0, 5)  # الوقت يُحسب من لحظة التبنّي فقط

    def test_proc_session(self):
        proc = mock.Mock()
        proc.poll.return_value = None
        s = APP.GameSession(self.root, proc=proc)
        self.assertEqual(s.kind, "proc")
        self.assertTrue(s.alive())
        proc.poll.return_value = 0
        self.assertFalse(s.alive())


class LaunchProfile(unittest.TestCase):
    """5.141.0: ملف تشغيل لكل لعبة: الافتراضي ثم ما اختاره البرنامج (auto) ثم ما غيّره اللاعب (user)."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="prof-")
        APP.lib_update({"root": self.root, "engine": "unity", "label": "Unity"}, 0, 0)

    def tearDown(self):
        APP.lib_remove(self.root)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_defaults(self):
        self.assertEqual(APP.launch_profile({"path": self.root}), APP.LAUNCH_DEFAULTS)
        self.assertEqual(APP.LAUNCH_DEFAULTS["graphics"], "auto")

    def test_user_overrides_auto(self):
        APP.launch_set(self.root, "auto", graphics="dxmt")
        APP.launch_set(self.root, "user", graphics="dxvk")
        self.assertEqual(APP.launch_profile(APP.lib_get(self.root))["graphics"], "dxvk")

    def test_user_auto_clears(self):
        APP.launch_set(self.root, "auto", graphics="dxmt")
        APP.launch_set(self.root, "user", graphics="dxvk")
        APP.launch_set(self.root, "user", graphics="auto")
        e = APP.lib_get(self.root)
        self.assertNotIn("graphics", e["launch_props"]["user"])
        self.assertEqual(APP.launch_profile(e)["graphics"], "dxmt")

    def test_legacy_keys(self):
        e = {"path": self.root, "wine_alt": True}
        self.assertEqual(APP.launch_profile(e)["wine"], "alt")
        self.assertNotIn("launch_props", e)

    def test_old_launch_string_untouched(self):
        # "launch": "direct" (تشغيل مباشر بلا ستيم) مفتاح قديم بمعنى آخر: لا يُكسر
        self.assertEqual(APP.launch_profile({"path": self.root, "launch": "direct"}), APP.LAUNCH_DEFAULTS)

    def test_history_capped(self):
        for i in range(12):
            APP.launch_history_add(self.root, {"graphics": "dxvk", "ok": i % 2 == 0, "n": i})
        h = APP.lib_get(self.root)["launch_props"]["history"]
        self.assertEqual(len(h), 10)
        self.assertEqual(h[-1]["n"], 11)


class LaunchEnv(unittest.TestCase):
    """5.141.0: بيئة تشغيل ألعاب ويندوز تُبنى في مكان واحد (launch_env) من ملف التشغيل."""

    def _env(self, profile=None, dx="11", base=None):
        return APP.launch_env(profile or dict(APP.LAUNCH_DEFAULTS), dict(base or {}), dx, "/dxvk")

    def test_default_dx11_is_dxvk_as_today(self):
        env, ovr, copies = self._env(base={"WINEDLLOVERRIDES": "winhttp=n,b"})
        self.assertEqual(env["WINEDLLOVERRIDES"], "dxgi,d3d11,d3d10core=n,b;winhttp=n,b;winedbg.exe=d")
        self.assertEqual(env["DXVK_ASYNC"], "1")
        self.assertEqual(env["FNA_KEYBOARD_USE_SCANCODES"], "1")
        self.assertEqual(copies, [("/dxvk/x64/%s.dll" % n, "system32") for n in APP.DXVK_DLLS]
                         + [("/dxvk/x32/%s.dll" % n, "syswow64") for n in APP.DXVK_DLLS])

    def test_dx9_no_dxvk(self):
        env, ovr, copies = self._env(dx="9")
        self.assertEqual(copies, [])
        self.assertNotIn("dxgi", env.get("WINEDLLOVERRIDES", ""))
        self.assertNotIn("DXVK_ASYNC", env)

    def test_user_env_and_overrides_applied(self):
        prof = dict(APP.LAUNCH_DEFAULTS, env={"FOO": "1"}, dll_overrides={"xinput1_3": "n,b"})
        env, ovr, copies = self._env(prof)
        self.assertEqual(env["FOO"], "1")
        self.assertIn("xinput1_3=n,b", env["WINEDLLOVERRIDES"])

    def test_args_end_command(self):
        sh = APP.builtin_command("/w/wine", "/dx", "/g/G.exe", "/pre", "9", copy_dlls=[], args="-windowed -nosplash")[-1]
        self.assertTrue(sh.rstrip().endswith("'/g/G.exe' '-windowed' '-nosplash'"), sh)


class GraphicsStacks(unittest.TestCase):
    """5.141.0: طرق الرسوميات (DXVK وDXMT وVKD3D وD3DMetal وWineD3D) تُختار تلقائياً حسب DirectX اللعبة."""

    def setUp(self):
        self.gd = os.path.join(APP.CACHE_DIR, "graphics")
        shutil.rmtree(self.gd, ignore_errors=True)
        self.o = (APP._http_raw, APP.download, APP.builtin_ready)
        APP.builtin_ready = lambda: ("/w/bin/wine", "/dxvk")

    def tearDown(self):
        APP._http_raw, APP.download, APP.builtin_ready = self.o
        shutil.rmtree(self.gd, ignore_errors=True)

    def test_auto_order_by_dx(self):
        self.assertEqual(APP.graphics_auto_order("12"), ["d3dmetal", "vkd3d"])
        self.assertEqual(APP.graphics_auto_order("11"), ["dxvk", "dxmt", "d3dmetal", "wined3d"])
        self.assertEqual(APP.graphics_auto_order("9"), ["wined3d"])
        self.assertEqual(APP.graphics_auto_order(""), ["wined3d"])

    def test_d3dmetal_never_downloads(self):
        st = APP.GRAPHICS_STACKS["d3dmetal"]
        self.assertIsNone(st["url"])
        self.assertTrue(st["import"])

    def test_pick_uses_ready(self):
        self.assertEqual(APP.graphics_pick(dict(APP.LAUNCH_DEFAULTS), "11"), "dxvk")
        self.assertEqual(APP.graphics_pick(dict(APP.LAUNCH_DEFAULTS), "9"), "wined3d")

    def test_remembered_installable_stack_kept(self):
        self.assertEqual(APP.graphics_pick(dict(APP.LAUNCH_DEFAULTS, graphics="dxmt"), "11"), "dxmt")
        APP._graphics_failed("dxmt", "offline")  # فشل تنزيله اليوم: لا يُختار حتى لو تذكّره البرنامج
        self.assertEqual(APP.graphics_pick(dict(APP.LAUNCH_DEFAULTS, graphics="dxmt"), "11"), "dxvk")

    def test_pick_skips_unimported_d3dmetal(self):
        self.assertEqual(APP.graphics_pick(dict(APP.LAUNCH_DEFAULTS), "12"), "vkd3d")

    def test_user_choice_wins(self):
        self.assertEqual(APP.graphics_pick(dict(APP.LAUNCH_DEFAULTS, graphics="wined3d"), "11"), "wined3d")

    def test_install_rejects_bad_sha(self):
        def dl(url, dest, progress=None, *a, **k):
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, "wb").write(b"not the real file")
            return dest
        APP.download = dl
        with self.assertRaises(RuntimeError):
            APP.graphics_install("dxmt")
        self.assertIsNone(APP.graphics_ready("dxmt"))

    def test_install_dxmt_layout(self):
        import tarfile, io, hashlib
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as t:
            for sub in ("x86_64-windows", "i386-windows"):
                for n in ("d3d11", "dxgi", "d3d10core", "winemetal"):
                    data = b"MZ" + n.encode()
                    ti = tarfile.TarInfo("v0.81/%s/%s.dll" % (sub, n)); ti.size = len(data)
                    t.addfile(ti, io.BytesIO(data))
            ti = tarfile.TarInfo("v0.81/x86_64-unix/winemetal.so"); ti.size = 3
            t.addfile(ti, io.BytesIO(b"ELF"))
        raw = buf.getvalue()
        def dl(url, dest, progress=None, *a, **k):
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, "wb").write(raw)
            return dest
        APP.download = dl
        with mock.patch.dict(APP.GRAPHICS_STACKS["dxmt"], sha256=hashlib.sha256(raw).hexdigest()):
            d = APP.graphics_install("dxmt")
        self.assertEqual(APP.graphics_ready("dxmt"), d)
        self.assertTrue(os.path.isfile(os.path.join(d, "x64", "d3d11.dll")))
        self.assertTrue(os.path.isfile(os.path.join(d, "x32", "dxgi.dll")))
        self.assertTrue(os.path.isfile(os.path.join(d, "unix", "winemetal.so")))

    def test_dx12_plans_vkd3d(self):
        root = tempfile.mkdtemp(prefix="dx12-")
        try:
            WinePackages.pe(os.path.join(root, "G.exe"), ["d3d12.dll"], x64=True)
            with mock.patch.object(APP.sys, "platform", "darwin"), \
                    mock.patch.object(APP, "builtin_package_needs", lambda *a: []):
                plan = APP.plan_launch({"path": root, "runner": "builtin"})
            self.assertIsNone(plan["error"])  # كانت: «المشغّل المدمج يدعم حتى DirectX 11»
            self.assertEqual(plan["needs"], ["NEED_GRAPHICS:vkd3d"])
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_user_choice_missing_becomes_need(self):
        root = tempfile.mkdtemp(prefix="gfx-")
        try:
            WinePackages.pe(os.path.join(root, "G.exe"), ["d3d11.dll"], x64=True)
            e = {"path": root, "runner": "builtin", "launch_props": {"user": {"graphics": "dxmt"}}}
            with mock.patch.object(APP.sys, "platform", "darwin"), \
                    mock.patch.object(APP, "builtin_package_needs", lambda *a: []):
                plan = APP.plan_launch(e)
            self.assertEqual(plan["needs"], ["NEED_GRAPHICS:dxmt"])
            self.assertIn("NEED_GRAPHICS", APP.LAUNCH_NEEDS)
        finally:
            shutil.rmtree(root, ignore_errors=True)


class LaunchPerformance(unittest.TestCase):
    """5.141.0: Msync (حين يدعمه Wine)، وعدّاد الأداء، وحد الإطارات لكل طريقة رسوميات."""

    def _env(self, stack, wine="/w/bin/wine", **prof):
        return APP.launch_env(dict(APP.LAUNCH_DEFAULTS, **prof), {}, "11", "/s", stack, wine=wine)[0]

    def test_msync_only_when_supported(self):
        with mock.patch.object(APP, "wine_supports_msync", lambda w: True):
            self.assertEqual(self._env("dxvk").get("WINEMSYNC"), "1")
            self.assertNotIn("WINEMSYNC", self._env("dxvk", msync=False))
        with mock.patch.object(APP, "wine_supports_msync", lambda w: False):
            self.assertNotIn("WINEMSYNC", self._env("dxvk"))
            self.assertNotIn("WINEMSYNC", self._env("dxvk", msync=True))  # Wine لا يدعمه: لا نفرضه فيتعطل

    def test_wine_supports_msync_reads_ntdll(self):
        d = tempfile.mkdtemp(prefix="wine-")
        try:
            os.makedirs(os.path.join(d, "bin"))
            os.makedirs(os.path.join(d, "lib", "wine", "x86_64-unix"))
            open(os.path.join(d, "bin", "wine"), "w").close()
            nt = os.path.join(d, "lib", "wine", "x86_64-unix", "ntdll.so")
            open(nt, "wb").write(b"\x00junk\x00msync_init\x00")
            self.assertTrue(APP.wine_supports_msync(os.path.join(d, "bin", "wine")))
            open(nt, "wb").write(b"\x00nothing here\x00")
            APP._MSYNC_CACHE.clear()
            self.assertFalse(APP.wine_supports_msync(os.path.join(d, "bin", "wine")))
        finally:
            shutil.rmtree(d, ignore_errors=True)
            APP._MSYNC_CACHE.clear()

    def test_steam_wine_gets_msync(self):
        with mock.patch.object(APP, "steamwin_wine", lambda: "/ws/bin/wine"), \
                mock.patch.object(APP, "wine_supports_msync", lambda w: w == "/ws/bin/wine"):
            self.assertEqual(APP.steamwin_command(["-silent"])[1].get("WINEMSYNC"), "1")

    def test_hud_var_per_stack(self):
        self.assertEqual(self._env("dxvk", hud=True).get("DXVK_HUD"), "fps")
        self.assertEqual(self._env("dxmt", hud=True).get("MTL_HUD_ENABLED"), "1")
        self.assertNotIn("DXVK_HUD", self._env("dxvk"))

    def test_fps_limit(self):
        self.assertEqual(self._env("dxvk", fps_limit=60).get("DXVK_FRAME_RATE"), "60")
        self.assertIn("d3d11.preferredMaxFrameRate=30;", self._env("dxmt", fps_limit=30).get("DXMT_CONFIG", ""))
        self.assertNotIn("DXVK_FRAME_RATE", self._env("dxvk"))


class LaunchFallback(unittest.TestCase):
    """5.141.0: طريقة رسوميات فشلت مع لعبة: يجرّب البرنامج التالية وحده، ويتذكر ما نجح، ولا يغيّر اختيار اللاعب."""

    def sess(self, secs, log="", stack="dxmt"):
        proc = mock.Mock()
        proc.arabizer_graphics = stack
        return APP.GameSession("/g", proc=proc, t0=time.time() - secs, log=None)

    def test_quick_clean_exit_not_failure(self):
        self.assertIsNone(APP.launch_failed(self.sess(5), 0, "fixme:something\n", False))

    def test_user_quit_not_failure(self):
        self.assertIsNone(APP.launch_failed(self.sess(3), 1, "", True))

    def test_shared_handle_is_failure(self):
        log = "err:d3d11:... Failed to open shared handle 0x5\n"  # Koumajou بـ DXVK (فيديو المقدمة)
        self.assertTrue(APP.launch_failed(self.sess(60), 0, log, False))

    def test_quick_crash_is_failure(self):
        self.assertTrue(APP.launch_failed(self.sess(4), 3, "", False))

    def test_long_session_crash_not_graphics(self):
        self.assertIsNone(APP.launch_failed(self.sess(600), 3, "", False))  # انهيار بعد 10 دقائق لعب: ليس الرسوميات

    def test_next_skips_tried(self):
        prof = dict(APP.LAUNCH_DEFAULTS)
        with mock.patch.object(APP, "graphics_ready", lambda s: "/x"):
            self.assertEqual(APP.next_graphics(prof, "11", ["dxmt"]), "dxvk")
            self.assertEqual(APP.next_graphics(prof, "11", ["dxmt", "dxvk", "d3dmetal", "wined3d"]), None)

    def test_user_choice_not_replaced(self):
        prof = dict(APP.LAUNCH_DEFAULTS, graphics="dxmt", _user=["graphics"])
        self.assertIsNone(APP.next_graphics(prof, "11", ["dxmt"]))
        prof = dict(APP.LAUNCH_DEFAULTS, graphics="dxmt")  # اختاره البرنامج من قبل (auto): يُستبدل إن فشل
        with mock.patch.object(APP, "graphics_ready", lambda s: "/x"):
            self.assertEqual(APP.next_graphics(prof, "11", ["dxmt"]), "dxvk")

    def test_max_three_attempts(self):
        prof = dict(APP.LAUNCH_DEFAULTS)
        with mock.patch.object(APP, "graphics_ready", lambda s: "/x"):
            self.assertIsNone(APP.next_graphics(prof, "11", ["a", "b", "c"]))


class SteamGameGraphics(unittest.TestCase):
    """5.141.0: ألعاب ستيم لويندوز تأخذ طريقة رسوميات لكل لعبة أيضاً: DXMT يُثبَّت مكتبات builtin في Wine ستيم،
    وكل لعبة تختاره بإعداد AppDefaults لملف تشغيلها؛ وبلا ذلك DXVK الموجود في البيئة كما كان."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="swg-")
        self.wine = os.path.join(self.tmp, "wswine.bundle", "bin", "wine")
        os.makedirs(os.path.dirname(self.wine))
        open(self.wine, "w").close()
        self.lib = os.path.join(self.tmp, "wswine.bundle", "lib", "wine")
        for sub in ("x86_64-windows", "i386-windows", "x86_64-unix"):
            os.makedirs(os.path.join(self.lib, sub))
        for sub in ("x86_64-windows", "i386-windows"):
            for n in ("d3d11", "dxgi", "d3d10core"):
                open(os.path.join(self.lib, sub, n + ".dll"), "wb").write(b"WINE-" + n.encode())
        self.dx = os.path.join(self.tmp, "dxmt")
        for k in ("x64", "x32", "unix"):
            os.makedirs(os.path.join(self.dx, k))
        for k in ("x64", "x32"):
            for n in ("d3d11", "dxgi", "d3d10core", "winemetal"):
                open(os.path.join(self.dx, k, n + ".dll"), "wb").write(b"DXMT-" + n.encode())
        open(os.path.join(self.dx, "unix", "winemetal.so"), "wb").write(b"ELF")
        self.calls = []
        self.p = [mock.patch.object(APP, "steamwin_wine", lambda: self.wine),
                  mock.patch.object(APP, "graphics_ready", lambda st: self.dx if st == "dxmt" else ("/dxvk" if st == "dxvk" else "")),
                  mock.patch.object(APP, "_run", lambda cmd, timeout=60, env=None: (self.calls.append(cmd), (0, ""))[1])]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_dxmt_game_gets_builtin_override(self):
        APP.steamwin_apply_graphics("Koumajou Remilia.exe", "dxmt")
        self.assertEqual(open(os.path.join(self.lib, "x86_64-windows", "d3d11.dll"), "rb").read(), b"DXMT-d3d11")
        self.assertEqual(open(os.path.join(self.lib, "x86_64-windows", "d3d11.dll.wine-orig"), "rb").read(), b"WINE-d3d11")
        self.assertTrue(os.path.isfile(os.path.join(self.lib, "x86_64-unix", "winemetal.so")))
        regs = [c for c in self.calls if "reg" in c and "add" in c]
        self.assertTrue(regs and all("Koumajou Remilia.exe" in " ".join(c) and "builtin" in c for c in regs), self.calls)

    def test_dxvk_game_clears_override(self):
        APP.steamwin_apply_graphics("Game.exe", "dxvk")
        self.assertTrue(any("delete" in c and "Game.exe" in " ".join(c) for c in self.calls), self.calls)
        self.assertEqual(open(os.path.join(self.lib, "x86_64-windows", "d3d11.dll"), "rb").read(), b"WINE-d3d11")

    def test_graphics_command_speaks_the_running_steam_sync_protocol(self):
        """جهاز المستخدم 5.151.2 (DRAGON QUEST III): اختار DXMT فبقيت اللعبة على DXVK وشاشتها سوداء. ستيم يعمل
        بـ Msync، وأمر السجل أُرسل بلاه فرفضه خادم Wine بصمت. كل أوامر بيئة ستيم ببيئة واحدة."""
        envs = []
        with mock.patch.object(APP, "wine_supports_msync", lambda w: True), \
                mock.patch.object(APP, "_run", lambda cmd, timeout=60, env=None: (envs.append(env), (0, ""))[1]):
            self.assertEqual(APP.steamwin_env().get("WINEMSYNC"), "1")
            self.assertEqual(APP.steamwin_command(["-silent"])[1].get("WINEMSYNC"), "1")
            APP.steamwin_apply_graphics("A.exe", "dxmt")
        self.assertTrue(envs and all((e or {}).get("WINEMSYNC") == "1" for e in envs), envs)
        with mock.patch.object(APP, "wine_supports_msync", lambda w: False):
            self.assertNotIn("WINEMSYNC", APP.steamwin_env())

    def test_choice_that_did_not_reach_the_registry_is_an_error(self):
        with mock.patch.object(APP, "_run", lambda cmd, timeout=60, env=None: (1, "wine: msync mismatch")):
            with self.assertRaises(RuntimeError) as cm:
                APP.steamwin_apply_graphics("A.exe", "dxmt")
            self.assertIn("msync mismatch", str(cm.exception))
            APP.steamwin_apply_graphics("A.exe", "dxvk")  # لا إعداد يُمسح: ليس خطأ

    def test_override_covers_the_engine_process_not_only_the_launcher(self):
        """Unreal: ملف الجذر مشغّل صغير، واللعبة عملية أخرى في Binaries/Win64 قد يختلف اسمها."""
        g = os.path.join(self.tmp, "UE Game")
        os.makedirs(os.path.join(g, "Game", "Binaries", "Win64"))
        os.makedirs(os.path.join(g, "Engine", "Binaries", "Win64"))
        for rel in ("Boot.exe", "Game/Binaries/Win64/Game-Win64-Shipping.exe", "Engine/Binaries/Win64/CrashReportClient.exe"):
            open(os.path.join(g, rel), "wb").write(b"MZ")
        names = APP.game_process_names(g, os.path.join(g, "Boot.exe"))
        self.assertEqual(names, ["Boot.exe", "Game-Win64-Shipping.exe"])
        APP.steamwin_apply_graphics(names, "dxmt")
        joined = [" ".join(c) for c in self.calls if "add" in c]
        self.assertTrue(any("AppDefaults\\Game-Win64-Shipping.exe" in c for c in joined), joined)
        self.assertTrue(any("AppDefaults\\Boot.exe" in c for c in joined), joined)

    def test_backup_once(self):
        APP.steamwin_apply_graphics("A.exe", "dxmt")
        APP.steamwin_apply_graphics("B.exe", "dxmt")  # مرة ثانية: لا تُستبدل النسخة الأصلية المحفوظة
        self.assertEqual(open(os.path.join(self.lib, "x86_64-windows", "d3d11.dll.wine-orig"), "rb").read(), b"WINE-d3d11")

    def test_stack_for_steam_game(self):
        self.assertEqual(APP.steamwin_stack(dict(APP.LAUNCH_DEFAULTS), "11"), "dxvk")  # التلقائي DXVK حتى يُتحقق من DXMT
        self.assertEqual(APP.steamwin_stack(dict(APP.LAUNCH_DEFAULTS, graphics="dxmt"), "11"), "dxmt")
        self.assertEqual(APP.steamwin_stack(dict(APP.LAUNCH_DEFAULTS, graphics="wined3d", _user=["graphics"]), "11"), "dxvk")
        self.assertEqual(APP.steamwin_stack(dict(APP.LAUNCH_DEFAULTS), "9"), "dxvk")


class UnityVideoOnSteam(unittest.TestCase):
    """تقرير Koumajou Remilia (2026-12-31): فيديو المقدمة مساحة زرقاء فارغة. Unity يفك الفيديو في جهاز D3D11 ويشارك
    صورته مع جهاز الرسم، وDXVK على الماك لا يدعم المشاركة، وDXMT 0.81 يحتاج لها Wine 10.18 (وWine ستيم 10.0)."""

    setUp0, tearDown = SteamGameGraphics.setUp, SteamGameGraphics.tearDown

    def setUp(self):
        self.setUp0()
        self.old = os.path.join(self.tmp, "dxmt071")
        shutil.copytree(self.dx, self.old)
        for r, _d, fs in os.walk(self.old):
            for n in fs:
                open(os.path.join(r, n), "wb").write(b"0.71-" + n.encode())
        self.ready = {"dxmt": self.dx, "dxmt_video": self.old, "dxvk": "/dxvk"}
        p = mock.patch.object(APP, "graphics_ready", lambda st: self.ready.get(st, ""))
        p.start()
        self.p.insert(0, p)
        self.game = os.path.join(self.tmp, "Game")
        self.data = os.path.join(self.game, "Game_Data")
        os.makedirs(self.data)
        open(os.path.join(self.game, "UnityPlayer.dll"), "wb").close()
        self.prof = dict(APP.LAUNCH_DEFAULTS)

    def clip(self, name="sharedassets0.assets", body=b"\0" * 90 + b"Assets/Movie/koumajo_OP_EN.mp4\0"):
        with open(os.path.join(self.data, name), "wb") as f:
            f.write(body)

    def test_unity_game_with_video_takes_old_dxmt(self):
        self.assertEqual(APP.steamwin_stack(self.prof, "11", self.game), "dxvk")  # بلا فيديو: كما كان
        self.clip()
        self.assertEqual(APP.steamwin_stack(self.prof, "11", self.game), "dxmt_video")
        # ما اختاره البرنامج من قبل لا يمنعه، واختيار اللاعب يغلب
        self.assertEqual(APP.steamwin_stack(dict(self.prof, graphics="dxmt"), "11", self.game), "dxmt_video")
        self.assertEqual(APP.steamwin_stack(dict(self.prof, graphics="dxvk", _user=["graphics"]), "11", self.game), "dxvk")
        self.assertEqual(APP.steamwin_stack(self.prof, "9", self.game), "dxvk")

    def test_name_split_between_two_reads_is_found(self):
        self.clip(body=b"\0" * ((1 << 20) - 2) + b".mp4\0")
        self.assertTrue(APP.unity_has_video(self.game))

    def test_streaming_assets_video(self):
        d = os.path.join(self.data, "StreamingAssets", "movie")
        os.makedirs(d)
        open(os.path.join(d, "Intro.MP4"), "wb").close()
        self.assertTrue(APP.unity_has_video(self.game))

    def test_not_unity(self):
        self.clip()
        os.remove(os.path.join(self.game, "UnityPlayer.dll"))
        os.rename(self.data, os.path.join(self.game, "stuff"))
        self.assertFalse(APP.unity_has_video(self.game))

    def test_log_of_last_launch_reveals_video_packed_in_bundles(self):
        """فيديو داخل حزم مضغوطة لا يظهر اسمه في الملفات: خطأ المشاركة في سجل آخر تشغيل يكفي."""
        bad = "err:   Failed to create shared resource: VK_KHR_EXTERNAL_MEMORY_WIN32 not supported\n"
        log = "[arabizer] 11 graphics dxvk\n%s[arabizer] 22 graphics dxvk\ninfo: ok\n" % bad
        self.assertTrue(APP.shared_video_failed(log, "11"))
        self.assertFalse(APP.shared_video_failed(log, "22"))
        self.assertFalse(APP.shared_video_failed(log, "1"))
        self.assertFalse(APP.shared_video_failed(log + "[arabizer] 11 graphics dxmt_video\n", "11"))
        self.assertTrue(APP.shared_video_failed("[arabizer] 5 graphics dxmt\nerr:   DeviceTexture: Invalid device handle\n", "5"))

    def test_download_failed_falls_back(self):
        self.clip()
        self.ready["dxmt_video"] = None
        self.assertEqual(APP.steamwin_pick(self.prof, "11", self.game), "dxmt_video")  # تُنزَّل أولاً
        self.assertEqual(APP.steamwin_stack(self.prof, "11", self.game), "dxvk")
        with mock.patch.object(APP, "_graphics_failed", lambda st, msg=None: "offline"):
            self.assertEqual(APP.steamwin_pick(self.prof, "11", self.game), "dxvk")

    def test_overlay_is_blocked_for_this_game_only(self):
        """Steam Overlay يطلب من DXMT 0.71 أمراً ناقصاً (SwapDeviceContextState) فتُغلق اللعبة بعد 5 ثوانٍ."""
        APP.steamwin_apply_graphics("K.exe", "dxmt_video")
        adds = {c[c.index("/v") + 1]: c[c.index("/d") + 1] for c in self.calls if "add" in c}
        self.assertEqual(adds, {"dxgi": "builtin", "d3d11": "builtin", "d3d10core": "builtin", "gameoverlayrenderer": "",
                                "*gameoverlayrenderer": "", "gameoverlayrenderer64": "", "*gameoverlayrenderer64": ""})
        self.assertTrue(all("AppDefaults\\K.exe" in " ".join(c) for c in self.calls))
        self.assertEqual(open(os.path.join(self.lib, "x86_64-unix", "winemetal.so"), "rb").read(), b"0.71-winemetal.so")
        del self.calls[:]
        with mock.patch.object(APP, "_run", self.registry(adds)):
            APP.steamwin_apply_graphics("K.exe", "dxmt")  # عاد إلى 0.81: منع الـ Overlay يزول معه، وغيره لا يُمس
        self.assertEqual(sorted(c[c.index("/v") + 1] for c in self.calls if "delete" in c),
                         sorted(star + n for n in APP.STEAM_OVERLAY_DLLS for star in ("", "*")))
        self.assertFalse([c for c in self.calls if "add" in c])
        self.assertEqual(open(os.path.join(self.lib, "x86_64-windows", "d3d11.dll"), "rb").read(), b"DXMT-d3d11")

    def registry(self, values):
        """_run وهمي: ‎reg query‎ يعيد هذه القيم بشكل Wine الحقيقي، والبقية تُسجَّل."""
        def run(cmd, timeout=60, env=None):
            self.calls.append(cmd)
            if "query" in cmd:
                return 0, "\r\n%s\r\n%s\r\n" % (cmd[3], "\r\n".join("    %s    REG_SZ    %s" % kv for kv in values.items()))
            return 0, ""
        return run

    def test_right_settings_are_never_removed_during_launch(self):
        """جهاز المستخدم (5.197.2، أول تشغيل): أُرسل تشغيلان، والثاني مسح إعداد اللعبة وهي تبدأ فبدأت بـ DXVK والفيديو
        معطّل. الإعداد الصحيح يُقرأ ولا يُكتب."""
        APP.steamwin_apply_graphics("K.exe", "dxmt_video")
        self.assertFalse([c for c in self.calls if "delete" in c], self.calls)
        adds = {c[c.index("/v") + 1]: c[c.index("/d") + 1] for c in self.calls if "add" in c}
        del self.calls[:]
        with mock.patch.object(APP, "_run", self.registry(adds)):
            APP.steamwin_apply_graphics("K.exe", "dxmt_video")
        self.assertEqual([c[2] for c in self.calls], ["query"])

    @unittest.skipIf(os.name == "nt", "ملفات مفتوحة على Windows لا تُستبدل؛ Wine ستيم على الماك فقط")
    def test_running_game_keeps_its_own_version(self):
        """لعبة DXMT تعمل ثم تُفتح أخرى بنسخة ثانية: ملفات الأولى المفتوحة لا تتغير تحتها."""
        APP.steamwin_apply_graphics("A.exe", "dxmt")
        so = os.path.join(self.lib, "x86_64-unix", "winemetal.so")
        with open(so, "rb") as f:
            APP.steamwin_apply_graphics("B.exe", "dxmt_video")
            self.assertEqual(f.read(), b"ELF")
        ino = os.stat(so).st_ino
        APP.steamwin_apply_graphics("B.exe", "dxmt_video")  # النسخة نفسها: لا يُكتب شيء
        self.assertEqual(os.stat(so).st_ino, ino)

    def test_old_dxmt_is_not_offered_or_used_elsewhere(self):
        self.assertTrue(APP.GRAPHICS_STACKS["dxmt_video"]["steam_only"])
        for dx in ("9", "11", "12"):
            self.assertNotIn("dxmt_video", APP.graphics_auto_order(dx))


class GraphicsReviewFixes(unittest.TestCase):
    """مراجعة 5.141.0: لا حلقات تشغيل بلا نهاية، واختيار اللاعب الذي فشل تنزيله يوقف التشغيل برسالة،
    وانهيار لا علاقة له بالرسوميات لا يبدّل طريقتها، وفشل تجهيز DXMT لا يمنع اللعبة."""

    def setUp(self):
        self.gd = os.path.join(APP.CACHE_DIR, "graphics")
        shutil.rmtree(self.gd, ignore_errors=True)
        self.o = APP.builtin_ready
        APP.builtin_ready = lambda: ("/w/bin/wine", "/dxvk")

    def tearDown(self):
        APP.builtin_ready = self.o
        shutil.rmtree(self.gd, ignore_errors=True)

    def test_dxvk_stays_default_until_dxmt_verified(self):
        self.assertEqual(APP.graphics_pick(dict(APP.LAUNCH_DEFAULTS), "11"), "dxvk")

    def test_failed_download_skipped_by_next(self):
        APP._graphics_failed("dxmt", "offline")
        self.assertEqual(APP.next_graphics(dict(APP.LAUNCH_DEFAULTS), "11", ["dxvk"]), "wined3d")

    def test_attempts_counted_not_unique(self):
        self.assertIsNone(APP.next_graphics(dict(APP.LAUNCH_DEFAULTS), "11", ["dxvk", "dxvk", "dxvk"]))

    def test_user_choice_failed_download_blocks_with_message(self):
        root = tempfile.mkdtemp(prefix="gfx-")
        try:
            WinePackages.pe(os.path.join(root, "G.exe"), ["d3d11.dll"], x64=True)
            APP._graphics_failed("dxmt", "HTTP 503")
            e = {"path": root, "runner": "builtin", "launch_props": {"user": {"graphics": "dxmt"}}}
            with mock.patch.object(APP.sys, "platform", "darwin"), \
                    mock.patch.object(APP, "builtin_package_needs", lambda *a: []):
                plan = APP.plan_launch(e)
            self.assertEqual(plan["needs"], [])
            self.assertIn("DXMT", plan["error"])
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_trial_scope_not_permanent(self):
        root = tempfile.mkdtemp(prefix="trial-")
        APP.lib_update({"root": root, "engine": "unity", "label": "Unity"}, 0, 0)
        try:
            APP.launch_set(root, "trial", graphics="wined3d")
            self.assertEqual(APP.launch_profile(APP.lib_get(root))["graphics"], "wined3d")
            self.assertNotIn("graphics", (APP.lib_get(root)["launch_props"].get("auto") or {}))
        finally:
            APP.lib_remove(root)
            shutil.rmtree(root, ignore_errors=True)

    def test_unrelated_quick_crash_on_dxvk_not_graphics(self):
        proc = mock.Mock()
        s = APP.GameSession("/g", proc=proc, t0=time.time() - 4)
        proc.arabizer_graphics = "dxvk"
        self.assertIsNone(APP.launch_failed(s, 3, "", False, "dxvk"))
        self.assertTrue(APP.launch_failed(s, 3, "", False, "dxmt"))  # طريقة جديدة لم تثبت بعد

    def test_prepare_failure_falls_back_to_dxvk(self):
        with mock.patch.object(APP, "graphics_prepare_wine", mock.Mock(side_effect=PermissionError("read-only"))):
            self.assertEqual(APP.graphics_prepare_safe("dxmt", "/w/bin/wine"), "dxvk")


class DesignTokens(unittest.TestCase):
    """لغة التصميم الواحدة (5.142.0): كل الأنماط من `src/ui/design_tokens.py`. الزوايا والأحجام والمدد من سلّم
    واحد، فلا تعود الواجهة خليطاً من عشرين مقاساً."""

    def test_dark_palette_and_default_accent(self):
        c = APP.qss("dark")[0]
        self.assertEqual((c["bg"], c["side"], c["panel"], c["panel2"]), ("#141414", "#101011", "#1C1D1F", "#242527"))
        self.assertEqual((c["accent"], c["on_accent"]), ("#E0BC72", "#1A1408"))
        self.assertEqual(APP.ds_palette("dark")["bg"], "#141414")
        self.assertEqual(APP.qss("light")[0]["bg"], APP.ds_palette("light")["bg"])

    def test_stylesheet_uses_only_scale_values(self):
        import re
        for theme in ("dark", "light"):
            for acc in APP.ACCENTS:
                css = APP.qss(theme, acc)[1]
                radii = {int(x) for x in re.findall(r"border-radius: (\d+)px", css)}
                bad = sorted(r for r in radii if r not in APP.DS_RADIUS_OK and r < 20)
                self.assertEqual(bad, [], "زاوية خارج السلّم (%s)" % theme)
                sizes = {int(x) for x in re.findall(r"font-size: (\d+)px", css)}
                bad = sorted(f for f in sizes if f not in APP.DS_FONT + APP.DS_FONT_DISPLAY)
                self.assertEqual(bad, [], "حجم خط خارج السلّم (%s)" % theme)

    def test_snap_helpers(self):
        self.assertEqual([APP.ds_radius(x) for x in (6, 9, 10, 13, 14, 15, 18, 22)], [4, 8, 8, 12, 12, 12, 16, 22])
        self.assertEqual([APP.ds_font(x) for x in (10, 11, 15, 17, 19, 22, 24, 28, 34)], [12, 12, 14, 16, 20, 20, 26, 26, 34])

    def test_motion_durations_come_from_tokens(self):
        import re
        self.assertEqual(APP.DS_MOTION, {"fast": 150, "base": 200, "dialog": 350, "page": 420})
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        bad = []
        for d, _ds, fs in os.walk(root):
            for f in fs:
                if f.endswith(".py"):
                    for n, line in enumerate(open(os.path.join(d, f), encoding="utf-8"), 1):
                        m = re.search(r"setDuration\((\d+)\)", line)
                        if m and int(m.group(1)) < 450:
                            bad.append("%s:%d" % (f, n))
        self.assertEqual(bad, [], "مدة حركة مكتوبة مباشرة بدل DS_MOTION")

    def test_old_palette_literals_are_gone(self):
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        old = ("#191B20", "#20232A", "#24272E", "#EEEDEA", "#9197A3", "#7E8491", "#2A2D35", "#33373F", "#D7B46A")
        bad = []
        for sub in ("ui", "bigscreen"):
            for d, _ds, fs in os.walk(os.path.join(root, sub)):
                for f in fs:
                    if f.endswith(".py"):
                        txt = open(os.path.join(d, f), encoding="utf-8").read()
                        bad += ["%s: %s" % (f, o) for o in old if o in txt]
        self.assertEqual(bad, [])

    def test_menu_emoji_all_have_drawn_icons(self):
        # صورة المستخدم (5.147.0): «🧩 مكونات ويندوز» بقي رمزاً ملوّناً بين أيقونات مرسومة، لأنه ليس في EMOJI_ICON
        bad, src = [], os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        wb = open(os.path.join(src, "ui", "widgets_basic.py"), encoding="utf-8").read()
        emo = __import__("ast").literal_eval(re.search(r"EMOJI_ICON = (\{.*?\})", wb, re.S).group(1))
        drawn = set(re.findall(r'(?m)^\s*"(\w+)": \'<', wb))
        for fn in sorted(os.path.join(src, d, f) for d in ("ui", "bigscreen") for f in os.listdir(os.path.join(src, d)) if f.endswith(".py")):
            for m in re.finditer(r'add(?:Action|Menu)\(\s*"(\S+)\s', open(fn, encoding="utf-8").read()):
                h = m.group(1).replace("\ufe0f", "")
                if ord(h[0]) >= 0x2190 and not ("\u0600" <= h[0] <= "\u06ff") and h[0] not in "«‎✔✘⟳…" \
                        and (h not in emo or emo[h] not in drawn):
                    bad.append("%s: %s" % (os.path.basename(fn), h))
        self.assertEqual(bad, [])

    def test_dialogs_use_shared_fields(self):
        # النوافذ بلغة تصميم واحدة: حقولها بمكوّن واحد (ds_field)، لا نماذج «تسمية: حقل» كل نافذة بمقاسها
        ui = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui")
        bad = [f for f in sorted(os.listdir(ui)) if f.startswith("main_") and "QFormLayout" in _read(os.path.join(ui, f))]
        self.assertEqual(bad, [])

    def test_pages_take_looks_from_design_language(self):
        # المتاجر والمكتبة والنوافذ: لا تنسيق مكتوب في مكانه ولا لون حرفي. اللون والمقاس من لغة التصميم (qt_config
        # و design_tokens)، فيتغير المظهر كله من مكان واحد ويتبع الفاتح والداكن.
        ui = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui")
        allowed = ("app.setStyleSheet(",          # ورقة التنسيق العامة نفسها
                   "b_.setStyleSheet(\"QToolButton{background:%s",  # مربعات اختيار اللون: لونها هو محتواها
                   "w.setStyleSheet(\"QLabel{background:rgba(20,20,24,230)",  # إشعار فوق اللعبة نفسها، لا في البرنامج
                   "QToolButton:checked{border:2px solid %s;}",  # تتمة مربعات اللون
                   "QColor(\"#ffffff\")", "QColor(\"#171a21\")")  # رمز QR: أسود على أبيض دائماً ليقرأه الجوال
        bad = []
        for f in sorted(os.listdir(ui)):
            if not f.startswith("main_"):
                continue
            for i, ln in enumerate(_read(os.path.join(ui, f)).split("\n"), 1):
                if any(a_ in ln for a_ in allowed) or ln.strip().startswith("#"):
                    continue
                literal = re.search(r"""["'][^"']*#[0-9A-Fa-f]{6}\b""", ln) and "colors.get(" not in ln
                if "setStyleSheet(" in ln or literal:
                    bad.append("%s:%d: %s" % (f, i, ln.strip()[:70]))
        self.assertEqual(bad, [])

    def test_icons_take_theme_colors(self):
        """أيقونة بلون مكتوب مباشرة تبقى رمادية فاتحة في المظهر الفاتح فلا تُرى: اللون من `colors`."""
        import re
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        bad = []
        for sub in ("ui", "bigscreen"):
            for d, _ds, fs in os.walk(os.path.join(root, sub)):
                for f in fs:
                    if f.endswith(".py"):
                        for n, line in enumerate(open(os.path.join(d, f), encoding="utf-8"), 1):
                            if re.search(r'(?<!def )(make_icon|brand_icon)\([^()]*"#(?!FFFFFF)', line):
                                bad.append("%s:%d" % (f, n))
        self.assertEqual(bad, [])

    def test_sidebar_width(self):
        self.assertEqual(APP.DS_RAIL_W, 200)


class InstallOptions(unittest.TestCase):
    """خيارات نافذة التثبيت: ما تملكه من إضافات، الفروع، الحجم، وما يصل إلى سجل ستيم."""

    INFO = {"common": {"name": "Echoes"}, "extended": {"listofdlc": "21,22,23"}, "depots": {
        "11": {"manifests": {"public": {"download": 100, "size": 200}, "old": {"download": 10, "size": 20}}},
        "21": {"dlcappid": "21", "manifests": {"public": {"download": 5, "size": 7}}},
        "branches": {"old": {"description": "Legacy", "timeupdated": 5}, "public": {"timeupdated": 9},
                     "secret": {"pwdrequired": 1}, "local": {"lcsrequired": 1}, "beta": {"timeupdated": 7}}}}

    def test_owned_from_packageinfo(self):
        import struct

        def pk(pid, apps):
            kv = b"\x00%d\x00\x00appids\x00" % pid + b"".join(
                b"\x02%d\x00" % i + struct.pack("<i", a) for i, a in enumerate(apps)) + b"\x08\x08\x08"
            return struct.pack("<I", pid) + b"\0" * 32 + kv
        with tempfile.TemporaryDirectory() as d, mock.patch.object(APP, "_steam_cache", lambda *a: os.path.join(d, *a)):
            self.assertEqual(APP.steam_owned_apps(), set())
            p = os.path.join(d, "packageinfo.vdf")
            with open(p, "wb") as f:
                f.write(struct.pack("<II", 0x06565528, 1) + pk(7, [10, 80]) + pk(9, [21]) + b"\xff" * 4)
            self.assertEqual(APP.steam_owned_apps(), {10, 80, 21})
            with open(p, "wb") as f:  # صيغة لا نعرفها: لا تخمين
                f.write(struct.pack("<II", 0x06565599, 1) + pk(7, [10]))
            os.utime(p, (1, 1))
            self.assertEqual(APP.steam_owned_apps(), set())

    def test_branches_dlc_and_size(self):
        self.assertEqual([b[0] for b in APP.steam_branches(self.INFO)], ["public", "old"])
        dlc, more = APP.steam_dlcs(self.INFO, {21, 22}, {"21": {"common": {"name": "Echoes: Ashes"}},
                                                         "22": {"common": {"name": "Soundtrack"}}})
        self.assertEqual((dlc, more), ([{"id": "21", "name": "Ashes", "down": 5, "disk": 7},
                                        {"id": "22", "name": "Soundtrack", "down": 0, "disk": 0}], 1))
        data = {"info": self.INFO, "dlc": dlc}
        self.assertEqual(APP.steam_install_size(data), (105, 207))
        self.assertEqual(APP.steam_install_size(data, "public", ["21"]), (100, 200))
        self.assertEqual(APP.steam_install_size(data, "old", ["21"]), (10, 20))

    def test_dlc_files_listed_in_its_own_data(self):
        """Koumajou Remilia على جهاز المستخدم: مستودع الإضافة في بياناتها هي ‎(hasdepotsindlc)‎، فقالت النافذة «بلا تنزيل»
        وحجمها 41 ميغابايت."""
        dep = lambda n: {"dlcappid": 22, "manifests": {"public": {"download": n, "size": n * 2}}}  # noqa: E731
        own = {"22": {"common": {"name": "Art"}, "depots": {"22": dep(40), "branches": {}}},
               "21": {"common": {"name": "Ashes"}, "depots": {"21": dep(99)}}}  # في الاثنين: لا يُحسب مرتين
        dlc, _more = APP.steam_dlcs(self.INFO, {21, 22}, own)
        self.assertEqual([(x["id"], x["down"], x["disk"]) for x in dlc], [("21", 5, 7), ("22", 40, 80)])

    def test_dlc_after_install(self):
        """إدارة الإضافات بعد التثبيت: الحالة من سجل اللعبة، والتغيير يُكتب وستيم مغلق، والنتيجة تُقرأ مما ثبّته ستيم."""
        with tempfile.TemporaryDirectory() as d:
            apps = os.path.join(d, "steamapps")
            os.makedirs(apps)
            mp = os.path.join(apps, "appmanifest_55.acf")
            man = {"appid": "55", "StateFlags": "4", "BytesToDownload": "900", "InstalledDepots": {
                "11": {"size": "1"}, "21": {"size": "7", "dlcappid": "21"}}, "UserConfig": {"BetaKey": "old"}}
            write = lambda: open(mp, "w").write(APP.vdf_dump({"AppState": man}))  # noqa: E731
            write()
            order, obey = [], [True]
            data = {"info": self.INFO, "branches": [], "more": 1, "dlc": [
                {"id": "21", "name": "Ashes", "down": 5, "disk": 7}, {"id": "22", "name": "OST", "down": 0, "disk": 0}]}

            def start(args, log=None):
                order.append("start")
                man.clear()
                man.update(APP._steamwin_manifest("55"))

            def sleep(_t):
                if obey[0]:
                    off = (man.get("UserConfig") or {}).get("DisabledDLC", "").split(",")
                    man["InstalledDepots"].pop("21", None)
                    if "21" not in off:
                        man["InstalledDepots"]["21"] = {"size": "7", "dlcappid": "21"}
                man["StateFlags"] = "4"
                write()
            with mock.patch.object(APP, "steamwin_library", lambda: d), mock.patch.object(APP, "steamwin_adopt", lambda *a: False), \
                    mock.patch.object(APP, "steam_install_info", lambda a: data), \
                    mock.patch.object(APP, "steamwin_logged_in", lambda: "765"), \
                    mock.patch.object(APP, "steamwin_shutdown", lambda: order.append("stop")), \
                    mock.patch.object(APP, "steamwin_start", start):
                st = APP.steam_dlc_state("55")
                self.assertEqual([(x["id"], x["on"]) for x in st["dlc"]], [("21", True), ("22", True)])
                APP.steamwin_dlc_set(d, "55", ["21"], None, lambda t: None, sleep)
                self.assertEqual(order, ["stop", "start"])
                self.assertEqual(man["UserConfig"], {"BetaKey": "old", "DisabledDLC": "21"})  # فرع اللعبة لا يتغير
                self.assertNotIn("FullValidateBeforeNextUpdate", man)  # لا يُعيد ملفات التعريب إلى أصلها
                self.assertFalse(APP.steam_dlc_state("55")["dlc"][0]["on"])
                APP.steamwin_dlc_set(d, "55", [], None, lambda t: None, sleep)
                self.assertNotIn("DisabledDLC", man.get("UserConfig") or {})
                self.assertTrue(APP.steam_dlc_state("55")["dlc"][0]["on"])
                obey[0] = False  # ستيم انتهى ولم يُزلها: لا نقول «تم»
                with self.assertRaises(RuntimeError):
                    APP.steamwin_dlc_set(d, "55", ["21"], None, lambda t: None, sleep)

    def test_choice_reaches_manifest(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(APP, "steamwin_library", lambda: os.path.join(d, "lib")), \
                mock.patch.object(APP, "steamwin_dir", lambda: os.path.join(d, "steam")), \
                mock.patch.object(APP, "steamwin_logged_in", lambda: "765"):
            APP.steamwin_queue_download(os.path.join(d, "g"), "55", "Echoes", "old", ["21", "23"])
            uc = APP._steamwin_manifest("55")["UserConfig"]
            self.assertEqual((uc["BetaKey"], uc["DisabledDLC"]), ("old", "21,23"))
            APP.steamwin_queue_download(os.path.join(d, "g"), "55", "Echoes", "public", [])
            self.assertFalse(APP._steamwin_manifest("55").get("UserConfig"))

    def test_uninstall_native_steam_game(self):
        """لعبة من تطبيق ستيم: يُغلق ستيم، ملفاتها إلى السلة، سجلها يُزال، ثم يعود ستيم. ولا تُلمس لعبة ليست هي."""
        with tempfile.TemporaryDirectory() as d:
            sa = os.path.join(d, "steamapps")
            g, other = os.path.join(sa, "common", "Echoes"), os.path.join(sa, "common", "Other")
            os.makedirs(g)
            os.makedirs(other)
            mp = os.path.join(sa, "appmanifest_55.acf")
            with open(mp, "w", encoding="utf-8") as f:
                f.write('"AppState"\n{\n\t"appid"\t\t"55"\n\t"installdir"\t\t"Echoes"\n}\n')
            log, up = [], [True]

            def trash(p):
                log.append("trash " + os.path.basename(p))
                os.rmdir(p)
            with mock.patch.object(APP, "IS_LINUX", False), mock.patch.object(APP, "steam_app_running", lambda: up[0]), \
                    mock.patch.object(APP, "steam_app_reopen", lambda: log.append("open")):
                self.assertEqual(APP.steam_app_uninstall(other, "55", trash), "STEAM")
                with mock.patch.object(APP, "steam_app_quit", lambda: False):
                    self.assertIn("أغلقه", APP.steam_app_uninstall(g, "55", trash))
                self.assertTrue(os.path.isdir(g) and os.path.isfile(mp) and not log)
                with mock.patch.object(APP, "steam_app_quit", lambda: log.append("quit") or True):
                    self.assertIsNone(APP.steam_app_uninstall(g, "55", trash))
            self.assertEqual(log, ["quit", "trash Echoes", "open"])
            self.assertFalse(os.path.exists(mp) or os.path.exists(g))
            self.assertTrue(os.path.isdir(other))

    def test_shortcut(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(APP, "CACHE_DIR", d):
            for plat in ("darwin", "linux"):
                with mock.patch.object(APP.sys, "platform", plat), mock.patch.object(APP.os, "name", "posix"):
                    r = APP.game_shortcut_create("/G/It's \"x\"", "A: b", "/l/arabizer.py", {256: b"p", 512: b"q"}, d)
                self.assertTrue(os.path.exists(r))
                run = os.path.join(r, "Contents", "MacOS", "play") if plat == "darwin" else r
                self.assertIn("play", _read(run))
                self.assertNotIn(":", os.path.basename(r))
                if plat == "darwin":
                    import shlex
                    self.assertEqual(shlex.split(_read(run).splitlines()[1])[2:], ["/l/arabizer.py", "play", "/G/It's \"x\""])
                APP.game_shortcut_remove({"shortcut": r})
                self.assertFalse(os.path.exists(r))


class GameFactsText(unittest.TestCase):
    def test_dates_and_genres(self):
        seen = time.mktime((2026, 12, 28, 12, 0, 0, 0, 0, -1))
        for a, b in (("2024-03-22", "22 مارس 2024"), ("17 December 2026", "17 ديسمبر 2026"), ("Dec 8, 2022", "8 ديسمبر 2022"),
                     ("8 Dec, 2022", "8 ديسمبر 2022"), ("22 مارس, 2024", "22 مارس 2024"), ("11 days ago", "17 ديسمبر 2026"),
                     ("2 years ago", "2024"), ("", ""), ("2026", "2026"), ("Coming soon", "Coming soon")):
            self.assertEqual(APP.date_ar(a, seen), b, a)
        self.assertEqual(APP.date_ar("11 days ago"), "")  # لا نعرف متى جُلب: لا نخمّن
        self.assertEqual(APP.genres_ar("Simulation, Role Playing, Roguelike, RPG"), "محاكاة، تقمص أدوار، Roguelike")

    def test_itch_keeps_real_date(self):
        page = '<tr><td>Published</td><td><abbr title="17 December 2026 @ 14:03 UTC">11 days ago</abbr></td></tr>'
        with mock.patch.object(APP, "_http_text", lambda *a, **k: page):
            self.assertEqual(APP._itch_page("https://x.itch.io/y")["rows"]["published"], "17 December 2026")


class VerifyVerdict(unittest.TestCase):
    def test_never_healthy_without_arabization(self):
        """جهاز المستخدم: Living With Sister لم تُعرَّب، والفحص قال «التعريب سليم»."""
        with tempfile.TemporaryDirectory() as d:
            plain = {"path": d, "engine": "wolf", "total": 0, "done": 0}
            self.assertEqual(APP.verify_verdict(plain, [])[0], "none")
            self.assertEqual(APP.verify_verdict(plain, [("ok", "x")])[0], "none")
            done = dict(plain, total=5, done=5)
            self.assertEqual(APP.verify_verdict(done, [])[0], "none")
            self.assertEqual(APP.verify_verdict(dict(done, original=True), [("ok", "x")])[0], "none")
            self.assertEqual([APP.verify_verdict(done, i)[0] for i in (
                [("ok", "x")], [("ok", "x"), ("warn", "y")], [("warn", "y"), ("bad", "z")])], ["ok", "warn", "bad"])


class NavSections(unittest.TestCase):
    """هيكل الأقسام (5.143.0): ستة أقسام بأسمائها، «التنزيلات» صفحة وحدها، و«الترجمة» تجمع الجاري
    والمراجعة والمسرد، و«ترجمة الشاشة» صفحة لا زر أمر."""

    def test_six_named_sections_in_order(self):
        self.assertEqual([(t, pg) for _ic, t, pg in APP.NAV_SECTIONS],
                         [("المكتبة", 0), ("المتاجر", 7), ("التنزيلات", 9), ("الترجمة", 5), ("ترجمة الشاشة", 10),
                          ("الإعدادات", 3)])

    def test_pages_map_to_their_section(self):
        self.assertEqual([APP.nav_section_page(i) for i in (0, 1, 2, 3, 5, 7, 8, 9, 10)],
                         [0, 5, 5, 3, 5, 7, 7, 9, 10])
        self.assertEqual(APP.nav_section_page(4), 0)  # صفحة اللعبة من المكتبة

    def test_game_settings_sections(self):
        self.assertEqual([t for _k, t in APP.GAME_SET_SECTIONS],
                         ["التعريب", "التشغيل", "الرسوميات", "الأداء", "المكوّنات", "متقدم"])
        self.assertEqual((APP.PAGE_GAME_SETTINGS, APP.nav_section_page(APP.PAGE_GAME_SETTINGS)), (6, 0))
        ui = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui")
        src, sections = (Path(ui, n).read_text(encoding="utf-8") for n in ("main_game_page.py", "main_game_sections.py"))
        self.assertNotIn("game_settings_open", src)  # لا قسم مطوي في صفحة اللعبة: الإعدادات في صفحتها
        self.assertIn("self.game_settings_fill(p, nm_, sec)", src)
        # أقسام الإعدادات كلها مجموعات صفوف موحّدة: لا بطاقات قديمة فيها
        self.assertNotIn("infoPanel", src + sections)
        self.assertEqual(src.count('setObjectName("bigCard")'), 1)  # بطاقة الملاحظة، في النظرة العامة فقط
        self.assertNotIn("bigCard", sections)
        self.assertGreaterEqual(sections.count("self.set_group("), 8)

    def test_game_page_layouts_share_blocks(self):
        """شكلا صفحة اللعبة ترتيبان للقطع نفسها: open_game لا يضع قطعة في مكان بنفسه."""
        self.assertEqual([k for k, _t in APP.GAME_LAYOUTS], ["bar", "hub"])  # الأول هو الافتراضي
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui")
        src = open(os.path.join(root, "main_game_page.py"), encoding="utf-8").read()
        body = src[src.index("def open_game(self, p):"):src.index("self.game_layout(self._gl_built, B, v, t, nm_)")]
        self.assertIn('B["cover"] = ', body)  # الغلاف الصغير بجانب الاسم
        for key in ("head", "stage", "status", "play", "tools", "settings", "mid", "details", "more"):
            self.assertRegex(body, r'B\["%s"\](, \w+)? = ' % key)
        self.assertNotIn("rcol", body)
        self.assertNotIn("lcol", body)
        lay = open(os.path.join(root, "main_game_layouts.py"), encoding="utf-8").read()
        self.assertNotIn("lib_get(", lay[:lay.index("def game_layout_combo")])  # الترتيب لا يقرأ بيانات اللعبة

    def test_game_page_same_shape_before_download(self):
        """صفحة اللعبة قبل التنزيل تبني القطع نفسها وتمر من game_layout: لا ترتيب خاصاً بها يبتعد عن صفحة المكتبة."""
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui")
        shop, lib = (_read(os.path.join(root, x)) for x in ("main_shop_game.py", "main_game_page.py"))
        for name in ("game_layout", "game_head", "game_cover", "game_facts", "game_about", "game_body_swap"):
            self.assertIn("self.%s(" % name, shop)
            self.assertIn("self.%s(" % name, lib)
        self.assertNotIn("setStretch", shop)

    def test_translation_tabs(self):
        self.assertEqual(APP.TR_TABS, [(5, "الجاري والانتظار"), (1, "مراجعة الترجمة"), (2, "المسرد")])

    def test_big_screen_tabs_follow_sections(self):
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "bigscreen",
                                "main_bigscreen.py"), encoding="utf-8").read()
        self.assertIn('BIG_TABS = [(t, pg) for _ic, t, pg in NAV_SECTIONS if pg != PAGE_SCREEN]', src)

    def test_no_operations_section_name_left(self):
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui")
        bad = []
        for f in os.listdir(root):
            if f.endswith(".py"):
                for n, line in enumerate(open(os.path.join(root, f), encoding="utf-8"), 1):
                    code = line.split("#")[0]
                    if '"العمليات"' in code or "العمليات ←" in code:
                        bad.append("%s:%d" % (f, n))
        self.assertEqual(bad, [])


class SteamChat(unittest.TestCase):
    """دردشة الأصدقاء في نافذة من البرنامج (طلب المستخدم 2026-12-29)، وستيم المخفي خارج الدردشة."""
    def test_friend_page_and_links(self):
        self.assertEqual(APP.steam_chat_url("76561198138123739"), "https://steamcommunity.com/chat/friend/177858011")
        self.assertEqual(APP.steam_chat_url(), "https://steamcommunity.com/chat/")
        for h, want in (("steamcommunity.com", True), ("store.steampowered.com", True), ("evil-steamcommunity.com", False),
                        ("steamcommunity.com.evil.net", False), ("", False)):
            self.assertEqual(APP.steam_chat_site(h), want, h)

    def test_hidden_steam_leaves_friends_after_every_login(self):
        ses, sent, ans = ["starting"], [], ["", "ok"]
        with mock.patch.object(APP, "steamwin_session", lambda: (ses[0], "")), \
                mock.patch.object(APP, "steam_url_send", lambda u: (sent.append(u), ans.pop(0))[1]):
            prev = APP.steam_quiet_step("")
            self.assertEqual((prev, sent), ("starting", []))
            ses[0] = "ready"
            prev = APP.steam_quiet_step(prev)
            self.assertNotEqual(prev, "ready")  # واجهته لم تجهز بعد: يُعاد
            prev = APP.steam_quiet_step(prev)
            self.assertEqual((prev, sent), ("ready", ["steam://friends/status/offline"] * 2))
            self.assertEqual(APP.steam_quiet_step(prev), "ready")
            self.assertEqual(len(sent), 2)  # مرة لكل دخول
            ses[0] = "offline"
            prev = APP.steam_quiet_step(prev)
            ses[0] = "ready"
            ans.append("ok")
            APP.steam_quiet_step(prev)
        self.assertEqual(len(sent), 3)


class SteamBootOrder(unittest.TestCase):
    """أمر يصل ستيم المخفي قبل أن ينفّذ أمر بدئه ‎(-silent)‎ يجعل ستيم يعدّ أمر البدء تشغيلاً ثانياً، فيُظهر نافذته وأيقونته
    في الـDock (سجل جهاز المستخدم 2026-12-29 15:22:58)."""
    UP = "[2026-12-29 15:22:48] Client version: 1797911173\n[2026-12-29 15:22:57] System startup time: 8.79 seconds\n"
    OWN = '[2026-12-29 15:22:58] ExecCommandLine: ""C:\\Steam\\steam.exe" -no-cef-sandbox -silent"\n'
    BOOT = '[2026-12-29 15:22:47] Startup - Steam Client launched with: "x"\n'

    def test_when_boot_is_done(self):
        old = self.UP.replace("15:2", "14:2") + self.OWN.replace("15:2", "14:2")
        for console, want in ((self.UP + self.OWN, True), (self.UP, False), ("", False), (old, False),
                              (old + self.UP, False),  # أمر جلسة سابقة لا يُحسب
                              (self.UP + "[2026-12-29 15:23:03] STARTUP main window never reported drawn\n", True)):
            self.assertEqual(APP.steam_boot_done(console, self.BOOT), want, console)

    def _send(self, fn):
        log, sent = [self.UP], []

        def nap(_s):
            if len(log) == 1:
                log.append(self.OWN)
        with mock.patch.object(APP, "steamwin_running", lambda: True), fake_sleep(nap), \
                mock.patch.object(APP, "_steamwin_log_read",
                                  lambda n, *a, **k: self.BOOT if n == "bootstrap_log.txt" else "".join(log)), \
                mock.patch.object(APP, "steamwin_start", lambda a, *k: sent.append((list(a), len(log)))):
            fn()
        return sent

    def test_command_waits_for_steams_own_start(self):
        sent = self._send(lambda: APP.steam_url_send("steam://friends/status/offline", patience=0.05))
        self.assertEqual(sent, [(["-silent", "steam://friends/status/offline"], 2)])

    def test_wait_ends_when_cancelled_or_closed(self):
        with mock.patch.object(APP, "steamwin_running", lambda: True), fake_sleep(lambda s: self.fail("لم يتوقف")), \
                mock.patch.object(APP, "_steamwin_log_read", lambda n, *a, **k: self.UP):
            APP.steam_boot_wait(cancelled=lambda: True)
        with mock.patch.object(APP, "steamwin_running", lambda: False), fake_sleep(lambda s: self.fail("لم يتوقف")), \
                mock.patch.object(APP, "_steamwin_log_read", lambda n, *a, **k: self.UP):
            APP.steam_boot_wait()


class SteamExit(unittest.TestCase):
    """ستيم المخفي يُغلق مع البرنامج إغلاقاً سليماً، ولا تبدأ نسختان منه معاً، ولا تبقى عمليات يتيمة."""
    ROOT = "/Users/x/.game_arabizer/wine-steam/v"
    PS = "  101 C:\\\\windows\\\\system32\\\\winedevice.exe \n  102 C:\\\\windows\\\\system32\\\\winedevice.exe \n" \
         "  103 /usr/bin/python3 arabizer.py\n"

    def test_orphans_are_ours_only(self):
        """جهاز المستخدم: 29 عملية winedevice.exe يتيمة. عمليات Wine لبرامج أخرى (CrossOver، GameHub) لا تُمس."""
        mine, other = [self.ROOT + "/wswine.bundle/bin/wine"], ["/Applications/CrossOver.app/bin/wine"]
        self.assertEqual(APP.steam_orphans(self.PS, {101: mine, 102: other, 103: mine}, self.ROOT), [101])
        self.assertEqual(APP.steam_orphans(self.PS, {101: ["/Users/x/.game_arabizer/wine-steam/v2/wine"]}, self.ROOT), [])
        game = self.PS + "  104 Z:\\\\Games\\\\DQ\\\\Game.exe -x\n"
        self.assertEqual(APP.steam_orphans(game, {101: mine, 104: mine}, self.ROOT), [])

    def _close(self, answers):
        log, run = [], [True]
        with mock.patch.object(APP, "steamwin_running", lambda: run[0]), mock.patch.object(APP, "_diag", lambda *_a: None), \
                mock.patch.object(APP, "steamwin_stop_client", lambda *a: (log.append("asked"), run.__setitem__(0, not answers))), \
                mock.patch.object(APP, "steamwin_kill", lambda: (log.append("killed"), run.__setitem__(0, False))), \
                mock.patch.object(APP, "steamwin_sweep", lambda: log.append("sweep")):
            APP.steam_close()
        return log

    def test_close_asks_first_then_forces_a_stuck_steam(self):
        self.assertEqual(self._close(True), ["asked", "sweep"])
        self.assertEqual(self._close(False), ["asked", "killed", "sweep"])

    def test_timeout_does_not_wait_for_a_process_that_will_not_die(self):
        gone = threading.Event()
        self.addCleanup(gone.set)
        pr = mock.Mock()
        pr.communicate.side_effect = subprocess.TimeoutExpired("x", 1)
        pr.wait.side_effect = lambda *a, **k: gone.wait(10)
        t0 = time.time()
        with mock.patch("subprocess.Popen", lambda *a, **k: pr):
            self.assertEqual(APP._run(["wine"], 1), (-9, "timeout"))
        self.assertLess(time.time() - t0, 2)
        self.assertTrue(pr.kill.called)

    def test_old_log_is_not_the_steam_that_just_started(self):
        """جهاز المستخدم 16:08:51: ستيم بدأ للتو وسجلاته للجلسة السابقة، فأُرسل له أمر وبدأت نسختان وعلق."""
        ps = "    ELAPSED COMMAND\n      %s /w/wine C:\\\\Steam\\\\steam.exe -silent\n   00:01 /w/wine C:\\Steam\\steam.exe -silent steam://x\n"
        up = SteamBootOrder.UP + SteamBootOrder.OWN
        conn = "[2026-12-29 15:22:53] [Logged On, 4, 3] [U:1:1] x\n"
        now = time.mktime(time.strptime("2026-12-29 16:08:51", "%Y-%m-%d %H:%M:%S"))
        for el, want in (("00:03", "starting"), ("46:08", "ready"), ("01:46:08", "ready")):
            with mock.patch("subprocess.run", lambda *a, **k: mock.Mock(stdout=ps % el)), \
                    mock.patch.object(APP.time, "time", lambda: now):
                started = APP.steamwin_started()
            self.assertEqual(APP.steam_session_state(up, conn, "", True, started), want, (el, started))
            self.assertEqual(APP.steam_boot_done(up, "", started), want == "ready")


class SteamAppInstall(unittest.TestCase):
    """ألعاب ينزّلها تطبيق ستيم الرسمي، وتقدّمها في برنامجنا (طلب المستخدم 2026-12-29)."""
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.lib = tempfile.mkdtemp()
        for d in (self.root, self.lib):
            self.addCleanup(shutil.rmtree, d, True)
            os.makedirs(os.path.join(d, "steamapps"))
        with open(os.path.join(self.root, "steamapps", "libraryfolders.vdf"), "w", encoding="utf-8") as f:
            f.write('"libraryfolders"\n{\n"0"\n{\n"path"\t\t"%s"\n}\n"1"\n{\n"path"\t\t"%s"\n}\n}\n' % (
                self.root.replace("\\", "\\\\"), self.lib.replace("\\", "\\\\")))
        p = mock.patch.object(APP, "steam_roots", lambda: [self.root])
        p.start()
        self.addCleanup(p.stop)

    def manifest(self, **kw):
        with open(os.path.join(self.lib, "steamapps", "appmanifest_620.acf"), "w", encoding="utf-8") as f:
            f.write(APP.vdf_dump({"AppState": dict({"appid": "620", "name": "Portal 2", "installdir": "Portal 2"}, **kw)}))

    def test_progress_from_a_second_library(self):
        self.assertEqual(APP.steam_app_install_state("620")[0], "wait")  # لم يوافق في نافذة ستيم بعد
        self.manifest(StateFlags="1026", BytesToDownload="1000", BytesDownloaded="250")
        self.assertEqual(APP.steam_app_install_state("620"), ("get", 250, 1000, None))
        self.manifest(StateFlags="4")
        self.assertEqual(APP.steam_app_install_state("620")[0], "get")  # السجل قبل الملفات: ليست مثبتة بعد
        game = os.path.join(self.lib, "steamapps", "common", "Portal 2")
        os.makedirs(game)
        self.assertEqual(APP.steam_app_install_state("620"), ("done", 0, 0, game))

    def test_job_survives_restart_and_windows_copy_replaces_it(self):
        g = {"key": "steam:620", "store": "steam", "id": "620", "title": "Portal 2"}
        before = APP.dl_load()
        self.addCleanup(APP.dl_save, before)
        APP.dl_app_add(g)
        j = APP.dl_load()["steam:620"]
        self.assertEqual((j["status"], j["via"]), ("app", "app"))
        self.assertIn("steam:620", [x["key"] for x in APP.dl_library_jobs(APP.dl_jobs(), [])])
        j = APP.dl_enqueue(g)
        self.assertEqual((j["status"], j.get("via")), ("queued", None))

    def test_mac_needs_the_app_not_its_leftover_folder(self):
        with mock.patch.object(APP.sys, "platform", "darwin"), mock.patch.object(APP.os.path, "isdir", lambda p: False):
            self.assertFalse(APP.steam_app_here())
        with mock.patch.object(APP.sys, "platform", "linux"):
            self.assertTrue(APP.steam_app_here())


class SteamProfile(unittest.TestCase):
    """بطاقة حساب ستيم وحالة الظهور. صيغة localconfig من جهاز المستخدم (2026-12-28)."""
    SID = "76561198138123739"
    CONF = '\t\t"PersonaName"\t\t"abukarar"\n\t\t"FriendStoreLocalPrefs_177858011"\t\t"{\\"ePersonaState\\":7,\\"strNonFriendsAllowedToMsg\\":\\"\\"}"\n'

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        d = os.path.join(self.tmp, "userdata", "177858011", "config")
        os.makedirs(d)
        self.conf = os.path.join(d, "localconfig.vdf")
        with open(self.conf, "w", encoding="utf-8", newline="") as f:
            f.write(self.CONF)
        self.cfg, self.sent, self.runs = {}, [], False
        for n, v in (("CACHE_DIR", self.tmp), ("_steamwin_localconfig", lambda: self.conf), ("load_cfg", lambda: dict(self.cfg)),
                     ("save_cfg", self.cfg.update), ("steamwin_running", lambda: self.runs),
                     ("steamwin_start", lambda a, log=None: self.sent.append(a)),
                     ("store_account", lambda k: {"id": self.SID, "key": "K"})):
            p_ = mock.patch.object(APP, n, v)
            p_.start()
            self.addCleanup(p_.stop)

    def test_persona_is_read_from_steam_settings(self):
        self.assertEqual(APP.steam_persona(), "invisible")

    def test_state_is_kept_for_the_chat(self):
        APP.steam_persona_set("away")
        self.assertEqual((APP.steam_persona(), self.sent), ("away", []))  # لا يُرسل إلى ستيم المخفي: يعيده إلى الدردشة
        self.assertEqual(open(self.conf, encoding="utf-8").read(), self.CONF)
        with self.assertRaises(ValueError):
            APP.steam_persona_set("busy")

    SEEN = '[2026-12-28 01:16:38] ExecCommandLine: ""C:\\Steam\\steam.exe" -no-cef-sandbox %s"\n'

    def test_command_answer_comes_from_steam_log(self):
        """ستيم يستلم الأمر ثم قد يرفضه («مشغول» على جهاز المستخدم)، وقد لا يستلمه."""
        u = "steam://friends/status/away"
        ok = self.SEEN % u
        bad = ok + 'ExecuteSteamURL: "%s"\n' % u + "SteamStartup.cpp (1833) : Assertion Failed: %s should be supported in React now!\n" % u
        for new, want in ((ok, "ok"), (bad, "refused"), ("", "")):
            log = [ok]  # أمر سابق لا يُحسب
            with mock.patch.object(APP, "steamwin_start", lambda a, l=None: log.append(new)), \
                    mock.patch.object(APP, "_steamwin_log_read", lambda n, x=0: "".join(log)), fake_sleep(lambda s: None):
                self.assertEqual(APP.steam_url_send(u, patience=0.05), want)

    def test_profile_keeps_what_did_arrive(self):
        def sreq(url, **k):
            if "GetPlayerSummaries" in url:
                return {"response": {"players": [
                    {"steamid": self.SID, "personaname": "abukarar", "avatarfull": "https://a/x.jpg", "timecreated": 1400000000},
                    {"steamid": "2", "personaname": "Zed", "personastate": 1, "gameextrainfo": "FF"},
                    {"steamid": "3", "personaname": "amy", "personastate": 0}, {"steamid": "4", "personaname": "Bob", "personastate": 3}]}}
            if "GetSteamLevel" in url:
                raise APP.StoreError("https://x/?key=SECRET&y 500")
            if "GetFriendList" in url:
                return {"friendslist": {"friends": [{"steamid": "2"}, {"steamid": "3"}, {"steamid": "4"}]}}
            return {"response": {"game_count": 1219, "games": [{"playtime_forever": 90}, {"playtime_forever": 30}]}}
        with open(os.path.join(self.tmp, "steam_profile.json"), "w") as f:
            json.dump({"sid": self.SID, "level": 108}, f)
        with mock.patch.object(APP, "_sreq", sreq):
            p = APP.steam_profile_fetch()
        self.assertEqual((p["level"], p["games"], p["minutes"], p["name"]), (108, 1219, 120, "abukarar"))
        self.assertEqual([f["name"] for f in p["friends"] if f["sid"] != self.SID], ["Zed", "Bob", "amy"])
        self.assertNotIn("SECRET", open(os.path.join(self.tmp, "logs", "accounts.log"), encoding="utf-8").read())
        self.assertNotIn("SECRET", open(os.path.join(self.tmp, "steam_profile.json")).read())
        n = APP.steam_profile_numbers(p, now=1400000000 + 31556952 * 12.6)
        self.assertEqual((n["age"], n["games"], n["hours"]), ("12.6 سنة", "1,219", "2 س"))
        self.assertEqual(APP.steam_profile_numbers({}), {"age": "—", "games": "—", "hours": "—", "friends": "—"})

    def test_qr_login_uses_the_services_that_take_its_token(self):
        """ISteamUser يرد 400 على رمز الوصول («Required parameter 'key' is missing»، من جهاز المستخدم)."""
        urls = []

        def sreq(url, **k):
            urls.append(url)
            if "ISteamUser" in url:
                raise APP.StoreError("HTTP 400 Bad Request")
            if "GetPlayerLinkDetails" in url:
                return {"response": {"accounts": [
                    {"public_data": {"steamid": self.SID, "persona_name": "abukarar", "sha_digest_avatar": "/u8="},
                     "private_data": {"time_created": 1400000000, "persona_state": 0}},
                    {"public_data": {"steamid": "2", "persona_name": "Zed"}, "private_data": {"persona_state": 1, "game_id": "570"}},
                    {"public_data": {"steamid": "3", "persona_name": "amy"}, "private_data": {}}]}}
            if "GetFriendsList" in url:
                return {"response": {"friendslist": {"friends": [
                    {"ulfriendid": "2", "efriendrelationship": 3}, {"ulfriendid": "3", "efriendrelationship": 3},
                    {"ulfriendid": "103582791429521412", "efriendrelationship": 3},  # مجموعة لا صديق
                    {"ulfriendid": "9", "efriendrelationship": 5}]}}}
            return {"response": {"game_count": 5, "games": [], "player_level": 7}}
        with mock.patch.object(APP, "_sreq", sreq), mock.patch.object(APP, "store_account", lambda k: {"via": "agent"}), \
                mock.patch.object(APP, "_steam_agent_acc", lambda: {"sid": self.SID}), \
                mock.patch.object(APP, "steam_agent_access_token", lambda: "T"), \
                mock.patch.object(APP, "steam_store_items", lambda a: {"570": {"name": "Dota 2"}}):
            p = APP.steam_profile_fetch()
        self.assertEqual(p["avatar"], "https://avatars.steamstatic.com/feef_full.jpg")
        self.assertEqual((p["name"], p["created"], p["level"]), ("abukarar", 1400000000, 7))
        self.assertEqual([(f["name"], f["game"]) for f in p["friends"] if f["sid"] != self.SID], [("Zed", "Dota 2"), ("amy", "")])
        self.assertFalse([u for u in urls if "ISteamUser" in u])
        self.assertFalse({"9", "103582791429521412"} & set(re.findall(r"steamids%5B\d%5D=(\d+)", " ".join(urls))))

    def test_nothing_arrived_is_an_error(self):
        with mock.patch.object(APP, "_sreq", mock.Mock(side_effect=OSError("net"))):
            self.assertRaises(APP.StoreError, APP.steam_profile_fetch)


class SteamCovers(unittest.TestCase):
    """غلاف ألعاب ستيم الحديثة في مسار خاص: الرابط الثابت يعيد 404 (DRAGON QUEST VII Reimagined)."""
    G = {"key": "steam:2499860", "store": "steam", "id": "2499860", "image": None}

    def run_fetch(self, items, served):
        asked = []

        def dl(url, out, **kw):
            asked.append(url)
            if url not in served:
                raise APP.urllib.error.HTTPError(url, 404, "nf", {}, None)
            with open(out, "wb") as f:
                f.write(b"\xff\xd8\xff" + b"0" * 50)
        with mock.patch.object(APP, "download", dl), mock.patch.object(APP, "STORE_ART_DIR", self.d), \
                mock.patch.object(APP, "_sreq", lambda *a, **k: {"response": {"store_items": items}}):
            r = APP.store_cover_fetch(self.G)
            return r, asked, APP.store_cover_cached(self.G)

    def setUp(self):
        self.d = tempfile.mkdtemp()

    def test_new_games_take_the_path_from_the_store(self):
        it = [{"appid": 2499860, "assets": {"asset_url_format": "steam/apps/2499860/${FILENAME}?t=1",
                                            "library_capsule": "abc/library_600x900.jpg"}}]
        want = "https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/2499860/abc/library_600x900.jpg?t=1"
        open(os.path.join(self.d, "steam_2499860_tall.jpg"), "wb").close()  # علامة «بلا غلاف» من إصدار سابق
        r, asked, cached = self.run_fetch(it, {want})
        self.assertEqual(asked[-1], want)
        self.assertEqual((r, True), cached)

    def test_game_without_a_cover_is_asked_once(self):
        r, asked, cached = self.run_fetch([], ())
        self.assertIsNone(r)
        self.assertEqual(cached, (None, True))
        self.assertEqual(self.run_fetch([], ())[1], [])


class DownloadsInLibrary(unittest.TestCase):
    """ما يتنزّل يظهر بطاقات في المكتبة، بلا أن يدخل ملفها قبل اكتماله."""
    def job(self, key, status, **kw):
        return dict({"key": key, "status": status, "store": "itch", "title": key, "dest": "/games/" + key, "t": 1}, **kw)

    def keys(self, jobs, lib=(), busy=()):
        return [j["key"] for j in APP.dl_library_jobs(jobs, list(lib), busy)]

    def test_open_downloads_only_and_the_running_one_first(self):
        jobs = [self.job("e", "error"), self.job("p", "paused"), self.job("d", "done"), self.job("c", "cancelled"),
                self.job("b", "browser"), self.job("q", "queued"), self.job("r", "downloading")]
        self.assertEqual(self.keys(jobs), ["r", "q", "p", "b", "e"])

    def test_updates_patches_and_owned_games_stay_out(self):
        jobs = [self.job("u", "downloading", update_of="/games/old"), self.job("h", "downloading", patch_for="/games/old"),
                self.job("o", "downloading"), self.job("n", "queued")]
        lib = [{"path": os.path.join(os.path.abspath("/games/o"), "Inner")}, {"path": ""}]
        self.assertEqual(self.keys(jobs, lib), ["n"])

    def test_finished_file_stays_until_it_enters_the_library(self):
        jobs = [self.job("d", "done"), self.job("x", "cancelled")]
        self.assertEqual(self.keys(jobs, busy={"d", "x"}), ["d"])
        self.assertEqual(self.keys(jobs, [{"path": "/games/d"}], {"d", "x"}), [])

    def test_job_without_a_folder_is_not_owned(self):
        self.assertEqual(self.keys([self.job("n", "queued", dest=None)], [{"path": os.getcwd()}]), ["n"])

    def test_parts_of_one_game_share_its_cover(self):
        g = APP.dl_art_key({"key": "itch:5#77", "base_key": "itch:5", "store": "itch", "id": 5, "image": "u"})
        self.assertEqual(g["key"], "itch:5")
        self.assertEqual(APP.dl_art_key({"key": "steam:9", "store": "steam", "id": 9})["key"], "steam:9")


class LustInSuburbsDialogue(unittest.TestCase):
    """تقرير Lust in suburbs (Ren'Py): أول حرف من كل جملة مقطوع لأن شاشة الحوار تضع النص داخل viewport بشريط تمرير،
    وعرض النص فيها أضيق من gui.dialogue_width الذي كنا نفرضه؛ واسم المتحدث Mark ظهر «علامة»."""

    class _Node(object):
        def __init__(self, name="", keyword=(), children=(), entries=None):
            self.name, self.keyword, self.children = name, list(keyword), list(children)
            if entries is not None:
                self.entries = entries

    def _run(self, make):
        import textwrap
        src = APP.RENPY_SCRIPT
        block = textwrap.dedent(src[src.index("init 1000 python:") + len("init 1000 python:\n"):].split("\n\'\'\'")[0])
        ns = types.SimpleNamespace
        st = ns(**{n: ns() for n in ("say_dialogue", "namebox", "nvl_dialogue", "history_text", "default")})
        st.say_dialogue.size = 60
        diag = []
        screen = ns(ast=make(self._Node))
        g = {"config": ns(screen_width=3840, say_arguments_callback=None, character_id_prefixes=[]), "style": st,
             "gui": ns(dialogue_xpos=804, dialogue_width=2232, name_xpos=720, text_size=60, scrollbar_size=36),
             "renpy": ns(display=ns(screen=ns(get_screen_variant=lambda n, *a: screen if n == "say" else None))),
             "_ar_wrap_n": [0], "_ar_wrap_w": [0], "_ar_measure": lambda t: 10, "_ar_diag": diag.append,
             "mark": ns(what_args={}, mode="adv")}
        exec(block, g)
        self.assertFalse([d for d in diag if "error" in d], diag)
        _, kw = g["config"].say_arguments_callback(None, "hi")
        return g, kw

    def _what(self, N, **kw):
        return N("text", [("id", '"what"')] + list(kw.items()))

    def _assert_width(self, g, kw, w):
        self.assertEqual((kw["what_xminimum"], kw["what_min_width"], kw["what_xmaximum"]), (w, w, w))
        self.assertEqual((g["style"].say_dialogue.min_width, g["style"].say_dialogue.xminimum), (w, w))
        self.assertEqual(g["mark"].what_args["xmaximum"], w)
        self.assertEqual(g["_ar_wrap_w"][0], w)

    def test_text_in_viewport_keeps_its_own_width(self):
        g, kw = self._run(lambda N: N("say", children=[N("window", [("id", '"window"')], [
            N("if", entries=[("who", N("", children=[N("text", [("id", '"who"')])]))]),
            N("viewport", [("xsize", "gui.dialogue_width"), ("scrollbars", '"vertical"')],
              [self._what(N, xpos="0", xsize="gui.dialogue_width - gui.scrollbar_size")])])]))
        self._assert_width(g, kw, 2196)
        self.assertNotIn("what_xpos", kw)  # مكان النص يحدده الـ viewport
        self.assertNotIn("what_xanchor", kw)

    def test_viewport_width_less_its_scrollbar(self):
        """بلا عرض للنص نفسه: عرض الـ viewport ناقص شريط التمرير، ولو كان داخل شرط."""
        g, kw = self._run(lambda N: N("say", children=[N("if", entries=[("x", N("", children=[
            N("viewport", [("xsize", "2000"), ("scrollbars", '"vertical"')], [self._what(N)])]))])]))
        self._assert_width(g, kw, 1964)

    def test_usual_say_screen_unchanged(self):
        for make in (lambda N: N("say", children=[N("window", (), [self._what(N)])]), lambda N: None):
            g, kw = self._run(make)
            self._assert_width(g, kw, 2232)
            self.assertEqual((kw["what_xpos"], kw["what_xanchor"]), (804, 0.0))

    def test_unreadable_width_falls_back(self):
        g, kw = self._run(lambda N: N("say", children=[N("viewport", [("xsize", "local_w")],
                                                         [self._what(N, xsize="local_w - 5")])]))
        self._assert_width(g, kw, 2196)  # أضيق من العرض الكامل بشريط تمرير: لا يُقطع حرف

    def _game(self, defs):
        """لعبة فيها .rpyc فقط، كما في اللعبة نفسها."""
        import pickle
        import zlib
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        gd = os.path.join(root, "game")
        os.makedirs(gd)
        mod = types.ModuleType("renpy.ast")
        # كما يحفظه Ren'Py 8: حالة PyCode صف، والكود فيه نص عادي
        cls = type("PyCode", (object,), {"__module__": "renpy.ast",
                                         "__getstate__": lambda o: (1, o.source, ("script.rpy", 1), "exec", 3)})
        mod.PyCode = cls
        objs = []
        for d in defs:
            o = cls()
            o.source = d
            objs.append(o)
        with mock.patch.dict(sys.modules, {"renpy": types.ModuleType("renpy"), "renpy.ast": mod}):
            raw = zlib.compress(pickle.dumps(({}, objs), 2))
        with open(os.path.join(gd, "script.rpyc"), "wb") as f:
            f.write(raw)
        return root, gd

    def _names(self, defs, texts, mem, tr, mine=None):
        root, gd = self._game(defs)
        proj = APP.Project()
        proj.files = [{"path": gd, "root": root, "handler": None, "entries": [(str(i), t) for i, t in enumerate(texts)]}]
        proj.memory = dict(mem)
        asked = []

        def translit(names, cfg):
            asked.append(list(names))
            return {n: tr[n] for n in names if n in tr}
        info = {"root": root, "engine": "renpy", "game_dir": gd}
        with mock.patch.object(APP, "transliterate_names", translit), \
                mock.patch.object(APP, "manual_load", lambda r: dict(mine or {})):
            pairs = APP.ensure_names(info, proj, {"auto_names": True})
            again = APP.Project()
            again.files, again.memory = proj.files, dict(mem)
            APP.ensure_names(info, again, {"auto_names": True})
        self.assertEqual(again.memory, proj.memory)  # محفوظ: التعريب التالي مثله
        return dict(pairs), proj.memory, asked

    def test_speaker_mark_is_a_name(self):
        pairs, mem, asked = self._names(
            ['Character("Mark", color="#fff")', 'Character("Chloe")', 'Character("Mom")', 'Character("[name]")'],
            ["Mark", "Chloe", "Mom", "Mark my words."],
            {"Mark": "علامة", "Chloe": "كلوي!", "Mom": "أمي", "Mark my words.": "تذكر كلامي."},
            {"Mark": "مارك", "Chloe": "كلوي", "Mom": "موم"})
        self.assertEqual(mem["Mark"], "مارك")
        self.assertEqual(mem["Chloe"], "كلوي")
        self.assertEqual(mem["Mom"], "أمي")  # صفة لا اسم: بمعناها
        self.assertEqual(mem["Mark my words."], "تذكر كلامي.")
        self.assertNotIn("Mark", pairs)  # كلمة عادية أيضاً: لا تُثبَّت داخل الجمل
        self.assertEqual(pairs.get("Chloe"), "كلوي")
        self.assertEqual(asked, [["Chloe"], ["Mark"]])  # لا طلب جديد في التعريب التالي

    GAME = ["""
def safe_character_creation(name, color):
    try:
        return Character(name if name and name.strip() else "Unknown", color=color)
    except:
        return Character("Unknown", color=color)
""", """
gg = safe_character_creation(player_name if 'player_name' in store.__dict__ else "Mark", "#581717")
police = safe_character_creation(police_name if 'police_name' in store.__dict__ else "Policewoman", "#7aa7ff")
lera = safe_character_creation("Lera", "#f0a0d0")
friend = safe_character_creation(friend_name, "#486e3d")
""", 'friend_name = "Max"', 'player_name = _return.strip() or "Mark"', 'room_name = "Gallery"', 'name = "Kitchen"',
            'pose = show_character("Happy")', 'hero = Character("[hero_name]")', 'hero_name = "Bill"']

    def _speakers(self, **files):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        for n, t in files.items():
            with open(os.path.join(root, n + ".rpy"), "w", encoding="utf-8") as f:
                f.write(t)
        return set(APP.renpy_speakers({"engine": "renpy", "game_dir": root}))

    def test_names_through_the_game_own_function(self):
        """اللعبة نفسها: شخصياتها من دالة تلف Character، واسم كل واحدة في متغير."""
        got = set(APP.renpy_speakers({"engine": "renpy", "game_dir": self._game(self.GAME)[1]}))
        self.assertLessEqual({"Mark", "Lera", "Max", "Bill"}, got)
        self.assertFalse({"Gallery", "Kitchen", "Happy"} & got, got)
        names = APP.find_names({"engine": "renpy", "game_dir": "", "speakers": list(got)})
        self.assertNotIn("Policewoman", names)  # وظيفة: بمعناها
        self.assertIn("Lera", names)

    def test_names_from_plain_scripts(self):
        got = self._speakers(a='default mc_name = "Mark"\ndefine m = Character("[mc_name]", color="#fff")\n'
                               'define c = Character(_("Chloe"), what_prefix=\'"\')\n    show_name = "Gallery"\n',
                             b="define j = Character('Jack')\n$ x = _('Kitchen')\n")
        self.assertEqual(got & {"Mark", "Chloe", "Jack", "Gallery", "Kitchen"}, {"Mark", "Chloe", "Jack"})

    def test_speaker_translated_only_while_playing(self):
        """اسم لا يظهر في النصوص المستخرجة (قيمة متغير): تُصحَّح ترجمته المحفوظة أيضاً، ويُكتب قبل أن يُترجم بمعناه."""
        tr = {"Mark": "مارك", "Lera": "ليرا", "Max": "ماكس", "Bill": "بيل"}
        _, mem, _ = self._names(self.GAME, ["Hello."], {"Mark": "علامة"}, tr)
        self.assertEqual({k: mem.get(k) for k in tr}, tr)

    def test_word_that_is_not_a_speaker_keeps_its_meaning(self):
        _, mem, _ = self._names(['Character("Chloe")'], ["Mark"], {"Mark": "علامة"}, {"Mark": "مارك", "Chloe": "كلوي"})
        self.assertEqual(mem["Mark"], "علامة")

    def test_player_correction_wins(self):
        _, mem, _ = self._names(['Character("Mark")'], ["Mark"], {"Mark": "ماركو"}, {"Mark": "مارك"}, {"Mark": "ماركو"})
        self.assertEqual(mem["Mark"], "ماركو")


class NatsumiOneLineTexts(unittest.TestCase):
    """تقرير Natsumi and the Absurd Academy (RPG Maker MV): خيار طويل قُسم سطرين فوق الذي بعده، وشرط الخيار if(…)
    تُرجم فظهر نصاً وظهرت خيارات مخفية، واسم المكان فوق الباب وسطر المال بقيا بالإنجليزي لأنهما داخل أوامر إضافات."""
    LONG = "Very sturdy shoes (Improves agility)(15000 Yen)"
    LONG_AR = "أحذية متينة للغاية (تحسين خفة الحركة)(15000 ين)"
    MODE = "reshape_reverse_lro"

    def _run(self, lst, memory, plugins=("EventInformation",)):
        """يستخرج من قائمة أوامر، ويكتبها بترجمات معطاة. يعيد (النصوص المستخرجة، الأوامر بعد الكتابة)."""
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, "data"))
        os.makedirs(os.path.join(d, "js"))
        _write(os.path.join(d, "js", "plugins.js"), "var $plugins =\n[\n" + ",\n".join(
            '{"name":"%s","status":true,"description":"","parameters":{}}' % n for n in plugins) + "\n];\n")
        fp = os.path.join(d, "data", "Map001.json")
        _write(fp, json.dumps({"events": [{"pages": [{"list": lst}]}]}))
        h = APP.RpgMakerHandler()
        p = APP.Project()
        p.files = [{"path": fp, "root": d, "handler": h, "entries": h.extract(fp), "out": fp}]
        p.memory = dict(memory)
        p.export("", self.MODE, 40, log=lambda *_: None)
        return p.sources(), json.loads(_read(fp))["events"][0]["pages"][0]["list"]

    def test_long_choice_stays_on_one_line(self):
        src, out = self._run([{"code": 102, "parameters": [[self.LONG, "Cancel"], 1]},
                              {"code": 402, "parameters": [0, self.LONG]},
                              {"code": 401, "parameters": [self.LONG]}], {self.LONG: self.LONG_AR})
        self.assertNotIn("\n", out[0]["parameters"][0][0])
        self.assertNotIn("\n", out[1]["parameters"][1])
        self.assertIn("\n", out[2]["parameters"][0])  # نافذة الحوار تبقى تُلف

    def test_choice_condition_is_code(self):
        a, b, c = "if(v[60]>=99)", "Taser(4000 Yen)if(v[60]>=99)", "en(!s[3]) Buy"
        src, out = self._run([{"code": 102, "parameters": [[a, b, c, "Buy if(you want)"], 1]}],
                             {"Taser(4000 Yen)": "صاعق (4000 ين)", "Buy": "شراء"})
        self.assertEqual(src, ["Taser(4000 Yen)", "Buy", "Buy if(you want)"])
        got = out[0]["parameters"][0]
        self.assertEqual(got[0], a)
        self.assertIn("if(v[60]>=99)", got[1])
        self.assertEqual(got[1].replace("if(v[60]>=99)", ""), APP.arabize("صاعق (4000 ين)", self.MODE))
        self.assertEqual(got[2], "en(!s[3])" + APP.arabize("شراء", self.MODE))

    def test_event_label(self):
        lst = [{"code": 108, "parameters": ["info:Health_Center"]}, {"code": 408, "parameters": ["infoMove:0,0"]},
               {"code": 108, "parameters": ["info:School Entrance,40 infoMove:5,-20"]}]
        src, out = self._run(lst, {"Health Center": "المركز الصحي", "School Entrance": "مدخل: المدرسة, هنا"})
        self.assertEqual(src, ["Health Center", "School Entrance"])
        t = out[0]["parameters"][0]
        self.assertEqual(t, "info:" + APP.arabize("المركز الصحي", self.MODE).replace(" ", "\u00a0"))
        self.assertEqual(out[1]["parameters"][0], "infoMove:0,0")
        # الإضافة تقسم السطر عند المسافة والفاصلة والنقطتين: لا يبقى منها شيء داخل الاسم
        m = re.fullmatch(r"info:([^ ,:]+),40 infoMove:5,-20", out[2]["parameters"][0])
        self.assertTrue(m and H.has_arabic(m.group(1)), out[2])

    def test_comments_untouched_without_plugin(self):
        lst = [{"code": 108, "parameters": ["info:Health_Center"]}]
        self.assertEqual(self._run(lst, {"Health Center": "المركز الصحي"}, plugins=()), ([], lst))

    def test_popup_text(self):
        pre = "PSM_SHOW_POPUP 1 1 0 400 -1 "
        lst = [{"code": 356, "parameters": [pre + "\u3000Money:\\_\\v[17]\\_Yen -c"]},
               {"code": 356, "parameters": ["PSM_ERASE_POPUP 9 0"]}, {"code": 356, "parameters": ["CommonSave load"]}]
        src, out = self._run(lst, {"Money: \\v[17] Yen": "المال: \\v[17] ين"})
        self.assertEqual(src, ["Money: \\v[17] Yen"])
        t = out[0]["parameters"][0]
        self.assertTrue(t.startswith(pre + "\u3000") and t.endswith(" -c"), t)
        self.assertEqual(len(t.split(" ")), 8, t)  # الأمر يُقسم عند المسافة: النص معامل واحد
        self.assertIn("\\v[17]", t)
        self.assertTrue(H.has_arabic(t))
        self.assertEqual(out[1:], lst[1:])

    def test_popup_split_words_joined(self):
        pop = "PSM_SHOW_POPUP 6 3 90 530 -1 "
        src, _ = self._run([{"code": 401, "parameters": ["My stamina rises"]},
                            {"code": 356, "parameters": [pop + "Agility\\_\\_increased!"]},
                            {"code": 356, "parameters": [pop + "Ag\\_ility\\_\\v[28]"]},
                            {"code": 356, "parameters": [pop + "Stam\\_ina(Atk)\\_\\v[13]"]},
                            {"code": 356, "parameters": [pop + "Ero\\_\\_greatly\\_\\_decreased!"]}], {})
        self.assertEqual(src[1:], ["Agility increased!", "Agility \\v[28]", "Stamina(Atk) \\v[13]", "Ero greatly decreased!"])

    def test_choice_wider_than_window_shrinks(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node غير موجود")
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, "js"))
        _write(os.path.join(d, "js", "plugins.js"), "var $plugins =\n[\n];\n")
        self.assertTrue(APP.install_rpgm_live(d, d, self.MODE, 40, log=lambda m: None))
        js = os.path.join(d, "js", "plugins", "Arabizer_Live.js")
        code = """
const vm=require('vm'),fs=require('fs');
const c=vm.createContext({setInterval(){},log:[]});c.window=c;
vm.runInContext(`
function Window_Base(){this.contents={fontSize:28,height:100};}
Window_Base.prototype.resetFontSettings=function(){this.contents.fontSize=28;};
Window_Base.prototype.drawTextEx=function(t,x,y){this.resetFontSettings();var w=t.length*this.contents.fontSize;
  if(y<100)log.push([this.contents.fontSize,w]);return w;};
Window_Base.prototype.textWidthEx=function(t){return this.drawTextEx(t,0,this.contents.height);};
function Window_ChoiceList(){Window_Base.call(this);}
Window_ChoiceList.prototype=Object.create(Window_Base.prototype);
Window_ChoiceList.prototype.itemRectForText=function(){return {x:0,y:0,width:560};};
Window_ChoiceList.prototype.commandName=function(i){return (i?'\\ufe8e'.repeat(40):'\\ufe8e'.repeat(10));};
Window_ChoiceList.prototype.drawItem=function(i){var r=this.itemRectForText(i);this.drawTextEx(this.commandName(i),r.x,r.y);};
`,c);
vm.runInContext(fs.readFileSync(%s,'utf8'),c);
vm.runInContext('var w=new Window_ChoiceList();w.drawItem(0);w.drawItem(1);w.drawItem(0);',c);
console.log(JSON.stringify(c.log));""" % json.dumps(js)
        r = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), "[[28,280],[14,560],[28,280]]", r.stderr[-800:])


_EPIC_STUB = r'''
import json, os, sys, time
C = os.environ["LEGENDARY_CONFIG_PATH"]
def load(n, d=None):
    p = os.path.join(C, n)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d
def main():
    a, web = sys.argv[1:], load("web.json")
    u = load("user.json")
    with open(os.path.join(C, "seen.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"args": a, "user": u, "mode": os.stat(os.path.join(C, "user.json")).st_mode & 0o777}) + "\n")
    say = lambda t: print("[cli] INFO: " + t, file=sys.stderr, flush=True)
    if "sync-saves" in a:  # السحابة مجلد: لكل نسخة ملف باسمها، وترتيب وصولها في أوله
        import time as tm
        rec, sky = load("installed.json")[a[a.index("sync-saves") + 1]], os.path.join(C, "..", "..", "..", "..", "sky")
        have = sorted((json.load(open(os.path.join(sky, n), encoding="utf-8")), n) for n in os.listdir(sky)) if os.listdir(sky) else []
        assert load("metadata/Fig.json") and os.environ["TZ"] == "UTC0"
        if "--force-download" in a:
            (_n, fs), name = have[-1]
            say('Downloading "Fig/manifests/%s"...' % name)
            for r, x in fs.items():
                p = os.path.join(rec["save_path"], *r.split("/"))
                os.makedirs(os.path.dirname(p), exist_ok=True)
                if x == "CUT":
                    print("[Core] ERROR: Download failed, status code: 404", file=sys.stderr)
                open(p, "w", encoding="utf-8").write(x)
            return say("Successfully completed savegame download.")
        fs, new = {}, 0
        for dp, _d, ns in os.walk(rec["save_path"]):
            for n in ns:
                p = os.path.join(dp, n)
                fs[os.path.relpath(p, rec["save_path"]).replace(os.sep, "/")] = open(p, encoding="utf-8").read()
                new = max(new, os.stat(p).st_mtime)
        if os.path.exists(os.path.join(sky, "..", "cut")):
            fs = {k: "CUT" for k in fs}
        json.dump([len(have), fs], open(os.path.join(sky, tm.strftime("%Y.%m.%d-%H.%M.%S", tm.gmtime(new)) + ".manifest"), "w", encoding="utf-8"))
        return say("Finished uploading savegame.")
    if "launch" in a:
        app = a[a.index("launch") + 1]
        if web.get("down") and "--offline" not in a:
            raise SystemExit("no network")
        print("loading")
        print(json.dumps({"game_parameters": ["-game", '"-name=a b"'], "user_parameters": [],
                          "egl_parameters": [] if "--offline" in a else ["-AUTH_PASSWORD=SECRET1", "-epicapp=" + app]}))
        return
    how = "repair" if "repair" in a else "install"
    app = a[a.index(how) + 1]
    g, ins, old = web["games"].get(app), load("installed.json", {}), load("man-%s.json" % app, {})
    if web.get("say") or not g:
        print(web.get("say") or "[cli] ERROR: Could not find", file=sys.stderr)
        return
    dest = ins[app]["install_path"] if app in ins else os.path.join(a[a.index("--base-path") + 1], a[a.index("--game-folder") + 1])
    here = lambda rel: open(os.path.join(dest, rel)).read() if os.path.exists(os.path.join(dest, rel)) else None
    os.makedirs(os.path.join(C, "metadata"), exist_ok=True)
    os.makedirs(dest, exist_ok=True)
    for n, x in web["games"].items():
        json.dump({"app_name": n, "app_title": x["title"], "asset_infos": {"Windows": {}}, "metadata": x["meta"]},
                  open(os.path.join(C, "metadata", n + ".json"), "w", encoding="utf-8"))
    if how == "repair":
        print("Verification progress: 1/2 (50.0%) [1.0 MiB/s]\t\r", end="", flush=True)
        n = [r for r, t in old.items() if here(r) != t]
        if n:
            print("[cli] ERROR: Verification failed, %d file(s) corrupted, 0 file(s) are missing." % len(n), file=sys.stderr)
        new = {r: t for r, t in g["files"].items() if here(r) != t}
    else:
        new = {r: t for r, t in g["files"].items() if old.get(r) != t or here(r) is None}
        for r in new:  # كالأداة الحقيقية: تبني الجديد من القديم في مكانه ولا تنظر فيه
            if r in old and here(r) not in (None, old[r]):
                new[r] = "CORRUPT"
    if app in ins and not new:
        say("Download size is 0, the game is either already up to date or has not changed. Exiting...")
        return
    say("Download size: 10.00 MiB (Compression savings: 1%)")
    for r in old:
        if r not in g["files"]:
            os.remove(os.path.join(dest, r))
    for i, (rel, text) in enumerate(new.items()):
        p = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(text)
        if web.get("fail"):
            print("[DLManager] CRITICAL: Writing for %s failed!" % rel, file=sys.stderr)
        say(" - Downloaded: %.2f MiB, Written: 1.00 MiB" % (5.0 * (i + 1)))
        if web.get("hang"):
            time.sleep(60)
    say("All done! Download manager quitting...")
    json.dump(g["files"], open(os.path.join(C, "man-%s.json" % app), "w", encoding="utf-8"))
    ins[app] = {"app_name": app, "install_path": dest, "version": g.get("v", "1.4"), "executable": g.get("exe", ""), "platform": "Windows",
                "is_dlc": "mainGameItem" in g["meta"]}
    json.dump(ins, open(os.path.join(C, "installed.json"), "w", encoding="utf-8"))
'''


class EpicCloud(unittest.TestCase):
    """الحفظ السحابي لألعاب Epic بأداة وهمية تعمل عملية حقيقية: المزامنة نفسها فحصها GogCloud، وهنا ما يخص Epic."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home, self.sky = os.path.join(self.tmp, "u"), os.path.join(self.tmp, "sky")
        self.root = os.path.join(self.tmp, "Games", "Fig")
        self.saves = os.path.join(self.home, "Saved Games", "Fig", "acc1")
        epic = os.path.join(self.tmp, "epic")
        for d in (self.home, self.sky, self.root, os.path.join(epic, "config", "metadata"),
                  os.path.join(epic, "legendary-" + APP.LEGENDARY_VER, "legendary")):
            os.makedirs(d)
        self.net = None
        for n, v in (("CACHE_DIR", self.tmp), ("EPIC_HOME", epic), ("_sreq", self._list),
                     ("_store_token", lambda kind, left=0: APP._store_access.update({kind: ("TOK", time.time() + 7200)}) or "TOK"),
                     ("store_account", lambda k: {"name": "m", "id": "acc1"} if k == "epic" else None),
                     ("cloud_where", lambda e, r, make=False: ("windows", dict(APP._cloud_user_dirs(self.home), INSTALL=r)))):
            GogFiles._patch(self, n, v)
        old = dict(APP._store_access)
        self.addCleanup(lambda: (APP._store_access.clear(), APP._store_access.update(old)))
        _write(os.path.join(epic, "legendary-" + APP.LEGENDARY_VER, "legendary", "cli.py"), _EPIC_STUB)
        self.meta(CloudSaveFolder="{UserSavedGames}/Fig/{EpicID}", CloudIncludeList="*.sav,sub/", CloudExcludeList="tmp.sav")
        _write(APP._epic_cfg("installed.json"), json.dumps({"Fig": {"app_name": "Fig", "install_path": self.root, "version": "1"}}))

    def meta(self, **attrs):
        _write(APP._epic_cfg("metadata", "Fig.json"), json.dumps({"metadata": {
            "id": "c1", "customAttributes": {k: {"type": "STRING", "value": v} for k, v in attrs.items()}}}))

    def _list(self, url, headers=None, **k):
        self.assertTrue(url.endswith("/savesync/acc1/Fig/manifests/"), url)
        self.assertEqual(headers["Authorization"], "bearer TOK")
        if self.net:
            raise self.net
        out = {}
        for n in os.listdir(self.sky):
            with open(os.path.join(self.sky, n), encoding="utf-8") as f:
                out["acc1/savesync/Fig/manifests/" + n] = {"lastModified": "2026-12-31T00:00:%02dZ" % json.load(f)[0]}
        return {"files": out}

    def _put(self, rel, text, t=1_700_000_000):
        GogCloud._put(self, self.saves, rel, text, t)

    def _files(self, d=None):
        return GogCloud._files(self, d or self.saves)

    def _there(self, files, name="2026.12.20-10.00.00"):
        _write(os.path.join(self.sky, name + ".manifest"), json.dumps([len(os.listdir(self.sky)), files]))

    def _sky(self):
        """[(اسم النسخة، ملفاتها)] بترتيب وصولها."""
        out = []
        for n in os.listdir(self.sky):
            with open(os.path.join(self.sky, n), encoding="utf-8") as f:
                out.append((json.load(f), n[:-9]))
        return [(n, x[1]) for x, n in sorted(out, key=lambda v: v[0][0])]

    def _sync(self, **kw):
        return APP.cloud_sync("epic-Fig", {"path": self.root}, self.root, **kw)

    def _tool_runs(self):
        p = os.path.join(APP.EPIC_HOME, "saves", "Fig", "config", "seen.jsonl")
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as f:
            return [json.loads(x)["args"] for x in f]

    def test_up_quiet_change_and_filters(self):
        self.assertEqual(self._sync()["state"], "ok")  # لا حفظ في الجهتين
        self._put("a.SAV", "one")
        self._put("sub/x.dat", "two", 1_600_000_000)
        for n in ("log.txt", "tmp.sav"):
            self._put(n, "ليس حفظاً", 1_800_000_000)
        r = self._sync()
        self.assertEqual((r["state"], r["n"], r["backup"]), ("up", 2, None))
        self.assertEqual(self._sky(), [("2023.11.14-22.13.20", {"a.SAV": "one", "sub/x.dat": "two"})])  # الوقت وقت آخر حفظ بتوقيت غرينتش
        n = len(self._tool_runs())
        self.assertEqual((self._sync()["state"], len(self._tool_runs())), ("ok", n))  # لا جديد: القائمة وحدها بلا أداة
        self._put("a.SAV", "أقدم", 1_500_000_000)  # حفظ وقته أقدم مما في السحابة: يُرفع بوقت بعده، وإلا عدّه غيرنا قديماً
        r = self._sync()
        self.assertEqual((r["state"], self._files(r["backup"])), ("up", {"cloud/save/a.SAV": "one"}))
        self.assertEqual(self._sky()[-1][1], {"a.SAV": "أقدم", "sub/x.dat": "two"})
        self.assertGreater(self._sky()[-1][0], self._sky()[0][0])
        for a in self._tool_runs():  # الأداة لا ترى مجلد اللعبة، ودخول اللاعب لا يبقى
            self.assertNotIn(self.saves, a)
        home = os.path.join(APP.EPIC_HOME, "saves", "Fig")
        self.assertFalse(os.path.exists(os.path.join(home, "config", "user.json")))
        self.assertNotIn("save_path", APP.epic_ours()["Fig"])

    def test_down_conflict_and_choice(self):
        self._there({"a.sav": "cloud", "sub/x": "s"})
        with self.assertRaisesRegex(APP.StoreError, "تعمل الآن"):
            self._put("a.sav", "")
            os.remove(os.path.join(self.saves, "a.sav"))
            self._sync(busy=lambda: True)
        self.assertEqual((self._sync()["state"], self._files()), ("down", {"a.sav": "cloud", "sub/x": "s"}))
        self._put("a.sav", "mine", 1_700_009_000)
        self._put("log.txt", "log")
        self._there({"a.sav": "theirs"}, "2026.12.21-10.00.00")
        r = self._sync()
        self.assertEqual((r["state"], r["here"], r["cloud"]), ("conflict", 1_700_009_000, APP._cloud_time("2026-12-21T10:00:00Z")))
        self.assertEqual((self._files()["a.sav"], len(self._sky())), ("mine", 2))
        r = self._sync(keep="cloud")
        self.assertEqual(self._files(), {"a.sav": "theirs", "log.txt": "log"})  # ما ليس من الحفظ لا يُمس
        self.assertEqual(self._files(r["backup"]), {"device/save/a.sav": "mine", "device/save/sub/x": "s"})
        self._put("a.sav", "mine 2", 1_700_009_500)
        self._there({"a.sav": "theirs 2", "b.sav": "b"}, "2026.12.22-10.00.00")
        self.assertEqual(self._sync()["state"], "conflict")
        r = self._sync(keep="here")
        self.assertEqual((r["state"], self._sky()[-1][1], self._files()["a.sav"]), ("up", {"a.sav": "mine 2"}, "mine 2"))
        self.assertEqual(self._files(r["backup"]), {"cloud/save/a.sav": "theirs 2", "cloud/save/b.sav": "b"})
        self.assertEqual(self._sync()["state"], "ok")

    def test_upload_that_did_not_arrive_is_sent_again(self):
        self._put("a.sav", "one")
        self._sync()
        self._put("a.sav", "two", 1_700_000_500)
        _write(os.path.join(self.tmp, "cut"), "")
        with self.assertRaisesRegex(APP.StoreError, "كاملاً"):  # الأداة تقول «اكتمل» ولم يصل
            self._sync()
        os.remove(os.path.join(self.tmp, "cut"))
        self.assertEqual((self._files(), APP.cloud_state("epic-Fig")["need"]), ({"a.sav": "two"}, "retry"))
        r = self._sync()  # ليس اختلافاً: الناقصة نسختنا نحن
        self.assertEqual((r["state"], self._sky()[-1][1], self._files(r["backup"])), ("up", {"a.sav": "two"}, {"cloud/save/a.sav": "one"}))
        self.assertIsNone(APP.cloud_state("epic-Fig").get("sending"))
        self._there({"a.sav": "CUT"}, "2027.01.01-00.00.00")  # ناقصة من جهاز آخر: لا تُستبدل ولا يُستبدل بها
        with self.assertRaisesRegex(APP.StoreError, "ناقص"):
            self._sync()
        self.assertEqual((self._files(), len(self._sky())), ({"a.sav": "two"}, 4))

    def test_errors_keep_everything(self):
        self._put("a.sav", "one")
        for ex, say in ((APP.StoreError("HTTP 503", http=503), "سحابة Epic"), (APP.StoreError("انتهت جلسة Epic Games. ادخل من جديد."), "انتهت جلسة")):
            self.net = ex
            with self.assertRaisesRegex(APP.StoreError, say):
                self._sync()
        self.net = None
        with self.assertRaisesRegex(APP.StoreError, "أُوقفت"):
            self._sync(stop=lambda: True)
        self._put("a.sav", "")
        with self.assertRaisesRegex(APP.StoreError, "فارغة"):
            self._sync()
        self.assertEqual((self._sky(), self._files()), ([], {"a.sav": ""}))

    def test_places(self):
        w = dict(APP._cloud_user_dirs(self.home), INSTALL=self.root)

        def at(folder, os_="windows", where=w, **more):
            self.meta(**dict({"CloudSaveFolder_MAC" if os_ == "osx" else "CloudSaveFolder": folder}, **more))
            return (APP.epic_cloud_dirs("Fig", os_, where) or {}).get("save")
        u = lambda *x: os.path.join(self.home, *x)  # noqa: E731
        with mock.patch.object(os.path, "expanduser", lambda p: self.home if p == "~" else p):
            self.assertEqual(at("{AppData}/../LocalLow\\Dev/Game/"), u("AppData", "LocalLow", "Dev", "Game"))
            self.assertEqual(at("{UserDir}/My Games/X"), u("Documents", "My Games", "X"))
            self.assertEqual(at("{UserProfile}/x/{EpicID}"), u("x", "acc1"))
            self.assertEqual(at("{InstallDir}/Saves"), os.path.join(self.root, "Saves"))
            self.assertEqual(at("{InstallDir}", CloudIncludeList="save*.dat"), self.root)
            for bad in ("{AppData}", "{AppData}/..", "{UserDir}/.", "{UserProfile}/AppData", "{UserProfile}/../other", "{UserDir}/../../x",
                        "{InstallDir}", "{InstallDir}/../x", "{New}/x", "{AppData}/%X%/y", "C:/x", "Saves", ""):
                self.assertIsNone(at(bad), bad)
            self.assertIsNone(at("{InstallDir}", CloudIncludeList="*.*"))
            self.assertIsNone(at("{AppData}/x", where={"INSTALL": self.root}))  # لعبة بمشغّل أصلي: مجلدها وحده معروف
            m = {"INSTALL": self.root, "HOME": self.home, "DOCUMENTS": u("Documents"), "APPLICATION_SUPPORT": u("Library", "Application Support")}
            self.assertEqual(at("{AppData}/Loop", "osx", m), u("Library", "Application Support", "Loop"))
            self.assertIsNone(at("{UserLibrary}", "osx", m))
        self.meta(CloudSaveFolder="{AppData}/x")
        self.assertIsNone(APP.epic_cloud_dirs("Fig", "osx", m))  # نسخة الماك بلا حفظ سحابي
        self.assertTrue(APP.epic_cloud_has("Fig"))
        self.meta()
        self.assertFalse(APP.epic_cloud_has("Fig") or APP.epic_cloud_has("None"))


class EpicFiles(unittest.TestCase):
    """ألعاب Epic بأداة Legendary: أداة وهمية تعمل عملية حقيقية. التثبيت والإيقاف والإلغاء والتشغيل، ودخول اللاعب لا يبقى ولا يُكتب."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        home = os.path.join(self.tmp, "epic")
        for n, v in (("CACHE_DIR", self.tmp), ("STORES_FILE", os.path.join(self.tmp, "stores.json")), ("EPIC_HOME", home),
                     ("DL_STATE", os.path.join(self.tmp, "dl.json")), ("DL_BACKOFF", (0.01,)),
                     ("_store_token", lambda kind, left=0: APP._store_access.update({kind: ("TOK", time.time() + 7200)}) or "TOK"),
                     ("store_account", lambda k: {"name": "Moayad E", "id": "acc1"} if k == "epic" else None)):
            self._patch(n, v)
        self._patch("_epic_vers", {})
        self._patch("lib_set", lambda *a, **k: None)
        self._patch("_sreq", lambda url, **k: [{"appName": n, "buildVersion": g.get("v", "1.4")} for n, g in self.games.items()])
        self._patch("dl_game_busy", [None])
        old = dict(APP._store_access)
        self.addCleanup(lambda: (APP._store_access.clear(), APP._store_access.update(old)))
        _write(os.path.join(self._mk(home, "legendary-" + APP.LEGENDARY_VER, "legendary"), "cli.py"), _EPIC_STUB)
        self.cfg = self._mk(home, "config")
        self.root = os.path.join(self.tmp, "Games")
        self.dest = os.path.join(self.root, "Fig")
        self.games = {"Fig": {"title": "Fig", "exe": "bin/Fig.exe", "meta": {"id": "c1"},
                              "files": {"bin/Fig.exe": "MZ", "data.pak": "x"}},
                      "FigDlc": {"title": "Fig Extra", "meta": {"id": "c2", "mainGameItem": {"id": "c1"}}, "files": {"dlc/e.pak": "d"}}}
        self.web()
        APP.dl_enqueue({"store": "epic", "id": "Fig", "key": "epic:Fig", "title": "Fig", "works": ["windows"]},
                       opts={"dest_root": self.root})

    def _mk(self, *p):
        d = os.path.join(*p)
        os.makedirs(d, exist_ok=True)
        return d

    _patch = GogFiles._patch

    def web(self, **k):
        _write(os.path.join(self.cfg, "web.json"), json.dumps(dict(k, games=self.games)))

    def seen(self):
        with open(os.path.join(self.cfg, "seen.jsonl"), encoding="utf-8") as f:
            return [json.loads(x) for x in f]

    def run_it(self, stop=lambda: False, progress=None):
        return APP.dl_run("epic:Fig", stop, progress)

    def test_install_with_its_dlc(self):
        prog = []
        dest, msg = self.run_it(progress=lambda a, b: prog.append((a, b)))
        self.assertEqual(dest, self.dest)
        self.assertIn("ثُبّتت", msg)
        j = APP.dl_load()["epic:Fig"]
        self.assertEqual((j["status"], j["installed_ver"], j["epic_files"], j["os"]), ("done", "1.4", True, "windows"))
        self.assertIsNone(j["fresh"])
        self.assertTrue(os.path.isfile(os.path.join(dest, "dlc", "e.pak")))
        self.assertIn((5 << 20, 10 << 20), prog)
        self.assertEqual(APP.epic_game_for(os.path.join(dest, "bin"))[0], "Fig")
        self.assertEqual(APP.epic_game_for(dest + "2"), (None, None))
        e = {"path": dest, "source": "Epic"}
        self.assertEqual(APP.find_launch(e)["target"], os.path.join(dest, "bin", "Fig.exe"))
        shutil.rmtree(dest)  # حُذفت: التثبيت من جديد ينزّلها ولا تظنها الأداة مثبتة
        APP.epic_forget_gone()
        self.assertEqual(APP.epic_ours(), {})

    def test_session_is_short_and_removed(self):
        self.run_it()
        for x in self.seen():
            self.assertEqual((x["user"]["access_token"], x["user"]["refresh_token"], x["user"]["account_id"]), ("TOK", "", "acc1"))
            if os.name != "nt":
                self.assertEqual(x["mode"], 0o600)
            self.assertNotIn("--import", x["args"])
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "user.json")))
        with open(os.path.join(self.cfg, "config.ini"), encoding="utf-8") as f:
            self.assertIn("disable_update_check = true", f.read())

    def test_stop_then_resume_and_cancel(self):
        self.web(hang=True)
        go = []
        t0 = time.time()
        self.assertEqual(self.run_it(lambda: bool(go), lambda a, b: a and go.append(1)), (None, None))
        self.assertLess(time.time() - t0, 25)  # أوقفت العملية نفسها ولم تُنتظر
        self.assertEqual(APP.dl_load()["epic:Fig"]["status"], "paused")
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "user.json")))
        self.web()
        self.assertEqual(self.run_it()[0], self.dest)  # المجلد نفسه، لا «(Epic)» ثانٍ
        APP.dl_cancel("epic:Fig")
        self.assertTrue(os.path.isdir(self.dest))  # مثبتة: الإلغاء لا يمسها

    def _read(self, *p):
        with open(os.path.join(self.dest, *p)) as f:
            return f.read()

    def _arabized(self):
        """لعبة مثبتة ومعرّب فيها ملفان، وأضاف التعريب ملفاً ثالثاً."""
        self.games["Fig"]["files"].update({"a.txt": "A1", "b.txt": "B1", "old.txt": "x"})
        self.web()
        self.run_it()
        for n in ("a.txt", "b.txt"):
            os.makedirs(os.path.join(self.dest, APP.BACKUP_DIR), exist_ok=True)
            os.replace(os.path.join(self.dest, n), os.path.join(self.dest, APP.BACKUP_DIR, n))
            _write(os.path.join(self.dest, n), "عربي")
        _write(os.path.join(self.dest, "ours.txt"), "ours")
        _write(os.path.join(self.dest, APP.BACKUP_DIR, "installed.json"), '["ours.txt"]')

    def _new(self, v, **files):
        self.games["Fig"].update(v=v, files=dict(self.games["Fig"]["files"], **files))
        APP._epic_vers.clear()

    def test_update_keeps_the_arabic(self):
        self._arabized()
        self.assertEqual(APP.dl_check_updates(), [])
        self._new("1.5", **{"a.txt": "A2", "n.txt": "N"})
        self.games["Fig"]["files"].pop("old.txt")
        self.web()
        self.assertEqual(APP.dl_check_updates(), ["epic:Fig"])
        self.assertEqual(APP.dl_load()["epic:Fig"]["update_ver"], "1.5")
        self.assertEqual(self.run_it()[1], "✔ حُدّثت اللعبة.")
        j = APP.dl_load()["epic:Fig"]
        self.assertEqual((j["did"], j["installed_ver"], j["changed"], j["update_ver"], j["part"]), ("update", "1.5", 1, None, None))
        self.assertEqual((self._read("a.txt"), self._read(APP.BACKUP_DIR, "a.txt")), ("A2", "A2"))  # يُعاد تعريبه من الذاكرة
        self.assertEqual((self._read("b.txt"), self._read(APP.BACKUP_DIR, "b.txt")), ("عربي", "B1"))
        self.assertEqual((self._read("n.txt"), self._read("ours.txt")), ("N", "ours"))
        self.assertFalse(os.path.exists(os.path.join(self.dest, "old.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.dest, APP.ORIG_STASH)))
        self.assertEqual(APP.dl_check_updates(), [])

    def test_new_dlc_version_is_an_update(self):
        self.run_it()
        self.games["FigDlc"].update(v="2", files={"dlc/e.pak": "d2"})
        self.web()
        APP._epic_vers.clear()
        self.assertEqual(APP.dl_check_updates(), ["epic:Fig"])
        self.run_it()
        self.assertEqual(self._read("dlc", "e.pak"), "d2")
        self.assertEqual(APP.dl_check_updates(), [])

    def test_verify(self):
        self._arabized()
        said = []
        self._patch("dl_update", lambda k, _f=APP.dl_update, **a: said.append(a.get("net")) or _f(k, **a))
        APP.dl_update("epic:Fig", verify=True)
        self.assertEqual(self.run_it()[1], "كل ملفات اللعبة سليمة.")
        self.assertIn("يتحقق من الملفات 50٪", said)
        self.assertEqual((self._read("a.txt"), APP.dl_load()["epic:Fig"]["changed"]), ("عربي", 0))
        _write(os.path.join(self.dest, "data.pak"), "broken")
        APP.dl_update("epic:Fig", verify=True)
        self.assertEqual(self.run_it()[1], "أُصلح ملف واحد.")
        self.assertEqual((self._read("data.pak"), self._read("a.txt")), ("x", "عربي"))
        self.assertIsNone(APP.dl_load()["epic:Fig"]["verify"])

    def test_update_stopped_midway(self):
        self._arabized()
        self._new("1.5", **{"a.txt": "A2", "data.pak": "y"})
        self.web(hang=True)
        go = []
        self.assertEqual(self.run_it(lambda: bool(go), lambda a, b: a and go.append(1)), (None, None))
        self.assertEqual(APP.dl_load()["epic:Fig"]["part"], "install:1.5")  # يُنبَّه قبل اللعب
        self.assertEqual(self._read("b.txt"), "عربي")
        self._new("1.6", **{"b.txt": "B3"})  # صدرت نسخة ثالثة: ما على الجهاز خليط، فتُقرأ الملفات كلها
        self.web()
        self.run_it()
        self.assertIn("repair", self.seen()[-2]["args"] + self.seen()[-1]["args"])
        self.assertEqual([self._read(x) for x in ("a.txt", "b.txt", "data.pak")], ["A2", "B3", "y"])
        self.assertIsNone(APP.dl_load()["epic:Fig"]["part"])

    def test_program_died_during_the_update(self):
        self._arabized()
        APP.epic_arabic_off("Fig", self.dest)
        self.assertEqual(self._read("a.txt"), "A1")
        _write(os.path.join(self.dest, "a.txt"), "A2 new")
        APP.dl_cancel("epic:Fig")
        self.assertEqual((self._read("a.txt"), self._read(APP.BACKUP_DIR, "a.txt"), self._read("b.txt")), ("A2 new", "A2 new", "عربي"))
        APP.orig_mode_set(self.dest, True)  # ضغطة اللاعب «العب بدون تعريب» بعدها: لا تُحسب تحديثاً
        _write(os.path.join(self.dest, "b.txt"), "B1")
        APP.epic_arabic_on("Fig", self.dest)
        self.assertEqual(self._read("b.txt"), "عربي")

    def test_running_game_is_not_touched(self):
        self._arabized()
        self._new("1.5", **{"a.txt": "A2"})
        self.web()
        APP.dl_game_busy[0] = lambda d: "اللعبة تعمل الآن."
        self.assertEqual(self.run_it(), (None, "اللعبة تعمل الآن."))
        self.assertEqual(self._read("a.txt"), "عربي")

    def test_failed_write_is_not_an_install(self):
        self.web(fail=True)
        self.assertIsNone(self.run_it()[0])  # الأداة تسجلها مثبتة وتخرج بلا خطأ
        self.assertEqual(APP.dl_load()["epic:Fig"]["status"], "error")
        self.web()
        self.assertEqual(self.run_it()[0], self.dest)
        self.assertEqual([x["args"][1] for x in self.seen()][:2], ["install", "repair"])

    def test_cancel_removes_the_unfinished_folder(self):
        self.web(hang=True)
        go = []
        self.run_it(lambda: bool(go), lambda a, b: a and go.append(1))
        self.assertTrue(os.path.isdir(self.dest))
        APP.dl_cancel("epic:Fig")
        self.assertFalse(os.path.exists(self.dest))

    def test_other_game_with_the_same_folder(self):
        _write(os.path.join(self._mk(self.dest), "mine.txt"), "x")
        self.web(hang=True)
        go = []
        self.run_it(lambda: bool(go), lambda a, b: a and go.append(1))
        self.assertTrue(os.path.isdir(self.dest + " (Epic)"))
        APP.dl_cancel("epic:Fig")
        self.assertEqual(os.listdir(self.dest), ["mine.txt"])
        self.assertFalse(os.path.exists(self.dest + " (Epic)"))

    def test_reasons(self):
        for said, want in (("ERROR: The game is on a third-party store: UbisoftConnect", "Ubisoft Connect"),
                           ("ERROR: Not enough available disk space! 1.00 GiB < 3.00 GiB", "المساحة لا تكفي"),
                           ("ERROR: No write access to x", "مكاناً آخر"), ("ERROR: boom", "انقطع التنزيل")):
            self.web(say=said)
            dest, msg = self.run_it()
            self.assertIsNone(dest)
            self.assertIn(want, msg)
            self.assertEqual(APP.dl_load()["epic:Fig"]["status"], "error")

    def test_launch_args(self):
        args, note = APP.epic_launch_args("Fig")
        self.assertEqual((args, note), (["-game", "-name=a b", "-AUTH_PASSWORD=SECRET1", "-epicapp=Fig"], ""))
        self.web(down=True)
        args, note = APP.epic_launch_args("Fig")
        self.assertEqual(args, ["-game", "-name=a b"])
        self.assertIn("تعذر الوصول", note)
        self.assertEqual(self.seen()[-1]["user"]["access_token"], "")

    @unittest.skipIf(os.name == "nt", "تشغيل عبر Wine")
    def test_login_reaches_the_game_but_no_log(self):
        exe, got = os.path.join(self._mk(self.tmp, "g"), "Fig.exe"), os.path.join(self.tmp, "got.txt")
        _write(exe, "MZ")
        wine = os.path.join(self.tmp, "wine")
        _write(wine, '#!/bin/sh\n[ "$1" = "%s" ] && printf "%%s\\n" "$@" > "%s"\nexit 0\n' % (exe, got))
        os.chmod(wine, 0o755)
        with mock.patch.object(APP, "wine_kill_stale", lambda *a: None), mock.patch.object(APP, "wine_copy_fonts", lambda *a: None):
            p = APP.run_windows_exe(exe, "wine", wine, os.path.dirname(exe), ["-AUTH_PASSWORD=SECRET1", "-name=a b"])
            p.wait(20)
        with open(got) as f:
            self.assertEqual(f.read().split("\n")[1:3], ["-AUTH_PASSWORD=SECRET1", "-name=a b"])
        with open(p.arabizer_log, encoding="utf-8") as f:
            self.assertNotIn("SECRET1", f.read())
        cmd = APP.builtin_command(wine, "", exe, self.tmp, 11, [], "-w", ["-AUTH_PASSWORD=SECRET1", "-name=a b"])[-1]
        self.assertTrue(cmd.endswith("'-w' '-AUTH_PASSWORD=SECRET1' '-name=a b'"), cmd[-200:])


class UIText(unittest.TestCase):
    """قواعد كتابة الواجهة (docs/project/UI-TEXT.md): اسم المنصة والشركة والخدمة والنظام بالإنجليزية داخل الجملة العربية."""
    NAMES = "ستيم|ويندوز|لينكس|ماك|مايكروسوفت|ميكروسوفت|يوتيوب|جوجل|غوغل|قوقل|غيت ?هب|جيت ?هب|[إا]يبك|[أآ]بل"
    KEPT = {"تطبيقات الماك"}  # قيمة محفوظة في مكتبة اللاعب، وما يُعرض في SOURCE_SHOWN

    @staticmethod
    def strings():
        """(الملف:السطر، النص) لكل نص في src/ بلا التوثيق. من النصوص البرمجية الطويلة (سكربتات الألعاب) تُحذف التعليقات."""
        root = os.path.join(H.REPO, "src")
        for d, _dirs, fs in os.walk(root):
            for f in fs:
                if not f.endswith(".py") or f in ("patch_notes.py", "settings_map.py"):  # الملاحظات القديمة كما كُتبت، وكلمات البحث بالعربية
                    continue
                src = _read(os.path.join(d, f))
                try:
                    tree, off = ast.parse(src), 0
                except SyntaxError:  # وحدة واجهة: جسم دالة بلا إزاحة
                    tree, off = ast.parse("def _():\n" + "".join(" " + x for x in src.splitlines(True))), 1
                docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
                for n in ast.walk(tree):
                    if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                        s = n.value
                        if s.count("\n") > 6:
                            s = re.sub(r"(?m)(//|#|--|/\*|^\s*\*).*$", "", s)
                        yield "%s:%d" % (os.path.relpath(os.path.join(d, f), root), n.lineno - off), s

    def test_names_in_english(self):
        rx = re.compile(r"(?<![\u0621-\u0652])(?:و|ف)?(?:ال|لل|بال|كال|ب|ل|ك)?(?:%s)(?![\u0621-\u0652])" % self.NAMES)
        bad = ["%s  %s" % (w, s[:90]) for w, s in self.strings() if s not in self.KEPT and rx.search(s)]
        self.assertEqual(bad, [], "اسم منصة أو نظام بالعربية (docs/project/UI-TEXT.md)")

    def test_name_joined_as_written_in_the_rules(self):
        """«وSteam» ملتصقة، و«بـ Steam» و«لـ Windows» بتطويلة ومسافة، بلا أل التعريف قبل الاسم."""
        rx = re.compile(r"(?<![\u0621-\u0652])(?:و?ال|لل|بال|ب|ل|ك)(?:ـ)?(?:Steam|GOG|Epic|Windows|Linux|macOS|Mac|GitHub|YouTube)\b")
        bad = ["%s  %s" % (w, s[:90]) for w, s in self.strings() if rx.search(s)]
        self.assertEqual(bad, [])

    def test_saved_values_unchanged(self):
        """المصدر المحفوظ في مكتبة اللاعب لا يتغير، ويُعرض بالاسم الجديد."""
        self.assertTrue(any(s == "تطبيقات الماك" for w, s in self.strings() if w.replace(os.sep, "/").startswith("library/versions_discovery")))


class SettingsMap(unittest.TestCase):
    """إعادة ترتيب الإعدادات (5.196.0): لا خيار يضيع، ولا زر ولا مفتاح قديم يفقد مكانه."""
    # كل صف في 5.195.2 ← اسمه الآن (None: لم يتغير)
    ROWS = {
        "الخدمة": None, "مفتاح API": None, "المنطقة (Region)": None, "النموذج": None, "عنوان الخدمة": None, "النموذج المحلي": None,
        "اختبار الاتصال": None, "التشغيل عبر": None, "نسخة Proton": None, "تطبيق آخر": None, "المكتشف على جهازك": None,
        "تثبيت أو إصلاح Wine": "إصلاح Wine", "مفتاح SteamGridDB": None, "تحديث أغلفة كل الألعاب": None,
        "الترجمة أثناء اللعب": "حالة الترجمة أثناء اللعب", "بلا تلطيف": None, "ترجم بسرعة أولاً، ثم حسّن": "ترجمة سريعة ثم تحسين",
        "حسّن تلقائياً بعد Google وMicrosoft": "التحسين التلقائي", "ترتيب خدمات الذكاء الاصطناعي": None,
        "ترجم ملفات Unity مقدماً": "ترجمة ملفات Unity مسبقاً", "Google أثناء اللعب": None, "لغة اللعبة الأصلية": None,
        "لعبة لم تتعرّب كما ينبغي؟": "الإبلاغ عن مشكلة", "طول السطر": None, "حذف التشكيل": None,
        "وضع الشاشة الكبيرة": "الشاشة الكبيرة", "المظهر": None, "لون التمييز": None, "أصوات الواجهة": None, "إضاءة الغلاف": None,
        "تمديد الشريط الجانبي عند الوقوف عليه": "تمديد الشريط الجانبي", "الصفحة عند فتح البرنامج": None,
        "بطاقة «آخر ما لعبت»": None, "شكل صفحة اللعبة": None, "تشغيل المقطع تلقائياً": None, "جولة الترحيب": None, "الإصدار": None,
        "التحديث التلقائي": None, "إعادة التعريب بعد تحديث اللعبة": None, "مجلد بيانات البرنامج": None,
        "إرسال تقارير الأخطاء تلقائياً": None, "رفع التقارير إلى GitHub": None, "مزامنة التعريبات بين أجهزتك": None,
        "الحفظ السحابي": None, "منطقة التنزيل": None, "تفعيل مفتاح لعبة": None, "إخفاء ألعابك المخفية": None,
        "إصلاح بيانات Steam": None, "حسابك في ": None, "مكان التثبيت": None, "لغة الألعاب": None, "إصلاح بيانات ": None,
        "فحص التحديث": None, "صفحة المشروع": None, "الإبلاغ عن مشكلة": None, "سجلات البرنامج": None, "حالة Steam": None,
        "أبقِ Steam جاهزاً": None, "مسح الذاكرة المؤقتة": "تنظيف المؤقت كله", "إعادة ضبط الإعدادات": None,
        "ملاحظات التحديث": None, "التقارير السابقة": None}
    KEYS = ("ambient auto_rearabize auto_refine auto_update big_mode faithful fast_first gh_report_token lib_recent live_fast "
            "media_autoplay rail_hover sgdb_key start_page telemetry tr_sync ui_sounds unity_prefill win_proton win_runner "
            "win_runner_app steam_hide gog_lang steam_keep_ready accent game_layout wrap strip source_lang").split()
    OLD_SECTIONS = ("translate display big general accounts steam gog epic updates notes windows storage support about").split()

    def ui(self):
        return [s for w, s in UIText.strings() if w.replace(os.sep, "/").startswith("ui/") or "settings_map" in w]

    def test_every_old_option_is_still_there(self):
        have = set(self.ui())
        self.assertEqual([o for o, n in self.ROWS.items() if (n or o) not in have], [], "خيار كان في الإعدادات ولم يعد فيها")
        self.assertEqual([k for k in self.KEYS if k not in have], [], "خيار لم تعد الواجهة تكتبه")

    def test_every_key_opens_a_section(self):
        names = dict(APP.SETTINGS_SECTIONS)
        for k in self.OLD_SECTIONS + list(names) + list(APP.SETTINGS_PLATFORMS):
            self.assertTrue(APP.settings_path(k).startswith("الإعدادات ← "), k)
        self.assertEqual(APP.settings_path("steam"), "الإعدادات ← المنصات ← Steam")
        self.assertEqual(APP.settings_path("accounts"), "الإعدادات ← المنصات")
        self.assertEqual(APP.settings_path("notes"), "الإعدادات ← البرنامج والتحديثات ← ملاحظات التحديث")
        self.assertEqual(set(APP.SETTINGS_PLATFORMS), set(APP.STORE_NAMES), "منصة بلا مكان في الإعدادات")

    def test_buttons_name_real_sections(self):
        known = set(dict(APP.SETTINGS_SECTIONS)) | set(APP.SETTINGS_PLATFORMS) | set(APP.SETTINGS_PAGES)
        src = _read(os.path.join(H.REPO, "arabizer.py"))
        used = set(re.findall(r"(?:show_settings|settings_open|settings_path)\(\"(\w+)\"", src))
        self.assertGreater(len(used), 5)
        self.assertEqual(used - known, set(), "زر أو رسالة تشير إلى قسم غير موجود")

    def test_paths_come_from_one_place(self):
        """مكان الإعداد في الرسائل من settings_path، فلا يبقى اسم قسم قديم في رسالة."""
        self.assertEqual(["%s  %s" % (w, s[:80]) for w, s in UIText.strings() if "الإعدادات ←" in s], [])

    def test_search_words(self):
        n = APP.settings_norm
        for ar, en in (("ستيم", "Steam"), ("ستيم دك", "Steam Deck"), ("ويندوز", "ألعاب Windows"), ("جوجل", "Google أثناء اللعب"),
                       ("أغلفه"[:3], "أغلفة"), ("لينكس", "Linux"), ("الماك", "Mac"), ("التَّشكيل", "حذف التشكيل")):
            self.assertIn(n(ar), n("\u200f" + en))


if __name__ == "__main__":
    unittest.main(verbosity=2)
