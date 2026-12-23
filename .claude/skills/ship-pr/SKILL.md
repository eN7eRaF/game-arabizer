---
name: ship-pr
description: دورة إرسال أي تعديل في «معرّب الألعاب» حتى يصبح طلب دمج جاهزاً بفحوص ناجحة — رقم الإصدار، البناء، الفحوص المحلية، الفرع، الالتزام، فتح الطلب، ومتابعة GitHub Actions على لينكس وويندوز والماك. استخدمها في نهاية كل مهمة فيها تعديل كود.
---

# من التعديل إلى طلب دمج جاهز

المستخدم يضغط Merge بنفسه؛ أنت لا تدفع إلى main ولا تدمج، ولا تضيف التزامات لطلب دُمج.

## 1. قبل البدء
- **طلب واحد مفتوح** (CLAUDE.md «طلب الدمج المفتوح»): ابحث عن طلبك المفتوح
  (`gh api "repos/eN7eRaF/game-arabizer/pulls?state=open" --jq '.[]|"\(.number) \(.head.ref)"'`).
  موجود ← `git checkout <فرعه> && git pull`، وأضف التعديل التزاماً جديداً عليه **مهما كان الموضوع**، وحدّث جسم الطلب
  (قسم لكل تعديل). غير موجود ← `git checkout -B <فرع> origin/main`.
- راجع التقارير وأخطاء Sentry أولاً (CLAUDE.md) وأصلح ما يُصلح في نفس الطلب.

## 2. الإصدار والبناء والفحص
```
sed -i 's/^VERSION = "X"/VERSION = "Y"/' src/core/header.py     # مرة واحدة لكل طلب: تصحيح ‎+0.0.1‎، ميزة ‎+0.1.0‎
# ثم سجل الإصدار Y في أول PATCH_NOTES (src/core/patch_notes.py): سطر لكل تعديل، و"rearabize": True إن لزم
# تعديل جديد في نفس الطلب: سطر جديد في سجل Y نفسه (ورفع Y من تصحيح إلى ميزة إن كان ميزة)
python3 tools/build.py && python3 tools/build.py --check
python3 tools/code_health.py          # يجب «0 ملاحظة»: لا أسماء مكررة ولا كود ميت جديد
python3 tests/test_core.py            # OK — أخطاء الشبكة (notofonts …) في المخرجات طبيعية هنا
```
- لا تعدّل `arabizer.py` ولا `version.txt` ولا نسخة التطبيق يدوياً.
- ميزة واجهة = خطوة في `tests/smoke_gui.py` (محلياً: `pip install PySide6 --break-system-packages` ثم `QT_QPA_PLATFORM=offscreen SMOKE_SHOTS=/tmp/sm python3 tests/smoke_gui.py drive`، وافتح الصور).
- إصلاح من تقرير = فحص في `test_core.py` يعيد الحالة نفسها، باسم صنف يذكر اللعبة والعَرَض.
  اكتبه أولاً وتأكد أنه يفشل قبل الإصلاح (مهارة `test-driven-development`).
- `git add -A` **بعد** آخر `tools/build.py`: وإلا يُرفع `arabizer.py` قديماً ويفشل «فحص أساسي» بـ «لا يطابق src/».
- إن صار الطلب `dirty` (تغيّر main): ابنِ فرعه من جديد على `origin/main` برقم أعلى من main وارفعه بـ `--force-with-lease`.

## 3. الالتزام والطلب
- راجع الفرق قبل الطلب بمهارة `caveman-review` (`git diff origin/main...HEAD -- src tests`): أصلح كل 🔴 و🟡.
- فرع باسم قصير بالإنجليزية. الرسالة بالعربي عبر ملف (`git commit -F /tmp/msg.txt`):
  سطر عنوان + (الإصدار)، ثم «من التقرير/الطلب ← السبب ← الإصلاح ← ما جُرّب»، ثم:
  ```
  Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
  Claude-Session: <رابط الجلسة>
  ```
- الطلب: `gh api repos/eN7eRaF/game-arabizer/pulls -f title=… -f head=<الفرع> -f base=main -F body=@/tmp/body.md`
  ونهاية الجسم: `🤖 Generated with [Claude Code](https://claude.com/claude-code)` ورابط الجلسة.

## 4. متابعة الفحوص
```
h=$(git rev-parse HEAD); for i in $(seq 1 27); do r=$(gh api "repos/eN7eRaF/game-arabizer/actions/runs?head_sha=$h&per_page=1" \
  --jq '.workflow_runs[0] | "\(.status) \(.conclusion) \(.id)"'); echo "$r" | grep -q "^completed" && break; sleep 20; done
gh api repos/eN7eRaF/game-arabizer/actions/runs/<id>/jobs --jq '.jobs[] | "\(.name): \(.conclusion)"'
```
- المهلة القصوى لأمر واحد ~10 دقائق؛ الماك قد ينتظر أكثر: كرر الحلقة بدل `sleep` طويل.
- **الماك «cancelled» بلا خطوات فاشلة** = انتظر جهاز GitHub طويلاً لا خطأ منك: `gh run rerun <id> --failed`.
- فشل حقيقي: `gh run view <id> --log-failed | grep -E "✘|Error|assert"`. خطوة smoke متذبذبة (عنصر حُذف أثناء
  الانتظار — «Internal C++ object already deleted») = أعد قراءة العنصر بعد `yield` بدل الاحتفاظ بمرجع قديم.
- صور الواجهة من فحص الماك: Artifact «smoke-shots-mac» (لا يُنزَّل من هنا؛ أعطِ المستخدم رابط الفحص).

## 5. الرد على المستخدم (بالعربي)
«أصلحته وأضفته للطلب #…» ورابطه؛ ولا تطلب الدمج إلا في حالات CLAUDE.md الأربع — وحينها قلها صراحة مع السبب؛ ما تغيّر بلغة المستخدم لا الكود؛
ما جُرّب وما لم يُجرّب؛ سطر لكل تقرير؛ و«بعد التحديث» خطوة واحدة يفعلها. وبعد إصلاح خطأ Sentry:
`update_issue` بالحالة `resolvedInNextRelease` مع سبب قصير.
