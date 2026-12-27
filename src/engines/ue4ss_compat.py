# @arabizer-part indent=0
# ---------------- UE4SS مع نسخ محرك معدّلة: كشف انزياح جدول الدوال وتصحيحه ----------------
# UE4SS يصل إلى UObject::ProcessEvent (التي ينفّذ عبرها أوامر الإضافات في خيط اللعبة) برقم خانتها في جدول الدوال
# الافتراضية، والرقم ثابت لكل إصدار من المحرك. شركات تضيف دالة افتراضية قبلها (Square Enix: DRAGON QUEST III HD-2D،
# Kingdom Hearts 3)، فتنزاح الخانة ولا يعمل شيء: لا ترجمة أثناء اللعب، وخطاف LoadMap يوقف اللعبة.
# الحل الذي يدعمه UE4SS: ملف VTableLayout.ini بجانبه. نكتبه حين يختلف ما في ملف اللعبة عن المتوقع، لا لقائمة ألعاب.

UE4SS_PROFILE_VER = "2"  # يُرفع حين يتغير ما نضبطه في UE4SS: لعبة أُوقفت إضافتها بإعداد أقدم تُجرَّب مرة أخرى
UE_VTABLE_STOCK = {"4.27": (68, lambda: UE4SS_VTABLE_427)}  # الإصدار ← (خانة ProcessEvent الأصلية، القالب)
# بداية UObject::ProcessEvent في 4.2x: حفظ المسجلات، ثم قراءة InternalIndex (‎[rcx+0Ch]‎) ومقارنته بعدد الكائنات
_UE_PE_HEAD = re.compile(rb"\x40\x55\x56\x57\x41\x54\x41\x55\x41\x56\x41\x57\x48\x81\xEC..\x00\x00\x48\x8D\x6C\x24.", re.S)
UE_EXE_MAX = 600 * 1024 * 1024
# «++UE4+Release-4.27» بترميز UTF-16 كما هو مخزّن في الملف
_UE_BRANCH = re.compile(re.escape("++UE".encode("utf-16-le")) + b"[45]\x00" + re.escape("+Release-".encode("utf-16-le"))
                        + b"(\\d\x00\\.\x00(?:\\d\x00)+)")


def pe_sections(data):
    """(عنوان التحميل، {اسم القسم: (العنوان النسبي، موضعه في الملف، حجمه)}) لملف ويندوز 64-بت، أو None."""
    import struct
    try:
        if data[:2] != b"MZ":
            return None
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\0\0" or struct.unpack_from("<H", data, pe + 24)[0] != 0x20B:
            return None
        nsec, optsz = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
        base = struct.unpack_from("<Q", data, pe + 24 + 24)[0]
        out, p = {}, pe + 24 + optsz
        for _ in range(nsec):
            name = data[p:p + 8].rstrip(b"\0").decode("latin1")
            vsize, va, rsize, roff = struct.unpack_from("<IIII", data, p + 8)
            out.setdefault(name, (va, roff, min(rsize, vsize) if vsize else rsize))
            p += 40
        return base, out
    except (struct.error, IndexError):
        return None


def ue_engine_version(data):
    """إصدار المحرك من اسم فرعه داخل الملف («++UE4+Release-4.27» ← "4.27")، أو ""."""
    m = _UE_BRANCH.search(data)
    return m.group(1).decode("utf-16-le") if m else ""


