# @arabizer-part indent=0
# ---------------- UE4SS مع نسخ محرك معدّلة: كشف انزياح جدول الدوال وتصحيحه ----------------
# UE4SS يصل إلى UObject::ProcessEvent (التي ينفّذ عبرها أوامر الإضافات في خيط اللعبة) برقم خانتها في جدول الدوال
# الافتراضية، والرقم ثابت لكل إصدار من المحرك. شركات تضيف دالة افتراضية قبلها (Square Enix: DRAGON QUEST III HD-2D،
# Kingdom Hearts 3)، فتنزاح الخانة ولا يعمل شيء: لا ترجمة أثناء اللعب، وخطاف LoadMap يوقف اللعبة.
# الحل الذي يدعمه UE4SS: ملف VTableLayout.ini بجانبه. نكتبه حين يختلف ما في ملف اللعبة عن المتوقع، لا لقائمة ألعاب.

UE4SS_PROFILE_VER = "4"  # يُرفع حين يتغير ما نضبطه في UE4SS: لعبة أُوقفت إضافتها بإعداد أقدم تُجرَّب مرة أخرى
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


def ue_process_event(data):
    """((عنوان التحميل، الأقسام)، كود ‎.text‎، موضع UObject::ProcessEvent فيه)، أو None إن لم تُعرف الدالة بيقين (بدايتها
    تطابق مكاناً واحداً فقط)."""
    ps = pe_sections(data)
    if not ps or ".text" not in ps[1] or ".rdata" not in ps[1]:
        return None
    _, toff, tsz = ps[1][".text"]
    text = data[toff:toff + tsz]
    hits = [m.start() for m in _UE_PE_HEAD.finditer(text)
            if b"\x8B\x41\x0C" in text[m.start():m.start() + 120] and b"\x3B\x05" in text[m.start():m.start() + 120]]
    return (ps, text, hits[0]) if len(hits) == 1 else None


def ue_process_event_slot(data):
    """رقم خانة UObject::ProcessEvent في جداول الدوال الافتراضية داخل ملف اللعبة، أو None إن لم تُعرف بيقين.
    الدالة تُعرف ببدايتها (واحدة فقط تطابق)، ثم يُبحث عن عنوانها في ‎.rdata‎: يظهر في جدول كل صنف، والجداول متلاصقة،
    فأصغر مسافة إلى بداية سلسلة مؤشرات الكود هي الخانة."""
    import struct
    found = ue_process_event(data)
    if not found:
        return None
    (base, secs), _text, at = found
    tva, _toff, tsz = secs[".text"]
    _rva, roff, rsz = secs[".rdata"]
    lo, hi = base + tva, base + tva + tsz
    key = struct.pack("<Q", lo + at)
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


def ue_game_exe(bin_dir):
    """محتوى ملف اللعبة نفسها (أكبر ‎.exe‎ في مجلدها)، أو b"" إن لم يوجد أو كان أكبر من المعقول."""
    exes = sorted((os.path.getsize(os.path.join(bin_dir, n)), n) for n in os.listdir(bin_dir)
                  if n.lower().endswith(".exe"))
    if not exes or exes[-1][0] > UE_EXE_MAX:
        return b""
    with open(os.path.join(bin_dir, exes[-1][1]), "rb") as f:
        return f.read()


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
        data = ue_game_exe(bin_dir)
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


