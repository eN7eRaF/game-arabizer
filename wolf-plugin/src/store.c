/* الترجمات: من ملف يكتبه البرنامج قبل التشغيل، ثم ما يرد به خادم الترجمة أثناء اللعب.
   اللعبة لا تنتظر أبداً: الطلب في خيوط جانبية، والبرنامج المغلق يعني أن النص يبقى بأصله. */
#include "plugin.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define BUCKETS 4096
#define ENTRIES_MAX 20000       /* نص يتغير كل لحظة (عدّاد) لا يملأ الذاكرة */
#define WORKERS 4
#define TRIES 3
#define REPLY_MAX 60000
enum { WAITING, ASKING, DONE };
typedef struct Entry {
    struct Entry *next, *queue;
    char *text, *ar;
    int n, ar_n, state, tries, width;
    Box box;
    DWORD again;                /* لا يُطلب قبل هذا الوقت */
} Entry;

static Entry *table[BUCKETS], *first, *last;
static int count, port;
static CRITICAL_SECTION lock;
static HANDLE wake;
static DWORD started;
static char game_id[40];

static Entry *find(const char *s, int n, int make) {
    unsigned h = 5381;
    int i;
    Entry *e;
    for (i = 0; i < n; i++) h = h * 33 ^ (BYTE)s[i];
    h &= BUCKETS - 1;
    for (e = table[h]; e; e = e->next) if (e->n == n && !memcmp(e->text, s, n)) return e;
    if (!make || count >= ENTRIES_MAX || !(e = calloc(1, sizeof *e))) return 0;
    if (!(e->text = malloc(n + 1))) { free(e); return 0; }
    memcpy(e->text, s, n);
    e->text[n] = 0;
    e->n = n;
    e->next = table[h];
    table[h] = e;
    count++;
    return e;
}

char *store_get(const char *s, int n, int *out_n) {
    char *t = 0;
    Entry *e;
    EnterCriticalSection(&lock);
    e = find(s, n, 0);
    if (e && e->ar && (t = malloc(e->ar_n + 1))) {
        memcpy(t, e->ar, e->ar_n + 1);
        *out_n = e->ar_n;
    }
    LeaveCriticalSection(&lock);
    return t;
}

int store_state(const char *s, int n, int *width, Box *box) {
    int r;
    Entry *e;
    EnterCriticalSection(&lock);
    e = find(s, n, 0);
    r = !e ? NEW : e->ar ? READY_NOW : ASKED;
    *width = e ? e->width : 0;
    if (e) *box = e->box;
    LeaveCriticalSection(&lock);
    return r;
}

void store_ask(const char *s, int n, const Box *b) {
    Entry *e;
    EnterCriticalSection(&lock);
    if (!find(s, n, 0) && (e = find(s, n, 1))) {
        e->box = *b;
        if (last) last->queue = e; else first = e;
        last = e;
        ReleaseSemaphore(wake, 1, 0);
    }
    LeaveCriticalSection(&lock);
}

/* ترجمة بلا حرف عربي واحد ليست ترجمة (وبه يعرف المحرك أنها معروضة) */
static int arabic(const char *s, int n) {
    int i;
    for (i = 0; i + 1 < n; i++) if (font_is_ours((WORD)((BYTE)s[i] << 8 | (BYTE)s[i + 1]))) return 1;
    return 0;
}

/* ملف البرنامج: «ARWL2» ثم سجلات (طول الأصل، طول العربي، عرض المحاذاة، الأصل، العربي). ملف ناقص يُقرأ منه السليم */
static void load(void) {
    WCHAR p[MAX_PATH];
    FILE *f;
    char head[5];
    int size[3], got = 0;
    path_near_game(p, L"arabizer_live.dat");
    if (!(f = _wfopen(p, L"rb"))) return;
    if (fread(head, 1, 5, f) == 5 && !memcmp(head, "ARWL2", 5))
        while (fread(size, 4, 3, f) == 3 && size[0] > 0 && size[0] < TEXT_MAX && size[1] > 0 && size[1] < REPLY_MAX) {
            char *s = malloc(size[0]), *t = malloc(size[1] + 1);
            Entry *e = 0;
            if (s && t && fread(s, 1, size[0], f) == (size_t)size[0] && fread(t, 1, size[1], f) == (size_t)size[1]
                && arabic(t, size[1]))
                e = find(s, size[0], 1);
            free(s);
            if (!e || e->ar) { free(t); if (!e) break; continue; }
            t[size[1]] = 0;
            e->ar = t;
            e->ar_n = size[1];
            e->width = size[2];
            e->state = DONE;
            got++;
        }
    fclose(f);
    logf_("saved %d", got);
}

