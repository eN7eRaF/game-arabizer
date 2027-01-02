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
#define WAIT(o) (*(int *)((o) + wait_at))
#define TYPED(o) (*(double *)((o) + typed_at))
#define THISCALL __attribute__((thiscall))

static void(THISCALL *real_prepare)(DWORD);
static int(THISCALL *real_draw)(DWORD, DWORD, double, double, double);
static int(THISCALL *real_draw_220)(DWORD, DWORD, double, double);
static void *(THISCALL *copy_str)(Str *, const Str *);
static void(THISCALL *measure)(DWORD, int *, int *);   /* قياس النص كما تقيسه اللعبة حين تضعه في صورة */
static DWORD at_prepare, at_draw, at_copy;
static DWORD wide_at, high_at;               /* عروض الأسطر وارتفاعاتها (vector<int>). 0: لم يُعرف */
static DWORD wait_at, typed_at;              /* انتظار ‎\.‎ وسط الجملة (int)، وكم حرفاً كشفت اللعبة منها (double). 0: لم يُعرف */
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

/* اللعبة تحسب مكان الصورة من مقاس نصها المحفوظ (بداية الحركة ونهايتها)، وتعيد وضعها كل إطار أحياناً فتكتب النهاية وحدها:
   لو بقي مقاس الأصل w×h في أي منهما تحت العربي لانزلقت الصورة بين مكانين بلا توقف. النص خارج الصور لا مقاس له هنا، فلا يُلمس */
static void new_size(DWORD o, int w, int h) {
    int k, is_w, is_h, *at_w = (int *)(o + size_at[0]), *at_h = (int *)(o + size_at[1]);
    if (w <= 0 || (at_w[0] != w && at_w[1] != w)) return;
    measure(o, &is_w, &is_h);
    for (k = 0; k < 2; k++) if (at_w[k] == w) { at_w[k] = is_w; if (at_h[k] == h) at_h[k] = is_h; }
}

typedef struct { DWORD proxy; int *at, *end, *cap; } Ints;      /* std::vector<int> في المحرك */

/* كيف رُسم الأصل الآن: يُرسل مع الطلب ليعرف البرنامج ما يسع العربي */
static void how_drawn(DWORD o, int lead_n, Box *b) {
    const char *t = CHARS(SOURCE(o));
    int i;
    memset(b, 0, sizeof *b);
    b->width = WIDTH(o);
    if (measure && *(int *)(o + size_at[0]) == b->width) { b->pic_w = b->width; b->pic_h = *(int *)(o + size_at[1]); }
    for (i = 0; i + 2 < lead_n; i++) if (t[i] == 1) {           /* ‎<L>‎ و<C> و<R> */
        if (t[i + 1] == 2 && t[i + 2] >= 0x13 && t[i + 2] <= 0x15) b->align = t[i + 2] - 0x13;
        i += (BYTE)t[i + 1];
    }
    for (i = 0; i < lead_n && i < 64; i++) wsprintfA(b->lead + 2 * i, "%02x", (BYTE)t[i]);
    if (draw_args == 0x1c) { b->x = (int)*(float *)(o + 0x54); b->y = (int)*(float *)(o + 0x58); }
    else { b->x = *(int *)(o + 0x54); b->y = *(int *)(o + 0x58); }
    if (wide_at) {
        Ints *w = (Ints *)(o + wide_at), *h = (Ints *)(o + high_at);
        int n = (int)(w->end - w->at);
        if (w->at && h->at && n > 0 && n < 100 && h->end - h->at >= n) {
            for (b->width = i = 0; i < n; i++) {
                if (w->at[i] > b->width) b->width = w->at[i];
                if (h->at[i] > b->size) b->size = h->at[i];
            }
            for (b->lines = n, i = 0; i < lead_n; i++) if (t[i] == 1) i += (BYTE)t[i + 1]; else if (t[i] == '\n') b->lines--;
        }
    }
    b->cell = font_cell(b->size);
}

