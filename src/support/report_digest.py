# @arabizer-part indent=0
# =====================================================================
# الملخص الصغير: ما يكفي غالباً لمعرفة سبب المشكلة، في 60 كيلوبايت بدل ميغابايتات
# =====================================================================
# يُبنى من التقرير بعد تنظيفه، من قائمة بما يُسمح به: ما لم يُذكر هنا لا يدخله. بلا صور ولا ملفات لعبة ولا نصوصها ولا
# مسارات. الشكل: {"v", "app", "kind", "system", "game", "detect", "launch", "settings", "files", "logs"}.
DIGEST_MAX = 60000
_DIGEST_GAME = ("name", "engine", "label", "appid", "source", "version", "total", "done", "tr_provider", "native", "runner",
                "screen_tr", "original", "ue4ss_crash", "ue4ss_off", "playtime", "last_played", "updated", "date")
_DIGEST_CFG = ("provider", "engine", "mode", "source_lang", "wrap", "strip", "win_runner", "live_fast", "fast_first",
               "screen_interval", "game_layout", "big_mode", "auto_update", "auto_refine", "screen_global")
_DIGEST_BAD = re.compile(r"(?i)\b(?:error|exception|traceback|fatal|failed|failure|crash|panic|abort|assert|segmentation|denied|"
                         r"cannot|could not|unable|unhandled|not found|missing|err:)|(?:Error|Exception)\b|خطأ|تعذر|فشل|توقف|انهيار")
_DIGEST_NOISE = re.compile(r"\] Opening '|^\s+(?:Metadata:|Program \d|Duration:|Stream #|(?:variant_bitrate|handler_name|comment|"
                           r"major_brand|minor_version|compatible_brands|encoder|vendor_id|creation_time)\s*:)|^Input #\d|\[mvk-|GStreamer-|^objc\[|loaddll:build_module (?!.*(?i:winhttp|dwmapi|version|coreclr|"
                           r"doorstop))|INFO:CONSOLE.*(?:CanvasTextAlign|_arabizer_qnav)|Ignoring flags|unsupported swap effect")


def _digest_private(text):
    """سجل ترجمة الشاشة: الوقت والسبب وحدهما، لا ما قُرئ من شاشة اللاعب."""
    return re.sub(r"((?:ترجمة [\d.]+ث|كما هو|لم تُترجم \(.*\)):).*", r"\1 …", text)


def digest_log(text, size):
    """أهم ما في سجل: سطره الأول، والأسطر التي فيها خطأ مع ما حولها، وآخره. المتكرر يُكتب مرة ومعه عدده."""
    rows, seen = [], {}
    for ln in text.splitlines():
        ln = ln.rstrip()[:300]
        if not ln.strip() or _DIGEST_NOISE.search(ln):
            continue
        ln = _digest_private(ln)
        key = re.sub(r"0x[0-9a-fA-F]+|\d+", "#", ln)
        if key in seen:
            seen[key][1] += 1
        else:
            seen[key] = row = [ln, 1]
            rows.append(row)
    bad = [i for i, r in enumerate(rows) if _DIGEST_BAD.search(r[0])]
    near = {j for i in bad[:4] + bad[-8:] for j in range(i - 3, i + 4)}  # أول الأخطاء سببها غالباً، وآخرها ما رآه اللاعب
    order = [0, 1] + sorted(near) + bad[4:-8][::-1] + list(range(len(rows) - 1, -1, -1))
    take, left = set(), size
    for i in order:
        if 0 <= i < len(rows) and i not in take:
            left -= len(rows[i][0].encode("utf-8", "replace")) + 8
            if left < 0:
                break
            take.add(i)
    out, prev = [], -1
    for i in sorted(take):
        out += ["…"] if i != prev + 1 else []
        out.append(rows[i][0] + (" ×%d" % rows[i][1] if rows[i][1] > 1 else ""))
        prev = i
    return "\n".join(out)


def _digest_files(tree, size):
    """شكل مجلد اللعبة: الامتدادات وعددها، وما يدل على المحرك أو التعريب، ثم أكبر الملفات. أسماء وأحجام فقط."""
    rows = []
    for ln in tree.splitlines():
        rel, _, n = ln.rpartition("\t")
        if rel and n.lstrip("-").isdigit():
            rows.append((rel.replace("\\", "/"), int(n)))
    exts = collections.Counter(os.path.splitext(r)[1].lower()[:12] or "-" for r, _n in rows)
    key = re.compile(r"(?i)arabizer|ue4ss|bepinex/[^/]*$|dwmapi|winhttp|_p\.(?:pak|ucas|utoc)$|^[^/]*$|\.(?:exe|pck|asar|wolf|win|rpa|ks|xp3)$")
    first = [r for r in rows if key.search(r[0])]
    rest = sorted((r for r in rows if not key.search(r[0])), key=lambda r: -r[1])
    out = []
    for rel, n in first + rest:
        ln = "%s\t%d" % (rel, n)
        size -= len(ln.encode("utf-8", "replace")) + 4
        if size < 0:
            break
        out.append(ln)
    return {"count": len(rows), "exts": dict(exts.most_common(20)), "list": out}


