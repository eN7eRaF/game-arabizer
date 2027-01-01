# @arabizer-part indent=4
# ================= لعبة في المكتبة: بياناتها وحالها وأوامرها في مكان واحد، مهما كان شكل العرض =================
class LibCard:
    """ما تعرفه كل أشكال العرض عن لعبة واحدة. الأنواع الثلاثة تحته: على الجهاز، وتتنزّل، وغير مثبتة.
    لا رسم هنا: الشكل يسأل عن الاسم والحال والزر والغلاف، ويمرّر الضغطة إلى أوامرها."""
    grid = None     # الشبكة التي تعرضها الآن
    wait = 0.0      # صورتها في الطريق من الإنترنت حتى هذا الوقت
    moving = False  # شريطها يتحرك بلا نسبة معروفة
    line_h = 2

    def __init__(self, main, key, name):
        self.main, self.key, self.name = main, key, name
        self.asked = set()  # مقاسات طُلب غلافها منذ آخر تحديث للمكتبة

    def state(self):
        """(النص، لونه، نسبة الخط أو None بلا خط، رمادي؟)"""
        return "", "muted", None, False

    def side(self):
        """ما يُكتب في آخر سطر الحال: مصدرها."""
        return ""

    def tip(self):
        return self.name

    def badge(self):
        return ""

    def running(self):
        return False

    def button(self, active):
        """زر على الغلاف: (نصه، شكله) أو None. active: المؤشر أو التحديد عليها."""
        return None

    def press(self):
        """ضغطة الزر الذي على الغلاف."""

    def row_button(self):
        """زر سطرها في القائمة: (نصه، شكله) أو None. الشكل off: خبر لا يُضغط."""
        return None

    def row_press(self):
        """ضغطة زر السطر."""

    def played(self):
        """وقت اللعب بالثواني."""
        return 0

    def last(self):
        """آخر مرة لُعبت."""
        return 0

    def recent(self):
        """آخر نشاط لها: لعب أو تعريب أو تثبيت."""
        return self.last()

    def engine(self):
        """محركها، للتجميع."""
        return ""

    def can_play(self):
        return False

    def play(self):
        """تشغيلها مباشرة."""

    def open(self):
        """صفحتها."""

    def menu(self):
        """قائمة خياراتها (QMenu)."""

    # الثلاثة التالية تُستدعى في خيط خلفي: لا واجهة فيها
    # wide: الصورة العريضة، أو "hero" صورة رأس اللعبة، وإلا الغلاف الطولي
    def find_art(self, wide):
        """صورتها المحفوظة على الجهاز، أو None."""

    def wants_art(self, wide):
        """هل تُطلب صورتها من الإنترنت؟"""
        return False

    def fetch_art(self, wide):
        """يجلب صورتها. يعيد True إن وصل جديد."""
        return False

    def art_id(self, wide):
        """رقم طلب الصورة: لا يتكرر الطلب نفسه في التشغيلة الواحدة."""
        return self.key


