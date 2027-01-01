/* winmm.dll مجاور للعبة: يمرّر كل الدوال إلى الأصلي، ويبدأ الترجمة عند أول نداء.
   أول نداء يأتي من اللعبة وهي تعمل، أي بعد أن يفك غلاف Steam كودها بنفسه. لا نفك حماية ولا نقرأ أرشيفاً. */
#include "plugin.h"
#include <stdarg.h>
#include <stdio.h>

extern FARPROC proxy_to[];
extern const char *proxy_names[];
static FILE *log_file;

void logf_(const char *fmt, ...) {
    va_list a;
    if (!log_file) return;
    va_start(a, fmt);
    vfprintf(log_file, fmt, a);
    va_end(a);
    fputc('\n', log_file);
    fflush(log_file);
}

void path_near_game(WCHAR *out, const WCHAR *name) {
    DWORD n = GetModuleFileNameW(0, out, MAX_PATH);
    if (n >= MAX_PATH) n = 0;
    while (n && out[n - 1] != L'\\') n--;
    if (n + lstrlenW(name) >= MAX_PATH) n = 0;
    lstrcpyW(out + n, name);
}

static void start(void) {
    WCHAR ini[MAX_PATH], log[MAX_PATH], font[MAX_PATH], face[LF_FACESIZE];
    path_near_game(ini, L"arabizer_live.ini");
    /* بلا ملف الإعداد أو on=0: تمرير فقط. هكذا يوقفها البرنامج وحارس الأعطال */
    if (!GetPrivateProfileIntW(L"live", L"on", 0, ini)) return;
    path_near_game(log, L"arabizer_live.log");
    log_file = _wfopen(log, L"w");
    GetPrivateProfileStringW(L"live", L"font", L"arabizer_live.ttf", font, MAX_PATH, ini);
    GetPrivateProfileStringW(L"live", L"face", L"", face, LF_FACESIZE, ini);
    if (!engine_find()) { logf_("off: unknown engine"); return; }
    if (!font_start(font, face)) { logf_("off: font"); return; }
    store_start(GetPrivateProfileIntW(L"live", L"port", 47811, ini));
    logf_(engine_start() ? "on" : "off: hook");
}

void plugin_init(void) {
    static volatile LONG state;   /* 0 لم تبدأ، 1 تبدأ الآن، 2 جاهزة */
    static DWORD owner;
    if (state == 2) return;
    if (InterlockedCompareExchange(&state, 1, 0) == 0) {
        WCHAR p[MAX_PATH];
        UINT n = GetSystemDirectoryW(p, MAX_PATH - 12);
        HMODULE h;
        int i;
        owner = GetCurrentThreadId();
        lstrcpyW(p + n, L"\\winmm.dll");
        h = LoadLibraryW(p);
        for (i = 0; proxy_names[i]; i++) proxy_to[i] = GetProcAddress(h, proxy_names[i]);
        start();
        state = 2;
    } else {
        while (state != 2 && owner != GetCurrentThreadId()) Sleep(1);
    }
}
