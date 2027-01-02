# @arabizer-part indent=0
# ===================== اسم بقي بالإنجليزية في سطر وكُتب بالعربية في غيره: «{b}Diane{/b}» ← «{b}ديان{/b}» =====================
# Google يترك الاسم أحياناً كما هو (بين وسمين، أو بعد كلمة لا يعرفها). كتابته العربية معروفة من بقية نصوص اللعبة نفسها، فيُكتب بها.
_LEFT_NAME = r"(?<![A-Za-z0-9_\[{\\/.%%<=@#&:$'’-])%s(?:['’]s)?(?![A-Za-z0-9_\]=/(:-]|\.\w|\}(?!\}))"
_LEFT_KIN = {"Mom": "أمي", "Mum": "أمي", "Dad": "أبي", "Mommy": "ماما", "Daddy": "بابا", "Mama": "ماما", "Papa": "بابا", "Grandma": "جدتي", "Grandpa": "جدي"}
_LEFT_KEEP = set("Windows Microsoft Nintendo Sony Steam Xbox PlayStation Switch Linux Android Google Discord Patreon Unity Unreal Python Mozilla Razer Logitech Saitek Hori Thrustmaster Mayflash Gamepad French".split())   # تبقى كما هي


def names_written(mem):
    """{الاسم: كتابته العربية} لما بقي منه لاتينياً في سطر. الكتابة = كلمة تشبهه حروفاً، ولا تكاد تأتي إلا في أسطره."""
    left, rows, total, low, high = collections.Counter(), {}, collections.Counter(), collections.Counter(), collections.Counter()
    for k, v in paced(mem.items()):
        if isinstance(k, str) and isinstance(v, str) and len(k) < 1500 and re.search("[A-Z]", k) and re.search("[ء-ي]", v):
            left.update({n for n in re.findall(r"\b[A-Z][a-z]{2,}\b", v) if n in k})
    want = {n for n in left if n not in _CAST_NOT and n not in _LEFT_KIN and n not in _LEFT_KEEP and n.lower() not in _PLAIN_WORDS and _cast_bones(n)}
    if not want:
        return {}
    for k, v in paced(mem.items()):
        if not isinstance(k, str) or not isinstance(v, str) or len(k) >= 1500:
            continue
        words = set(re.findall("[ء-ي]{2,}", v))
        words |= {w[1:] for w in words if w[0] == "و" and len(w) > 3}   # واو العطف: «ولينا» ← «لينا»
        total.update(words)
        low.update(set(re.findall(r"\b[a-z]{3,}\b", k)))
        here = set(re.findall(r"\b[A-Z][a-z]{2,}\b", k))
        high.update(here)
        for n in want & here:
            rows.setdefault(n, collections.Counter()).update(w for w in words if len(w) <= len(n) + 2 and (w[0] == "و" if n[0] == "W" else w[0] != "و" or n[0] in "VOU") and re.sub(r"(.)\1+", r"\1", w.translate(_CAST_AR)).rstrip("ه") == _cast_bones(n).rstrip("ه"))
    out = {}
    for n, c in rows.items():
        if low[n.lower()] * 20 >= high[n]:   # كلمة عادية (Lady، Keep) لا اسم
            continue
        good = [(x, w) for w, x in c.items() if x >= 4 and x >= 0.7 * total[w]]
        if good:
            x, w = max(good)
            if x * 2 >= sum(y for y, _ in good):   # كتابتان متقاربتان: لا يُعرف أيهما
                out[n] = w
    return out


def left_names_fix(src, tr, names):
    """الأسماء اللاتينية الباقية في الترجمة بكتابتها العربية، و{b}Mom{/b} بمعناها."""
    if not isinstance(tr, str) or not isinstance(src, str) or not re.search("[A-Z][a-z]{2}", tr) or not re.search("[A-Za-z]", src):
        return tr
    put = {n: names.get(n) or (_LEFT_KIN.get(n) if "{b}%s{/b}" % n in tr else None) for n in set(re.findall(r"[A-Z][a-z]{2,}", tr)) if n in src}
    rest = re.sub(r"\b(?:%s)\b" % "|".join(n for n in put if put[n]), "", _STYLE_TAGS.sub("", tr)) if any(put.values()) else ""
    if len(re.findall("[ء-ي]", rest)) < len(re.findall("[A-Za-z]", rest)):   # جملة لم تُترجم أصلاً: لا تُخلط
        return tr
    for n, ar in put.items():
        if ar:
            one = _LEFT_NAME % re.escape(n)
            tr = re.sub(r"(?<![ء-ي])([وف]?[لبك])ـ ?" + one, lambda m: m.group(1) + ar, tr)
            tr = re.sub(one, ar, tr)
    return tr


def left_names_repair(mem, mine=None):
    """يكتب الأسماء الباقية في ترجمات لعبة واحدة في مكانها، إلا ما كتبه اللاعب بيده. يعيد {النص: ترجمته الجديدة}."""
    names, fixed = names_written(mem), {}
    for k, v in paced(mem.items()):
        new = left_names_fix(k, v, names)
        if new != v and (mine or {}).get(k) != v:
            fixed[k] = new
    mem.update(fixed)
    return fixed


def game_repair(mem, mine=None):
    """ما لا يُعرف إلا من نصوص اللعبة كلها: أسماء بقيت بالإنجليزية، ثم جنس الشخصيات. يعيد {النص: ترجمته الجديدة}."""
    fixed = left_names_repair(mem, mine)
    fixed.update(cast_repair(mem, mine))
    fixed.update(roman_repair(mem, mine))
    return fixed
