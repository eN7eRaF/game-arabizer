# @arabizer-part indent=0
# ألعاب فيها حماية ضد الغش: تنبيه واحد لكل لعبة قبل ترجمة شاشتها. الترجمة تصوّر النافذة من خارجها ولا تلمس اللعبة، لكن
# قرار الحماية ليس بيدنا. الكشف من ملفات اللعبة على الجهاز، بلا إنترنت، فالحماية التي بلا ملف مميز (VAC) لا تُعرف.

_GUARDS = [(n, re.compile(rx, re.I)) for n, rx in (
    ("Easy Anti-Cheat", r"easyanticheat.*|start_protected_game\.exe"),
    ("BattlEye", r"battleye|beservice.*\.exe|beclient.*\.dll|.+_be\.exe"),
    ("Anti-Cheat Expert", r"anticheatexpert|ace-(base|setup|guard).*"),
    ("nProtect GameGuard", r"gameguard|gamemon(64)?\.des"),
    ("XIGNCODE3", r"xigncode.*|x3\.xem"),
    ("PunkBuster", r"punkbuster|pbsvc.*\.exe"),
    ("Denuvo Anti-Cheat", r"denuvo-?anti-?cheat.*"),
    ("Riot Vanguard", r"vgc\.exe|riot vanguard"),
    ("EA AntiCheat", r"eaanticheat.*"))]


def anti_cheat(root, limit=3000):
    """اسم الحماية ضد الغش التي في مجلد اللعبة، أو "". ثلاث طبقات من المجلدات تكفي: توضع بجانب ملف التشغيل."""
    seen, todo = 0, [(root, 0)] if root else []
    while todo and seen < limit:
        d, depth = todo.pop(0)
        try:
            with os.scandir(d) as it:
                ents = list(it)
        except OSError:
            continue
        seen += len(ents)
        for e in ents:
            for name, rx in _GUARDS:
                if rx.fullmatch(e.name):
                    return name
            try:
                if depth < 3 and e.is_dir(follow_symlinks=False):
                    todo.append((e.path, depth + 1))
            except OSError:
                pass
    return ""


def anti_cheat_once(root):
    """اسم الحماية إن لم يُنبَّه اللاعب إليها في هذه اللعبة من قبل، وإلا ""."""
    name = anti_cheat(root)
    return "" if not name or os.path.abspath(root) in _guards_told() else name


def _guards_told():
    try:
        with open(os.path.join(SCREEN_DIR, "guards.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def anti_cheat_told(root):
    try:
        os.makedirs(SCREEN_DIR, exist_ok=True)
        with open(os.path.join(SCREEN_DIR, "guards.json"), "w", encoding="utf-8") as f:
            json.dump(_guards_told() + [os.path.abspath(root)], f, ensure_ascii=False)
    except OSError as e:
        screen_log("تنبيه الحماية لم يُحفظ: %s" % e)
