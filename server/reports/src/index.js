// وسيط تقارير «معرّب الألعاب»: يستقبل التقارير، يفحصها ويحدّها، يجمع المتشابه، ويحذفها بعد مدتها أو بطلب صاحبها.
// ما يصل من الناس بيانات لا يُوثق بها: يُحفظ نصاً، ولا يُنفَّذ منه شيء، ولا يُعرض صفحةً.
//
//   POST   /v1/report             تقرير جديد (JSON بـ gzip)  X-Device-Key
//   PUT    /v1/report/:id/log     السجل الأطول (JSON بـ gzip) X-Device-Key
//   PUT    /v1/report/:id/img1-4  صورة PNG أو JPEG           X-Device-Key
//   DELETE /v1/reports            كل ما أرسله هذا الجهاز     X-Device-Key
//   GET    /v1/problems, /v1/problems/:id, /v1/reports/:id[/:part]   Authorization: Bearer READ_KEY

// الضغط على جهاز اللاعب لا هنا: ضغط سجل كامل يستهلك نحو 8 من 10 ميلي ثانية تسمح بها الخطة المجانية، وفكّه أقل من واحدة.

export const LIMITS = {
  digest: 64_000, log: 300_000, image: 1_500_000, note: 1000,
  autoPerDay: 10, userPerDay: 3, ipPerHour: 60, // لكل جهاز، ثم لكل عنوان إنترنت
  bytesPerDay: 25_000_000, // للجميع، بعد الضغط. ما زاد يُعدّ ولا يُحفظ
  dbAuto: 400_000_000, dbUser: 460_000_000, // القاعدة المجانية 500 ميغابايت: التلقائي يقف أولاً ويبقى مكان لمن كتب بنفسه
  autoDays: 30, userDays: 90, samples: 3,
};
const DAY = 86_400, HEX = /^[0-9a-f]{16}$/, KEY = /^[0-9a-f]{32,64}$/;
const DIGEST_KEYS = new Set(["v", "app", "made", "kind", "system", "game", "detect", "launch", "settings", "files", "logs", "error"]);
const TOP_KEYS = new Set(["v", "level", "sig", "kind", "title", "os", "game", "engine", "app", "digest", "note"]);
const now = () => Math.floor(Date.now() / 1000);

class Reject extends Error {
  constructor(status, why) { super(why); this.status = status; }
}
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: {
  "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff" } });

async function hash(s, n = 32) {
  const d = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));
  return [...d].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, n);
}

/** جسم الطلب، ويتوقف عند الحد مهما قال content-length. */
async function body(req, max) {
  if (Number(req.headers.get("content-length") || 0) > max) throw new Reject(413, "too large");
  const parts = []; let n = 0;
  if (req.body) for await (const c of req.body) {
    n += c.byteLength;
    if (n > max) throw new Reject(413, "too large");
    parts.push(c);
  }
  const out = new Uint8Array(n); let at = 0;
  for (const p of parts) { out.set(p, at); at += p.byteLength; }
  return out;
}
const plain = (o) => o !== null && typeof o === "object" && !Array.isArray(o);

/** جسم مضغوط بـ gzip: يفكّه ويتوقف عند الحد (ملف صغير قد ينتفخ إلى غيغابايتات)، ويعيد الكائن والبايتات كما وصلت. */
async function packed(req, max) {
  const data = await body(req, max), dec = new TextDecoder("utf-8", { fatal: true });
  let text = "", n = 0;
  try {
    for await (const c of new Blob([data]).stream().pipeThrough(new DecompressionStream("gzip"))) {
      n += c.byteLength;
      if (n > max) throw new Reject(413, "too large");
      text += dec.decode(c, { stream: true });
    }
    const o = JSON.parse(text + dec.decode());
    if (plain(o)) return { o, data };
  } catch (e) {
    if (e instanceof Reject) throw e;
  }
  throw new Reject(400, "not a packed json object");
}