/* المحرك ينقل كائن النص في الذاكرة بين تجهيزه ورسمه (2.20)، فلا يُحفظ عنوانه: يُعرف من محتواه هل تأخرت ترجمته */
static int draw(DWORD o, DWORD paint, double x, double y, double z) {
    int n = 0, width, wide = 0, state = ASKED, r, wait = 0, whole;
    double typed = 0;
    Box was = {0};
    const char *t = key(o, &n);
    if (t) state = store_state(t, n, &wide, &was);
    if (state == READY_NOW && !arabic_shown(o)) {
        width = WIDTH(o);
        DRAWN(o)->n = 0;                    /* يُجهَّز من جديد في هذا الإطار نفسه */
        CHARS(DRAWN(o))[0] = 0;
        if (paint & 255) {                  /* يُقاس العربي قبل رسمه */
            int h = measure ? *(int *)(o + size_at[1]) : 0;
            pass(o, 0, 1.0, 1.0, z);
            if (measure) new_size(o, width, h);
        }
    }
    if (state == READY_NOW && measure && (paint & 255) && was.pic_w != WIDTH(o)) new_size(o, was.pic_w, was.pic_h);
    if (state == READY_NOW && wide > WIDTH(o)) WIDTH(o) = wide;
    /* العربي مكتوب بترتيب العرض، فالكشف حرفاً حرفاً يبدأ من آخر الجملة: يظهر كاملاً */
    whole = typed_at && (paint & 255) && (state == READY_NOW || arabic_shown(o));
    if (whole) { wait = WAIT(o); WAIT(o) = 0; typed = TYPED(o); TYPED(o) = 1e6; }
    r = pass(o, paint, x, y, z);
    if (whole) { if (!WAIT(o)) WAIT(o) = wait; if (TYPED(o) >= 1e5) TYPED(o) = typed; }
    if (state == READY_NOW && wide > WIDTH(o)) WIDTH(o) = wide;
    if (state == NEW && (paint & 255) && !arabic_shown(o)) {
        Box b;
        how_drawn(o, SOURCE(o)->n - n, &b);
        store_ask(t, n, &b);
    }
    return r;
}
static int THISCALL my_draw(DWORD o, DWORD paint, double x, double y, double z) { return draw(o, paint, x, y, z); }
static int THISCALL my_draw_220(DWORD o, DWORD paint, double x, double y) { return draw(o, paint, x, y, 1.0); }

/* دالة القياس تنادي الرسم بلا رسم ثم تصفّر الناتجين، ومن يناديها يحفظ العرض ثم الارتفاع في الصورة (النص بعد 8 بايت
   من بدايتها). مكانهما يختلف بين الإصدارات فيُقرأ من الكود، ولا يُعتمد إلا إن اتفق عليه كل من يناديها */
