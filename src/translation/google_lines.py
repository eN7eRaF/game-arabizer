# @arabizer-part indent=0
# ---------------- كيف تصل الجملة إلى Google: الاسم كلمةً لا رمزاً، والجملة المقسومة سطراً واحداً، وبلا تأتأة ----------------
# قياس 2027-01-01 على 92 جملة من ألعاب المستخدم: الرمز مكان الاسم يضيّع التأنيث وترتيب الكلام، وكل سطر وحده يُترجم جملةً
# ناقصة، و«Y-You» تُقرأ «نعم». ما لم يُعرف فيه مكان الاسم أو السطر يُعاد بالطريقة القديمة، فلا يضيع اسم ولا وسم.
_STUTTER = re.compile(r"(?<![\w'’\-⟧])([A-Za-z])-(?:\1-)*(?:(\1[A-Za-z]+|[IiAa](?![A-Za-z]))|⟦G(\d+)⟧)(?![\w\-])", re.I)
# سطر آخره إحدى هذه لم تكتمل جملته، ولو بدأ التالي بحرف كبير («added to the / Aquarium Library»)
_ASK_OPEN_END = set("""a an the of to in on at by for from with and or but nor as than into onto my your his her its our their this
that these those is are was were be been am will would can could should must may might has have had not very""".split())
_LINE_WORD = re.compile(r"[^\W\d_][^\W_]*(?:['’\-][^\W_]+)*")
_ASK_NAME = re.compile(r"[A-Z][A-Za-z'’.\-]*(?: [A-Za-z'’.\-]+)*")
_NAME_ALONE = {}  # (اللغة، الاسم) ← ما يكتبه Google للاسم وحده: به يُعرف مكانه في الجملة


def unstutter(masked, glossary=()):
    """«Y-You» ← «You»، و«K-K-Kain» ← «Kain». ما ليس تأتأة يبقى (T-shirt، X-ray، D-Day)."""
    def rep(m):
        word = m.group(2)
        if word is None:
            i = int(m.group(3))
            same = i < len(glossary) and glossary[i][0][:1].lower() == m.group(1).lower()
            return "⟦G%d⟧" % i if same else m.group(0)
        if word[0].lower() != m.group(1).lower() or m.group(0) == "D-Day":
            return m.group(0)
        return word[0].upper() + word[1:] if m.group(1).isupper() else word
    return _STUTTER.sub(rep, masked) if "-" in masked else masked


def join_split_lines(masked):
    """(النص وقد وُصلت أسطر الجملة الواحدة، عدد أسطر كل سطر فيه)، أو (النص، None) إن لم تكن فيه جملة مقسومة."""
    lines = re.split(r"\r?\n", masked)
    out, sizes = [lines[0]], [1]
    for a, b in zip(lines, lines[1:]):
        words, last = _LINE_WORD.findall(re.sub("⟦[^⟧]*⟧", "ا", a)), re.search(r"([A-Za-z'’]+)\s*$", a)
        open_ = len(words) >= 3 and sizes[-1] < 8 and (
            bool(re.search(r"(?:[a-z,'’]|⟦G\d+⟧)\s*$", a)) and bool(re.match(r"[a-z]", b)) or
            bool(last) and last.group(1).lower() in _ASK_OPEN_END and bool(re.match(r"[A-Z]|⟦G\d+⟧", b)))
        if open_ and len(words) + len(_LINE_WORD.findall(b)) >= 6:
            out[-1] = out[-1].rstrip() + " " + b
            sizes[-1] += 1
        else:
            out.append(b)
            sizes.append(1)
    return ("\n".join(out), sizes) if len(out) < len(lines) else (masked, None)


_LINE_MARK = re.compile(r"[ \t]*(\r?\n|\\n)[ \t]*((?:[؟?!.،,…؛]+[)\"”»'’]*|[)”»]+[؟?!.،,…؛]*)(?![^\s]))[ \t]*")


def line_mark_fix(src, tr):
    """علامة ترقيم وحدها في أول سطر («بما يشعر\n؟») تعود إلى آخر كلمة. عدد الأسطر لا يتغيّر: إن خلا السطر أُنزلت إليه الكلمة معها."""
    if not isinstance(tr, str) or not isinstance(src, str) or not _LINE_MARK.search(tr) or _LINE_MARK.search(src):
        return tr

    def put(m):
        rest = tr[m.end():]
        if rest and not re.match(r"\r?\n|\\n", rest):
            return m.group(2) + m.group(1)
        return "\0" + m.group(2) + m.group(1)
    out = _LINE_MARK.sub(put, tr)
    return re.sub(r" ([^ \n\0]+)\0([^\n\\]*)(\r?\n|\\n)", r"\3\1\2", out).replace("\0", "")


def split_lines_back(tr, sizes):
    """الترجمة على أسطر الأصل نفسها. None إن تغيّر عدد أسطرها أو قصرت عنها."""
    parts = tr.split("\n")
    if len(parts) != len(sizes):
        return None
    out = [match_lines("\n" * (k - 1), p) if k > 1 else p for k, p in zip(sizes, parts)]
    return "\n".join(out) if all(o.count("\n") == k - 1 for o, k in zip(out, sizes)) else None


class GoogleAsk:
    """نص واحد كما يُرسل: text، وما يلزم لإعادة أسمائه وأسطره ووسومه إلى الترجمة (back)."""

    def __init__(self, masked, toks, glossary):
        self.toks, self.names = toks, []
        text, self.sizes = join_split_lines(masked)
        if len(_LINE_WORD.findall(re.sub("⟦[^⟧]*⟧", " ", text))) >= 2:  # اسم وحده («Iris!») يبقى رمزاً: لا جملة تفيده
            def rep(m):
                i = int(m.group(1))
                en, ar, cs = glossary[i] if i < len(glossary) else ("", "", False)
                if not (cs and has_arabic(ar) and _ASK_NAME.fullmatch(en)) or en.isupper():
                    return m.group(0)
                self.names.append((en, ar))
                return en
            text = re.sub(r"⟦G(\d+)⟧", rep, text)
        self.text = text
        self.changed = text != masked

    def back(self, tr, alone):
        """الترجمة بأسماء القاموس وأسطر الأصل ووسومه، أو None إن لم يُعرف مكان شيء منها."""
        if self.names:
            want = dict(self.names)
            rules = glossary_rules(list(want.items()), {en: [alone.get(en)] for en in want})
            tr, missing = glossary_fix(self.text, tr, rules)
            if missing or any(len(r[3].findall(tr)) < sum(en == r[0] for en, _ in self.names) for r in rules):
                return None
        if self.sizes:
            tr = split_lines_back(tr, self.sizes)
        return None if tr is None else restore_tokens(tr, self.toks)
