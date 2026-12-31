# @arabizer-part indent=0
# ---------------- «عالم اللعبة»: ما تعرضه صفحة اللعبة من بطاقتها وقاموسها، وما يكتبه اللاعب فيها ----------------
# ما كتبه اللاعب يُحفظ في سجل اللعبة بالمكتبة (card_about، terms_mine، terms_off) لا مع ما يبنيه البرنامج (glossary_meta):
# بناء القاموس في الخلفية يكتب ملفه كاملاً، فلا يمحو تعديلاً حدث أثناءه.
TONE_AR = {"characters swear and insult each other bluntly": "شتائم صريحة", "violence and threats": "عنف وتهديد",
           "archaic, solemn speech": "كلام فصيح قديم", "casual modern speech": "كلام يومي حديث", "adult content": "محتوى للبالغين",
           "some characters may be children or students": "قد يكون بين شخصياتها أطفال أو طلاب"}
TERM_GROUPS = (("all", "الكل"), ("person", "شخصيات"), ("place", "أماكن"), ("spell", "مهارات وتعاويذ"), ("item", "أغراض"),
               ("monster", "وحوش"), ("look", "تحتاج نظرة"))


def world_source(meta):
    """من أين جاءت البطاقة والأنواع، في سطر. "" إن لم يُبحث بعد."""
    src = (["ويكيبيديا"] if (meta.get("card") or {}).get("src") == "wikipedia" else []) + \
        (["ويكي اللعبة (%s.fandom.com)" % meta["wiki"]] if meta.get("wiki") else [])
    if src:
        return "من " + " و".join(src) + "."
    return "لم أجد صفحة لهذه اللعبة، فبُنيت البطاقة من نصوصها." if meta.get("asked") else ""


def card_view(root):
    """{"about": ما هي اللعبة، "mine": هل كتبه اللاعب، "tone": نبرتها بالعربية}."""
    e, c = lib_get(root) or {}, glossary_meta(root).get("card") or {}
    about, mine = e.get("card_about") or "", bool(e.get("card_about"))
    if not about:
        about = c.get("about") or ""
    if not about:
        try:
            about = card_text_clean((game_media(dict(e, path=root), allow_net=False) or {}).get("desc"))
        except Exception:  # noqa
            about = ""
    return {"about": about, "mine": mine, "tone": [TONE_AR.get(t, t) for t in c.get("tone") or []]}


def card_about_save(root, text):
    """بطاقة كتبها اللاعب تغلب ما يبنيه البرنامج، والفارغة تعيده. يعيد (ما حُفظ، هل حُذف منه شيء)."""
    text = " ".join((text or "").split())
    got = card_text_clean(text)
    lib_set(root, card_about=got or None)
    return got, got != text


def terms_removed(root):
    """مصطلحات حذفها اللاعب: لا يعيدها البرنامج."""
    return set((lib_get(root) or {}).get("terms_off") or ())


def world_terms(root):
    """مصطلحات الصفحة: [{"en"، "ar"، "kind"، "note"، "look": هل يحتاج نظرة}]. الموقوفة لأن ترجمتها أخف من الأصل أولاً."""
    meta, pairs = glossary_meta(root), [x[:2] for x in names_load(root)]
    e = lib_get(root) or {}
    have, off, mine = {x[0] for x in pairs}, set(e.get("terms_off") or ()), set(e.get("terms_mine") or ())
    out = [{"en": en, "ar": "", "kind": "", "look": True,
            "note": "ترجمته «%s» أخف من الأصل، فلم تُفرض. اكتب العربية التي تريدها." % ar}
           for en, ar in (meta.get("held") or {}).items() if en not in have and en not in off]
    for en, ar in pairs:
        t = meta["terms"].get(en) or {}
        how = "عدّلته بيدك" if en in mine else {"الويكي": "من الويكي", "اللعبة": "من ملفات اللعبة"}.get(t.get("src"), "")
        out.append({"en": en, "ar": ar, "kind": t.get("kind") or "", "look": not ar,
                    "note": "، ".join(x for x in (TERM_KINDS.get(t.get("kind"), ""), how) if x)})
    return out


def terms_edit(root, new):
    """يحفظ {المصطلح: عربيته} كما كتبها اللاعب. مصطلح جديد يدخل أول القائمة. يعيد هل تغيّر شيء."""
    pairs = [x[:2] for x in names_load(root)]
    have = dict(pairs)
    new = {en: ar.strip() for en, ar in new.items() if (ar.strip() != have[en] if en in have else ar.strip())}
    if not new:
        return False
    if names_applied(root) is None:  # الكتابة الحالية هي التي في الترجمات: بها يُعرف ما يُستبدل
        names_applied_save(root, pairs)
    names_save(root, [[en, ar] for en, ar in new.items() if en not in have] + [[en, new.get(en, ar)] for en, ar in pairs])
    e = lib_get(root) or {}
    lib_set(root, terms_mine=sorted(set(e.get("terms_mine") or ()) | set(new)),
            terms_off=sorted(set(e.get("terms_off") or ()) - set(new)))
    return True


def terms_remove(root, en):
    names_save(root, [x[:2] for x in names_load(root) if x[0] != en])
    e = lib_get(root) or {}
    lib_set(root, terms_off=sorted(set(e.get("terms_off") or ()) | {en}), terms_mine=sorted(set(e.get("terms_mine") or ()) - {en}))