/** حقل نصي قصير: أسطر التحكم تُزال حتى لا يزوّر نص اللاعب شكل ما يقرؤه المسار. */
function field(o, k, max, need = false) {
  const v = o[k] ?? "";
  if (typeof v !== "string" || (need && !v)) throw new Reject(400, "bad " + k);
  return v.replace(/[\u0000-\u001f\u007f\u2028\u2029]+/g, " ").slice(0, max);
}

/** يزيد عدّاداً ويعيد قيمته الجديدة. */
async function bump(db, k, until, by = 1) {
  const r = await db.prepare("INSERT INTO counters (k, until, n) VALUES (?1, ?2, ?3) ON CONFLICT (k) DO UPDATE SET n = n + ?3 RETURNING n")
    .bind(k, until, by).first();
  return r.n;
}
async function limitIp(req, env) {
  const t = now(), day = Math.floor(t / DAY), hour = Math.floor(t / 3600);
  const ip = await hash([env.SALT, day, req.headers.get("cf-connecting-ip") || ""].join("|"), 24);
  if (await bump(env.DB, `ip:${hour}:${ip}`, t + 7200) > LIMITS.ipPerHour) throw new Reject(429, "slow down");
}
async function device(req) {
  const k = req.headers.get("x-device-key") || "";
  if (!KEY.test(k)) throw new Reject(401, "bad device key");
  return hash("device|" + k);
}

/** هل يتسع المكان؟ الحد اليومي للجميع، ثم حجم القاعدة نفسها. */
async function room(env, size, level) {
  const t = now();
  const used = await bump(env.DB, `bytes:${Math.floor(t / DAY)}`, t + 2 * DAY, size);
  if (used > LIMITS.bytesPerDay) return false;
  const r = await env.DB.prepare("SELECT 1").run();
  return (r.meta.size_after || 0) < (level === "user" ? LIMITS.dbUser : LIMITS.dbAuto);
}

async function addReport(req, env) {
  const dev = await device(req);
  const { o, data } = await packed(req, LIMITS.digest);
  for (const k of Object.keys(o)) if (!TOP_KEYS.has(k)) throw new Reject(400, "unknown field");
  if (o.v !== 1 || !["auto", "user"].includes(o.level) || !HEX.test(o.sig || "") || !plain(o.digest)) throw new Reject(400, "not a report");
  for (const k of Object.keys(o.digest)) if (!DIGEST_KEYS.has(k)) throw new Reject(400, "unknown digest field");
  const user = o.level === "user";
  if (o.note !== undefined && (!user || typeof o.note !== "string" || o.note.length > LIMITS.note)) throw new Reject(400, "bad note");
  const f = { kind: field(o, "kind", 40, true), title: field(o, "title", 200, true), os: field(o, "os", 40, true),
              app: field(o, "app", 20, true), game: field(o, "game", 120), engine: field(o, "engine", 40) };

  const t = now(), day = Math.floor(t / DAY), db = env.DB;
  if (await bump(db, `dev:${day}:${o.level}:${dev}`, t + 2 * DAY) > (user ? LIMITS.userPerDay : LIMITS.autoPerDay)) throw new Reject(429, "daily limit");

  // العدّ دائماً، ثم هل نحتاج عينة؟ أول ثلاثة أجهزة، ثم كل نظام أو إصدار لم نره في هذه المشكلة
  const res = await db.batch([
    db.prepare("INSERT INTO problems (id, kind, title, first, last, count) VALUES (?1, ?2, ?3, ?4, ?4, 1) " +
               "ON CONFLICT (id) DO UPDATE SET last = ?4, count = count + 1").bind(o.sig, f.kind, f.title, t),
    db.prepare("INSERT INTO seen (problem, device, game, last) VALUES (?1, ?2, ?3, ?4) " +
               "ON CONFLICT (problem, device, game) DO UPDATE SET last = ?4").bind(o.sig, dev, f.game, t),
    db.prepare("SELECT COUNT(DISTINCT device) AS n, SUM(os = ?2 AND app = ?3) AS same, SUM(device = ?4 AND app = ?3) AS mine " +
               "FROM reports WHERE problem = ?1").bind(o.sig, f.os, f.app, dev),
  ]);
  const got = res[2].results[0];
  const first = got.n < LIMITS.samples && !got.mine;
  if (!user && !first && got.same) return json({ id: "", stored: false, want: "" });
  if (!(await room(env, data.byteLength, o.level))) return json({ id: "", stored: false, want: "" });
  const id = crypto.randomUUID().replaceAll("-", "").slice(0, 16);
  await db.batch([
    db.prepare("INSERT INTO reports (id, problem, device, at, expires, level, app, os, game, engine) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)")
      .bind(id, o.sig, dev, t, t + DAY * (user ? LIMITS.userDays : LIMITS.autoDays), o.level, f.app, f.os, f.game, f.engine),
    db.prepare("INSERT INTO bodies (report, part, type, data) VALUES (?, 'digest', 'application/json', ?)").bind(id, data),
  ]);
  return json({ id, stored: true, want: user || first ? "log" : "" }, 201);
}

