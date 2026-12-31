# @arabizer-part indent=0
# =====================================================================
# 9) الواجهة الرسومية
# =====================================================================
IS_LINUX = sys.platform.startswith("linux")


def _disp(s):
    """Tk على لينكس لا يربط الحروف العربية، فنعالجها للعرض فقط."""
    s = (s or "").replace("\n", " ⏎ ")
    return arabize(s, "reshape_reverse") if IS_LINUX and has_arabic(s) else s


def _dispm(s):
    if not IS_LINUX:
        return s
    return "\n".join(arabize(l, "reshape_reverse") if has_arabic(l) else l for l in (s or "").split("\n"))


def tk_gui():
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
        import tkinter.font as tkfont
    except ImportError:
        print("Tkinter غير متوفر. استخدم ملف التشغيل Start-* ليثبّت كل شيء تلقائياً.")
        return 1

    class _MB:
        def __getattr__(self, n):
            f = getattr(messagebox, n)
            return lambda title, msg, **kw: f(_dispm(title), _dispm(msg), **kw)
    mb = _MB()

    cfg_path = os.path.join(os.path.expanduser("~"), ".game_arabizer.json")
    try:
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:  # noqa
        cfg = {}

    root = tk.Tk()
    root.title(_disp(APP_NAME) + "  v" + VERSION)
    root.geometry("1150x780")
    root.minsize(900, 600)
    try:
        st = ttk.Style()
        st.theme_use("clam")
        base = tkfont.nametofont("TkDefaultFont")
        base.configure(size=11)
        tkfont.nametofont("TkTextFont").configure(size=11)
        st.configure("Big.TButton", font=(base.actual("family"), 15, "bold"), padding=(18, 12))
        st.configure("Title.TLabel", font=(base.actual("family"), 18, "bold"))
        st.configure("Treeview", rowheight=26)
    except Exception:  # noqa
        pass

    state = {"proj": Project(), "info": None}
    q = queue.Queue()
    stop_evt = threading.Event()
    busy = [False]

    V = {k: tk.StringVar(value=cfg.get(k, d)) for k, d in [
        ("provider", "google"), ("api_key", ""), ("model", ""), ("base_url", ""), ("source_lang", "auto"),
        ("engine", ENGINE_PRESETS["unity"][0]), ("mode", MODES["reshape_reverse"]), ("filter", "")]}
    wrap_var = tk.IntVar(value=cfg.get("wrap", 0))
    strip_var = tk.BooleanVar(value=cfg.get("strip", False))
    status = tk.StringVar(value=_disp("اختر مجلد اللعبة وسيتولى البرنامج الباقي: كشف المحرك، الترجمة، والتطبيق."))

    def L(parent, text, **kw):
        return ttk.Label(parent, text=_disp(text), **kw)

    # ================= الجزء العلوي: التعريب بضغطة =================
    hero = ttk.Frame(root, padding=(16, 12))
    hero.pack(fill="x")
    L(hero, "🎮 معرّب الألعاب", style="Title.TLabel").pack(side="right")
    hb = ttk.Frame(hero)
    hb.pack(side="left")
    main_btn = ttk.Button(hb, text=_disp("عرّب لعبة الآن"), style="Big.TButton")
    main_btn.pack(side="right", padx=6)
    restore_btn = ttk.Button(hb, text=_disp("↩ استرجاع الأصل"))
    restore_btn.pack(side="right", padx=6)
    stop_btn = ttk.Button(hb, text=_disp("⏹ إيقاف"), command=stop_evt.set)
    stop_btn.pack(side="right", padx=6)

    sf = ttk.Frame(root, padding=(16, 0))
    sf.pack(fill="x")
    ttk.Label(sf, textvariable=status, anchor="e").pack(fill="x")
    pb = ttk.Progressbar(sf, mode="determinate")
    pb.pack(fill="x", pady=4)

    # ================= خيارات الترجمة (مختصرة) =================
    opt = ttk.Frame(root, padding=(16, 4))
    opt.pack(fill="x")
    prov_names = {"google": "Google (مجاني)", "anthropic": "Claude (أفضل جودة)", "openai": "OpenAI / Ollama / DeepSeek"}
    prov_show = tk.StringVar(value=_disp(prov_names.get(V["provider"].get(), "Google (مجاني)")))
    L(opt, "الترجمة عبر:").pack(side="right")
    pc = ttk.Combobox(opt, textvariable=prov_show, state="readonly", width=26,
                      values=[_disp(v) for v in prov_names.values()])
    pc.pack(side="right", padx=6)
    key_lbl = L(opt, "مفتاح API:")
    key_ent = ttk.Entry(opt, textvariable=V["api_key"], show="•", width=34)
    adv_shown = tk.BooleanVar(value=False)
    adv_btn = ttk.Checkbutton(opt, text=_disp("إعدادات متقدمة"), variable=adv_shown)
    adv_btn.pack(side="left")

    def on_prov(*_):
        for k, v in prov_names.items():
            if _disp(v) == prov_show.get():
                V["provider"].set(k)
        if V["provider"].get() == "google":
            key_lbl.pack_forget()
            key_ent.pack_forget()
        else:
            key_lbl.pack(side="right", padx=(12, 0))
            key_ent.pack(side="right", padx=6)
    pc.bind("<<ComboboxSelected>>", on_prov)
    on_prov()

    # ================= إعدادات متقدمة (مخفية) =================
    adv = ttk.LabelFrame(root, text=_disp("إعدادات متقدمة"), padding=8)

    def arow(r, c, label, w):
        L(adv, label).grid(row=r, column=c * 2 + 1, sticky="e", padx=4, pady=3)
        w.grid(row=r, column=c * 2, sticky="we", padx=4, pady=3)
    for c in (0, 2, 4):
        adv.columnconfigure(c, weight=1)
    eng_cb = ttk.Combobox(adv, textvariable=V["engine"], state="readonly", values=[v[0] for v in ENGINE_PRESETS.values()])
    arow(0, 2, "المحرك:", eng_cb)
    mode_cb = ttk.Combobox(adv, textvariable=V["mode"], state="readonly", values=list(MODES.values()), width=40)
    arow(0, 1, "معالجة العربية:", mode_cb)
    wf = ttk.Frame(adv)
    ttk.Spinbox(wf, from_=0, to=200, width=5, textvariable=wrap_var).pack(side="right")
    ttk.Checkbutton(wf, text=_disp("حذف التشكيل"), variable=strip_var).pack(side="right", padx=8)
    arow(0, 0, "كسر السطر بعد (حرف):", wf)
    arow(1, 2, "النموذج:", ttk.Entry(adv, textvariable=V["model"]))
    arow(1, 1, "Base URL:", ttk.Entry(adv, textvariable=V["base_url"]))
    arow(1, 0, "لغة المصدر:", ttk.Entry(adv, textvariable=V["source_lang"]))
    notes = tk.Text(adv, height=2, wrap="word")
    notes.insert("1.0", cfg.get("notes", ""))
    L(adv, "سياق اللعبة / مسرد مصطلحات:").grid(row=2, column=5, sticky="ne", padx=4)
    notes.grid(row=2, column=0, columnspan=5, sticky="we", padx=4, pady=3)
    tools = ttk.Frame(adv)
    tools.grid(row=3, column=0, columnspan=6, sticky="e", pady=(6, 0))

    def on_engine(*_):
        for _, (label, m) in ENGINE_PRESETS.items():
            if label == V["engine"].get() and m:
                V["mode"].set(MODES[m])
    eng_cb.bind("<<ComboboxSelected>>", on_engine)

    def mode_key():
        for k, v in MODES.items():
            if v == V["mode"].get():
                return k
        return "reshape_reverse"

    # ================= الجدول =================
    mid = ttk.Frame(root, padding=(16, 6))

    def toggle_adv(*_):
        if adv_shown.get():
            adv.pack(fill="x", padx=16, before=mid)
        else:
            adv.pack_forget()
    adv_shown.trace_add("write", toggle_adv)
    mid.pack(fill="both", expand=True)

    ff = ttk.Frame(mid)
    ff.pack(fill="x", pady=(0, 4))
    apply_btn = ttk.Button(ff, text=_disp("💾 حفظ تعديلاتي على اللعبة"))
    apply_btn.pack(side="left")
    stats = ttk.Label(ff, text="")
    stats.pack(side="left", padx=10)
    L(ff, "بحث:").pack(side="right")
    fe = ttk.Entry(ff, textvariable=V["filter"], width=30)
    fe.pack(side="right", padx=4)

    tv = ttk.Frame(mid)
    tv.pack(fill="both", expand=True)
    tree = ttk.Treeview(tv, columns=("ar", "src"), show="headings", selectmode="extended")
    tree.heading("src", text=_disp("النص الأصلي"))
    tree.heading("ar", text=_disp("الترجمة العربية (انقر مرتين للتعديل)"))
    tree.column("src", width=520)
    tree.column("ar", width=520, anchor="e")
    sb = ttk.Scrollbar(tv, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)
    tree.tag_configure("todo", foreground="#b03030")

    logw = tk.Text(root, height=5, wrap="none", bg="#f4f4f4", relief="flat")
    logw.pack(fill="x", padx=16, pady=(0, 10))

    # ================= منطق =================
    def log(msg):
        q.put(("log", msg))

    def refresh():
        proj = state["proj"]
        tree.delete(*tree.get_children())
        flt = V["filter"].get().strip().lower()
        srcs = proj.sources()
        done = 0
        shown = 0
        for i, s in enumerate(srcs):
            t = proj.memory.get(s, "")
            done += bool(t)
            if flt and flt not in s.lower() and flt not in t.lower():
                continue
            if shown < 20000:
                tree.insert("", "end", iid=str(i), values=(_disp(t), s.replace("\n", " ⏎ ")), tags=() if t else ("todo",))
                shown += 1
        stats.config(text=_disp("الملفات: %d   النصوص: %d   مترجم: %d" % (len(proj.files), len(srcs), done)))
    fe.bind("<KeyRelease>", lambda e: refresh())

    def pump():
        try:
            while True:
                kind, val = q.get_nowait()
                if kind == "log":
                    logw.insert("end", _disp(val) + "\n")
                    logw.see("end")
                elif kind == "status":
                    status.set(_disp(val))
                elif kind == "prog":
                    pb["maximum"], pb["value"] = max(val[1], 1), val[0]
                elif kind == "refresh":
                    refresh()
                elif kind == "info":
                    mb.showinfo(APP_NAME, val)
                elif kind == "warn":
                    mb.showwarning(APP_NAME, val)
                elif kind == "idle":
                    busy[0] = False
                    for b in (main_btn, restore_btn, apply_btn):
                        b.state(["!disabled"])
        except queue.Empty:
            pass
        root.after(120, pump)

    def run_bg(fn):
        if busy[0]:
            return
        busy[0] = True
        for b in (main_btn, restore_btn, apply_btn):
            b.state(["disabled"])

        def w():
            try:
                fn()
            except Exception as e:  # noqa
                log("خطأ: %s" % e)
                q.put(("warn", "حدث خطأ:\n%s" % e))
            q.put(("refresh", None))
            q.put(("idle", None))
        threading.Thread(target=w, daemon=True).start()

    def translator():
        return Translator(V["provider"].get(), V["api_key"].get().strip(), V["model"].get().strip(),
                          V["base_url"].get().strip(), V["source_lang"].get().strip() or "auto", notes.get("1.0", "end"))

    def need_key():
        if V["provider"].get() != "google" and not V["api_key"].get().strip() and not V["base_url"].get().strip():
            mb.showwarning(APP_NAME, "أدخل مفتاح API للخدمة المختارة، أو اختر Google (مجاني).")
            return True
        return False

    def translate_missing(proj, todo=None):
        todo = proj.missing() if todo is None else todo
        if not todo:
            return 0, 0
        stop_evt.clear()
        t = translator()
        q.put(("status", "جارٍ ترجمة %d نص... (يمكنك الإيقاف في أي وقت، وما تُرجم يُحفظ)" % len(todo)))
        res, errs = t.translate(todo, progress=lambda d, n: (q.put(("prog", (d, n))),
                                                            q.put(("refresh", None)) if d % 100 < 25 else None),
                                stop=stop_evt)
        proj.memory.update(res)
        for s, e in errs[:10]:
            log("  ✘ %s → %s" % (s[:50], e))
        return len(res), len(errs)

    # ---- الزر الرئيسي ----
    def one_click():
        if need_key():
            return
        folder = filedialog.askdirectory(title="اختر مجلد اللعبة")
        if not folder:
            return

        def job():
            q.put(("status", "جارٍ فحص اللعبة..."))
            info = detect_game(folder)
            log("المحرك المكتشف: %s  —  %d ملف نصوص" % (info["label"], len(info["files"])))
            if info["engine"] == "unity":
                return unity_job(info)
            if info["engine"] == "renpy":
                return renpy_job(info)
            if not info["files"]:
                q.put(("status", "لم يُعثر على نصوص قابلة للتعريب."))
                q.put(("info", info["note"] or "لم أجد ملفات نصوص في هذا المجلد. تأكد أنك اخترت مجلد اللعبة الرئيسي."))
                return
            q.put(("status", "تم اكتشاف %s — جارٍ استخراج النصوص..." % info["label"]))
            proj = prepare_in_place(info, log)
            state["proj"], state["info"] = proj, info
            q.put(("refresh", None))
            if not proj.files:
                q.put(("info", "الملفات موجودة لكن لا تحتوي نصوصاً إنجليزية قابلة للترجمة."))
                return
            ok, bad = translate_missing(proj)
            mode = ENGINE_PRESETS[info["engine"]][1] or mode_key()
            q.put(("status", "جارٍ تطبيق التعريب على اللعبة..."))
            n = finish_in_place(info, proj, mode, wrap_var.get(), strip_var.get(), log)
            total = len(proj.sources())
            done = sum(1 for s in proj.sources() if proj.memory.get(s))
            msg = ("✔ تم تعريب اللعبة!\n\nالمحرك: %s\nالملفات المعدّلة: %d\nالنصوص المترجمة: %d من %d\n\n"
                   "شغّل اللعبة الآن. الأصل محفوظ في مجلد %s داخل اللعبة،\nوللتراجع اضغط «استرجاع الأصل»."
                   % (info["label"], n, done, total, BACKUP_DIR))
            if done < total:
                msg += "\n\nبعض النصوص لم تُترجم (توقفت أو حدث خطأ). اضغط «عرّب لعبة الآن» على نفس المجلد لإكمالها."
            if info["engine"] == "renpy":
                msg += "\n\nأُضيف ملف zz_arabic_rtl.rpy لتفعيل العربية في Ren'Py."
            q.put(("status", "✔ تم! يمكنك مراجعة الترجمات أدناه وتعديلها ثم «حفظ تعديلاتي على اللعبة»."))
            q.put(("prog", (1, 1)))
            q.put(("info", msg))
        run_bg(job)
    main_btn.configure(command=one_click)

    def renpy_job(info):
        old = find_backups(info["root"])
        mem = renpy_load_memory(info, old)
        if old:
            q.put(("status", "إصلاح تعريب سابق: استرجاع ملفات اللعبة الأصلية..."))
            n = restore_original(info["root"])
            log("استُرجع %d ملف أصلي من تعريب سابق (الملفات لم تعد تُعدَّل مباشرة)" % n)
        q.put(("status", "جارٍ استخراج نصوص اللعبة (بدون تعديل أي ملف)..."))
        texts = renpy_extract(info["game_dir"])
        log("Ren'Py — %d نص للحوار والواجهة" % len(texts))
        proj = Project()
        proj.files = [{"path": info["game_dir"], "root": info["root"], "handler": None,
                       "entries": [(str(i), t) for i, t in enumerate(texts)]}]
        proj.memory = mem
        state["proj"], state["info"] = proj, info
        q.put(("refresh", None))
        if proj.missing():
            translate_missing(proj)
        renpy_install(info, proj.memory, log)
        q.put(("prog", (1, 1)))
        done = sum(1 for t in texts if proj.memory.get(t))
        msg = ("✔ تم تعريب اللعبة!\n\nالنصوص المترجمة: %d من %d\n\n"
               "لم يُعدَّل أي ملف من ملفات اللعبة؛ أُضيف ملفان صغيران فقط داخل مجلد game.\n"
               "اترك هذا البرنامج مفتوحاً أثناء اللعب لتُترجم أي نصوص إضافية تلقائياً.\n"
               "وللتراجع اضغط «استرجاع الأصل»." % (done, len(texts)))
        if not texts:
            msg = ("✔ تم تجهيز اللعبة!\n\nنصوص هذه اللعبة مضغوطة، لذلك ستُترجم أثناء اللعب:\n"
                   "شغّل اللعبة واترك هذا البرنامج مفتوحاً، وكل جملة تظهر ستتحول للعربية وتُحفظ.")
        q.put(("status", "✔ تم! شغّل اللعبة واترك البرنامج مفتوحاً."))
        q.put(("info", msg))

    def dl_progress(got, total):
        if total:
            q.put(("prog", (got, total)))
            q.put(("status", "جارٍ تنزيل المكوّنات... %d%%" % (got * 100 // total)))

    def unity_job(info):
        root_dir = info["root"]
        fresh = not xunity_installed(root_dir)
        q.put(("status", "جارٍ تثبيت إضافات التعريب والخط العربي في اللعبة..." if fresh else "جارٍ تحديث إعدادات التعريب..."))
        u = install_unity_mod(root_dir, log, dl_progress, V["source_lang"].get().strip())
        state["info"] = info
        # أي نصوص محفوظة سابقاً ولم تُترجم
        info = detect_game(root_dir)
        if info["files"]:
            proj = prepare_in_place(info, log)
            state["proj"], state["info"] = proj, info
            if proj.missing():
                translate_missing(proj)
            finish_in_place(info, proj, "reshape_reverse", wrap_var.get(), strip_var.get(), log)
        q.put(("prog", (1, 1)))
        how = "شغّل اللعبة بشكل عادي"
        if u["platform"] in ("mac", "linux"):
            how = "شغّل اللعبة عبر الملف run_bepinex.sh الموجود في مجلدها"
        msg = ("✔ تم تجهيز اللعبة للتعريب!\n\n"
               "1) %s.\n2) اترك هذا البرنامج مفتوحاً أثناء اللعب.\n\n"
               "ستتحول النصوص إلى العربية تلقائياً عند ظهورها، مع خط عربي.\n"
               "النصوص المترجمة تُحفظ داخل اللعبة، فلن تحتاج البرنامج لها مرة أخرى." % how)
        if u["il2cpp"]:
            msg += "\n\nملاحظة: أول تشغيل للعبة سيكون أبطأ من المعتاد (دقيقة أو أكثر) لأن الإضافة تجهّز نفسها."
        if IS_LINUX and u["platform"] == "win":
            msg += ("\n\nبما أنك على Linux (Proton/Wine): في Steam اضغط كليك يمين على اللعبة ← خصائص ← خيارات الإطلاق، والصق:\n"
                    'WINEDLLOVERRIDES="winhttp=n,b" %command%')
        msg += "\n\nللتراجع وإزالة كل شيء اضغط «استرجاع الأصل»."
        q.put(("status", "🎮 جاهز — شغّل اللعبة واترك البرنامج مفتوحاً. الترجمة المباشرة تعمل."))
        q.put(("info", msg))

    def do_restore():
        folder = (state["info"] or {}).get("root") or filedialog.askdirectory(title="اختر مجلد اللعبة لاسترجاع ملفاتها الأصلية")
        if not folder:
            return
        if not find_backups(folder):
            mb.showinfo(APP_NAME, "لا توجد نسخة احتياطية في هذا المجلد.")
            return
        if not mb.askyesno(APP_NAME, "استرجاع ملفات اللعبة الأصلية (الإنجليزية)؟\nستبقى ترجماتك محفوظة لاستخدامها لاحقاً."):
            return
        n = restore_original(folder)
        status.set(_disp("↩ استُرجع %d ملف أصلي." % n))
        mb.showinfo(APP_NAME, "تم استرجاع %d ملف أصلي." % n)
    restore_btn.configure(command=do_restore)

    def do_apply():
        proj, info = state["proj"], state["info"]
        if not proj.files:
            mb.showinfo(APP_NAME, "اضغط «عرّب لعبة الآن» أولاً.")
            return
        if info and info.get("engine") == "renpy":
            run_bg(lambda: (renpy_install(info, proj.memory, log), q.put(("info", "تم حفظ التعديلات على اللعبة."))))
        elif proj.in_place() and info:
            mode = ENGINE_PRESETS[info["engine"]][1] or mode_key()
            run_bg(lambda: (finish_in_place(info, proj, mode, wrap_var.get(), strip_var.get(), log),
                            q.put(("status", "✔ حُفظت تعديلاتك على اللعبة.")), q.put(("info", "تم حفظ التعديلات على اللعبة."))))
        else:
            out = filedialog.askdirectory(title="اختر مجلد الإخراج")
            if out:
                m = mode_key()
                run_bg(lambda: log("تم تصدير %d ملف إلى %s" % (proj.export(out, m, wrap_var.get(), strip_var.get(), log=log), out)))
    apply_btn.configure(command=do_apply)

    def edit(_=None):
        sel = tree.focus()
        if not sel:
            return
        proj = state["proj"]
        src = proj.sources()[int(sel)]
        w = tk.Toplevel(root)
        w.title(_disp("تعديل الترجمة"))
        w.geometry("720x400")
        L(w, "النص الأصلي:").pack(anchor="e", padx=10, pady=(8, 0))
        a = tk.Text(w, height=5, wrap="word")
        a.insert("1.0", src)
        a.config(state="disabled")
        a.pack(fill="x", padx=10)
        L(w, "الترجمة العربية:").pack(anchor="e", padx=10, pady=(8, 0))
        b = tk.Text(w, height=7, wrap="word")
        b.insert("1.0", proj.memory.get(src, ""))
        b.pack(fill="both", expand=True, padx=10)
        b.focus_set()
        if IS_LINUX:
            L(w, "ملاحظة: الحروف قد تظهر منفصلة أثناء الكتابة هنا على Linux فقط، وستظهر سليمة في اللعبة.").pack(pady=2)

        def save():
            v = b.get("1.0", "end-1c")
            _, toks = protect(src)
            miss = [t for t in toks if t not in v]
            if miss and not mb.askyesno(APP_NAME, "هذه الوسوم غير موجودة في الترجمة:\n%s\nحفظ رغم ذلك؟" % " ".join(miss)):
                return
            if v.strip():
                proj.memory[src] = v
            else:
                proj.memory.pop(src, None)
            w.destroy()
            refresh()
        bf = ttk.Frame(w)
        bf.pack(fill="x", pady=8)
        ttk.Button(bf, text=_disp("حفظ"), command=save).pack(side="right", padx=10)
        ttk.Button(bf, text=_disp("إلغاء"), command=w.destroy).pack(side="right")

        def retr():
            if need_key():
                return
            try:
                res, errs = translator().translate([src])
                if res.get(src):
                    b.delete("1.0", "end")
                    b.insert("1.0", res[src])
                else:
                    mb.showwarning(APP_NAME, errs[0][1] if errs else "تعذرت الترجمة")
            except Exception as e:  # noqa
                mb.showwarning(APP_NAME, str(e))
        ttk.Button(bf, text=_disp("🌐 ترجمة آلية لهذا السطر"), command=retr).pack(side="left", padx=10)
    tree.bind("<Double-1>", edit)
    tree.bind("<Return>", edit)

    # ---- أدوات يدوية في الإعدادات المتقدمة ----
    def open_files():
        ps = filedialog.askopenfilenames(title="اختر ملفات النصوص", filetypes=[
            ("ملفات مدعومة", " ".join("*" + e for e in sorted(SUPPORTED_EXT))), ("الكل", "*.*")])
        if ps:
            state["info"] = None
            if state["proj"].in_place():
                state["proj"] = Project()
            run_bg(lambda: state["proj"].add(list(ps), log))

    def translate_sel():
        if need_key():
            return
        proj = state["proj"]
        srcs = proj.sources()
        todo = [srcs[int(i)] for i in tree.selection()] or None
        run_bg(lambda: (lambda r: log("تُرجم %d، أخطاء %d" % r))(translate_missing(proj, todo)))

    def exp_csv():
        p = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if p:
            state["proj"].export_csv(p)
            log("صُدِّرت النصوص إلى " + p)

    def imp_csv():
        p = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if p:
            log("استُورد %d ترجمة" % state["proj"].import_csv(p))
            refresh()

    def test_text():
        w = tk.Toplevel(root)
        w.title(_disp("تجربة المعالجة"))
        w.geometry("640x300")
        i = tk.Text(w, height=5)
        i.insert("1.0", "مرحباً {0}! لديك <color=red>3</color> رسائل جديدة.")
        i.pack(fill="x", padx=8, pady=4)
        o = tk.Text(w, height=5)
        o.pack(fill="x", padx=8, pady=4)

        def go():
            o.delete("1.0", "end")
            o.insert("1.0", arabize(i.get("1.0", "end-1c"), mode_key(), wrap_var.get(), strip_var.get()))
            root.clipboard_clear()
            root.clipboard_append(o.get("1.0", "end-1c"))
        ttk.Button(w, text=_disp("معالجة ونسخ"), command=go).pack(pady=4)

    for text, cmd in [("فتح ملفات يدوياً", open_files), ("ترجمة المحدد / الناقص", translate_sel),
                      ("تصدير CSV", exp_csv), ("استيراد CSV", imp_csv), ("تجربة نص", test_text)]:
        ttk.Button(tools, text=_disp(text), command=cmd).pack(side="right", padx=3)

    def on_close():
        stop_evt.set()
        try:
            live.stop()
        except Exception:  # noqa
            pass
        c = {k: v.get() for k, v in V.items() if k != "filter"}
        c.update(wrap=wrap_var.get(), strip=strip_var.get(), notes=notes.get("1.0", "end-1c"))
        # نفس الحفظ الذري بصلاحيات 0600 الذي تستخدمه الواجهة الحديثة، ومع بقية الإعدادات كما هي
        # (كان يكتب مفاتيح هذه النافذة وحدها فوق الملف، فتضيع إعدادات الواجهة الحديثة ومفاتيحها)
        save_cfg({**cfg, **c}, cfg_path)
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)
    live_count = [0]

    def live_event(kind, text):
        if kind == "ok":
            live_count[0] += 1
            q.put(("status", "🎮 الترجمة المباشرة تعمل — عُرّب %d نص من اللعبة حتى الآن" % live_count[0]))
        else:
            log("ترجمة مباشرة: " + text)
    live = LiveServer(translator, lambda: wrap_var.get(), live_event)
    threading.Thread(target=ue_live_loop, args=(live,), daemon=True).start()
    if live.start():
        log("خادم الترجمة المباشرة يعمل (Unity و Godot و Unreal) على المنفذ %d" % LIVE_PORT)
    log("أهلاً! اضغط «عرّب لعبة الآن» واختر مجلد اللعبة.")
    refresh()
    pump()
    root.mainloop()
    return 0


