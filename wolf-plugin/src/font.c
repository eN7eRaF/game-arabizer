/* محرك 2.x لا يعرف إلا Shift-JIS، فالعربية تصله برموز محجوزة (S4_MAP). هنا تُرسم من خطنا، ولا يُلمس خط اللعبة. */
#include "plugin.h"
#include "artable.h"
#include <string.h>

static DWORD(WINAPI *real_outline)(HDC, UINT, UINT, LPGLYPHMETRICS, DWORD, LPVOID, const MAT2 *);
static BOOL(WINAPI *real_text)(HDC, int, int, LPCWSTR, int);
static BOOL(WINAPI *real_extent)(HDC, LPCWSTR, int, LPSIZE);
static DWORD(WINAPI *real_ranges)(HDC, LPGLYPHSET);
static FARPROC(WINAPI *real_address)(HMODULE, LPCSTR);
static WCHAR our_face[LF_FACESIZE];

static WCHAR form(UINT c) {
    int a = 0, b = AR_N - 1;
    while (a <= b) {
        int m = (a + b) / 2;
        if (ar_key[m] == c) return ar_form[m];
        if (ar_key[m] < c) a = m + 1; else b = m - 1;
    }
    return 0;
}

int font_is_ours(WORD sjis) {
    static BYTE set[8192];
    static int made;
    if (!made) {
        int i;
        for (i = 0; i < AR_N; i++) set[ar_sjis[i] >> 3] |= 1 << (ar_sjis[i] & 7);
        made = 1;
    }
    return set[sjis >> 3] >> (sjis & 7) & 1;
}

static struct { LOGFONTW want; HFONT font; int cell, em; } made[32];
static int n_made;

/* خطنا بحجم خط اللعبة الحالي وسماكته */
static HFONT ours(HDC d) {
    static int next;
    LOGFONTW l;
    TEXTMETRICW t = {0};
    HGDIOBJ was;
    HFONT font;
    int i;
    memset(&l, 0, sizeof l);
    GetObjectW(GetCurrentObject(d, OBJ_FONT), sizeof l, &l);
    for (i = 0; i < n_made; i++) if (!memcmp(&made[i].want, &l, sizeof l)) return made[i].font;
    if (n_made < 32) i = n_made++;
    else { i = next; next = (next + 1) & 31; DeleteObject(made[i].font); }
    made[i].want = l;
    l.lfCharSet = DEFAULT_CHARSET;
    lstrcpyW(l.lfFaceName, our_face);
    made[i].font = font = CreateFontIndirectW(&l);
    GetTextMetricsW(d, &t);
    made[i].em = t.tmHeight - t.tmInternalLeading;
    was = SelectObject(d, font);
    GetTextMetricsW(d, &t);
    SelectObject(d, was);
    made[i].cell = t.tmHeight;
    return font;
}

/* ارتفاع خطنا حين تكتب اللعبة بهذا الحجم. المحرك يكبّر الخط بقدر فراغ أعلى خط اللعبة، ويرسمه مضاعفاً (8 عادة) للتنعيم،
   فالمهم النسبة بين الارتفاعين. الخط المصنوع لهذا الحجم أولاً، وإلا فأكبر خط. */
int font_cell(int size) {
    int i, times, big = -1;
    for (times = 8; size > 0 && times; times /= 2)
        for (i = 0; i < n_made; i++)
            if (made[i].em > 0 && abs(made[i].em - size * times) <= times / 4) return (made[i].cell * size + made[i].em - 1) / made[i].em;
    for (i = 0; i < n_made; i++) if (made[i].em > 0 && (big < 0 || made[i].em > made[big].em)) big = i;
    return big < 0 ? size : (made[big].cell * size + made[big].em - 1) / made[big].em;
}

static DWORD WINAPI my_outline(HDC d, UINT c, UINT f, LPGLYPHMETRICS g, DWORD z, LPVOID b, const MAT2 *m) {
    WCHAR w = f & GGO_GLYPH_INDEX ? 0 : form(c);
    HGDIOBJ was;
    DWORD r;
    HFONT font = ours(d);
    if (!w) return real_outline(d, c, f, g, z, b, m);
    was = SelectObject(d, font);
    r = real_outline(d, w, f, g, z, b, m);
    SelectObject(d, was);
    return r;
}