class GameCard(LibCard):
    """لعبة في المكتبة (على الجهاز)."""
    def __init__(self, main, it):
        nm = it.get("_display") or it.get("name", "?")
        super().__init__(main, it.get("path", ""), nm + ("  ·  %d أجزاء" % it["_parts"] if it.get("_parts", 1) > 1 else ""))
        self.it, self.path = it, it.get("path", "")
        self.here = os.path.exists(self.path)  # مرة مع كل تحديث للمكتبة، لا مع كل رسمة

    def state(self):
        return tile_state(self.main, self.it, self.here)

    def tone(self):
        """حال تعريبها: plain وwarn وok… (game_status)."""
        return game_status(self.it, self.here)[1]

    def side(self):
        return game_source_name(self.it)

    def tip(self):
        t = self.it.get("name", "")
        if self.it.get("_parts", 1) > 1:
            t += "\n%d أجزاء — تختار الجزء عند التشغيل" % self.it["_parts"]
        return t + ("\nنسخة جديدة متوفرة في صفحة اللعبة" if self.badge() else "")

    def badge(self):
        return "⬆  v%s" % self.it["new_ver"] if self.it.get("new_ver") else ""

    def running(self):
        return self.path in self.main.running

    def button(self, active):
        if self.it.get("dl_fresh") and self.tone() == "plain":  # اكتمل تنزيلها الآن: التعريب بضغطة
            return "عرّب الآن", "accent"
        return None

    def press(self):
        self.main.arabize_fresh(self.path)

    def row_button(self):
        if self.running():
            return "تعمل الآن", "off"
        return self.button(True) or (("العب", "play") if self.can_play() else None)

    def row_press(self):
        (self.press if self.button(True) else self.play)()

    def arabic(self):
        """تعمل بالعربية الآن."""
        return self.tone() in ("ok", "warn", "info") and not self.it.get("original")

    def next_step(self):
        """الزر الثاني في صف «آخر ما لعبت»: (نصه، شكله، ما يفعله). يعرّبها أو يكمل تعريبها، وإن اكتمل فصفحتها."""
        t = {"warn": "أكمل التعريب", "plain": "عرّبها"}.get(self.tone())
        return (t, "light", lambda: self.main.start_job(self.path)) if t else ("صفحة اللعبة", "light", self.open)

    def played(self):
        return self.it.get("playtime") or 0

    def last(self):
        return self.it.get("last_played") or 0

    def recent(self):
        return max(self.last(), self.it.get("updated") or 0, self.it.get("added") or 0)

    def engine(self):
        return lib_engine_name(self.it)

    def can_play(self):
        return not self.running() and self.here

    def play(self):
        self.main.play(self.path)

    def open(self):
        self.main.open_game(self.path)

    def menu(self):
        return self.main.build_game_menu(self.path, self.it)

    def find_art(self, wide):
        order = (find_hero, find_wide, find_cover) if wide == "hero" else (find_wide, find_cover) if wide else (find_cover, find_wide)
        return next(filter(None, (f(self.it, allow_net=False) for f in order)), None)

    def _due(self, k):
        return time.time() - (self.it.get(k) or 0) > 86400  # مرة في اليوم على الأكثر

    def wants_art(self, wide):
        return wide == "hero" and self._wants_hero() or self._wants_cover() or self._wants_wide()

    def _wants_cover(self):
        better = bool(cfg.get("sgdb_key")) and not self.it.get("cover") and not os.path.exists(auto_cover_path(self.path))
        return self._due("cover_tried") and (better or not find_cover(self.it, allow_net=False))

    def _wants_hero(self):
        return self._due("hero_tried") and not find_hero(self.it, allow_net=False)

    def _wants_wide(self):
        return self._due("wide_tried2") and not os.path.exists(_art_path(self.path, "_wide.jpg"))

    def fetch_art(self, wide):
        got = False
        if self._wants_cover():
            lib_set(self.path, cover_tried=time.time())
            got = bool(find_cover(self.it, allow_net=True))
        if self._wants_wide():
            lib_set(self.path, wide_tried2=time.time())
            got = bool(find_wide(self.it, allow_net=True)) or got
        if wide == "hero" and self._wants_hero():
            lib_set(self.path, hero_tried=time.time())
            got = bool(find_hero(self.it, allow_net=True)) or got
        return got

    def art_id(self, wide):
        return self.key, wide == "hero"


class StoreArtCard(LibCard):
    """لعبة ليست على الجهاز بعد: غلافها من منصتها."""
    def art(self):
        """اللعبة بصيغة المنصة (store_cover_fetch)."""

    def find_art(self, wide):
        p = store_art_path(self.art()) if wide else None
        return p if p and os.path.exists(p) else store_cover_cached(self.art())[0]

    def wants_art(self, wide):
        if wide:
            return bool(self.art().get("image")) and not os.path.exists(store_art_path(self.art()))
        return not store_cover_cached(self.art())[1]

    def fetch_art(self, wide):
        return bool((store_art_fetch if wide else store_cover_fetch)(self.art()))

    def art_id(self, wide):
        return self.key, self.art().get("image"), wide


