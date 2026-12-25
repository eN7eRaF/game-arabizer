# خصائص التشغيل — المرحلة 1: إعادة هيكلة التشغيل والرسوميات والأداء

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**الهدف:**
1. طبقة تشغيل واحدة مرتبة تخدم كل الألعاب.
2. فوقها ملف تشغيل لكل لعبة، وطرق رسوميات متعددة تُختار تلقائياً مع سلسلة بدائل.
3. Msync وعدّاد الأداء وحد الإطارات.
4. لوحة «خصائص التشغيل».

**البنية:**
- **مجلد جديد `src/launch/`:** يجمع كل ما يخص التشغيل في أربع وحدات:
  - `plan.py`: ماذا يُشغَّل وبماذا، ويعيد خطة بلا أي أثر جانبي.
  - `needs.py`: ما ينقص للتشغيل، وكيف يُثبَّت.
  - `profile.py`: إعدادات اللعبة وبيئتها.
  - `session.py`: متابعة اللعبة وهي تعمل.
- **ومعها:** `src/runners/graphics.py` لطرق الرسوميات، و`src/launch/fallback.py` لسلسلة البدائل.
- **دور الواجهة:** تستدعي هذه الوحدات فقط. يختفي تفرّع رموز `NEED_*` من `play()`، ويختفي التمييز بين `running` و`ext_running` من الواجهة.

**التقنيات:** Python 3.12، وPySide6، وWine (المشغّل المدمج وSikarugir لستيم)، وDXVK وDXMT وVKD3D-Proton وD3DMetal.

**التصميم:** `docs/superpowers/specs/2026-12-25-launch-properties-design.md`

## Global Constraints
- الكود في `src/` فقط. بعد أي تعديل تُشغَّل بالترتيب: `python3 tools/build.py`، ثم `python3 tools/code_health.py` (يجب «0 ملاحظة»)، ثم `python3 tests/test_core.py`، ثم `QT_QPA_PLATFORM=offscreen python3 tests/smoke_gui.py drive`. لا تعديل يدوي على `arabizer.py` ولا `version.txt`.
- كل الوحدات مساحة أسماء واحدة بعد البناء: أي اسم دالة جديد يجب ألا يتكرر (`test_core` يرفض التكرار). وكل وحدة جديدة تُضاف سطراً في `src/MANIFEST.txt` قبل أول وحدة تستعملها.
- لا يُطلب من اللاعب ضبط أي شيء ليلعب: كل خيار قيمته الافتراضية «تلقائي».
- كل ملف خارجي يُنزَّل من مصدره الرسمي، وبصمته sha256 مثبتة في الكود. D3DMetal لا يُوزَّع أبداً: اللاعب يستورده من ملف Game Porting Toolkit الذي نزّله.
- لا كسر لحماية النسخ.
- نصوص الواجهة والإشعارات بالعربية للاعب، بجمل قصيرة. وكل إصدار له سجل في `PATCH_NOTES`.
- طلب دمج واحد للمرحلة: الإصدار 5.141.0، والالتزامات تتوالى فيه.
- السلوك الحالي يبقى كما هو بعد المهام 1 إلى 5، وهي إعادة هيكلة فقط. كل فحوص `test_core` و`smoke` الحالية تنجح بلا تعديل في توقعاتها.

## Review Focus
1. **إعدادات مكتبة قديمة:** لعبة محفوظة بمفاتيح قديمة (`runner` و`native` و`wine_pkgs_skip` و`wine_alt`) تُشغَّل بالطريقة نفسها بعد التحديث. والفحص في المهمة 4.
2. **مكتبة رسوميات ناقصة:** طريقة رسوميات مختارة يدوياً لم تُنزَّل بعد، أو حُذف ملفها، أو لم تُستورد حزمة D3DMetal. يجب أن يُنزَّل الملف أو يُطلب الاستيراد قبل التشغيل، لا أن تتعطل اللعبة بصمت. والفحص في المهمة 6.
3. **خروج عادي سريع:** لعبة يغلقها اللاعب بنفسه خلال 20 ثانية (مثل لاعب ضغط «خروج» في القائمة) لا تُعامل كفشل، ولا تبدأ سلسلة البدائل. والفحص في المهمة 9.
4. **إغلاق البرنامج أثناء اللعب:** يُغلق البرنامج واللعبة تعمل عبر ستيم، ثم يُفتح من جديد. تبقى اللعبة تعمل، ولا يُكتب وقت لعب مضاعف. والفحص في المهمة 3.
5. **بلا إنترنت:** لعبة تحتاج DXMT بلا اتصال بالإنترنت تعمل بـ DXVK الموجود، مع إشعار بلا نافذة تحجبها. والفحص في المهمة 6.

