"""لغة اللعبة تُعرف من الصورة وحدها على كل نظام، باليابانية والكورية وبالقارئ الحقيقي: Vision على الماك، والمدمج مع RapidOCR
على ويندوز، وRapidOCR على لينكس. والكورية بنموذجها، يُنزَّل هنا كما ينزّله البرنامج.
يعمل في GitHub Actions بعد test_screen_reader.py (يثبّت القارئ)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H  # noqa: E402

home = H.fresh_home()
APP = H.load_app()
FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
APP.rapid_kind = lambda: "v6"
APP.tesseract_binary = lambda *a: None  # نموذج الكورية نفسه لا بديله
APP.screen_log = print
WANT = {"ja": ("長老は夜明けからあなたを待っています。", ["はじめから", "つづきから", "設定", "終了"]),
        "ko": ("장로님이 새벽부터 당신을 기다리고 있습니다. 이 검을 가지고 마을을 떠나세요.", ["새 게임", "이어하기", "설정", "게임 종료"])}
be = "vision" if sys.platform == "darwin" else "winocr" if os.name == "nt" else "rapidocr"
for lang, (talk, menu) in WANT.items():
    g = APP.GameLang("test-" + lang)
    dlg, mn = (os.path.join(FIX, "screen_%s_%s.png" % (lang, k)) for k in ("dialog", "menu"))
    if os.name == "nt":
        for fp in (dlg, mn):
            try:
                print("ويندوز وحده يقرؤها بالإنجليزية:", [x["text"] for x in APP.ocr_windows(fp, "en")])
            except RuntimeError as e:
                print(e)
    if lang == "ko" and be != "vision":
        g.read(dlg, be)  # أول لقطة: يعرف أن هنا نصاً لا يقرؤه، فيطلب النموذج
        t_end = time.time() + 180
        while not APP.rapid_ko_model(fetch=False):
            assert time.time() < t_end, "نموذج الكورية لم يصل"
            time.sleep(1)
        g = APP.GameLang("test-ko")
    for fp, want in ((dlg, [talk]), (mn, menu), (dlg, [talk]), (mn, menu)):
        t0 = time.time()
        got = "".join(p["text"] for p in g.read(fp, be)).replace(" ", "")
        print("%s %s: %.2fث ← %s" % (lang, os.path.basename(fp), time.time() - t0, got))
        miss = [x for x in want if x.replace(" ", "") not in got]
        assert not miss, "لم تُقرأ: %s" % miss
    assert (g.lang, g.sure, APP.screen_lang_get("test-" + lang)) == (lang, True, lang), (g.lang, g.sure)
APP.readers_shut()
print("✔ لغة اللعبة تُعرف وحدها: اليابانية والكورية")
