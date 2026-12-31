# فيديو ألعاب Unity على الماك (Wine 10): ما عُرف وما جُرّب

اللعبة: Koumajou Remilia: Scarlet Symphony (Unity 2019.4.32f1، DirectX 11، ستيم لويندوز المخفي). أُصلح في 5.197.2.

## السبب
Unity يفك MP4 عبر Media Foundation في جهاز D3D11 منفصل، ثم يشارك الصورة مع جهاز الرسم (`IDXGIResource` shared handle).
- DXVK: ‏`Failed getting shared handle from IDXGIResource` ‏(0x80070057). اللعبة تتجاوز الفيديو وتكمل.
- DXMT 0.81: ‏`DeviceTexture: Invalid device handle` ثم 0x80004004. اللعبة تعيد المحاولة بلا نهاية: شاشة بيضاء. لا يُقترح DXMT لها.

## ما جُرّب وفشل
تحويل المقاطع إلى WebM (‏VP8 + Vorbis بـ ffmpeg) في ملف `.resource` جديد، وتعديل VideoClip في `sharedassets*.assets`
(اسم الملف والموضع والحجم، و`m_Format` من 1 إلى 2). النتيجة مع DXVK: لا خطأ في `Player.log`، واللعبة تقف عند الشعار.
لم يُعرف هل السبب `m_Format` أم ملف WebM أم غيرهما.

## الحل (5.197.2)
DXMT ‏0.71 لهذه الألعاب وحدها، في Wine ستيم (10.0). المشاركة بين جهازي D3D11:
- ‏DXMT ‏0.70 و0.71: داخل العملية نفسها (طلب DXMT رقم 92)، بأي Wine.
- ‏DXMT ‏0.72 وما بعده، ومنه 0.81: عبر D3DKMT ‏(طلب 105)، ويحتاج Wine ‏10.18 أو أحدث.

جُرّب على ماك المستخدم داخل الجزء الأول (2026-12-31):
- ‏0.71 و0.70 مع Steam Overlay: الفيديو يظهر ثم تُغلق اللعبة بعد نحو 5 ثوانٍ (`SwapDeviceContextState is not implemented`).
- ‏0.71 مع منع `gameoverlayrenderer64` في AppDefaults للعبة: اكتملت المقدمة وظهرت القائمة. لا تصاعد في الذاكرة.

الاكتشاف (`unity_has_video`): اسم ‎.mp4 في ملفات ‎.assets ‏(كائن VideoClip) أو في StreamingAssets. وما خفي داخل حزم يكشفه خطأ
المشاركة في سجل آخر تشغيل (`shared_video_failed`)، فيُصلح من التشغيل التالي.

الجزء الثاني (Strangers Requiem، ‏1229890، ‏Unity 2023.1.2): الخطأ نفسه مع DXVK في سجله، وفيديوه MP4 في sharedassets0 و1. لم
يُجرَّب مع 0.71 بعد.

## أفكار لم تُجرَّب
- محرك Wine لستيم أحدث من 10.18 مع DXMT الحديث (لم نجد إصداراً من Sikarugir).
- لألعاب المشغّل المدمج بلا ستيم (Wine 11.18): DXMT 0.81 يملك المشاركة، ولم يُفحص فيديو Unity معه.