---

### Task 0: التحقق من المصادر قبل البناء (بحث، بلا كود منتج)

**Files:**
- Create: `docs/superpowers/specs/2026-12-25-launch-sources.md`

- [ ] **Step 1:** لكل من DXMT (github.com/3Shain/dxmt) وVKD3D-Proton: الترخيص، ورابط آخر إصدار جاهز للماك (x86_64 لـ Wine)، وsha256 للملف. نزّل الملفات على جهاز المستخدم بـ `device_bash` واحسب البصمة.
- [ ] **Step 2:** هل يدعم Wine المشغّل المدمج وWine الخاص بستيم (Sikarugir) متغير `WINEMSYNC=1`؟ الفحص: شغّل `winecfg /?` مع `WINEDEBUG=+server`، وابحث في السجل عن «msync».
- [ ] **Step 3:** متغيرات عدّاد الأداء وحد الإطارات المدعومة لكل طريقة رسوميات: `MTL_HUD_ENABLED=1` لـ Metal، و`DXVK_HUD` و`DXVK_FRAME_RATE` لـ DXVK، وما يعادلها في DXMT من وثائقه.
- [ ] **Step 4:** ترخيص MetalDuck. سجّل النتيجة فقط، لأن البناء في المرحلة 5.
- [ ] **Step 5:** التزم بالملف. إن كان ترخيص أي طريقة رسوميات لا يسمح بالتوزيع، احذف مهمتها من هذه الخطة واذكر ذلك في الملف.

### Task 1: طبقة الخطة — نقل `launch_game` إلى `src/launch/plan.py`

**Files:**
- Create: `src/launch/plan.py`
- Modify: `src/engines/renpy_sdk_xunity.py` (حذف `launch_game` بعد النقل)، و`src/MANIFEST.txt` (السطر `launch/plan.py` قبل `engines/renpy_sdk_xunity.py`)
- Test: `tests/test_core.py`

**Interfaces:**
- Produces:
  - `plan_launch(entry: dict) -> dict`، وتعيد: `{"kind": str, "target": str, "runner": str|None, "needs": [str], "cmd": list|None, "cwd": str, "env": dict, "track": "proc"|"external", "error": str|None}`. دالة نقية: لا تشغّل شيئاً ولا تثبّت شيئاً.
  - `needs` تحمل الرموز الحالية كما هي: `NEED_BUILTIN` و`NEED_WINE_ALT` و`NEED_STEAMWIN` و`NEED_WINE_PACKAGES` و`NEED_RUNNER` و`"NEED_NWJS"` و`"NEED_GODOT:<v>"`…
  - `start_plan(plan: dict, entry: dict) -> subprocess.Popen|None`: تنفّذ `plan["cmd"]`، أو الدالة المتخصصة للنوع (`run_windows_exe` و`run_godot`…).
  - `launch_game(entry) -> (Popen|None, str|None)`: تبقى بالتوقيع نفسه، وتصير غلافاً لـ `plan_launch` ثم `start_plan`، لتعمل الاستدعاءات الحالية بلا تغيير.

- [ ] **Step 1: الفحص الفاشل** في `LaunchPlanPure`:
  - `test_plan_has_no_side_effects`: مع `subprocess.Popen` مستبدلاً بدالة ترفع خطأ، `plan_launch` على تجهيزات Ren'Py وRPG Maker MV ولعبة ويندوز وهمية (`fake.exe`) لا تستدعي `Popen`، وتعيد `kind` بالترتيب `"renpy_sdk"|"sh"` ثم `"nwjs"` ثم `"win"`.
  - `test_windows_needs_builtin`: لعبة ويندوز على `darwin` بلا مشغّل مدمج. `plan["needs"] == ["NEED_BUILTIN"]`.
