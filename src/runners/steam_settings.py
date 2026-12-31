# @arabizer-part indent=0
# ================= خيارات ستيم لويندوز من برنامجنا: السحابة، منطقة التنزيل، الألعاب المخفية، إصلاح بياناته =================
# نافذة ستيم مخفية عن اللاعب، فخياراتها هنا. كل خيار يُكتب في ملف ستيم نفسه حيث تكتبه نافذته، وهو مغلق (المفتوح يكتب ملفاته
# من ذاكرته عند إغلاقه فيضيع التعديل). ما اختاره اللاعب ولعبة تعمل عبر ستيم ينتظر في steam_pending حتى بدئه القادم.
_VDF_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])')
_STEAM_KEYS = {  # الخيار ← (الملف، مكانه فيه). cloud_enabled في ستيم من نوع UserRoaming: يتبع الحساب إلى كل أجهزته
    "region": (lambda: os.path.join(steamwin_dir(), "config", "config.vdf"),
               ("InstallConfigStore", "Software", "Valve", "Steam", "CellIDServerOverride")),
    "cloud": (lambda: _steam_user_dir("7", "remote", "sharedconfig.vdf"),
              ("UserRoamingConfigStore", "Software", "Valve", "Steam", "CloudEnabled")),
}


def _vdf_find(text, path):
    """(مكان القيمة أو None، عمق أقرب كتلة موجودة من المسار، نهاية قوسها الفاتح). ستيم لا يفرّق بين الحروف الكبيرة والصغيرة."""
    path = [x.lower() for x in path]
    stack, key, best = [], None, (0, None)
    for m in _VDF_TOKEN.finditer(text):
        if m.group(2) == "{":
            stack.append((key or "").lower())
            key = None
            if stack == path[:len(stack)] and len(stack) > best[0]:
                best = (len(stack), m.end())
        elif m.group(2):
            if stack:
                stack.pop()
            key = None
        elif key is None:
            key = m.group(1)
        else:
            if stack + [key.lower()] == path:
                return m.span(1), len(stack), None
            key = None
    return None, best[0], best[1]


def vdf_get(text, path):
    span = _vdf_find(text, path)[0]
    return text[span[0]:span[1]] if span else None


def vdf_put(text, path, value):
    """يغيّر قيمة واحدة في ملف ستيم النصي ويترك بقيته كما هي حرفاً بحرف (إعادة كتابة الملف كله قد تفسد نصوصاً فيه).
    ValueError إن لم يكن الملف بالشكل المعروف."""
    span, depth, at = _vdf_find(text, path)
    if span:
        return text[:span[0]] + value + text[span[1]:]
    if not depth:
        raise ValueError("ملف Steam غير مفهوم")
    rest, out = path[depth:], []
    for i, k in enumerate(rest[:-1]):
        t = "\t" * (depth + i)
        out += ['%s"%s"' % (t, k), t + "{"]
    out.append('%s"%s"\t\t"%s"' % ("\t" * (len(path) - 1), rest[-1], value))
    out += ["\t" * (depth + i) + "}" for i in range(len(rest) - 2, -1, -1)]
    return text[:at] + "\n" + "\n".join(out) + text[at:]


def _steam_setting(key):
    """القيمة التي اختارها اللاعب وتنتظر، وإلا ما في ملف ستيم، أو None."""
    want = (load_cfg().get("steam_pending") or {}).get(key)
    if want is not None:
        return want
    path, where = _STEAM_KEYS[key]
    try:
        with open(path(), encoding="utf-8", errors="replace") as f:
            return vdf_get(f.read(), where)
    except OSError:
        return None


def steam_region():
    """رقم منطقة التنزيل، أو "" (يختارها ستيم)."""
    return _steam_setting("region") or ""


def steam_cloud_on():
    return _steam_setting("cloud") != "0"  # بلا قيمة: مفعّلة


