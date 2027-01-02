#include "plugin.h"
#include <string.h>

void *hook_code(DWORD at, void *to, int n) {
    BYTE *t = VirtualAlloc(0, 64, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    DWORD old;
    if (!t || !VirtualProtect((void *)at, n, PAGE_EXECUTE_READWRITE, &old)) return 0;
    memcpy(t, (void *)at, n);
    t[n] = 0xE9;
    *(int *)(t + n + 1) = (int)(at + n - (DWORD)(t + n + 5));
    memset((void *)at, 0x90, n);
    *(BYTE *)at = 0xE9;
    *(int *)(at + 1) = (int)((DWORD)to - at - 5);
    VirtualProtect((void *)at, n, old, &old);
    FlushInstructionCache(GetCurrentProcess(), (void *)at, n);
    return t;
}

void *hook_import(const char *dll, const char *fn, void *to) {
    BYTE *b = (BYTE *)GetModuleHandleW(0);
    IMAGE_NT_HEADERS *nt = (void *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    DWORD dir = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress;
    IMAGE_IMPORT_DESCRIPTOR *d = (void *)(b + dir);
    if (!dir) return 0;
    for (; d->Name; d++) {
        DWORD *name = (void *)(b + (d->OriginalFirstThunk ? d->OriginalFirstThunk : d->FirstThunk));
        DWORD *slot = (void *)(b + d->FirstThunk);
        if (lstrcmpiA((char *)b + d->Name, dll)) continue;
        for (; *name; name++, slot++) {
            DWORD old;
            void *was;
            if (*name >> 31 || strcmp((char *)b + *name + 2, fn)) continue;
            if (!VirtualProtect(slot, 4, PAGE_READWRITE, &old)) return 0;
            was = (void *)*slot;
            *slot = (DWORD)to;
            VirtualProtect(slot, 4, old, &old);
            return was;
        }
    }
    return 0;
}

int hook_data(void *was, void *to) {
    BYTE *b = (BYTE *)GetModuleHandleW(0);
    IMAGE_NT_HEADERS *nt = (void *)(b + ((IMAGE_DOS_HEADER *)b)->e_lfanew);
    IMAGE_SECTION_HEADER *s = IMAGE_FIRST_SECTION(nt);
    int i, n = 0;
    for (i = 0; i < nt->FileHeader.NumberOfSections; i++, s++) {
        void **p = (void **)(b + s->VirtualAddress), **end = p + s->Misc.VirtualSize / sizeof *p;
        if (!(s->Characteristics & IMAGE_SCN_MEM_WRITE) || s->Characteristics & IMAGE_SCN_MEM_EXECUTE) continue;
        for (; p < end; p++) if (*p == was) { *p = to; n++; }
    }
    return n;
}

/* دالة من Windows: مستوردة في محرك 2.20 إلى 2.24، ومنذ 2.255 يأخذ المحرك عنوانها وقت التشغيل ويحفظه في بياناته */
void *hook_api(const char *dll, const char *fn, void *to) {
    void *was = hook_import(dll, fn, to);
    HMODULE h = GetModuleHandleA(dll);
    if (was || !h) return was;
    was = (void *)GetProcAddress(h, fn);
    return was && hook_data(was, to) ? was : 0;
}
