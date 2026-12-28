# فيديو ألعاب Unity على الماك (Wine 10): ما عُرف وما جُرّب

اللعبة: Koumajou Remilia: Scarlet Symphony (Unity 2019.4.32f1، DirectX 11، ستيم لويندوز المخفي). آخر تجربة 2026-12-28.

## السبب
Unity يفك MP4 عبر Media Foundation في جهاز D3D11 منفصل، ثم يشارك الصورة مع جهاز الرسم (`IDXGIResource` shared handle).
- DXVK: ‏`Failed getting shared handle from IDXGIResource` ‏(0x80070057). اللعبة تتجاوز الفيديو وتكمل.
- DXMT 0.81: ‏`DeviceTexture: Invalid device handle` ثم 0x80004004. اللعبة تعيد المحاولة بلا نهاية: شاشة بيضاء. لا يُقترح DXMT لها.

## ما جُرّب وفشل
تحويل المقاطع إلى WebM (‏VP8 + Vorbis بـ ffmpeg) في ملف `.resource` جديد، وتعديل VideoClip في `sharedassets*.assets`
(اسم الملف والموضع والحجم، و`m_Format` من 1 إلى 2). النتيجة مع DXVK: لا خطأ في `Player.log`، واللعبة تقف عند الشعار.
لم يُعرف هل السبب `m_Format` أم ملف WebM أم غيرهما.

## أفكار لم تُجرَّب
- ‏WebM مع إبقاء `m_Format` على 1.
- إضافة BepInEx تجعل `VideoPlayer.source = Url` لملف ‎.webm‎، أو تتخطى الفيديو الذي لا يبدأ.
- إصدار Wine أحدث يدعم مشاركة D3DKMT.
