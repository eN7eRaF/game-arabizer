/* نص WOLF 2.x: كائن واحد فيه النص الأصلي، ونسخة مجهّزة للرسم، وآخر نص جُهّز. دالة الرسم تجهّز حين يختلفان.
   العربية تدخل أثناء التجهيز وحده ثم يعود الأصل، فلا تراها اللعبة في منطقها ولا في حفظها. */
#include "plugin.h"
#include <stdlib.h>
#include <string.h>

typedef struct { DWORD proxy; union { char in[16]; char *out; } u; DWORD n, cap; } Str;  /* std::string في المحرك */
typedef char str_is_28_bytes[sizeof(Str) == 28 ? 1 : -1];
#define CHARS(s) ((s)->cap >= 16 ? (s)->u.out : (s)->u.in)
#define READY(o) ((Str *)(o))                /* النص المجهّز للرسم */
#define SOURCE(o) ((Str *)((o) + 0x1c))
#define DRAWN(o) ((Str *)((o) + 0x38))
#define WIDTH(o) (*(int *)((o) + 0xf4))     /* عرض النص كله، ومنه تُحسب المحاذاة */
#define THISCALL __attribute__((thiscall))

static void(THISCALL *real_prepare)(DWORD);
static int(THISCALL *real_draw)(DWORD, DWORD, double, double, double);
static int(THISCALL *real_draw_220)(DWORD, DWORD, double, double);
static void *(THISCALL *copy_str)(Str *, const Str *);
static void(THISCALL *measure)(DWORD, int *, int *);   /* قياس النص كما تقيسه اللعبة حين تضعه في صورة */
static DWORD at_prepare, at_draw, at_copy;
static DWORD size_at[2];                    /* مكان عرض الصورة وارتفاعها من كائن النص، وكل منهما مرتان: بداية الحركة ونهايتها */
static int draw_args;                       /* بايت: 0x1c في 2.23 و2.24، و0x14 في 2.20 */

/* أكواد بداية الرسالة (الخط والحجم والمحاذاة) تختلف من مكان إلى آخر للجملة نفسها: خارج مفتاح الترجمة.
   الكود: 1، ثم طول ما بعده، ثم نوعه وقيمه */
static int lead(const char *s, int n) {
    int i = 0;
    while (i < n)
        if (s[i] == 1 && i + 1 < n) i += 1 + (BYTE)s[i + 1];
        else if (s[i] == '\n' || s[i] == ' ') i++;
        else break;
    return i < n ? i : n;
}

/* كلمة واحدة على الأقل، وليست عربية كتبها تعريب الملفات */
static int wanted(const char *s, int n) {
    int i = 0, run = 0, ours = 0, other = 0, word = 0;
    while (i < n) {
        BYTE c = s[i];
        if (c == 1 && i + 1 < n) { i += 1 + (BYTE)s[i + 1]; run = ours = 0; continue; }
        if (((c >= 0x81 && c <= 0x9f) || (c >= 0xe0 && c <= 0xfc)) && i + 1 < n) {
            if (font_is_ours((WORD)(c << 8 | (BYTE)s[i + 1]))) { if (++ours >= 4) return 0; run = 0; }
            else { ours = 0; if (c != 0x81) { other++; if (++run >= 2) word = 1; } else run = 0; }
            i += 2;
            continue;
        }
        ours = 0;
        if ((c | 32) >= 'a' && (c | 32) <= 'z') { other++; if (++run >= 2) word = 1; }
        else if (c >= 0xa6 && c <= 0xdf) { other++; if (++run >= 2) word = 1; }
        else run = 0;
        i++;
    }
    return other && word;
}

/* النص بعد أكواد بدايته إن كان مما يُترجم */
static const char *key(DWORD o, int *n) {
    Str *s = SOURCE(o);
    int k;
    if (s->n < 2 || s->n >= TEXT_MAX || s->n > s->cap) return 0;
    k = lead(CHARS(s), s->n);
    *n = s->n - k;
    return wanted(CHARS(s) + k, *n) ? CHARS(s) + k : 0;
}

