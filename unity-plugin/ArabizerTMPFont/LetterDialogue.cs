// حوار يُرسم حرفاً حرفاً (Stuck at Home): اللعبة تنشئ كائناً لكل حرف، وتضعه بحسب جدول عروض (charData) تبنيه عند
// البدء من قائمة حروف لاتينية ثابتة (chars). الحرف الغائب عن الجدول عرضه صفر، فتُرسم حروف الكلمة العربية كلها
// في موضع واحد. هنا:
//   1) نضيف الحروف العربية للقائمة قبل أن تقيسها اللعبة، فتقيسها بخطها هي.
//   2) نرتّب الأسطر: النص يصل معكوساً (ترتيب العرض) واللعبة تلفّه من اليسار، فيظهر آخر الجملة في السطر الأول.
// نتعرّف على الصنف من شكله (chars + charData + GetCharData) لا من اسمه، ولا نلمس أي لعبة أخرى.

using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text;
using HarmonyLib;
using UnityEngine;

namespace Arabizer.TMPFont
{
    static class LetterDialogue
    {
        const BindingFlags All = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
        const char Nbsp = '\u00A0';
        const float SpaceWidth = 20f;   // ما تضيفه اللعبة لكل مسافة
        const float LineMargin = 50f;   // هامش اللعبة قبل الانتقال لسطر جديد

        static FieldInfo _chars, _data, _width;
        static MethodInfo _get;
        static Action<string> _log;
        static bool _measured;

        public static void Install(string harmonyId, Action<string> log)
        {
            _log = log;
            Type t = FindSystem();
            if (t == null) return;
            var h = new Harmony(harmonyId);
            var awake = t.GetMethod("Awake", All);
            if (awake == null) return;
            h.Patch(awake, null, new HarmonyMethod(typeof(LetterDialogue), "AfterAwake"));
            int n = PatchRoutine(h, t, "<DisplayText>", "BeforeText", "startPos")
                    + PatchRoutine(h, t, "<DisplayIncrementalText>", "BeforeIncremental", "startPos", "originalStart");
            if (n == 0) log("لم أجد دالة رسم الحوار: ترتيب الأسطر كما هو.");
            log("حوار يُرسم حرفاً حرفاً (" + t.Name + "): أضبط عرض الحروف العربية وترتيب الأسطر.");
        }

        // نرقّع MoveNext في المكرِّر لا الدالة التي تنشئه: تلك قصيرة وقد يدمجها Mono في من يستدعيها فلا يمر بها الترقيع
        static int PatchRoutine(Harmony h, Type t, string name, string prefix, params string[] vectors)
        {
            var r = t.GetNestedTypes(All).FirstOrDefault(x => x.Name.StartsWith(name, StringComparison.Ordinal));
            var m = r == null ? null : r.GetMethod("MoveNext", All);
            if (m == null || !Has(r, "text", typeof(string)) || !Has(r, "<>1__state", typeof(int)) || !Has(r, "<>4__this", t)
                || !vectors.All(v => Has(r, v, typeof(Vector2)))) return 0;
            h.Patch(m, new HarmonyMethod(typeof(LetterDialogue), prefix));
            return 1;
        }

        static bool Has(Type t, string field, Type type)
        {
            var f = t.GetField(field, All);
            return f != null && f.FieldType == type;
        }

        static T Get<T>(object o, string field)
        {
            return (T)o.GetType().GetField(field, All).GetValue(o);
        }

        static Type FindSystem()
        {
            Type[] types;
            try { types = Assembly.Load("Assembly-CSharp").GetTypes(); }
            catch (ReflectionTypeLoadException e) { types = e.Types; }
            catch (Exception) { return null; }
            foreach (var t in types)
            {
                if (t == null || !typeof(MonoBehaviour).IsAssignableFrom(t)) continue;
                var chars = t.GetField("chars", All);
                var data = t.GetField("charData", All);
                var get = t.GetMethod("GetCharData", All, null, new[] { typeof(char) }, null);
                if (chars == null || chars.FieldType != typeof(char[]) || data == null || get == null
                    || !typeof(IList).IsAssignableFrom(data.FieldType)) continue;
                var width = get.ReturnType.GetField("width", All);
                if (width == null || width.FieldType != typeof(float)) continue;
                _chars = chars; _data = data; _get = get; _width = width;
                return t;
            }
            return null;
        }

        // أشكال العرض العربية وعلامات الترقيم التي قد تأتي في الترجمة
        static IEnumerable<char> Wanted()
        {
            for (char c = '\uFE80'; c <= '\uFEFC'; c++) yield return c;
            for (char c = '\u0660'; c <= '\u0669'; c++) yield return c;
            foreach (char c in "\u060C\u061B\u061F\u0640\u066A\u00AB\u00BB\u2026\u2013\u2014\u201C\u201D\u2018\u2019.,:;!?'\"()[]-+*/=%&#@_$")
                yield return c;
        }

