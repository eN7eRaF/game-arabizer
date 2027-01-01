# @arabizer-part indent=0
# ================= هل يناسب الباتش نسخة اللاعب؟ وهل مسحه تحديث اللعبة أو صار لإصدار آخر؟ =================
def _game_os(root):
    """نظام النسخة المثبتة من ملفات تشغيلها: windows أو mac أو linux، أو None إن لم يتضح (أو فيه نسختان)."""
    got = set()
    for d in [root] + [x.path for x in os.scandir(root) if x.is_dir() and not x.name.endswith(".app")][:20]:
        for n in os.listdir(d):
            low = n.lower()
            got |= {"windows"} if low.endswith(".exe") else {"mac"} if low.endswith(".app") else \
                {"linux"} if low.endswith((".x86_64", ".x86", ".appimage")) else set()
        if got:
            break
    return "mac" if root.endswith(".app") else got.pop() if len(got) == 1 else None


def game_copy_facts(path, entry, dlc=False):
    """نسخة اللعبة المثبتة: {store، ver: إصدارها (رقم البناء في Steam)، os، dlc: أرقام إضافاتها المثبتة، busy: تُحدَّث الآن}.
    None = غير معروف. الإضافات تُقرأ حين يطلبها dlc وحده."""
    e, j, st = entry or {}, files_job_for(path) or epic_job_for(path), {}
    if j:
        store, ver, busy = j["store"], j["installed_ver"], j.get("status") != "done"
    elif steam_verify_kind(e, path) or e.get("steamcmd"):
        mp = _steamwin_manifest_path(e["appid"]) if e.get("steamcmd") and e.get("appid") else steam_app_manifest(path, steam_info(path)[0])
        try:
            with open(mp or "", encoding="utf-8", errors="replace") as f:
                st = vdf_load(f.read()).get("AppState") or {}
        except OSError:
            pass
        store, ver, busy = "steam", st.get("buildid"), bool(st) and st.get("StateFlags") != "4"
    else:
        store = "gog" if gog_id(path) else "epic" if os.path.isdir(os.path.join(path, ".egstore")) else \
            "f95" if upd_f95_thread(e.get("page_url")) else None
        ver, busy = None, False
    here = None
    if dlc and store in ("steam", "gog", "epic"):
        f = game_dlc_facts(path, e)
        if f and f["store"] == store:
            here = {x["id"] for x in (files_dlc_local(f["job"], dlc_saved(store, f["id"])) if f.get("job") else f["local"]) if x.get("on")}
    try:
        system = _game_os(path)
    except OSError:
        system = None
    return {"store": store, "ver": str(ver or installed_version(e) or "") or None, "os": system, "dlc": here, "busy": busy}


def patch_fit(x, g):
    """هل يناسب باتش الفهرس x النسخة g؟ ("yes"، "") أو ("no"، السبب) أو ("unsure"، ما ينقصنا). الفهرس لنسخ Steam وحدها."""
    no, miss = [], []
    if g["store"] is None:
        miss.append("لا نعرف من أي متجر نسختك")
    elif g["store"] != "steam":
        no.append("الباتش لنسخة Steam، ونسختك من %s" % STORE_NAMES[g["store"]])
    if not x["os"]:
        miss.append("الناشر لا يذكر النظام")
    elif g["os"] is None:
        miss.append("لا نعرف نظام نسختك")
    elif g["os"] not in x["os"]:
        no.append("الباتش لنسخة %s، ونسختك %s" % (" أو ".join(STORE_OS.get(o, o) for o in x["os"]), STORE_OS[g["os"]]))
    if not x["ver"]:
        miss.append("الناشر لا يذكر الإصدار")
    elif g["ver"] is None:
        miss.append("لا نعرف إصدار نسختك")
    elif g["ver"] not in x["ver"]:
        no.append("الباتش صدر على إصدار آخر من اللعبة")
    for want, ids in ((True, x["dlc"]), (False, x["no_dlc"])):
        for k, name in ids.items():
            if g["dlc"] is None:
                miss.append("لا نعرف هل إضافة \u2068%s\u2069 مثبتة" % name)
            elif (k in g["dlc"]) != want:
                no.append("الباتش %s إضافة \u2068%s\u2069، وهي %s" % (("يحتاج", name, "غير مثبتة") if want else ("للعبة بلا", name, "مثبتة عندك")))
    return ("no", no[0]) if no else ("unsure", miss[0]) if miss else ("yes", "")


def patch_why(x, now, index):
    """ما يقال عن باتش من patches_state: gone أو part (مسحه التحديث)، stale (تغيّر إصدار اللعبة بعده)، unfit (صار لا يناسبها)، أو None."""
    if x["state"] in ("gone", "part"):
        return x["state"]
    if x["state"] != "on":
        return None
    fits = [patch_fit(y, now)[0] for y in index if y["pub"] == (x["src"] or {}).get("pub")]
    return "unfit" if fits and set(fits) == {"no"} else "stale" if x["ver"] and now["ver"] and x["ver"] != now["ver"] else None


def patch_alerts(path, entry):
    """ما يُنبَّه إليه اللاعب: [(الباتش، سببه)]. السبب نفسه لا يتكرر (entry["patch_told"])."""
    if not (os.path.isdir(patch_store(path)) or os.path.isdir(patch_copy_dir(path))):
        return []
    now, told = game_copy_facts(path, entry, dlc=True), (entry or {}).get("patch_told") or {}
    if now["busy"]:
        return []
    index = patch_index().get(str((entry or {}).get("appid") or ""), [])
    got = [(x, patch_why(x, now, index)) for x in patches_state(path)]
    return [(x, why) for x, why in got if why and told.get(x["id"]) != why]