# ---------------- حقل زائد في GUObjectArray (DRAGON QUEST VII Reimagined) ----------------
# UE4SS تسجّل نفسها في قائمتي مراقبة إنشاء الكائنات وحذفها داخل GUObjectArray (‎+0x68‎ و‎+0x78‎ في 4.27)، وتحتاج الثانية
# لتعرف أن كائناً حُذف. محرك DRAGON QUEST VII فيه عدّاد قبلهما فصارتا في ‎+0x70‎ و‎+0x80‎: قرأت عنواناً فارغاً وانهارت عند البدء.
# لا إعداد في UE4SS 3.0.1 لهذا المكان، فتُعدَّل نسختها في مجلد هذه اللعبة وحدها: الدوال الأربع التي تستعمل القائمتين تقرأ
# عنواناً ثانياً = عنوان GUObjectArray + المقدار الزائد، يُحسب حين تضبط UE4SS العنوان الأول. المواضع تخص UE4SS_v3.0.1.zip.
_UE_LISTENER_LOCK = 0x88  # مكان قفل قائمة الحذف في المحرك الأصلي، وقائمتها قبله بـ 0x10
_UE_NUM_OBJECTS = 0x24  # عدد الكائنات في GUObjectArray: أول ما تقارن به ProcessEvent
_UE4SS_ARRAY, _UE4SS_ARRAY2 = 0xEE2A18, 0xEEFC40  # متغير العنوان، وفراغ في آخر ‎.data‎ للعنوان الثاني
_UE4SS_SET, _UE4SS_SET2 = 0x528B60, 0x528B86  # الدالة التي تضبط العنوان، والفراغ الذي تُكمل فيه
_UE4SS_READS = ((0x5651A8, b"\x48\x8B\x05"), (0x5651FA, b"\x48\x8B\x1D"), (0x565470, b"\x4C\x8B\x15"),  # قائمة الإنشاء
                (0x565308, b"\x48\x8B\x05"), (0x56535D, b"\x48\x8B\x1D"), (0x5654C0, b"\x4C\x8B\x15"))  # قائمة الحذف


def ue_listener_shift(data):
    """بكم بايت أُزيحت قائمتا مراقبة الكائنات في ملف اللعبة عن مكانهما الأصلي؟ 0 = لا إزاحة أو لا دليل كافياً.
    عنوان GUObjectArray من ProcessEvent، ثم أين يقفل كود اللعبة قفل قائمة الحذف (‎lea rcx,[القفل]‎ ثم نداء نظام)."""
    import struct
    found = ue_process_event(data)
    if not found:
        return 0
    (_base, secs), text, at = found
    tva = secs[".text"][0]
    p = text.index(b"\x3B\x05", at)
    arr = tva + p + 6 + struct.unpack_from("<i", text, p + 2)[0] - _UE_NUM_OBJECTS
    locks, used = set(), set()
    for m in re.finditer(rb"\x48\x8D\x0D", text):
        q = m.start()
        if q + 9 > len(text):
            break
        off = tva + q + 7 + struct.unpack_from("<i", text, q + 3)[0] - arr
        if 0x60 <= off <= _UE_LISTENER_LOCK + 0x20 and off % 8 == 0:
            used.add(off)
            if off >= _UE_LISTENER_LOCK and text[q + 7:q + 9] == b"\xFF\x15":
                locks.add(off)
    if len(locks) != 1:
        return 0
    lock = locks.pop()
    return lock - _UE_LISTENER_LOCK if lock - 0x10 in used else 0


def ue4ss_listener_code(shift):
    """[(الموضع في UE4SS.dll، الكود)] لإزاحة shift؛ 0 = الكود الأصلي."""
    import struct

    def rip(op, at, target):  # تعليمة طولها 7 بايت عنوانها نسبي لما بعدها
        return op + struct.pack("<i", target - at - 7)
    head, tail = rip(b"\x48\x89\x15", _UE4SS_SET, _UE4SS_ARRAY), b""
    if shift:  # mov [العنوان],rdx ؛ add rdx,shift ؛ jmp ← mov [العنوان الثاني],rdx ؛ ret
        head += b"\x48\x83\xC2" + bytes([shift, 0xEB, _UE4SS_SET2 - _UE4SS_SET - 13])
        tail = rip(b"\x48\x89\x15", _UE4SS_SET2, _UE4SS_ARRAY2)
    else:
        head += b"\xC3"
    out = [(_UE4SS_SET, head.ljust(16, b"\xCC")), (_UE4SS_SET2, (tail and tail + b"\xC3").ljust(10, b"\xCC"))]
    out += [(at, rip(op, at, _UE4SS_ARRAY2 if shift else _UE4SS_ARRAY)) for at, op in _UE4SS_READS]
    return [(at - 0xC00, code) for at, code in out]  # ‎.text‎: العنوان 0x1000 في الموضع 0x400


