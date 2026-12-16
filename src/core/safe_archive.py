# @arabizer-part indent=0
# =====================================================================
# 0c) فك الأرشيفات بأمان (zip / tar / 7z) — ضد Zip-Slip
# =====================================================================
# البرنامج يفك أرشيفات منزّلة من الإنترنت (ألعاب، إضافات، أدوات). أرشيف خبيث قد يحمل مسارات مثل ‎../../x‎
# أو مساراً مطلقاً أو رابطاً رمزياً يشير خارج المجلد، فيكتب ملفات خارج الوجهة. safe_extract هي الطريق الوحيد
# للفك داخل البرنامج: ترفض الأرشيف كله بخطأ واضح (لا تتخطى الملف بصمت)، وتحفظ صلاحيات التشغيل والروابط
# الرمزية التي تبقى داخل المجلد (ألعاب الماك ولينكس تحتاجها).


class UnsafeArchiveError(Exception):
    """أرشيف فيه مسار أو رابط يخرج من مجلد الوجهة."""


def _arc_norm(p):
    return os.path.normcase(os.path.abspath(p))


def _arc_within(root, path):
    root, path = _arc_norm(root), _arc_norm(path)
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def _arc_refuse(archive, name, why):
    raise UnsafeArchiveError("أرشيف غير آمن (%s): «%s» %s — أوقفت الفك" % (os.path.basename(str(archive)), name, why))


def _arc_check_name(archive, name):
    """يرفض المسار المطلق (/x أو C:\\x) وأي جزء ‎..‎ — بالفاصلين / و \\ على كل الأنظمة."""
    parts = re.split(r"[/\\]", name)
    if name.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", name):
        _arc_refuse(archive, name, "مسار مطلق")
    if ".." in parts:
        _arc_refuse(archive, name, "يخرج من المجلد بـ ..")


def _arc_check_link(archive, dest, name, link, hard=False):
    """رابط رمزي: هدفه نسبةً لمجلده يجب أن يبقى داخل الوجهة. رابط صلب: هدفه نسبةً لجذر الأرشيف."""
    if os.path.isabs(link) or link.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", link):
        _arc_refuse(archive, name, "رابط إلى مسار مطلق")
    base = dest if hard else os.path.dirname(os.path.join(dest, name))
    if not _arc_within(dest, os.path.normpath(os.path.join(base, link))):
        _arc_refuse(archive, name, "رابط يشير خارج المجلد")


def _arc_check_real(archive, dest_real, name, target):
    """قبل الكتابة: المسار الحقيقي (بعد اتباع الروابط الموجودة) يجب أن يبقى داخل الوجهة."""
    if not _arc_within(dest_real, os.path.realpath(target)):
        _arc_refuse(archive, name, "يمر عبر رابط يخرج من المجلد")


def _safe_unzip(archive, dest_real):
    import zipfile
    import stat
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        links = {}
        for info in infos:  # فحص كامل قبل كتابة أي ملف
            _arc_check_name(archive, info.filename)
            if stat.S_ISLNK(info.external_attr >> 16):
                links[info.filename] = z.read(info).decode("utf-8", "replace")
                _arc_check_link(archive, dest_real, info.filename, links[info.filename])
        for info in infos:
            mode = info.external_attr >> 16
            target = os.path.join(dest_real, info.filename)
            _arc_check_real(archive, dest_real, info.filename, os.path.dirname(target.rstrip("/\\")))
            if info.filename in links:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                try:
                    if os.path.lexists(target):
                        os.remove(target)
                    os.symlink(links[info.filename], target)
                except OSError:
                    pass  # ويندوز بلا صلاحية الروابط
                continue
            if not info.is_dir() and os.path.islink(target):
                os.remove(target)  # لا نكتب عبر رابط موجود
            out = z.extract(info, dest_real)
            if mode and not info.is_dir() and os.name != "nt":
                try:
                    os.chmod(out, (stat.S_IMODE(mode) & 0o777) | 0o600)
                except OSError:
                    pass


def _arc_check_tar_member(archive, dest_real, m):
    _arc_check_name(archive, m.name)
    if m.issym():
        _arc_check_link(archive, dest_real, m.name, m.linkname)
    elif m.islnk():
        _arc_check_name(archive, m.linkname)
        _arc_check_link(archive, dest_real, m.name, m.linkname, hard=True)
    elif not (m.isfile() or m.isdir()):
        _arc_refuse(archive, m.name, "ملف جهاز أو نوع خاص")


def _safe_untar(archive, t, dest_real):
    import tarfile
    if hasattr(tarfile, "data_filter"):  # بايثون 3.12+ والإصدارات المحدّثة: مرشّح «data» الرسمي
        def _filt(m, path):
            _arc_check_tar_member(archive, dest_real, m)  # نفس رسائل الرفض في كل الإصدارات
            return tarfile.data_filter(m, path)
        try:
            t.extractall(dest_real, filter=_filt)
        except tarfile.FilterError as e:
            _arc_refuse(archive, getattr(getattr(e, "tarinfo", None), "name", "?"), str(e))
        return
    # بايثون أقدم (مثل 3.9 المرفق مع الماك): نفس قواعد «data» يدوياً، ملفاً بعد ملف
    for m in t:
        _arc_check_tar_member(archive, dest_real, m)
        target = os.path.join(dest_real, m.name)
        _arc_check_real(archive, dest_real, m.name, os.path.dirname(target.rstrip("/\\")))
        if not m.isdir() and os.path.islink(target):
            os.remove(target)
        m.mode = (m.mode & 0o755) | (0o700 if m.isdir() else 0o600)  # بلا setuid ولا كتابة للآخرين
        m.uid = m.gid = 0
        m.uname = m.gname = ""
        t.extract(m, dest_real, set_attrs=not m.isdir())


def _safe_un7z(archive, dest_real):
    import py7zr
    with py7zr.SevenZipFile(archive) as z:
        for n in z.getnames():
            _arc_check_name(archive, n)
    with py7zr.SevenZipFile(archive) as z:
        z.extractall(dest_real)


def safe_extract(archive, dest, kind=None):
    """يفك zip / tar (gz, bz2, xz) / 7z إلى dest بأمان. archive مسار ملف، أو TarFile مفتوح (مثل تدفق zstd).
    kind="7z" يفرض النوع حين لا يدل عليه الاسم. يرفع UnsafeArchiveError عند أي مسار أو رابط يخرج من dest."""
    import tarfile
    os.makedirs(dest, exist_ok=True)
    dest_real = os.path.realpath(dest)
    if isinstance(archive, tarfile.TarFile):
        _safe_untar(archive.name or "tar", archive, dest_real)
        return
    low = str(archive).lower()
    if kind == "7z" or low.endswith(".7z"):
        _safe_un7z(archive, dest_real)
        return
    import zipfile
    if low.endswith(".zip") or zipfile.is_zipfile(archive):
        _safe_unzip(archive, dest_real)
        return
    with tarfile.open(archive) as t:  # مرور واحد: فحص الأعضاء مسبقاً يعيد فك الضغط مرتين (أرشيفات الألعاب كبيرة)
        _safe_untar(archive, t, dest_real)
