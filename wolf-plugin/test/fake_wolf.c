/* لعبة وهمية كتبناها للفحص: فيها كائن نص ودالتا التجهيز والرسم بشكل محرك WOLF 2.x، ولا شيء من ملفات أي لعبة.
   تعرض ما يطلبه ملف scene.txt وتطبع ما رسمته. الأوامر، سطر لكل أمر:
   T <رقم الكائن> <نص بالست عشري>   ضع هذا النص الأصلي في الكائن
   D <رقم الكائن>                  ارسم إطاراً واطبع ما ظهر
   W <رقم الكائن> <ملي ثانية>      ارسم كل 5 ملي ثانية حتى يتغير المعروض أو ينتهي الوقت
   P <رقم الكائن>                  مقاس الصورة التي فيها النص: العرض والارتفاع، كل واحد مرتين (بداية الحركة ونهايتها)
   X <رقم الكائن> <س> <ص>          مكانه على الشاشة
   K <رقم الكائن> <عدد>            يُكتب حرفاً حرفاً، وظهر منه هذا العدد
   S <رقم الكائن> <عدد>            انتظار وسط الجملة بعد هذا العدد
   Q <رقم الكائن> <ملي ثانية>      بعد هذه المدة تضع اللعبة الصورة نفسها ثانية
   E 0                            توقف مفاجئ بلا إغلاق
   M <رقم الكائن> <رقم آخر>        انقل الكائن إلى مكان آخر في الذاكرة كما يفعل محرك 2.20
   G <رمز الحرف بالست عشري>        عرض الحرف كما ترسمه GDI
   R <رمز الحرف بالست عشري>        هل يجده المحرك في خط لاتيني؟ ما لا يجده في نطاقات الخط لا يرسمه */
#include <windows.h>
#include <mmsystem.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifndef ARGS
#define ARGS 0x1c
#endif
#define STR_(x) #x
#define STR(x) STR_(x)
#define THISCALL __attribute__((thiscall))

typedef struct { DWORD proxy; union { char in[16]; char *out; } u; DWORD n, cap; } Str;
typedef struct { DWORD proxy; int *at, *end, *cap; } Ints;      /* std::vector<int> */
typedef struct {
    Str shown, source, drawn;
#if ARGS == 0x1c
    float x, y;
#else
    int x, y;
#endif
    char gap[0x88 - 0x5c]; char typed[8], gap4[12]; Ints wide, top, high; char gap1[0xe4 - 0xcc]; int limit, show; char gap2[8]; int width;
    int typed_from; char gap3[0x1b8 - 0xfc]; int size[4];
} Text;
typedef char offsets[sizeof(Str) == 28 && sizeof(Text) == 0x1c8 ? 1 : -1];
#define CHARS(s) ((s)->cap >= 16 ? (s)->u.out : (s)->u.in)

static void set(Str *s, const char *t, DWORD n) {
    if (n > s->cap) {
        char *b = malloc(n + 1);
        if (s->cap >= 16) free(s->u.out);
        s->u.out = b;
        s->cap = n;
    }
    memcpy(CHARS(s), t, n);
    CHARS(s)[n] = 0;
    s->n = n;
}
void *THISCALL copy_str(Str *to, const Str *from) __asm__("_copy_str_");
void *THISCALL copy_str(Str *to, const Str *from) { set(to, CHARS(from), from->n); return to; }

static void lines_of(Text *o) {
    DWORD i;
    int n = 0, w = 0;
    if (!o->wide.at) { o->wide.at = calloc(100, 4); o->high.at = calloc(100, 4); }
    for (i = 0; i <= o->shown.n && n < 99; i++) {
        if (i == o->shown.n || CHARS(&o->shown)[i] == '\n') { o->wide.at[n] = w; o->high.at[n++] = 20; w = 0; }
        else if (CHARS(&o->shown)[i] == 1) i += (BYTE)CHARS(&o->shown)[i + 1];
        else w += 10;
    }
    o->wide.end = o->wide.at + n;
    o->high.end = o->high.at + n;
}

