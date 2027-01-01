/* محرك 2.x لا يعرف إلا Shift-JIS، فالعربية تصله برموز محجوزة (S4_MAP). هنا تُرسم من خطنا، ولا يُلمس خط اللعبة. */
#include "plugin.h"
#include "artable.h"
#include <string.h>

static DWORD(WINAPI *real_outline)(HDC, UINT, UINT, LPGLYPHMETRICS, DWORD, LPVOID, const MAT2 *);
static BOOL(WINAPI *real_text)(HDC, int, int, LPCWSTR, int);
static BOOL(WINAPI *real_extent)(HDC, LPCWSTR, int, LPSIZE);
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

/* خطنا بحجم خط اللعبة الحالي وسماكته */
static HFONT ours(HDC d) {
    static struct { LOGFONTW want; HFONT font; } made[32];
    static int n, next;
    LOGFONTW l;
    int i;
    memset(&l, 0, sizeof l);
    GetObjectW(GetCurrentObject(d, OBJ_FONT), sizeof l, &l);
    for (i = 0; i < n; i++) if (!memcmp(&made[i].want, &l, sizeof l)) return made[i].font;
    if (n < 32) i = n++;
    else { i = next; next = (next + 1) & 31; DeleteObject(made[i].font); }
    made[i].want = l;
    l.lfCharSet = DEFAULT_CHARSET;
    lstrcpyW(l.lfFaceName, our_face);
    return made[i].font = CreateFontIndirectW(&l);
}

static DWORD WINAPI my_outline(HDC d, UINT c, UINT f, LPGLYPHMETRICS g, DWORD z, LPVOID b, const MAT2 *m) {
    WCHAR w = f & GGO_GLYPH_INDEX ? 0 : form(c);
    HGDIOBJ was;
    DWORD r;
    if (!w) return real_outline(d, c, f, g, z, b, m);
    was = SelectObject(d, ours(d));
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
    if (!w) return real_extent(d, s, n, z);
    was = SelectObject(d, ours(d));
    r = real_extent(d, &w, 1, z);
    SelectObject(d, was);
    return r;
}

int font_start(const WCHAR *file, const WCHAR *face) {
    WCHAR p[MAX_PATH];
    path_near_game(p, file);
    if (!*face || !AddFontResourceExW(p, FR_PRIVATE, 0)) { logf_("font file %lu", GetLastError()); return 0; }
    lstrcpynW(our_face, face, LF_FACESIZE);
    real_outline = hook_import("GDI32.dll", "GetGlyphOutlineW", my_outline);
    real_text = hook_import("GDI32.dll", "TextOutW", my_text);
    real_extent = hook_import("GDI32.dll", "GetTextExtentPoint32W", my_extent);
    logf_("gdi %d %d %d", real_outline != 0, real_text != 0, real_extent != 0);
    return real_outline && real_text && real_extent;
}
