# @arabizer-part indent=0
# ---------------- «حسّن عبر المحادثة»: دفعات يلصقها اللاعب في محادثة مجانية وينسخ ردها، بلا مفتاح ----------------
# البرنامج لا يكتب في المحادثة ولا يقرأ صفحتها: شروط Copilot وDeepSeek تمنع الاستخدام الآلي (DECISIONS.md)
CHAT_SITES = (("DeepSeek", "https://chat.deepseek.com/"), ("Copilot", "https://copilot.microsoft.com/"))
CHAT_SIZES = (20, 40, 80)


def _chat_seen_path(root):
    return refused_path(root)[:-5] + ".chat.json"


def _chat_seen_load(root):
    """ما مرّ على المحادثة (حُسّن، أو رُفض، أو أعادته كما هو): لا يُعرض مرة ثانية."""
    try:
        return set(json.load(open(_chat_seen_path(root), encoding="utf-8")))
    except Exception:  # noqa
        return set()


def _chat_worth(s):
    """جملة يفيدها السياق، لا كلمة قائمة ولا اسم (لها ترجمة ثابتة)."""
    t = s.strip()
    long_ = len(t) >= 6 if _CJK_RX.search(t) else len(t) >= 12 and " " in t
    return long_ and known_ui(s) is None and not looks_like_name(s)


def chat_parse(text, code):
    """ردود الدفعة code من نص منسوخ: {رقم الجملة: ترجمتها}. النسخ من صفحة المحادثة قد يغيّر علامات الاقتباس أو يقطع
    الآخر، والنموذج قد ينسى تهريب علامة داخل الجملة: ما لم يكتمل يُترك ولا يُكتب ناقصاً."""
    key = re.compile(r"[\"“”„]?\b%s-(\d+)[\"“”]?\s*[:：]\s*" % re.escape(code))
    a, b = text.find("{"), text.rfind("}")
    if 0 <= a < b:
        try:
            d = json.loads(text[a:b + 1])
            got = {int(k.split("-")[1]): v for k, v in d.items()
                   if isinstance(v, str) and re.fullmatch(re.escape(code) + r"-\d+", k)}
            if got:
                return got
        except (ValueError, AttributeError):
            pass
    parts, out = key.split(text), {}
    for n, raw in zip(parts[1::2], parts[2::2]):
        raw = re.split(r"\n\s*(?:\}|```)", raw)[0].strip()
        m = re.fullmatch(r"[\"“„](.*)[\"”“]\s*,?\s*\}?", raw, re.S)
        if not m:
            continue
        v = re.sub(r'(?<!\\)"', r'\\"', m.group(1)).replace("\n", "\\n")
        try:
            out[int(n)] = json.loads('"%s"' % v)
        except ValueError:
            continue
    return out