void prepare_body(Text *o) {
    DWORD i;
    set(&o->shown, CHARS(&o->source), o->source.n);
    o->width = 0;
    for (i = 0; i < o->shown.n; i++) if (CHARS(&o->shown)[i] == 1) i += (BYTE)CHARS(&o->shown)[i + 1]; else o->width += 10;
    lines_of(o);
}
int differs(Text *o) { return o->source.n != o->drawn.n || memcmp(CHARS(&o->source), CHARS(&o->drawn), o->source.n); }
static char frame[20000];
static int frame_width;
int draw_body(Text *o, const DWORD *a) {
    DWORD i;
    double x = *(const double *)(a + 1), typed;
    memcpy(&typed, o->typed, 8);
    if (x != 1.0) { printf("bad args\n"); exit(3); }
    if (!(a[0] & 255)) return 7;
    for (i = 0; i < o->shown.n && !(o->show > 0 && (int)i >= o->limit) && !(o->show < 0 && (int)i >= (int)typed + o->typed_from); i++) sprintf(frame + 2 * i, "%02x", (BYTE)CHARS(&o->shown)[i]);
    frame[2 * i] = 0;
    frame_width = o->width;
    return 7;
}

/* قياس النص كما في المحرك: يُنادى الرسم بلا رسم، ثم يُحسب المقاس */
void size_body(Text *o, int *w, int *h) {
    DWORD i;
    *w = o->width;
    *h = 20;
    for (i = 0; i < o->shown.n; i++) if (CHARS(&o->shown)[i] == '\n') *h += 20;
}

