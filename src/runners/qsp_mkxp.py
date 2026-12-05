# @arabizer-part indent=0
# ---------------- mkxp-z: تشغيل RPG Maker XP / VX / VX Ace أصلياً على ماك (بدون Wine) ----------------
MKXPZ_BASE = "https://github.com/m5kro/mkxp-z/releases/download/launcher/"
RTP_NAMES = {1: "Standard", 2: "RPGVX", 3: "RPGVXace"}


# ---------------- QSP: البحث عن ملف اللعبة وتشغيلها بـ qSpider ----------------
QSPIDER_DMG = "https://github.com/QSPFoundation/qspider/releases/download/v1.3.1/qSpider_1.3.1_universal.dmg"


def _qspider_dmg_url():
    """رابط أحدث إصدار ماك من qSpider (من GitHub)، وإلا الإصدار المعروف."""
    try:
        rel = _http("https://api.github.com/repos/QSPFoundation/qspider/releases/latest", timeout=20)
        for a in rel.get("assets") or []:
            if a.get("name", "").endswith("universal.dmg"):
                return a["browser_download_url"]
    except Exception:  # noqa
        pass
    return QSPIDER_DMG
_QSP_SKIP = {"pic", "pics", "img", "images", "mp3", "music", "sound", "sounds", "video", "videos", "css", "js",
             "fonts", "skins", BACKUP_DIR, "__MACOSX"}


def qsp_files(root, depth=3):
    """ملفات ‎.qsp/.gam‎ حتى عمق 3 (مع تخطي مجلدات الصور والأصوات الكبيرة)."""
    out = []
    root = os.path.abspath(root)
    base = root.rstrip(os.sep).count(os.sep)
    for dp, dns, fns in os.walk(root):
        out += [os.path.join(dp, n) for n in fns if n.lower().endswith((".qsp", ".gam"))
                and not n.lower().endswith((".bak.qsp",))]
        if dp.count(os.sep) - base >= depth:
            dns[:] = []
        else:
            dns[:] = [d for d in dns if d.lower() not in _QSP_SKIP and not d.startswith(".")]
    return sorted(out)


def qsp_main_file(files):
    """الملف الرئيسي: start.qsp إن وجد، وإلا الأكبر حجماً."""
    if not files:
        return None
    for f in files:
        if os.path.basename(f).lower() in ("start.qsp", "game.qsp", "main.qsp"):
            return f
    return max(files, key=lambda x: os.path.getsize(x) if os.path.exists(x) else 0)


def qspider_home():
    return os.path.join(CACHE_DIR, "qspider")


def find_qspider():
    mac = os.path.join(qspider_home(), "qSpider.app", "Contents", "MacOS")
    try:
        for n in os.listdir(mac):
            if os.access(os.path.join(mac, n), os.X_OK):
                return os.path.join(mac, n)
    except OSError:
        pass
    return None


