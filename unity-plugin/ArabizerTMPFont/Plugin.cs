// Arabizer TMP Arabic Font — إضافة BepInEx 5 لمعرّب الألعاب.
//
// المشكلة: ملفات خطوط TextMeshPro الجاهزة (AssetBundles) مرتبطة بنسخة TMP التي بُنيت بها، فإذا اختلفت
// عن نسخة اللعبة تظهر مربعات بدل الحروف العربية.
// الحل: نبني خط TMP «ديناميكياً» داخل اللعبة نفسها بنسخة TMP التي تستخدمها (TMP_FontAsset.CreateFontAsset)
// من ملف خط موجود على الجهاز، ثم نضيفه خطاً احتياطياً (Fallback) لكل خطوط TMP في اللعبة ولقائمة TMP العامة.
//
// وفي TMP الأقدم من 1.4 (Unity 5 و2017) لا توجد CreateFontAsset: نبني الخط من أطلس جاهز بجانب الإضافة
// (ArabizerGlyphs.bin: صورة SDF وقياسات الحروف، يصنعه tools/make_arabic_atlas.py) فلا يحتاج خطاً في النظام.
//
// كل الوصول إلى TextMeshPro بالانعكاس: لا نربط الإضافة بنسخة TMP معيّنة (أسماء الحقول والدوال تختلف بين 1.4 و 2.x و 3.x).

