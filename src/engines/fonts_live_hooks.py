# @arabizer-part indent=0
# ---------------- RPG Maker: خط عربي ----------------
def install_rpgmaker_font(data_dir, root, log=print):
    import shutil
    base = os.path.dirname(data_dir)  # www (MV) أو مجلد اللعبة (MZ)
    try:
        font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
    except Exception as e:  # noqa
        log("تعذر تحميل الخط العربي (سيُستخدم خط النظام): %s" % e)
        install_mz_no_autortl(base, root, log)
        return
    fdir = os.path.join(base, "fonts")
    os.makedirs(fdir, exist_ok=True)
    dst = os.path.join(fdir, ARABIC_FONT_NAME)
    if not os.path.exists(dst):
        shutil.copy2(font, dst)
        _record_installed(root, [os.path.relpath(dst, root)])
    face = ('\n/* Arabizer */\n@font-face { font-family: %s; src: url("%s"); unicode-range: ' + AR_RANGES + '; }\n')
    targets = [(os.path.join(fdir, "gamefont.css"), "GameFont", ARABIC_FONT_NAME),  # MV
               (os.path.join(base, "css", "game.css"), '"rmmz-mainfont"', "../fonts/" + ARABIC_FONT_NAME)]  # MZ
    for css, fam, url in targets:
        if os.path.exists(css):
            t = open(css, encoding="utf-8", errors="replace").read()
            if "Arabizer" not in t:
                _backup_once(root, css)
                # الخط العربي يُضاف لكل خطوط اللعبة المعرّفة (لا الخط الرئيسي فقط) فلا تظهر مربعات
                fams = [fam] + [f_ for f_ in re.findall(r"font-family\s*:\s*([^;}{]+?)\s*;", t)
                                if f_.strip().strip("'\"").lower() not in (fam.strip('"').lower(), "inherit")]
                seen_ = []
                for f_ in fams:
                    if f_ not in seen_:
                        seen_.append(f_)
                with open(css, "a", encoding="utf-8") as f:
                    for f_ in seen_:
                        f.write(face % (f_, url))
                log("أُضيف الخط العربي إلى " + os.path.basename(css))
    install_mz_no_autortl(base, root, log)


MZ_NO_RTL_JS = """// أضافه معرّب الألعاب: النص العربي مُجهَّز مسبقاً بالاتجاه الصحيح،
// فنوقف العكس التلقائي في RPG Maker MZ حتى لا يُعكس مرتين.
(function () {
    if (typeof Utils !== "undefined") {
        Utils.containsArabic = function () { return false; };
    }
})();
"""


def install_mz_no_autortl(base, root, log=print):
    """RPG Maker MZ يعكس النص العربي تلقائياً؛ نوقف ذلك لأن نصوصنا مجهزة مسبقاً."""
    js = os.path.join(base, "js")
    pj = os.path.join(js, "plugins.js")
    if not (os.path.isfile(os.path.join(js, "rmmz_core.js")) and os.path.isfile(pj)):
        return False
    plug = os.path.join(js, "plugins", "Arabizer_NoAutoRTL.js")
    try:
        os.makedirs(os.path.dirname(plug), exist_ok=True)
        new_file = not os.path.exists(plug)
        with open(plug, "w", encoding="utf-8") as f:
            f.write(MZ_NO_RTL_JS)
        if new_file:
            _record_installed(root, [os.path.relpath(plug, root)])
        t = open(pj, encoding="utf-8", errors="replace").read()
        if "Arabizer_NoAutoRTL" not in t:
            m = re.search(r"\$plugins\s*=\s*\[", t)
            if not m:
                return False
            _backup_once(root, pj)
            entry = '\n{"name":"Arabizer_NoAutoRTL","status":true,"description":"Arabizer","parameters":{}},'
            t = t[:m.end()] + entry + t[m.end():]
            with open(pj, "w", encoding="utf-8") as f:
                f.write(t)
            log("أُوقف العكس التلقائي للعربية في RPG Maker MZ")
        return True
    except OSError as e:
        log("تعذر تجهيز اتجاه النص في MZ: %s" % e)
        return False


RPGM_LIVE_JS = r"""// Arabizer_Live.js — أضافه معرّب الألعاب: ترجمة حية للنصوص التي لم تُترجم في ملفات اللعبة
// (نصوص الإضافات والقوائم المكتوبة داخل الكود). يعمل فقط وبرنامج المعرّب مفتوح، ويُتجاهل بهدوء غير ذلك.
(function () {
    var PORT = __PORT__, MODE = "__MODE__", WRAP = __WRAP__, NAMES = __NAMES__;
    var cache = {}, pending = {}, dirty = false, lastFail = 0;
    var AR = /[؀-ۿﭐ-﷿ﹰ-﻿]/;
    // كلمة لاتينية أو أي حرف ياباني/صيني/كوري: نصوص إضافات اللعبة اليابانية كانت تُترك لأنها بلا حروف لاتينية
    // (تقرير Miyuki-san: «نصوص تظهر بالياباني لم تترجم»)
    var WORD = /[A-Za-z]{2,}|[\u3040-\u30FF\u3400-\u9FFF\uF900-\uFAFF\uFF66-\uFF9F\uAC00-\uD7AF]/;
    var CJK = /[\u3040-\u30FF\u3400-\u9FFF\uF900-\uFAFF\uFF66-\uFF9F\uAC00-\uD7AF]/;
    function bare(s) {
        return s.replace(/\\[A-Za-z]+\d*\[[^\]]*\]|\\[A-Za-z]+\d*<[^>]*>|\\[{}\\.|!><^$G]|\\[A-Za-z]{1,3}/g, " ");
    }
    function want(s) {
        return typeof s === "string" && s.length > 1 && s.length < 3000 && !AR.test(s) && WORD.test(bare(s))
            && !/^[\w\-\/\.]+\.(png|ogg|m4a|json|js|webm)$/i.test(s);
    }
    function up() { return Date.now() - lastFail > 30000; }
    function url(s, wait) {
        return "http://127.0.0.1:" + PORT + "/?mode=" + MODE + "&wrap=" + WRAP + "&wait=" + wait +
            "&text=" + encodeURIComponent(s);
    }
    function getSync(s) {
        try {
            var x = new XMLHttpRequest();
            // انتظار قصير: الطلب يوقف اللعبة كلها (Futa Concoction: «تأخير شديد من نص لنص» والتعريب لم يكتمل)؛
            // إن لم تجهز الترجمة تُعرض الجملة كما هي وتُترجم في الخلفية للمرة القادمة
            x.open("GET", url(s, 3), false);
            x.send();
            if (x.status === 200 && x.responseText) { return x.responseText; }
        } catch (e) { lastFail = Date.now(); }
        return null;
    }
    function getAsync(s) {
        if (pending[s]) { return; }
        pending[s] = 1;
        try {
            var x = new XMLHttpRequest();
            x.open("GET", url(s, 60), true);
            x.timeout = 65000;
            x.onload = function () {
                if (x.status === 200 && x.responseText) { cache[s] = x.responseText; dirty = true; }
                delete pending[s];
            };
            x.onerror = x.ontimeout = function () { delete pending[s]; lastFail = Date.now(); };
            x.send();
        } catch (e) { delete pending[s]; }
    }
    function tr(s, sync) {
        if (!want(s)) { return s; }
        if (cache[s]) { return cache[s]; }
        if (!up()) { return s; }
        if (sync) {
            var r = getSync(s);
            if (r) { cache[s] = r; return r; }
            getAsync(s);
            return s;
        }
        getAsync(s);
        return s;
    }
    window.Arabizer_tr = tr;

    // النص العربي مُجهّز مسبقاً بالاتجاه الصحيح: نوقف العكس التلقائي في MZ
    if (typeof Utils !== "undefined" && Utils.containsArabic) {
        Utils.containsArabic = function () { return false; };
    }

    // F8: «هذه الجملة غلط» — تُحفظ الرسالة الحالية للمراجعة في معرّب الألعاب
    var lastMsg = null;
    if (typeof document !== "undefined") {
        document.addEventListener("keydown", function (ev) {
            if (ev.keyCode !== 119 || !lastMsg) return;
            try {
                var fs = require("fs"), path = require("path");
                var base = path.dirname(process.mainModule.filename);
                fs.appendFileSync(path.join(base, "arabizer_flags.txt"), JSON.stringify(lastMsg) + "\n");
                if (typeof SoundManager !== "undefined") SoundManager.playOk();
            } catch (e) {}
        });
    }
    // أسماء الممثلين: ملف الحفظ يحمل الاسم الإنجليزي من قبل التعريب (\\n[7] يظهر «Sis»)، فنعرضه بالعربي
    if (typeof Game_Actor !== "undefined") {
        var _aname = Game_Actor.prototype.name;
        Game_Actor.prototype.name = function () {
            var n = _aname.apply(this, arguments);
            try {
                if (typeof n === "string" && n && !AR.test(n)) {
                    if (NAMES.hasOwnProperty(n)) { return NAMES[n]; }
                }
            } catch (e) {}
            return n;
        };
    }
    // الرسائل: تُترجم الرسالة كاملة (كل أسطرها معاً) قبل عرضها
    if (typeof Window_Message !== "undefined") {
        var _start = Window_Message.prototype.startMessage;
        Window_Message.prototype.startMessage = function () {
            try {
                var t = $gameMessage._texts;
                if (t && t.length) {
                    var whole = t.join("\n");
                    lastMsg = { text: whole };
                    if (want(whole)) {
                        // «[المتحدث]: النص» في لعبة تقرأ الاسم من الرسالة: يُترجم كل منهما وحده ويبقى الاسم في مكانه
                        var sp = Window_Message.prototype.convertNameBox && /^((?:<WordWrap>)?\s*)\[(.*?)\](:\s*)([^]*)$/i.exec(whole);
                        var r = sp && sp[4] ? sp[1] + "[" + (NAMES[sp[2]] || tr(sp[2], true)) + "]" + sp[3] + tr(sp[4], true)
                            : tr(whole, true);
                        if (r !== whole) { $gameMessage._texts = r.split("\n"); lastMsg = { src: whole, text: r }; }
                    }
                }
                if ($gameMessage._speakerName && want($gameMessage._speakerName)) {
                    $gameMessage._speakerName = tr($gameMessage._speakerName, true);
                }
            } catch (e) {}
            return _start.apply(this, arguments);
        };
    }
    // نص مجهّز بترتيب العرض: آخر كلمة فيه هي أولها قراءةً. التقسيم إلى أسطر يأخذ الكلمات من آخر السطر، وإلا انقلب
    // ترتيب الأسطر. يعيد أسطراً كل منها بترتيب العرض ويبدأ بـ LRO، واسم المتحدث «[الاسم]: » يبقى أول النص.
    var SHAPED = /[\uFB50-\uFDFF\uFE70-\uFEFF]/;
    function plain(s) {
        return s.replace(/\u202D/g, "").replace(/[\\\x1b][A-Za-z]+\d*\[[^\]]*\]|[\\\x1b][A-Za-z]+<[^>]*>|<\/?[bi]>|[\\\x1b][{}.|!><^]/g, "");
    }
    function rewrap(win, text, room, size) {
        var m = /^\s*\[.*?\]:\s*/.exec(text), head = m ? m[0] : "";
        var rows = text.slice(head.length).split(/\r?\n|<br>/i), c = win.contents, out = [];
        if (!c || !(room > 80) || /[\\\x1b]C\[/i.test(text)) {  // كلمات ملوّنة: نبقي أسطرها كما كُتبت
            rows[0] = head + rows[0];
            return rows;
        }
        var fs = c.fontSize, ff = c.fontFace;
        c.fontSize = size || win.standardFontSize();
        if (win.standardFontFace) { c.fontFace = win.standardFontFace(); }
        var line = "";
        rows.forEach(function (row) {
            var words = row.replace(/\u202D/g, "").trim().split(/ +/);
            for (var i = words.length - 1; i >= 0; i--) {
                if (!words[i]) { continue; }
                var next = line ? words[i] + " " + line : words[i];
                if (line && c.measureTextWidth(plain(next)) > room) { out.push(line); line = words[i]; } else { line = next; }
            }
        });
        if (line || !out.length) { out.push(line); }
        c.fontSize = fs;
        c.fontFace = ff;
        out = out.map(function (s) { return "\u202D" + s; });
        out[0] = head + out[0];
        return out;
    }
    if (typeof Window_Base !== "undefined" && Window_Base.prototype.checkWordWrap) {
        var _cww = Window_Base.prototype.checkWordWrap;  // هذه الإضافات تعيد تشغيل اللف كل لحظة: لا لف للعربي المقسّم
        Window_Base.prototype.checkWordWrap = function (ts) {
            return ts && SHAPED.test(String(ts.text)) ? false : _cww.apply(this, arguments);
        };
    }
    if (typeof Window_LAMB_Typewriter !== "undefined") {
        var _gl = Window_LAMB_Typewriter.prototype.getLines;
        Window_LAMB_Typewriter.prototype.getLines = function (text) {
            if (!SHAPED.test(String(text))) { return _gl.apply(this, arguments); }
            return rewrap(this, String(text).replace(/<WordWrap>/gi, ""), this._maxLineWidth);
        };
    }
    if (typeof Window_ChoiceList !== "undefined" && Window_ChoiceList.prototype.getChoiceLines) {
        var _gcl = Window_ChoiceList.prototype.getChoiceLines;
        Window_ChoiceList.prototype.getChoiceLines = function (text) {
            if (!SHAPED.test(String(text)) || !this.maxChoiceWidth) { return _gcl.apply(this, arguments); }
            return rewrap(this, String(text).replace(/^\{[^}]+\}\s*/, ""), this.maxChoiceWidth() - 24);
        };
    }
    // خيار عربي أعرض من نافذته يُصغَّر خطه ليبقى في سطره (كان يُقسم سطرين فوق الخيار الذي بعده — تقرير Natsumi)
    if (typeof Window_ChoiceList !== "undefined" && Window_ChoiceList.prototype.drawItem
            && !Window_ChoiceList.prototype.getChoiceLines) {
        var _cdi = Window_ChoiceList.prototype.drawItem;
        Window_ChoiceList.prototype.drawItem = function (index) {
            var k = 1;
            try {
                var text = this.commandName(index);
                if (AR.test(text) && text.indexOf("\n") < 0) {
                    var room = (this.itemLineRect ? this.itemLineRect(index) : this.itemRectForText(index)).width;
                    var need = this.textSizeEx ? this.textSizeEx(text).width : this.textWidthEx(text);
                    if (room > 0 && need > room) { k = Math.max(0.5, room / need); }
                }
            } catch (e) { k = 1; }
            if (k === 1) { return _cdi.apply(this, arguments); }
            var reset = this.resetFontSettings;
            this.resetFontSettings = function () {
                reset.apply(this, arguments);
                this.contents.fontSize = Math.floor(this.contents.fontSize * k);
            };
            try { return _cdi.apply(this, arguments); } finally { delete this.resetFontSettings; }
        };
    }
    // إضافات الرسائل (Yanfly Message Core) تدمج أسطر الرسالة حين يكون «التفاف الكلمات» مفعلاً ثم تعيد تقسيمها،
    // فيختلط ترتيب الجمل العربية المجهّزة سطراً سطراً. نوقفه للنص العربي فقط (أسطره مقسّمة مسبقاً).
    if (typeof Window_Base !== "undefined" && Window_Base.prototype.setWordWrap) {
        var _sww = Window_Base.prototype.setWordWrap;
        Window_Base.prototype.setWordWrap = function (text) {
            if (/[\uFB50-\uFDFF\uFE70-\uFEFF]/.test(String(text))) {
                var tagged = /<WordWrap>/i.test(String(text));
                text = String(text).replace(/<(?:WordWrap)>/gi, "");
                // إضافة تحذف فواصل الأسطر دائماً ثم تعيد اللف (LAMB في Demonheart: Hunters): نقسّم بعرض الصندوق ونكتب <br>
                if (_sww.call(this, "a\nb").indexOf("\n") < 0) {
                    var isMsg = typeof Window_Message !== "undefined" && this instanceof Window_Message;
                    if (isMsg || tagged) {
                        var room = this.contents ? this.contents.width : this.width;
                        room -= Math.round(1.5 * this.textPadding()) + (isMsg && this.newLineX ? this.newLineX() : 0);
                        text = rewrap(this, text, room).join("<br>");
                    } else {
                        text = text.replace(/[\r\n]+/g, "<br>");
                    }
                }
                var r = _sww.call(this, text);
                this._wordWrap = false;
                return r;
            }
            return _sww.apply(this, arguments);
        };
    }
    // الخيارات
    if (typeof Game_Message !== "undefined") {
        var _setChoices = Game_Message.prototype.setChoices;
        Game_Message.prototype.setChoices = function (choices) {
            try {
                if (choices && choices.map) {
                    arguments[0] = choices.map(function (c) { return tr(c, true); });
                }
            } catch (e) {}
            return _setChoices.apply(this, arguments);
        };
    }
    // كل نص يُرسم (القوائم ونصوص الإضافات): يُترجم في الخلفية ثم تُحدَّث النوافذ
    if (typeof Bitmap !== "undefined") {
        var _draw = Bitmap.prototype.drawText;
        var PF = /[\uFB50-\uFDFF\uFE70-\uFEFF]/, MARK = "";
        // RPG Maker MV يرسم الرسالة حرفاً حرفاً، فيُرسم التنوين والشدة وحدهما فوق الحرف التالي («عاًما»): يُرسمان مع حرفهما
        if (typeof Window_Base !== "undefined" && Window_Base.prototype.processNormalCharacter && !Window_Base.prototype.flushTextState) {
            var _pnc = Window_Base.prototype.processNormalCharacter;
            Window_Base.prototype.processNormalCharacter = function (ts) {
                var m = ts && typeof ts.text === "string" ? /^[\uFB50-\uFDFF\uFE70-\uFEFF]([\u064B-\u065F\u0670]+)/.exec(ts.text.substr(ts.index, 8)) : null;
                if (!m) { return _pnc.apply(this, arguments); }
                ts.text = ts.text.slice(0, ts.index + 1) + ts.text.slice(ts.index + m[0].length);
                MARK = m[1];
                try { return _pnc.apply(this, arguments); } finally { MARK = ""; }
            };
        }
        Bitmap.prototype.drawText = function (text) {
            if (MARK && typeof text === "string" && text.length === 1) { arguments[0] = text + MARK; }
            if (typeof text === "string" && text.length > 1) { arguments[0] = tr(text, false); }
            // العربي مجهّز مسبقاً بترتيب العرض ويبدأ كل سطر بـ LRO. إضافات الرسائل التي تعيد لفّ الأسطر
            // (VisuMZ MessageCore في Futa Concoction) تبدأ سطراً جديداً بلا LRO فيقلبه المتصفح ثانية: نضيفه لكل جزء يُرسم
            var t = arguments[0];
            if (typeof t === "string" && t.charAt(0) !== "\u202D" && PF.test(t)) { arguments[0] = "\u202D" + t; }
            return _draw.apply(this, arguments);
        };
    }
    // إضافات ترسم على اللوحة مباشرة (الألعاب المصغّرة وواجهاتها): نترجم النص الياباني/الصيني فقط هنا،
    // فاللاتيني يمر عبر Bitmap.drawText أعلاه، ونص الرسالة الذي يُرسم حرفاً حرفاً لا يُرسل للترجمة
    if (typeof CanvasRenderingContext2D !== "undefined") {
        ["fillText", "strokeText", "measureText"].forEach(function (fn) {
            var orig = CanvasRenderingContext2D.prototype[fn];
            CanvasRenderingContext2D.prototype[fn] = function (text) {
                if (typeof text === "string" && text.length > 1 && CJK.test(text)) {
                    var t = tr(text, false);
                    if (t !== text) {
                        arguments[0] = t.charAt(0) === "\u202D" || !PF.test(t) ? t : "\u202D" + t;
                    }
                }
                return orig.apply(this, arguments);
            };
        });
    }
    if (typeof Window_Base !== "undefined") {
        var _dte = Window_Base.prototype.drawTextEx;
        Window_Base.prototype.drawTextEx = function (text) {
            if (typeof text === "string") { arguments[0] = tr(text, false); }
            return _dte.apply(this, arguments);
        };
    }
    setInterval(function () {
        if (!dirty) { return; }
        dirty = false;
        try {
            var sc = SceneManager._scene;
            var layer = sc && sc._windowLayer;
            (layer ? layer.children : []).forEach(function (w) {
                if (w && w.refresh && !(typeof Window_Message !== "undefined" && w instanceof Window_Message)) {
                    try { w.refresh(); } catch (e) {}
                }
            });
        } catch (e) {}
    }, 400);
})();
"""