/* بداية كل دالة بالبايتات التي يولّدها مترجم المحرك نفسه */
__asm__(".intel_syntax noprefix\n.text\n"
        "_prepare_:\n"
#ifdef UNKNOWN
        "nop\n"
        ".byte 0x55,0x8b,0xec,0x83,0xec,0x08,0x89,0x4d,0xfc,0x8b,0x45,0xfc,0x83,0xc0,0x1c,0x50,0x90,0x8b,0x4d,0xfc,0x83,0xc1,0x38\n"
#elif defined(CHECKED)
        ".byte 0x55,0x8b,0xec,0x83,0xec,0x10,0x57,0x51,0x8d,0x7d,0xf0,0xb9,4,0,0,0,0xb8,0xcc,0xcc,0xcc,0xcc,0xf3,0xab,0x59,0x89,0x4d,0xfc\n"
        ".byte 0x8b,0x45,0xfc,0x83,0xc0,0x1c,0x50,0x8b,0x4d,0xfc,0x83,0xc1,0x38\n"
#else
        ".byte 0x55,0x8b,0xec,0x83,0xec,0x08,0x89,0x4d,0xfc,0x8b,0x45,0xfc,0x83,0xc0,0x1c,0x50,0x8b,0x4d,0xfc,0x83,0xc1,0x38\n"
#endif
        "call _copy_\n"
        "push dword ptr [ebp-4]\ncall _prepare_body\nadd esp,4\n"
#ifdef CHECKED
        "pop edi\n"
#endif
        ".byte 0x8b,0xe5,0x5d,0xc3\n"
        "_copy_: jmp _copy_str_\n"
        "_draw_:\n"
        ".byte 0x55,0x8b,0xec,0x6a,0xff,0x68,0,0,0,0\n"
        "sub esp,8\nmov [ebp-16],ecx\n"
#ifdef CHECKED
        "jmp 2f\n.byte 0x83,0xb8,0xe8,0,0,0,0,0x7e,0x19,0x8b,0x4d,0xec,0x8b,0x91,0xe4,0,0,0\n"
#else
        "jmp 2f\n.byte 0x83,0xba,0xe8,0,0,0,0,0x7e,0x1f,0x8b,0x85,0x90,0xfd,0xff,0xff,0x8b,0x88,0xe4,0,0,0\n"
#endif
        ".byte 0xdd,0x81,0x88,0,0,0,0xe8,0,0,0,0,0x8b,0x95,0,0,0,0,0x03,0x82,0xf8,0,0,0\n2:"
        "push ecx\ncall _differs\nadd esp,4\ntest eax,eax\njz 1f\n"
        "mov ecx,[ebp-16]\ncall _prepare_\n"
        "1: lea eax,[ebp+8]\npush eax\npush dword ptr [ebp-16]\ncall _draw_body\nadd esp,8\n"
        ".byte 0x8b,0xe5,0x5d\nret " STR(ARGS) "\n"
        /* قياس النص: منها ومن نداءاتها يُعرف أين تحفظ الصورة مقاسها */
        "_measure_:\n"
#ifdef CHECKED
        ".byte 0x55,0x8b,0xec,0x83,0xec,0x08,0x56,0xc7,0x45,0xf8,0xcc,0xcc,0xcc,0xcc,0xc7,0x45,0xfc,0xcc,0xcc,0xcc,0xcc,0x89,0x4d,0xf8\n"
#else
        ".byte 0x55,0x8b,0xec,0x83,0xec,0x08,0x56,0x89,0x4d,0xf8\n"
#endif
#if ARGS == 0x1c
        "fld1\nsub esp,8\nfstp qword ptr [esp]\n"
#endif
        "fld1\nsub esp,8\nfstp qword ptr [esp]\nfld1\nsub esp,8\nfstp qword ptr [esp]\n"
        ".byte 0x6a,0x00,0x8b,0x4d,0xf8\ncall _draw_\n"
        ".byte 0x8b,0x45,0x0c,0xc7,0x00,0,0,0,0,0x8b,0x4d,0x08,0xc7,0x01,0,0,0,0\n"
        "jmp 3f\n.byte 0x81,0xc1,0x9c,0,0,0,0x81,0xc1,0xac,0,0,0,0x81,0xc1,0xbc,0,0,0\n3:"
        "push [ebp+12]\npush [ebp+8]\npush [ebp-8]\ncall _size_body\nadd esp,12\n"
        ".byte 0x5e,0x8b,0xe5,0x5d\nret 8\n"
        /* الصورة: النص بعد 8 بايت من بدايتها، ومقاسها بعده */
        "_picture_:\n"
        ".byte 0x55,0x8b,0xec,0x83,0xec,0x40,0x89,0x4d,0xc4\n"
        ".byte 0x8d,0x55,0xf0,0x52,0x8d,0x45,0xec,0x50,0x8b,0x4d,0xc4,0x83,0xc1,0x08\ncall _measure_\n"
        ".byte 0x8b,0x4d,0xc4,0x8b,0x55,0xec,0x89,0x91,0xc0,1,0,0,0x8b,0x45,0xc4,0x8b,0x4d,0xf0,0x89,0x88,0xc8,1,0,0\n"
        ".byte 0x8b,0x4d,0xc4,0x8b,0x55,0xec,0x89,0x91,0xc4,1,0,0,0x8b,0x45,0xc4,0x8b,0x4d,0xf0,0x89,0x88,0xcc,1,0,0\n"
        ".byte 0x8b,0xe5,0x5d,0xc3\n"
        /* وضعها ثانية والنص كما هو: يُكتب المقاس الأول وحده (المحرك يفعلها كل إطار ما دام الحوار يُكتب) */
        "_again_:\n"
        ".byte 0x55,0x8b,0xec,0x83,0xec,0x40,0x89,0x4d,0xc4\n"
        ".byte 0x8d,0x55,0xf0,0x52,0x8d,0x45,0xec,0x50,0x8b,0x4d,0xc4,0x83,0xc1,0x08\ncall _measure_\n"
        ".byte 0x8b,0x4d,0xc4,0x8b,0x55,0xec,0x89,0x91,0xc0,1,0,0,0x8b,0x45,0xc4,0x8b,0x4d,0xf0,0x89,0x88,0xc8,1,0,0\n"
        ".byte 0x8b,0xe5,0x5d,0xc3\n"
        ".att_syntax\n");
extern char draw_[] __asm__("_draw_"), picture_[] __asm__("_picture_"), again_[] __asm__("_again_");