using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using BepInEx;
using BepInEx.Configuration;
using UnityEngine;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace Arabizer.TMPFont
{
    [BepInPlugin(Guid, "Arabizer TMP Arabic Font", Version)]
    public class Plugin : BaseUnityPlugin
    {
        public const string Guid = "com.arabizer.tmpfont";
        public const string Version = "1.2.0";

        // حروف يجب أن يحتويها الخط: أشكال العرض العربية (Presentation Forms-B) لأن معرّب الألعاب يربط الحروف
        // قبل إرسالها للعبة (ﺍ ﺑ ﺤ ﺳ ﻟ ﻤ ﻫ ﻴ ﻻ)، وحرف عربي أساسي (ب). خط يغطي بعضها فقط (مثل Tahoma في Wine) يُرفض.
        const string RequiredChars = "\uFE8D\uFE91\uFEA4\uFEB3\uFEDF\uFEE4\uFEEB\uFEF4\uFEFB\u0628";

        ConfigEntry<bool> _enabled;
        ConfigEntry<string> _fontPath;
        ConfigEntry<string> _osFontNames;
        ConfigEntry<int> _samplingSize;
        ConfigEntry<int> _padding;
        ConfigEntry<int> _atlasSize;
        ConfigEntry<bool> _globalFallback;

        Type _tFontAsset, _tText, _tSettings, _tShaderUtil;
        MemberInfo _fallbackMember;
        Object _asset;
        string _assetSource = "";
        readonly List<string> _status = new List<string>();
        int _fontsPatched;
        bool _sceneChanged;
        bool _waitingForShader;

        void Awake()
        {
            _enabled = Config.Bind("General", "Enabled", true,
                "تفعيل الخط العربي الاحتياطي لـ TextMeshPro (يضبطه معرّب الألعاب تلقائياً).");
            _fontPath = Config.Bind("General", "FontPath", "",
                "مسار ملف خط (ttf/otf) يُجرَّب قبل خطوط النظام. اتركه فارغاً للاختيار التلقائي.");
            _osFontNames = Config.Bind("General", "OSFontNames",
                "Arial Unicode MS,Noto Sans Arabic,Arial,Tahoma,Geeza Pro,DejaVu Sans,Segoe UI",
                "أسماء خطوط نظام تُجرَّب أخيراً إذا لم يُعثر على ملف خط مناسب.");
            _samplingSize = Config.Bind("Atlas", "SamplingPointSize", 64, "حجم رسم الحروف في أطلس الخط.");
            _padding = Config.Bind("Atlas", "Padding", 6, "المسافة حول كل حرف في الأطلس.");
            _atlasSize = Config.Bind("Atlas", "AtlasSize", 2048, "عرض وارتفاع أطلس الخط بالبكسل.");
            _globalFallback = Config.Bind("General", "AddToGlobalFallback", true,
                "إضافة الخط أيضاً لقائمة الخطوط الاحتياطية العامة في إعدادات TextMeshPro.");

            if (!_enabled.Value)
            {
                Logger.LogInfo("معطّل من الإعدادات (Enabled = false).");
                WriteStatus("disabled");
                return;
            }
            try { LetterDialogue.Install(Guid, m => Logger.LogInfo(m)); }
            catch (Exception e) { Logger.LogWarning("ضبط الحوار الحرفي لم يعمل: " + e.Message); }
            SceneManager.sceneLoaded += (s, m) => _sceneChanged = true;
            WriteStatus("starting");
            // بعض الألعاب تحذف كائن BepInEx (أو تعطّله) عند تحميل المشاهد فتتوقف الإضافة بصمت قبل بناء الخط؛
            // نشغّل الحلقة على كائن خاص بنا مخفي ودائم.
            try
            {
                var host = new GameObject("__ArabizerTMPFont");
                host.hideFlags = HideFlags.HideAndDontSave;
                Object.DontDestroyOnLoad(host);
                host.AddComponent<Runner>().StartCoroutine(Run());
            }
            catch (Exception e)
            {
                Logger.LogWarning("تعذّر إنشاء كائن التشغيل الخاص: " + e.Message);
                StartCoroutine(Run());
            }
        }

        // ------------------------------------------------------------------ الحلقة الرئيسية
        IEnumerator Run()
        {
            yield return null;
            float start = Time.realtimeSinceStartup;

            // 1) انتظار تحميل TextMeshPro (قد لا يُحمَّل قبل أول مشهد)
            while (!ResolveTypes())
            {
                WriteStatus("waiting-tmp");
                if (Time.realtimeSinceStartup - start > 90f)
                {
                    Log("لم أجد TextMeshPro في هذه اللعبة — لا شيء أفعله.");
                    WriteStatus("no-tmp");
                    yield break;
                }
                yield return new WaitForSecondsRealtime(2f);
            }
            bool legacy = FindCreateMethod() == null;
            if (legacy && FindMethod(_tFontAsset, "AddGlyphInfo") == null)
            {
                Log("نسخة TextMeshPro في اللعبة لا تقبل بناء خط أثناء اللعب — استخدم ملفات الخطوط الجاهزة.");
                WriteStatus("tmp-too-old");
                yield break;
            }

            // 2) بناء الخط (نعيد المحاولة: قد تحتاج شيدر TMP من خطوط اللعبة التي لم تُحمَّل بعد)
            int attempts = 0;
            while (_asset == null)
            {
                string why;
                _asset = legacy ? BuildFromAtlas(out why) : BuildAsset(out why);
                if (_asset != null) break;
                attempts++;
                // ننتظر شيدر TMP حتى 5 دقائق (قد لا يظهر أي نص TMP قبل انتهاء المقدمة)، أما الخطوط فـ 3 محاولات تكفي
                if (_waitingForShader ? Time.realtimeSinceStartup - start > 300f : attempts >= 3)
                {
                    Log("تعذّر بناء خط عربي: " + why);
                    WriteStatus("failed: " + why);
                    yield break;
                }
                WriteStatus("waiting: " + why);
                yield return new WaitForSecondsRealtime(3f);
            }
            Log("الخط العربي جاهز: " + _assetSource);

            // 3) إضافته احتياطياً لكل خطوط اللعبة، الآن وكلما ظهرت خطوط جديدة
            while (true)
            {
                try
                {
                    AttachEverywhere();
                }
                catch (Exception e)
                {
                    Logger.LogWarning("خطأ أثناء إضافة الخط الاحتياطي: " + e);
                }
                float wait = Time.realtimeSinceStartup - start < 120f ? 1.5f : 4f;
                float until = Time.realtimeSinceStartup + wait;
                while (Time.realtimeSinceStartup < until && !_sceneChanged)
                    yield return null;
                if (_sceneChanged)
                {
                    _sceneChanged = false;
                    yield return null; // نترك المشهد يكمل Awake/Start
                }
            }
        }

        // ------------------------------------------------------------------ أنواع TMP
        bool ResolveTypes()
        {
            if (_tFontAsset != null) return true;
            _tFontAsset = FindType("TMPro.TMP_FontAsset");
            if (_tFontAsset == null)
            {
                try { Assembly.Load("Unity.TextMeshPro"); } catch { }
                _tFontAsset = FindType("TMPro.TMP_FontAsset");
            }
            if (_tFontAsset == null) return false;
            _tText = FindType("TMPro.TMP_Text");
            _tSettings = FindType("TMPro.TMP_Settings");
            _tShaderUtil = FindType("TMPro.ShaderUtilities");
            _fallbackMember = (MemberInfo)_tFontAsset.GetField("fallbackFontAssetTable", BindingFlags.Public | BindingFlags.Instance)
                              ?? (MemberInfo)_tFontAsset.GetProperty("fallbackFontAssetTable", BindingFlags.Public | BindingFlags.Instance)
                              ?? (MemberInfo)_tFontAsset.GetField("fallbackFontAssets", BindingFlags.Public | BindingFlags.Instance)
                              ?? _tFontAsset.GetProperty("fallbackFontAssets", BindingFlags.Public | BindingFlags.Instance);
            Log("TextMeshPro: " + _tFontAsset.Assembly.GetName().Name + " — Unity " + Application.unityVersion
                + " — " + Application.platform + " — fallback: " + (_fallbackMember != null ? _fallbackMember.Name : "?"));
            return true;
        }

        static Type FindType(string name)
        {
            foreach (var a in AppDomain.CurrentDomain.GetAssemblies())
            {
                Type t;
                try { t = a.GetType(name, false); } catch { continue; }
                if (t != null) return t;
            }
            return null;
        }

        MethodInfo FindCreateMethod()
        {
            return _tFontAsset.GetMethods(BindingFlags.Public | BindingFlags.Static)
                .Where(m => m.Name == "CreateFontAsset")
                .Where(m =>
                {
                    var p = m.GetParameters();
                    return p.Length > 0 && p[0].ParameterType == typeof(Font);
                })
                .OrderByDescending(m => m.GetParameters().Length)
                .FirstOrDefault();
        }

        // ------------------------------------------------------------------ بناء الخط
        Object BuildAsset(out string why)
        {
            why = "";
            _waitingForShader = !EnsureSdfShader(out why);
            if (_waitingForShader) return null;
            var tried = new List<string>();
            foreach (var cand in Candidates())
            {
                Font font = null;
                try { font = cand.Value(); } catch (Exception e) { tried.Add(cand.Key + " (فشل التحميل: " + e.Message + ")"); }
                if (font == null) continue;
                Object asset;
                try { asset = CreateAsset(font); }
                catch (Exception e)
                {
                    var inner = e is TargetInvocationException && e.InnerException != null ? e.InnerException : e;
                    tried.Add(cand.Key + " (" + inner.GetType().Name + ": " + inner.Message + ")");
                    continue;
                }
                if (asset == null) { tried.Add(cand.Key + " (لم يُقرأ الخط)"); continue; }
                string missing = MissingChars(asset);
                if (missing.Length > 0)
                {
                    tried.Add(cand.Key + " (ينقصه: " + Hex(missing) + ")");
                    try { Object.Destroy(asset); } catch { }
                    continue;
                }
                asset.name = "Arabizer Arabic (" + Path.GetFileNameWithoutExtension(cand.Key) + ")";
                Keep(asset);
                Keep(font);
                Keep(GetMember(asset, "material") as Object);
                Keep(GetMember(asset, "atlasTexture") as Object);
                _assetSource = cand.Key;
                foreach (var t in tried) Log("  تخطّيت: " + t);
                return asset;
            }
            why = tried.Count == 0 ? "لم أجد أي خط مناسب على الجهاز" : string.Join(" | ", tried.ToArray());
            return null;
        }

        // ------------------------------------------------------------------ TMP القديم: خط من أطلس جاهز
        Object BuildFromAtlas(out string why)
        {
            why = "";
            _waitingForShader = false;
            // مادة خط من خطوط اللعبة: فيها الشيدر المناسب لنسختها. ننتظر حتى يظهر أول خط SDF.
            Material gameMat = null;
            foreach (Object fa in Resources.FindObjectsOfTypeAll(_tFontAsset))
            {
                var m = GetMember(fa, "material") as Material;
                if (m != null && m.shader != null && m.HasProperty("_GradientScale")) { gameMat = m; break; }
            }
            if (gameMat == null)
            {
                _waitingForShader = true;
                why = "لا يوجد خط TextMeshPro محمّل بعد";
                return null;
            }
            try
            {
                string file = Path.Combine(Path.GetDirectoryName(Info.Location), "ArabizerGlyphs.bin");
                using (var r = new BinaryReader(File.OpenRead(file)))
                {
                    if (Encoding.ASCII.GetString(r.ReadBytes(8)) != "ARZGLYF1") { why = "ملف الأطلس غير صالح"; return null; }
                    int w = r.ReadInt32(), h = r.ReadInt32(), pad = r.ReadInt32();
                    float size = r.ReadSingle(), line = r.ReadSingle(), asc = r.ReadSingle(), desc = r.ReadSingle(),
                          under = r.ReadSingle(), underTh = r.ReadSingle(), cap = r.ReadSingle();
                    int n = r.ReadInt32();

                    var addGlyphs = FindMethod(_tFontAsset, "AddGlyphInfo");
                    Type tGlyph = addGlyphs.GetParameters()[0].ParameterType.GetElementType();
                    Array glyphs = Array.CreateInstance(tGlyph, n);
                    for (int i = 0; i < n; i++)
                    {
                        object g = Activator.CreateInstance(tGlyph);
                        Set(g, "id", r.ReadInt32());
                        foreach (var f in new[] { "x", "y", "width", "height", "xOffset", "yOffset", "xAdvance" })
                            Set(g, f, r.ReadSingle());
                        Set(g, "scale", 1f);
                        glyphs.SetValue(g, i);
                    }
                    byte[] px = r.ReadBytes(w * h);
                    if (px.Length != w * h) { why = "ملف الأطلس ناقص"; return null; }
                    var tex = new Texture2D(w, h, TextureFormat.Alpha8, false, true);
                    tex.name = "Arabizer Arabic Atlas";
                    tex.LoadRawTextureData(px);
                    tex.Apply(false, true);

                    var mat = new Material(gameMat);
                    mat.name = "Arabizer Arabic Material";
                    mat.shaderKeywords = new string[0]; // بلا حدود ولا ظل ورثناه من خط اللعبة
                    mat.SetTexture("_MainTex", tex);
                    SetFloat(mat, "_TextureWidth", w);
                    SetFloat(mat, "_TextureHeight", h);
                    SetFloat(mat, "_GradientScale", pad + 1);
                    foreach (var p in new[] { "_FaceDilate", "_OutlineWidth", "_OutlineSoftness", "_WeightNormal" })
                        SetFloat(mat, p, 0f);

                    var addFace = FindMethod(_tFontAsset, "AddFaceInfo");
                    object face = Activator.CreateInstance(addFace.GetParameters()[0].ParameterType);
                    Set(face, "Name", "Arabizer Arabic");
                    Set(face, "PointSize", size);
                    Set(face, "Scale", 1f);
                    Set(face, "CharacterCount", n);
                    Set(face, "LineHeight", line);
                    Set(face, "Ascender", asc);
                    Set(face, "CapHeight", cap);
                    Set(face, "Descender", desc);
                    Set(face, "Underline", under);
                    Set(face, "UnderlineThickness", underTh);
                    Set(face, "strikethrough", cap / 2.5f);
                    Set(face, "strikethroughThickness", underTh);
                    Set(face, "SubSize", 0.5f);
                    Set(face, "SubscriptOffset", under);
                    Set(face, "SuperscriptOffset", asc);
                    Set(face, "TabWidth", size);
                    Set(face, "Padding", (float)pad);
                    Set(face, "AtlasWidth", (float)w);
                    Set(face, "AtlasHeight", (float)h);

                    Object asset = ScriptableObject.CreateInstance(_tFontAsset);
                    asset.name = "Arabizer Arabic";
                    var ft = _tFontAsset.GetField("fontAssetType");
                    if (ft != null) ft.SetValue(asset, Enum.Parse(ft.FieldType, "SDF"));
                    Set(asset, "atlas", tex);
                    Set(asset, "material", mat);
                    addFace.Invoke(asset, new[] { face });
                    addGlyphs.Invoke(asset, new object[] { glyphs });
                    // جدول المباعدة فارغ: بعض النسخ تقرؤه بلا فحص
                    var addKern = FindMethod(_tFontAsset, "AddKerningInfo");
                    if (addKern != null)
                        addKern.Invoke(asset, new[] { Activator.CreateInstance(addKern.GetParameters()[0].ParameterType) });
                    FindMethod(_tFontAsset, "ReadFontDefinition").Invoke(asset, null);
                    var dict = GetMember(asset, "characterDictionary") as IDictionary;
                    if (dict != null)
                    {
                        string missing = new string(RequiredChars.Where(c => !dict.Contains((int)c)).ToArray());
                        if (missing.Length > 0) { why = "لم تُقرأ الحروف: " + Hex(missing); return null; }
                    }
                    Keep(asset);
                    Keep(mat);
                    Keep(tex);
                    _assetSource = "أطلس جاهز (" + n + " حرفاً، شيدر " + mat.shader.name + ")";
                    return asset;
                }
            }
            catch (Exception e)
            {
                var inner = e is TargetInvocationException && e.InnerException != null ? e.InnerException : e;
                why = inner.GetType().Name + ": " + inner.Message;
                Logger.LogWarning(inner.ToString());
                return null;
            }
        }

        static MethodInfo FindMethod(Type t, string name)
        {
            return t.GetMethods(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)
                .FirstOrDefault(m => m.Name == name);
        }

        static void SetFloat(Material m, string prop, float v)
        {
            if (m.HasProperty(prop)) m.SetFloat(prop, v);
        }

        // حقل غير موجود في هذه النسخة يُتجاهل، والأرقام تُحوَّل لنوع الحقل (int أو float حسب النسخة)
        static void Set(object o, string name, object v)
        {
            var f = o.GetType().GetField(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
            if (f == null) return;
            if (v is IConvertible && f.FieldType.IsPrimitive) v = Convert.ChangeType(v, f.FieldType);
            f.SetValue(o, v);
        }

        static void Keep(Object o)
        {
            if (o == null) return;
            o.hideFlags |= HideFlags.DontUnloadUnusedAsset;
        }

        Object CreateAsset(Font font)
        {
            var m = FindCreateMethod();
            var ps = m.GetParameters();
            var args = new object[ps.Length];
            var ints = new Queue<int>(new[] { _samplingSize.Value, _padding.Value, _atlasSize.Value, _atlasSize.Value });
            for (int i = 0; i < ps.Length; i++)
            {
                var p = ps[i];
                string n = (p.Name ?? "").ToLowerInvariant();
                Type pt = p.ParameterType;
                if (i == 0) args[i] = font;
                else if (pt == typeof(int))
                {
                    if (n.Contains("sampling") || n.Contains("pointsize")) args[i] = _samplingSize.Value;
                    else if (n.Contains("padding")) args[i] = _padding.Value;
                    else if (n.Contains("width") || n.Contains("height")) args[i] = _atlasSize.Value;
                    else args[i] = ints.Count > 0 ? ints.Dequeue() : 0;
                }
                else if (pt.IsEnum && pt.Name == "GlyphRenderMode") args[i] = EnumValue(pt, "SDFAA", p);
                else if (pt.IsEnum && pt.Name == "AtlasPopulationMode") args[i] = EnumValue(pt, "Dynamic", p);
                else if (pt == typeof(bool)) args[i] = true; // enableMultiAtlasSupport
                else if (p.IsOptional) args[i] = p.DefaultValue;
                else args[i] = pt.IsValueType ? Activator.CreateInstance(pt) : null;
            }
            return m.Invoke(null, args) as Object;
        }

        static object EnumValue(Type t, string name, ParameterInfo p)
        {
            try { return Enum.Parse(t, name); }
            catch { return p.IsOptional ? p.DefaultValue : Enum.GetValues(t).GetValue(0); }
        }

        // يتحقق من وجود الحروف المطلوبة (ويضيفها للأطلس الديناميكي). يعيد الحروف الناقصة.
        string MissingChars(Object asset)
        {
            var has = _tFontAsset.GetMethods(BindingFlags.Public | BindingFlags.Instance).FirstOrDefault(mm =>
            {
                if (mm.Name != "HasCharacter") return false;
                var p = mm.GetParameters();
                return p.Length == 3 && (p[0].ParameterType == typeof(int) || p[0].ParameterType == typeof(char))
                       && p[1].ParameterType == typeof(bool) && p[2].ParameterType == typeof(bool);
            });
            var sb = new StringBuilder();
            if (has != null)
            {
                bool isChar = has.GetParameters()[0].ParameterType == typeof(char);
                foreach (char c in RequiredChars)
                {
                    object arg = isChar ? (object)c : (object)(int)c;
                    bool ok = false;
                    try { ok = (bool)has.Invoke(asset, new[] { arg, false, true }); } catch { }
                    if (!ok) sb.Append(c);
                }
                return sb.ToString();
            }
            // نسخ لا تحوي HasCharacter(…, tryAdd): نجرّب TryAddCharacters
            var tryAdd = _tFontAsset.GetMethods(BindingFlags.Public | BindingFlags.Instance).FirstOrDefault(mm =>
                mm.Name == "TryAddCharacters" && mm.GetParameters().Length >= 1 && mm.GetParameters()[0].ParameterType == typeof(string));
            if (tryAdd != null)
            {
                var args = new object[tryAdd.GetParameters().Length];
                args[0] = RequiredChars;
                for (int i = 1; i < args.Length; i++)
                {
                    var p = tryAdd.GetParameters()[i];
                    args[i] = p.ParameterType == typeof(bool) ? (object)false : null;
                }
                try
                {
                    object r = tryAdd.Invoke(asset, args);
                    if (r is bool && !(bool)r)
                        return args.Length > 1 && args[1] is string ? (string)args[1] : RequiredChars;
                }
                catch { }
            }
            return "";
        }

        static string Hex(string s)
        {
            return string.Join(" ", s.Select(c => "U+" + ((int)c).ToString("X4")).ToArray());
        }

        // إن لم تضم اللعبة شيدر «TextMeshPro/Mobile/Distance Field» (الذي تستخدمه CreateFontAsset) نعطي TMP
        // شيدر SDF من خطوط اللعبة نفسها.
        bool EnsureSdfShader(out string why)
        {
            why = "";
            if (_tShaderUtil == null) return true;
            var prop = _tShaderUtil.GetProperty("ShaderRef_MobileSDF", BindingFlags.Public | BindingFlags.Static);
            Shader cur = null;
            try { cur = prop != null ? prop.GetValue(null, null) as Shader : null; } catch { }
            if (cur == null) cur = Shader.Find("TextMeshPro/Mobile/Distance Field");
            if (cur != null) return true;

            Shader game = null;
            foreach (Object fa in Resources.FindObjectsOfTypeAll(_tFontAsset))
            {
                var mat = GetMember(fa, "material") as Material;
                if (mat != null && mat.shader != null && mat.shader.name.IndexOf("Distance Field", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    game = mat.shader;
                    break;
                }
            }
            if (game == null)
            {
                foreach (Shader s in Resources.FindObjectsOfTypeAll(typeof(Shader)))
                    if (s != null && s.name.StartsWith("TextMeshPro/") && s.name.Contains("Distance Field") && !s.name.Contains("Overlay"))
                    {
                        game = s;
                        break;
                    }
            }
            if (game == null)
            {
                why = "لا يوجد شيدر TextMeshPro SDF محمّل بعد";
                return false;
            }
            bool set = false;
            foreach (var f in _tShaderUtil.GetFields(BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public))
            {
                if (f.FieldType == typeof(Shader) && f.Name.IndexOf("MobileSDF", StringComparison.OrdinalIgnoreCase) >= 0
                    && f.Name.IndexOf("Mask", StringComparison.OrdinalIgnoreCase) < 0)
                {
                    try { f.SetValue(null, game); set = true; } catch { }
                }
            }
            Log("شيدر TMP Mobile SDF غير موجود في اللعبة — استخدمت شيدرها: " + game.name + (set ? "" : " (تعذّر الضبط)"));
            if (!set) why = "تعذّر ضبط شيدر TMP";
            return set;
        }

        // ------------------------------------------------------------------ مصادر الخط
        IEnumerable<KeyValuePair<string, Func<Font>>> Candidates()
        {
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var list = new List<KeyValuePair<string, Func<Font>>>();
            Action<string> addFile = p =>
            {
                if (string.IsNullOrEmpty(p)) return;
                try
                {
                    p = p.Trim().Trim('"');
                    if (p.StartsWith("~/")) p = Path.Combine(Home(), p.Substring(2));
                    if (!File.Exists(p) || !seen.Add(Path.GetFullPath(p))) return;
                }
                catch { return; }
                string path = p;
                list.Add(new KeyValuePair<string, Func<Font>>(path, () => new Font(path)));
            };

            addFile(_fontPath.Value);

            var plat = Application.platform;
            if (plat == RuntimePlatform.OSXPlayer || plat == RuntimePlatform.OSXEditor)
            {
                foreach (var p in new[]
                {
                    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
                    "/Library/Fonts/Arial Unicode.ttf",
                    "~/Library/Fonts/Arial Unicode.ttf",
                    "/System/Library/Fonts/Supplemental/Arial.ttf",
                    "/Library/Fonts/Arial.ttf",
                    "/System/Library/Fonts/Supplemental/Tahoma.ttf",
                    "/System/Library/Fonts/GeezaPro.ttc",
                    "/System/Library/Fonts/SFArabic.ttf",
                }) addFile(p);
            }
            else if (plat == RuntimePlatform.WindowsPlayer || plat == RuntimePlatform.WindowsEditor)
            {
                string win = Environment.GetEnvironmentVariable("WINDIR");
                if (string.IsNullOrEmpty(win)) win = @"C:\Windows";
                foreach (var f in new[] { "arial.ttf", "ARIALUNI.TTF", "tahoma.ttf", "segoeui.ttf", "times.ttf" })
                    addFile(Path.Combine(Path.Combine(win, "Fonts"), f));
                string local = Environment.GetEnvironmentVariable("LOCALAPPDATA");
                if (!string.IsNullOrEmpty(local))
                    foreach (var f in new[] { "arial.ttf", "NotoSansArabic-Regular.ttf" })
                        addFile(Path.Combine(Path.Combine(Path.Combine(local, "Microsoft"), "Windows"), Path.Combine("Fonts", f)));
                // Proton / Wine (مثل ستيم دك): خطوط لينكس متاحة عبر القرص Z:
                if (Directory.Exists(@"Z:\usr\share\fonts"))
                    foreach (var p in ScanLinuxFonts(new[] { @"Z:\usr\share\fonts", @"Z:\usr\local\share\fonts", @"Z:\home\deck\.local\share\fonts" }))
                        addFile(p);
            }
            else
            {
                foreach (var p in ScanLinuxFonts(new[]
                {
                    "/usr/share/fonts", "/usr/local/share/fonts",
                    Path.Combine(Home(), ".local/share/fonts"), Path.Combine(Home(), ".fonts"),
                })) addFile(p);
            }

            // خط مرفق مع الإضافة (يضعه معرّب الألعاب بجانبها)
            try
            {
                string dir = Path.GetDirectoryName(Info.Location);
                foreach (var f in Directory.GetFiles(dir).Where(IsFontFile).OrderBy(f => f))
                    addFile(f);
            }
            catch { }

            // خطوط النظام كما يعرفها Unity
            try
            {
                var gp = typeof(Font).GetMethod("GetPathsToOSFonts", BindingFlags.Public | BindingFlags.Static);
                var paths = gp != null ? gp.Invoke(null, null) as string[] : null;
                if (paths != null)
                    foreach (var p in paths.Where(x => ArabicScore(Path.GetFileName(x)) > 0).OrderByDescending(x => ArabicScore(Path.GetFileName(x))))
                        addFile(p);
            }
            catch { }

            foreach (var c in list) yield return c;

            // أخيراً: بالاسم من خطوط النظام
            string[] names = _osFontNames.Value.Split(',').Select(s => s.Trim()).Where(s => s.Length > 0).ToArray();
            foreach (var n in names)
            {
                string name = n;
                yield return new KeyValuePair<string, Func<Font>>("OS:" + name, () => Font.CreateDynamicFontFromOSFont(name, _samplingSize.Value));
            }
        }

        static string Home()
        {
            return Environment.GetEnvironmentVariable("HOME") ?? Environment.GetFolderPath(Environment.SpecialFolder.Personal);
        }

        static bool IsFontFile(string f)
        {
            string e = Path.GetExtension(f).ToLowerInvariant();
            return e == ".ttf" || e == ".otf" || e == ".ttc";
        }

        // ترتيب خطوط لينكس: Noto Sans Arabic أولاً ثم بقية الخطوط العربية ثم DejaVu Sans (يغطي أشكال العرض العربية).
        static int ArabicScore(string file)
        {
            string f = (file ?? "").ToLowerInvariant();
            if (!IsFontFile(f)) return 0;
            if (f.Contains("bold") || f.Contains("italic") || f.Contains("oblique") || f.Contains("light")
                || f.Contains("thin") || f.Contains("black") || f.Contains("condensed") || f.Contains("mono")) return 0;
            if (f.StartsWith("notosansarabic") && (f.Contains("regular") || f == "notosansarabic.ttf")) return 100;
            if (f.StartsWith("notosansarabicui")) return 90;
            if (f.StartsWith("notonaskharabic")) return 80;
            if (f.Contains("arialuni") || f == "arial unicode.ttf") return 75;
            if (f.Contains("arab") || f.Contains("kacst") || f.Contains("amiri") || f.Contains("geeza")) return 60;
            if (f == "dejavusans.ttf") return 50;
            if (f == "freesans.ttf" || f == "freeserif.ttf") return 40;
            if (f == "arial.ttf" || f == "tahoma.ttf") return 30;
            return 0;
        }

        static IEnumerable<string> ScanLinuxFonts(string[] roots)
        {
            var found = new List<string>();
            foreach (var r in roots) Walk(r, 0, found);
            return found.Where(p => ArabicScore(Path.GetFileName(p)) > 0)
                        .OrderByDescending(p => ArabicScore(Path.GetFileName(p)))
                        .Take(8);
        }

        static void Walk(string dir, int depth, List<string> acc)
        {
            if (depth > 6 || acc.Count > 20000) return;
            try
            {
                if (!Directory.Exists(dir)) return;
                foreach (var f in Directory.GetFiles(dir)) if (IsFontFile(f)) acc.Add(f);
                foreach (var d in Directory.GetDirectories(dir)) Walk(d, depth + 1, acc);
            }
            catch { }
        }

        // ------------------------------------------------------------------ الإضافة احتياطياً
        void AttachEverywhere()
        {
            int added = 0;
            foreach (Object fa in Resources.FindObjectsOfTypeAll(_tFontAsset))
            {
                if (fa == null || fa == _asset) continue;
                if (AddFallback(fa)) added++;
            }
            if (_globalFallback.Value && _tSettings != null)
            {
                try
                {
                    var p = _tSettings.GetProperty("fallbackFontAssets", BindingFlags.Public | BindingFlags.Static);
                    var gl = p != null ? p.GetValue(null, null) as IList : null;
                    if (gl != null && !gl.Contains(_asset))
                    {
                        gl.Add(_asset);
                        added++;
                        Log("أضفت الخط لقائمة TMP العامة.");
                    }
                }
                catch { /* لا توجد إعدادات TMP في هذه اللعبة */ }
            }
            if (added > 0)
            {
                _fontsPatched += added;
                Log("أضفت الخط العربي احتياطياً لـ " + added + " خط (المجموع " + _fontsPatched + ").");
                RefreshTexts();
                WriteStatus("ok");
            }
        }

        bool AddFallback(Object fontAsset)
        {
            if (_fallbackMember == null) return false;
            var list = GetMember(fontAsset, _fallbackMember.Name) as IList;
            if (list == null)
            {
                Type lt = _fallbackMember is FieldInfo ? ((FieldInfo)_fallbackMember).FieldType : ((PropertyInfo)_fallbackMember).PropertyType;
                try
                {
                    list = Activator.CreateInstance(lt) as IList;
                    SetMember(fontAsset, _fallbackMember, list);
                }
                catch { return false; }
                if (list == null) return false;
            }
            if (list.Contains(_asset)) return false;
            list.Add(_asset);
            _status.Add(fontAsset.name);
            return true;
        }

        // نعيد رسم النصوص الظاهرة كي تُستبدل المربعات فوراً
        void RefreshTexts()
        {
            if (_tText == null) return;
            var hpc = _tText.GetProperty("havePropertiesChanged", BindingFlags.Public | BindingFlags.Instance);
            var force = _tText.GetMethods(BindingFlags.Public | BindingFlags.Instance)
                .FirstOrDefault(m => m.Name == "ForceMeshUpdate" && m.GetParameters().All(p => p.IsOptional));
            foreach (Object o in Resources.FindObjectsOfTypeAll(_tText))
            {
                var c = o as Component;
                if (c == null || !c.gameObject.activeInHierarchy || !c.gameObject.scene.IsValid()) continue;
                try
                {
                    if (hpc != null && hpc.CanWrite) hpc.SetValue(c, true, null);
                    else if (force != null) force.Invoke(c, force.GetParameters().Select(p => p.DefaultValue).ToArray());
                }
                catch { }
            }
        }

        // ------------------------------------------------------------------ أدوات
        static object GetMember(object o, string name)
        {
            if (o == null) return null;
            var t = o.GetType();
            try
            {
                var f = t.GetField(name, BindingFlags.Public | BindingFlags.Instance);
                if (f != null) return f.GetValue(o);
                var p = t.GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
                if (p != null && p.GetIndexParameters().Length == 0) return p.GetValue(o, null);
            }
            catch { }
            return null;
        }

        static void SetMember(object o, MemberInfo m, object v)
        {
            if (m is FieldInfo) ((FieldInfo)m).SetValue(o, v);
            else ((PropertyInfo)m).SetValue(o, v, null);
        }

        void Log(string s)
        {
            Logger.LogInfo(s);
        }

        // ملف حالة صغير يقرؤه معرّب الألعاب (ويدخل في تقرير المشكلة)
        void WriteStatus(string state)
        {
            try
            {
                var sb = new StringBuilder();
                sb.AppendLine("state=" + state);
                sb.AppendLine("version=" + Version);
                sb.AppendLine("unity=" + Application.unityVersion);
                sb.AppendLine("platform=" + Application.platform);
                sb.AppendLine("tmp=" + (_tFontAsset != null ? _tFontAsset.Assembly.GetName().Name : ""));
                sb.AppendLine("font=" + _assetSource);
                sb.AppendLine("patched=" + _fontsPatched);
                sb.AppendLine("fonts=" + string.Join(", ", _status.Distinct().Take(40).ToArray()));
                File.WriteAllText(Path.Combine(Paths.BepInExRootPath, "ArabizerTMPFont.status.txt"), sb.ToString(), Encoding.UTF8);
            }
            catch { }
        }
    }

    // كائن تشغيل مستقل للحلقة الرئيسية (لا يتأثر بحذف كائن BepInEx)
    public class Runner : MonoBehaviour { }
}