/* المجهّز للرسم فيه عربي من رموزنا؟ */
static int arabic_shown(DWORD o) {
    Str *s = READY(o);
    const char *t = CHARS(s);
    DWORD i = 0;
    if (s->n > s->cap) return 1;            /* ليس نصاً نفهمه: لا نلمسه */
    while (i + 1 < s->n) {
        BYTE c = t[i];
        if (c == 1) { i += 1 + (BYTE)t[i + 1]; continue; }
        if ((c >= 0x81 && c <= 0x9f) || (c >= 0xe0 && c <= 0xfc)) {
            if (font_is_ours((WORD)(c << 8 | (BYTE)t[i + 1]))) return 1;
            i++;
        }
        i++;
    }
    return 0;
}

static void THISCALL my_prepare(DWORD o) {
    Str *s = SOURCE(o), keep;
    int n = 0, ar_n = 0, k;
    const char *t = key(o, &n);
    char *ar = t ? store_get(t, n, &ar_n) : 0, *all = 0;
    if (ar) {
        k = s->n - n;
        if ((all = malloc(k + ar_n + 1))) {
            memcpy(all, CHARS(s), k);
            memcpy(all + k, ar, ar_n + 1);
            ar_n += k;
        }
        free(ar);
    }
    if (!all) { real_prepare(o); return; }
    keep = *s;
    if (ar_n < 16) { memset(s->u.in, 0, 16); memcpy(s->u.in, all, ar_n); s->cap = 15; }
    else { s->u.out = all; s->cap = ar_n; }
    s->n = ar_n;
    real_prepare(o);
    *s = keep;
    copy_str(DRAWN(o), s);                  /* «آخر نص جُهّز» هو الأصل، فلا يُجهَّز ثانية كل إطار */
    free(all);
}

static int pass(DWORD o, DWORD paint, double x, double y, double z) {
    return draw_args == 0x1c ? real_draw(o, paint, x, y, z) : real_draw_220(o, paint, x, y);
}

/* اللعبة تحسب مكان الصورة من مقاس نصها المحفوظ، وتقيسه من جديد كلما أعادت وضعها: لو بقي مقاس الأصل تحت العربي
   لانزلقت الصورة بين مكانين بلا توقف. النص خارج الصور لا مقاس له هنا، فلا يُلمس */
static void new_size(DWORD o, int width) {
    int i, k, is[2], old[2], *at;
    measure(o, &is[0], &is[1]);
    for (i = 0; i < 2; i++) old[i] = *(int *)(o + size_at[i]);
    if (width <= 0 || old[0] != width) return;
    for (i = 0; i < 2; i++) for (at = (int *)(o + size_at[i]), k = 0; k < 2; k++) if (at[k] == old[i]) at[k] = is[i];
}

/* المحرك ينقل كائن النص في الذاكرة بين تجهيزه ورسمه (2.20)، فلا يُحفظ عنوانه: يُعرف من محتواه هل تأخرت ترجمته */
static int draw(DWORD o, DWORD paint, double x, double y, double z) {
    int n, width;
    const char *t;
    if (store_version() && (t = key(o, &n)) && store_ready(t, n) && !arabic_shown(o)) {
        width = WIDTH(o);
        DRAWN(o)->n = 0;                    /* يُجهَّز من جديد في هذا الإطار نفسه */
        CHARS(DRAWN(o))[0] = 0;
        if (paint & 255) {                  /* يُقاس العربي قبل رسمه */
            if (measure) new_size(o, width);
            else pass(o, 0, 1.0, 1.0, z);
        }
    }
    return pass(o, paint, x, y, z);
}
static int THISCALL my_draw(DWORD o, DWORD paint, double x, double y, double z) { return draw(o, paint, x, y, z); }
static int THISCALL my_draw_220(DWORD o, DWORD paint, double x, double y) { return draw(o, paint, x, y, 1.0); }

/* دالة القياس تنادي الرسم بلا رسم ثم تصفّر الناتجين، ومن يناديها يحفظ العرض ثم الارتفاع في الصورة (النص بعد 8 بايت
   من بدايتها). مكانهما يختلف بين الإصدارات فيُقرأ من الكود، ولا يُعتمد إلا إن اتفق عليه كل من يناديها */