/** جزء يُضاف إلى تقرير أرسله الجهاز نفسه في آخر ساعة، مرة واحدة لكل جزء. */
async function addPart(req, env, id, part) {
  const dev = await device(req);
  const r = await env.DB.prepare("SELECT level FROM reports WHERE id = ? AND device = ? AND at > ?").bind(id, dev, now() - 3600).first();
  if (!r) throw new Reject(404, "no such report");
  let data, type;
  if (part === "log") {
    const p = await packed(req, LIMITS.log);
    for (const v of Object.values(p.o)) if (typeof v !== "string") throw new Reject(400, "not a log");
    data = p.data; type = "application/json";
  } else {
    if (r.level !== "user") throw new Reject(403, "no images in automatic reports");
    const b = await body(req, LIMITS.image);
    const png = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a].every((x, i) => b[i] === x);
    if (!png && !(b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff)) throw new Reject(415, "not png or jpeg");
    data = b; type = png ? "image/png" : "image/jpeg";
  }
  if (!(await room(env, data.byteLength, r.level))) throw new Reject(507, "full");
  const ins = await env.DB.prepare("INSERT OR IGNORE INTO bodies (report, part, type, data) VALUES (?, ?, ?, ?)").bind(id, part, type, data).run();
  return json({ stored: ins.meta.changes > 0 });
}

/** مشاكل لم يبق لها تقرير ولا جهاز. */
const ORPHANS = "DELETE FROM problems WHERE id NOT IN (SELECT problem FROM reports) AND id NOT IN (SELECT problem FROM seen)";

async function forget(req, env) {
  const dev = await device(req), db = env.DB;
  const r = await db.batch([
    db.prepare("DELETE FROM bodies WHERE report IN (SELECT id FROM reports WHERE device = ?)").bind(dev),
    db.prepare("DELETE FROM reports WHERE device = ?").bind(dev),
    db.prepare("DELETE FROM seen WHERE device = ?").bind(dev),
    db.prepare("DELETE FROM counters WHERE k LIKE ?").bind("dev:%:" + dev),
    db.prepare(ORPHANS),
  ]);
  return json({ deleted: r[1].meta.changes });
}

async function clean(env) {
  const t = now(), db = env.DB;
  await db.batch([
    db.prepare("DELETE FROM bodies WHERE report IN (SELECT id FROM reports WHERE expires < ?)").bind(t),
    db.prepare("DELETE FROM reports WHERE expires < ?").bind(t),
    db.prepare("DELETE FROM seen WHERE last < ?").bind(t - LIMITS.userDays * DAY),
    db.prepare("DELETE FROM counters WHERE until < ?").bind(t),
    db.prepare(ORPHANS),
  ]);
}

