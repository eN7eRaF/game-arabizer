# @arabizer-part indent=4
# ================= بطاقة لعبة تتنزّل، في المكتبة نفسها =================
class DlArt(WideArt):
    """غلاف يتلوّن من أسفله مع التنزيل: ما لم يُنزَّل بعد رمادي معتم، وبينهما خط ذهبي رفيع."""
    def __init__(self, radius=12):
        super().__init__(radius)
        self.ratio, self.frozen = 0.0, False
        self._grey = None

    def set_ratio(self, ratio, frozen=False):
        ratio = max(0.0, min(1.0, ratio))
        if abs(ratio - self.ratio) > 0.0005 or frozen != self.frozen:
            self.ratio, self.frozen = ratio, frozen
            self.update()

    def paintEvent(self, ev):
        super().paintEvent(ev)
        r = QtCore.QRectF(self.rect())
        top = r.height() * (1.0 - self.ratio)
        if top < 1:
            return
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        clip = QtGui.QPainterPath()
        clip.addRoundedRect(r, self.radius, self.radius)
        p.setClipPath(clip)
        p.setClipRect(QtCore.QRectF(0, 0, r.width(), top), Qt.ClipOperation.IntersectClip)
        if self.pm is not None and self._cache:
            s = self._cache[1]
            if self._grey is None or self._grey[0] != s.cacheKey():
                self._grey = (s.cacheKey(), QtGui.QPixmap.fromImage(
                    s.toImage().convertToFormat(QtGui.QImage.Format.Format_Grayscale8)))
            p.drawPixmap(r, self._grey[1], QtCore.QRectF((s.width() - r.width()) / 2, (s.height() - r.height()) / 2,
                                                         r.width(), r.height()))
        p.fillRect(r, QtGui.QColor(0, 0, 0, 120))
        if self.ratio > 0:
            p.fillRect(QtCore.QRectF(0, top - 2, r.width(), 2),
                       _qc("wait", "#3A3E47") if self.frozen else _qc("accent", "#E0BC72"))
        p.end()


class DlTile(Tile):
    """بطاقة لعبة لم يكتمل تنزيلها: غلافها واسمها كبقية المكتبة، وتحتها شريط التنزيل وحاله. ضغطة تفتح صفحتها.
    لا تشغيل ولا تعريب قبل الاكتمال، فليست في ملف المكتبة: تُبنى من سجل التنزيلات (dl_library_jobs)."""
    ART = DlArt

    def __init__(self, main, j):
        self.key = j["key"]
        super().__init__(main, {"name": j.get("title") or self.key, "path": "dl:" + self.key,
                                "cover": store_cover_cached(dl_art_key(j))[0], "cover_tried": time.time(),
                                "source": STORE_NAMES.get(j.get("store"), "")})
        self.line.setFixedHeight(4)
        self.src_lbl.hide()  # السطر كله للنسبة والسرعة والوقت الباقي
        self.sync_job(j)

    def sync_state(self):
        """حالتها من التنزيل (sync_job) لا من التعريب."""

    def set_width(self, w):
        super().set_width(w)
        self.setFixedHeight(self.height() + 2)  # شريط التنزيل أسمك من خط التعريب

    def sync_job(self, j):
        txt, tone, ratio, frozen = self.main.dl_card_state(j)
        self.st_lbl.setText("\u200f" + txt)  # يبدأ بنسبة: بلا العلامة يُحاذى يساراً
        if self.st_lbl.property("tone") != tone:
            self.st_lbl.setProperty("tone", tone)
            repolish(self.st_lbl)
        self.setToolTip("\n".join(x for x in (j.get("title"), j.get("err") if j.get("status") == "error" else "") if x))
        if self.main.dl_state(j) == "installing":
            self.line.setRange(0, 0)
        else:
            self.line.setRange(0, 1000)
            self.line.setValue(int(ratio * 1000))
        self.line.set_waiting(frozen)
        self.art.set_ratio(ratio, frozen)

    def _can_quick_play(self):
        return False

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            QtCore.QTimer.singleShot(0, lambda k=self.key: self.main.dl_open_game(k))

    def build_menu(self):
        m = QtWidgets.QMenu(self)
        m.addAction("افتح صفحتها", lambda: self.main.dl_open_game(self.key))
        for text, cb in self.main.dl_actions(self.key):
            m.addAction(text, cb)
        m.addAction("عرض التنزيلات", self.main.open_downloads)
        return m


