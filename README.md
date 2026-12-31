# معرّب الألعاب — Game Arabizer

برنامج يعرّب ألعاب الكمبيوتر (RPG Maker و Ren'Py و QSP و Unity و WOLF RPG وغيرها) ويشغّلها، على macOS وWindows وLinux / Steam Deck.

## التحميل

**[⬇️ تحميل آخر نسخة (GameArabizer.zip)](https://github.com/eN7eRaF/game-arabizer/raw/main/GameArabizer.zip)**

بعد التحميل فك الضغط، ثم:

| النظام | التشغيل |
|---|---|
| macOS | افتح `Game Arabizer.app` |
| Windows | شغّل `Start-Windows.bat` |
| Linux / Steam Deck | شغّل `Start-Linux.sh` (من وضع سطح المكتب أول مرة) |

أول تشغيل يحتاج إنترنت لتجهيز البرنامج مرة واحدة.

## التحديث

البرنامج يتحدّث تلقائياً من هنا: يفحص هذا المستودع عند الفتح وكل نصف ساعة، وإذا وجد إصداراً أحدث يُظهر زر «تحديث جاهز — إعادة التشغيل» أسفل النافذة.

## للتطوير

الكود مقسّم لوحدات في `src/`، ويُبنى منها `arabizer.py` بالأمر `python3 tools/build.py`.
كل رفع يمر بفحص تلقائي (يفتح البرنامج بدون شاشة على Linux وmacOS وWindows، ويعرّب ألعاباً تجريبية، ويفتح الشاشة الكبيرة)،
ولا يصل أي إصدار للمستخدمين إلا بعد نجاحه. التفاصيل في `CLAUDE.md`.