# ‎IsValid()‎ في إضافات Lua: UE4SS 3.0.1 تقرأ رقم الكائن من ذاكرته ثم تسأل قائمة الكائنات الحية عن عنوانه. كائن حُذف وعادت
# ذاكرته للنظام يُسقط اللعبة عند القراءة، وpcall لا تمنع هذا النوع. النداءات نفسها بترتيب آمن: السؤال أولاً. أربع نسخ من الدالة.
_UE4SS_ISVALID = (0x38A406, 0x38A493, 0x3B2356, 0x3B23E3)
_UE4SS_OBJECTS, _UE4SS_INDEX, _UE4SS_ALIVE = 0xEE29D8, 0x4BAA20, 0x3A0C60  # مصفوفة الكائنات، ورقم الكائن، والقائمة الحية


def ue4ss_isvalid_code(safe):
    """[(الموضع في UE4SS.dll، الكود)] لجزء الفحص في IsValid: الأصلي، أو الآمن (بالطول نفسه)."""
    import struct
    out = []
    for at in _UE4SS_ISVALID:
        def rel(op, pos, target):
            return op + struct.pack("<i", target - pos - len(op) - 4)
        ask = 0 if safe else 60  # مكان سؤال القائمة الحية في الكود
        read = 13 if safe else 0
        reading = (b"\x48\x89\x5C\x24\x30" + rel(b"\x48\x8B\x1D", at + read + 5, _UE4SS_OBJECTS)
                   + b"\x48\x89\x7C\x24\x38\x48\x8B\x3B" + rel(b"\xE8", at + read + 20, _UE4SS_INDEX)
                   + b"\x8B\xD0\x48\x8B\xCB\xFF\x57\x70\x48\x8B\xD0\x48\x8B\xCB\xFF\x57\x08"
                   + b"\x48\x8B\x7C\x24\x38\x48\x8B\x5C\x24\x30\x84\xC0")
        alive, obj = rel(b"\xE8", at + ask, _UE4SS_ALIVE) + b"\x84\xC0", b"\x48\x8B\x4E\x70"
        code = alive + b"\x74\x40" + obj + reading + b"\x75\x04" if safe else reading + b"\x75\x11" + obj + alive + b"\x74\x04"
        out.append((at - 0xC00, code))
    return out


def ue4ss_listener_fix(root, bin_dir, dll_dir, log=print):
    """يضبط نسخة UE4SS في مجلد اللعبة على مكان قائمتي مراقبة الكائنات في ملفها. يعيد False إن كانت UE4SS ستنهار مع هذه
    اللعبة ولا نستطيع ضبطها (نسخة لا نعرفها، أو ملف لا يُكتب). ومعه ترتيب IsValid الآمن في كل لعبة."""
    dll = os.path.join(dll_dir, "UE4SS.dll")
    try:
        shift = ue_listener_shift(ue_game_exe(bin_dir))
        with open(dll, "rb") as f:
            data = f.read()
    except OSError:
        return True  # لا يُعرف شيء: كما كان
    now = next((n for n in (0, 8, 16, 24, 32)
                if all(data[at:at + len(c)] == c for at, c in ue4ss_listener_code(n))), None)
    if now is None:
        return not shift
    known = all(data[at:at + len(c)] == c for at, c in ue4ss_isvalid_code(False))
    if now == shift and not known:
        return True
    new = bytearray(data)
    for at, c in ue4ss_listener_code(shift) + (ue4ss_isvalid_code(True) if known else []):
        new[at:at + len(c)] = c
    try:
        _backup_once(root, dll)
        with open(dll + ".tmp", "wb") as f:
            f.write(new)
        os.replace(dll + ".tmp", dll)
    except OSError as ex:
        log("Unreal: تعذر ضبط UE4SS على محرك هذه اللعبة: %s" % ex)
        return not shift or now == shift
    if now == shift:
        return True
    log("Unreal: محرك هذه اللعبة معدّل (قوائم الكائنات مزاحة %d بايت) — ضُبطت UE4SS عليه" % shift)
    return True