static int paint(Text *o, DWORD on) {
#if ARGS == 0x1c
    return ((int(THISCALL *)(Text *, DWORD, double, double, double))draw_)(o, on, 1.0, 2.0, 1.0);
#else
    return ((int(THISCALL *)(Text *, DWORD, double, double))draw_)(o, on, 1.0, 2.0);
#endif
}

/* كالمحرك: يأخذ عنوان الدالة وقت التشغيل ويسألها عن نطاقات الخط قبل رسم أي حرف */
typedef DWORD(WINAPI *Ranges)(HDC, LPGLYPHSET);
static Ranges ranges_early, ranges_late;
static Ranges ranges_find(void) { return (Ranges)(void *)GetProcAddress(GetModuleHandleW(L"gdi32.dll"), "GetFontUnicodeRanges"); }
static int in_font(Ranges f, HDC d, WCHAR w) {
    DWORD i, n = f(d, 0);
    GLYPHSET *g = malloc(n);
    int found = 0;
    if (!n || f(d, g) != n || g->cbThis != n) return -1;
    for (i = 0; i < g->cRanges; i++) if (w >= g->ranges[i].wcLow && w < g->ranges[i].wcLow + g->ranges[i].cGlyphs) found = 1;
    free(g);
    return found;
}

#ifdef CHECKED
/* منذ 2.255: دوال الرسم أيضاً بعناوين تُؤخذ وقت التشغيل وتبقى في بيانات المحرك، لا مستوردة */
static DWORD(WINAPI *volatile outline_at)(HDC, UINT, UINT, LPGLYPHMETRICS, DWORD, LPVOID, const MAT2 *);
static BOOL(WINAPI *volatile text_at)(HDC, int, int, LPCWSTR, int);
static BOOL(WINAPI *volatile extent_at)(HDC, LPCWSTR, int, LPSIZE);
static void(WINAPI *volatile quit_at)(int);
#define PostQuitMessage quit_at
#define GetGlyphOutlineW outline_at
#define TextOutW text_at
#undef GetTextExtentPoint32W
#define GetTextExtentPoint32W extent_at
#endif

