# @arabizer-part indent=8
# ================= إغلاق النافذة ولعبة تعمل عبر ستيم المخفي =================
def steam_keeps_app(self):
    """لعبة تعمل عبر ستيم المخفي: نهاية البرنامج تنهيه وتنهيها معه. تُخفى النافذة، ويُغلق البرنامج بعد أن تنتهي اللعبة.
    الضغط على أيقونته في الـDock يعيد النافذة."""
    if sys.platform != "darwin" or getattr(self, "restarting", False) or not steamwin_installed() or not steamwin_game_open():
        return False
    app = QtWidgets.QApplication.instance()
    if getattr(self, "steam_wait_t", None) is None:
        t = self.steam_wait_t = QtCore.QTimer(self)
        t.setInterval(5000)
        t.timeout.connect(self.steam_wait_tick)
        app.applicationStateChanged.connect(self.steam_wait_state)
    self.steam_wait_free = 0
    app.setQuitOnLastWindowClosed(False)
    self.hide()
    self.steam_wait_t.start()
    return True


def steam_wait_tick(self):
    self.steam_wait_free = 0 if steamwin_game_open() else self.steam_wait_free + 1
    if self.steam_wait_free >= 3:  # بين لعبة ومشغّلها قد تمر ثوانٍ بلا عملية
        self.steam_wait_stop()
        self.close()
        QtWidgets.QApplication.quit()


def steam_wait_stop(self):
    self.steam_wait_t.stop()
    QtWidgets.QApplication.instance().setQuitOnLastWindowClosed(True)


def steam_wait_state(self, state):
    if state == Qt.ApplicationState.ApplicationActive and self.steam_wait_t.isActive():
        self.steam_wait_stop()
        self.show()
        self.raise_()