def rpgm_live_names(root, mode):
    """أسماء الشخصيات {بالإنجليزي: بالعربي مجهّزاً للعرض} لإضافة الترجمة الحية (أسماء ملفات الحفظ القديمة)."""
    out = {}
    try:
        pairs = list(names_load(root))
        pairs += [(w, kin_ar(w)) for w in actor_words(root).values()]  # Sister الافتراضية في ملف الحفظ
        for a, b in pairs:
            if a and b and not has_arabic(a) and has_arabic(b) and a not in out:
                out[a] = arabize(b, mode)
    except Exception:  # noqa
        pass
    return out


def install_rpgm_live(base, root, mode, wrap, log=print):
    """يضيف إضافة الترجمة الحية آخر قائمة إضافات RPG Maker MV/MZ."""
    js = os.path.join(base, "js")
    pj = os.path.join(js, "plugins.js")
    if not os.path.isfile(pj):
        return False
    plug = os.path.join(js, "plugins", "Arabizer_Live.js")
    try:
        os.makedirs(os.path.dirname(plug), exist_ok=True)
        new_file = not os.path.exists(plug)
        code = (RPGM_LIVE_JS.replace("__PORT__", str(LIVE_PORT)).replace("__MODE__", mode or "reshape_reverse_lro")
                .replace("__WRAP__", str(int(wrap or 0)))
                .replace("__NAMES__", json.dumps(rpgm_live_names(root, mode or "reshape_reverse_lro"), ensure_ascii=False)))
        with open(plug, "w", encoding="utf-8") as f:
            f.write(code)
        if new_file:
            _record_installed(root, [os.path.relpath(plug, root)])
        t = open(pj, encoding="utf-8", errors="replace").read()
        if "Arabizer_Live" not in t:
            end = t.rfind("]")
            if end < 0 or not re.search(r"\$plugins\s*=\s*\[", t):
                return False
            _backup_once(root, pj)
            before = t[:end].rstrip()
            sep = "" if before.endswith("[") else ","
            entry = sep + '\n{"name":"Arabizer_Live","status":true,"description":"Arabizer live translation","parameters":{}}\n'
            t = before + entry + t[end:]
            with open(pj, "w", encoding="utf-8") as f:
                f.write(t)
            log("أُضيفت الترجمة الحية لنصوص اللعبة غير المترجمة")
        return True
    except OSError as e:
        log("تعذر إضافة الترجمة الحية: %s" % e)
        return False


# ---------------- Godot 3 / 4: ترجمة احتياطية أثناء اللعب (سكربت autoload يُحقن عبر override.cfg) ----------------
# Godot يقرأ override.cfg من مجلد ملف التشغيل حتى في الألعاب المصدّرة، فنضيف فيه سكربتاً يعمل مع بداية اللعبة
# دون لمس أرشيف ‎.pck‎ (يعمل حتى مع الأرشيفات المشفّرة والنصوص الثنائية). السكربت يلتقط نصوص
# Label / RichTextLabel / Button، ويرسل غير المترجم إلى LiveServer، ويحفظ الترجمات بجانبه.
GODOT_LIVE_SCRIPT = "arabizer_live.gd"
GODOT_LIVE_CACHE = "arabizer_live_ar.json"
GODOT_LIVE_FONT = "arabizer_live_font.ttf"

GODOT4_LIVE_GD = r"""# arabizer_live.gd — أضافه معرّب الألعاب @VER@: ترجمة احتياطية أثناء اللعب للنصوص التي لم تُترجم (Godot 4)
# النص الجديد يُرسل لبرنامج المعرّب (يعمل وهو مفتوح فقط)، والترجمة تُحفظ بجانب هذا الملف فتظهر لاحقاً بدونه.
# للإزالة: «استرجاع الأصل» في البرنامج، أو احذف سطر ArabizerLive من override.cfg بجانب ملف تشغيل اللعبة.
extends Node

const PORT = @PORT@
const MODE = "@MODE@"
const WRAP = @WRAP@
const HERE = "@DIR@"
const CACHE = "@CACHE@"
const FONT = "@FONT@"
const SLOTS = 4
const MODE_KEY = "__arabizer_mode__"

var cache = {}
var pending = {}
var waiting = []
var idle = []
var nodes = {}
var seen = {}
var fail_at = -100000
var dirty = false
var last_save = 0
var font = null
var patched = {}
var re_ar = RegEx.new()
var re_word = RegEx.new()
var re_skip = RegEx.new()


func _ready():
	process_mode = Node.PROCESS_MODE_ALWAYS
	re_ar.compile("[\\x{0600}-\\x{06FF}\\x{FB50}-\\x{FDFF}\\x{FE70}-\\x{FEFF}]")
	re_word.compile("[A-Za-z]{2,}")
	re_skip.compile("^(res|user)://|^[A-Za-z0-9]+([_.][A-Za-z0-9]+)+$|\\.(png|jpe?g|webp|ogg|wav|mp3|tscn|tres|gd|json)$")
	_load()
	if FONT != "" and FileAccess.file_exists(HERE + "/" + FONT):
		var f = FontFile.new()
		if f.load_dynamic_font(HERE + "/" + FONT) == OK:
			font = f
	for i in range(SLOTS):
		var h = HTTPRequest.new()
		h.set("timeout", 65.0)
		add_child(h)
		h.request_completed.connect(_done.bind(h))
		idle.append(h)
	get_tree().node_added.connect(_added)
	_prefill.call_deferred()
	_walk(get_tree().root)
	var t = Timer.new()
	t.wait_time = 0.3
	t.autostart = true
	t.timeout.connect(_tick)
	add_child(t)


func _exit_tree():
	if dirty:
		_save()


func _walk(n):
	_added(n)
	for c in n.get_children():
		_walk(c)


func _added(n):
	if n is Label or n is RichTextLabel or n is Button or n is LinkButton or n is Label3D:
		nodes[n.get_instance_id()] = weakref(n)
		_apply(n)


func _want(s):
	if typeof(s) != TYPE_STRING or s.length() < 2 or s.length() > 3000:
		return false
	if re_ar.search(s) != null or re_word.search(s) == null:
		return false
	return re_skip.search(s.strip_edges()) == null


func _apply(n):
	var id = n.get_instance_id()
	var s = n.text
	if seen.has(id) and seen[id] == s:
		return
	seen[id] = s
	# نص العنصر قد يكون مفتاح ترجمة (MENU_NEW_GAME) واللاعب يرى tr(المفتاح): نترجم ما يظهر فعلاً
	s = _shown(n, s)
	if not _want(s):
		return
	if cache.has(s):
		var t = cache[s]
		if t != s:
			_font(n)
			n.text = t
			seen[id] = t
	else:
		_ask(s)


func _shown(n, s):
	var auto = true
	if n.has_method("can_auto_translate"):
		auto = n.can_auto_translate()
	elif "auto_translate" in n:
		auto = n.auto_translate
	if not auto or typeof(s) != TYPE_STRING or s == "":
		return s
	return str(n.tr(s))


func _prefill():
	# كل نصوص ملف ترجمة اللعبة (الحوارات والقوائم) تُرسل مرة واحدة فتُترجم في الخلفية قبل أن تظهر
	if PORT <= 1 or not TranslationServer.has_method("get_translation_object"):
		return
	var loc = TranslationServer.get_locale()
	var msgs = []
	for lc in [loc, loc.substr(0, 2), "en"]:
		var t = TranslationServer.get_translation_object(lc)
		if t != null and t.has_method("get_translated_message_list"):
			msgs = t.get_translated_message_list()
			if msgs.size() > 0:
				break
	var out = []
	for m in msgs:
		var s = str(m)
		if _want(s) and not cache.has(s):
			out.append(s)
	if out.is_empty():
		return
	var h = HTTPRequest.new()
	h.set("timeout", 30.0)
	add_child(h)
	h.request_completed.connect(func(_r, _c, _hd, _b): h.queue_free())
	h.request("http://127.0.0.1:%d/prefill" % PORT, ["Content-Type: application/json"], HTTPClient.METHOD_POST, JSON.stringify(out))


func _tick():
	var gone = []
	for id in nodes:
		var n = nodes[id].get_ref()
		if n == null:
			gone.append(id)
		elif n.is_inside_tree():
			_apply(n)
	for id in gone:
		nodes.erase(id)
		seen.erase(id)
	while idle.size() > 0 and waiting.size() > 0:
		_send(waiting.pop_front())
	if dirty and Time.get_ticks_msec() - last_save > 3000:
		_save()


func _ask(s):
	if pending.has(s) or Time.get_ticks_msec() - fail_at < 30000:
		return
	pending[s] = true
	waiting.append(s)
	if idle.size() > 0:
		_send(waiting.pop_front())


func _send(s):
	var h = idle.pop_back()
	h.set_meta("src", s)
	var url = "http://127.0.0.1:%d/translate?mode=%s&wrap=%d&wait=60&text=%s" % [PORT, MODE, WRAP, s.uri_encode()]
	if h.request(url) != OK:
		pending.erase(s)
		idle.append(h)


func _done(result, code, _headers, body, h):
	var s = h.get_meta("src")
	idle.append(h)
	pending.erase(s)
	if result == HTTPRequest.RESULT_SUCCESS and code == 200:
		var t = body.get_string_from_utf8()
		if t != "":
			cache[s] = t
			dirty = true
			seen.clear()
	elif result != HTTPRequest.RESULT_SUCCESS:
		fail_at = Time.get_ticks_msec()
		for w in waiting:
			pending.erase(w)
		waiting.clear()


func _font(n):
	if font == null:
		return
	var fonts = []
	if n is Label3D:
		fonts.append(n.font)
	elif n is RichTextLabel:
		for nm in ["normal_font", "bold_font", "italics_font", "bold_italics_font", "mono_font"]:
			fonts.append(n.get_theme_font(nm))
	else:
		fonts.append(n.get_theme_font("font"))
	for f in fonts:
		if f == null or f == font or patched.has(f.get_instance_id()):
			continue
		patched[f.get_instance_id()] = true
		var fb = f.fallbacks
		if not fb.has(font):
			fb.append(font)
			f.fallbacks = fb


func _load():
	var p = HERE + "/" + CACHE
	if not FileAccess.file_exists(p):
		return
	var f = FileAccess.open(p, FileAccess.READ)
	if f == null:
		return
	var d = JSON.parse_string(f.get_as_text())
	if typeof(d) == TYPE_DICTIONARY and str(d.get(MODE_KEY, "")) == MODE + ":" + str(WRAP):
		cache = d


func _save():
	dirty = false
	last_save = Time.get_ticks_msec()
	cache[MODE_KEY] = MODE + ":" + str(WRAP)
	var f = FileAccess.open(HERE + "/" + CACHE, FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify(cache))
		f.close()
"""

