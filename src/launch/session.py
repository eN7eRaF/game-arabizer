# @arabizer-part indent=0
# ---------------- جلسة لعب: متابعة لعبة تعمل، أياً كان من شغّلها ----------------
# proc: عملية شغّلناها نحن (Popen). external: يشغّلها ستيم أو GameHub أو ستيم لويندوز، فنعرفها من عملياتها.
# وقت اللعب يُضاف مرة واحدة عند انتهاء الجلسة (session_close).


def session_find_external(root):
    """عمليات لعبة ويندوز شغّلها برنامج آخر (نعرفها من اسم ملف التشغيل exe في سطر الأوامر)."""
    import subprocess
    try:
        exes = [n for n in os.listdir(root) if n.lower().endswith(".exe") and not SKIP_EXE.search(n)]
    except OSError:
        return []
    pids = []
    for n in exes:
        try:
            out = subprocess.run(["pgrep", "-f", re.escape(n)], capture_output=True, text=True, timeout=5).stdout
            pids += [int(x) for x in out.split() if x.strip().isdigit() and int(x) != os.getpid()]
        except Exception:  # noqa
            pass
    return sorted(set(pids))


class GameSession:
    def __init__(self, root, proc=None, pids=None, kind=None, t0=None, log=None):
        self.root = root
        self.proc = proc
        self.pids = list(pids or [])
        self.kind = kind or ("proc" if proc is not None else "external")
        self.t0 = t0 or time.time()
        self.log = log if log is not None else getattr(proc, "arabizer_log", None)
        self.closed = False
        self.user_quit = False  # اللاعب ضغط «إنهاء اللعبة»: ليس فشلاً

    def alive(self):
        if self.proc is not None:
            return self.proc.poll() is None
        self.pids = session_find_external(self.root)
        return bool(self.pids)

    def elapsed(self):
        return time.time() - self.t0

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.terminate()
            except Exception:  # noqa
                pass
            return
        import signal
        for pid in self.pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass


def session_close(session):
    """انتهت الجلسة: وقت اللعب وآخر مرة، مرة واحدة فقط."""
    if session.closed:
        return
    session.closed = True
    e = lib_get(session.root) or {}
    lib_set(session.root, playtime=(e.get("playtime") or 0) + session.elapsed(), last_played=time.time())


def session_adopt(roots):
    """عند فتح البرنامج: ألعاب خارجية ما زالت تعمل (شُغّلت قبل إغلاقه). يُحسب وقتها من الآن فقط."""
    out = {}
    for r in roots:
        pids = session_find_external(r)
        if pids:
            out[r] = GameSession(r, pids=pids, kind="external")
    return out