- [ ] **Step 2:** شغّل `python3 tests/test_core.py LaunchPlanPure`. المتوقع: فشل لأن `plan_launch` غير معرّفة.
- [ ] **Step 3:** انقل منطق القرار من `launch_game` إلى `plan_launch`، والتنفيذ إلى `start_plan`. كل `return None, "NEED_..."` يصير إضافة إلى `needs`، وكل `Popen` ينتقل إلى `start_plan`.
- [ ] **Step 4:** شغّل `python3 tools/build.py && python3 tests/test_core.py`. المتوقع: OK، مع نجاح كل الفحوص القديمة.
- [ ] **Step 5:** التزم: `git commit -m "تشغيل: plan_launch/start_plan في src/launch/plan.py (إعادة هيكلة بلا تغيير سلوك)"`

### Task 2: سجل ما ينقص للتشغيل — `src/launch/needs.py`، وتبسيط `play()`

**Files:**
- Create: `src/launch/needs.py`
- Modify: `src/ui/main_play.py` (تفرّع `err ==` في `play()` يصير حلقة واحدة)، و`src/MANIFEST.txt`
- Test: `tests/test_core.py`، و`tests/smoke_gui.py` (الخطوات الحالية لتثبيت المكونات وستيم يجب أن تنجح كما هي)

**Interfaces:**
- Consumes: `plan["needs"]` من المهمة 1.
- Produces:
  - `LAUNCH_NEEDS: dict[str, dict]`، ومفتاحها بادئة الرمز (`"NEED_GODOT"`…)، وقيمتها: `{"title": str, "msg": str, "installer": callable(progress, step, arg) | None, "ui": str|None, "optional": bool}`.
  - `ui` اسم دالة في النافذة للحالات التي تحتاج حواراً، مثل `"choose_runner"` و`"steamwin_play"` و`"wine_packages_ui"` وسؤال RTP وRosetta.
  - `need_spec(code: str) -> (dict, str|None)`: تعيد الوصف والوسيط بعد «:».
  - في الواجهة: `resolve_needs(self, p, needs: list, then: callable)`، وتثبّت ما ينقص واحداً بعد الآخر ثم تستدعي `then`.

- [ ] **Step 1: الفحص الفاشل** `NeedsRegistry`:
  - `test_every_need_code_has_spec`: كل رمز يمكن أن تعيده `plan_launch` (اجمعها بـ grep على `"NEED_` في `src/launch/plan.py`) له مدخل في `LAUNCH_NEEDS`.
  - `need_spec("NEED_GODOT:4.2")` تعيد `(LAUNCH_NEEDS["NEED_GODOT"], "4.2")`.
- [ ] **Step 2:** شغّل الفحص. المتوقع: فشل.
- [ ] **Step 3:** اكتب `LAUNCH_NEEDS` بالنصوص والأحجام نفسها الموجودة اليوم في `play()`، ثم استبدل التفرّع بـ `resolve_needs`.
- [ ] **Step 4:** شغّل البناء و`test_core` و`smoke drive`. المتوقع: كلها تنجح.
- [ ] **Step 5:** التزم.

### Task 3: جلسة لعب موحّدة — `src/launch/session.py`

**Files:**
- Create: `src/launch/session.py`
- Modify: `src/ui/main_play.py` (`poll_running` و`steamwin_play`)، و`src/ui/main_operations.py` (`watch_external` و`play_or_end` و`sync_running`)، و`src/ui/main_screen.py` (`_screen_running_games`)
- Test: `tests/test_core.py`، و`tests/smoke_gui.py`

**Interfaces:**
- Produces:
  - `class GameSession`، وحقولها: `root: str`، `proc: Popen|None`، `pids: list[int]`، `t0: float`، `kind: "proc"|"external"`، `log: str|None`.
  - دوالها: `alive() -> bool`، و`stop()`، و`elapsed() -> float`.
  - `session_find_external(root) -> list[int]`: الدالة الحالية `external_game_pids` بعد نقلها.
  - في النافذة: `self.sessions: dict[str, GameSession]`، وتحل محل `self.running` و`self.ext_running` و`self.ext_t0`. خاصية للتوافق: `running` تعيد `{p: (s.proc, s.t0)}` للجلسات من نوع `proc`.
