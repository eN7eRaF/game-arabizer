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
void *hook_api(const char *dll, const char *fn, void *to);

/* engine.c: مكان دوال النص في اللعبة */
int engine_find(void);
int engine_start(void);

/* store.c: الترجمات الجاهزة والطلب من البرنامج */
typedef struct { int width, size, x, y, lines, align, cell, pic_w, pic_h; char lead[129]; } Box;  /* كيف رُسم الأصل: منه يعرف البرنامج ما يسع العربي. وpic: مقاس صورته، أو 0. وlead: أكواد بدايته بالست عشري */
enum { NEW = -1, ASKED, READY_NOW };
void store_start(int port, const char *game);
char *store_get(const char *s, int n, int *out_n);           /* ترجمة النص إن كانت جاهزة (تُحرَّر بـ free)، وإلا NULL */
/* NEW: لم يُطلب. وwidth: عرض ما يُحاذى العربي فيه، أو 0. وbox: كيف رُسم أصله حين طُلب (أصفار إن جاء من الملف) */
int store_state(const char *s, int n, int *width, Box *box);
void store_ask(const char *s, int n, const Box *b);          /* يُطلب في الخلفية. لا ينتظر أبداً */
void healthy(void);                                          /* main.c: عملت اللعبة مدة كافية أو أُغلقت سليمة */

/* font.c: الحروف العربية من خطنا، وبقية الحروف من خط اللعبة */
int font_start(const WCHAR *file, const WCHAR *face);
int font_is_ours(WORD sjis);                             /* رمز محجوز لحرف عربي؟ */
int font_cell(int size);                                 /* ارتفاع خطنا لهذا الحجم */
#endif