def _digest_mine(text, game):
    """من سجل تشترك فيه الألعاب: مقاطع هذه اللعبة وحدها (المقطع سطر بلا إزاحة وما تحته)."""
    parts = re.split(r"(?m)^(?=\S)", text)
    return "".join(p for p in parts if any(g and g.lower() in p.split("\n", 1)[0].lower() for g in game))


def _digest_mine_only(name, text, game):
    """السجل كما هو، ومن السجلات التي تشترك فيها الألعاب ما يخص هذه اللعبة وحده (سجل Steam كان يملأ الملخص بجلسات قديمة)."""
    return _digest_mine(text, game) if name in ("logs/restore.log", "logs/unreal_fonts.log", "logs/steamwin.log") else text


def _digest_logs(names, game, kind, engine):
    """سجلات هذه المشكلة بترتيب أهميتها: اللعبة نفسها أولاً ثم البرنامج. سجلات الألعاب الأخرى لا تدخل."""
    norm = lambda s: re.sub(r"[\W_]+", "", s.lower())  # noqa: E731
    mine = [norm(g)[:24] for g in game if len(norm(g)) >= 3]
    app = kind in ("app", "") and not mine
    out = []
    for n in names:
        b = n.rsplit("/", 1)[-1].lower()
        if n in ("game/traceback.txt", "game/errors.txt", "logs/last_crash.log"):
            p = 0
        elif n.startswith("logs/") and any(g in norm(b) for g in mine):
            p = 1
        elif n.startswith("game/") and (b.endswith(".log") or b in ("log.txt", "arabizer_debug.txt", "error.txt", "headers.txt") or
                                        b.endswith((".status.txt", "assets_summary.txt", "_error.txt"))) and "/samples/" not in n:
            p = 2
        elif b == "session.log" or b.startswith("rollback-"):
            p = 3
        elif b in ("screen.log", "screen.log.old") and kind == "screen" or \
                b in ("ui_freeze.log", "accounts.log", "steam_exit.log") and (app or kind == "app") or \
                b == "unreal_fonts.log" and engine == "unreal" or b.startswith("rgss_") and engine == "rgss":
            p = 4
        elif b == "restore.log" or b == "steamwin.log" and not app:
            p = 5
        else:
            continue
        out.append((p, n))
    return [n for _p, n in sorted(out)]


def report_digest(read, names, kind=""):
    """الملخص من ملفات التقرير النظيف. read: دالة تقرأ ملفاً باسمه (ZipFile.read). لا يتجاوز DIGEST_MAX بايت."""
    def text(n):
        return read(n).decode("utf-8", "replace") if n in names else ""

    def js(n):
        try:
            v = json.loads(text(n))
            return v if isinstance(v, dict) else {}
        except ValueError:
            return {}
    e, cfg_, det, how = js("game/library_entry.json"), js("settings.json"), js("game/detect.txt"), js("game/launch.txt")
    folder = os.path.basename(str(e.get("path") or "").replace("\\", "/").rstrip("/"))
    out = {"v": 1, "app": VERSION, "made": int(time.time()), "kind": kind or "",
           "system": [ln[:300] for ln in text("system.txt").splitlines()[:14]],
           "game": {k: e[k] for k in _DIGEST_GAME if e.get(k) not in (None, "")},
           "detect": {k: str(det[k])[:300] for k in ("engine", "label", "note", "n_files") if det.get(k)},
           "launch": {k: str(how[k])[:120] for k in ("kind", "runner") if how.get(k)},
           "settings": {k: cfg_[k] for k in _DIGEST_CFG if cfg_.get(k) not in (None, "")}, "files": {}, "logs": {}}
    if folder:
        out["game"]["folder"] = folder
    if "game/tree.txt" in names:
        out["files"] = _digest_files(text("game/tree.txt"), 9000)
    for n, size in (("game/file_heads.txt", 5000), ("game/pak/summary.txt", 2000), ("withheld.txt", 1000)):
        if n in names:
            out["logs"][n] = text(n)[:size]
    logs = _digest_logs(names, (e.get("name") or "", folder), kind, str(e.get("engine") or ""))
    size = lambda: len(json.dumps(out, ensure_ascii=False).encode("utf-8", "replace"))  # noqa: E731
    for i, n in enumerate(logs):
        left = DIGEST_MAX - 1500 - size()
        if left < 600:
            break
        body = _digest_mine_only(n, text(n), (e.get("name"), folder, str(e.get("appid") or "")))
        # الأهم أولاً بنصيب أكبر، ويبقى شيء لما بعده. الربع احتياط لما يزيده JSON (\\ و\")
        out["logs"][n] = digest_log(body, min(14000, max(500, left * 3 // 4 // min(3, len(logs) - i))))
    out["logs"] = {n: t for n, t in out["logs"].items() if t}
    while size() > DIGEST_MAX and out["logs"]:
        out["logs"].popitem()
    return out
