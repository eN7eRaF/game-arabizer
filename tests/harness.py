# -*- coding: utf-8 -*-
"""أدوات مشتركة للفحوص: تحميل arabizer.py في بيت مؤقت معزول، ومترجم وهمي لا يحتاج إنترنت."""
import importlib.util
import os
import re
import shutil
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(REPO, "arabizer.py")
FIXTURES = os.path.join(REPO, "tests", "fixtures")

_LAT = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
_AR = "ابتثجحخدذرزسشصضطظعغفقكلمنهوي" * 2
_MAP = str.maketrans(_LAT, (_AR * 2)[:len(_LAT)])


def fake_arabic(s):
    """«ترجمة» ثابتة بلا إنترنت: كل حرف لاتيني يصير حرفاً عربياً، والوسوم ⟦..⟧ وفواصل الأسطر تبقى كما هي."""
    parts = re.split(r"(⟦[^⟧]*⟧|\r?\n)", s)
    return "".join(p if (p.startswith("⟦") or p in ("\n", "\r\n")) else p.translate(_MAP) for p in parts)


def fresh_home(prefix="arabizer-test-"):
    """بيت مؤقت فارغ: كل بيانات البرنامج (المكتبة، الإعدادات، النسخ المثبتة) تُكتب فيه فقط."""
    home = tempfile.mkdtemp(prefix=prefix)
    os.environ["HOME"] = home
    os.environ["USERPROFILE"] = home
    os.environ["ARABIZER_NO_TELEMETRY"] = "1"  # الفحوص لا ترسل شيئاً إلى Sentry
    os.environ["ARABIZER_NO_KEYCHAIN"] = "1"  # ولا تلمس سلسلة مفاتيح الجهاز: فيها رموز دخول المستخدم الحقيقية
    os.environ.setdefault("XDG_RUNTIME_DIR", tempfile.mkdtemp(prefix="xdg-"))
    # لا نريد أن يحدّث البرنامج نفسه من GitHub أثناء الفحص
    with open(os.path.join(home, ".game_arabizer.json"), "w", encoding="utf-8") as f:
        f.write('{"auto_update": false, "onboarded": true, "ui_seen": "5.54", "provider": "google"}')
    return home


def load_app(path=APP, name="arabizer_under_test"):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def patch_offline_translation(mod):
    """يستبدل خدمات الترجمة (Google / Microsoft / الذكاء الاصطناعي) بالمترجم الوهمي."""
    T = mod.Translator
    T._google = lambda self, s: fake_arabic(s)
    T._ms_call = lambda self, texts: [fake_arabic(t) for t in texts]
    T._edge_token = lambda self, force=False: "test-token"
    T._llm = lambda self, masked: [fake_arabic(m) for m in masked]
    T._deepl_call = lambda self, texts: [fake_arabic(t) for t in texts]
    if hasattr(mod, "_wiki_get"):
        def offline(host, params):
            raise OSError("offline test")
        mod._wiki_get = offline  # قاموس اللعبة: لا بحث حقيقي في الفحوص
    if hasattr(mod, "_local_ctx_model"):
        mod._local_ctx_model = lambda: ""  # لا نموذج محلي في الفحوص إلا حين يطلبه الفحص


def copy_fixture(name, dest_root):
    dst = os.path.join(dest_root, name)
    shutil.copytree(os.path.join(FIXTURES, name), dst)
    return dst


def has_arabic(s):
    return bool(re.search(r"[؀-ۿﭐ-﷿ﹰ-﻿]", s or ""))