GODOT3_LIVE_GD = r"""# arabizer_live.gd — أضافه معرّب الألعاب @VER@: ترجمة احتياطية أثناء اللعب للنصوص التي لم تُترجم (Godot 3)
# النص الجديد يُرسل لبرنامج المعرّب (يعمل وهو مفتوح فقط)، والترجمة تُحفظ بجانب هذا الملف فتظهر لاحقاً بدونه.
# Godot 3 لا يربط الحروف العربية: البرنامج يرسلها مربوطة ومعكوسة، مقسّمة على عرض النص إن كان يلتف.
# للإزالة: «استرجاع الأصل» في البرنامج، أو احذف سطر ArabizerLive من override.cfg بجانب ملف تشغيل اللعبة.
extends Node

const PORT = @PORT@
const MODE = "@MODE@"
const WRAP = @WRAP@
const HERE = "@DIR@"
const CACHE = "@CACHE@"
const FONT = "@FONT@"
const SLOTS = 4
const MODE_KEY = "__arabizer_mode__"

var cache = {}
var pending = {}
var waiting = []
var idle = []
var nodes = {}
var seen = {}
var fail_at = -100000
var dirty = false
var last_save = 0
var fdata = null
var patched = {}
var re_ar = RegEx.new()
var re_word = RegEx.new()
var re_skip = RegEx.new()


func _ready():
	pause_mode = Node.PAUSE_MODE_PROCESS
	re_ar.compile("[\\x{0600}-\\x{06FF}\\x{FB50}-\\x{FDFF}\\x{FE70}-\\x{FEFF}]")
	re_word.compile("[A-Za-z]{2,}")
	re_skip.compile("^(res|user)://|^[A-Za-z0-9]+([_.][A-Za-z0-9]+)+$|\\.(png|jpe?g|webp|ogg|wav|mp3|tscn|tres|gd|json)$")
	_load()
	var chk = File.new()
	if FONT != "" and chk.file_exists(HERE + "/" + FONT):
		fdata = DynamicFontData.new()
		fdata.font_path = HERE + "/" + FONT
	for i in range(SLOTS):
		var h = HTTPRequest.new()
		h.set("timeout", 65)
		add_child(h)
		h.connect("request_completed", self, "_done", [h])
		idle.append(h)
	get_tree().connect("node_added", self, "_added")
	_walk(get_tree().root)
	var t = Timer.new()
	t.wait_time = 0.3
	t.autostart = true
	t.connect("timeout", self, "_tick")
	add_child(t)


func _exit_tree():
	if dirty:
		_save()


func _walk(n):
	_added(n)
	for c in n.get_children():
		_walk(c)


func _added(n):
	if n is Label or n is RichTextLabel or n is Button or n is LinkButton:
		nodes[n.get_instance_id()] = weakref(n)
		_apply(n)


func _want(s):
	if typeof(s) != TYPE_STRING or s.length() < 2 or s.length() > 3000:
		return false
	if re_ar.search(s) != null or re_word.search(s) == null:
		return false
	return re_skip.search(s.strip_edges()) == null


func _txt(n):
	if n is RichTextLabel and n.bbcode_enabled:
		return n.bbcode_text
	return n.text


func _put(n, t):
	if n is RichTextLabel and n.bbcode_enabled:
		n.bbcode_text = t
	else:
		n.text = t


func _wrap(n):
	if WRAP != 0:
		return WRAP
	if not (n is RichTextLabel or (n is Label and n.autowrap)):
		return 0
	if n.rect_size.x < 60:
		return 0
	var f = n.get_font("normal_font" if n is RichTextLabel else "font")
	var hgt = 16.0
	if f != null:
		hgt = max(8.0, f.get_height())
	return int(clamp(n.rect_size.x / (hgt * 0.5), 12, 200))


func _apply(n):
	var id = n.get_instance_id()
	var s = _txt(n)
	if seen.has(id) and seen[id] == s:
		return
	seen[id] = s
	if not _want(s):
		return
	var w = _wrap(n)
	var key = s if w == 0 else s + "|w" + str(w)
	if cache.has(key):
		var t = cache[key]
		if t != s:
			_font(n)
			_put(n, t)
			seen[id] = t
	else:
		_ask(key, s, w)


func _tick():
	var gone = []
	for id in nodes:
		var n = nodes[id].get_ref()
		if n == null:
			gone.append(id)
		elif n.is_inside_tree():
			_apply(n)
	for id in gone:
		nodes.erase(id)
		seen.erase(id)
	while idle.size() > 0 and waiting.size() > 0:
		_send(waiting.pop_front())
	if dirty and OS.get_ticks_msec() - last_save > 3000:
		_save()


func _ask(key, s, w):
	if pending.has(key) or OS.get_ticks_msec() - fail_at < 30000:
		return
	pending[key] = true
	waiting.append([key, s, w])
	if idle.size() > 0:
		_send(waiting.pop_front())


func _send(job):
	var h = idle.pop_back()
	h.set_meta("key", job[0])
	var url = "http://127.0.0.1:%d/translate?mode=%s&wrap=%d&wait=60&text=%s" % [PORT, MODE, job[2], job[1].percent_encode()]
	if h.request(url) != OK:
		pending.erase(job[0])
		idle.append(h)


func _done(result, code, _headers, body, h):
	var key = h.get_meta("key")
	idle.append(h)
	pending.erase(key)
	if result == HTTPRequest.RESULT_SUCCESS and code == 200:
		var t = body.get_string_from_utf8()
		if t != "":
			cache[key] = t
			dirty = true
			seen.clear()
	elif result != HTTPRequest.RESULT_SUCCESS:
		fail_at = OS.get_ticks_msec()
		for j in waiting:
			pending.erase(j[0])
		waiting.clear()


func _font(n):
	if fdata == null:
		return
	var names = ["font"]
	if n is RichTextLabel:
		names = ["normal_font", "bold_font", "italics_font", "bold_italics_font", "mono_font"]
	for nm in names:
		var f = n.get_font(nm)
		if f == null:
			continue
		var id = f.get_instance_id()
		if not patched.has(id):
			patched[id] = null
			if f is DynamicFont:
				var has = false
				for i in range(f.get_fallback_count()):
					if f.get_fallback(i) == fdata:
						has = true
				if not has:
					f.add_fallback(fdata)
			else:
				var df = DynamicFont.new()
				df.font_data = fdata
				df.size = int(max(10, f.get_height() * 0.8))
				patched[id] = df
		if patched[id] != null:
			n.add_font_override(nm, patched[id])


func _load():
	var f = File.new()
	var p = HERE + "/" + CACHE
	if not f.file_exists(p) or f.open(p, File.READ) != OK:
		return
	var d = parse_json(f.get_as_text())
	f.close()
	if typeof(d) == TYPE_DICTIONARY and str(d.get(MODE_KEY, "")) == MODE + ":" + str(WRAP):
		cache = d


func _save():
	dirty = false
	last_save = OS.get_ticks_msec()
	cache[MODE_KEY] = MODE + ":" + str(WRAP)
	var f = File.new()
	if f.open(HERE + "/" + CACHE, File.WRITE) == OK:
		f.store_string(to_json(cache))
		f.close()
"""


def _godot_major(info):
    """3 أو 4: من رأس الأرشيف، أو من config_version في project.godot (5 = Godot 4)."""
    pj = os.path.join(info.get("root", ""), "project.godot")
    if os.path.isfile(pj):
        try:
            m = re.search(r"^config_version\s*=\s*(\d+)", open(pj, encoding="utf-8", errors="replace").read(), re.M)
            if m:
                return 4 if int(m.group(1)) >= 5 else 3
        except OSError:
            pass
    return 3 if info.get("engine") == "godot3" else 4


def _godot_bins(info):
    """مجلدات ملف تشغيل لعبة Godot (حيث يُقرأ override.cfg): [(المجلد، نسخة ويندوز؟، تطبيق ماك أو None)]."""
    root = info["root"]
    if os.path.isfile(os.path.join(root, "project.godot")):
        return [(root, False, None)]
    pk = info.get("gd_pck") or info.get("pck")
    out = []
    if pk:
        d = os.path.dirname(pk)
        if pk.lower().endswith(".pck"):
            if d.replace("\\", "/").endswith("Contents/Resources"):
                app = os.path.dirname(os.path.dirname(d))
                out.append((os.path.join(os.path.dirname(d), "MacOS"), False, app))
            else:
                stem = os.path.splitext(os.path.basename(pk))[0]
                native = any(os.path.isfile(os.path.join(d, stem + x)) for x in ("", ".x86_64", ".x86_32", ".arm64", ".64"))
                win = os.path.isfile(os.path.join(d, stem + ".exe")) or (
                    not native and any(n.lower().endswith(".exe") for n in os.listdir(d)))
                if win and not native and (lib_get(root) or {}).get("native") is not False and godot_native_plan(d):
                    win = False  # تعمل على الماك/لينكس بمحرك Godot الرسمي (override.cfg بجانب الأرشيف)
                out.append((d, win and not native, None))
        else:  # الأرشيف مدمج في ملف التشغيل (game.exe)
            win = pk.lower().endswith(".exe")
            if win and (lib_get(root) or {}).get("native") is not False and godot_native_plan(d):
                win = False  # تعمل بمحرك Godot الرسمي: مسار الماك/لينكس لا مسار Wine (My Shrine Maiden Sister)
            out.append((d, win, None))
    if not out:
        for n in os.listdir(root):
            if n.endswith(".app") and os.path.isdir(os.path.join(root, n, "Contents", "MacOS")):
                out.append((os.path.join(root, n, "Contents", "MacOS"), False, os.path.join(root, n)))
    return out


def _host_path(p, win):
    """المسار كما تراه اللعبة: نسخ ويندوز على الماك/لينكس (Proton / Wine / CrossOver) ترى ‎/‎ في القرص Z."""
    p = os.path.abspath(p).replace("\\", "/")
    if win and os.name != "nt":
        p = "Z:" + p
    return p


def _godot_override(bin_dir, root, script_path):
    """يضيف سطر ArabizerLive إلى قسم [autoload] في override.cfg (مع حفظ نسخة إن كان للعبة ملف أصلاً)."""
    p = os.path.join(bin_dir, "override.cfg")
    old = ""
    if os.path.isfile(p):
        old = open(p, encoding="utf-8", errors="replace").read()
        if "ArabizerLive=" not in old:
            _backup_once(root, p)
    else:
        _record_installed(root, [os.path.relpath(p, root)])
    lines = [ln for ln in old.splitlines() if not ln.startswith("ArabizerLive=")]
    sec = next((i for i, ln in enumerate(lines) if ln.strip() == "[autoload]"), None)
    if sec is None:
        lines += ([""] if lines else []) + ["[autoload]"]
        sec = len(lines) - 1
    lines.insert(sec + 1, 'ArabizerLive="*%s"' % script_path.replace('"', '\\"'))
    _write_text(p, "\n".join(lines).strip("\n") + "\n")


def _mac_reseal(app, log=print):
    """أضفنا ملفاً داخل تطبيق ماك: نعيد توقيعه محلياً إن لم يعد توقيعه سليماً (Steam «تحقق من الملفات» يعيده)."""
    import subprocess
    if sys.platform != "darwin" or not app or not os.path.isdir(app):
        return
    try:
        if subprocess.run(["codesign", "--verify", app], capture_output=True, timeout=60).returncode == 0:
            return
        subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], capture_output=True, timeout=300)
        subprocess.run(["xattr", "-dr", "com.apple.quarantine", app], capture_output=True, timeout=60)
    except Exception as ex:  # noqa
        log("تعذر إعادة توقيع التطبيق: %s" % ex)


def install_godot_live(info, log=print):
    """يثبّت الترجمة الاحتياطية أثناء اللعب في لعبة Godot 3/4. يعيد True إن نجح."""
    root = info["root"]
    bins = _godot_bins(info)
    if not bins:
        log("Godot: لم أجد ملف تشغيل اللعبة لإضافة الترجمة أثناء اللعب")
        return False
    major = _godot_major(info)
    win = any(w for _, w, _ in bins)
    e = lib_get(root) or {}
    mode = e.get("ar_mode") if e.get("ar_mode") in MODES else ("reshape_reverse" if major == 3 else "none")
    wrap = 0
    if major == 3:
        try:
            wrap = int(e.get("wrap") or 0)
        except (TypeError, ValueError):
            wrap = 0
        wrap = wrap if wrap >= 12 else 0  # 0 = يُحسب من عرض كل نص داخل اللعبة
    import shutil
    font = ""
    try:
        src = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
        dst = os.path.join(root, GODOT_LIVE_FONT)
        if not (os.path.isfile(dst) and os.path.getsize(dst) == os.path.getsize(src)):
            shutil.copyfile(src, dst)
        font = GODOT_LIVE_FONT
    except Exception as ex:  # noqa
        log("تعذر تجهيز الخط العربي للعبة (%s) — سيُستخدم خط النظام إن وُجد" % ex)
    port = LIVE_PORT if live_tr_on(root) else 1
    code = ((GODOT3_LIVE_GD if major == 3 else GODOT4_LIVE_GD)
            .replace("@PORT@", str(port)).replace("@MODE@", mode).replace("@WRAP@", str(wrap))
            .replace("@DIR@", _host_path(root, win).replace('"', '\\"')).replace("@CACHE@", GODOT_LIVE_CACHE)
            .replace("@FONT@", font).replace("@VER@", VERSION))
    sp = os.path.join(root, GODOT_LIVE_SCRIPT)
    _write_text(sp, code)
    _record_installed(root, [GODOT_LIVE_SCRIPT, GODOT_LIVE_CACHE] + ([GODOT_LIVE_FONT] if font else []))
    for d, w, app in bins:
        try:
            _godot_override(d, root, _host_path(sp, w))
            _mac_reseal(app, log)
        except OSError as ex:
            log("تعذر كتابة override.cfg في %s: %s" % (d, ex))
            return False
    log("Godot %d: أُضيفت الترجمة الاحتياطية أثناء اللعب (override.cfg + %s)" % (major, GODOT_LIVE_SCRIPT))
    return True


# ---------------- Unreal: ترجمة احتياطية أثناء اللعب عبر UE4SS (Lua) ----------------
# Lua داخل UE4SS بلا شبكة، فالتواصل بملفين داخل مجلد الإضافة: اللعبة تكتب النص الجديد في missing.txt،
# والبرنامج (وهو مفتوح) يترجمه عبر LiveServer نفسه ويكتبه في ar.tsv، واللعبة تقرأه وتعرضه.
# يعمل مع نسخ ويندوز من اللعبة: على ويندوز مباشرة، وعلى Steam Deck / لينكس عبر Proton، وعلى الماك عبر CrossOver / Wine.
UE4SS_URL = "https://github.com/UE4SS-RE/RE-UE4SS/releases/download/v3.0.1/UE4SS_v3.0.1.zip"
UE4SS_ZIP = "UE4SS_v3.0.1.zip"
UE_LIVE_MOD = "ArabizerLive"