class DlCard(StoreArtCard):
    """لعبة لم يكتمل تنزيلها. لا تشغيل ولا تعريب قبل الاكتمال، فليست في ملف المكتبة: تُبنى من سجل التنزيلات."""
    line_h = 4

    def __init__(self, main, j):
        super().__init__(main, "dl:" + j["key"], j.get("title") or j["key"])
        self.sync(j)

    def sync(self, j):
        """حال التنزيل الآن."""
        if getattr(self, "j", None) and self.j.get("image") != j.get("image"):
            self.asked.clear()  # عُرف رابط صورتها بعد أن بدأ تنزيلها
        self.j, self.dl_key = j, j["key"]
        self.st = self.main.dl_card_state(j)
        self.moving = self.main.dl_state(j) == "installing"

    def state(self):
        return self.st

    def tip(self):
        return "\n".join(x for x in (self.name, self.j.get("err") if self.j.get("status") == "error" else "") if x)

    def side(self):
        return STORE_NAMES.get(self.j.get("store"), "") if self.grid is not None and self.grid.view == "list" else ""

    def row_button(self):
        act = self.main.dl_actions(self.dl_key)
        return (act[0][0], "light") if act else None

    def row_press(self):
        act = self.main.dl_actions(self.dl_key)
        if act:
            act[0][1]()

    def open(self):
        self.main.dl_open_game(self.dl_key)

    def menu(self):
        m = QtWidgets.QMenu(self.main)
        m.addAction("افتح صفحتها", self.open)
        for text, cb in self.main.dl_actions(self.dl_key):
            m.addAction(text, cb)
        m.addAction("عرض التنزيلات", self.main.open_downloads)
        return m

    def art(self):
        return dl_art_key(self.j)


class OwnedCard(StoreArtCard):
    """لعبة في حساب اللاعب ليست على جهازه."""
    def __init__(self, main, g):
        super().__init__(main, g["key"], g["title"])
        self.g = g

    def state(self):
        txt, tone = self.main.stores_status(self.g)
        return txt, tone, None, False

    def side(self):
        return STORE_NAMES[self.g["store"]]

    def tip(self):
        return self.main.stores_item_tip(self.g)

    def button(self, active):
        if not active:
            return None
        return self.main.stores_action_text(self.g), "busy" if self.key in self.main.stores_busy else "light"

    def press(self):
        self.main.store_action(self.g)

    def row_button(self):
        return self.main.stores_action_text(self.g), "off" if self.key in self.main.stores_busy else "light"

    def row_press(self):
        self.press()

    def played(self):
        return self.g.get("playtime") or 0

    def last(self):
        return self.g.get("last_played") or 0

    def open(self):
        self.main.owned_open(self.g)

    def menu(self):
        return self.main.stores_menu(self.g)

    def art(self):
        return self.g


# ---------------- الأغلفة: تُقرأ وتُصغّر في الخلفية ----------------
class LifoPool:
    """خيوط قليلة تنفذ الأحدث أولاً: ما ظهر الآن قبل ما مرّ سريعاً مع التمرير. وما زاد عن cap يُترك (drop)."""
    def __init__(self, n, cap=0, drop=None):
        self.n, self.cap, self.drop = n, cap, drop
        self.jobs, self.cv, self.alive = collections.deque(), threading.Condition(), 0

    def put(self, key, fn):
        gone = None
        with self.cv:
            self.jobs.append((key, fn))
            if self.cap and len(self.jobs) > self.cap:
                gone = self.jobs.popleft()
            if self.alive < self.n:
                self.alive += 1
                threading.Thread(target=self._run, daemon=True).start()
        if gone and self.drop:
            self.drop(gone[0])

    def _run(self):
        while True:
            with self.cv:
                if not self.jobs:
                    self.alive -= 1
                    return
                fn = self.jobs.pop()[1]
            try:
                fn()
            except Exception as ex:  # noqa — غلاف تعذّر لا يوقف البقية
                _diag("cover job: %r" % ex)