static void find_measure(BYTE *t, BYTE *end) {
    BYTE *p, *q;
    DWORD at = 0, to[2], n;
    for (p = t + 128; p < end; p++) {
        if (*p != 0xe8 || (DWORD)p + 5 + *(int *)(p + 1) != at_draw || memcmp(p - 5, "\x6a\x00\x8b\x4d", 4)
            || memcmp(p + 5, "\x8b\x45\x0c\xc7\x00\0\0\0\0\x8b\x4d\x08\xc7\x01\0\0\0\0", 18)) continue;
        for (q = p; q > p - 128 && memcmp(q, "\x55\x8b\xec", 3); q--) ;
        if (at || memcmp(q, "\x55\x8b\xec", 3)) return;
        at = (DWORD)q;
    }
    if (!at) return;
    for (p = (BYTE *)at, n = 0; p < (BYTE *)at + 0x140; p++) if (p[0] == 0x81 && p[1] == 0xc1 && *(DWORD *)(p + 2) < 0x200) {
        if (!n++) wide_at = *(DWORD *)(p + 2);              /* أول قائمة فيها عروض الأسطر، وآخرها ارتفاعاتها */
        high_at = *(DWORD *)(p + 2);
    }
    if (high_at != wide_at + 0x20) wide_at = high_at = 0;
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

static int same(const BYTE *p, const short *sig, int n) {
    int i;
    for (i = 0; i < n && (sig[i] < 0 || p[i] == sig[i]); i++) ;
    return i == n;
}

/* دالة التجهيز ببصمتها (تنسخ +0x1c إلى +0x38 أول ما تبدأ)، والرسم هو الدالة الوحيدة التي تناديها. منذ 2.255 بُني المحرك
   بفحوص المترجم (/RTC): الكائن نفسه، وبداية الدوال أطول. أي اختلاف آخر = محرك لا نعرفه = لا نلمس شيئاً */
int engine_find(void) {
    static const short sig[] = {0x8b, 0x45, -1, 0x83, 0xc0, 0x1c, 0x50, 0x8b, 0x4d, -1, 0x83, 0xc1, 0x38, 0xe8};
    static const short head[] = {0x55, 0x8b, 0xec, 0x83, 0xec, -1, 0x89, 0x4d, -1};
    static const short checked[] = {0x55, 0x8b, 0xec, 0x83, 0xec, -1, 0x57, 0x51, 0x8d, 0x7d, -1, 0xb9, -1, 0, 0, 0,
                                    0xb8, 0xcc, 0xcc, 0xcc, 0xcc, 0xf3, 0xab, 0x59, 0x89, 0x4d, -1};
    BYTE *b = (BYTE *)GetModuleHandleW(0), *p, *q, *t, *end;
    IMAGE_NT_HEADERS *nt = (void *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    IMAGE_SECTION_HEADER *s = IMAGE_FIRST_SECTION(nt);
    int n = 0;
    t = b + s->VirtualAddress;
    if (s->Misc.VirtualSize < 1024) return 0;
    end = t + s->Misc.VirtualSize - 64;
    for (p = t + 32; p < end; p++) {
        if (!same(p, sig, 14) || p[2] != p[9] || p[-1] != p[2]) continue;
        if (same(p - 9, head, 9)) q = p - 9;
        else if (same(p - 27, checked, 27)) q = p - 27;
        else continue;
        at_prepare = (DWORD)q;
        at_copy = (DWORD)p + 18 + *(int *)(p + 14);
        n++;
    }
    if (n != 1) return 0;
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
    /* الرسم يتوقف عند موضعين: انتظار يعمل (wait > 0)، وموضع حرف زاد على (int)typed + بدايته */
    for (p = (BYTE *)at_draw; p < (BYTE *)at_draw + 0x1800 && p < end; p++) {
        if (p[0] == 0x83 && p[1] >= 0xb8 && p[1] <= 0xbb && !p[6] && p[7] == 0x7e)
            for (q = p + 12; q <= p + 15; q += 3) if (*q == 0x8b && *(DWORD *)(q + 2) == *(DWORD *)(p + 2) - 4) wait_at = *(DWORD *)(p + 2);
        if (wait_at && p[0] == 0xdd && p[1] >> 3 == 0x10 && p[6] == 0xe8 && *(DWORD *)(p + 2) < wait_at)
            for (q = p + 11; q < p + 24; q++) if (q[0] == 3 && q[1] >> 6 == 2 && *(DWORD *)(q + 2) == wait_at + 0x10) typed_at = *(DWORD *)(p + 2);
    }
    return 1;
}

int engine_start(void) {
    logf_("prepare %lx draw %lx args %x size %lx lines %lx typed %lx", at_prepare, at_draw, draw_args,
          measure ? size_at[0] : 0, wide_at, typed_at);
    copy_str = (void *)at_copy;
    if (!(real_prepare = hook_code(at_prepare, my_prepare, 6))) return 0;
    if (draw_args == 0x1c) return (real_draw = hook_code(at_draw, my_draw, 5)) != 0;
    return (real_draw_220 = hook_code(at_draw, my_draw_220, 5)) != 0;
}