- **وقت اللعب:** يُضاف مرة واحدة عند انتهاء الجلسة. وعند فتح البرنامج تُكتشف الألعاب الخارجية التي ما زالت تعمل بـ `session_find_external`، فتُنشأ جلستها بلا إضافة وقت مكرر.

- [ ] **Step 1: الفحص الفاشل** `GameSessions`:
  - `test_external_session_playtime_once`: جلسة خارجية بـ pid وهمي، مع إيقاف `session_find_external`. عند انتهائها تُضاف المدة إلى `playtime` مرة واحدة.
  - `test_reopen_adopts_running_external`: عند الإنشاء من جديد والعملية حية، لا يتغير `playtime` حتى تنتهي.
- [ ] **Step 2:** شغّل الفحص. المتوقع: فشل.
- [ ] **Step 3:** نفّذ، ثم وجّه `steamwin_play` و`gamehub` و`steam` إلى جلسة من نوع `external`.
- [ ] **Step 4:** شغّل البناء و`test_core` و`smoke drive`. المتوقع: كلها تنجح.
- [ ] **Step 5:** التزم.

### Task 4: ملف التشغيل لكل لعبة — `src/launch/profile.py`

**Files:**
- Create: `src/launch/profile.py`
- Test: `tests/test_core.py`

**Interfaces:**
- Produces:
  - `LAUNCH_DEFAULTS = {"graphics": "auto", "msync": "auto", "hud": False, "fps_limit": 0, "dll_overrides": {}, "env": {}, "args": "", "wine": "auto", "windows_version": "auto"}`
  - `launch_profile(entry: dict) -> dict`: تدمج `LAUNCH_DEFAULTS`، ثم `entry["launch"]["auto"]`، ثم `entry["launch"]["user"]`. وتقرأ المفاتيح القديمة: `wine_alt` يصير `wine="alt"`.
  - `launch_set(root, scope: "auto"|"user", **values)`: تكتب في `entry["launch"][scope]`. القيمة `"auto"` في `user` تحذف المفتاح.
  - `launch_history_add(root, item: dict)`: تحفظ آخر 10 محاولات فقط.

- [ ] **Step 1: الفحص الفاشل** `LaunchProfile`:
  - `test_user_overrides_auto`: `auto={"graphics": "dxmt"}` و`user={"graphics": "dxvk"}`، فالناتج `"dxvk"`.
  - `test_user_auto_clears`: `launch_set(r, "user", graphics="auto")` تحذف المفتاح.
  - `test_legacy_keys`: مدخل قديم فيه `wine_alt: True` ولا مفتاح `launch`، فالناتج `wine == "alt"`، والمدخل نفسه لا يتغير.
  - `test_history_capped`: إضافة 12 محاولة تُبقي 10.
- [ ] **Step 2:** شغّل الفحص. المتوقع: فشل.
- [ ] **Step 3:** نفّذ.
- [ ] **Step 4:** شغّل `test_core`. المتوقع: OK.
- [ ] **Step 5:** التزم.

### Task 5: بناء بيئة ويندوز من ملف التشغيل — `launch_env`

**Files:**
- Modify: `src/launch/profile.py`، و`src/runners/wine_nwjs.py` (فرع `builtin` في `run_windows_exe` و`builtin_command`)، و`src/runners/steam_windows.py` (`steamwin_command`)
- Test: `tests/test_core.py`

**Interfaces:**
- Consumes: `launch_profile` من المهمة 4.
- Produces:
  - `launch_env(profile: dict, base_env: dict, dx: str|None, stack_dir: str|None) -> (env: dict, dll_overrides: list[str], copy_dlls: list[tuple[src, dst_sub]])`.
  - السلوك الحالي هو الافتراضي: DirectX 11 مع `graphics == "auto"` يعطي DXVK بـ `DXVK_ASYNC=1`.
  - `fna_keyboard_env` و`wine_no_debugger` تُطبَّقان هنا مرة واحدة.
  - `builtin_command(wine, exe, prefix, copy_dlls)`: التوقيع الجديد بلا `dxvk` و`dx`، لأن النسخ يأتي من `copy_dlls`.