def ue_process_event_slot(data):
    """رقم خانة UObject::ProcessEvent في جداول الدوال الافتراضية داخل ملف اللعبة، أو None إن لم تُعرف بيقين.
    الدالة تُعرف ببدايتها (واحدة فقط تطابق)، ثم يُبحث عن عنوانها في ‎.rdata‎: يظهر في جدول كل صنف، والجداول متلاصقة،
    فأصغر مسافة إلى بداية سلسلة مؤشرات الكود هي الخانة."""
    import struct
    ps = pe_sections(data)
    if not ps or ".text" not in ps[1] or ".rdata" not in ps[1]:
        return None
    base, secs = ps
    tva, toff, tsz = secs[".text"]
    rva, roff, rsz = secs[".rdata"]
    text = data[toff:toff + tsz]
    hits = [m.start() for m in _UE_PE_HEAD.finditer(text)
            if b"\x8B\x41\x0C" in text[m.start():m.start() + 120] and b"\x3B\x05" in text[m.start():m.start() + 120]]
    if len(hits) != 1:
        return None
    lo, hi = base + tva, base + tva + tsz
    key = struct.pack("<Q", lo + hits[0])
    rd = data[roff:roff + rsz]
    best, seen, pos = None, 0, 0
    while True:
        i = rd.find(key, pos)
        if i < 0:
            break
        pos = i + 8
        if i % 8:
            continue
        seen += 1
        k = 0
        while i - 8 * (k + 1) >= 0 and lo <= struct.unpack_from("<Q", rd, i - 8 * (k + 1))[0] < hi and k < 400:
            k += 1
        best = k if best is None else min(best, k)
    return best if seen >= 50 else None  # ProcessEvent في جدول كل صنف: مئات المرات؛ أقل من ذلك ليست هي


def ue4ss_vtable_layout(version, extra):
    """نص VTableLayout.ini: القالب الأصلي ومعه extra دالة مجهولة في آخر UObjectBase (كما في ملف UE4SS الجاهز
    للعبة Kingdom Hearts 3)، فتنزاح كل دوال UObject وما يرث منه بالمقدار نفسه."""
    tpl = UE_VTABLE_STOCK[version][1]()
    add = "".join("UnknownFunction_%d\n" % (i + 1) for i in range(extra))
    return tpl.replace("DeferredRegister\n", "DeferredRegister\n" + add, 1)


def ue4ss_vtable_fix(root, bin_dir, dll_dir, log=print):
    """يكتب VTableLayout.ini بجانب UE4SS.dll إن كانت خانة ProcessEvent في ملف اللعبة بعد مكانها الأصلي.
    يعيد عدد الخانات المنزاحة (0 = لا حاجة أو لا يُعرف). لا يستبدل ملفاً ليس من صنعنا."""
    ini = os.path.join(dll_dir, "VTableLayout.ini")
    try:
        old = None
        if os.path.isfile(ini):
            with open(ini, encoding="utf-8", errors="replace") as f:
                old = f.read().replace("\r\n", "\n")
        exes = sorted((os.path.getsize(os.path.join(bin_dir, n)), n) for n in os.listdir(bin_dir)
                      if n.lower().endswith(".exe"))
        if not exes or exes[-1][0] > UE_EXE_MAX:
            return 0
        with open(os.path.join(bin_dir, exes[-1][1]), "rb") as f:
            data = f.read()
    except OSError:
        return 0
    ver = ue_engine_version(data)
    slot = ue_process_event_slot(data) if ver in UE_VTABLE_STOCK else None
    extra = (slot - UE_VTABLE_STOCK[ver][0]) if slot is not None else 0
    if not 0 < extra <= 8:
        return 0
    new = ue4ss_vtable_layout(ver, extra)
    if old is not None and old not in [ue4ss_vtable_layout(ver, n) for n in range(1, 9)]:
        return 0  # ملف وضعه اللاعب أو حزمة أخرى: لا يُستبدل
    _record_installed(root, [os.path.relpath(ini, root)])  # حتى لو كان مطابقاً من قبل: «استرجاع الأصل» يزيله
    if old == new:
        return extra
    _write_text(ini, new)  # بلا تعليقات ولا أقسام زائدة: هكذا جُرّب على اللعبة
    log("Unreal %s: محرك هذه اللعبة معدّل (ProcessEvent في الخانة %d لا %d) — كُتب VTableLayout.ini لـ UE4SS"
        % (ver, slot, UE_VTABLE_STOCK[ver][0]))
    return extra
