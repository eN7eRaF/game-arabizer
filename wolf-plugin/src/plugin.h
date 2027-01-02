/* الترجمة المباشرة لألعاب WOLF RPG Editor 2.x: ما تشترك فيه ملفات الإضافة. الشرح في README.md. */
#ifndef ARABIZER_WOLF_PLUGIN_H
#define ARABIZER_WOLF_PLUGIN_H
#include <winsock2.h>
#include <windows.h>

#define TEXT_MAX 8000   /* أطول نص نلمسه: أطول منه ليس حواراً */

void logf_(const char *fmt, ...);
void path_near_game(WCHAR *out, const WCHAR *name);          /* بجانب Game.exe، وout بطول MAX_PATH */

/* hooks.c */
void *hook_code(DWORD at, void *to, int n);                  /* n بايت من تعليمات كاملة بلا عنوان نسبي */
void *hook_import(const char *dll, const char *fn, void *to);
int hook_data(void *was, void *to);                          /* عنوان دالة محفوظ في بيانات اللعبة؛ تعيد كم مكاناً بُدّل */

/* engine.c: مكان دوال النص في اللعبة */
int engine_find(void);
int engine_start(void);

/* store.c: الترجمات الجاهزة والطلب من البرنامج */
void store_start(int port);
/* ترجمة النص إن كانت جاهزة (تُحرَّر بـ free)، وإلا NULL ويُطلب في الخلفية. لا تنتظر أبداً. */
char *store_get(const char *s, int n, int *out_n);
int store_ready(const char *s, int n);
LONG store_version(void);                                    /* يزيد مع كل ترجمة تصل */

/* font.c: الحروف العربية من خطنا، وبقية الحروف من خط اللعبة */
int font_start(const WCHAR *file, const WCHAR *face);
int font_is_ours(WORD sjis);                                 /* رمز محجوز لحرف عربي؟ */
#endif