UE_LIVE_LUA = r"""-- ArabizerLive — أضافه معرّب الألعاب @VER@: ترجمة احتياطية أثناء اللعب للنصوص التي لم تُترجم (Unreal عبر UE4SS)
-- النص الجديد يُكتب في missing.txt، وبرنامج المعرّب (وهو مفتوح) يترجمه ويكتبه في ar.tsv،
-- وما في ar.tsv يظهر دائماً حتى بدون البرنامج. للإزالة: «استرجاع الأصل» في البرنامج.
local PORT = @PORT@ -- 1 = الترجمة الجديدة موقوفة من قائمة اللعبة (تبقى المحفوظة)
local DIR = "@DIR@"
do
    local src = (debug and debug.getinfo and debug.getinfo(1, "S").source) or ""
    local s1 = src:gsub("^@", "")
    local d = s1:match("^(.*)[\\/][Ss]cripts[\\/][^\\/]+$")
    if d and d ~= "" then DIR = d end
end
local MISS, TSV = DIR .. "/missing.txt", DIR .. "/ar.tsv"
local cache, asked, seen, nseen, tsvLen = {}, {}, {}, 0, -1
-- \v بين أسطر فقرة واحدة قسمتها اللعبة على عناصر متتالية (انظر units): تُطلب وتُترجم جملةً واحدة
local UNESC = { n = "\n", t = "\t", v = "\v", ["\\"] = "\\" }
local ESC = { ["\\"] = "\\\\", ["\n"] = "\\n", ["\t"] = "\\t", ["\v"] = "\\v", ["\r"] = "" }

local function want(s)
    if type(s) ~= "string" or #s < 2 or #s > 4000 then return false end
    if s:find("[\216-\219][\128-\191]") or s:find("\239[\173-\187][\128-\191]") then return false end
    if not s:find("%a%a") then return false end
    if not s:find("%s") then
        -- معرّف أو اسم ملف (a_b، a/b، x.png). نقطة في آخر الكلمة اختصار («Misc.») يُترجم، إلا القصير جداً
        -- («Lv.»): مكانه في الواجهة ضيق ويبقى كما هو.
        if s:find("[_/\\]") or s:find("%.%w") then return false end
        if s:find("^%a%a?%a?%.$") then return false end
    end
    return true
end

-- ar.tsv يكبر بالترجمة المسبقة إلى آلاف الأسطر: يُقرأ منه ما أُضيف فقط. حين يعيد البرنامج كتابته (المحرر،
-- الإصلاح) يغيّر ar.rev فيُقرأ كله من جديد.
local tsvRev, reloaded = nil, false
local LEAD, LEAD_KEY, starts = 8, 20, {}
local function loadTsv()
    local rev = ""
    local r = io.open(DIR .. "/ar.rev", "rb")
    if r then rev = r:read("*a") or "" r:close() end
    local f = io.open(TSV, "rb")
    if not f then return end
    local n = f:seek("end")
    if n == tsvLen and rev == tsvRev then f:close() return end
    local from = (rev == tsvRev and tsvLen > 0 and n > tsvLen) and tsvLen or 0
    f:seek("set", from)
    local data = f:read("*a") or ""
    f:close()
    local last = data:match(".*()\n") -- سطر لم تكتمل كتابته بعد يُترك للمرة القادمة
    if not last then return end
    tsvLen, tsvRev = from + last, rev
    for line in data:sub(1, last):gmatch("[^\n]+") do
        local a, b = line:match("^(.-)\t(.*)$")
        if a and b then
            a = a:gsub("\\(.)", UNESC)
            if cache[a] == nil and #a >= LEAD_KEY then -- فهرس الجمل ببدايتها (انظر lead)
                local h = a:sub(1, LEAD)
                local l = starts[h]
                if not l then l = {} starts[h] = l end
                l[#l + 1] = a
            end
            cache[a] = b:gsub("\r$", ""):gsub("\\(.)", UNESC)
        end
    end
    seen, nseen, reloaded = {}, 0, true
end

local function ask(s)
    if PORT == 1 or asked[s] then return end
    asked[s] = true
    local f = io.open(MISS, "ab")
    if f then
        f:write((s:gsub("[\\\n\t\r\v]", ESC)) .. "\n")
        f:close()
    end
end

local function trim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
local function known(s) return cache[s] or cache[trim(s)] end
local function tr(s)
    local t = known(s)
    if t then return t end
    ask(trim(s))
    return nil
end
-- الجملة المحفوظة التي s بدايتها، إن لم يكن غيرها. البدايات المحفوظة من قبل (مراحل كتابة الجملة نفسها) ليست غيرها.
local function lead(s)
    local l = #s >= LEAD and s:find("%s") and starts[s:sub(1, LEAD)]
    if not l then return nil end
    local best = nil
    for _, a in ipairs(l) do
        if a:sub(1, #s) == s and cache[a] ~= a then
            if best == nil or a:sub(1, #best) == best then
                best = a
            elseif best:sub(1, #a) ~= a then
                return nil
            end
        end
    end
    return best
end

local function cls(o)
    local ok, v = pcall(function() return o:GetClass():GetFName():ToString() end)
    return ok and v or ""
end
local function num(f)
    local ok, v = pcall(f)
    if ok and type(v) == "number" then return v end
    return nil
end

-- محاذاة العربي في سطر مفتوح الطرف. مربع نص بعرض ثابت مثبّت يساراً، بلا التفاف، يترك النص اللاتيني يمتد يميناً
-- خارجه حتى حد النافذة؛ العربي يُحاذى إلى يمين المربع نفسه فيبدأ من منتصف النافذة ويُقص يساراً إن طال. حد السطر
-- الحقيقي هو SizeBox الذي يحويه: نمدّ المربع إليه (مع هامش مماثل لهامش البداية) فيبدأ العربي من يمين النافذة.
-- لا يُمس إلا نص يملك سطره كله: كل حاوية بينه وبين الحد فيها ابن واحد أو ترصّ أبناءها عمودياً.
local function rowWidth(w)
    local sl = w.Slot
    if not sl or not sl:IsValid() or cls(sl) ~= "CanvasPanelSlot" or sl.bAutoSize ~= false then return nil end
    if w.AutoWrapText ~= false or num(function() return w.Justification end) ~= 0 then return nil end
    local x0, p = 0, w
    for _ = 1, 16 do
        local s = p.Slot
        if s and s:IsValid() then
            if cls(s) == "CanvasPanelSlot" then
                local a = s.LayoutData.Anchors
                if a.Minimum.X ~= 0 or a.Maximum.X ~= 0 or s.LayoutData.Alignment.X ~= 0 then return nil end
                x0 = x0 + s.LayoutData.Offsets.Left
            else
                local ha = num(function() return s.HorizontalAlignment end)
                if ha ~= nil and ha ~= 0 and ha ~= 1 then return nil end
                x0 = x0 + (num(function() return s.Padding.Left end) or 0)
            end
        end
        local q = nil
        pcall(function() q = p:GetParent() end)
        if q and q:IsValid() then
            local n = num(function() return q:GetChildrenCount() end) or 1
            if n > 1 and not cls(q):find("VerticalBox") then return nil end
        else
            pcall(function() q = p:GetOuter():GetOuter() end) -- جذر شجرة واجهة: الواجهة المالكة ثم أبوها
            if not q or not q:IsValid() or not q.Slot then return nil end
        end
        p = q
        local wo = num(function() return p.WidthOverride end)
        if wo and wo > 0 and p.bOverride_WidthOverride == true then return wo - 2 * x0 end
    end
    return nil
end

local widened = {}
local function widen(w, k)
    if widened[k] then return end
    widened[k] = true
    local nw = rowWidth(w)
    if nw then
        local sz = w.Slot:GetSize()
        if nw > sz.X then w.Slot:SetSize({ X = nw, Y = sz.Y }) end
    end
end

-- سطور الفقرة الواحدة. اللعبة تلفّ جملة الحوار على سطرين أو ثلاثة، كل سطر في عنصر نص مستقل هو صف في عمود
-- (VerticalBox). ترجمة كل سطر وحده ترجمة أنصاف جمل. الصفوف المتتالية التي لم تنتهِ جملتها تُجمع وحدة واحدة
-- (أسطرها مفصولة بـ \v)، تُترجم جملةً، ويوزَّع العربي على الصفوف نفسها. صفوف القوائم (كلمة أو جملة تامة في كل
-- صف) تبقى كل صف وحده كما كانت.
local ours, src, rowOf, groups, ndirty = {}, {}, {}, {}, 0
local clock = 0 -- وقت المراجعة الجارية
local HOT_FOR, hot, nhot = 3, {}, 0 -- عناصر تُراجَع كل بضعة أجزاء من الألف (انظر pass)
local function heat(w, k)
    if not hot[k] then nhot = nhot + 1 end
    hot[k] = { w, clock + HOT_FOR }
end

-- اللعبة تكتب الحوار حرفاً حرفاً: كل مرحلة بداية للتي بعدها لا نص مستقل. النص الجديد لا يُطلب إلا بعد أن يثبت، وما يُكتب
-- الآن لا يُترجم (ولو كان محفوظاً: «tel» بداية «tell» وليست «هاتف») حتى يكتمل. الوقفة عند علامة نهاية الجملة أقصر.
local ASK, DONE, PAUSE, TYPED_FOR = 0.15, 0.45, 2, 60
local typing, pend, npend, changed = {}, {}, 0, {}
local passes = 0
-- متى كتبت اللعبة في القطعة نصاً آخر لا بقية ما فيها: صفحة أو رسالة جديدة
local replaced = {}
local function rewrote(k, old, s)
    if old and old ~= "" and s:sub(1, #old) ~= old then replaced[k] = clock end
end
local growth = {} -- الكتابة حرفاً حرفاً: زيادتان صغيرتان متتاليتان. زيادة واحدة قد تكون بنداً آخر («Herb» ثم «Herbs»)
local function grew(k, old, s)
    local g = growth[k]
    if not (old and #s > #old and #s - #old <= 4 and old ~= "" and s:sub(1, #old) == old) then
        growth[k] = nil
        return false
    end
    local n = g and clock - g[2] < 0.5 and g[1] + 1 or 1
    growth[k] = { n, clock }
    return n >= 2
end
local function ended(s)
    local n
    repeat -- علامة الاقتباس بعد اسم («as ‘favourites’») ليست نهاية جملة: ما قبلها يقرر
        n = #s
        s = s:gsub("[%s\"')]+$", "")
        local c3 = s:sub(-3)
        if c3 == "”" or c3 == "’" then s = s:sub(1, -4) end
    until #s == n
    local c, c3 = s:sub(-1), s:sub(-3)
    return c == "." or c == "!" or c == "?" or c == ":" or c3 == "…" or c3 == "♪"
end

-- كيف وضعت اللعبة نصوصها: أول نص من كل ترتيب (سلسلة آبائه) يُكتب في layout.txt قبل أن نغيّره. يدخل تقرير المشكلة،
-- فتُعرف منه المحاذاة التي تتوقعها اللعبة («المقدمة أقرب لليسار») بلا إضافة أخرى. مرة لكل ترتيب، وبحد أقصى، لما يظهر على
-- الشاشة فقط (اللعبة تحمّل قوائم كثيرة مخفية)، وللجمل المقطّعة حصتها.
local shapes, nshapes, walks, LAYOUT = {}, { 0, 0 }, 0, DIR .. "/layout.txt"
do
    local f = io.open(LAYOUT, "wb") -- لكل تشغيل ملفه
    if f then f:close() end
end
local function layout(w, s, kind)
    if nshapes[kind] >= 60 or walks >= 3000 then return end -- لا تأخذ من وقت اللعبة
    walks = walks + 1
    local out, key, p = {}, {}, w
    for d = 1, 14 do
        if d > 1 and not p:IsVisible() then return end
        local c, a = cls(p), {}
        local function add(name, f)
            local v = num(f)
            if v then a[#a + 1] = name .. "=" .. string.format("%g", v) end
        end
        if d == 1 then add("just", function() return p.Justification end) end
        add("w", function() return p:GetDesiredSize().X end)
        add("box", function() return p.WidthOverride end)
        local sl = p.Slot
        if sl and sl:IsValid() then
            local sc = cls(sl)
            a[#a + 1] = sc
            if sc == "CanvasPanelSlot" then
                add("min", function() return sl.LayoutData.Anchors.Minimum.X end)
                add("max", function() return sl.LayoutData.Anchors.Maximum.X end)
                add("align", function() return sl.LayoutData.Alignment.X end)
                add("left", function() return sl.LayoutData.Offsets.Left end)
                add("right", function() return sl.LayoutData.Offsets.Right end)
                a[#a + 1] = "auto=" .. tostring(sl.bAutoSize)
            else
                add("ha", function() return sl.HorizontalAlignment end)
                add("left", function() return sl.Padding.Left end)
                add("right", function() return sl.Padding.Right end)
            end
        end
        local q = nil
        pcall(function() q = p:GetParent() end)
        if q and q:IsValid() then
            local i, n = num(function() return q:GetChildIndex(p) end), num(function() return q:GetChildrenCount() end)
            a[#a + 1] = string.format("%g/%g", i or -1, n or -1)
        else
            q = nil
            pcall(function() q = p:GetOuter():GetOuter() end)
            if q and not q:IsValid() then q = nil end
        end
        out[d], key[d] = c .. "(" .. table.concat(a, " ") .. ")", c
        if not q or c == "" then break end
        p = q
    end
    key = table.concat(key, "<")
    if shapes[key] then return end
    shapes[key], nshapes[kind] = true, nshapes[kind] + 1
    local f = io.open(LAYOUT, "ab")
    if f then
        f:write((s:sub(1, 60):gsub("[\\\n\t\r\v]", ESC)) .. "\t" .. table.concat(out, " < ") .. "\n")
        f:close()
    end
end

local function put(w, k, t)
    if ours[k] == nil and src[k] and src[k] ~= "" then pcall(layout, w, src[k], 1) end
    w:SetText(FText(t))
    ours[k], seen[k] = t, t
    pcall(widen, w, k)
end
-- سطر التفّ وجملته لم تنتهِ: طويل (اللعبة لفّته عند حد المربع؛ بند قائمة من كلمات قليلة ليس كذلك) ولا ينتهي
-- بعلامة نهاية جملة.
local function continues(s)
    s = s:gsub("%s+$", "")
    local _, spaces = s:gsub(" ", "")
    return #s >= 40 and spaces >= 4 and not ended(s)
end
-- مكان العنصر في عموده: { العمود، الصف، السطر المقطّع إن كان النص قطعة منه }، وإلا false. السطر المقطّع
-- (DRAGON QUEST VII) صندوق أفقي (HorizontalBox) فيه نصوص متجاورة، واللعبة تقسم الجملة عليها ولو وسط الكلمة.
local function rowInfo(w)
    local p, line = w, nil
    for _ = 1, 6 do
        local q = nil
        pcall(function() q = p:GetParent() end)
        if q and q:IsValid() then
            local c = cls(q)
            if c:find("VerticalBox") then return { q, p, line } end
            if p == w and c == "HorizontalBox" then -- قد تُضاف بقية القطع إليه أثناء الكتابة
                line = q
            elseif (num(function() return q:GetChildrenCount() end) or 1) > 1 then
                return false
            end
        else
            pcall(function() q = p:GetOuter():GetOuter() end) -- جذر شجرة واجهة: الواجهة المالكة ثم أبوها
            if not q or not q:IsValid() then return false end
        end
        p = q
    end
    return false
end
local function placed(w, r) -- هل ما زال في المكان الذي عرفناه؟
    local ok, v = pcall(function()
        return r[1]:IsValid() and r[2]:IsValid() and r[1]:GetChildIndex(r[2]) >= 0
            and (not r[3] or (r[3]:IsValid() and r[3]:GetChildIndex(w) >= 0))
    end)
    return ok and v
end
-- كائن جديد في عنوان كائن حُذف: ما عُرف عن القديم لا يخصه
local function forget(k)
    local r = rowOf[k]
    if r then
        local g = groups[r[4]]
        if g then g.items[k] = nil end
    end
    if pend[k] then pend[k] = nil npend = npend - 1 end
    seen[k], ours[k], src[k], rowOf[k], widened[k], typing[k], changed[k], growth[k] = nil, nil, nil, nil, nil, nil, nil, nil
    replaced[k] = nil
end

-- نص مستقل: المحفوظ يظهر فوراً، والجديد يُطلب حين يثبت
local function single(w, k, s, typed)
    if not want(s) then return end
    local t = not typed and known(s)
    if t then
        if t ~= s then put(w, k, t) end
        return
    end
    if not pend[k] then npend = npend + 1 end
    pend[k] = { w, s, clock + (typed and (ended(s) and DONE or PAUSE) or ASK) }
end
local function pending()
    for k, x in pairs(pend) do
        if clock >= x[3] then
            pend[k] = nil
            npend = npend - 1
            typing[k] = nil
            local w, s = x[1], x[2]
            if src[k] == s and ours[k] ~= seen[k] and w:IsValid() and w:GetText():ToString() == s then
                local t = tr(s)
                if t and t ~= s then put(w, k, t) end
            end
        end
    end
end

-- يعيد true إن كان نص العنصر غير ما تركناه عليه (اللعبة كتبته للتو)
local function fix(w)
    if not w or not w:IsValid() then return false end
    local ok, s = pcall(function() return w:GetText():ToString() end)
    if not ok or type(s) ~= "string" then return false end
    local k = w:GetAddress()
    if seen[k] == s then return false end
    if seen[k] == nil then nseen = nseen + 1 end
    seen[k] = s
    if ours[k] == s then return false end -- ما كتبناه نحن (بعد إعادة قراءة الترجمات)
    local old, r = src[k], rowOf[k]
    src[k], changed[k] = s, clock
    rewrote(k, old, s)
    if r and not placed(w, r) then -- اللعبة تعيد استعمال القطع في أسطر وصفحات أخرى
        if groups[r[4]] then groups[r[4]].items[k] = nil end
        r = nil
    end
    if r == nil or (r == false and old ~= s) then -- قد يكون أُضيف إلى عمود بعد أن رأيناه
        local okr, v = pcall(rowInfo, w)
        r = okr and v or false
        rowOf[k] = r
        if r then r[4] = r[1]:GetAddress() end
    end
    if r then
        local g = groups[r[4]]
        if not g then
            g = { vb = r[1], items = {}, moved = {}, dim = {}, text = {} }
            groups[r[4]] = g
        end
        if grew(k, old, s) then g.typed = clock + TYPED_FOR end
        g.items[k] = { w, r[2], r[3] }
        g.next = 0
        if not g.dirty then g.dirty = true ndirty = ndirty + 1 end
        return true
    end
    if grew(k, old, s) then typing[k] = true end
    single(w, k, s, typing[k])
    return true
end

-- هل القطعتان المتجاورتان نص واحد مقطوع؟ المسافة في طرف إحداهما أو الكلمة المقسومة تدل على ذلك؛ «Attack» و«34»
-- أو «Yes» و«No» في صف قائمة نصّان. يعيد (متصلتان، بيقين).
local function glued(a, b)
    local x, y = a:sub(-1), b:sub(1, 1)
    local first = b:match("^%s*(.)") or ""
    if x:find("%s") or y:find("%s") then return true, first:find("%l") ~= nil end
    if x:find("%w") and y:find("%w") then
        if y:find("%l") then return not b:find("^%l%d"), true end -- «Potion» و«x3»: اسم وعدد
        return x:find("%d") ~= nil and y:find("%d") ~= nil, false
    end
    return true, false
end
-- سطر من قطعه (مرتبة): نصه كاملاً إن كانت جملة واحدة، وإلا nil
local function lineText(parts, typed)
    local s, sure, n = "", typed, 0
    for _, c in ipairs(parts) do
        if c[4] ~= "" then
            if n > 0 then
                local ok, yes = glued(s, c[4])
                if not ok then return nil end
                sure = sure or yes
            end
            s, n = s .. c[4], n + 1
        end
    end
    local _, spaces = s:gsub("%S%s+%S", "")
    if n == 0 or not (sure or spaces >= 2) then return nil end
    return (s:gsub("^%s+", ""):gsub("%s+$", ""))
end

-- السطر العربي يبدأ من يمين العمود، أو يتوسطه إن وسّطت اللعبة سطرها. اللعبة توسّط بحشوة يسار تحسبها من عرض الإنجليزي
-- ((العرض - السطر) / 2)، فالعربي الأقصر يبقى أقرب لليسار (مقدمة DRAGON QUEST VII): الحشوة تُزال والمحاذاة توسّطه.
-- الصف الذي حاذته اللعبة نفسها (وسط، يمين) أو أزاحته لغير التوسيط لا يُمس.
local CENTER, RIGHT = 2, 3
local function boxWidth(p) -- عرض أقرب صندوق ثابت العرض
    for _ = 1, 6 do
        local q = nil
        pcall(function() q = p:GetParent() end)
        if not q or not q:IsValid() then return nil end
        local v = num(function() return q.WidthOverride end)
        if v and v > 0 and q.bOverride_WidthOverride ~= false then return v end
        p = q
    end
    return nil
end
local function align(g, row, s)
    pcall(function()
        local sl = row.Slot
        if not sl or not sl:IsValid() or cls(sl) ~= "VerticalBoxSlot" then return end
        local a, ha = row:GetAddress(), num(function() return sl.HorizontalAlignment end)
        local m = g.moved[a]
        if not m and ha ~= 0 and ha ~= 1 then return end
        local left, to = num(function() return sl.Padding.Left end) or 0, RIGHT
        if left > 0 then
            local box, w = boxWidth(g.vb), num(function() return row:GetDesiredSize().X end)
            if not box or not w or math.abs(left - (box - w) / 2) > box * 0.03 then return end
            g.centre = true
        elseif (num(function() return g.vb.Slot.LayoutData.Offsets.Left end) or 0) > 0 then
            return
        end
        if g.centre then to = CENTER end
        if not m then m = { ha } g.moved[a] = m end
        if left > 0 then
            local d = sl.Padding
            m[2], m[3] = { Left = left, Top = d.Top, Right = d.Right, Bottom = d.Bottom }, s
            sl:SetPadding({ Left = 0, Top = d.Top, Right = d.Right, Bottom = d.Bottom })
        end
        if ha ~= to then sl:SetHorizontalAlignment(to) end
    end)
end
local function unalign(g, row, s)
    local a = row:GetAddress()
    local m = g.moved[a]
    if not m then return end
    g.moved[a] = nil
    pcall(function()
        row.Slot:SetHorizontalAlignment(m[1])
        if m[2] and m[3] == s and row.Slot.Padding.Left == 0 then row.Slot:SetPadding(m[2]) end
    end)
end
-- الجملة تُكتب الآن وعربيها محفوظ: السطر شفاف حتى تكتمل، فلا يظهر الإنجليزي ثم العربي. الشفافية وحدها: إخفاء القطع أو نقل
-- النص بينها يختلط بما تخفيه اللعبة وتعيد استعماله. لا تطول: units تعود للسطر حين ينتهي وقته
local function dim(g, row, on)
    local a = row:GetAddress()
    if on and not g.dim[a] then
        local o = num(function() return row.RenderOpacity end) or 1
        g.dim[a] = o
        row:SetRenderOpacity(0)
    elseif not on and g.dim[a] then
        row:SetRenderOpacity(g.dim[a])
        g.dim[a] = nil
    end
end

-- مكان النص الفارغ مسافة لا فراغ: حين تفرغه اللعبة لرسالة جديدة نعرف أنها كتبته، فلا يبقى أصله القديم في الجملة
local BLANK = " "
local STALE = 1
local SETTLE = 0.05 -- السطر الثاني قد يُكتب بعد الأول بإطار: الفقرة تُطلب حين تستقر صفوفها

-- الأصل الذي كتبته اللعبة في العنصر الآن: يُقرأ من العنصر نفسه، إلا ما كتبناه نحن
local function original(w, k)
    local t = w:GetText():ToString()
    if ours[k] == t and src[k] then return src[k] end
    if src[k] ~= t then
        rewrote(k, src[k], t)
        src[k], changed[k] = t, clock
    end
    seen[k] = t
    return t
end
-- صفوف العمود مرتبة: { الترتيب، قطعه { ترتيبها، العنصر، عنوانه، أصله، صفه }، نص الصف، مقطّع؟ }. قطع السطر المقطّع تُقرأ من
-- اللعبة كل مرة: تُضاف وتُخفى ويُعاد استعمالها بين الصفحات، فما عُرف عنها قبل قليل قد لا يصح.
local function groupRows(g, ga)
    local rows, n, sig, boxes = {}, 0, {}, {}
    for k, it in pairs(g.items) do
        local w, row, line = it[1], it[2], it[3]
        if not w:IsValid() or not placed(w, { g.vb, row, line }) then
            g.items[k] = nil
            if rowOf[k] and rowOf[k][4] == ga then rowOf[k], seen[k] = nil, nil end
        elseif row:IsVisible() ~= false then
            local a = row:GetAddress()
            if line then
                boxes[a] = it
            elseif w:IsVisible() ~= false then
                n = n + 1
                rows[n] = { g.vb:GetChildIndex(row), { { 0, w, k, original(w, k), row } }, nil, false }
            end
        end
    end
    for _, it in pairs(boxes) do
        local row, line, parts = it[2], it[3], {}
        for i = 0, line:GetChildrenCount() - 1 do
            local c = line:GetChildAt(i)
            if c:IsValid() and c:IsVisible() ~= false and cls(c):find("TextBlock$") then
                local k = c:GetAddress()
                parts[#parts + 1] = { i, c, k, original(c, k), row }
                g.items[k] = { c, row, line }
                rowOf[k] = { g.vb, row, line, ga }
            end
        end
        -- صفحة جديدة كُتبت في أول السطر، والقطع بعدها من القديمة حتى تخفيها اللعبة: ما وضعنا عربيه منها لا يُعدّ من السطر،
        -- وغيره قد يكون نصاً صحيحاً تكرر فيُنتظر. بعد ثانية بلا إخفاء هي من الصفحة.
        local cut, late = -100, nil
        for _, c in ipairs(parts) do
            local k = c[3]
            if c[4] ~= "" and (changed[k] or 0) < cut and clock - cut < STALE then
                late = cut + STALE
                if ours[k] == seen[k] then c[4] = "" else g.doubt = clock end
            end
            cut = math.max(cut, replaced[k] or -100)
        end
        if #parts > 0 then
            n = n + 1
            rows[n] = { g.vb:GetChildIndex(row), parts, nil, true, late }
        end
    end
    table.sort(rows, function(a, b) return a[1] < b[1] end)
    for x = 1, n do
        local r, t = rows[x], {}
        for y, c in ipairs(r[2]) do t[y] = c[4] end
        sig[x] = table.concat(t, "\t")
        -- الكتابة تُعرف من السطر كله: حرفها ينتقل من قطعة إلى قطعة
        local whole, key = table.concat(t), r[2][1][5]:GetAddress()
        if g.text[key] ~= whole then
            if grew(key, g.text[key], whole) then g.typed = clock + TYPED_FOR end
            g.text[key] = whole
        end
    end
    local typed = g.typed and clock < g.typed
    for x = 1, n do
        local r = rows[x]
        if r[4] then r[3] = lineText(r[2], typed) else r[3] = r[2][1][4] end
    end
    return rows, n, table.concat(sig, "\n"), typed
end

-- الجملة اكتملت: عربي السطر في أول قطعة فيها نص، والبقية فارغة
local function putRow(g, r, t)
    local first, row = true, r[2][1][5]
    if r[4] then
        pcall(layout, r[2][1][2], r[3], 2) -- كما وضعته اللعبة، قبل أن نغيّره
        align(g, row, r[3])
    end
    for _, c in ipairs(r[2]) do
        local x = c[4] ~= "" and BLANK or ""
        if first and (c[4] ~= "" or not r[4]) then first, x = false, t ~= "" and t or BLANK end
        if seen[c[3]] ~= x then put(c[2], c[3], x) end
    end
    dim(g, row, false)
end

-- نص لم يُترجم: السطر المقطّع يعود كما كتبته اللعبة
local function englishRow(g, r, hide)
    if not r[4] then return end
    local row = r[2][1][5]
    for _, c in ipairs(r[2]) do
        if seen[c[3]] ~= c[4] or c[2]:GetText():ToString() ~= c[4] then put(c[2], c[3], c[4]) end
    end
    unalign(g, row, r[3])
    dim(g, row, hide)
end

local function lines(t, from, to) -- عربي الفقرة على أسطرها: ما زاد يُضم إلى الأخير
    local out, m = {}, 0
    for part in (t .. "\v"):gmatch("(.-)\v") do
        m = m + 1
        out[m] = part
    end
    return function(x)
        local y = x - from + 1
        return x == to and m > y and table.concat(out, " ", y) or out[y] or ""
    end
end

local function units(now)
    for ga, g in pairs(groups) do
        if g.dirty and now >= (g.next or 0) then
            if not g.vb:IsValid() then
                g.dirty, groups[ga], ndirty = false, nil, ndirty - 1
                for k in pairs(g.items) do rowOf[k], seen[k] = nil, nil end
            else
                local rows, n, sig, typed = groupRows(g, ga)
                if sig ~= g.sig then g.sig, g.since, g.pass = sig, now, passes end
                local age, due, i, last = now - g.since, nil, 1, 0
                for x = 1, n do
                    for _, c in ipairs(rows[x][2]) do if c[4] ~= "" then last = x end end
                end
                for x = 1, n do
                    if rows[x][5] then due = math.min(due or math.huge, rows[x][5]) end
                end
                local function hold(t, new) -- لم يحن وقته بعد: متى نعود؟
                    -- النص الجديد يثبت مراجعتين أيضاً: توقُّف اللعبة لحظة تحميل ليس ثباتاً
                    if age >= t and not (new and passes - g.pass < 2) then return false end
                    due = math.min(due or math.huge, g.since + t)
                    return true
                end
                -- هل السطر التالي بقية هذا؟ ما يُكتب حرفاً حرفاً حوار، والسطر الذي يبدأ بحرف صغير بقية ما قبله
                local function open(a, b)
                    if ended(a) then return false end
                    local _, spaces = a:gsub(" ", "")
                    return typed or continues(a) or (spaces >= 3 and b:find("^%l") ~= nil)
                end
                -- نص السطر التالي إن كان بقية هذا. كلمة وحدها («you.»، «I?») لا تُترجم نصاً مستقلاً (want)، لكنها هنا آخر الجملة
                local function rest(j)
                    local a, b = rows[j], rows[j + 1]
                    if not b or b[1] - a[1] > 2 then return nil end
                    local s = b[3]
                    if not s and b[4] then s = lineText(b[2], true) end -- «equipment» و«.»: السطر المفتوح قبلها يؤكد أنها جملة
                    if not s or not open(a[3], s) then return nil end
                    local word = s:find(typed and "%w" or "^%l") and not s:find("[\128-\255]")
                    return (want(s) or word) and s or nil
                end
                -- ما على الصف كله عربيّنا، ولم تكتب اللعبة فيه شيئاً بعده
                local function left(r)
                    local any = false
                    for _, c in ipairs(r[2]) do
                        if c[4] ~= "" then
                            if ours[c[3]] ~= seen[c[3]] or ours[c[3]] == c[4] then return false end
                            any = true
                        end
                    end
                    return any
                end
                while i <= n do
                    local j, r = i, rows[i]
                    if r[3] == nil and left(r) then
                        -- بقية صفحة تُرجمت: تبقى كما هي
                    elseif r[3] == nil then -- نصوص مستقلة في صف واحد، أو صف فارغ
                        englishRow(g, r)
                        for _, c in ipairs(r[2]) do
                            if seen[c[3]] == c[4] then single(c[2], c[3], c[4], typed) end
                        end
                    elseif want(r[3]) then
                        local more = rest(j)
                        while more do
                            j = j + 1
                            rows[j][3] = more
                            more = rest(j)
                        end
                        local parts = {}
                        for x = i, j do parts[#parts + 1] = rows[x][3] end
                        local s, wait = table.concat(parts, "\v"), 0
                        if typed and j == last then
                            wait = ended(s) and DONE or PAUSE
                        elseif not typed and (j > i or continues(r[3])) then
                            wait = SETTLE
                        end
                        local t, a = known(s), nil
                        if typed then
                            a = lead(s)
                            if a == s then wait = 0 end -- محفوظة، ولا جملة أطول تبدأ بها: اكتملت
                        end
                        local old = t == nil
                        for x = i, j do old = old and left(rows[x]) end
                        if not t and g.doubt == clock then wait = math.max(wait, DONE) end
                        if old then
                            -- بقية صفحة تُرجمت وأُخفي أولها أو آخرها: ليست نصاً جديداً
                        elseif hold(t and wait or math.max(wait, ASK), not t) then
                            for x = i, j do englishRow(g, rows[x], a) end
                        else
                            t = tr(s)
                            local at = t and t ~= s and lines(t, i, j)
                            for x = i, j do
                                if at then putRow(g, rows[x], at(x)) else englishRow(g, rows[x]) end
                            end
                        end
                    else
                        englishRow(g, r)
                    end
                    i = j + 1
                end
                if due then
                    g.next = due
                else
                    g.dirty = false
                    ndirty = ndirty - 1
                end
            end
        end
    end
end

-- عناصر النص: القائمة الكاملة بـ FindAllOf مكلفة (تمر على كل كائنات اللعبة: نحو 35 جزءاً من الألف من الثانية في
-- DRAGON QUEST III)، وقراءة نصوصها رخيصة (نحو 3). فالقائمة تُبنى كل بضع ثوانٍ، والعناصر الجديدة تدخلها لحظة
-- إنشائها، والنصوص تُراجَع كل عُشر ثانية. وما غيّرته اللعبة للتو («ساخن»: قائمة يتحرك فيها المؤشر تعيد كتابة
-- نصوصها مع كل حركة) يُراجَع كل بضعة أجزاء من الألف، فلا يظهر الأصل ثم العربي.
local CLASSES = { "TextBlock", "RichTextBlock" }
local list, nlist, known = {}, 0, {}
local function refresh()
    local l, n, have = {}, 0, {}
    for _, c in ipairs(CLASSES) do
        local all = FindAllOf(c)
        if all then
            for _, w in ipairs(all) do
                local k = w:GetAddress()
                if not have[k] then have[k] = true n = n + 1 l[n] = w end
            end
        end
    end
    list, nlist, known = l, n, have
    if nseen > 50000 then
        seen, nseen, widened = {}, 0, {}
        ours, src, rowOf, groups, ndirty = {}, {}, {}, {}, 0
        typing, pend, npend, changed, growth, replaced = {}, {}, 0, {}, {}, {}
    end
end
for _, c in ipairs(CLASSES) do
    pcall(function()
        NotifyOnNewObject("/Script/UMG." .. c, function(o)
            local k = o:GetAddress()
            forget(k)
            if not known[k] then known[k] = true nlist = nlist + 1 list[nlist] = o end
        end)
    end)
end

local FULL_EVERY, FIND_EVERY = 0.1, 5
local lastFull, lastFind, lastTsv, fullGap = -100, -100, -100, FULL_EVERY
local function pass()
    local t0 = os.clock()
    clock, passes = t0, passes + 1
    if t0 - lastTsv > 0.4 then lastTsv = t0 loadTsv() end
    if reloaded then -- ترجمات جديدة وصلت: الفقرات تُعاد من أصلها
        reloaded = false
        for _, g in pairs(groups) do
            g.next = 0
            if not g.dirty then g.dirty = true ndirty = ndirty + 1 end
        end
    end
    if t0 - lastFind > FIND_EVERY then lastFind = t0 pcall(refresh) end
    if t0 - lastFull > fullGap then
        lastFull = t0
        for i = 1, nlist do
            local w = list[i]
            local ok, changed = pcall(fix, w)
            if ok and changed then heat(w, w:GetAddress()) end
        end
        -- المراجعة الكاملة لا تأخذ أكثر من نحو 5% من وقت اللعبة مهما كثرت العناصر أو بطؤ الجهاز
        fullGap = math.max(FULL_EVERY, (os.clock() - t0) * 20)
    elseif nhot > 0 then
        for k, h in pairs(hot) do
            if h[2] < t0 then
                hot[k] = nil
                nhot = nhot - 1
            else
                local ok, changed = pcall(fix, h[1])
                if ok and changed then h[2] = t0 + HOT_FOR end
            end
        end
    end
    if npend > 0 then pcall(pending) end
    if ndirty > 0 then pcall(units, t0) end
end

-- نصوص اللعبة من جداول بياناتها (DataTable) المحمّلة في الذاكرة تُكتب في tables.tsv: البرنامج يترجمها قبل أن
-- تظهر، ويعرضها في المحرر. اللعبة هي التي حمّلتها وفكّتها؛ نقرأ الأعمدة النصية فقط بدالة المحرك نفسها
-- (GetDataTableColumnAsString). عمود واحد في كل مرة فلا تتوقف اللعبة، والجدول الجديد (حوار مدينة دُخلت للتو)
-- يُلتقط في البحث التالي. قراءة الصفوف بأسمائها (GetDataTableRowNames) تُسقط اللعبة مع UE4SS 3.0.1: لا تُستعمل.
local tlib, tdone, tqueue, tableFile = nil, {}, {}, DIR .. "/tables.tsv"
do
    local f = io.open(tableFile, "wb") -- لكل تشغيل ملفه: الجداول تُحمَّل من جديد
    if f then f:close() end
end
local function tablesFind()
    tlib = tlib or StaticFindObject("/Script/Engine.Default__DataTableFunctionLibrary")
    if not tlib or not tlib:IsValid() then return end
    local all = FindAllOf("DataTable")
    if not all then return end
    for _, t in ipairs(all) do
        local ok, name = pcall(function() return t:GetFullName():match("%S+$") end)
        if ok and name and not tdone[name] then
            tdone[name] = true
            local cols = {}
            pcall(function()
                t.RowStruct:ForEachProperty(function(p)
                    local ty = p:GetClass():GetFName():ToString()
                    if ty == "StrProperty" or ty == "TextProperty" then cols[#cols + 1] = p:GetFName():ToString() end
                end)
            end)
            if #cols > 0 then tqueue[#tqueue + 1] = { t, name:match("([^%./]+)$") or name, cols } end
        end
    end
end
local function tablesStep()
    local job = tqueue[1]
    if not job then return end
    local t, name, cols = job[1], job[2], job[3]
    local col = table.remove(cols)
    if #cols == 0 then table.remove(tqueue, 1) end
    if not t:IsValid() then return end
    local rows = tlib:GetDataTableColumnAsString(t, FName(col))
    if type(rows) ~= "table" then return end
    local out, n = {}, 0
    for _, v in ipairs(rows) do
        local ok, s = pcall(function() return v:get():ToString() end)
        if ok and type(s) == "string" and s:find("%a%a") then
            n = n + 1
            out[n] = name .. "\t" .. col .. "\t" .. s:gsub("[\\\n\t\r]", ESC)
        end
    end
    if n > 0 then
        local f = io.open(tableFile, "ab")
        if f then f:write(table.concat(out, "\n") .. "\n") f:close() end
    end
end
local lastTables, lastStep = -100, 0
local function tablesPass(now)
    if PORT == 1 then return end
    if now - lastTables > 30 then lastTables = now pcall(tablesFind) return end
    if tqueue[1] and now - lastStep > 0.05 then lastStep = now pcall(tablesStep) end
end

-- لا خطاف على SetText: UE4SS 3.0.1 لا يقرأ وسيط FText في الخطاف («push_textproperty: GetParam is not supported»)
-- فيكتب خطأ في سجله مع كل نداء ولا يُترجم شيء. المراجعة على خيط اللعبة هي التي تعمل. طلب واحد في الطابور في
-- كل وقت: لا تتراكم الطلبات إن تأخر خيط اللعبة.
local busy = false
LoopAsync(4, function()
    if busy then return false end
    busy = true
    ExecuteInGameThread(function()
        pcall(pass)
        pcall(tablesPass, os.clock())
        busy = false
    end)
    return false
end)

-- ملفات خطوط اللعبة (FontFace) تُكتب في fonts.txt: البرنامج يبني منها أرشيف الخط العربي حين لا يستطيع قراءة
-- أرشيف اللعبة. مرتان: بعد البدء، وبعد دخول اللعب (خطوط تُحمَّل لاحقاً).
local fontRuns = 0
LoopAsync(20000, function()
    fontRuns = fontRuns + 1
    ExecuteInGameThread(function()
        pcall(function()
            local all, out, n = FindAllOf("FontFace"), {}, 0
            if all then
                for _, o in ipairs(all) do
                    local ok, s = pcall(function() return o.SourceFilename:ToString() end)
                    if ok and type(s) == "string" and s ~= "" then n = n + 1 out[n] = s end
                end
            end
            if n > 0 then
                local f = io.open(DIR .. "/fonts.txt", "wb")
                if f then f:write(table.concat(out, "\n") .. "\n") f:close() end
            end
        end)
    end)
    return fontRuns >= 6
end)
print("[ArabizerLive] ready: " .. DIR .. "\n")
"""


