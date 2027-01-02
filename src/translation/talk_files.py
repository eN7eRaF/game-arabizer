# @arabizer-part indent=0
# ===================== من يتكلم؟ من ملفات اللعبة (غير Ren'Py) =====================
# الجملة «I'm scared...» لا تقول هل صاحبها ولد أم بنت، فيخمّن المترجم. ألعاب كثيرة تكتب صاحب السطر بجانبه:
#   سكربت يستدعي دالة الحوار بمعرّف الاسم ثم معرّف النص: ‎_talk_ex("NAME_901_01", "EP01_0002", …)‎ والنصوص في جدول آخر (Digimon Survive)
#   وصفوف JSON فيها الاسم والنص: {"speaker": "Lena", "text": "…"}، وأمر 101 في RPG Maker قبل أسطره.
# الناتج said = [(النص، اسم صاحبه أو None)] بترتيب اللعبة، لـ talk_repair.
_TF_CALL = re.compile(r"""(?m)^[ \t]*(?:\w+[ \t]*=[ \t]*)?[\w.:]+[ \t]*\([ \t]*["']([\w.\-]{2,60})["'][ \t]*,[ \t]*["']([\w.\-]{2,60})["']""")
_TF_ID = ("key", "id", "label", "textid", "text_id", "messageid")
_TF_TEXT = ("value", "text", "message", "en", "english", "content", "line", "dialogue", "dialog", "sentence")
_TF_WHO = ("speaker", "speakername", "character", "charactername", "charname", "chara", "actor", "talker", "who", "name")
_TF_GAP = [("", None)] * 4   # بين مشهد وآخر: آخر متكلم في الأول ليس مخاطَب الثاني


def talk_asset(body):
    """ما يفيد من ملف نصي واحد: {"calls": [(معرّف الاسم، معرّف النص)], "keys": {معرّف: نص}, "rows": [(النص، الاسم)]}، أو None."""
    out, t = {}, body.strip()
    if t[:1] in "{[" and t[-1:] in "}]":
        try:
            data = json.loads(t)
        except ValueError:
            return None
        keys, rows, todo = {}, [], [data]
        while todo:
            node = todo.pop()
            if isinstance(node, list):
                todo.extend(reversed(node))
            elif isinstance(node, dict):
                low = {str(k).lower(): v for k, v in node.items() if isinstance(v, str) and v.strip()}
                text = next((low[k] for k in _TF_TEXT if k in low), None)
                name, tid = next((low[k] for k in _TF_WHO if k in low), None), next((low[k] for k in _TF_ID if k in low), None)
                if text and name and len(name) <= 40 and name != text:
                    rows.append((text, name))
                if text and tid and not re.search(r"\s", tid):
                    keys[tid] = text
                todo.extend(reversed([v for v in node.values() if isinstance(v, (list, dict))]))
        out = {"keys": keys, "rows": rows if len(rows) >= 3 else []}
    elif "(" in t:
        out = {"calls": _TF_CALL.findall(body)}
    return {k: v for k, v in out.items() if v} or None


def talk_said(parts):
    """said من أجزاء talk_asset كلها: المعرّفات تُقرأ من جداول النصوص أياً كان ملفها."""
    keys, said = {}, []
    for p in parts:
        keys.update(p.get("keys") or {})
    for p in parts:
        got = [(keys[b], keys[a]) for a, b in p.get("calls") or () if a in keys and b in keys and len(keys[a]) <= 40 and a != b]
        got += [(text, keys.get(who, who)) for text, who in p.get("rows") or ()]
        said += got + _TF_GAP if got else []
    return said


def talk_rpgm(proj):
    """said من أوامر RPG Maker MV/MZ: الاسم في أمر 101 (MZ)، أو ‎\\n<Lena>‎ في أول السطر (إضافة أسماء الحوار)."""
    said = []
    for f in proj.files:
        h = f.get("handler")
        if not isinstance(h, RpgMakerHandler):
            continue
        try:
            rows = h._entries(f["path"], h._load(f["path"])[0])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        last, who, got = None, None, 0
        for pid, code, _pre, text, _post in rows:
            if code not in (101, 401):
                continue
            at = json.loads(pid)[:-2]
            if last != (at[:-1], at[-1] - 1):
                who = None
                said += _TF_GAP if last and last[0] != at[:-1] and got else []
            last = (at[:-1], json.loads(h._joined[pid][-1])[-3] if h._joined.get(pid) else at[-1])
            tag = _RPGM_NAMEBOX.match(text.lstrip().replace("\\\\", "\\"))
            if code == 101:
                who = text
            else:
                who = tag.group(2).strip() if tag else who
                said.append((text, who))
                got += bool(who)
        said += _TF_GAP
    return said if any(w for _, w in said) else []
