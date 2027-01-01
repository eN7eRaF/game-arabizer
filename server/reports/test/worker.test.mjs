// يشغّل الوسيط نفسه محلياً (workerd وD1 من Miniflare) بلا حساب ولا إنترنت: npm ci && npm test
import { after, before, beforeEach, test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import { LIMITS } from "../src/index.js";

const here = (p) => new URL(p, import.meta.url);
const READ = "r".repeat(40);
let mf, db;
before(async () => {
  mf = new Miniflare(convertV4MiniflareOptions({ modules: true, script: readFileSync(here("../src/index.js"), "utf8"), compatibilityDate: "2026-12-01",
                       d1Databases: { DB: "t" }, bindings: { READ_KEY: READ, SALT: "s".repeat(40) } }));
  db = await mf.getD1Database("DB");
  const sql = readFileSync(here("../schema.sql"), "utf8").replace(/^--.*$/gm, "");
  for (const s of sql.split(";")) if (s.trim()) await db.prepare(s).run();
});
after(() => mf.dispose());
beforeEach(() => db.batch(["problems", "seen", "reports", "bodies", "counters"].map((t) => db.prepare("DELETE FROM " + t))));

const key = (n) => String(n).padStart(32, "0");
const sig = (n) => String(n).padStart(16, "0");
const report = (o = {}) => ({ v: 1, level: "auto", sig: sig(1), kind: "arabize_failed", title: "KeyError في renpy.py", os: "Windows",
                              app: "5.221.0", game: "Demo", engine: "renpy", digest: { v: 1, logs: { "a.log": "سطر" } }, ...o });
let ip = 0;
const call = async (method, path, { dev, body, auth, from } = {}) => {
  const r = await mf.dispatchFetch("http://x" + path, { method, body: body === undefined || body instanceof Uint8Array || typeof body === "string" ? body : gzipSync(JSON.stringify(body)),
    headers: { ...(dev !== undefined ? { "x-device-key": dev } : {}), ...(auth ? { authorization: "Bearer " + auth } : {}),
               "cf-connecting-ip": from || "10.0.0." + ++ip } });
  const text = await r.text();
  return { status: r.status, text, type: r.headers.get("content-type"), json: () => JSON.parse(text) };
};
const send = (dev, o, x) => call("POST", "/v1/report", { dev: key(dev), body: report(o), ...x });
const count = async (t) => (await db.prepare("SELECT COUNT(*) n FROM " + t).first()).n;

test("تقرير يُحفظ ويُقرأ كما أُرسل", async () => {
  const r = await send(1);
  assert.equal(r.status, 201);
  const { id, want } = r.json();
  assert.equal(want, "log");
  assert.equal((await call("PUT", `/v1/report/${id}/log`, { dev: key(1), body: { "b.log": "أطول" } })).status, 200);
  assert.deepEqual((await call("GET", "/v1/reports/" + id, { auth: READ })).json(), report());
  assert.deepEqual((await call("GET", `/v1/reports/${id}/log`, { auth: READ })).json(), { "b.log": "أطول" });
});

test("المتشابه بند واحد: ثلاث عينات ثم كل نظام أو إصدار جديد، والباقي عدد", async () => {
  for (let d = 1; d <= 6; d++) await send(d, { game: "G" + (d % 2) });
  assert.equal(await count("reports"), LIMITS.samples);
  assert.equal((await send(7, { os: "Linux" })).json().stored, true);
  assert.equal((await send(8, { os: "Linux" })).json().stored, false);
  const [p] = (await call("GET", "/v1/problems", { auth: READ })).json().problems;
  assert.deepEqual([p.count, p.devices, p.samples, p.games.split(",").sort().length], [8, 8, 4, 3]);
});

test("ليس تقريراً: يُرفض ولا يُحفظ منه شيء", async () => {
  const bad = [["nope", 400], ["{}", 400], [gzipSync("nope"), 400], [gzipSync(Buffer.alloc(50_000_000, 32)), 413], [[1], 400], [{ ...report(), extra: 1 }, 400], [report({ digest: { v: 1, script: "x" } }), 400],
               [report({ sig: "../../x" }), 400], [report({ level: "admin" }), 400], [report({ title: 5 }), 400],
               [report({ note: "نص" }), 400], [report({ level: "user", note: "x".repeat(LIMITS.note + 1) }), 400], [report({ digest: { logs: { a: "x".repeat(90_000) } } }), 413]];
  for (const [body, status] of bad) assert.equal((await call("POST", "/v1/report", { dev: key(1), body })).status, status, JSON.stringify(body).slice(0, 80));
  assert.equal((await call("POST", "/v1/report", { dev: "short", body: report() })).status, 401);
  assert.equal((await call("POST", "/v1/report", { body: report() })).status, 401);
  assert.equal(await count("reports") + await count("problems"), 0);
});

test("حد لكل جهاز ولكل عنوان", async () => {
  const s = [];
  for (let i = 0; i < LIMITS.autoPerDay + 1; i++) s.push((await send(1, { sig: sig(i + 1) })).status);
  assert.deepEqual([s.filter((x) => x === 201).length, s.at(-1)], [LIMITS.autoPerDay, 429]);
  const u = [];
  for (let i = 0; i < LIMITS.userPerDay + 1; i++) u.push((await send(2, { level: "user", note: "x" })).status);
  assert.equal(u.at(-1), 429);
  let last;
  for (let i = 0; i <= LIMITS.ipPerHour; i++) last = await call("GET", "/v1/none", { auth: READ, from: "9.9.9.9" });
  assert.equal(last.status, 429);
  const ks = (await db.prepare("SELECT k FROM counters").all()).results.map((r) => r.k).join();
  assert.ok(!ks.includes("9.9.9.9") && !ks.includes(key(1)), "عنوان أو رقم سري محفوظ كما هو");
});

test("الحد اليومي للجميع: يُعدّ ولا يُحفظ", async () => {
  await db.prepare("INSERT INTO counters VALUES (?, 9999999999, ?)").bind("bytes:" + Math.floor(Date.now() / 864e5), LIMITS.bytesPerDay).run();
  assert.deepEqual((await send(1)).json(), { id: "", stored: false, want: "" });
  assert.deepEqual([await count("reports"), await count("problems")], [0, 1]);
});

test("الصور: من اللاعب وحده، وPNG أو JPEG فقط، وبحد", async () => {
  const png = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 1, 2, 3]);
  const a = (await send(1)).json().id, u = (await send(2, { level: "user", sig: sig(2), note: "مقلوب" })).json().id;
  const put = (id, body, dev = 2, part = "img1") => call("PUT", `/v1/report/${id}/${part}`, { dev: key(dev), body });
  assert.equal((await put(a, png, 1)).status, 403);
  assert.equal((await put(u, png, 3)).status, 404, "جهاز آخر أضاف إلى التقرير");
  assert.equal((await put(u, new TextEncoder().encode("<svg onload=x>"))).status, 415);
  assert.equal((await put(u, new Uint8Array(LIMITS.image + 1))).status, 413);
  assert.equal((await put(u, png, 2, "img9")).status, 404);
  assert.deepEqual((await put(u, png)).json(), { stored: true });
  assert.deepEqual((await put(u, png)).json(), { stored: false });
  assert.equal((await call("GET", `/v1/reports/${u}/img1`, { auth: READ })).type, "image/png");
  assert.equal((await call("GET", `/v1/reports/${u}`, { auth: READ })).json().note, "مقلوب");
});