def _ue_bin_dirs(root):
    """مجلدات ‎<اللعبة>/Binaries/Win64‎ التي فيها ملف تشغيل ويندوز (الأفضل ‎-Win64-Shipping.exe‎)."""
    out = []
    base = os.path.abspath(root).count(os.sep)
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in (BACKUP_DIR, "_arabizer_work", "Engine", "Content", "Saved")
                 and not d.startswith(".")]
        if r.count(os.sep) - base >= 4:
            ds[:] = []
        if os.path.basename(r) == "Win64" and os.path.basename(os.path.dirname(r)) == "Binaries":
            exes = [f for f in fs if f.lower().endswith(".exe")]
            if exes:
                out.append((0 if any(f.lower().endswith("-shipping.exe") for f in exes) else 1, r))
    return [r for _, r in sorted(out)]


def ue_live_mod_dirs(root):
    """مجلدات إضافة ArabizerLive المثبتة في اللعبة."""
    out = []
    for pat in (("*", "Binaries", "Win64", "ue4ss", "Mods"), ("*", "Binaries", "Win64", "Mods"),
                ("Binaries", "Win64", "ue4ss", "Mods"), ("Binaries", "Win64", "Mods")):
        out += glob.glob(os.path.join(glob.escape(root), *pat, UE_LIVE_MOD))
    return [d for d in dict.fromkeys(out) if os.path.isfile(os.path.join(d, "Scripts", "main.lua"))]