class CoverStore:
    """أغلفة المكتبة بمقاسها على الشاشة. الشكل يطلب، فيأخذ ما هو جاهز، والباقي يصل من الخلفية ويُرسم وحده.
    الذاكرة محدودة (BUDGET) مهما كبرت المكتبة: الأقدم استعمالاً يخرج ويُقرأ ثانية حين يظهر."""
    BUDGET = 96 * 1024 * 1024

    def __init__(self, main):
        self.main = main
        self.pms, self.size = collections.OrderedDict(), 0  # المقاس ← (الصورة، بصمة الملف)
        self.pending, self.net_done = set(), set()
        self.disk = LifoPool(3, 600, self.pending.discard)  # أكثر مما تعرضه شاشة كبيرة من أصغر الأغلفة
        self.net = LifoPool(6)

    def get(self, card, w, h, dpr, wide=False):
        """(الصورة أو None، هل هي صورة اللعبة لا بديلها). مقاس جديد لم يجهز: يُعرض السابق مكبّراً حتى يجهز."""
        slot = (card.key, w, h, dpr, wide)
        hit = self.pms.get(slot)
        if slot not in self.pending and (hit is None or slot not in card.asked):
            card.asked.add(slot)
            self.pending.add(slot)
            have = hit and hit[1]  # الآن لا داخل lambda: hit تتبدل بعد أسطر، فيظن الخيط أن المقاس الجديد جاهز ويعاد طلبه بلا نهاية
            self.disk.put(slot, lambda: self._read(card, slot, have))
        if hit is None:
            hit = next((v for s, v in reversed(self.pms.items()) if s[0] == card.key and s[4] == wide), None)
            return (hit[0], hit[1][0] is not None) if hit else (None, False)
        self.pms.move_to_end(slot)
        return hit[0], hit[1][0] is not None

    def path(self, key, wide=False):
        """ملف الصورة المعروضة للعبة (آخر ما رُسم)، أو None."""
        return next((sig[0] for slot, (_pm, sig) in reversed(self.pms.items()) if slot[0] == key and slot[4] == wide), None)

    def _read(self, card, slot, have):
        _key, w, h, dpr, wide = slot
        size, how = (round(w * dpr), round(h * dpr)), (round(art_radius(w) * dpr), wide, dpr)
        im, net = None, False
        try:
            path = card.find_art(wide)
            sig = (path, os.stat(path).st_mtime_ns if path else 0, "" if path else card.name)
            net = card.wants_art(wide)
            if sig != have:
                im = cover_image(path, *size, card.name, *how)
        except Exception as ex:  # noqa — ملف حُذف أو تالف: اسمها على لون هادئ، ويُعاد مع تحديث المكتبة
            _diag("cover: %r" % ex)
            sig = (None, 0, card.name)
            im = cover_image(None, *size, card.name, *how)
        self.main.bridge.ui.emit(lambda: self._ready(card, slot, im, sig, net))

    def _ready(self, card, slot, im, sig, net):
        self.pending.discard(slot)
        if im is not None:
            pm = QtGui.QPixmap.fromImage(im)
            pm.setDevicePixelRatio(slot[3])
            self._drop(slot)
            self.pms[slot] = (pm, sig)
            self.size += im.sizeInBytes()
            while self.size > self.BUDGET and len(self.pms) > 1:
                self._drop(next(iter(self.pms)))
        rid = card.art_id(slot[4])
        if net and rid not in self.net_done:
            self.net_done.add(rid)
            card.wait = time.time() + 6
            self.net.put(card.key, lambda: card.fetch_art(slot[4]) and self.main.bridge.ui.emit(lambda: self.renew(card.key)))
        if im is not None or slot not in self.pms or net:
            self.main.lib_touch(card.key)

    def _drop(self, slot):
        old = self.pms.pop(slot, None)
        if old:
            self.size -= int(old[0].width() * old[0].height() * 4)

    def renew(self, key):
        """تغيّرت صورة لعبة: تُقرأ من جديد، والقديمة تبقى معروضة حتى تجهز."""
        for card in self.main.lib_cards_of(key):
            card.asked.clear()
            card.wait = 0.0
        self.main.lib_touch(key)