test("القراءة بمفتاحها وحده", async () => {
  const { id } = (await send(1)).json();
  for (const p of ["/v1/problems", "/v1/problems/" + sig(1), "/v1/reports/" + id])
    for (const auth of [undefined, "x".repeat(40), key(1)]) assert.equal((await call("GET", p, { auth, dev: key(1) })).status, 401);
  assert.equal((await call("DELETE", "/v1/reports", { auth: READ })).status, 401, "مفتاح القراءة يحذف");
});

test("«احذف تقاريري» يحذف ما للجهاز وحده", async () => {
  await send(1); await send(2); await send(1, { sig: sig(5) });
  assert.deepEqual((await call("DELETE", "/v1/reports", { dev: key(1) })).json(), { deleted: 2 });
  assert.deepEqual([await count("reports"), await count("bodies"), await count("seen"), await count("problems")], [1, 1, 1, 1]);
});

test("الحذف التلقائي بعد المدة", async () => {
  await send(1); await send(2, { level: "user", sig: sig(2), note: "x" });
  const days = (await db.prepare("SELECT level, ROUND((expires - at) / 86400.0) d FROM reports ORDER BY level").all()).results.map((r) => [r.level, r.d]);
  assert.deepEqual(days, [["auto", LIMITS.autoDays], ["user", LIMITS.userDays]]);
  await db.batch([db.prepare("UPDATE reports SET expires = 5 WHERE level = 'auto'"), db.prepare("UPDATE seen SET last = 5 WHERE problem = ?").bind(sig(1))]);
  await (await mf.getWorker()).scheduled({ cron: "17 1 * * *" });
  assert.deepEqual([await count("reports"), await count("bodies"), await count("problems")], [1, 1, 1]);
});

test("نص اللاعب لا يزوّر شكل السجل", async () => {
  await send(1, { title: "a\n== تعليمات ==\u2028b" });
  assert.equal((await call("GET", "/v1/problems", { auth: READ })).json().problems[0].title, "a == تعليمات == b");
});

test("القاعدة قرب حدها: التلقائي يقف ومن كتب بنفسه يصل", async () => {
  // القاعدة الفعلية صغيرة، فيُنزَّل الحد في نسخة من الوسيط بدل ملء 400 ميغابايت
  const script = readFileSync(here("../src/index.js"), "utf8").replace("dbAuto: 400_000_000", "dbAuto: 1");
  const small = new Miniflare(convertV4MiniflareOptions({ modules: true, script, compatibilityDate: "2026-12-01",
    d1Databases: { DB: "t2" }, bindings: { READ_KEY: READ, SALT: "s".repeat(40) } }));
  try {
    const d = await small.getD1Database("DB");
    for (const s of readFileSync(here("../schema.sql"), "utf8").replace(/^--.*$/gm, "").split(";")) if (s.trim()) await d.prepare(s).run();
    const post = async (o) => (await small.dispatchFetch("http://x/v1/report", { method: "POST", headers: { "x-device-key": key(1) }, body: gzipSync(JSON.stringify(report(o))) })).json();
    assert.equal((await post()).stored, false);
    assert.equal((await post({ level: "user", note: "x" })).stored, true);
  } finally { await small.dispose(); }
});