// ---------- القراءة ----------
async function reader(req, env) {
  const k = (req.headers.get("authorization") || "").replace(/^Bearer /, "");
  if (!env.READ_KEY || env.READ_KEY.length < 32) throw new Reject(503, "no read key set");
  if (await hash("read|" + k, 64) !== await hash("read|" + env.READ_KEY, 64)) throw new Reject(401, "bad read key");
}
async function read(env, path, q) {
  const db = env.DB;
  if (path[0] === "problems" && !path[1]) {
    const since = Number(q.get("since")) || 0;
    const r = await db.prepare(
      "SELECT p.*, (SELECT COUNT(DISTINCT device) FROM seen WHERE problem = p.id) AS devices, " +
      "(SELECT COUNT(*) FROM reports WHERE problem = p.id) AS samples, " +
      "(SELECT COUNT(*) FROM reports WHERE problem = p.id AND level = 'user') AS user, " +
      "(SELECT group_concat(DISTINCT app) FROM reports WHERE problem = p.id) AS apps, " +
      "(SELECT group_concat(DISTINCT game) FROM seen WHERE problem = p.id AND game <> '') AS games " +
      "FROM problems p WHERE p.last >= ? ORDER BY devices DESC, p.last DESC LIMIT 200").bind(since).all();
    return json({ problems: r.results });
  }
  if (path[0] === "problems" && HEX.test(path[1])) {
    const [p, r] = await db.batch([
      db.prepare("SELECT * FROM problems WHERE id = ?").bind(path[1]),
      db.prepare("SELECT r.id, r.at, r.level, r.app, r.os, r.game, r.engine, group_concat(b.part) AS parts FROM reports r " +
                 "LEFT JOIN bodies b ON b.report = r.id WHERE r.problem = ? GROUP BY r.id ORDER BY r.at DESC LIMIT 100").bind(path[1])]);
    if (!p.results.length) throw new Reject(404, "not found");
    return json({ problem: p.results[0], reports: r.results });
  }
  if (path[0] === "reports" && HEX.test(path[1])) {
    const b = await db.prepare("SELECT type, data FROM bodies WHERE report = ? AND part = ?").bind(path[1], path[2] || "digest").first();
    if (!b) throw new Reject(404, "not found");
    const data = new Blob([new Uint8Array(b.data)]).stream();
    return new Response(b.type === "application/json" ? data.pipeThrough(new DecompressionStream("gzip")) : data, { headers: {
      "content-type": b.type, "cache-control": "no-store", "x-content-type-options": "nosniff",
      "content-disposition": "attachment", "content-security-policy": "default-src 'none'" } });
  }
  throw new Reject(404, "not found");
}

async function route(req, env) {
  const url = new URL(req.url), path = url.pathname.split("/").filter(Boolean), m = req.method;
  if (path[0] !== "v1") throw new Reject(404, "not found");
  if (!env.SALT) throw new Reject(503, "not set up");
  await limitIp(req, env);
  if (m === "POST" && path.length === 2 && path[1] === "report") return addReport(req, env);
  if (m === "PUT" && path.length === 4 && path[1] === "report" && HEX.test(path[2]) && /^(log|img[1-4])$/.test(path[3]))
    return addPart(req, env, path[2], path[3]);
  if (m === "DELETE" && path.length === 2 && path[1] === "reports") return forget(req, env);
  if (m === "GET") { await reader(req, env); return read(env, path.slice(1), url.searchParams); }
  throw new Reject(404, "not found");
}

export default {
  async fetch(req, env) {
    try {
      return await route(req, env);
    } catch (e) {
      if (e instanceof Reject) return json({ error: e.message }, e.status);
      return json({ error: "server" }, 500); // بلا تفاصيل: قد يكون في رسالة الخطأ شيء من الطلب
    }
  },
  async scheduled(_event, env) { await clean(env); },
};