def ue4ss_present(root):
    return bool(root) and bool(ue_live_mod_dirs(root))


def _ue4ss_dll_dir(bindir):
    for r, ds, fs in os.walk(bindir):
        if "UE4SS.dll" in fs:
            return r
        if r.count(os.sep) - bindir.count(os.sep) >= 2:
            ds[:] = []
    return None


# ---------------- Proton (ستيم دك / لينكس): تشغيل ملفات الإضافات بدل نسخ Wine الداخلية ----------------
def _steamapps_of(root):
    """…/steamapps/common/<اللعبة> ← (…/steamapps، اسم مجلد اللعبة) أو (None, None)."""
    p = os.path.abspath(root)
    parts = p.split(os.sep)
    for i in range(len(parts) - 2, 0, -1):
        if parts[i].lower() == "common" and parts[i - 1].lower() == "steamapps":
            return os.sep.join(parts[:i]), parts[i + 1]
    return None, None


def steam_appid_for(root):
    """رقم Steam للعبة من ملفات appmanifest في مكتبتها (أو من مكتبة البرنامج)."""
    sa, folder = _steamapps_of(root)
    if sa:
        try:
            for fn in os.listdir(sa):
                if fn.startswith("appmanifest_") and fn.endswith(".acf"):
                    with open(os.path.join(sa, fn), encoding="utf-8", errors="replace") as f:
                        t = f.read()
                    m = re.search(r'"installdir"\s+"([^"]*)"', t)
                    if m and m.group(1).lower() == (folder or "").lower():
                        return fn[len("appmanifest_"):-4]
        except OSError:
            pass
    try:
        return str((lib_get(root) or {}).get("appid") or "") or None
    except Exception:  # noqa
        return None


def proton_prefix(root):
    """مجلد Wine الخاص باللعبة في Proton: …/steamapps/compatdata/<appid>/pfx (أو None إن لم تُشغَّل بعد)."""
    appid = steam_appid_for(root)
    if not appid:
        return None
    sa, _ = _steamapps_of(root)
    cands = [os.path.join(sa, "compatdata", appid, "pfx")] if sa else []
    for base in ("~/.local/share/Steam", "~/.steam/steam", "~/.var/app/com.valvesoftware.Steam/data/Steam"):
        cands.append(os.path.join(os.path.expanduser(base), "steamapps", "compatdata", appid, "pfx"))
    for c in cands:
        if os.path.isfile(os.path.join(c, "user.reg")):
            return c
    return None


def reg_add_dll_overrides(text, dlls):
    """يضيف "dll"="native,builtin" تحت [Software\\Wine\\DllOverrides] في نص user.reg. يعيد (النص، تغيّر؟)."""
    head = "[Software\\\\Wine\\\\DllOverrides]"
    lines = text.split("\n")
    start = next((i for i, ln in enumerate(lines) if ln.startswith(head)), None)
    changed = False
    if start is None:
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ["", "%s %d" % (head, int(time.time()))] + ['"%s"="native,builtin"' % d for d in dlls] + [""]
        return "\n".join(lines), True
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("[")), len(lines))
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    for d in dlls:
        key = '"%s"=' % d
        found = None
        for i in range(start + 1, end):
            if lines[i].lower().startswith(key.lower()):
                found = i
        want = '"%s"="native,builtin"' % d
        if found is None:
            lines.insert(end, want)
            end += 1
            changed = True
        elif lines[found] != want:
            lines[found] = want
            changed = True
    return "\n".join(lines), changed


def proton_dll_override(root, dlls, log=print):
    """ستيم دك / لينكس: يجعل Proton يحمّل ملف الإضافة (dwmapi لـ UE4SS، winhttp لـ BepInEx) بدل نسخته،
    بإعداد داخل مجلد Wine الخاص باللعبة — بلا «خيارات إطلاق» يدوية في Steam. يعيد True/False/None (لم تُشغَّل بعد)."""
    if not IS_LINUX:
        return False
    pfx = proton_prefix(root)
    if not pfx:
        return None
    reg = os.path.join(pfx, "user.reg")
    try:
        with open(reg, encoding="utf-8", errors="surrogateescape") as f:
            t = f.read()
        nt, changed = reg_add_dll_overrides(t, dlls)
        if changed:
            with open(reg + ".arabizer.tmp", "w", encoding="utf-8", errors="surrogateescape") as f:
                f.write(nt)
            os.replace(reg + ".arabizer.tmp", reg)
            log("Proton: ضُبط تحميل %s من مجلد اللعبة (بلا خيارات إطلاق يدوية)" % ", ".join(dlls))
        return True
    except OSError as e:
        log("Proton: تعذر ضبط %s: %s" % (", ".join(dlls), e))
        return False


def proton_overrides_for(root):
    """ملفات الإضافات الموجودة في اللعبة التي تحتاج إعداد Proton."""
    out = []
    if os.path.isfile(os.path.join(root, "winhttp.dll")) and os.path.isdir(os.path.join(root, "BepInEx")):
        out.append("winhttp")
    for b in _ue_bin_dirs(root):
        if os.path.isfile(os.path.join(b, "dwmapi.dll")) and _ue4ss_dll_dir(b):
            out.append("dwmapi")
            break
    if wolf_live_roots(root):
        out.append("winmm")
    return out