def steam_settings_settle():
    """قبل بدء ستيم وهو مغلق: يكتب الخيارات المنتظرة."""
    c = load_cfg()
    todo = c.get("steam_pending") or {}
    if not todo or steamwin_running():
        return
    for key, value in list(todo.items()):
        try:
            path, where = _STEAM_KEYS[key]
            p = path()
            with open(p, encoding="utf-8", newline="") as f:
                text = f.read()
            new = vdf_put(text, where, value)
            if new != text:
                with open(p + ".part", "w", encoding="utf-8", newline="") as f:
                    f.write(new)
                os.replace(p + ".part", p)
        except (OSError, ValueError, KeyError) as ex:
            _diag("steam setting %s: %r" % (key, ex))
            continue  # يبقى منتظراً: ستيم لم يكتب ملفه بعد (قبل أول دخول)
        todo.pop(key)
    c["steam_pending"] = todo
    save_cfg(c)


@contextlib.contextmanager
def _steam_closed():
    """ستيم مغلق داخلها، ويعود كما كان بعدها. RuntimeError إن كانت لعبة تعمل عبره."""
    was = steamwin_running()
    if was:
        if steamwin_game_open():
            raise RuntimeError("لعبة تعمل الآن عبر Steam. أغلقها ثم أعد المحاولة.")
        steamwin_stop_client()
        if steamwin_running():
            raise RuntimeError("Steam لم يُغلق. أعد المحاولة بعد قليل.")
    try:
        yield
    finally:
        if was:
            steamwin_start(["-silent"], os.path.join(CACHE_DIR, "logs", "steamwin.log"))


def steam_setting_set(key, value):
    """يطبّق خياراً. True إن طُبّق الآن، وFalse إن انتظر بدء ستيم القادم."""
    c = load_cfg()
    c["steam_pending"] = dict(c.get("steam_pending") or {}, **{key: value})
    save_cfg(c)
    try:
        with _steam_closed():
            steam_settings_settle()
    except RuntimeError:
        return False
    return key not in (load_cfg().get("steam_pending") or {})


# ---------- منطقة التنزيل: القائمة وأرقامها من بيانات ستيم نفسه (التطبيق 7)، وأسماؤها من ملف لغته ----------
_REGIONS_NEAR = {  # تُعرض أولاً، بأسمائها كاملة بالعربية
    "sa_riyadh": "السعودية - الرياض", "ua_dubai": "الإمارات", "kuwait": "الكويت", "eg_cairo": "مصر - القاهرة",
    "ma_rabat": "شمال غرب أفريقيا", "tr_istanbul": "تركيا - إسطنبول", "tr_ankara": "تركيا - أنقرة", "tr_izmir": "تركيا - إزمير",
    "gr_athens": "اليونان", "it_milan": "إيطاليا - ميلانو", "it_rome": "إيطاليا - روما", "fr_marseille": "فرنسا - مرسيليا",
    "fr_paris": "فرنسا - باريس", "de_frankfurt": "ألمانيا - فرانكفورت", "nl_amsterdam": "هولندا", "uk_london": "بريطانيا - لندن",
    "in_mumbai": "الهند - مومباي", "pk_karachi": "باكستان - كراتشي", "singapore": "سنغافورة"}
_REGIONS_AR = {
    "US": "أمريكا", "UK": "بريطانيا", "Germany": "ألمانيا", "Russia": "روسيا", "South Korea": "كوريا الجنوبية", "Taiwan": "تايوان",
    "France": "فرنسا", "Romania": "رومانيا", "Canada": "كندا", "New Zealand": "نيوزيلندا", "Brazil": "البرازيل",
    "South Africa": "جنوب أفريقيا", "Japan": "اليابان", "China": "الصين", "Thailand": "تايلاند", "India": "الهند", "Italy": "إيطاليا",
    "Poland": "بولندا", "Spain": "إسبانيا", "Denmark": "الدنمارك", "Czech Republic": "التشيك", "Indonesia": "إندونيسيا",
    "Philippines": "الفلبين", "Australia": "أستراليا", "Sweden": "السويد", "Norway": "النرويج", "Finland": "فنلندا", "Ireland": "أيرلندا",
    "Cambodia": "كمبوديا", "Vietnam": "فيتنام", "Malaysia": "ماليزيا", "Ukraine": "أوكرانيا", "Belgium": "بلجيكا",
    "Switzerland": "سويسرا", "Austria": "النمسا", "Hungary": "المجر", "Mexico": "المكسيك", "Argentina": "الأرجنتين", "Chile": "تشيلي",
    "Peru": "بيرو", "Colombia": "كولومبيا", "Turkey": "تركيا", "Luxembourg": "لوكسمبورغ", "Africa": "أفريقيا",
    "Central America": "أمريكا الوسطى", "Caribbean": "الكاريبي", "Kazakhstan": "كازاخستان", "Mongolia": "منغوليا",
    "Venezuela": "فنزويلا", "Ecuador": "الإكوادور", "Bolivia": "بوليفيا", "Belarus": "بيلاروسيا", "Caucasus": "القوقاز",
    "Central Asia": "آسيا الوسطى", "Pacific Islands": "جزر المحيط الهادئ", "Portugal": "البرتغال", "Bulgaria": "بلغاريا",
    "Croatia": "كرواتيا", "Lithuania": "ليتوانيا", "Latvia": "لاتفيا", "Canary Islands": "جزر الكناري", "Mauritius": "موريشيوس",
    "Reunion": "ريونيون", "Israel": "إسرائيل", "Guam": "غوام", "Iceland, Greenland, Faroe Islands": "آيسلندا وغرينلاند وجزر فارو"}


