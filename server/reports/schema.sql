-- وسيط التقارير: جداول D1. التطبيق: npx wrangler d1 execute arabizer-reports --remote --file schema.sql
CREATE TABLE IF NOT EXISTS problems (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, first INTEGER NOT NULL, last INTEGER NOT NULL, count INTEGER NOT NULL
);
-- جهاز أصابته المشكلة: لعدّ الأجهزة لا التقارير. device بصمة الرقم السري، لا الرقم
CREATE TABLE IF NOT EXISTS seen (
  problem TEXT NOT NULL, device TEXT NOT NULL, game TEXT NOT NULL, last INTEGER NOT NULL, PRIMARY KEY (problem, device, game)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS reports (
  id TEXT PRIMARY KEY, problem TEXT NOT NULL, device TEXT NOT NULL, at INTEGER NOT NULL, expires INTEGER NOT NULL,
  level TEXT NOT NULL, app TEXT NOT NULL, os TEXT NOT NULL, game TEXT NOT NULL, engine TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS reports_problem ON reports (problem, at);
CREATE INDEX IF NOT EXISTS reports_device ON reports (device);
CREATE INDEX IF NOT EXISTS reports_expires ON reports (expires);
-- أجزاء التقرير كما وصلت: digest (التقرير، gzip)، log (السجل الأطول، gzip)، img1 إلى img4
CREATE TABLE IF NOT EXISTS bodies (
  report TEXT NOT NULL, part TEXT NOT NULL, type TEXT NOT NULL, data BLOB NOT NULL, PRIMARY KEY (report, part)
);
-- عدادات الحدود، لليوم أو الساعة. عنوان الإنترنت يدخلها بصمةً بملح سري يتغير كل يوم
CREATE TABLE IF NOT EXISTS counters (k TEXT PRIMARY KEY, until INTEGER NOT NULL, n INTEGER NOT NULL) WITHOUT ROWID;