int main(void) {
    static Text text[8];
    static char line[40000], was[20000];
    Text *o;
    FILE *f = fopen("scene.txt", "r");
    int i, k, ms;
    HDC d = CreateCompatibleDC(0);
    HFONT font = CreateFontW(-100, 0, 0, 0, 400, 0, 0, 0, SHIFTJIS_CHARSET, 0, 0, 0, 0, L"MS Gothic");
    HFONT latin = CreateFontW(-100, 0, 0, 0, 400, 0, 0, 0, DEFAULT_CHARSET, 0, 0, 0, 0, L"Arial");
    SelectObject(d, font);
    ranges_early = ranges_find();
#ifdef CHECKED
    outline_at = (void *)GetProcAddress(GetModuleHandleW(L"gdi32.dll"), "GetGlyphOutlineW");
    text_at = (void *)GetProcAddress(GetModuleHandleW(L"gdi32.dll"), "TextOutW");
    quit_at = (void *)GetProcAddress(LoadLibraryW(L"user32.dll"), "PostQuitMessage");
    extent_at = (void *)GetProcAddress(GetModuleHandleW(L"gdi32.dll"), "GetTextExtentPoint32W");
#endif
    setvbuf(stdout, 0, _IONBF, 0);
    for (i = 0; i < 8; i++) text[i].shown.cap = text[i].source.cap = text[i].drawn.cap = 15;
    if (!f || !timeGetTime()) return 2;
    ranges_late = ranges_find();
    timeBeginPeriod(1);
    while (fgets(line, sizeof line, f)) {
        char *hex = line + 4;
        if (line[0] == 'G') {
            WCHAR w = (WCHAR)strtol(line + 2, 0, 16);
            static const MAT2 m = {{0, 1}, {0, 0}, {0, 0}, {0, 1}};
            GLYPHMETRICS g = {0};
            SIZE z = {0};
            GetGlyphOutlineW(d, w, GGO_METRICS, &g, 0, 0, &m);
            GetTextExtentPoint32W(d, &w, 1, &z);
            if (!TextOutW(d, 0, 0, &w, 1)) z.cx = -1;
            printf("glyph %x %d %ld\n", w, g.gmCellIncX, z.cx);
            continue;
        }
        if (line[0] == 'R') {
            WCHAR w = (WCHAR)strtol(line + 2, 0, 16);
            SelectObject(d, latin);
            printf("range %x %d %d\n", w, in_font(ranges_early, d, w), in_font(ranges_late, d, w));
            SelectObject(d, font);
            continue;
        }
        o = &text[(line[2] - '0') & 7];
        if (line[0] == 'M') {
            text[(line[4] - '0') & 7] = *o;
            memset(o, 0, sizeof *o);
            o->shown.cap = o->source.cap = o->drawn.cap = 15;
        } else if (line[0] == 'S') {
            o->show = 1;
            o->limit = atoi(hex);
        } else if (line[0] == 'K') {
            double v = atoi(hex);
            o->show = -1;
            memcpy(o->typed, &v, 8);
        } else if (line[0] == 'X') {
            int x = 0, y = 0;
            sscanf(hex, "%d %d", &x, &y);
            o->x = x;
            o->y = y;
        } else if (line[0] == 'Q') {
            Sleep(atoi(hex));
            ((void(THISCALL *)(char *))again_)((char *)o - 8);
        } else if (line[0] == 'B') {            /* أُغلقت النافذة ثم علقت العملية فأُنهيت */
            PostQuitMessage(0);
            printf("end\n");
            TerminateProcess(GetCurrentProcess(), 0);
        } else if (line[0] == 'E') {            /* توقف مفاجئ كما تتعطل اللعبة */
            printf("end\n");
            TerminateProcess(GetCurrentProcess(), 0);
        } else if (line[0] == 'P') {
            printf("P %ld %d %d %d %d\n", (long)(o - text), o->size[0], o->size[1], o->size[2], o->size[3]);
        } else if (line[0] == 'T') {
            static char raw[20000];
            for (k = 0; hex[2 * k] > ' '; k++) { unsigned v; sscanf(hex + 2 * k, "%2x", &v); raw[k] = (char)v; }
            set(&o->source, raw, k);
        } else if (line[0] == 'D' || line[0] == 'W') {
            DWORD t0 = timeGetTime(), slow = 0;
            char *src = CHARS(&o->source);
            static char copy[20000];
            k = o->source.n;
            memcpy(copy, src, k + 1);
            ms = line[0] == 'W' ? atoi(hex) : 0;
            strcpy(was, "");
            /* كالمحرك: القياس مرة حين يوضع النص (منه يُحسب المربع)، ثم الرسم وحده كل إطار */
            if (differs(o)) ((void(THISCALL *)(char *))picture_)((char *)o - 8);
            for (;;) {
                DWORD t1 = timeGetTime();
                if (paint(o, 1) != 7) { printf("bad return\n"); return 3; }
                t1 = timeGetTime() - t1;
                if (t1 > slow) slow = t1;
                /* منطق اللعبة يرى أصله دائماً، وبالمكان نفسه في الذاكرة */
                if (src != CHARS(&o->source) || (int)o->source.n != k || memcmp(src, copy, k + 1) || differs(o)) {
                    printf("source changed\n");
                    return 4;
                }
                if (!*was) strcpy(was, frame);
                if (!ms || strcmp(was, frame) || timeGetTime() - t0 > (DWORD)ms) break;
                Sleep(5);
            }
            printf("%c %ld %d %lu %s\n", line[0], (long)(o - text), frame_width, slow, frame);
        }
    }
    timeEndPeriod(1);
    Sleep(500);     /* لعبة تُغلق في أول أجزاء من الثانية يُسقطها Wine أحياناً وخيوط الإضافة ما زالت تبدأ، ولا لعبة حقيقية كذلك */
    printf("end\n");
    return 0;
}