- [ ] **Step 1: الفحص الفاشل** `LaunchEnv`:
  - `test_default_dx11_is_dxvk_as_today`: يطابق `WINEDLLOVERRIDES` وقائمة النسخ ما يُنتجه الكود الحالي حرفياً. احفظ الناتج الحالي في الفحص قبل التعديل.
  - `test_user_env_and_args_applied`: `user={"env": {"FOO": "1"}, "args": "-windowed"}` يظهر في البيئة وفي آخر سطر الأمر.
- [ ] **Step 2:** شغّل الفحص. المتوقع: فشل.
- [ ] **Step 3:** نفّذ، ووجّه المشغّل المدمج وستيم لويندوز إلى `launch_env`.
- [ ] **Step 4:** شغّل البناء و`test_core` و`smoke drive`. المتوقع: كلها تنجح.
- [ ] **Step 5:** التزم.

### Task 6: طرق الرسوميات — `src/runners/graphics.py` (DXVK وDXMT وWineD3D، وD3DMetal بالاستيراد)

**Files:**
- Create: `src/runners/graphics.py` (في `MANIFEST` بعد `runners/wine_packages.py`)
- Modify: `src/launch/profile.py` (`launch_env` تأخذ مكتبات الطريقة من هنا)، و`src/launch/needs.py` (`NEED_GRAPHICS:<id>`)
- Test: `tests/test_core.py`

**Interfaces:**
- Produces:
  - `GRAPHICS_STACKS: dict[str, dict]`. المعرّفات: `"dxvk"` و`"dxmt"` و`"vkd3d"` و`"d3dmetal"` و`"wined3d"`. القيمة: `{"title": str, "dx": set[str], "dlls": list[str], "url": str|None, "sha256": str|None, "env": dict, "import": bool}`. الروابط والبصمات من ملف المهمة 0.
  - `graphics_auto_order(dx: str|None) -> list[str]`:
    - DirectX 12: `["vkd3d", "d3dmetal"]`.
    - DirectX 11 و10: `["dxmt", "dxvk", "d3dmetal", "wined3d"]`.
    - DirectX 9: `["dxvk", "wined3d"]`.
    - غير ذلك: `["wined3d"]`.
  - `graphics_ready(stack_id) -> str|None`: مسار مجلد الطريقة إن كان جاهزاً.
  - `graphics_install(stack_id, progress, step) -> str`: تنزيل وتحقق من البصمة وفك.
  - `graphics_import_d3dmetal(dmg_path, progress, step) -> str`: تنسخ من ملف GPTK الذي يختاره اللاعب. لا تنزيل أبداً.
  - `graphics_pick(profile, dx) -> str`: إن كان `user` محدداً تعيده. وإلا أول طريقة في `graphics_auto_order` تكون جاهزة أو قابلة للتنزيل، مع تخطي `d3dmetal` إن لم يُستورد. وبلا إنترنت تعيد أول طريقة جاهزة.

- [ ] **Step 1: الفحص الفاشل** `GraphicsStacks`:
  - `test_auto_order_by_dx`: القيم الأربع أعلاه حرفياً.
  - `test_pick_skips_unimported_d3dmetal`: DirectX 11، و`dxmt` غير جاهز وبلا شبكة (`_http_raw` يرفع خطأ)، و`dxvk` جاهز. النتيجة `"dxvk"`.
  - `test_user_choice_missing_becomes_need`: `user graphics="dxmt"` وهو غير جاهز، فيضيف `plan_launch` إلى `needs` الرمز `"NEED_GRAPHICS:dxmt"`.
  - `test_d3dmetal_never_downloads`: `GRAPHICS_STACKS["d3dmetal"]["url"] is None and ["import"] is True`.
  - `test_install_rejects_bad_sha`: ملف بتنزيل وهمي ببصمة خاطئة يرفع `RuntimeError` ولا يبقى المجلد.
