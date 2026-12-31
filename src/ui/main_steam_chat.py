# @arabizer-part indent=8
# ================= دردشة أصدقاء ستيم: فتحها وإشعاراتها وحالة الظهور =================
def steam_chat_running(self):
    pr = getattr(self, "steam_chat_proc", None)
    try:
        return pr is not None and pr.state() != QtCore.QProcess.ProcessState.NotRunning
    except RuntimeError:
        return False


def steam_chat_open(self, sid=""):
    """محادثة صديق في نافذة الدردشة داخل البرنامج. تبقى متصلة بعد إغلاق نافذتها فتصل الرسائل والمكالمات."""
    if self.steam_chat_running():
        self.web_send(self.steam_chat_proc, cmd="open", sid=sid)
    elif self.web_ready():
        self.steam_chat_start(cmd="open", sid=sid)


def steam_chat_background(self):
    """تتصل الدردشة بلا نافذة، فتظهر لأصدقائك بالحالة التي اخترتها. لا سؤال ولا صفحة دخول من تلقاء نفسها."""
    if self.steam_chat_running() or not steam_persona_here() or not self.web_ready(ask=False):
        return

    def go():
        if not self.steam_chat_running():
            self.steam_chat_start(cmd="load")
            self.steam_state_paint()
    threading.Thread(target=lambda: steam_agent_sid() and self.bridge.ui.emit(go), daemon=True).start()  # يقرأ سلسلة المفاتيح


def steam_chat_at_start(self):
    """عند فتح البرنامج: من اختار الظهور لأصدقائه يظهر. «غير مرئي» لا يحتاج عملية متصفح تعمل طوال الوقت."""
    if steam_persona() in ("online", "away"):
        self.steam_chat_background()


def steam_chat_start(self, **first):
    self.steam_chat_state, self._steam_chat_relogin = "", 0
    pr = self.web_spawn({"persona": STEAM_PERSONA.get(steam_persona() or "online", (1,))[0]}, self.steam_chat_event,
                        self.steam_chat_exit, flag="--chat")
    self.steam_chat_proc = pr
    self.steam_chat_login(lambda: self.web_send(pr, **first))


def steam_chat_login(self, then):
    """يسلّم النافذة دخولك إلى ستيم (في الذاكرة فقط). بلا دخول محفوظ تعرض صفحة دخول ستيم نفسها."""
    pr = self.steam_chat_proc

    def job():
        try:
            val = steam_agent_web_cookie()
        except Exception as ex:  # noqa
            _diag("steam chat login: %s" % (ex if isinstance(ex, StoreError) else type(ex).__name__))
            val = ""

        def go():
            if val:
                self.web_send(pr, cmd="cookie", value=val)
            then()
        self.bridge.ui.emit(go)
    threading.Thread(target=job, daemon=True).start()


def steam_chat_event(self, ev):
    if ev.get("state"):
        self.steam_chat_state = ev["state"]
        _diag("steam chat: " + ev["state"])
        if ev["state"] == "login" and self._steam_chat_relogin < 1 and steam_agent_sid():  # انتهى الرمز: واحد جديد مرة
            self._steam_chat_relogin += 1
            _steam_access.pop("web", None)
            self.steam_chat_login(lambda: self.web_send(self.steam_chat_proc, cmd="load"))
        self.steam_state_paint()
    elif ev.get("notify"):
        n = ev["notify"]
        _diag("steam chat: notify")  # بلا اسم ولا نص
        self.toast(n.get("title") or "أصدقاء Steam", n.get("body") or "", tone="info", ms=15000, actions=(
            ("افتح الدردشة", lambda: self.web_send(self.steam_chat_proc, cmd="click", id=n["id"])),))
    elif "persona" in ev:
        _diag("steam chat persona: %s" % ev["persona"])


def steam_chat_exit(self, crashed, _n):
    self.steam_chat_state = ""
    self.steam_state_paint()
    if crashed:
        self.toast("أصدقاء Steam", "أُغلقت الدردشة بسبب خطأ. افتحها من جديد من بطاقة Steam.", tone="warn")
