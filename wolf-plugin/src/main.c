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

/* حارس الأعطال: الملف يُكتب عند البدء ويُحذف حين تعمل اللعبة دقيقة أو تُغلق سليمة. توقفان متتاليان قبل ذلك: تبقى الإضافة ساكنة
   حتى يعيدها البرنامج. توقف واحد قد يكون من Wine نفسه */
static WCHAR run_file[MAX_PATH];
void healthy(void) {
    if (run_file[0]) { DeleteFileW(run_file); run_file[0] = 0; }
}

/* أغلق اللاعب النافذة. ليس عطلاً ولو علقت العملية بعدها فأُنهيت: يحدث في Wine على Mac */
static void(WINAPI *real_quit)(int);
static void WINAPI my_quit(int code) { healthy(); real_quit(code); }

static int crashed_before(void) {
    WCHAR p[MAX_PATH];
    FILE *f;
    int n;
    path_near_game(p, L"arabizer_live.run");
    n = (f = _wfopen(p, L"rb")) ? fgetc(f) - '0' : 0;
    if (f) fclose(f);
    if (n >= 2) return 1;
    if ((f = _wfopen(p, L"wb"))) { fputc('0' + (n < 0 ? 1 : n + 1), f); fclose(f); lstrcpyW(run_file, p); }
    return 0;
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD why, void *exiting) {
    (void)h; (void)exiting;
    if (why == DLL_PROCESS_DETACH) healthy();
    return TRUE;
}

static void start(void) {
    WCHAR ini[MAX_PATH], log[MAX_PATH], font[MAX_PATH], face[LF_FACESIZE], id[40];
    char game[40];
    int i;
    path_near_game(ini, L"arabizer_live.ini");
    /* بلا ملف الإعداد أو on=0: تمرير فقط. هكذا يوقفها البرنامج وحارس الأعطال */
    if (!GetPrivateProfileIntW(L"live", L"on", 0, ini)) return;
    path_near_game(log, L"arabizer_live.log");
    log_file = _wfopen(log, L"w");
    GetPrivateProfileStringW(L"live", L"font", L"arabizer_live.ttf", font, MAX_PATH, ini);
    GetPrivateProfileStringW(L"live", L"face", L"", face, LF_FACESIZE, ini);
    if (!engine_find()) { logf_("off: unknown engine"); return; }
    if (crashed_before()) { logf_("off: crashed"); return; }
    real_quit = hook_import("USER32.dll", "PostQuitMessage", my_quit);
    if (!font_start(font, face)) { logf_("off: font"); return; }
    GetPrivateProfileStringW(L"live", L"game", L"", id, 40, ini);
    for (i = 0; i < 39 && id[i]; i++) game[i] = (id[i] >= '0' && id[i] <= '9') || ((id[i] | 32) >= 'a' && (id[i] | 32) <= 'z') ? (char)id[i] : '_';
    game[i] = 0;
    store_start(GetPrivateProfileIntW(L"live", L"port", 47811, ini), game);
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