static void find_measure(BYTE *t, BYTE *end) {
    BYTE *p, *q;
    DWORD at = 0, to[2], n;
    for (p = t + 64; p < end; p++) {
        if (*p != 0xe8 || (DWORD)p + 5 + *(int *)(p + 1) != at_draw || memcmp(p - 5, "\x6a\x00\x8b\x4d", 4)
            || memcmp(p + 5, "\x8b\x45\x0c\xc7\x00\0\0\0\0\x8b\x4d\x08\xc7\x01\0\0\0\0", 18)) continue;
        for (q = p; q > p - 64 && memcmp(q, "\x55\x8b\xec", 3); q--) ;
        if (at || memcmp(q, "\x55\x8b\xec", 3)) return;
        at = (DWORD)q;
    }
    if (!at) return;
    for (p = t + 64; p < end; p++) {
        if (*p != 0xe8 || (DWORD)p + 5 + *(int *)(p + 1) != at || memcmp(p - 3, "\x83\xc1\x08", 3)) continue;
        for (n = 0, q = p + 5; n < 2 && (*q == 0x8b || *q == 0x89); q += q[1] >> 6 == 1 ? 3 : 6) {
            if (q[1] >> 6 != 1 && q[1] >> 6 != 2) break;
            if (*q == 0x89) to[n++] = q[1] >> 6 == 2 ? *(DWORD *)(q + 2) - 8 : 0;
        }
        if (n < 2 || to[0] < 0x100 || to[0] > 0x400 || to[1] != to[0] + 8 || (size_at[0] && size_at[0] != to[0])) return;
        size_at[0] = to[0];
        size_at[1] = to[1];
    }
    if (size_at[0]) measure = (void *)at;
}

/* دالة التجهيز ببصمتها (تنسخ +0x1c إلى +0x38 أول ما تبدأ)، والرسم هو الدالة الوحيدة التي تناديها.
   أي اختلاف = محرك لا نعرفه = لا نلمس شيئاً */
int engine_find(void) {
    static const short sig[] = {0x55, 0x8b, 0xec, 0x83, 0xec, -1, 0x89, 0x4d, -1, 0x8b, 0x45, -1, 0x83, 0xc0, 0x1c, 0x50,
                                0x8b, 0x4d, -1, 0x83, 0xc1, 0x38, 0xe8};
    BYTE *b = (BYTE *)GetModuleHandleW(0), *p, *q, *t, *end;
    IMAGE_NT_HEADERS *nt = (void *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    IMAGE_SECTION_HEADER *s = IMAGE_FIRST_SECTION(nt);
    int i, n = 0;
    t = b + s->VirtualAddress;
    if (s->Misc.VirtualSize < 1024) return 0;
    end = t + s->Misc.VirtualSize - 64;
    for (p = t; p < end; p++) {
        for (i = 0; i < 23 && (sig[i] < 0 || p[i] == sig[i]); i++) ;
        if (i == 23 && p[11] == p[8] && p[18] == p[8]) { at_prepare = (DWORD)p; n++; }
    }
    if (n != 1) return 0;
    at_copy = at_prepare + 27 + *(int *)(at_prepare + 23);
    for (n = 0, p = t; p < end; p++) {
        if (*p != 0xe8 || (DWORD)p + 5 + *(int *)(p + 1) != at_prepare) continue;
        n++;
        for (q = p; q > t && q > p - 0x400 && memcmp(q, "\x55\x8b\xec\x6a\xff\x68", 6); q--) ;
        if (memcmp(q, "\x55\x8b\xec\x6a\xff\x68", 6)) return 0;
        at_draw = (DWORD)q;
    }
    if (n != 1) return 0;
    for (p = (BYTE *)at_draw; p < end; p++) if (!memcmp(p, "\x8b\xe5\x5d", 3) && (p[3] == 0xc2 || p[3] == 0xc3)) {
        draw_args = p[3] == 0xc2 ? *(WORD *)(p + 4) : 0;
        break;
    }
    if (draw_args != 0x1c && draw_args != 0x14) return 0;
    find_measure(t, end);
    return 1;
}

int engine_start(void) {
    logf_("prepare %lx draw %lx args %x size %lx", at_prepare, at_draw, draw_args, measure ? size_at[0] : 0);
    copy_str = (void *)at_copy;
    if (!(real_prepare = hook_code(at_prepare, my_prepare, 6))) return 0;
    if (draw_args == 0x1c) return (real_draw = hook_code(at_draw, my_draw, 5)) != 0;
    return (real_draw_220 = hook_code(at_draw, my_draw_220, 5)) != 0;
}
