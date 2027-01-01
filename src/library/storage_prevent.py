# @arabizer-part indent=0
# ================= التخزين: منع التراكم. بقايا لعبة أُزيلت، وتنبيه واحد حين تقل المساحة =================
LOW_DISK = 10 << 30
LOW_DISK_BACK = 11 << 30  # تحسنت فعلاً: تذبذب حول الحد لا يعيد التنبيه


def storage_of_game(entry):
    """أين قد تبقى ملفات هذه اللعبة خارج مجلدها. تُسأل قبل إزالتها (بعدها لا تُعرف أداتها)، ثم يقرر storage_leftovers."""
    p = os.path.abspath(entry.get("path") or "")
    out = {patch_copy_dir(p)} | {os.path.join(d, os.path.basename(builtin_game_prefix(p))) for d in env_roots()}
    saves_mark(p)
    for j in dl_jobs():
        if os.path.abspath(j.get("dest") or os.sep) in (p, os.path.dirname(p)):
            out.add(dl_archive_dir(j["store"], j["title"]))
    try:
        how = find_launch(entry) or {}
    except Exception:  # noqa
        how = {}
    for tool, (_title, by, versions) in STORAGE_TOOLS.items():
        if by and (how.get("kind") in by or tool == "wine-alt" and launch_profile(entry).get("wine") == "alt"):
            out.add(os.path.join(tool_root(tool), str(how.get("ver"))) if versions else tool_root(tool))
    return out


def storage_leftovers(places):
    """بنود الصفحة التي تخص هذه الأماكن: ما بقي من لعبة أُزيلت ولا تحتاجه لعبة أخرى. لا يحذف شيئاً."""
    out = []
    for x in storage_items():
        mine = [q for q in x["paths"] or () if storage_is_busy(q, places)]
        if mine:
            out.append(dict(x, paths=mine, size=x["size"] if len(mine) == len(x["paths"]) else
                            disk_freed([r for q in mine for r in disk_rows(q)])))
    return out


def low_disk_step(free, told):
    """(هل ننبّه الآن؟، الحالة الجديدة). مرة حين تقل المساحة عن 10 GB، ولا تعود إلا بعد أن تتحسن ثم تقل."""
    if free is None:
        return False, told
    if free < LOW_DISK:
        return not told, True
    return False, told and free < LOW_DISK_BACK
