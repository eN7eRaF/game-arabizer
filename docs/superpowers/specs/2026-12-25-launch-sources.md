# مصادر طرق الرسوميات والأداء (المهمة 0، فُحصت على جهاز المستخدم في 2026-12-25)

## DXMT (DirectX 10/11 فوق Metal)
- **المصدر:** github.com/3Shain/dxmt، الإصدار v0.81 (2026-12-08).
- **الملف:** https://github.com/3Shain/dxmt/releases/download/v0.81/dxmt-v0.81.tar.gz
  - الحجم: 35,092,578 بايت.
  - البصمة: `476e59eccd974c3dc74510ea8a9d8d923684414ff1a67c3c76d919cc05eccbe3` (حُسبت على الجهاز).
- **الترخيص:** v0.80 آخر إصدار بـ MIT. وv0.81 بـ LGPL (`COPYING.LIB`)، وهو يسمح بتنزيل الملفات الأصلية من مصدرها
  واستعمالها كما هي. لا نعدّلها ولا نضمّنها في البرنامج.
- **المحتوى:**
  - `x86_64-windows` و`i386-windows`: `d3d11` و`dxgi` و`d3d10core` و`winemetal.dll`، و`nvapi64` و`nvngx` في 64 بت فقط.
  - `x86_64-unix/winemetal.so`.
- **طريقة التثبيت (قرار):**
  - `winemetal.dll` و`winemetal.so` تذهبان إلى مجلدات مكتبات Wine نفسه (`lib/wine/x86_64-windows` و`i386-windows`
    و`x86_64-unix`). السبب أن `winemetal` يحتاج أن يُحمَّل «builtin» ليصل إلى جانبه في macOS. لا تستعملها غير DXMT،
    فوجودها لا يغيّر أي لعبة أخرى.
  - `d3d11` و`dxgi` و`d3d10core` تُنسخ لكل لعبة في `system32` و`syswow64` داخل بيئتها، مع `n,b`، مثل DXVK. فتبقى
    WineD3D (المكتبات builtin) متاحة للألعاب الأخرى.
  - يُتحقق على الجهاز في المهمة 6. إن رفض Wine تحميلها native، تنتقل كلها إلى نسخة Wine خاصة بـ DXMT.
- **الإعدادات:**
  - `DXMT_CONFIG="d3d11.preferredMaxFrameRate=<n>;"` لحد الإطارات. القيمة يجب أن تقسم تردد الشاشة.
  - `DXMT_METALFX_SPATIAL_SWAPCHAIN=1` لتكبير الصورة بـ MetalFX (المرحلة 4).

### DXMT 0.71 (لفيديو ألعاب Unity في Wine ستيم)
- **الملف:** https://github.com/3Shain/dxmt/releases/download/v0.71/dxmt-v0.71-builtin.tar.gz
  - الحجم: 18,949,805 بايت.
  - البصمة: `72e00ce7bc28ff3980b7ad8efa7209e66fe2cfbba8aa4eb6c263d5c88ec16e3e` (حُسبت على الجهاز وتطابق المعلن).
- **الترخيص:** MIT (0.80 آخر إصدار به). السبب: `docs/unity-video-mac.md`.

## VKD3D-Proton (DirectX 12 فوق Vulkan، أي MoltenVK على الماك)
- **الملف:** https://github.com/HansKristian-Work/vkd3d-proton/releases/download/v3.2/vkd3d-proton-3.2.tar.zst
  - الحجم: 5,739,576 بايت.
  - البصمة: `48c7bec7ce0846d045d97998a66a9d1a34bc7643ef6dae75a3cb81e810d08d9b`.
  - الترخيص: LGPL-2.1.
- **تحفّظ:** VKD3D-Proton يحتاج خصائص Vulkan لا يوفرها MoltenVK كلها، فهو تجريبي على الماك. لذلك ترتيب DirectX 12
  التلقائي: D3DMetal أولاً إن استُورد، ثم VKD3D (حكم في سجل التنفيذ).
- **فك الملف:** صيغة zstd، فتحتاج `zstandard` عبر `_ensure_module`.

## DXVK
الموجود اليوم (`DXVK_NAME` في `wine_nwjs.py`، من Gcenx/DXVK-macOS، بترخيص Zlib). لا تغيير.
- عدّاد الأداء: `DXVK_HUD=fps,frametimes`.
- حد الإطارات: `DXVK_FRAME_RATE=<n>`.

## D3DMetal
من Game Porting Toolkit من Apple. ترخيصه يمنع إعادة التوزيع، فلا يُنزَّل أبداً. اللاعب يختار ملف GPTK ‎.dmg، كما في
GameHub (`WINE_GPTK_LIBD3DSHARED_PATH` و`D3DMetal.framework`).

## Msync
- **Wine الخاص بستيم (Sikarugir، `wswine.bundle`):** `ntdll.so` فيه `WINEMSYNC` و`WINEESYNC`، أي مدعوم.
- **نسخة Wine الثانية (Wine Devel):** غير مدعوم، لا msync ولا esync.
- **المشغّل المدمج (Wine Staging في `~/Applications`):** يُفحص وقت التشغيل.
- **الاختيار التلقائي:** `wine_supports_msync(wine)` تبحث عن `msync_init` في `lib/wine/x86_64-unix/ntdll.so`.

## عدّاد الأداء لكل طريقة
- `MTL_HUD_ENABLED=1`: عدّاد Metal من النظام، ويعمل مع DXMT وD3DMetal، ومع DXVK عبر MoltenVK أيضاً.
- DXVK: `DXVK_HUD=fps` إضافة.

## MetalDuck
لم يُعثر له على مستودع أو ترخيص عام؛ يظهر فقط داخل GameHub (`metalduck.framegen_model`). المرحلة 5 معلقة حتى يثبت
ترخيص يسمح بالاستعمال، أو يوجد بديل مفتوح.