static WCHAR one(LPCWSTR s, int n) { return n == 1 || (n == 2 && !s[1]) ? form(s[0]) : 0; }

/* المحرك يرسم حرفاً في كل نداء */
static BOOL WINAPI my_text(HDC d, int x, int y, LPCWSTR s, int n) {
    WCHAR w = one(s, n);
    HGDIOBJ was;
    BOOL r;
    if (!w) return real_text(d, x, y, s, n);
    was = SelectObject(d, ours(d));
    r = real_text(d, x, y, &w, 1);
    SelectObject(d, was);
    return r;
}

static BOOL WINAPI my_extent(HDC d, LPCWSTR s, int n, LPSIZE z) {
    WCHAR w = one(s, n);
    HGDIOBJ was;
    BOOL r;
    HFONT font = ours(d);
    if (!w) return real_extent(d, s, n, z);
    was = SelectObject(d, font);
    r = real_extent(d, &w, 1, z);
    SelectObject(d, was);
    return r;
}

/* المحرك يسأل عن نطاقات خط اللعبة ولا يرسم ما ليس فيها، والخط اللاتيني بلا رموزنا: نضيفها إلى الجواب، ولا شيء غيرها. */
static DWORD WINAPI my_ranges(HDC d, LPGLYPHSET g) {
    DWORD size = real_ranges(d, 0), n = 0;
    WCRANGE add[AR_N];
    int i;
    for (i = 0; i < AR_N; i++) {
        if (n && ar_key[i] == add[n - 1].wcLow + add[n - 1].cGlyphs) add[n - 1].cGlyphs++;
        else { add[n].wcLow = ar_key[i]; add[n++].cGlyphs = 1; }
    }
    if (!size) return 0;
    if (g) {
        if (!real_ranges(d, g)) return 0;
        memcpy(g->ranges + g->cRanges, add, n * sizeof *add);
        g->cRanges += n;
        g->cGlyphsSupported += AR_N;
        g->cbThis = size + n * sizeof *add;
    }
    return size + n * sizeof *add;
}

/* دالة رسم: مستوردة في محرك 2.20 إلى 2.24، ومنذ 2.255 يأخذ المحرك عنوانها وقت التشغيل ويحفظه في بياناته */
static void *hook_gdi(const char *name, void *to) {
    void *was = hook_import("GDI32.dll", name, to);
    if (was) return was;
    was = (void *)GetProcAddress(GetModuleHandleW(L"gdi32.dll"), name);
    return was && hook_data(was, to) ? was : 0;
}

static FARPROC WINAPI my_address(HMODULE h, LPCSTR name) {
    FARPROC p = real_address(h, name);
    return p && p == (FARPROC)(void *)real_ranges ? (FARPROC)(void *)my_ranges : p;
}

int font_start(const WCHAR *file, const WCHAR *face) {
    WCHAR p[MAX_PATH];
    int i = -1;
    path_near_game(p, file);
    if (!*face || !AddFontResourceExW(p, FR_PRIVATE, 0)) { logf_("font file %lu", GetLastError()); return 0; }
    lstrcpynW(our_face, face, LF_FACESIZE);
    real_outline = hook_gdi("GetGlyphOutlineW", my_outline);
    real_text = hook_gdi("TextOutW", my_text);
    real_extent = hook_gdi("GetTextExtentPoint32W", my_extent);
    /* المحرك يأخذ عنوانها وقت التشغيل: قد يكون أخذه قبلنا فنبدّله في بياناته، أو يأخذه بعدنا */
    real_ranges = (void *)GetProcAddress(GetModuleHandleW(L"gdi32.dll"), "GetFontUnicodeRanges");
    real_address = GetProcAddress;
    if (real_ranges) {
        hook_import("KERNEL32.dll", "GetProcAddress", my_address);
        i = hook_data(real_ranges, my_ranges);
    }
    logf_("gdi %d %d %d ranges %d", real_outline != 0, real_text != 0, real_extent != 0, i);
    return real_outline && real_text && real_extent;
}
