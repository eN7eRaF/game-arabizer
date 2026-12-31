# @arabizer-part indent=0
# ================= الحفظ السحابي لألعاب Epic Games، بأداة Legendary =================
# Epic يحفظ كل مرة نسخة كاملة من مجلد الحفظ باسم وقتها، ولا يبدّل ما قبلها. والأداة تقارن الوقت وحده، وتمسح المجلد قبل أن
# تنزّل، ولا تنظر هل وصل ما رفعته. فلا تُعطى مجلد اللعبة أبداً: تنزّل إلى مجلد عندنا وترفع منه، والمقارنة والنسخ الاحتياطية
# والسؤال في src/library/cloud_sync.py كما لألعاب GOG. وبعد الرفع تُنزَّل النسخة وتُقارن.
# لكل لعبة مجلد أداة وحده: فلا ينتظر الحفظ تنزيلاً يعمل، ولا يكتب في سجل ما ثُبّت.
EPIC_SAVES = "https://datastorage-public-service-liveegs.live.use1a.on.epicgames.com/api/v1/access/egstore/savesync/%s/%s/manifests/"
EPIC_SAVE_NAME = "%Y.%m.%d-%H.%M.%S"


def epic_cloud_attrs(app):
    """وصف حفظ اللعبة كما نزل مع تثبيتها: {CloudSaveFolder، CloudSaveFolder_MAC، CloudIncludeList، CloudExcludeList}."""
    try:
        with open(_epic_cfg("metadata", app + ".json"), encoding="utf-8") as f:
            a = json.load(f)["metadata"].get("customAttributes") or {}
        return {k: str(v.get("value") or "") for k, v in a.items() if k.startswith("Cloud") and isinstance(v, dict)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def epic_cloud_has(app):
    a = epic_cloud_attrs(app)
    return bool(a.get("CloudSaveFolder") or a.get("CloudSaveFolder_MAC"))


def _epic_save_rules(attrs):
    """(ما يدخل في الحفظ، ما لا يدخل) كما وصفته اللعبة."""
    return tuple([x.strip().replace("\\", "/").casefold() for x in attrs.get(k, "").split(",") if x.strip()]
                 for k in ("CloudIncludeList", "CloudExcludeList"))


def _epic_save_file(rel, rules):
    """هل هذا الملف من الحفظ؟ القاعدة: مجلد (ينتهي بـ /)، أو نهاية الاسم، أو نمط فيه نجوم."""
    from fnmatch import fnmatchcase
    rel = rel.casefold()

    def hit(ps):
        return any(p.endswith("/") and rel.startswith(p) or rel.endswith(p) or fnmatchcase(rel, p) for p in ps)
    yes, no = rules
    return (not yes or hit(yes)) and not hit(no)


def epic_cloud_dirs(app, os_, where):
    """{"save": مجلد الحفظ على الجهاز}، أو None إن لم نعرف مكانه بيقين. os_ وwhere من cloud_where."""
    a = epic_cloud_attrs(app)
    parts = [x for x in a.get("CloudSaveFolder_MAC" if os_ == "osx" else "CloudSaveFolder", "").replace("\\", "/").split("/")
             if x not in ("", ".")]
    if not parts:
        return None
    if os_ == "osx":
        home = where.get("HOME")
        known = {"{appdata}": where.get("APPLICATION_SUPPORT"), "{userlibrary}": home and os.path.join(home, "Library")}
    else:
        home = os.path.expanduser("~") if os.name == "nt" else os.path.dirname(where.get("SAVED_GAMES") or "")
        known = {"{appdata}": where.get("APPLICATION_DATA_LOCAL"), "{usersavedgames}": where.get("SAVED_GAMES"), "{userprofile}": home}
    known.update({"{installdir}": where["INSTALL"], "{userdir}": where.get("DOCUMENTS")})
    base = known.get(parts[0].lower())
    acc = (store_account("epic") or {}).get("id") or ""
    rest = [acc if x.lower() == "{epicid}" else x for x in parts[1:]]
    if not base or not all(rest) or any(re.search(r'[{}*?<>|"%:]', x) for x in rest):
        _diag("epic cloud: unknown save place %r" % "/".join(parts))
        return None
    full = os.path.normpath(os.path.join(base, *rest))  # فيه ‎..‎ كثيراً: ‎{AppData}/../LocalLow
    inst = parts[0].lower() == "{installdir}"
    if inst and full == os.path.normpath(base):  # حفظ في مجلد اللعبة نفسه: لا يصح إلا إن سمّت اللعبة ملفاته
        yes = _epic_save_rules(a)[0]
        return {"save": full} if yes and all(x.strip("*./") for x in yes) else None
    top = next((os.path.normpath(x) for x in ([base] if inst else [base, home]) if x and full.startswith(os.path.normpath(x) + os.sep)),
               None)
    if not top or any(x and (os.path.normpath(x) + os.sep).startswith(full + os.sep) for x in list(known.values()) + list(where.values())):
        _diag("epic cloud: refused save place %r" % "/".join(parts))  # مجلد عام كالمستندات ليس مجلد حفظ
        return None
    p = _ci_join(top, os.path.relpath(full, top).split(os.sep))
    return None if os.path.lexists(p) and not os.path.isdir(p) else {"save": p}


class _EpicCloud:
    """آخر نسخة من حفظ لعبة واحدة في Epic، ونسختها عندنا في copy-الاسم."""

    def __init__(self, gid, app, user, say, stop):
        self.gid, self.app, self.user, self.say, self.stop = gid, app, user, say, stop
        self.home = os.path.join(EPIC_HOME, "saves", app)
        self.stage = os.path.join(self.home, "stage")
        rules = _epic_save_rules(epic_cloud_attrs(app))
        self.mine = lambda rel: _epic_save_file(rel, rules)
        self.blank, self.redo, self.at, self.new = False, False, "", {}
        self.sent = False

    def latest(self):
        """اسم آخر نسخة في السحابة، أو ""."""
        try:
            d = _sreq(EPIC_SAVES % (urllib.parse.quote(self.user, safe=""), urllib.parse.quote(self.app, safe="")),
                      headers={"Authorization": "bearer " + _store_token("epic")}, ua=EPIC_UA)["files"]
            ns = sorted((str(v["lastModified"]), k.rsplit("/", 1)[-1][:-9]) for k, v in d.items() if k.endswith(".manifest"))
        except StoreError as ex:
            if not ex.http:  # انتهت الجلسة، أو لا اتصال: رسالته للاعب
                raise
            _diag("epic saves: %s" % ex)
            raise StoreError("تعذر الوصول إلى سحابة Epic الآن.", http=ex.http)
        except (KeyError, TypeError, AttributeError, ValueError) as ex:
            _diag("epic saves: %r" % ex)
            raise StoreError("لم أفهم قائمة الحفظ من Epic.")
        if ns:
            self._time(ns[-1][1])
        return ns[-1][1] if ns else ""

    @staticmethod
    def _time(name):
        import calendar
        try:
            return calendar.timegm(time.strptime(name, EPIC_SAVE_NAME))
        except ValueError:
            raise StoreError("لم أفهم قائمة الحفظ من Epic.")

    def _run(self, *how):
        """يشغّل الأداة على مجلدنا (stage). يعيد سجلها."""
        cfg = os.path.join(self.home, "config")
        rec = epic_ours().get(self.app)
        if not rec:
            raise StoreError("اللعبة ليست مثبتة من هذا البرنامج.")
        os.makedirs(os.path.join(cfg, "metadata"), exist_ok=True)
        with open(_epic_cfg("metadata", self.app + ".json"), encoding="utf-8") as f:
            _write_text(os.path.join(cfg, "metadata", self.app + ".json"), f.read())
        _write_text(os.path.join(cfg, "installed.json"), json.dumps({self.app: dict(rec, save_path=self.stage)}))
        try:
            rc, _out, log = epic_run(["sync-saves", self.app, "--yes"] + list(how), None, self.stop, False, 300, cfg=cfg)
        except DlStopped:
            raise StoreError("أُوقفت المزامنة.")
        if rc:
            _diag("legendary saves: " + "\n".join(log[-15:]))
        return rc, "\n".join(log)

    def _copy(self):
        """نسختنا المكتملة من السحابة: (مجلدها، اسمها)، أو (None, "")."""
        ds = sorted(glob.glob(os.path.join(glob.escape(self.home), "copy-*")), key=os.path.getmtime)
        return (ds[-1], os.path.basename(ds[-1])[5:]) if ds else (None, "")

    def _fetch(self, name):
        """ينزّل آخر نسخة، ولا يعتمدها إلا كاملة."""
        import shutil
        shutil.rmtree(self.stage, ignore_errors=True)
        os.makedirs(self.stage)
        self.say("يتأكد أن حفظك وصل إلى Epic" if self.sent else "ينزّل حفظك من Epic Games")
        rc, log = self._run("--force-download", "--skip-upload")
        if rc or name + ".manifest" not in log or "Successfully completed savegame download" not in log or \
                re.search(r"(?m)\b(ERROR|CRITICAL|FATAL):|not in file list", log):
            _diag("epic save %s: %s" % (name, log[-900:]))
            ex = StoreError("وصل حفظ ناقص من Epic. لم يتغير شيء على جهازك.")
            ex.bad_file = "Downloading" in log
            raise ex
        old = self._copy()[0]
        new = os.path.join(self.home, "copy-" + name)
        os.replace(self.stage, new)
        os.utime(new)
        if old and old != new:
            shutil.rmtree(old, ignore_errors=True)

    def files(self, dirs):
        """{"save/المسار": (بصمة محتواه، وقت النسخة)}."""
        name = self.latest()
        self.redo = False
        mine = name and cloud_state(self.gid).get("sending") == name  # رفعناها نحن وانقطعنا قبل أن نتأكد منها
        d, have = self._copy()
        if name and have != name:
            try:
                self._fetch(name)
                d = self._copy()[0]
            except StoreError as ex:
                if not mine or not getattr(ex, "bad_file", False):
                    raise
                self.redo = True
        if self.sent and (self.redo or name == self.at):
            raise StoreError("لم يصل حفظك إلى Epic كاملاً. يُعاد في المرة القادمة.")
        if mine and not self.redo:
            _cloud_state_set(self.gid, sending=None)
        self.at, self.dir, self.when = name, d if name else None, self._time(name) if name else 0
        self.all = {}
        for _loc, (p, _size, _mt) in _cloud_local({"save": self.dir}).items() if self.dir else ():
            rel = os.path.relpath(p, self.dir).replace(os.sep, "/")
            if gog_rel(rel) != rel:
                raise StoreError("في سحابة هذه اللعبة ملف باسم لا يصلح على هذا الجهاز.")
            self.all["save/" + rel] = p
        self.new = {n: _cloud_read(p)[0] for n, p in self.all.items()}
        return {n: (_cloud_md5(b), self.when) for n, b in self.new.items() if self.mine(n[5:])}

    def get(self, name, want):
        return _cloud_read(self.all[name])[0], self.when

    def put(self, name, data, mtime):
        self.new[name] = data
        self.newest = max(getattr(self, "newest", 0), mtime)
        return _cloud_md5(data)

    def delete(self, name):
        self.new.pop(name, None)

    def flush(self):
        """يرفع المجموعة كلها نسخة جديدة، بوقت آخر حفظ، وبعد كل ما في السحابة: فتبقى هي الأخيرة لكل جهاز وبرنامج."""
        import shutil
        if not any(self.new.values()):
            raise StoreError("ملفات الحفظ فارغة، فلم تُرفع.")
        t = int(min(getattr(self, "newest", 0) or time.time(), time.time()))
        if t <= self.when:
            t = max(int(time.time()), self.when + 1)
        shutil.rmtree(self.stage, ignore_errors=True)
        for n, b in self.new.items():
            _cloud_write(os.path.join(self.stage, *n[5:].split("/")), b, t)
        if self.latest() != self.at:
            raise StoreError("تغيّر الحفظ في السحابة أثناء الرفع. أعد المزامنة.")
        _cloud_state_set(self.gid, sending=time.strftime(EPIC_SAVE_NAME, time.gmtime(t)))
        self.sent = True
        rc, log = self._run("--force-upload", "--skip-download", "--disable-filters")
        if rc or "Finished uploading savegame" not in log:
            _diag("epic save up: " + log[-900:])
            raise StoreError("لم يصل حفظك إلى Epic كاملاً. يُعاد في المرة القادمة.")