- [ ] **Step 2:** شغّل الفحص. المتوقع: فشل.
- [ ] **Step 3:** نفّذ. DXVK الحالي (`DXVK_NAME` في `wine_nwjs.py`) يصبح مدخل `"dxvk"` بلا تغيير مكانه.
- [ ] **Step 4:** شغّل البناء و`test_core`. المتوقع: OK.
- [ ] **Step 5:** على جهاز المستخدم، بمهارة `test-on-device`: Koumajou (DirectX 11) بـ DXMT ثم DXVK، وDigimon. اذكر النتيجة في طلب الدمج.
- [ ] **Step 6:** التزم.

### Task 7: DirectX 12 عبر VKD3D-Proton (إن سمح ترخيصه وتوفرت نسخته في المهمة 0)

**Files:**
- Modify: `src/runners/graphics.py`، و`src/launch/plan.py` (حذف رسالة «المشغّل المدمج يدعم حتى DirectX 11»)
- Test: `tests/test_core.py`

- [ ] **Step 1: الفحص الفاشل** `test_dx12_plans_vkd3d`: لعبة DirectX 12 وهمية (جدول استيراد فيه `d3d12.dll`)، فيكون `plan["error"] is None` و`graphics_pick == "vkd3d"`.
- [ ] **Step 2:** شغّل الفحص. المتوقع: فشل.
- [ ] **Step 3:** نفّذ.
- [ ] **Step 4:** شغّل الفحص. المتوقع: نجاح. ثم جرّب على جهاز المستخدم لعبة DirectX 12 إن وُجدت عنده.
- [ ] **Step 5:** التزم.

### Task 8: الأداء — Msync وعدّاد الأداء وحد الإطارات

**Files:**
- Modify: `src/launch/profile.py`
- Test: `tests/test_core.py`

**Interfaces:**
- القيم والمتغيرات حرفياً من ملف المهمة 0:
  - `msync == "auto"` يعطي `WINEMSYNC=1` إن كان Wine يدعمه حسب `wine_supports_msync(wine) -> bool`، والنتيجة مخزنة لكل Wine.
  - `hud == True` يعطي متغير عدّاد الطريقة المختارة.
  - `fps_limit > 0` يعطي متغير حد الإطارات للطريقة المختارة.

- [ ] **Step 1: الفحص الفاشل** `LaunchPerformance`:
  - `test_msync_only_when_supported`.
  - `test_hud_var_per_stack`: لـ DXVK `DXVK_HUD`، ولـ DXMT وD3DMetal `MTL_HUD_ENABLED=1`.
  - `test_fps_limit_dxvk`: `DXVK_FRAME_RATE=60`.
- [ ] **Step 2:** شغّل الفحص. المتوقع: فشل.
- [ ] **Step 3:** نفّذ.
- [ ] **Step 4:** شغّل الفحص. المتوقع: نجاح.
- [ ] **Step 5:** التزم.

### Task 9: سلسلة البدائل التلقائية — `src/launch/fallback.py`

**Files:**
- Create: `src/launch/fallback.py`
- Modify: `src/ui/main_play.py` (عند انتهاء جلسة مبكراً)
- Test: `tests/test_core.py`، و`tests/smoke_gui.py`

**Interfaces:**
- Consumes: `GameSession` (المهمة 3)، و`launch_history_add` و`launch_set` (المهمة 4)، و`graphics_auto_order` (المهمة 6).
- Produces:
  - `FAIL_PATTERNS: list[str]` في سجل Wine واللعبة، على الأقل: `"shared handle"`، و`"D3D11CreateDevice"`، و`"InitializeEngineGraphics failed"`، و`"VK_ERROR_"`، و`"Failed to create device"`.
  - `launch_failed(session, exit_code, log_text, user_quit: bool) -> str|None`: تعيد السبب، أو `None` إن لم يكن فشلاً.
    - الفشل: خروج قبل 20 ثانية مع رمز خروج غير صفري، أو أحد الأنماط في السجل.
    - ليس فشلاً: خروج قبل 20 ثانية برمز 0 وبلا نمط، أو `user_quit=True`.
  - `next_graphics(profile, dx, tried: list[str]) -> str|None`.
  - في النافذة: بعد الفشل إشعار «جرّبت X فلم تعمل، أشغّلها بـ Y»، ثم `launch_set(root, "auto", graphics=Y)`، ثم إعادة التشغيل. الحد 3 محاولات للتشغيلة. وعند النجاح (الجلسة حية بعد 20 ثانية) تُثبَّت الطريقة في `auto`. وما اختاره اللاعب يدوياً لا يُغيَّر أبداً: يظهر إشعار بالسبب فقط.

