# @arabizer-part indent=0
# ===================== تصحيح المحفوظ في الخلفية بلا تجميد الواجهة، ولا إعادة لما صُحّح =====================
# بايثون يشغّل خيطاً واحداً في اللحظة: حلقة طويلة في الخلفية تأخذ دور الواجهة فتتجمّد ثواني (تقرير 2027-01-02: ‏9 ثوانٍ).
# داخل quiet_work تعمل الحلقة أجزاء من ألف من الثانية ثم تنام مثلها. خارجها (التعريب نفسه) لا يتغيّر شيء.
_QUIET = threading.local()
QUIET_RUN, QUIET_REST = 0.004, 0.006
_FIXED_LOCK = threading.Lock()


@contextlib.contextmanager
def quiet_work():
    """ما بداخله في هذا الخيط يعمل على مهل."""
    old, _QUIET.since = getattr(_QUIET, "since", None), time.perf_counter()
    try:
        yield
    finally:
        _QUIET.since = old


def paced(items):
    """items كما هي، وداخل quiet_work يترك الدور للواجهة بين عنصر وآخر."""
    return items if getattr(_QUIET, "since", None) is None else _paced(items)


def _paced(items):
    for x in items:
        yield x
        if time.perf_counter() - (_QUIET.since or 0) > QUIET_RUN:
            time.sleep(QUIET_REST)
            _QUIET.since = time.perf_counter()


def _fixed_path():
    return os.path.join(CACHE_DIR, "fixed_files.json")


def _fixed_load():
    try:
        with open(_fixed_path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _fixed_sig(path):
    st = os.stat(path)
    return [st.st_mtime_ns, st.st_size, FIXES_REV]


def files_fixed(paths):
    """هل صُحّحت كل هذه الملفات بالقواعد الحالية (FIXES_REV) ولم تتغيّر بعدها؟ الملف غير الموجود لا يُحسب."""
    paths, done = [p for p in paths if os.path.isfile(p)], _fixed_load()
    try:
        return bool(paths) and all(done.get(os.path.abspath(p)) == _fixed_sig(p) for p in paths)
    except OSError:
        return False


def files_fixed_mark(paths):
    """يسجّل أن هذه الملفات صُحّحت، فلا تُفحص حتى تتغيّر أو تأتي قواعد جديدة."""
    with _FIXED_LOCK:
        done = _fixed_load()
        new = {k: v for k, v in done.items() if os.path.isfile(k)}
        for p in paths:
            try:
                new[os.path.abspath(p)] = _fixed_sig(p)
            except OSError:
                continue
        if new == done:
            return
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(_fixed_path() + ".tmp", "w", encoding="utf-8") as f:
                json.dump(new, f, ensure_ascii=False)
            os.replace(_fixed_path() + ".tmp", _fixed_path())
        except OSError:
            pass  # قرص ممتلئ: يُعاد الفحص في المرة القادمة