def steam_regions():
    """[(الرقم، الاسم)]: القريبة أولاً ثم البقية بالأبجدية. بعد «إصلاح ستيم» لا قائمة عنده حتى ينزّلها: آخر قائمة رأيناها."""
    seen = os.path.join(CACHE_DIR, "steam_regions.json")
    cells = (steam_appinfo(7).get("config") or {}).get("client_cell_list") or {}
    try:
        with open(os.path.join(steamwin_dir(), "public", "steamui_english.txt"), encoding="utf-8", errors="replace") as f:
            names = dict(re.findall(r'"DownloadRegion_([^"]+)"\s*"([^"]+)"', f.read()))
    except OSError:
        names = {}
    near, rest = list(_REGIONS_NEAR), []
    for num, x in cells.items():
        code = (x or {}).get("loc_name") if isinstance(x, dict) else None
        if not code:
            continue
        land, dash, city = names.get(code, code).partition(" - ")
        name = _REGIONS_NEAR.get(code) or _REGIONS_AR.get(land, land) + dash + city
        rest.append((near.index(code) if code in near else len(near), name, str(num)))
    out = [(num, name) for _i, name, num in sorted(rest)]
    try:
        if out:
            with open(seen, "w", encoding="utf-8") as f:
                json.dump(out, f, ensure_ascii=False)
        else:
            with open(seen, encoding="utf-8") as f:
                out = [(num, name) for num, name in json.load(f)]
    except (OSError, ValueError, TypeError):
        pass
    return out


# ---------- الألعاب المخفية في ستيم ----------
def steam_hidden_ids():
    """أرقام الألعاب التي أخفاها اللاعب في مكتبة ستيم (مجموعة «Hidden» كما حفظها ستيم على الجهاز)."""
    try:
        with open(_steam_user_dir("config", "cloudstorage", "cloud-storage-namespace-1.json"), encoding="utf-8") as f:
            for key, x in json.load(f):
                if key == "user-collections.hidden" and not x.get("is_deleted"):
                    d = json.loads(x.get("value") or "{}")
                    return {str(a) for a in d.get("added") or []} - {str(a) for a in d.get("removed") or []}
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return set()


# ---------- إصلاح بيانات ستيم ----------
def _steam_cache_paths():
    """ما يعيد ستيم تنزيله وحده: بيانات المتجر وصفحات واجهته. لا يدخل فيها الحساب ولا الحفظ ولا الألعاب، ولا
    appcache/stats (إنجازات فُتحت بلا اتصال ولم تصل ستيم بعد)، ولا صور المكتبة (مئات الميجابايت لا تسبب هذه المشاكل)."""
    import glob
    out = [p for p in glob.glob(_steam_cache("*")) if os.path.basename(p) not in ("stats", "librarycache")]
    return out + glob.glob(os.path.join(steamwin_prefix(), "drive_c", "users", "*", "AppData", "Local", "Steam", "htmlcache"))


def steam_cache_size():
    return sum(dir_size(p) for p in _steam_cache_paths())


def steam_repair():
    """يحذف بيانات ستيم المؤقتة وهو مغلق. يعيد ما تحرّر بالبايت."""
    import shutil
    with _steam_closed():
        before = steam_cache_size()
        for p in _steam_cache_paths():
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p, ignore_errors=True)
            else:
                try:
                    os.remove(p)
                except OSError:
                    pass
        return before - steam_cache_size()