PROTON_GUARD_HITS = []  # ألعاب أُوقفت فيها UE4SS عند فتح البرنامج (تُعرض للمستخدم)


def proton_ensure_library(log=lambda m: None):
    """عند فتح البرنامج على ستيم دك: كل لعبة فيها UE4SS/BepInEx يُضبط لها Proton، فتعمل حتى لو شُغّلت
    من Steam مباشرة (وضع الألعاب) بعد أول تشغيل أنشأ مجلدها."""
    if not IS_LINUX:
        return 0
    n = 0
    for e in lib_load():
        r = e.get("path") or ""
        if e.get("engine") not in ("unreal", "unity", "wolf") or not os.path.isdir(r):
            continue
        try:
            if e.get("engine") == "unreal":
                if ue_live_crash_guard(r, log):
                    PROTON_GUARD_HITS.append(e.get("name") or r)
                ue_live_profile_existing(r, log)  # قبل أن يُفعَّل UE4SS في Proton: إعداد آمن
            dl = proton_overrides_for(r)
            if dl and proton_dll_override(r, dl, log):
                n += 1
        except Exception:  # noqa
            pass
    return n


# إضافات UE4SS الافتراضية (تأتي في حزمته): لا نحتاج أياً منها، وبعضها يوقف ألعاباً عند التشغيل
UE4SS_STOCK_MODS = ("CheatManagerEnablerMod", "ActorDumperMod", "ConsoleCommandsMod", "ConsoleEnablerMod",
                    "SplitScreenMod", "LineTraceMod", "BPModLoaderMod", "BPML_GenericFunctions", "jsbLuaProfilerMod",
                    "Keybinds")


def ue4ss_safe_profile(root, dll_dir, mods, log=print):
    """أقل ما يلزم لإضافة الترجمة: الإضافات الافتراضية موقوفة، وذاكرة الكائنات المؤقتة (سبب توقف معروف)
    مطفأة، والخطافات التي لا نستخدمها مطفأة. Dragon Quest III HD-2D توقفت عند التشغيل بالإعداد الافتراضي.
    إضافات Blueprint التي ثبّتها المستخدم بنفسه (LogicMods) تبقى تعمل."""
    changed = False
    ini = os.path.join(dll_dir, "UE4SS-settings.ini")
    try:
        with open(ini, encoding="utf-8", errors="replace") as f:
            t = f.read()
        n = t
        for k, v in (("bUseUObjectArrayCache", "false"), ("HookProcessLocalScriptFunction", "0"),
                     ("HookInitGameState", "0"), ("HookBeginPlay", "0"),
                     ("HookCallFunctionByNameWithArguments", "0"), ("EnableHotReloadSystem", "0"),
                     ("ConsoleEnabled", "0"), ("GuiConsoleEnabled", "0"), ("GuiConsoleVisible", "0")):
            n = re.sub(r"(?mi)^(\s*%s\s*=\s*)\S+" % k, r"\g<1>" + v, n)
        # خطاف LoadMap يُركَّب دائماً، ومفتاح إطفائه غير مكتوب في ملف إعدادات UE4SS 3.0.1 (لكن UE4SS يقرؤه). في نسخ
        # محرك معدّلة يقع على دالة أخرى فيقرأ عنواناً فارغاً وتتوقف اللعبة (DRAGON QUEST III HD-2D: سبعة توقفات في
        # UE4SS+0x37ca85 من الخطاف نفسه؛ فتحت بـ HookLoadMap = 0). الترجمة لا تستعمله.
        if re.search(r"(?mi)^\s*HookLoadMap\s*=", n):
            n = re.sub(r"(?mi)^(\s*HookLoadMap\s*=\s*)\S+", r"\g<1>0", n)
        else:
            nl = "\r\n" if "\r\n" in n else "\n"
            n = re.sub(r"(?mi)^(\[Hooks\][^\r\n]*\r?\n)", lambda m: m.group(1) + "HookLoadMap = 0" + nl, n, count=1)
        if n != t:
            _backup_once(root, ini)
            _write_text(ini, n)
            changed = True
    except OSError:
        pass
    import glob
    logic = bool(glob.glob(os.path.join(glob.escape(root), "*", "Content", "Paks", "LogicMods")))
    keep = {"BPModLoaderMod", "BPML_GenericFunctions"} if logic else set()
    mt = os.path.join(mods, "mods.txt")
    try:
        with open(mt, encoding="utf-8-sig", errors="replace") as f:
            t = f.read()
        n = t
        for m in UE4SS_STOCK_MODS:
            if m not in keep:
                n = re.sub(r"(?m)^(\s*%s\s*:\s*)1\b" % re.escape(m), r"\g<1>0", n)
        if n != t:
            _backup_once(root, mt)
            _write_text(mt, n)
            changed = True
    except OSError:
        pass
    for m in UE4SS_STOCK_MODS:  # enabled.txt يشغّل الإضافة حتى لو أُوقفت في mods.txt
        if m in keep:
            continue
        en = os.path.join(mods, m, "enabled.txt")
        if os.path.isfile(en):
            try:
                os.replace(en, en + ".off")
                changed = True
            except OSError:
                pass
    if changed:
        log("Unreal: ضُبط UE4SS على أقل ما يلزم للترجمة (إضافاته الافتراضية موقوفة)")
    return changed


def _ue_crash_dirs(root):
    """أماكن تقارير توقف Unreal (Saved/Crashes) لهذه اللعبة: داخل مجلدها، وفي AppData (ويندوز أو Proton)."""
    projects = []
    try:
        for d in os.listdir(root):
            if os.path.isdir(os.path.join(root, d, "Binaries")):
                projects.append(d)
    except OSError:
        pass
    bases = [root]
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        bases.append(os.environ["LOCALAPPDATA"])
    out = [os.path.join(b, p, "Saved", "Crashes") for b in bases for p in projects]
    if IS_LINUX:
        # مجلد Proton خاص بهذه اللعبة: كل ما فيه AppData/Local يخصها، واسم المشروع قد يختلف عن مجلدها
        # (Dragon Quest III: الملف في Game/Binaries) — نفحص كل المجلدات هناك
        pfx = proton_prefix(root)
        if pfx:
            loc = os.path.join(pfx, "drive_c", "users", "steamuser", "AppData", "Local")
            try:
                out += [os.path.join(loc, d, "Saved", "Crashes") for d in os.listdir(loc)]
            except OSError:
                pass
    return out


_UE_GPU_LOST = re.compile(r"error_device_(?:lost|removed|hung|reset)")  # بطاقة الرسوميات فُقدت (DXVK/MoltenVK أو DirectX)


def ue_crash_reporter_runs(root, since):
    """تشغيلات بعد since شغّلت فيها اللعبة نافذة تقرير الأعطال (CrashReportClient.exe)، من سجل تشغيلها عندنا:
    قائمة {"launch": وقت بدء التشغيلة أو None، "crash": وقت التوقف أو None، "gpu": توقفت لأن الرسوميات فُقدت،
    "next": وقت تشغيلتها التالية أو None}.
    سجلها الخاص (تشغيل مباشر) كله لها، فيكفي أنه كُتب بعد since، وآخر كتابة فيه وقت التوقف. سجل ستيم المدمج مشترك
    بين الألعاب وبلا توقيت ويتراكم: يُحسب التوقف فقط بعد علامة تشغيل هذه اللعبة التي نكتبها (steamwin_launch) ووقتها
    بعد since. 5.151.3 قرأ ذيل السجل كله، فبقي توقفان قديمان يوقفان الإضافة في كل تشغيل بعد إعادة تثبيتها.
    بعض الألعاب لا تكتب مجلد Saved/Crashes حيث نبحث (DRAGON QUEST III HD-2D)، فهذا دليلها."""
    name = os.path.basename(os.path.abspath(root).rstrip(os.sep))
    logs = os.path.join(CACHE_DIR, "logs")
    runs = []
    for fn, shared in (("builtin_%s.log" % re.sub(r"\W+", "_", name)[:60], False), ("steamwin.log", True)):
        fp = os.path.join(logs, fn)
        try:
            written = os.path.getmtime(fp)
            if written <= since:
                continue
            with open(fp, "rb") as f:
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 16000000))  # سجل ستيم يكبر بسرعة، ودليل ما أوقفه الحارس قد يكون قبل أيام
                tail = f.read().decode("utf-8", "replace").lower()
        except OSError:
            continue
        mine, launch, counted, gpu = not shared, None, False, False
        for ln in tail.splitlines():
            if ln.startswith("[arabizer] applaunch "):
                m = re.match(r"\[arabizer\] applaunch \S+ (.*) @(\d+)\s*$", ln)
                mine = bool(m) and m.group(1) == name.lower() and int(m.group(2)) > since
                launch, counted, gpu = (int(m.group(2)) if mine else None), False, False
                if mine and runs and runs[-1]["launch"] and not runs[-1]["next"]:
                    runs[-1]["next"] = launch
            elif mine and not counted and _UE_GPU_LOST.search(ln):
                gpu = True
            elif mine and not counted and "crashreportclient.exe" in ln:
                counted = True
                runs.append({"launch": launch, "crash": None if shared else written, "gpu": gpu, "next": None})
    return runs


UE_LIVE_HEALTHY_SECS = 60  # توقف البدء مع UE4SS يحدث في ثوانٍ من تحميله


def _ue_live_ran_healthy(ue4ss_dir, mod_dir, run):
    """هل عملت اللعبة مع الإضافة UE_LIVE_HEALTHY_SECS على الأقل في التشغيلة التي توقفت؟ عندها التوقف ليس توقف بدء
    (غالباً عند إغلاق اللعبة)، ولا تُوقف الإضافة. البدء: كتابة UE4SS.log (عند تحميل UE4SS). النهاية: وقت التوقف إن
    عُرف، وإلا آخر ما كتبته الإضافة نفسها (النصوص الجديدة، الجداول، الخطوط).
    وليست سببه أيضاً حين فُقدت الرسوميات، أو حُمّلت الإضافة في التشغيلة التالية (آثارها محت آثار هذه، وتوقف التالية
    إن حدث يُحاسَب وحده)."""
    if run.get("gpu"):
        return True
    try:
        start = os.path.getmtime(os.path.join(ue4ss_dir, "UE4SS.log"))
    except OSError:
        return False
    if (run.get("next") and start >= run["next"] - 5) or (run.get("crash") and start > run["crash"] + 60):
        return True
    if run.get("launch") and start < run["launch"] - 5:
        return False  # UE4SS لم يُحمَّل في هذه التشغيلة: سجله من تشغيلة أقدم
    end = run.get("crash")
    if not end:
        seen = []
        for n in ("missing.txt", "tables.tsv", "fonts.txt"):
            try:
                seen.append(os.path.getmtime(os.path.join(mod_dir, n)))
            except OSError:
                pass
        end = max(seen) if seen else 0
    return end - start >= UE_LIVE_HEALTHY_SECS


def live_plugin_loaded(engine, root, since):
    """هل حُمّلت إضافة الترجمة أثناء اللعب في التشغيل الذي بدأ عند since؟
    True/False، أو None حين لا تعتمد اللعبة على إضافة (أو لا نعرف كيف نتحقق). الإضافة تكتب سجلها من جديد في كل تشغيل،
    فسجل أقدم من التشغيل يعني أنها لم تعمل (Treasure Island عبر Proton: لا يوجد سجل UE4SS أصلاً)."""
    logs = []
    if engine == "unity":
        bep = os.path.join(root, "BepInEx")
        if not os.path.isdir(os.path.join(bep, "core")) or not any(
                os.path.exists(os.path.join(root, n)) for n in ("winhttp.dll", "doorstop_config.ini", "run_bepinex.sh")):
            return None
        logs = [os.path.join(bep, "LogOutput.log"), os.path.join(bep, "LogOutput.txt")]
    elif engine == "unreal":
        if not ue_live_active(root):
            return None
        for b in _ue_bin_dirs(root):
            d = _ue4ss_dll_dir(b)
            if d:
                logs.append(os.path.join(d, "UE4SS.log"))
    else:
        return None
    for lg in logs:
        try:
            if os.path.getmtime(lg) >= since - 2:
                return True
        except OSError:
            pass
    return False


def unity_live_dead(root, entry=None):
    """BepInEx لم يعمل في آخر تشغيل لنسخة Unity أصلية (ماك/لينكس عبر run_bepinex.sh): الترجمة أثناء اللعب لا تصل،
    فتُكتب داخل ملفات اللعبة (تقرير Stuck at Home: الماك، Unity 2022.3، لا LogOutput.log، 15707 نص لم يظهر منها شيء)."""
    e = entry if entry is not None else ({} if not root else (lib_get(root) or {}))
    return bool(e.get("live_failed")) and os.path.isfile(os.path.join(root or "", "run_bepinex.sh"))


def unity_letter_texts(root):
    """هل ترسم اللعبة حوارها حرفاً حرفاً بنظام لا نعرفه؟ XUnity يلتقط حينها كل حرف نصاً مستقلاً، فيمتلئ ملف ترجماته
    التلقائية بسطور من حرف واحد ولا تُترجم جملة. كشف بالسلوك لا بأسماء نظام بعينه (Stuck at Home كان أوله):
    30 حرفاً مفرداً على الأقل، وهي نصف السطور أو أكثر (لعبة عادية فيها أزرار من حرف أو رقم، لا أكثر)."""
    try:
        r = detect_game(root).get("root") or root
    except Exception:  # noqa
        r = root
    path = os.path.join(r or "", "BepInEx", "Translation", "ar", "Text", "_AutoGeneratedTranslations.txt")
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            lines = f.read().split("\n")
    except OSError:
        return False
    single = total = 0
    for ln in lines:
        if not ln.strip() or ln.lstrip().startswith("//"):
            continue
        m = re.search(r"(?<!\\)=", ln)
        if not m:
            continue
        key = re.sub(r"<[^<>]*>", "", ln[:m.start()].replace("\\=", "=")).strip()
        if not key:
            continue
        total += 1
        if len(key) == 1 and key.isalpha():
            single += 1
    return single >= 30 and single * 2 >= total


def ue_live_active(root):
    """هل إضافة الترجمة أثناء اللعب (UE4SS) مثبتة ومفعّلة لهذه اللعبة؟"""
    for b in _ue_bin_dirs(root):
        if os.path.isfile(os.path.join(b, "dwmapi.dll")) and _ue4ss_dll_dir(b):
            return True
    return False


def ue_live_disable(root, why="manual", log=lambda m: None):
    """يوقف UE4SS لهذه اللعبة (dwmapi.dll ← ‎.arabizer-off‎) فتعمل كما كانت، ولا يُثبَّت لها ثانية تلقائياً."""
    done = False
    for b in _ue_bin_dirs(root):
        proxy = os.path.join(b, "dwmapi.dll")
        if os.path.isfile(proxy) and _ue4ss_dll_dir(b):
            os.replace(proxy, proxy + ".arabizer-off")
            done = True
    if done:
        try:
            lib_set(root, ue4ss_crash=time.time(), ue4ss_off=why)
        except Exception:  # noqa
            pass
        log("Unreal: أُوقفت إضافة الترجمة أثناء اللعب لهذه اللعبة. البديل «ترجمة الشاشة» من زرها في صفحة اللعبة")
    return done