        static void AfterAwake(object __instance)
        {
            try
            {
                var have = (char[])_chars.GetValue(__instance) ?? new char[0];
                _chars.SetValue(__instance, have.Concat(Wanted()).Distinct().ToArray());
                // المسافة غير القاطعة: بعرض المسافة نفسه، لكن اللعبة لا تنتقل عندها لسطر جديد
                var ct = _get.ReturnType.GetConstructors().FirstOrDefault(c =>
                {
                    var p = c.GetParameters();
                    return p.Length == 4 && p[0].ParameterType == typeof(float) && p[1].ParameterType == typeof(char)
                           && p[2].ParameterType == typeof(Color) && p[3].ParameterType.IsEnum;
                });
                // للتعميم لاحقاً: عرض المسافة كما يعطيه نظام الحوار نفسه، بجانب القيمة الثابتة المأخوذة من Stuck at Home.
                // يُكتب في سجل BepInEx فقط (لا يغيّر الرسم) حتى نتأكد في لعبة حقيقية أن الاثنين يتطابقان.
                if (!_measured)
                {
                    _measured = true;
                    try { _log("عرض المسافة في نظام الحوار: " + (float)_width.GetValue(_get.Invoke(__instance, new object[] { ' ' }))
                              + " (المستخدم " + SpaceWidth + ")"); }
                    catch (Exception) { }
                }
                var list = _data.GetValue(__instance) as IList;
                if (ct != null && list != null)
                    list.Add(ct.Invoke(new[] { SpaceWidth / 2f, (object)Nbsp, Color.white,
                                               Enum.ToObject(ct.GetParameters()[3].ParameterType, 0) }));
            }
            catch (Exception e) { _log("تعذّر ضبط عروض الحروف العربية: " + e.Message); }
        }

        static void BeforeText(object __instance)
        {
            if (Get<int>(__instance, "<>1__state") != 0) return;  // أول خطوة فقط
            Arrange(__instance, 0f, Mathf.Abs(Get<Vector2>(__instance, "startPos").x) * 2f - LineMargin, false);
        }

        static void BeforeIncremental(object __instance)
        {
            if (Get<int>(__instance, "<>1__state") != 0) return;
            float x = Get<Vector2>(__instance, "originalStart").x;
            Arrange(__instance, Mathf.Abs(x - Get<Vector2>(__instance, "startPos").x), Mathf.Abs(x) * 2f - LineMargin, true);
        }

        static void Arrange(object routine, float start, float limit, bool twoLines)
        {
            var f = routine.GetType().GetField("text", All);
            f.SetValue(routine, Safe(Get<object>(routine, "<>4__this"), (string)f.GetValue(routine), start, limit, twoLines));
        }

        static string Safe(object inst, string text, float start, float limit, bool twoLines)
        {
            try
            {
                if (string.IsNullOrEmpty(text) || !text.Any(c => c >= '\uFE80' && c <= '\uFEFC')) return text;
                var cache = new Dictionary<char, float>();
                Func<char, float> w = c =>
                {
                    float v;
                    if (!cache.TryGetValue(c, out v))
                        cache[c] = v = (float)_width.GetValue(_get.Invoke(inst, new object[] { c }));
                    return v;
                };
                return Reorder(text, start, limit, twoLines, w);
            }
            catch (Exception e)
            {
                _log("تعذّر ترتيب أسطر الحوار: " + e.Message);
                return text;
            }
        }

        // النص بترتيب العرض (آخر كلمة أولاً). نوزّع الكلمات على الأسطر بترتيب القراءة وبحساب اللعبة نفسه، ثم نكتب كل
        // سطر بترتيب عرضه: داخل السطر مسافات غير قاطعة، وبين السطرين مسافة عادية تلفّ عندها اللعبة.
        static string Reorder(string text, float start, float limit, bool twoLines, Func<char, float> w)
        {
            var words = Words(text);
            words.Reverse();
            var lines = new List<List<string>>();
            var line = new List<string>();
            float sum = start;
            foreach (var word in words)
            {
                if (line.Count > 0) sum += SpaceWidth;
                line.Add(word);
                float first = -1f;
                foreach (char c in Visible(word))
                {
                    float cw = w(c);
                    if (first < 0f) first = cw;
                    sum += 2f * cw;
                }
                if (sum - Mathf.Max(first, 0f) >= limit && !(twoLines && lines.Count > 0))
                {
                    lines.Add(line);
                    line = new List<string>();
                    sum = 0f;
                }
            }
            if (line.Count > 0) lines.Add(line);
            return string.Join(" ", lines.Select(l =>
            {
                l.Reverse();
                return string.Join(Nbsp.ToString(), l.ToArray());
            }).ToArray());
        }

        static List<string> Words(string text)
        {
            var r = new List<string>();
            var sb = new StringBuilder();
            bool tag = false;
            foreach (char c in text)
            {
                if (c == '<') tag = true;
                else if (c == '>') tag = false;
                if (c == ' ' && !tag)
                {
                    if (sb.Length > 0) r.Add(sb.ToString());
                    sb.Length = 0;
                }
                else sb.Append(c);
            }
            if (sb.Length > 0) r.Add(sb.ToString());
            return r;
        }

        static IEnumerable<char> Visible(string word)
        {
            bool tag = false;
            foreach (char c in word)
            {
                if (c == '<') tag = true;
                if (!tag) yield return c;
                if (c == '>') tag = false;
            }
        }
    }
}
