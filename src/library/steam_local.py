# @arabizer-part indent=0
# ---------------- بيانات ستيم المحفوظة على الجهاز: حجم اللعبة وإنجازاتها ----------------
# ستيم لويندوز المخفي يحفظ بيانات ألعاب الحساب في appcache، فتُقرأ بلا إنترنت ولا مفتاح:
#   appinfo/appinfo_XX.vdf      256 ملفاً: رأس 44 بايت، فهرس (80 بايت لكل لعبة)، جدول أسماء، ثم بياناتها (KeyValues)
#   stats/UserGameStatsSchema_<لعبة>.bin   أسماء الإنجازات وأيقوناتها، وUserGameStats_<حساب>_<لعبة>.bin ما فُتح منها

def _steam_bin_kv(b, i=0, names=None):
    """KeyValues الثنائية من الموضع i: (قاموس، الموضع التالي). names: جدول الأسماء إن كانت المفاتيح أرقاماً فيه."""
    import struct
    d = {}
    while i < len(b):
        t = b[i]
        i += 1
        if t in (8, 11):
            break
        if names is None:
            e = b.index(0, i)
            k, i = b[i:e].decode("utf-8", "replace"), e + 1
        else:
            k, i = names[struct.unpack_from("<I", b, i)[0]], i + 4
        if t == 0:
            d[k], i = _steam_bin_kv(b, i, names)
        elif t == 1:
            e = b.index(0, i)
            d[k], i = b[i:e].decode("utf-8", "replace"), e + 1
        elif t in (2, 3, 4, 6):
            d[k], i = struct.unpack_from("<f" if t == 3 else "<i", b, i)[0], i + 4
        elif t in (7, 10):
            d[k], i = struct.unpack_from("<Q", b, i)[0], i + 8
        else:
            raise ValueError("نوع غير معروف %d في بيانات Steam" % t)
    return d, i


def _steam_cache(*parts):
    return os.path.join(steamwin_dir(), "appcache", *parts)


def steam_appinfos(appids):
    """بيانات عدة ألعاب أو إضافات بقراءة واحدة للملفات: {الرقم نصاً: بياناتها كما يعرفها ستيم}. ما لم يحفظه ستيم لا يظهر."""
    import glob
    import struct
    want, out = {int(a) for a in appids}, {}
    for f in glob.glob(_steam_cache("appinfo", "*.vdf")) if want else []:
        try:
            with open(f, "rb") as h:
                head = h.read(44)
                _m, ver, _b, _nb, n, index, n_names, names_len, _data = struct.unpack("<9I", head[:36])
                if ver != 1 or index != n * 80:
                    continue
                idx, names = h.read(index), None
                for k in range(n):
                    app, off, size = struct.unpack_from("<III", idx, k * 80)
                    if app not in want:
                        continue
                    if names is None:
                        h.seek(44 + index)
                        names = [x.decode("utf-8", "replace") for x in h.read(names_len).split(b"\0")[:n_names]]
                    h.seek(44 + index + names_len + off + 20)  # 20: بصمة SHA-1 قبل البيانات
                    d = _steam_bin_kv(h.read(size - 20), 0, names)[0]
                    out[str(app)] = d.get("appinfo") or d
        except (OSError, struct.error, ValueError, IndexError) as ex:
            _diag("steam appinfo %s: %r" % (os.path.basename(f), ex))
        if len(out) == len(want):
            break
    return out


def steam_appinfo(appid):
    """بيانات اللعبة كما يعرفها ستيم (common وextended وdepots)، أو {} إن لم يحفظها بعد."""
    return steam_appinfos([appid]).get(str(int(appid))) or {}


def _steam_depots_size(info, branch, want):
    """(ما ينزل، ما يشغل) لملفات ويندوز الإنجليزية من الفرع، لكل مستودع يقبله want."""
    dep = info.get("depots") or {}
    down = disk = 0
    for k, x in dep.items():
        if not k.isdigit() or not isinstance(x, dict) or x.get("depotfromapp") or not want(x):
            continue
        c = x.get("config") or {}
        if c.get("oslist") and "windows" not in str(c["oslist"]):
            continue
        if c.get("language") not in (None, "", "english") or c.get("lowviolence"):
            continue
        if str(c.get("osarch") or "") == "32" and any(
                str((y.get("config") or {}).get("osarch") or "") == "64" for y in dep.values() if isinstance(y, dict)):
            continue
        man = (x.get("manifests") or {}).get(branch)
        if isinstance(man, dict):
            down += int(man.get("download") or 0)
            disk += int(man.get("size") or 0)
    return down, disk


def steam_download_size(appid, info=None, branch="public"):
    """(ما ينزل، ما تشغله على القرص) لنسخة ويندوز بالبايت، بلا الإضافات المدفوعة واللغات الأخرى. (0، 0) إن لم يُعرف."""
    return _steam_depots_size(steam_appinfo(appid) if info is None else info, branch, lambda x: not x.get("dlcappid"))


def steam_ach_icon(appid, name):
    """ملف أيقونة الإنجاز في ذاكرة ستيم. اسمه بصمة SHA-1 لاسم الأيقونة كما في بيانات اللعبة (مع ‎.jpg‎)، لا الاسم نفسه."""
    import hashlib
    return _steam_cache("achievementscache", str(appid), hashlib.sha1(name.encode()).hexdigest()) if name else ""


def steam_achievements(appid):
    """إنجازات اللعبة من ذاكرة ستيم: [{name, desc, hidden, done, t, icon}]، المفتوح أولاً (الأحدث قبله).
    [] إن لم يشغّلها اللاعب عبر ستيم لويندوز بعد، أو كانت بلا إنجازات."""
    sid = steamwin_logged_in()
    if not sid:
        return []
    acc = int(sid) - 76561197960265728

    def load(name):
        try:
            with open(_steam_cache("stats", name), "rb") as f:
                return _steam_bin_kv(f.read())[0]
        except (OSError, ValueError, IndexError):
            return {}
    stats = (load("UserGameStatsSchema_%s.bin" % appid).get(str(appid)) or {}).get("stats") or {}
    mine = load("UserGameStats_%s_%s.bin" % (acc, appid)).get("cache") or {}
    out = []
    for sk, st in stats.items():
        got = mine.get(sk) if isinstance(mine.get(sk), dict) else {}
        for bit, a in ((st.get("bits") or {}) if isinstance(st, dict) else {}).items():
            disp = a.get("display") or {}

            def text(k):
                v = disp.get(k)
                return (v.get("arabic") or v.get("english") or "") if isinstance(v, dict) else str(v or "")
            done = bool((int(got.get("data") or 0) >> int(bit)) & 1)
            ic = str(disp.get("icon" if done else "icon_gray") or "")
            out.append({"name": text("name"), "desc": text("desc"), "hidden": str(disp.get("hidden") or "0") == "1",
                        "done": done, "t": int((got.get("AchievementTimes") or {}).get(bit) or 0) if done else 0,
                        "icon": steam_ach_icon(appid, ic)})
    return sorted(out, key=lambda a: (not a["done"], -a["t"]))


def _ach_ar_file(appid):
    return os.path.join(CACHE_DIR, "desc_ar", "ach_%s.json" % appid)


def ach_ar_load(appid):
    """ترجمات الإنجازات المحفوظة: {النص الأصلي: العربي}."""
    try:
        with open(_ach_ar_file(appid), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ach_ar_save(appid, d):
    os.makedirs(os.path.dirname(_ach_ar_file(appid)), exist_ok=True)
    with open(_ach_ar_file(appid), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    return d
