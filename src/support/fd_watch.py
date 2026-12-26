# @arabizer-part indent=0
# =====================================================================
# الملفات المفتوحة: حد النظام، ومراقبة التسرّب
# =====================================================================
# ماك يعطي كل برنامج 256 ملفاً مفتوحاً فقط (ملفات، اتصالات شبكة، أنابيب). بلغه البرنامج عند مستخدم بعد دقائق من
# فتحه (مكتبة 46 لعبة بأغلفتها ومقاطعها)، وبعده يفشل كل شيء بـ«Too many open files»: قراءة مجلد لعبة، فتح اتصال، وحتى إرسال الخطأ نفسه.
# نرفع الحد عند البدء، ونراقب العدد: إن تجاوز ما لا يبلغه استعمال سليم يُسجَّل ما المفتوح بالضبط ليُعرف مصدر التسرّب.
FD_LOG = os.path.join(CACHE_DIR, "logs", "fd.log")
FD_WARN = 400  # استعمال سليم يبقى دون المئة


def fd_limit_raise(want=8192):
    """يرفع حد الملفات المفتوحة لهذا البرنامج (لا يغيّر إعداد النظام). يعيد الحد بعد الرفع، أو None على ويندوز."""
    try:
        import resource
    except ImportError:
        return None
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    for n in (want, 4096, 2048, 1024):
        if hard != resource.RLIM_INFINITY:
            n = min(n, hard)
        if n <= soft:
            break
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (n, hard))
            return n
        except (ValueError, OSError):
            continue
    return soft


def fd_inventory(top=12):
    """ما المفتوح الآن: العدد، وعدده حسب النوع، وأكثر المسارات تكراراً (ماك ولينكس)."""
    import stat
    kinds, paths, n = {}, {}, 0
    try:
        fds = [int(x) for x in os.listdir("/dev/fd") if x.isdigit()]
    except OSError:
        return {"count": 0, "kinds": {}, "paths": []}
    for fd in fds:
        try:
            st = os.fstat(fd)
        except OSError:
            continue  # رقم قائمة /dev/fd نفسها، أو أُغلق للتو
        n += 1
        m = st.st_mode
        k = ("socket" if stat.S_ISSOCK(m) else "pipe" if stat.S_ISFIFO(m) else "dir" if stat.S_ISDIR(m)
             else "file" if stat.S_ISREG(m) else "device" if stat.S_ISCHR(m) else "other")
        kinds[k] = kinds.get(k, 0) + 1
        if k in ("file", "dir"):
            pth = ""
            try:
                if sys.platform == "darwin":
                    import fcntl
                    pth = fcntl.fcntl(fd, 50, b"\0" * 1024).split(b"\0", 1)[0].decode("utf-8", "replace")  # F_GETPATH
                else:
                    pth = os.readlink("/proc/self/fd/%d" % fd)
            except Exception:  # noqa
                pass
            if pth:  # المجلد واسم الامتداد يكفيان لمعرفة المصدر، بلا أسماء ملفات المستخدم
                key = os.path.join(os.path.basename(os.path.dirname(pth)), "*" + os.path.splitext(pth)[1])
                paths[key] = paths.get(key, 0) + 1
    return {"count": n, "kinds": kinds, "paths": sorted(paths.items(), key=lambda kv: -kv[1])[:top]}


def fd_watch(every=60.0, warn=FD_WARN, logp=None):
    """خيط خفيف: حين يتجاوز العدد warn يكتب الجرد في logs/fd.log (يدخل التقرير) ويرسله مرة واحدة."""
    import threading

    def loop():
        told = False
        while True:
            time.sleep(every)
            try:
                inv = fd_inventory()
                if inv["count"] < warn:
                    continue
                os.makedirs(os.path.dirname(logp or FD_LOG), exist_ok=True)
                with open(logp or FD_LOG, "a", encoding="utf-8") as f:
                    f.write("%s %s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), VERSION, json.dumps(inv, ensure_ascii=False)))
                if not told:
                    told = True
                    tel_capture_msg("ملفات مفتوحة كثيرة (%d): تسرّب محتمل" % inv["count"], level="warning",
                                    tags={"kind": "fd-leak"}, extra=inv, fingerprint="fd-leak")
            except Exception:  # noqa
                pass
    t = threading.Thread(target=loop, name="fd_watch", daemon=True)
    t.start()
    return t
