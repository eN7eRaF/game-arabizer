# @arabizer-part indent=0
# ---------------- «مجانية الآن»: ألعاب يعطيها المتجر مجاناً لوقت محدود، وتبقى لمن أخذها ----------------
# بيانات فقط، من القائمة العامة التي تعرضها صفحة Epic Games نفسها (بلا حساب). الإضافة إلى الحساب في صفحة المتجر وبيد اللاعب.
EPIC_FREE_URL = ("https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=ar&country=SA&allowCountries=SA")
EPIC_FREE_PAGE = "https://store.epicgames.com/free-games"


def _epic_time(s):
    import calendar
    try:
        return calendar.timegm(time.strptime((s or "")[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return 0


def _epic_free_until(el, now):
    """وقت انتهاء العرض المجاني الساري، أو 0. السعر ونوع العرض في القائمة لا يدلان: المجاني خصمه «يبقى 0٪ من السعر» وموعده الآن."""
    for box in (el.get("promotions") or {}).get("promotionalOffers") or []:
        for o in box.get("promotionalOffers") or []:
            end = _epic_time(o.get("endDate"))
            if (o.get("discountSetting") or {}).get("discountPercentage") == 0 and _epic_time(o.get("startDate")) <= now < end:
                return end
    return 0


def _epic_page(el):
    """صفحة اللعبة في المتجر. مكان اسمها في الرابط يختلف من لعبة لأخرى، وurlSlug رقم داخلي لا صفحة له."""
    maps = ((el.get("catalogNs") or {}).get("mappings") or []) + (el.get("offerMappings") or [])
    slug = next((m["pageSlug"] for m in maps if m.get("pageSlug")), "") or el.get("productSlug") or ""
    slug = re.sub(r"/home$", "", slug.strip("/"))
    if not re.fullmatch(r"[\w\-/]+", slug) or slug == "[]":
        return EPIC_FREE_PAGE
    return "https://store.epicgames.com/%s/%s" % ("bundles" if el.get("offerType") == "BUNDLE" else "p", slug)


def epic_free_games(now=None):
    """ألعاب Epic Games المجانية الآن، بشكل ألعاب المتاجر (shop_list)، ومعها ns (يُعرف بها إن كانت في حسابك) وuntil."""
    now = time.time() if now is None else now
    d = json.loads(_sreq(EPIC_FREE_URL, text=True, timeout=25))
    out = []
    for el in d["data"]["Catalog"]["searchStore"]["elements"] or []:
        end = _epic_free_until(el, now)
        if not end or not el.get("title"):
            continue
        pics = {k.get("type"): urllib.parse.quote(k.get("url") or "", safe=":/?&=%") for k in el.get("keyImages") or []}
        wide = pics.get("OfferImageWide") or pics.get("DieselStoreFrontWide") or pics.get("featuredMedia") or ""
        tall = pics.get("OfferImageTall") or pics.get("DieselStoreFrontTall") or ""
        about = html_text(el.get("description") or "")
        out.append({"shop": "epic", "key": "epic-free:%s" % el.get("id"), "id": str(el.get("id") or ""), "ns": el.get("namespace") or "",
                    "title": el["title"], "dev": (el.get("seller") or {}).get("name") or "", "url": _epic_page(el), "free": True,
                    "image": wide or tall or pics.get("Thumbnail") or "", "hero": wide, "tall": tall,
                    "short": "" if about == el["title"] else about, "until": end})
    return sorted(out, key=lambda g: g["until"])


def free_until_text(end, now=None):
    """«حتى 7 يناير»، وفي آخر يوم: كم ساعة بقيت."""
    left = end - (time.time() if now is None else now)
    if left < 86400:
        return "بقي أقل من ساعة" if left < 3600 else "بقيت " + ar_n(int(left // 3600), "ساعة واحدة", "ساعتان", "ساعات", "ساعة")
    t = time.localtime(end)
    return "حتى %d %s" % (t.tm_mday, MONTHS_AR[t.tm_mon - 1])
