# @arabizer-part indent=0
# ================= رموز دخول المنصات (سرّ مثل كلمة المرور) =================
# مكان واحد لكل منصة: سلسلة مفاتيح الماك، وإلا ملف لا يقرؤه إلا المستخدم. لا تُكتب في stores.json ولا في السجلات.
_SECRET_LINE_MAX = 3900  # ‎security -i‎ يقرأ سطراً طوله 4096 على الأكثر ويقصّ ما بعده: الأطول يذهب إلى الملف


def _keychain_on():
    return sys.platform == "darwin" and not os.environ.get("ARABIZER_NO_KEYCHAIN")  # المتغير للفحوص: لا تمس رموز المستخدم


def _secret_service(kind):
    return "app.gamearabizer." + kind  # بلا مسافات: يُكتب في ‎security -i‎ بلا علامات تنصيص


def _secret_file(kind):
    return os.path.join(CACHE_DIR, "steam_agent.token" if kind == "steam" else "store_%s.token" % kind)


def _security(args, stdin=None):
    """أداة سلسلة المفاتيح: (رمز الخروج، المخرجات). رمز الخروج None = لم تعمل أصلاً."""
    import subprocess
    try:
        r = subprocess.run(["/usr/bin/security"] + args, input=stdin, capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None, ""
    return r.returncode, r.stdout.decode("utf-8", "replace").strip()


def _keychain_read(kind):
    return _security(["find-generic-password", "-a", "refresh", "-s", _secret_service(kind), "-w"])


def _keychain_delete(kind):
    _security(["delete-generic-password", "-a", "refresh", "-s", _secret_service(kind)])


def secret_save(kind, token):
    """يحفظ الرمز ويتأكد بقراءته أنه حُفظ كاملاً. OSError إن لم يُحفظ في أي مكان."""
    f = _secret_file(kind)
    if _keychain_on():
        cmd = "add-generic-password -U -a refresh -s %s -w %s\n" % (_secret_service(kind), token)
        if len(cmd.encode()) <= _SECRET_LINE_MAX and re.fullmatch(r"[\w\-.~+/=|%:]+", token, re.A):
            _security(["-i"], cmd.encode())  # الأمر من stdin: الرمز لا يظهر في قائمة العمليات
            if _keychain_read(kind) == (0, token):
                try:
                    os.remove(f)
                except OSError:
                    pass
                return
        _keychain_delete(kind)  # لا يبقى فيها رمز ناقص أو قديم
    os.makedirs(CACHE_DIR, exist_ok=True)
    fd = os.open(f + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as h:
        h.write(token)
    replace_busy(f + ".tmp", f)


def secret_load(kind):
    """الرمز المحفوظ، أو "" إن لم يوجد. StoreError إن وُجدت سلسلة المفاتيح وتعذرت قراءتها الآن: هذا ليس خروجاً."""
    try:
        with open(_secret_file(kind), encoding="utf-8") as f:  # الملف موجود فقط حين لم تقبله السلسلة
            t = f.read().strip()
        if t:
            return t
    except OSError:
        pass
    if _keychain_on():
        rc, t = _keychain_read(kind)
        if rc == 0:
            return t
        if rc != 44:  # 44 = لا يوجد
            raise StoreError("تعذرت قراءة سلسلة مفاتيح macOS الآن. حاول بعد قليل.")
    return ""


def secret_delete(kind):
    if _keychain_on():
        _keychain_delete(kind)
    try:
        os.remove(_secret_file(kind))
    except OSError:
        pass