- [ ] **Step 1: الفحص الفاشل** `LaunchFallback`:
  - `test_quick_clean_exit_not_failure`: خروج بعد 5 ثوانٍ برمز 0 وسجل نظيف، فالناتج `None`.
  - `test_shared_handle_is_failure`: السجل فيه «shared handle» من Koumajou الحقيقي، فالسبب غير `None`.
  - `test_next_skips_tried`: DirectX 11 مع `tried=["dxmt"]`، فالناتج `"dxvk"`.
  - `test_user_choice_not_replaced`: `user graphics="dxmt"` مع فشل، فلا يتغير `user`، و`next_graphics` يعيد `None`.
  - `test_max_three_attempts`.
- [ ] **Step 2:** شغّل الفحص. المتوقع: فشل.
- [ ] **Step 3:** نفّذ. وخطوة `smoke`: لعبة وهمية تخرج فوراً برمز 1، فيظهر الإشعار، ويُستدعى التشغيل الثاني بطريقة مختلفة.
- [ ] **Step 4:** شغّل البناء و`test_core` و`smoke drive`. المتوقع: كلها تنجح.
- [ ] **Step 5:** التزم.

### Task 10: لوحة «خصائص التشغيل» (الرسوميات والأداء)

**Files:**
- Create: `src/ui/launch_panel.py` (`# @arabizer-part indent=4`، وسطر في `MANIFEST` مع وحدات الصنف `Main`)
- Modify: `src/ui/main_game_page.py` (زر «خصائص التشغيل» بجانب «إعدادات اللعبة» للألعاب من نوع `win`)
- Test: `tests/smoke_gui.py`

**Interfaces:**
- Consumes: `launch_profile` و`launch_set` و`GRAPHICS_STACKS` و`graphics_pick` و`graphics_import_d3dmetal`.
- Produces: `open_launch_panel(self, p)`، وحوار بتبويبين:
  - **الرسوميات:** قائمة أولها «تلقائي (المختار الآن: <title>)» ثم الطرق. وزر «استيراد D3DMetal من Game Porting Toolkit…».
  - **الأداء:** Msync (تلقائي/تشغيل/إيقاف)، و«عدّاد الأداء»، و«حد الإطارات» (0 = بلا حد)، و«وسائط التشغيل»، و«متغيرات البيئة» بسطر لكل `KEY=VALUE`.
  - **في الأسفل:** «سجل آخر محاولات التشغيل» من `history`، و«رجوع للتلقائي»، و«حفظ».
  - `self._launch_panel` لخطوة `smoke`.

- [ ] **Step 1: خطوة smoke الفاشلة:** افتح اللوحة للعبة ويندوز وهمية، واختر `dxvk`، واضغط «حفظ». المتوقع: `launch_profile(lib_get(p))["graphics"] == "dxvk"`. ثم «رجوع للتلقائي» يعيدها `"auto"`.
- [ ] **Step 2:** شغّل `smoke drive`. المتوقع: فشل.
- [ ] **Step 3:** نفّذ.
- [ ] **Step 4:** شغّل `smoke drive`. المتوقع: نجاح.
- [ ] **Step 5:** التزم.

### Task 11: الإصدار والتجربة على الجهاز وطلب الدمج

- [ ] **Step 1:** `VERSION = "5.141.0"`، وسجل في `PATCH_NOTES` بجمل للاعب: الرسوميات التلقائية، والتجربة التلقائية لطريقة أخرى، واللوحة، وMsync، وعدّاد الأداء، وحد الإطارات.
- [ ] **Step 2:** الفحوص الأربعة كاملة.
- [ ] **Step 3:** على جهاز المستخدم (مهارة `test-on-device`): Koumajou وDigimon وFINAL FANTASY وBlazing Aries وAmazing Princess Sarah. سجّل لكل لعبة: الطريقة المختارة، وهل عملت، وملاحظة أداء.
- [ ] **Step 4:** مهارة `ship-pr`: طلب الدمج فيه ما جُرّب وما لم يُجرَّب، ثم متابعة GitHub Actions.