class ChatRefine:
    """جلسة لعبة واحدة: prompt() الدفعة الحالية، feed() الرد، skip() تخطيها، save() يكتب في اللعبة."""

    def __init__(self, root, cfg):
        self.root, self.cfg = root, cfg
        self.quiet = Callbacks(log=lambda m: None, status=lambda m: None)
        self.info, self.proj = load_project(root, self.quiet)
        card_ensure(root, self.proj)
        self.tr = make_translator(cfg, root)
        self.lock = threading.Lock()
        e, seen, mine = lib_get(root) or {}, _chat_seen_load(root), manual_load(root)
        drafts, refused = drafts_load(root), refused_load(root)
        # حسّنتها خدمة من قبل ← لا يبقى إلا ما لم يصله الدور أو ما رفضته
        some = e.get("refined_with") not in (None, "", "chat") or e.get("refine_some")
        self.todo = [s for s in dict.fromkeys(self.proj.sources())
                     if s not in seen and s not in mine and self.proj.memory.get(s)
                     and (s in refused or (_chat_worth(s) and (s in drafts or not some)))]
        self.todo.sort(key=lambda s: s not in refused)  # ثابت: ترتيب المشهد يبقى
        self.sent, self.code, self.items, self.text, self.size = [], "", {}, "", 0
        self.got, self.no, self.kept, self.done = {}, set(), set(), 0

    def left(self):
        return len(self.todo)

    def prompt(self, size=40):
        """نص الدفعة الحالية جاهزاً للصق، أو "" إن انتهت الجمل. النص نفسه حتى يصل ردها أو يتغير حجمها."""
        if self.code and size == self.size:
            return self.text
        self.sent, room = [], 200 * size
        for s in self.todo[:size]:
            room -= len(s)
            if self.sent and room < 0:
                break
            self.sent.append(s)
        self.code, self.size = "", size
        if not self.sent:
            return ""
        import hashlib
        h = hashlib.md5("\x00".join(self.sent).encode("utf-8")).hexdigest()
        self.code = "".join(chr(97 + int(x, 16)) for x in h[:3])  # يميّز رد هذه الدفعة من رد قديم في الحافظة
        self.items = {n: (s,) + self.tr._mask(s) for n, s in enumerate(self.sent, 1)}
        self.text = self.tr._prompt(chat=True, masked=[m for _, m, _ in self.items.values()]) + "\n\n" + json.dumps(
            {"%s-%d" % (self.code, n): m for n, (_, m, _) in self.items.items()}, ensure_ascii=False, indent=0)
        return self.text

    def feed(self, text):
        """رد المحادثة. يعيد None إن لم يكن رد هذه الدفعة، أو {ok, refused, same, missing}."""
        if not self.code or not text:
            return None
        ans = {n: v for n, v in chat_parse(text, self.code).items() if n in self.items}
        if not ans or all(v.strip() == self.items[n][1].strip() for n, v in ans.items()):
            return None  # نص آخر، أو الدفعة نفسها قبل ترجمتها
        got, no, same = {}, set(), set()
        for n, o in ans.items():
            src, masked, toks = self.items[n]
            if ai_reply_bad(self.tr._unglos(masked), self.tr._unglos(o)):
                no.add(src)
                continue
            t = restore_tokens(o, toks)
            if t is None or not has_arabic(self.tr._unglos(t)) or marks_only(self.tr._unglos(t)):
                same.add(src)  # أعادها كما هي (استثناء القاصرين) أو أضاع رمزاً: تبقى ترجمتها السابقة
            else:
                got[src] = self.tr.finish_tr(src, t)
        self._take(got, no, same)
        return {"ok": len(got), "refused": len(no), "same": len(same), "missing": len(self.sent) - len(ans)}

    def skip(self):
        """رفضت المحادثة الدفعة كلها: تبقى ترجمتها السابقة، ولا تُعرض من جديد."""
        self._take({}, set(self.sent), set())

    def _take(self, got, no, same):
        with self.lock:
            self.got.update(got)
            self.no |= no
            self.kept |= same
        over = set(got) | no | same
        sent = set(self.sent)
        # ما نسيه النموذج من الدفعة يعود آخر القائمة
        self.todo = [s for s in self.todo if s not in sent] + [s for s in self.sent if s not in over]
        self.done += len(got)
        self.code = ""

    def save(self):
        """يكتب ما وصل في اللعبة. يعيد False إن أُزيل تعريبها."""
        with self.lock:
            got, no, same = self.got, self.no, self.kept
            self.got, self.no, self.kept = {}, set(), set()
            if _refine_blocked(self.root):
                return False
            mine = manual_load(self.root)
            cast = cast_learn(self.proj.memory) if got else {}
            got = {s: cast_fix(s, t, cast) for s, t in got.items() if s not in mine}
            have = set(self.proj.sources())
            self.proj.memory.update(got)
            self.proj.memory.update({s: t for s, t in mine.items() if s in have})
            if got:
                save_project(self.info, self.proj, self.cfg, self.quiet)
            over = set(got) | no | same
            drafts_save(self.root, drafts_load(self.root) - over)
            refused_mark(self.root, add=no, drop=got)
            p = _chat_seen_path(self.root)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            _write_text(p, json.dumps(sorted(_chat_seen_load(self.root) | over), ensure_ascii=False))
            if self.done and not self.todo and not (lib_get(self.root) or {}).get("refined_with"):
                lib_set(self.root, refined_with="chat")
            return True