/* يعيد رمز الرد (200 وما شابه)، أو 0 إن كان البرنامج مغلقاً، أو -1 إن انقطع الاتصال. الجسم في *out */
static int ask(const Entry *e, char **out, int *out_n, int *width) {
    struct sockaddr_in a = {0};
    DWORD wait = 130000;
    char head[460], *b = 0;
    const Box *q = &e->box;
    int cap = 4096, n = 0, r, code = -1;
    SOCKET k = socket(AF_INET, SOCK_STREAM, 0);
    a.sin_family = AF_INET;
    a.sin_port = htons((u_short)port);
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (k == INVALID_SOCKET) return 0;
    if (connect(k, (struct sockaddr *)&a, sizeof a)) { closesocket(k); return 0; }
    setsockopt(k, SOL_SOCKET, SO_RCVTIMEO, (char *)&wait, sizeof wait);
    r = sprintf(head, "POST /wolf?g=%s HTTP/1.0\r\nHost: 127.0.0.1\r\nContent-Type: application/octet-stream\r\n"
                "X-Box: %d %d %d %d %d %d %d\r\nX-Lead: %s\r\nContent-Length: %d\r\n\r\n",
                game_id, q->width, q->size, q->x, q->y, q->lines, q->align, q->cell, q->lead, e->n);
    if (send(k, head, r, 0) == r && send(k, e->text, e->n, 0) == e->n && (b = malloc(cap + 1))) {
        while ((r = recv(k, b + n, cap - n, 0)) > 0) {
            n += r;
            if (n == cap) {
                char *m = cap < REPLY_MAX * 2 ? realloc(b, cap * 2 + 1) : 0;
                if (!m) { r = -1; break; }
                b = m;
                cap *= 2;
            }
        }
        b[n] = 0;
        if (!r && n > 12 && !memcmp(b, "HTTP/1.", 7)) {
            char *body = strstr(b, "\r\n\r\n"), *len = strstr(b, "Content-Length:"), *wide = strstr(b, "X-Width:");
            if (body) {
                body += 4;
                *out_n = n - (int)(body - b);
                /* رد مقطوع ليس ترجمة */
                if (len && len < body && atoi(len + 15) == *out_n && *out_n < REPLY_MAX) {
                    code = atoi(b + 9);
                    if (wide && wide < body) *width = atoi(wide + 8);
                    if (code == 200 && *out_n && (*out = malloc(*out_n + 1))) memcpy(*out, body, *out_n + 1);
                }
            }
        }
    }
    free(b);
    closesocket(k);
    return code;
}

static DWORD WINAPI __attribute__((noreturn)) worker(void *unused) {
    (void)unused;
    for (;;) {
        Entry *e, *prev = 0;
        char *t = 0;
        int n = 0, code, width = 0;
        WaitForSingleObject(wake, 500);
        if (GetTickCount() - started > 60000) healthy();
        EnterCriticalSection(&lock);
        for (e = first; e && (int)(GetTickCount() - e->again) < 0; prev = e, e = e->queue) ;
        if (e) {
            if (prev) prev->queue = e->queue; else first = e->queue;
            if (last == e) last = prev;
            e->queue = 0;
            e->state = ASKING;
        }
        LeaveCriticalSection(&lock);
        if (!e) continue;
        code = ask(e, &t, &n, &width);
        if (t && !arabic(t, n)) { free(t); t = 0; n = 0; }
        EnterCriticalSection(&lock);
        if (code) e->tries++;
        if (code == 200 || code == 204 || e->tries >= TRIES) {
            e->state = DONE;
            e->ar = t;
            e->ar_n = n;
            e->width = width;
        } else {                /* البرنامج مغلق أو تعثّر: يعود إلى آخر الصف */
            e->state = WAITING;
            e->again = GetTickCount() + 2000;
            if (last) last->queue = e; else first = e;
            last = e;
        }
        LeaveCriticalSection(&lock);
        logf_("reply %d: %d -> %d", code, e->n, n);
    }
}

void store_start(int p, const char *game) {
    WSADATA w;
    int i;
    port = p;
    started = GetTickCount();
    lstrcpynA(game_id, game, sizeof game_id);
    InitializeCriticalSection(&lock);
    wake = CreateSemaphoreW(0, 0, 0x7fffffff, 0);
    load();
    if (WSAStartup(0x202, &w)) { logf_("no network"); return; }
    for (i = 0; i < WORKERS; i++) CloseHandle(CreateThread(0, 0, worker, 0, 0, 0));
}