def ue_live_crash_guard(root, log=lambda m: None):
    """اللعبة توقفت بعد تثبيت إضافة الترجمة (UE4SS)؟ نوقف الإضافة لهذه اللعبة فتعمل من جديد،
    ونقترح «ترجمة الشاشة» بدلها. يعيد True إن أُوقفت الآن."""
    for b in _ue_bin_dirs(root):
        d = _ue4ss_dll_dir(b)
        if not d:
            continue
        lua = os.path.join(d, "Mods", UE_LIVE_MOD, "Scripts", "main.lua")
        if not os.path.isfile(lua):
            lua = os.path.join(b, "Mods", UE_LIVE_MOD, "Scripts", "main.lua")
        proxy = os.path.join(b, "dwmapi.dll")
        e = lib_get(root) or {}
        # أوقفها الحارس من قبل (لا اللاعب بيده): يُراجَع قراره بالدليل نفسه
        stopped = e.get("ue4ss_crash") if os.path.isfile(proxy + ".arabizer-off") and not e.get("ue4ss_off") else None
        if not os.path.isfile(lua) or not (os.path.isfile(proxy) or stopped):
            continue
        # ما أُوقف يُراجَع بكل ما قبل إيقافه: «إعادة التعريب» بعده تكتب main.lua من جديد فلا يدل وقته على شيء
        since = 0 if stopped else os.path.getmtime(lua) - 5
        runs = []
        for cd in _ue_crash_dirs(root):
            try:
                for n in os.listdir(cd):
                    fp = os.path.join(cd, n)
                    if os.path.isdir(fp) and os.path.getmtime(fp) > since:
                        runs.append({"launch": None, "crash": os.path.getmtime(fp), "gpu": False, "next": None})
            except OSError:
                pass
        runs += ue_crash_reporter_runs(root, since)
        if not runs:  # UE4SS نفسها انهارت: تكتب crash_….dmp بجانبها، وقد لا تُغلق اللعبة ولا يظهر تقرير أعطال
            for fp in glob.glob(os.path.join(glob.escape(d), "crash_*.dmp")):
                if os.path.getmtime(fp) > since:
                    runs.append({"launch": None, "crash": os.path.getmtime(fp), "gpu": False, "next": None})
        if stopped:  # ما بعد الإيقاف تشغيلات بلا الإضافة: ليست دليلاً عليها ولا لها
            runs = [r for r in runs if (r["launch"] or r["crash"] or 0) <= stopped]
        mod_dir = os.path.dirname(os.path.dirname(lua))
        healthy = bool(runs) and all(_ue_live_ran_healthy(d, mod_dir, r) for r in runs)
        if stopped:
            # 5.156.0 أوقف الإضافة لتوقف عند إغلاق اللعبة بعد لعب سليم (جهاز المستخدم)، و«إعادة التعريب» لا تثبّت
            # إضافة «أوقفت اللعبة من قبل»: تعود هنا وحدها.
            if healthy:
                try:
                    os.replace(proxy + ".arabizer-off", proxy)
                    lib_set(root, ue4ss_crash=None)
                    log("Unreal: إضافة الترجمة أُوقفت بعد توقف لم تكن سببه (الرسوميات، أو إغلاق اللعبة) — أُعيدت")
                except OSError as ex:
                    log("تعذر إعادة UE4SS: %s" % ex)
            return False
        if not runs or healthy:
            return False  # لا توقف، أو لعبة عملت مع الإضافة ثم توقفت (عند الخروج غالباً): ليست ما يمنعها من العمل
        try:
            os.replace(proxy, proxy + ".arabizer-off")  # بلا هذا الملف لا يُحمَّل UE4SS (يُعاد بإعادة التعريب)
        except OSError as e:
            log("تعذر إيقاف UE4SS: %s" % e)
            return False
        try:
            lib_set(root, ue4ss_crash=time.time())  # ترجمة الشاشة يشغّلها اللاعب من زرها (طلبه 2026-12-26)
        except Exception:  # noqa
            pass
        log("Unreal: اللعبة توقفت مع إضافة الترجمة (UE4SS) — أُوقفت لهذه اللعبة. البديل «ترجمة الشاشة» من زرها في صفحة اللعبة")
        return True
    return False


def ue_live_profile_existing(root, log=lambda m: None):
    """التثبيتات السابقة (قبل 5.66.4): نطبّق الإعداد الآمن على لعبة فيها إضافة الترجمة."""
    for b in _ue_bin_dirs(root):
        d = _ue4ss_dll_dir(b)
        if not d:
            continue
        mods = os.path.join(d, "Mods") if os.path.isdir(os.path.join(d, "Mods")) else os.path.join(b, "Mods")
        if os.path.isdir(os.path.join(mods, UE_LIVE_MOD)):
            return ue4ss_safe_profile(root, d, mods, log)
    return False


def install_unreal_live(info, log=print):
    """يثبّت UE4SS (إن لم يكن مثبتاً) وإضافة ArabizerLive في نسخة ويندوز من لعبة Unreal. يعيد True إن نجح."""
    root = info["root"]
    e = lib_get(root) or {}
    fresh = e.get("ue4ss_profile") != UE4SS_PROFILE_VER and not e.get("ue4ss_off")
    if fresh and e.get("ue4ss_crash"):
        # توقفت بإعداد أقدم مما نضبطه الآن (خطاف LoadMap، جدول الدوال): محاولة واحدة بالإعداد الجديد.
        # ue4ss_profile يُكتب بعد التثبيت، فتوقف جديد يوقفها نهائياً كما كان. ما أوقفه اللاعب بيده (ue4ss_off) يبقى.
        lib_set(root, ue4ss_crash=None)
        log("Unreal: إضافة الترجمة أوقفت هذه اللعبة بإعداد أقدم — تُجرَّب مرة أخرى بالإعداد الجديد")
    if not fresh:  # ما أوقفه حكم خاطئ يعود هنا أيضاً. وانهيار بإعداد أقدم ليس دليلاً على الإعداد الذي نضبطه الآن
        ue_live_crash_guard(root, log)
    if (lib_get(root) or {}).get("ue4ss_crash"):
        log("Unreal: إضافة الترجمة أثناء اللعب (UE4SS) أوقفت هذه اللعبة من قبل، فلا تُثبَّت لها — "
            "استخدم «ترجمة الشاشة» (Ctrl+Alt+A)")
        return False
    bins = _ue_bin_dirs(root)
    if not bins:
        log("Unreal: الترجمة أثناء اللعب تحتاج نسخة Windows من اللعبة (UE4SS) — لم أجد ‎Binaries/Win64/*.exe‎")
        return False
    b = bins[0]
    dll_dir = _ue4ss_dll_dir(b)
    if not dll_dir:
        log("تثبيت UE4SS (لتشغيل إضافة الترجمة داخل اللعبة)…")
        _extract_zip(_cached(UE4SS_URL, UE4SS_ZIP, log), b, root)
        dll_dir = _ue4ss_dll_dir(b)
        if not dll_dir:
            log("تعذر تثبيت UE4SS: ملف UE4SS.dll غير موجود في الحزمة")
            return False
        ini = os.path.join(dll_dir, "UE4SS-settings.ini")
        try:  # بلا نوافذ تصحيح فوق اللعبة
            t = open(ini, encoding="utf-8", errors="replace").read()
            t = re.sub(r"(?m)^(\s*(?:ConsoleEnabled|GuiConsoleEnabled|GuiConsoleVisible)\s*=\s*)\d", r"\g<1>0", t)
            _write_text(ini, t)
        except OSError:
            pass
    mods = os.path.join(dll_dir, "Mods")
    if not os.path.isdir(mods) and os.path.isdir(os.path.join(b, "Mods")):
        mods = os.path.join(b, "Mods")  # تخطيط UE4SS 2.x
    if not ue4ss_listener_fix(root, b, dll_dir, log):
        log("Unreal: محرك هذه اللعبة معدّل وUE4SS المثبتة فيها لا تناسبه، فلا تُضاف الترجمة أثناء اللعب — استخدم «ترجمة الشاشة»")
        return False
    proxy = os.path.join(b, "dwmapi.dll")
    if os.path.isfile(proxy + ".arabizer-off") and not os.path.isfile(proxy):
        os.replace(proxy + ".arabizer-off", proxy)  # موقوفة من قبل وتُجرَّب الآن: بلا هذا الملف لا تُحمَّل UE4SS
    mdir = os.path.join(mods, UE_LIVE_MOD)
    if not os.path.isdir(mdir):
        _record_installed(root, [os.path.relpath(mdir, root)])
    port = LIVE_PORT if live_tr_on(root) else 1
    code = (UE_LIVE_LUA.replace("@PORT@", str(port)).replace("@VER@", VERSION)
            .replace("@DIR@", _host_path(mdir, True).replace("\\", "/").replace('"', '\\"')))
    _write_text(os.path.join(mdir, "Scripts", "main.lua"), code)
    _write_text(os.path.join(mdir, "enabled.txt"), "")
    mt = os.path.join(mods, "mods.txt")
    try:
        if os.path.isfile(mt):
            t = open(mt, encoding="utf-8", errors="replace").read()
            if not re.search(r"(?m)^\s*%s\s*:" % UE_LIVE_MOD, t):
                _backup_once(root, mt)
                ln = "%s : 1\n" % UE_LIVE_MOD
                k = t.find("; Built-in keybinds")
                t = t[:k] + ln + t[k:] if k >= 0 else t.rstrip("\n") + "\n" + ln
                _write_text(mt, t)
    except OSError:
        pass
    ue4ss_safe_profile(root, dll_dir, mods, log)
    ue4ss_vtable_fix(root, b, dll_dir, log)
    ue_game_font_prefetch(root, log)
    lib_set(root, ue4ss_profile=UE4SS_PROFILE_VER)
    log("Unreal: أُضيفت الترجمة الاحتياطية أثناء اللعب (UE4SS + %s)" % UE_LIVE_MOD)
    if IS_LINUX:
        r = proton_dll_override(root, ["dwmapi"], log)
        if r is None:
            log("Proton: شغّل اللعبة مرة واحدة من Steam ثم أعد فتح البرنامج — يُضبط تحميل الإضافة تلقائياً بعدها")
    return True


def install_engine_live(info, log=print):
    """الترجمة الاحتياطية أثناء اللعب لمحركات Godot و Unreal و WOLF (حسب إعداد live_godot / live_unreal / live_wolf)."""
    eng = info.get("engine")
    cfg = load_cfg()
    try:
        if eng in ("godot3", "godot4") and cfg.get("live_godot", True):
            return install_godot_live(info, log)
        if eng == "unreal" and cfg.get("live_unreal", True):
            return install_unreal_live(info, log)
        if eng == "wolf" and cfg.get("live_wolf", True):
            return install_wolf_live(info, log)
    except Exception as ex:  # noqa
        log("تعذر إضافة الترجمة أثناء اللعب: %s" % friendly_error(ex))
    return False


def _ue_esc(s):
    return s.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\v", "\\v").replace("\r", "")


def _ue_unesc(s):
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t", "v": "\v", "\\": "\\"}.get(m.group(1), m.group(0)), s)


def ue_live_tsv_repair(tsv, keep=()):
    """يصلح ما حُفظ في ar.tsv قبل قواعد اليوم (الإضافة لا تطلب نصاً محفوظاً ثانية): ترجمة يغيّرها repair_translation
    تُكتب مصلَحة، وسطر أصله ليس نصاً يُترجم (نص المصمم) يُحذف. يعيد عدد الأسطر المتغيّرة، ولا يكتب بلا تغيير.
    keep: نصوص عدّلها اللاعب في المحرر (manual_load): تبقى كما كتبها."""
    with _UE_TSV_LOCK:
        try:
            with open(tsv, encoding="utf-8", errors="replace", newline="") as f:
                lines = f.read().split("\n")
        except OSError:
            return 0
        out, n = [], 0
        for ln in lines:
            a, tab, b = ln.partition("\t")
            if tab:
                src, old = _ue_unesc(a), _ue_unesc(b.rstrip("\r"))
                if not looks_translatable(src):
                    n += 1
                    continue
                new = old if src in keep else repair_translation(src, old)
                if new != old:
                    n += 1
                    ln = "%s\t%s" % (a, _ue_esc(new))
            out.append(ln)
        if n:
            with open(tsv + ".tmp", "w", encoding="utf-8", newline="") as f:
                f.write("\n".join(out))
            os.replace(tsv + ".tmp", tsv)
            ue_tsv_rev(tsv)
        return n


def _ue_live_job(live, s, mode, tsv, ready, asked):
    """يترجم نصاً طلبته اللعبة ويكتبه في ar.tsv فور جهوزه: نص بطيء لا يؤخّر بقية الشاشة."""
    try:
        out = ue_live_translate(live, s, mode)
    except Exception:  # noqa
        out = None
    try:
        if out and out != s:
            ready.append((s, out))
            with _UE_TSV_LOCK:
                done = []  # ما جهز معه يُكتب معه
                while ready:
                    done.append(ready.pop(0))
                if done:
                    now = {k for k, _ in _ue_tsv_rows(tsv)}  # المحرر قد حفظ نصاً منها أثناء الترجمة: كلمته تبقى
                    rows = ["%s\t%s\n" % (_ue_esc(k), _ue_esc(v)) for k, v in done if k not in now]
                    if rows:
                        with open(tsv, "a", encoding="utf-8", newline="") as f:
                            f.writelines(rows)
    except OSError:
        pass
    finally:
        asked.discard(s)


def ue_live_loop(live, stop=None):
    """جسر Unreal: يقرأ missing.txt من إضافة ArabizerLive، يترجم عبر LiveServer، ويضيف النتائج إلى ar.tsv."""
    from concurrent.futures import ThreadPoolExecutor
    pool = ThreadPoolExecutor(30)  # كدفعة LiveServer: الشاشة كلها في طلب واحد. الخيوط تنتظر فقط
    offs, dirs, repaired, tables, jobs = {}, {}, set(), {}, {}
    while not (stop and stop.is_set()):
        try:
            for g in lib_load():
                root = g.get("path")
                if g.get("engine") != "unreal" or not root or not live_tr_on(root):
                    continue
                if root not in dirs or not all(os.path.isdir(d) for d in dirs[root]):
                    dirs[root] = ue_live_mod_dirs(root) if os.path.isdir(root) else []
                mode = g.get("ar_mode") if g.get("ar_mode") in MODES else ENGINE_PRESETS["unreal"][1]
                for md in dirs[root]:
                    miss, tsv = os.path.join(md, "missing.txt"), os.path.join(md, "ar.tsv")
                    if ue_needs_font_pak(root):  # خطوط اللعبة عرفتها الإضافة: أرشيف الخط العربي، في خيطه
                        ue_live_fonts_kick(root, md)
                    try:  # نصوص جداول اللعبة: تُترجم في الخلفية قبل أن تظهر
                        ue_live_tables_step(live, md, mode, tables.setdefault(md, {}))
                        ue_live_counts(root, md, tables[md])
                    except Exception:  # noqa
                        pass
                    try:
                        size = os.path.getsize(miss)
                    except OSError:
                        continue
                    off = offs.get(miss, 0)
                    if size <= off:
                        offs[miss] = min(off, size)
                        continue
                    with open(miss, "rb") as f:
                        f.seek(off)
                        chunk = f.read()
                    cut = chunk.rfind(b"\n") + 1
                    offs[miss] = off + cut
                    have = set()
                    if tsv not in repaired:  # مرة لكل تشغيل للبرنامج: ما حُفظ بقواعد أقدم
                        repaired.add(tsv)
                        ue_live_tsv_repair(tsv, keep=manual_load(root))
                    try:
                        with open(tsv, encoding="utf-8", errors="replace") as f:
                            have = {_ue_unesc(ln.split("\t", 1)[0]) for ln in f}
                    except OSError:
                        pass
                    ready, asked = jobs.setdefault(tsv, ([], set()))
                    for ln in chunk[:cut].decode("utf-8", "replace").split("\n"):
                        s = _ue_unesc(ln.rstrip("\r"))
                        if s and s not in have and s not in asked and looks_translatable(s) and len(s) < 4000:
                            asked.add(s)
                            pool.submit(_ue_live_job, live, s, mode, tsv, ready, asked)
        except Exception:  # noqa
            pass
        time.sleep(1.5)