def install_qspider(progress=None, step=print):
    """يحمّل qSpider (المشغّل الرسمي الحديث لألعاب QSP، نسخة ماك أصلية) مرة واحدة."""
    import shutil
    import subprocess
    import tempfile
    home = qspider_home()
    step("⏳ تحميل مشغّل qSpider (مرة واحدة لكل ألعاب QSP)...")
    try:
        dmg = download(_qspider_dmg_url(), os.path.join(CACHE_DIR, "downloads", "qSpider.dmg"), progress)
    except Exception:  # noqa
        dmg = download(QSPIDER_DMG, os.path.join(CACHE_DIR, "downloads", "qSpider.dmg"), progress)
    step("⏳ تثبيت المشغّل...")
    mnt = tempfile.mkdtemp(prefix="qspider_")
    r = subprocess.run(["/usr/bin/hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mnt, dmg],
                       capture_output=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError("تعذر فتح ملف qSpider: " + r.stderr.decode("utf-8", "replace")[-200:])
    try:
        app = next((os.path.join(mnt, n) for n in os.listdir(mnt) if n.endswith(".app")), None)
        if not app:
            raise RuntimeError("لم أجد التطبيق داخل ملف qSpider")
        os.makedirs(home, exist_ok=True)
        dst = os.path.join(home, "qSpider.app")
        shutil.rmtree(dst, ignore_errors=True)
        subprocess.run(["/usr/bin/ditto", app, dst], check=True, timeout=600)
    finally:
        subprocess.run(["/usr/bin/hdiutil", "detach", "-force", mnt], capture_output=True, timeout=120)
    subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", os.path.join(home, "qSpider.app")],
                   capture_output=True, timeout=120)
    try:
        os.remove(dmg)
    except OSError:
        pass
    exe = find_qspider()
    if not exe:
        raise RuntimeError("لم أجد qSpider بعد التثبيت")
    return exe


def qsp_write_cfg(qsp_path, title=None):
    """يكتب game.cfg بجانب ملف اللعبة (إن لم يكن موجوداً) ليعرف qSpider طريقة عرضها:
    وضع aero لألعاب Quest Navigator (فيها config.xml)، مع أنماطها وورقة اتجاه للعربية."""
    d = os.path.dirname(os.path.abspath(qsp_path))
    cfg = os.path.join(d, "game.cfg")
    if os.path.exists(cfg) and "arabizer" not in open(cfg, encoding="utf-8", errors="ignore").read():
        return cfg  # للعبة إعدادها الخاص
    aero = os.path.isfile(os.path.join(d, "config.xml"))
    styles = []
    for rel in ("skins", "css"):
        sd = os.path.join(d, rel)
        for dp, _dns, fns in os.walk(sd):
            for n in sorted(fns):
                if n.lower().endswith(".css"):
                    styles.append(os.path.relpath(os.path.join(dp, n), d).replace(os.sep, "/"))
    if os.path.isfile(os.path.join(d, "arabizer_rtl.css")):
        styles.append("arabizer_rtl.css")
    gr = d
    for skip in ("standalone_content", "assets"):
        if os.path.basename(gr).lower() == skip:
            gr = os.path.dirname(gr)
    t = (title or (lib_get(gr) or {}).get("name") or game_name(gr)).replace('"', "'")
    lines = ["# arabizer: أنشأه معرّب الألعاب لتشغيل اللعبة في qSpider", "[[game]]",
             'id = "arabizer-%s"' % _hash12(qsp_path), 'title = "%s"' % t,
             'file = "%s"' % os.path.basename(qsp_path)]
    if aero:
        lines.append('mode = "aero"')
    if styles:
        lines += ["", "[game.resources]", "styles = [" + ", ".join('"%s"' % x for x in styles) + "]"]
    try:
        with open(cfg, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except OSError:
        pass
    return cfg


def run_qspider(qsp_path, exe):
    import subprocess
    qsp_write_cfg(qsp_path)
    logp = os.path.join(CACHE_DIR, "logs", "qspider.log")
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    return subprocess.Popen([exe, qsp_path], cwd=os.path.dirname(qsp_path),
                            stdout=open(logp, "w"), stderr=subprocess.STDOUT)


# ---------------- Quest Navigator: تشغيل ألعاب QSP ذات الواجهة الخاصة أصلياً (NW.js + محرك QSP الرسمي) ----------------
QNAV_ENGINE_VER = "1.0.5"  # محرك بقواعد QSP 5.7 (الصح = -1) التي صُنعت عليها ألعاب Quest Navigator
QNAV_HOST_JS = r'''
/* معرّب الألعاب: مشغّل Quest Navigator الأصلي على الماك.
 * يحل محل مكتبة Awesomium في المشغّل الأصلي (QspLibAwesomium) ويربط واجهة اللعبة (skin)
 * بمحرك QSP الرسمي (@qsp/wasm-engine). */
(function () {
  'use strict';
  var CFG = window.ARABIZER_QNAV || {};

  var api = null;
  var skin = {
    hideScrollAny: 0, hideScrollArrows: 0, hideScrollMain: 0, hideScrollActs: 0, hideScrollVars: 0,
    hideScrollObjs: 0, useHtml: 0, noSave: 0, disableScroll: 0, viewAlwaysShow: 0, isStandalone: 1,
    showActs: 1, showVars: 1, showObjs: 1, showInput: 1,
    msgTextFormat: '%TEXT%', inputTextFormat: '%TEXT%', mainDescTextFormat: '%TEXT%', varsDescTextFormat: '%TEXT%'
  };
  var state = { main: '', vars: '', acts: [], objs: [], dirty: {}, scheduled: false, started: false };
  var pend = { msg: null, menu: null, input: null, save: null };
  var timerId = null, timerMs = 500, muted = false, sounds = {};

  function log() {
    try { console.log.apply(console, ['[qnav]'].concat([].slice.call(arguments).map(function (a) {
      if (a && typeof a === 'object') { try { return a instanceof Error ? (a.message || String(a)) : JSON.stringify(a).slice(0, 400); } catch (e) { return String(a); } }
      return a;
    }))); } catch (e) { /* */ }
  }
  // رسائل المحرك كانت تظهر في السجل «[object Object]»: نكتبها بنصها حتى نعرف الخطأ من تقرير المشكلة
  (function () {
    var orig = console.log;
    console.log = function () {
      var args = [].slice.call(arguments).map(function (a) {
        if (a && typeof a === 'object' && !(a instanceof Element)) { try { return JSON.stringify(a).slice(0, 300); } catch (e) { return String(a); } }
        return a;
      });
      return orig.apply(console, args);
    };
  })();
  function toast(t) {
    try {
      var d = document.createElement('div');
      d.textContent = t;
      d.setAttribute('dir', 'rtl');
      d.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:2147483647;' +
        'background:rgba(20,22,28,.92);color:#fff;padding:10px 18px;border-radius:12px;font:15px sans-serif;' +
        'box-shadow:0 6px 24px rgba(0,0,0,.4)';
      document.body.appendChild(d);
      setTimeout(function () { d.remove(); }, 3500);
    } catch (e) { /* */ }
  }

  // ---------- قراءة متغيرات إعداد الواجهة من اللعبة ----------
  function readVar(name) {
    var tries = [name];
    if (name.charAt(0) === '$') tries.push(name.substr(1)); else tries.push('$' + name);
    for (var i = 0; i < tries.length; i++) {
      try {
        var v = api.readVariable(tries[i]);
        if (v !== undefined && v !== null && v !== '') return v;
      } catch (e) { /* */ }
    }
    return null;
  }
  function num(name) { var v = readVar(name); return (typeof v === 'number') ? v : (parseInt(v, 10) || 0); }
  function str(name, def) { var v = readVar('$' + name); return (typeof v === 'string' && v.length) ? v : def; }

  function refreshSkin() {
    skin.hideScrollAny = num('HIDE_ALL_SCROLL');
    skin.hideScrollArrows = num('HIDE_SCROLL_ARROWS');
    skin.hideScrollMain = num('HIDE_MAIN_SCROLL');
    skin.hideScrollActs = num('HIDE_ACTS_SCROLL');
    skin.hideScrollVars = num('HIDE_STAT_SCROLL');
    skin.hideScrollObjs = num('HIDE_OBJS_SCROLL');
    skin.useHtml = num('USEHTML');
    skin.noSave = num('NOSAVE');
    skin.disableScroll = num('DISABLESCROLL');
    skin.viewAlwaysShow = num('ALWAYS_SHOW_VIEW');
    skin.msgTextFormat = fixFormat(str('MSG_FORMAT', '%TEXT%'));
    skin.inputTextFormat = fixFormat(str('INPUT_FORMAT', '%TEXT%'));
    skin.mainDescTextFormat = fixFormat(str('MAIN_FORMAT', '%TEXT%'));
    skin.varsDescTextFormat = fixFormat(str('STAT_FORMAT', '%TEXT%'));
  }

  // ---------- تحويل نص اللعبة إلى HTML كما يفعل المشغّل الأصلي ----------
  function replaceNewlines(s) {
    var out = '', i = 0;
    while (i < s.length) {
      var lt = s.indexOf('<', i);
      var txt = lt < 0 ? s.substr(i) : s.substring(i, lt);
      out += txt.replace(/\r\n|\r|\n/g, '<br />');
      if (lt < 0) break;
      var gt = s.indexOf('>', lt);
      if (gt < 0) { out += s.substr(lt); break; }
      out += s.substring(lt, gt + 1);
      i = gt + 1;
    }
    return out;
  }
  function escapeHtml(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  // مسارات ويندوز (images\pic.jpg) لا يفهمها المتصفح: نحوّل \ إلى / في روابط الصور والأصوات فقط
  function fixPaths(s) {
    if (s.indexOf('\\') < 0) return s;
    s = s.replace(/(\b(?:src|href|background|poster)\s*=\s*["'])([^"']*)/gi, function (m, a, b) {
      return /^\s*exec:/i.test(b) ? m : a + b.replace(/\\/g, '/');
    });
    return s.replace(/url\(\s*(["']?)([^)"']*)\1\s*\)/gi, function (m, q, b) { return 'url(' + q + b.replace(/\\/g, '/') + q + ')'; });
  }
  // ---------- خريطة العرض: أسماء ونصوص مخزنة في متغيرات اللعبة أو في حفظ قديم تُعرض بالعربي ----------
  // (لا نغيّر قيمها داخل المحرك لأن اللعبة تستخدمها في منطقها، بل نستبدلها عند العرض فقط)
  var DMAP = window.ARABIZER_DMAP || { exact: {}, names: {} }, nameRx = null;
  try {
    var nk = Object.keys(DMAP.names || {}).sort(function (a, b) { return b.length - a.length; });
    if (nk.length) {
      nameRx = new RegExp('(^|[^\\p{L}\\p{N}#])(' + nk.map(function (k) {
        return k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      }).join('|') + ')(?![\\p{L}\\p{N}#])', 'gu');
    }
  } catch (e) { log('dmap', e); }
  // قوالب فيها قيم متغيرة: «Я нашел <<random>> рублей!» ← «وجدت <<random>> روبل!»
  var patB = {};
  (DMAP.pat || []).forEach(function (p) {
    try {
      var parts = p[0].split(/(<<[\s\S]*?>>)/), toks = [], rx = '^';
      parts.forEach(function (x, i) {
        if (i % 2) { toks.push(x); rx += '([\\s\\S]*?)'; } else rx += x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      });
      var key = parts[0].slice(0, 4);
      (patB[key] = patB[key] || []).push({ rx: new RegExp(rx + '$'), toks: toks, tr: p[1] });
    } catch (e) { /* */ }
  });
  function trPat(k) {
    var list = [];
    for (var n = 4; n >= 0; n--) list = list.concat(patB[k.slice(0, n)] || []);
    for (var i = 0; i < list.length; i++) {
      var p = list[i], mm = p.rx.exec(k);
      if (!mm) continue;
      var out = p.tr;
      p.toks.forEach(function (tk, j) { out = out.split(tk).join(mm[j + 1]); });
      return out;
    }
    return null;
  }
  function trText(t) {
    var k = t.trim();
    if (!k) return t;
    var v = (DMAP.exact && DMAP.exact[k]) || trPat(k);
    if (v) return t.replace(k, function () { return v; });
    if (nameRx && /[^\u0000-\u007f\u0600-\u06ff\s\d]|[A-Za-z]/.test(k)) {
      return t.replace(nameRx, function (m, p, n) { return p + DMAP.names[n]; });
    }
    return t;
  }
  // حفظ قديم فيه أسماء مترجمة داخل مسارات الصور (images\npc_l\<<$GS.name>>.png): نرجّع الاسم الأصلي للمسار
  var revList = null;
  function revPath(src) {
    if (!revList) {
      revList = [];
      var seen = {};
      [DMAP.exact || {}, DMAP.names || {}].forEach(function (m) {
        Object.keys(m).forEach(function (k) {
          var v = m[k];
          if (v && v.length >= 2 && !seen[v] && /[؀-ۿ]/.test(v)) { seen[v] = 1; revList.push([v, k]); }
        });
      });
      revList.sort(function (a, b) { return b[0].length - a[0].length; });
    }
    var out = src;
    for (var i = 0; i < revList.length; i++) if (out.indexOf(revList[i][0]) >= 0) out = out.split(revList[i][0]).join(revList[i][1]);
    return out;
  }
  document.addEventListener('error', function (e) {
    var el = e.target;
    if (!el || !/^(IMG|VIDEO|SOURCE|AUDIO)$/.test(el.tagName) || el.__arRev) return;
    var src = el.getAttribute('src') || '';
    var dec = src;
    try { dec = decodeURI(src); } catch (x) { /* */ }
    var fixed = /[\u0600-\u06ff]/.test(dec) ? revPath(dec) : dec;
    // أخطاء في اللعبة الأصلية: «Empire s daughter» والملف «Empire's daughter»
    if (fixed === dec && /[A-Za-z] s\b/.test(dec)) fixed = dec.replace(/([A-Za-z]) s\b/g, "$1's");
    if (fixed !== dec) { el.__arRev = 1; el.setAttribute('src', fixed); }
  }, true);
  var dmapOn = !!(nameRx || Object.keys(DMAP.exact || {}).length || (DMAP.pat || []).length);
  function trHtml(s) {
    // نمر على عُقد النص فقط (لا نلمس الروابط والأوامر داخل الوسوم)
    if (!dmapOn || !/[^\u0000-\u007f\u0600-\u06ff]|[A-Za-z]/.test(s)) return s;
    try {
      var tpl = document.createElement('template');
      tpl.innerHTML = s;
      var w = document.createTreeWalker(tpl.content, NodeFilter.SHOW_TEXT), n, changed = false;
      while ((n = w.nextNode())) {
        var p = n.parentNode && n.parentNode.nodeName;
        if (p === 'SCRIPT' || p === 'STYLE') continue;
        var v = trText(n.nodeValue);
        if (v !== n.nodeValue) { n.nodeValue = v; changed = true; }
      }
      return changed ? tpl.innerHTML : s;
    } catch (e) { return s; }
  }
  // ---------- ترجمة احتياطية تلقائية: نص ظاهر فات التعريب يُترجم عند العرض ويُحفظ ----------
  var LT = { on: CFG.liveTr !== false, cache: {}, queue: [], busy: 0, fail: {}, timer: null };
  try { LT.cache = JSON.parse(localStorage.getItem('arabizer_livetr') || '{}') || {}; } catch (e) { LT.cache = {}; }
  (function () {
    var n = 0;
    for (var k in LT.cache) { if (!DMAP.exact) DMAP.exact = {}; if (!DMAP.exact[k]) { DMAP.exact[k] = LT.cache[k]; n++; } }
    if (n) dmapOn = true;
  })();
  function ltWanted(k) {
    if (k.length < 3 || k.length > 1500 || (DMAP.exact && DMAP.exact[k]) || LT.fail[k]) return false;
    // حروف لغة أجنبية: لاتينية أو روسية أو غيرها (أي حرف ليس عربياً)
    var lat = (k.match(/[A-Za-z\u00C0-\u024F\u0370-\u03FF\u0400-\u04FF\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]/g) || []).length;
    if (lat < 3 || !/[A-Za-z\u00C0-\u024F\u0400-\u04FF]{3,}|[\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]{2,}/.test(k)) return false;
    var ar = (k.match(/[؀-ۿ]/g) || []).length;
    if (ar > lat) return false;
    if (/^(https?:|exec:|[\w.\/\\-]+\.(png|jpe?g|gif|webp|mp3|ogg|mp4)$)/i.test(k)) return false;
    if (/^(Ver\.?|v)?[\d.\s:%/+-]+[A-Za-z]{0,3}$/.test(k)) return false;  // أرقام وإصدارات
    return true;
  }
  function ltSave() {
    try { localStorage.setItem('arabizer_livetr', JSON.stringify(LT.cache)); } catch (e) { /* */ }
  }
  function ltApply(k, v) {
    if (!DMAP.exact) DMAP.exact = {};
    DMAP.exact[k] = v;
    dmapOn = true;
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), n, hit = false;
    while ((n = w.nextNode())) {
      if (n.nodeValue.trim() === k) { n.nodeValue = n.nodeValue.replace(k, function () { return v; }); hit = true; }
    }
    if (hit) scheduleDir();
  }
  function ltPump() {
    while (LT.busy < 3 && LT.queue.length) {
      var k = LT.queue.shift();
      LT.busy++;
      (function (k) {
        // أولاً خادم البرنامج (نفس المترجم المختار في الإعدادات وذاكرة الترجمة المباشرة)، وإن كان مغلقاً فـ Google مباشرة
        var local = 'http://127.0.0.1:' + (CFG.livePort || 47811) + '/translate?mode=none&wait=60&text=' + encodeURIComponent(k);
        var google = 'https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ar&dt=t&q=' + encodeURIComponent(k);
        fetch(local).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); }).catch(function () {
          return fetch(google).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
            .then(function (j) { return (j && j[0] || []).map(function (s) { return s && s[0] || ''; }).join(''); });
        }).then(function (v) {
          if (!v || v === k || !/[؀-ۿ]/.test(v)) { LT.fail[k] = 1; return; }
          // المترجم يحوّل “ ” إلى " — نعرضها « » حتى لا تختلط بالكود
          if (k.indexOf('"') < 0) { var o = true; v = v.replace(/"/g, function () { o = !o; return o ? '»' : '«'; }); }
          LT.cache[k] = v;
          ltSave();
          ltApply(k, v);
          try { console.log('ARABIZER_LIVETR ' + JSON.stringify([k, v])); } catch (e) { /* */ }
        }).catch(function (e) { LT.fail[k] = 1; log('livetr', String(e)); }).then(function () {
          LT.busy--;
          ltPump();
        });
      })(k);
    }
  }
  function ltScan() {
    LT.timer = null;
    if (!LT.on || !document.body) return;
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), n, seen = {};
    while ((n = w.nextNode())) {
      var p = n.parentNode;
      if (!p || /^(SCRIPT|STYLE|TEXTAREA|INPUT|OPTION)$/.test(p.nodeName)) continue;
      var k = n.nodeValue.trim();
      if (!k || seen[k]) continue;
      seen[k] = 1;
      if (LT.cache[k]) { ltApply(k, LT.cache[k]); continue; }
      if (ltWanted(k) && LT.queue.indexOf(k) < 0 && LT.queue.length < 200) LT.queue.push(k);
    }
    ltPump();
  }
  function ltSchedule() { if (LT.on && !LT.timer) LT.timer = setTimeout(ltScan, 600); }
  try { new MutationObserver(ltSchedule).observe(document.documentElement, { childList: true, subtree: true, characterData: true }); } catch (e) { /* */ }

  function fixHtml(s) {
    s = (s === null || s === undefined) ? '' : fixPaths(String(s));
    if (!skin.useHtml) return escapeHtml(trText(s)).replace(/\r\n|\r|\n/g, '<br />');
    // مشغّل QSP الأصلي يمرّر كود روابط exec كما هو: «a=5 &gt 'x'» تعني «a=5 & gt 'x'».
    // المتصفح يقرأ &gt على أنها «>» فينكسر الأمر (Type mismatch) — نحمي & داخل هذه الروابط
    s = s.replace(/(href\s*=\s*)("exec:[^"]*"|'exec:[^']*')/gi, function (m, h, v) {
      return h + v.replace(/&(?!amp;)/g, '&amp;');
    });
    s = trHtml(s);
    return replaceNewlines(s.replace(/&(?![a-z][a-z0-9]*;|#[0-9]+;|#x[0-9a-f]+;)/gi, '&amp;'));
  }
  function fixFormat(s) { return replaceNewlines(String(s || '%TEXT%')); }

  // ---------- تجميع التحديثات وإرسالها للواجهة دفعة واحدة ----------
  function mark(k) {
    lastEv = Date.now();
    state.dirty[k] = true;
    if (state.scheduled) return;
    state.scheduled = true;
    setTimeout(flush, 0);
  }
  function flush() {
    state.scheduled = false;
    if (typeof qspSetGroupedContent !== 'function') return;
    refreshSkin();
    var d = state.dirty, c = { skin: skin };
    state.dirty = {};
    if (d.main) { c.main = fixHtml(state.main); c.scrollmain = 0; }
    if (d.vars) c.vars = fixHtml(state.vars);
    if (d.acts) c.acts = state.acts.map(function (a) { return { desc: fixHtml(a.name), image: a.image || '' }; });
    if (d.objs) {
      var sel = -1;
      try { sel = api.getSelectedObjectIndex(); } catch (e) { /* */ }
      c.objs = state.objs.map(function (o, i) {
        return { desc: fixHtml(o.name), image: o.image || '', selected: i === sel ? 1 : 0 };
      });
    }
    try { qspSetGroupedContent(c); } catch (e) { log('qspSetGroupedContent', e); }
  }

  // ---------- الحفظ (IndexedDB داخل ملف تعريف اللعبة) ----------
  var SLOTS = CFG.slots || 10, dbp = null;
  function db() {
    if (dbp) return dbp;
    dbp = new Promise(function (ok, bad) {
      var r = indexedDB.open('arabizer_qnav_saves', 1);
      r.onupgradeneeded = function () { r.result.createObjectStore('saves'); };
      r.onsuccess = function () { ok(r.result); };
      r.onerror = function () { bad(r.error); };
    });
    return dbp;
  }
  function idb(mode, fn) {
    return db().then(function (d) {
      return new Promise(function (ok, bad) {
        var tx = d.transaction('saves', mode), st = tx.objectStore('saves'), res;
        var q = fn(st);
        if (q) q.onsuccess = function () { res = q.result; };
        tx.oncomplete = function () { ok(res); };
        tx.onerror = function () { bad(tx.error); };
      });
    });
  }
  // الحفظ والتحميل لا يحدثان والمحرك متوقف بانتظار ردنا (يتلف ذاكرته): نكمل المحرك أولاً ثم ننفّذهما
  // المحرك قد يكون ما زال يكمل تنفيذ بقية الموقع بعد أمر الحفظ: نعيد المحاولة بعد لحظة بدل إظهار خطأ
  // ننتظر حتى يهدأ المحرك تماماً (لا أوامر معلّقة ولا أحداث منذ لحظة) قبل الحفظ أو التحميل
  function whenIdle(fn, t0) {
    t0 = t0 || Date.now();
    if ((busy() || queue.length || Date.now() - lastEv < 350) && Date.now() - t0 < 15000) {
      setTimeout(function () { whenIdle(fn, t0); }, 120);
      return;
    }
    run(fn);
  }
  var savingNow = 0;
  function putSave(key, tries) {
    tries = tries || 0;
    return new Promise(function (ok) {
      whenIdle(function () {
        var data = null, err = null;
        savingNow = 1;
        try { data = api.saveGame(); } catch (e) { err = e; log('saveGame try ' + tries, e); }
        savingNow = 0;
        if (!data) {
          if (tries < 6) {
            setTimeout(function () { putSave(key, tries + 1).then(ok); }, 250 + tries * 250);
          } else {
            toast('تعذّر الحفظ الآن، حاول مرة ثانية بعد لحظة');
            ok(false);
          }
          return;
        }
        idb('readwrite', function (st) { return st.put({ data: data, time: Date.now() }, key); })
          .then(function () { if (tries) log('saved after retry', tries); if (/^slot/.test(key)) toast('✔ تم الحفظ'); ok(true); },
                function (e) { log('save idb', e); toast('تعذّر حفظ الملف'); ok(false); });
      });
    });
  }
  function getSave(key) {
    return idb('readonly', function (st) { return st.get(key); }).then(function (v) {
      if (!v || !v.data) return false;
      return new Promise(function (ok) {
        whenIdle(function () {
          try { api.loadSave(v.data); ok(true); } catch (e) { log('loadSave', e); ok(false); }
        });
      });
    });
  }
  function slotsInfo() {
    return idb('readonly', function (st) { return st.getAll ? null : null; }).then(function () {
      var ps = [];
      for (var i = 1; i <= SLOTS; i++) {
        (function (i) {
          ps.push(idb('readonly', function (st) { return st.get('slot' + i); }).then(function (v) {
            var label = v ? (i + ' — ' + new Date(v.time).toLocaleString()) : '-empty-';
            if (v && CFG.slotSep) label = label + CFG.slotSep + new Date(v.time).toLocaleString() + CFG.slotSep + '';
            return label;
          }));
        })(i);
      }
      return Promise.all(ps);
    }).catch(function () { var a = []; for (var i = 0; i < SLOTS; i++) a.push('-empty-'); return a; });
  }
  function showSlots(open) {
    slotsInfo().then(function (s) { qspShowSaveSlotsDialog({ open: open, slots: s }); });
  }

  // ---------- الأصوات ----------
  function playFile(path, volume) {
    var key = String(path).toLowerCase();
    var a = sounds[key];
    if (!a) {
      a = new Audio(String(path).replace(/\\/g, '/'));
      sounds[key] = a;
      a.addEventListener('ended', function () { delete sounds[key]; });
    }
    a.volume = muted ? 0 : Math.max(0, Math.min(1, (volume === undefined ? 100 : volume) / 100));
    a._vol = a.volume;
    if (a.paused) { var pr = a.play(); if (pr && pr.catch) pr.catch(function (e) { log('play', path, e); }); }
  }
  function closeFile(path) {
    Object.keys(sounds).forEach(function (k) {
      if (!path || k === String(path).toLowerCase()) { try { sounds[k].pause(); } catch (e) { /* */ } delete sounds[k]; }
    });
  }

  function setTimer(ms) {
    timerMs = ms > 0 ? ms : 500;
    if (timerId) clearInterval(timerId);
    timerId = setInterval(function () {
      if (!state.started || busy() || queue.length) return;
      try { api.execCounter(); } catch (e) {
        log('counter', e);
        if (/out of bounds|unreachable|RuntimeError/.test(String(e))) {
          clearInterval(timerId); timerId = null;
          try { qspMsg('حدث خطأ في محرك اللعبة. أغلق النافذة وشغّلها من جديد، ثم حمّل آخر حفظ.'); } catch (x) { /* */ }
        }
      }
    }, timerMs);
  }

  // ---------- الكائن الذي تنتظره مكتبة qsplib (بدل Awesomium) ----------
  var lib = {
    restartGame: function () {
      if (!api) return;
      closeFile('');
      state.started = true;
      api.restartGame();
      setTimer(timerMs);
    },
    executeAction: function (i) { run(function () { api.selectAction(parseInt(i, 10)); api.execSelectedAction(); }); },
    selectObject: function (i) { run(function () { api.selectObject(parseInt(i, 10)); mark('objs'); }); },
    loadGame: function () { pend.save = null; showSlots(1); },
    saveGame: function () { pend.save = null; showSlots(0); },
    saveSlotSelected: function (slot, open) {
      var cb = pend.save; pend.save = null;
      slot = parseInt(slot, 10);
      if (cb) cb();  // نكمل المحرك أولاً (أمر OPENGAME/SAVEGAME من اللعبة)، ثم نحفظ أو نحمّل بعد أن يفرغ
      if (slot > 0) {
        setTimeout(function () {
          (open ? getSave('slot' + slot) : putSave('slot' + slot)).catch(function (e) { log('save', e); });
        }, 0);
      }
    },
    msgResult: function () { var c = pend.msg; pend.msg = null; if (c) c(); },
    errorResult: function () { /* */ },
    userMenuResult: function (i) { var c = pend.menu; pend.menu = null; if (c) c(parseInt(i, 10)); },
    inputResult: function (t) {
      var c = pend.input; pend.input = null;
      // الأرقام العربية (٠١٢...) والفارسية تتحول لأرقام عادية: اللعبة تفحص المدخلات بـ [0-9]
      t = String(t || '').replace(/[\u0660-\u0669]/g, function (d) { return String(d.charCodeAt(0) - 0x660); })
        .replace(/[\u06F0-\u06F9]/g, function (d) { return String(d.charCodeAt(0) - 0x6F0); }).trim();
      if (c) c(t);
    },
    setInputString: function (t) { try { api.updateUserInput(String(t || '')); } catch (e) { /* */ } },
    runInputString: function () {
      var loc = readVar('$USERCOM');
      if (loc) run(function () { api.execLoc(String(loc)); });
    },
    setMute: function (m) {
      muted = !!m;
      Object.keys(sounds).forEach(function (k) { sounds[k].volume = muted ? 0 : (sounds[k]._vol || 1); });
    },
    alert: function (t) { log('alert', t); },
    openGameFile: function () { }, runDefaultGame: function () { }, selectLocalGameInGamestock: function () { },
    moveTaskToBackground: function () { }
  };
  window.QspLibAwesomium = lib;

  // ---------- اتجاه النص العربي ----------
  // نجعل كل فقرة نصها عربي من اليمين لليسار (حتى تقع علامات الترقيم في مكانها)،
  // دون تغيير اتجاه حاويات التصميم نفسها حتى لا ينقلب ترتيب الواجهة.
  var AR = /[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]/;
  function isInline(el) {
    var d = getComputedStyle(el).display;
    return d === 'inline' || d === 'inline-block' && el.tagName === 'A' || d === 'contents';
  }
  function hasBlockKids(el) {
    for (var c = el.firstElementChild; c; c = c.nextElementSibling) {
      var d = getComputedStyle(c).display;
      if (d === 'block' || d === 'flex' || d === 'grid' || d === 'table' || d === 'list-item') {
        if (c.tagName !== 'P' && c.tagName !== 'BR') return true;
      }
    }
    return false;
  }
  function fixDir(root) {
    root = root || document.body;
    if (!root) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null), n, seen = [];
    while ((n = w.nextNode())) {
      if (!AR.test(n.nodeValue)) continue;
      var el = n.parentElement;
      if (!el || el.closest('script,style')) continue;
      while (el.parentElement && el !== document.body && isInline(el)) el = el.parentElement;
      if (el === document.body || el.getAttribute('data-ar-dir')) continue;
      if (hasBlockKids(el)) {  // حاوية تصميم: نضبط اتجاه المقاطع النصية داخلها فقط
        var t = n.parentElement;
        if (t && t !== el && !t.getAttribute('dir')) t.setAttribute('dir', 'auto');
        continue;
      }
      seen.push(el);
    }
    seen.forEach(function (el) {
      el.setAttribute('data-ar-dir', '1');
      el.setAttribute('dir', 'rtl');
      var ta = getComputedStyle(el).textAlign;
      if (ta === 'left') el.style.textAlign = 'right';
    });
  }
  var dirTimer = null;
  // محرك Awesomium القديم لم يكن يقص الفيديو بحواف الحاوية الدائرية، فظهر مستطيلًا للمطور.
  // في المحرك الحديث تتحول الحاوية (border-radius: 100%) إلى شكل بيضاوي، فنزيل التدوير عن حاويات الفيديو.
  function fixVideos() {
    var vs = document.querySelectorAll('video:not([data-ar-vid]), img:not([data-ar-vid])');
    for (var i = 0; i < vs.length; i++) {
      var v = vs[i];
      if (v.tagName === 'IMG' && !(v.complete && v.offsetWidth)) continue;  // نعيد الفحص بعد تحميل الصورة
      v.setAttribute('data-ar-vid', '1');
      for (var el = v.parentElement, d = 0; el && el !== document.body && d < 5; el = el.parentElement, d++) {
        if (el.clientWidth < 300 || el.clientHeight < 150) continue;  // الأيقونات الصغيرة الدائرية تبقى كما هي
        var r = getComputedStyle(el).borderTopLeftRadius || '';
        var px = parseFloat(r) || 0;
        if (r.indexOf('%') >= 0 ? px >= 25 : px > Math.min(el.clientWidth, el.clientHeight) / 4) el.style.borderRadius = '20px';
      }
    }
  }
  // بعض الألعاب تضع ارتفاع سطر أصغر من الخط (line-height:10px مع خط 17px): إذا التف الرابط لسطرين يتراكب فوق ما قبله
  function fixTightLines() {
    var els = document.body ? document.body.querySelectorAll('a, span, font, b, strong') : [];
    for (var i = 0; i < els.length && i < 3000; i++) {
      var el = els[i];
      if (el.__lhOk || el.getClientRects().length < 2) continue;
      var cs = getComputedStyle(el), lh = parseFloat(cs.lineHeight), fs = parseFloat(cs.fontSize);
      if (lh && fs && lh < fs * 0.9) el.style.lineHeight = '1.2';
      el.__lhOk = 1;
    }
  }
  document.addEventListener('load', function (e) { if (e.target && e.target.tagName === 'IMG') scheduleDir(); }, true);
  function scheduleDir() {
    if (dirTimer) return;
    dirTimer = setTimeout(function () {
      dirTimer = null;
      try { fixDir(); } catch (e) { log('dir', e); }
      try { fixVideos(); } catch (e) { log('vid', e); }
      try { fixTightLines(); } catch (e) { log('lh', e); }
    }, 30);
  }
  try {
    new MutationObserver(scheduleDir).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  } catch (e) { /* */ }

  // ---------- ملاءمة الواجهة لحجم النافذة ----------
  // الواجهة مصممة على مقاس ثابت (من config.xml): نكبّرها أو نصغّرها لتملأ النافذة دون أن ينقص منها شيء
  // كثير من ألعاب QSP تستخدم جزءاً فقط من المقاس المعلن، فنقيس المحتوى الفعلي ونكبّره ليملأ عرض النافذة
  var lastK = 0;
  function contentBox() {
    var vw = window.innerWidth, L = 1e9, R = -1e9, imgB = 0, bigA = 40000, bigW = 0;
    var els = document.body.getElementsByTagName('*');
    for (var i = 0; i < els.length && i < 4000; i++) {
      var el = els[i], r = el.getBoundingClientRect();
      if (r.width < 4 || r.height < 4) continue;
      if (r.width >= vw * 0.9) {
        // صورة تملأ العرض (شاشة عنوان أو خلفية): الواجهة مصممة لتملأ النافذة أصلاً — نرجع للمقاس المعلن
        if (el.tagName === 'IMG' || el.tagName === 'VIDEO' || el.tagName === 'CANVAS' ||
            (getComputedStyle(el).backgroundImage || 'none') !== 'none') return { full: true };
        continue;
      }
      if (el.tagName !== 'IMG' && !el.childElementCount && !(el.textContent || '').trim()) continue;
      var cs = getComputedStyle(el);
      if (cs.visibility === 'hidden' || cs.display === 'none' || cs.position === 'fixed') continue;
      if (r.left < L) L = r.left;
      if (r.right > R) R = r.right;
      if (el.tagName === 'IMG' && r.width * r.height > bigA) { bigA = r.width * r.height; bigW = r.width; imgB = r.bottom; }
    }
    // نحسب حساب الصورة الرئيسية فقط (صورة المشهد العريضة)، لا صور الشبكات والمعارض الصغيرة
    if (R > L && bigW < (R - L) * 0.35) imgB = 0;
    return R > L ? { w: R - L, imgB: imgB ? imgB + window.scrollY : 0 } : null;
  }
  function fitZoom() {
    if (!document.body) return;
    var sz = window.ARABIZER_QNAV_SIZE;
    var de = document.documentElement, old = de.style.zoom;
    de.style.zoom = 1;
    var k = 0, box = null;
    try { box = contentBox(); } catch (e) { /* */ }
    if (box && box.full) box = null;
    if (box && box.w > 200) {
      k = window.innerWidth * 0.96 / box.w;
      if (box.imgB > 0) k = Math.min(k, window.innerHeight * 0.80 / box.imgB);  // الصورة الرئيسية تبقى ظاهرة كاملة
    } else if (sz) {
      k = Math.min(window.innerWidth / sz[0], window.innerHeight / sz[1]);
    }
    if (!(k > 0)) { de.style.zoom = old; return; }
    k = Math.max(0.5, Math.min(k, 2.5));
    if (Math.abs(k - 1) < 0.02) k = 1;
    if (lastK && Math.abs(k - lastK) / lastK < 0.04) k = lastK;  // لا نهتز مع كل تغيير صغير
    lastK = k;
    de.style.zoom = k;
  }
  var fitTimer = null;
  function scheduleFit(ms) { clearTimeout(fitTimer); fitTimer = setTimeout(fitZoom, ms || 250); }
  window.addEventListener('resize', function () { lastK = 0; scheduleFit(120); });
  document.addEventListener('DOMContentLoaded', fitZoom);
  document.addEventListener('load', function (e) { if (e.target && e.target.tagName === 'IMG') scheduleFit(400); }, true);
  setTimeout(fitZoom, 0);
  setTimeout(fitZoom, 1500);

  // ---------- روابط exec: داخل نصوص اللعبة ----------
  document.addEventListener('click', function (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
    if (!a) return;
    var href = a.getAttribute('href') || '';
    if (/^exec:/i.test(href)) {
      ev.preventDefault(); ev.stopPropagation();
      var code = href.substr(5);
      try { code = decodeURIComponent(code); } catch (e) { /* */ }
      code = code.replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
      if (pend.msg || pend.menu || pend.input) return;
      log('exec', code.substr(0, 120));
      run(function () { api.execCode(code); });
    } else if (/^https?:/i.test(href)) {
      ev.preventDefault();
      try { window.open(href, '_blank'); } catch (e) { /* */ }
    }
  }, true);

  // المحرك يعلّق التنفيذ ثم يكمل بعد استدعاء الرد: نستدعيه بعد انتهاء الحدث لا داخله
  // ردود فورية (صوت، إصدار، حفظ): نرد على المحرك في نفس اللحظة بدل التأجيل. التأجيل يجعل المحرك «ينام» ثم يستيقظ،
  // وهذا في محرك QSP 5.8 يطلق خطأ فارغاً ويترك الذاكرة بحالة تالفة (memory access out of bounds عند الحفظ لاحقاً)
  function now(fn, arg) { lastEv = Date.now(); try { fn(arg); } catch (e) { log('callback', e); } }
  function later(fn, arg) { setTimeout(function () { try { fn(arg); } catch (e) { log('callback', e); } }, 0); }

  // المحرك يتوقف مؤقتاً بانتظار ردودنا (صوت، رسالة، انتظار...): لا نبدأ أمراً جديداً قبل أن يكمل،
  // وإلا يتداخل التنفيذ ويظهر «Unknown error». الأوامر التي تأتي أثناءه تُنفّذ بعده بالترتيب.
  var waiting = 0, queue = [], lastEv = 0;
  function hold(cb) {
    waiting++;
    lastEv = Date.now();
    var used = false;
    return function (v) {
      if (used) return;
      used = true;
      waiting = Math.max(0, waiting - 1);
      try { cb(v); } catch (e) { log('callback', e); }
      setTimeout(drain, 0);
    };
  }
  // المحرك متوقف في منتصف تنفيذ (ينتظر رداً أو يكمل بعده): أي استدعاء له الآن يتلف ذاكرته.
  // عدّاد الردود وحده لا يكفي: بعد الرد يكمل المحرك تنفيذه، فنسأل المحرك نفسه.
  function engineBusy() {
    try { var A = api && api.module && api.module.Asyncify; return !!(A && A.currData); } catch (e) { return false; }
  }
  function busy() { return waiting > 0 || engineBusy(); }
  var drainTimer = null;
  function scheduleDrain() {
    if (drainTimer) return;
    drainTimer = setTimeout(function () { drainTimer = null; drain(); }, 60);
  }
  function drain() {
    while (!busy() && queue.length) {
      var f = queue.shift();
      try { f(); } catch (e) { log('queued', e); }
    }
    if (queue.length) scheduleDrain();
  }
  function run(f) {
    if (busy()) { queue.push(f); scheduleDrain(); return; }
    try { f(); } catch (e) { log('run', e); }
    drain();
  }

  // ---------- تشغيل المحرك ----------
  function bindEngine() {
    api.on('main_changed', function (t) { state.main = t || ''; mark('main'); });
    api.on('stats_changed', function (t) { state.vars = t || ''; mark('vars'); });
    api.on('actions_changed', function (a) { state.acts = a || []; mark('acts'); });
    api.on('objects_changed', function (o) { state.objs = o || []; mark('objs'); });
    api.on('panel_visibility', function (type, shown) {
      var v = shown ? 1 : 0;
      if (type === 4) skin.showActs = v; else if (type === 8) skin.showObjs = v;
      else if (type === 2) skin.showVars = v; else if (type === 16) skin.showInput = v;
      mark('skin');
    });
    api.on('user_input', function (t) { try { qspSetInputString(t || ''); } catch (e) { /* */ } });
    api.on('error', function (e) {
      log('QSP error', JSON.stringify(e));
      if (savingNow) return;  // خطأ أثناء محاولة حفظ: نعيد المحاولة بأنفسنا بدل إزعاج اللاعب
      try { qspError({ desc: e.description, loc: e.location, actIndex: e.actionIndex, line: e.line }); } catch (x) { /* */ }
    });
    api.on('menu', function (items, select) {
      flush();
      pend.menu = hold(select);
      qspMenu((items || []).map(function (m) { return { desc: fixHtml(m.name), image: m.image || '' }; }));
    });
    api.on('msg', function (text, closed) { flush(); pend.msg = hold(closed); qspMsg(fixHtml(text)); });
    api.on('input', function (text, onInput) { flush(); pend.input = hold(onInput); qspInput(fixHtml(text)); });
    api.on('version', function (type, cb) { now(cb, type === 'platform' ? 'Mac' : 'Quest Navigator'); });
    api.on('wait', function (ms, done) { flush(); setTimeout(hold(done), ms); });
    api.on('timer', function (ms) { setTimer(ms); });
    api.on('view', function (path) { flush(); try { qspView(String(path || '').replace(/\\/g, '/')); } catch (e) { /* */ } });
    api.on('open_game', function (path, isNew, done) {
      done = hold(done);
      fetch(String(path).replace(/\\/g, '/')).then(function (r) { return r.arrayBuffer(); })
        .then(function (b) { api.openGame(b, isNew); later(done); })
        .catch(function (e) { log('open_game', path, e); later(done); });
    });
    api.on('save_game', function (path, done) {
      if (path) { now(done); setTimeout(function () { putSave('file:' + path).catch(log); }, 0); return; }
      // نكمل المحرك فوراً ثم نعرض نافذة الخانات: لا يبقى متوقفاً طوال اختيارك (وإلا يتلف مع المؤقت والأصوات)
      now(done); pend.save = null; setTimeout(function () { flush(); showSlots(0); }, 0);
    });
    api.on('load_save', function (path, done) {
      if (path) { now(done); setTimeout(function () { getSave('file:' + path).catch(log); }, 0); return; }
      now(done); pend.save = null; setTimeout(function () { flush(); showSlots(1); }, 0);
    });
    api.on('is_play', function (f, cb) { var a = sounds[String(f).toLowerCase()]; now(cb, !!(a && !a.paused)); });
    api.on('play_file', function (p, vol, done) { try { playFile(p, vol); } catch (e) { log('play', e); } now(done); });
    api.on('close_file', function (p, done) { closeFile(p); now(done); });
    api.on('system_cmd', function (cmd) {
      cmd = String(cmd || '');
      if (/^js:/i.test(cmd)) { try { qspExecJS(cmd.substr(3)); } catch (e) { log('js', e); } }
    });
  }

  window.arabizerQnavStart = function (initQspEngine) {
    Promise.all([
      fetch(CFG.wasm).then(function (r) { return r.arrayBuffer(); }),
      fetch(CFG.game).then(function (r) { return r.arrayBuffer(); })
    ]).then(function (res) {
      // الإصدارات القديمة من المحرك تأخذ رابط ملف wasm، والحديثة تأخذ محتواه
      return initQspEngine(res[0]).catch(function () { return initQspEngine(CFG.wasm); }).then(function (a) {
        api = a;
        window.arabizerQspApi = a;
        bindEngine();
        api.openGame(res[1], true);
        log('engine', api.version(), 'game loaded');
        // مكتبة qsplib تبدأ اللعبة بنفسها (qspLibOnInitApi → restartGame)
        if (typeof onWebDeviceReady === 'function') onWebDeviceReady();
      });
    }).catch(function (e) {
      log('start failed', e);
      document.body.insertAdjacentHTML('afterbegin',
        '<div style="position:fixed;z-index:99999;top:0;left:0;right:0;padding:12px;background:#a00;color:#fff;font:14px sans-serif">' +
        'تعذر تشغيل اللعبة: ' + escapeHtml(String(e && e.message || e)) + '</div>');
    });
  };
})();
'''


def qnav_skin_html(qsp_path):
    """واجهة Quest Navigator المرفقة مع اللعبة (gameAwesomium.html بجوار ملف اللعبة ومكتبة qsplib)."""
    if not qsp_path:
        return None
    sc = os.path.dirname(os.path.abspath(qsp_path))
    if not os.path.isdir(os.path.join(os.path.dirname(sc), "qsplib", "js")):
        return None
    for n in ("gameAwesomium.html", "gameAIR.html", "game.html"):
        f = os.path.join(sc, n)
        if os.path.isfile(f):
            return f
    return None


def qnav_engine_dir():
    return os.path.join(CACHE_DIR, "qnav", "engine-" + QNAV_ENGINE_VER)


def ensure_qnav_engine():
    """ينزّل محرك QSP الرسمي (@qsp/wasm-engine) مرة واحدة."""
    import tarfile
    import shutil
    d = qnav_engine_dir()
    if os.path.isfile(os.path.join(d, "qsp-engine.wasm")) and os.path.isfile(os.path.join(d, "wasm-engine.modern.js")):
        return d
    tgz = os.path.join(CACHE_DIR, "downloads", "qsp-wasm-engine.tgz")
    download("https://registry.npmjs.org/@qsp/wasm-engine/-/wasm-engine-%s.tgz" % QNAV_ENGINE_VER, tgz, timeout=60,
             curl_timeout=300)
    tmp = d + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    with tarfile.open(tgz, "r:gz") as t:
        for m in t.getmembers():
            if m.isfile() and m.name.startswith("package/dist/") and "/" not in m.name[len("package/dist/"):] \
                    and not m.name.endswith((".map", ".d.ts", ".d.cts")):
                with t.extractfile(m) as src, open(os.path.join(tmp, os.path.basename(m.name)), "wb") as dst:
                    shutil.copyfileobj(src, dst)
    shutil.rmtree(d, ignore_errors=True)
    os.replace(tmp, d)
    try:
        os.remove(tgz)
    except OSError:
        pass
    return d


def _qnav_refs(page):
    return [m for m in re.findall(r"""(?:src|href)\s*=\s*["']([^"'#][^"']*)["']""", page)
            if not re.match(r"(?i)(exec:|https?:|data:|javascript:|mailto:)", m)]


def _qnav_page_source(skin_html, sc, assets):
    """صفحة واجهة اللعبة. إذا كانت ملفات تصميمها (skins/...) ناقصة من التحميل، نستخدم أحد التصاميم المرفقة
    في assets/skins بعد تصحيح مساراتها، بدل صفحة بيضاء."""
    page = open(skin_html, encoding="utf-8-sig", errors="replace").read()
    missing = [r for r in _qnav_refs(page) if not os.path.exists(os.path.normpath(os.path.join(sc, r)))]
    if not any(r.replace("\\", "/").lower().startswith(("skins/", "../standalone_content/skins/")) for r in missing):
        return page
    alt = None
    for name in ("default", "classic"):
        f = os.path.join(assets, "skins", name, "gameAwesomium.html")
        if os.path.isfile(f):
            alt = f
            break
    if not alt:
        for f in sorted(glob.glob(os.path.join(assets, "skins", "*", "gameAwesomium.html"))):
            alt = f
            break
    if not alt:
        return page
    base = os.path.dirname(alt)
    page = open(alt, encoding="utf-8-sig", errors="replace").read()

    def fix(m):
        ref = m.group(2)
        if re.match(r"(?i)(#|exec:|https?:|data:|javascript:|mailto:)", ref):
            return m.group(0)
        if os.path.exists(os.path.normpath(os.path.join(sc, ref))):
            return m.group(0)
        cands = [os.path.join(base, ref)]
        if ref.startswith("../standalone_content/"):
            cands.append(os.path.join(base, ref[len("../standalone_content/"):]))
        for c in cands:
            c = os.path.normpath(c)
            if os.path.exists(c):
                return m.group(1) + os.path.relpath(c, sc).replace(os.sep, "/") + m.group(3)
        return m.group(0)
    page = re.sub(r"""((?:src|href)\s*=\s*["'])([^"']+)(["'])""", fix, page)
    return page


def prepare_qnav(skin_html, qsp_path):
    """يجهّز اللعبة لتعمل في NW.js بواجهتها الأصلية. يعيد مجلد التطبيق (assets)."""
    import shutil
    import hashlib
    sc = os.path.dirname(os.path.abspath(skin_html))
    assets = os.path.dirname(sc)
    eng = ensure_qnav_engine()
    hd = os.path.join(sc, "_arabizer_qnav")
    mark = os.path.join(hd, "engine_version.txt")
    try:
        old_ver = open(mark).read().strip()
    except OSError:
        old_ver = ""
    if old_ver != QNAV_ENGINE_VER:
        shutil.rmtree(hd, ignore_errors=True)
    os.makedirs(hd, exist_ok=True)
    with open(mark, "w") as f:
        f.write(QNAV_ENGINE_VER)
    for n in os.listdir(eng):
        src, dst = os.path.join(eng, n), os.path.join(hd, n)
        if not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(src):
            shutil.copyfile(src, dst)
    with open(os.path.join(hd, "host.js"), "w", encoding="utf-8") as f:
        f.write(QNAV_HOST_JS)
    w, h, title = 1280, 720, os.path.basename(os.path.dirname(assets)) or "QSP"
    cx = ""
    try:
        cx = open(os.path.join(sc, "config.xml"), encoding="utf-8", errors="replace").read()
        m = re.search(r'width\s*=\s*"?(\d+)', cx)
        w = int(m.group(1)) if m else w
        m = re.search(r'height\s*=\s*"?(\d+)', cx)
        h = int(m.group(1)) if m else h
        m = re.search(r'title\s*=\s*"([^"]+)"', cx)
        title = m.group(1) if m else title
    except OSError:
        pass
    saves = os.path.join(CACHE_DIR, "qnav_saves", hashlib.md5(os.path.abspath(qsp_path).encode("utf-8")).hexdigest()[:12])
    game_rel = os.path.relpath(qsp_path, sc).replace(os.sep, "/")
    try:  # المحرك 5.8: نشغّل نسخة بقواعد 5.7 التي صُنعت عليها اللعبة
        qsp57_compat_file(qsp_path, os.path.join(hd, "game57.qsp"))
        game_rel = "_arabizer_qnav/game57.qsp"
    except Exception:  # noqa
        pass
    slots, sep = 10, ""
    try:
        m = re.search(r'gameslotsnumber\s*=\s*"?(\d+)', cx)
        slots = max(3, min(200, int(m.group(1)))) if m else 10
    except Exception:  # noqa
        pass
    try:  # نسخ معدّلة من qsplib تقرأ اسم الحفظ ونوعه من نص الخانة مفصولة بـ ∧∨
        if "∧∨" in open(os.path.join(assets, "qsplib", "js", "api.js"), encoding="utf-8", errors="replace").read():
            sep = "∧∨"
    except OSError:
        pass
    cfg = {"game": game_rel, "wasm": "_arabizer_qnav/qsp-engine.wasm", "slots": slots, "slotSep": sep,
           "saves": saves, "title": title, "livePort": LIVE_PORT}
    try:  # ترجمة احتياطية تلقائية للنصوص التي فاتت التعريب (تُطفأ من قائمة اللعبة)
        d = os.path.dirname(os.path.abspath(qsp_path))
        for _ in range(7):
            e_ = lib_get(d)
            if e_:
                cfg["liveTr"] = e_.get("live_tr", True) is not False
                break
            d = os.path.dirname(d)
    except Exception:  # noqa
        pass
    page = _qnav_page_source(skin_html, sc, assets)
    dm_tag = ""
    # تعريب واجهة مرسومة كصور (أزرار القائمة): ملف CSS خاص باللعبة يُحفظ مع نسخها الاحتياطية
    try:
        d = os.path.dirname(os.path.abspath(qsp_path))
        for _ in range(6):
            ov = os.path.join(d, BACKUP_DIR, "qnav_overlay.css")
            if os.path.isfile(ov):
                dm_tag += "<style>\n" + open(ov, encoding="utf-8").read().replace("</", "<\\/") + "\n</style>\n"
                break
            d = os.path.dirname(d)
    except OSError:
        pass
    try:
        dm = qnav_display_map(qsp_path)
        if dm:
            with open(os.path.join(hd, "dmap.js"), "w", encoding="utf-8") as f:
                f.write("window.ARABIZER_DMAP=" + json.dumps(dm, ensure_ascii=False) + ";")
            dm_tag = '<script src="_arabizer_qnav/dmap.js"></script>\n'
    except Exception as ex:  # noqa
        print("dmap:", ex)
    inject = (dm_tag + '<script>window.ARABIZER_QNAV=%s;</script>\n'
              '<script src="_arabizer_qnav/host.js"></script>\n'
              '<script type="module">import {initQspEngine} from "./_arabizer_qnav/wasm-engine.modern.js";\n'
              'function go(){arabizerQnavStart(initQspEngine);}\n'
              'if (document.readyState === "complete") go(); else window.addEventListener("load", go);</script>\n'
              % json.dumps(cfg, ensure_ascii=False))
    page = re.sub(r"(?i)</body>", lambda m: inject + m.group(0), page, count=1) if re.search(r"(?i)</body>", page) \
        else page + inject
    # بعض الألعاب عدّلت مكتبة qsplib لتستخدم require('fs') من مشغّلها (Awesomium/Node): نوفّر بديلاً فارغاً
    # حتى لا يتوقف ملف api.js كله عند هذا السطر (فتختفي نوافذ الحفظ وغيرها)
    shim = ('<script>if (typeof require === "undefined") { window.require = function (m) { return {}; }; }'
            'window.ARABIZER_QNAV_SIZE = [%d, %d];</script>\n' % (w, h))
    page = re.sub(r"(?i)<head[^>]*>", lambda m: m.group(0) + "\n" + shim, page, count=1) \
        if re.search(r"(?i)<head[^>]*>", page) else shim + page
    with open(os.path.join(sc, "arabizer_qnav.html"), "w", encoding="utf-8") as f:
        f.write(page)
    ww, wh = w, h
    try:  # نافذة اللعبة لا تتجاوز الشاشة (بعض الألعاب مصممة على 1920×1080)، والواجهة تُصغَّر داخلها
        from PySide6 import QtGui
        g = QtGui.QGuiApplication.primaryScreen().availableGeometry()
        k = min(1.0, (g.width() - 40) / float(w), (g.height() - 60) / float(h))
        ww, wh = int(w * k), int(h * k)
    except Exception:  # noqa
        pass
    pkg = {"name": "arabizer-qnav-" + hashlib.md5(assets.encode("utf-8")).hexdigest()[:8],
           "main": os.path.basename(sc) + "/arabizer_qnav.html",
           "window": {"title": title, "width": ww, "height": wh, "min_width": 640, "min_height": 400,
                      "resizable": True, "position": "center"},
           "nodejs": False,  # صفحة متصفح عادية: محرك QSP يعمل كما في المتصفح
           "chromium-args": "--autoplay-policy=no-user-gesture-required"}
    with open(os.path.join(assets, "package.json"), "w", encoding="utf-8") as f:
        json.dump(pkg, f, ensure_ascii=False, indent=1)
    return assets


def qnav_harvest_livetr(logp):
    """ترجمات «الترجمة الاحتياطية التلقائية» من آخر تشغيل (في سجل المشغّل) تُضاف لذاكرة ترجمة اللعبة."""
    try:
        txt = open(logp, encoding="utf-8", errors="replace").read()
    except OSError:
        return 0
    m = re.search(r"^# qsp (.+)$", txt, re.M)
    if not m:
        return 0
    mem = {}
    for mm in re.finditer(r'ARABIZER_LIVETR (\[.*?\])", source:', txt, re.S):
        try:
            k, v = json.loads(mm.group(1))
        except Exception:  # noqa
            continue
        if isinstance(k, str) and isinstance(v, str) and k.strip() and has_arabic(v):
            mem[k.strip()] = v
    if not mem:
        return 0
    d = os.path.dirname(m.group(1).strip())
    for _ in range(7):
        if os.path.isdir(os.path.join(d, BACKUP_DIR)):
            try:
                return tr_merge_into(d, mem)
            except Exception as ex:  # noqa
                print("livetr:", ex)
                return 0
        d = os.path.dirname(d)
    return 0


def run_qnav(skin_html, qsp_path, nw):
    import subprocess
    import hashlib
    app = prepare_qnav(skin_html, qsp_path)
    prof = os.path.join(CACHE_DIR, "nwjs_profiles", "qnav_" + hashlib.md5(app.encode("utf-8")).hexdigest()[:12])
    os.makedirs(prof, exist_ok=True)
    logp = os.path.join(CACHE_DIR, "logs", "qnav.log")
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    qnav_harvest_livetr(logp)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    lf.write("# qsp %s\n" % os.path.abspath(qsp_path))
    cmd = [nw, "--user-data-dir=" + prof, "--autoplay-policy=no-user-gesture-required", "--enable-logging=stderr", app]
    lf.write("$ %s\n" % " ".join(cmd))
    lf.flush()
    p = subprocess.Popen(cmd, cwd=app, stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p


def mkxpz_home():
    return os.path.join(CACHE_DIR, "mkxpz")


def find_mkxpz():
    exe = os.path.join(mkxpz_home(), "Z-universal.app", "Contents", "MacOS", "Z-universal")
    return exe if os.path.isfile(exe) else None


def _unzip_to(arc, dest):
    import shutil
    import subprocess
    os.makedirs(dest, exist_ok=True)
    if sys.platform == "darwin":
        r = subprocess.run(["/usr/bin/ditto", "-x", "-k", arc, dest], capture_output=True, timeout=1800)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
        subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", dest], capture_output=True, timeout=600)
    else:
        import zipfile
        with zipfile.ZipFile(arc) as z:
            for zi in z.infolist():
                z.extract(zi, dest)
                mode = (zi.external_attr >> 16) & 0o777
                if mode:
                    try:
                        os.chmod(os.path.join(dest, zi.filename), mode)
                    except OSError:
                        pass
    shutil.rmtree(os.path.join(dest, "__MACOSX"), ignore_errors=True)


def install_mkxpz(progress=None, step=print):
    """يحمّل mkxp-z (نسخة مجهزة لماك بمعالجات Apple وIntel) مع ترقيعات التوافق Kawariki (مرة واحدة، 35 ميغابايت)."""
    home = mkxpz_home()
    step("⏳ تحميل محرك mkxp-z (مرة واحدة لكل ألعاب RPG Maker XP/VX/Ace)...")
    arc = download(MKXPZ_BASE + "Z-universal.zip", os.path.join(CACHE_DIR, "downloads", "Z-universal.zip"), progress)
    step("⏳ فك الضغط...")
    import shutil
    shutil.rmtree(os.path.join(home, "Z-universal.app"), ignore_errors=True)
    _unzip_to(arc, home)
    try:
        k = download(MKXPZ_BASE + "kawariki.zip", os.path.join(CACHE_DIR, "downloads", "kawariki.zip"), progress)
        shutil.rmtree(os.path.join(home, "kawariki"), ignore_errors=True)
        _unzip_to(k, home)
    except Exception:  # noqa — الترقيعات اختيارية
        pass
    exe = find_mkxpz()
    if not exe:
        raise RuntimeError("لم أجد mkxp-z بعد فك الضغط")
    os.chmod(exe, os.stat(exe).st_mode | 0o111)
    for a in (arc,):
        try:
            os.remove(a)
        except OSError:
            pass
    return exe


def rgss_version(root):
    """1 = XP، 2 = VX، 3 = VX Ace (من Game.ini ثم الأرشيف ثم ملفات البيانات)."""
    ini = os.path.join(root, "Game.ini")
    try:
        t = open(ini, encoding="utf-8", errors="replace").read()
        m = re.search(r"(?im)^\s*Library\s*=.*?RGSS(\d)", t)
        if m:
            return int(m.group(1))
    except OSError:
        pass
    for n, v in (("Game.rgss3a", 3), ("Game.rgss2a", 2), ("Game.rgssad", 1)):
        if os.path.isfile(os.path.join(root, n)) or os.path.isfile(os.path.join(root, BACKUP_DIR, n)):
            return v
    for ext, v in ((".rvdata2", 3), (".rvdata", 2), (".rxdata", 1)):
        if os.path.isfile(os.path.join(root, "Data", "Scripts" + ext)):
            return v
    return 3


def rgss_needs_rtp(root, ver):
    """هل تعتمد اللعبة على حزمة RTP (صور وأصوات المحرك غير المرفقة باللعبة)؟"""
    try:
        t = open(os.path.join(root, "Game.ini"), encoding="utf-8", errors="replace").read()
        if not re.search(r"(?im)^\s*RTP\d?\s*=\s*\S", t):
            return False
    except OSError:
        return False
    probe = "Graphics/Windowskins" if ver == 1 else "Graphics/System/Window.png"
    if os.path.exists(os.path.join(root, *probe.split("/"))):
        return False
    for n in RGSS_ARCHIVES:
        a = os.path.join(root, n)
        if os.path.isfile(a):
            try:
                if any(x.lower().startswith(probe.lower()) for x, *_ in rgss_list(a)):
                    return False
            except Exception:  # noqa
                pass
    return True


def find_rtp(ver):
    want = RTP_NAMES.get(ver, "RPGVXace").lower()
    base = os.path.join(mkxpz_home(), "RTP")
    for d, dirs, _f in os.walk(base):
        for x in dirs:
            if x.lower() == want:
                return os.path.join(d, x)
        if d.count(os.sep) - base.count(os.sep) > 2:
            dirs[:] = []
    return None


def install_rtp(progress=None, step=print):
    """حزمة RTP لألعاب RPG Maker XP/VX/Ace التي تعتمد عليها (مرة واحدة، حوالي 250 ميغابايت)."""
    step("⏳ تحميل حزمة RTP (صور وأصوات المحرك، مرة واحدة لكل الألعاب)...")
    arc = download(MKXPZ_BASE + "RTP.zip", os.path.join(CACHE_DIR, "downloads", "RTP.zip"), progress)
    step("⏳ فك الضغط...")
    import shutil
    dest = os.path.join(mkxpz_home(), "RTP")
    shutil.rmtree(dest, ignore_errors=True)
    _unzip_to(arc, dest)
    try:
        os.remove(arc)
    except OSError:
        pass
    if not find_rtp(3) and not find_rtp(1):
        raise RuntimeError("لم أجد مجلدات RTP بعد فك الضغط")
    return dest


def run_mkxpz(root, ver, exe):
    import subprocess
    cfgp = os.path.join(os.path.dirname(os.path.dirname(exe)), "Game", "mkxp.json")
    os.makedirs(os.path.dirname(cfgp), exist_ok=True)
    conf = {"gameFolder": root, "rgssVersion": int(ver or 0), "winResizable": True, "fixedAspectRatio": True,
            "smoothScaling": 1, "enableReset": True, "allowSymlinks": True,
            "dataPathOrg": "GameArabizer", "dataPathApp": re.sub(r"\W+", "_", os.path.basename(root))[:40] or "game"}
    rtp = find_rtp(ver) if rgss_needs_rtp(root, ver) else None
    if rtp:
        conf["RTP"] = [rtp]
    pre = os.path.join(mkxpz_home(), "kawariki", "preload.rb")
    if os.path.isfile(pre):
        conf["preloadScript"] = [pre]
    with open(cfgp, "w", encoding="utf-8") as f:
        json.dump(conf, f, ensure_ascii=False, indent=2)
    logp = os.path.join(CACHE_DIR, "logs", "mkxpz_%s.log" % re.sub(r"\W+", "_", os.path.basename(root))[:60])
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    cmd = [exe, root]
    lf.write("$ %s\n%s\n" % (" ".join(cmd), json.dumps(conf, ensure_ascii=False)))
    lf.flush()
    p = subprocess.Popen(cmd, cwd=root, stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p


def is_rgss_folder(root, names=None):
    names = names if names is not None else (os.listdir(root) if os.path.isdir(root) else [])
    if "Game.ini" not in names:
        return False
    if any(n in names for n in RGSS_ARCHIVES):
        return True
    d = os.path.join(root, "Data")
    return any(os.path.isfile(os.path.join(d, "Scripts" + e)) for e in (".rvdata2", ".rvdata", ".rxdata"))


def wine_kill_stale(wine):
    """يغلق جلسات Wine العالقة: سبب «Created new window in existing browser session» واللعبة لا تظهر."""
    ws = os.path.join(os.path.dirname(wine), "wineserver")
    if os.path.isfile(ws):
        env = os.environ.copy()
        env.setdefault("WINEPREFIX", wine_prefix())
        _run([ws, "-k"], 20, env)
        time.sleep(0.5)


