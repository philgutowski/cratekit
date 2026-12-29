// Browser tests of the swipe app's phone screen (U995), run by hand with node.
//
// Drives src/cratekit/swipe/web/ in Chromium against a fake of the routes in its
// contract.json, answered by request interception: no server, no socket, no host.
// `node swipe_app.cjs <scenario>` runs one, `--all` every one, each in a fresh
// browser, and `--list` names them. Exit 0 is a pass; a failure prints why.

"use strict";

const fs = require("fs");
const path = require("path");
const assert = require("assert/strict");

const WEB = path.resolve(__dirname, "..", "..", "src", "cratekit", "swipe", "web");
const ORIGIN = "http://sift.test";
// A secure origin, where the service worker registers: still answered by the fake.
const SECURE = "https://sift.test";
const TOKEN = "token-good";
const PHONE = "phone-1";
const CODE = "K7Q2XM";
const SHOTS = process.env.SWIPE_SHOTS || "";
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".webmanifest": "application/manifest+json", ".png": "image/png" };

function silentWav(samples = 800) {
  const buffer = Buffer.alloc(44 + samples, 128);
  buffer.write("RIFF", 0); buffer.writeUInt32LE(36 + samples, 4); buffer.write("WAVE", 8);
  buffer.write("fmt ", 12); buffer.writeUInt32LE(16, 16); buffer.writeUInt16LE(1, 20);
  buffer.writeUInt16LE(1, 22); buffer.writeUInt32LE(8000, 24); buffer.writeUInt32LE(8000, 28);
  buffer.writeUInt16LE(1, 32); buffer.writeUInt16LE(8, 34); buffer.write("data", 36);
  buffer.writeUInt32LE(samples, 40);
  return buffer;
}

/** A tone that swells from near silence to full over its length (U1028), so its peaks rise. */
function toneWav(seconds = 12) {
  const rate = 8000;
  const samples = rate * seconds;
  const buffer = silentWav(samples);
  for (let i = 0; i < samples; i += 1) {
    const level = 0.04 + 0.96 * (i / samples);
    buffer[44 + i] = 128 + Math.round(127 * level * Math.sin((2 * Math.PI * 440 * i) / rate));
  }
  return buffer;
}

function cover(id) {
  const hue = (Number(id) * 47) % 360;
  return Buffer.from(
    `<svg xmlns="http://www.w3.org/2000/svg" width="300" height="300"><rect width="300" height="300" fill="hsl(${hue} 60% 45%)"/><circle cx="150" cy="150" r="90" fill="hsl(${(hue + 90) % 360} 70% 70%)"/></svg>`);
}

/**
 * The stylesheet as an iPhone's WebKit reads it, in the given display mode (U1020).
 * Chromium has no -webkit-touch-callout and does not emulate display-mode, so the
 * fake serves the two conditions already answered.
 */
function webkitCss(mode) {
  return (css) => {
    assert.ok(css.includes("@supports (-webkit-touch-callout: none)"), "the stylesheet gates on WebKit");
    assert.ok(css.includes("(display-mode: browser)"), "the stylesheet gates on the browser display mode");
    return css.replace("@supports (-webkit-touch-callout: none)", "@supports (display: block)")
      .replaceAll("(display-mode: browser)", mode === "browser" ? "all" : "not all");
  };
}

const GENRES = ["Deep House", "Techno", "Minimal", "Breaks", "Disco"];
/** Each playlist's members as the Mac's tree names them (U1045): Warm up the odd
 * tracks, Digging every third, Elsewhere one track no deal reaches early. */
const MEMBERS = {
  11: Array.from({ length: 24 }, (_, i) => String(2 * i + 1)),
  13: Array.from({ length: 80 }, (_, i) => String(3 * (i + 1))),
  14: ["999"],
};

/** The fake service: what contract.json promises, recorded so a test can read it. */
class Fake {
  constructor({ total = 40, delay = 0, address = null, refuse = "", clipFails = false, failAnswers = [],
    loseReplies = 0, clipBytes = 800, refuseDeal = "", css = null, tone = false, toneSeconds = null } = {}) {
    // Each track's clip length in seconds, for a deck of mixed lengths (U1049).
    this.toneSeconds = toneSeconds;
    this.css = css;
    this.tone = tone;
    this.total = total;
    this.refuseDeal = refuseDeal;
    this.clipBytes = clipBytes;
    this.loseReplies = loseReplies;
    this.offline = false;
    this.failAnswers = failAnswers;
    this.clipFails = clipFails;
    this.refuse = refuse;
    this.address = address;
    this.next = 1;
    this.dealt = [];
    this.delay = delay;
    this.log = [];
    this.batches = [];
    this.recorded = [];
    this.status = { reason: "none", last_apply: null, waiting: 0 };
    // U1010: what waits at the Mac's gate, and the replies its Approve gets, in turn.
    this.approval = { waiting: false, digest: null, counts: { remove: 0, favourite: 0, genres: 0, vocals: 0 } };
    this.approveReplies = [];
    this.approvals = [];
    // U1187: a landing's reply, none by default (an older Mac's 404), and each Approve landing.
    this.landingReply = null;
    this.landReplies = [];
    this.lands = [];
    // Each playlist's members as the tree names them, changed by a test as a person edits a playlist.
    this.members = { 11: [...MEMBERS[11]], 13: [...MEMBERS[13]], 14: [...MEMBERS[14]] };
  }

  track(n) {
    return {
      content_id: String(n), artist: `Artist ${n}`, title: `Track number ${n}`,
      genre: n % 2 ? "Deep House" : "Techno", location: `/fixture/${n}.mp3`,
      vocals: n % 3 === 0 ? "yes" : "no", hand_vocals: null, favorite: false,
      energy_band: ["low", "medium", "high"][n % 3], energy_split: true, hand_energy: null,
      // U1046: a day added out of dealing order, three rows sharing each day, and every seventh none.
      added: n % 7 === 0 ? null : `2026-${String(1 + ((n * 5) % 4)).padStart(2, "0")}-01`,
      clip: `/api/v1/clip/${n}`, cover: this.noCovers || n % 5 === 0 ? null : `/api/v1/cover/${n}`,
      ...(this.address ? this.address(n) : {}),
    };
  }

  async handle(route, phone = PHONE) {
    const request = route.request();
    const url = new URL(request.url());
    const at = Date.now();
    this.paths = (this.paths || []).concat(url.pathname);
    if (this.offline) return route.abort("internetdisconnected");
    // U1079: the Mac answering every route with a refusal, by its status.
    if (this.refuseAll && url.pathname.startsWith("/api/")) {
      return route.fulfill({ status: this.refuseAll, contentType: "application/json",
        body: JSON.stringify({ error: { code: "refused", message: `Refused for the test (${this.refuseAll}).` } }) });
    }
    if (!url.pathname.startsWith("/api/")) {
      const file = path.join(WEB, url.pathname === "/" ? "index.html" : url.pathname.slice(1));
      if (!file.startsWith(WEB) || !fs.existsSync(file)) return route.fulfill({ status: 404, body: "" });
      let body = fs.readFileSync(file);
      if (this.css && file.endsWith(".css")) body = this.css(body.toString("utf-8"));
      return route.fulfill({ status: 200, contentType: TYPES[path.extname(file)] || "application/octet-stream", body });
    }
    this.log.push({ at, method: request.method(), path: url.pathname, query: url.search });
    const json = (status, body) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
    const refuse = (status, code) => json(status, { version: 1, error: { code, message: code } });
    if (url.pathname === "/api/v1/pair") {
      const body = request.postDataJSON();
      if (body.code !== CODE) return refuse(403, "swipe-pair-refused");
      return json(200, { version: 1, token: TOKEN, phone: PHONE });
    }
    if (request.headers().authorization !== `Bearer ${TOKEN}`) return refuse(401, "swipe-unpaired");
    if (this.delay && /\/(deal|clip|cover)/.test(url.pathname)) {
      await new Promise((resolve) => setTimeout(resolve, this.delay));
    }
    if (url.pathname === "/api/v1/deal") {
      // U1228: a deal kept open until the scenario lets it land.
      if (this.dealHeld) await this.dealHeld;
      // As the service answers while rekordbox runs: 503 with its reason.
      if (this.refuseDeal) return json(503, { version: 1, error: { code: "swipe-rekordbox-running", message: this.refuseDeal } });
      const count = Number(url.searchParams.get("count"));
      const tracks = [];
      if (url.searchParams.get("source") === "new") {
        // U1068: New downloads, the tracks not yet dealt whose day is in the window.
        this.dealtNew = this.dealtNew || new Set();
        for (let n = 1; tracks.length < count && n <= this.total; n += 1) {
          const track = this.track(n);
          if (n >= this.next && !this.dealtNew.has(n) && track.added && track.added >= this.newWindow.since) {
            this.dealtNew.add(n);
            tracks.push(track);
          }
        }
        this.dealt.push({ query: url.search, ids: tracks.map((t) => String(t.content_id)) });
        return json(200, { version: 1, left: 0, tracks });
      }
      while (tracks.length < count && this.next <= this.total) tracks.push(this.track(this.next++));
      this.dealt.push({ query: url.search, ids: tracks.map((t) => String(t.content_id)) });
      return json(200, { version: 1, left: this.total - this.next + 1, tracks });
    }
    let match = url.pathname.match(/^\/api\/v1\/clip\/(\d+)$/);
    if (match && this.clipFails) return refuse(500, "clip-unreadable");
    if (match) return route.fulfill({ status: 200, contentType: "audio/wav", body: this.tone ? toneWav(this.toneSeconds ? this.toneSeconds(Number(match[1])) : 12) : silentWav(this.clipBytes) });
    match = url.pathname.match(/^\/api\/v1\/cover\/(\d+)$/);
    if (match) return route.fulfill({ status: 200, contentType: "image/svg+xml", body: cover(match[1]) });
    if (url.pathname === "/api/v1/genres") return json(200, this.genresReply || { version: 1, taxonomy: "house", genres: GENRES });
    if (url.pathname === "/api/v1/playlists") {
      if (this.treeDelay) await new Promise((resolve) => setTimeout(resolve, this.treeDelay));
      return json(200, { version: 1, items: [
        { id: "10", name: "Sets", kind: "folder", tracks: null, children: [
          { id: "11", name: "Warm up", kind: "playlist", tracks: 24, children: [], members: this.members["11"] },
          { id: "12", name: "Recent", kind: "smart", tracks: null, children: [] },
        ] },
        { id: "13", name: "Digging", kind: "playlist", tracks: 80, children: [], members: this.members["13"] },
        { id: "14", name: "Elsewhere", kind: "playlist", tracks: 1, children: [], members: this.members["14"] },
      ], ...(this.newWindow ? { new: this.newWindow } : {}) });
    }
    if (url.pathname === "/api/v1/answers") {
      const body = request.postDataJSON();
      this.batches.push(body);
      if (this.failAnswers.length) return refuse(this.failAnswers.shift(), "not-now");
      // As parse_batch does: one answer it cannot read refuses the whole batch.
      if (this.refuse && body.answers.some((a) => a.value === this.refuse)) {
        this.refusals = (this.refusals || 0) + 1;
        return json(400, { version: 1, error: { code: "swipe-batch-invalid", message: `the genre ${this.refuse} is not declared` } });
      }
      const results = body.answers.map((a) => {
        const again = this.recorded.some((r) => r.id === a.id);
        if (!again) this.recorded.unshift({ ...a, state: "waiting", reason: "" });
        return { phone: a.phone, id: a.id, outcome: again ? "already recorded" : "recorded", detail: "" };
      });
      // Recorded, but the reply never reaches the phone.
      if (this.loseReplies > 0) { this.loseReplies -= 1; return route.abort("connectionreset"); }
      return json(200, { version: 1, results });
    }
    if (url.pathname === "/api/v1/history") return json(200, { version: 1, answers: this.recorded });
    if (url.pathname === "/api/v1/status") return json(200, { version: 1, ...this.status });
    if (url.pathname === "/api/v1/approval") {
      // U1048: an approval read the Mac refuses, as with rekordbox open.
      if (this.approvalRefused) return json(this.approvalRefused, { version: 1, error: { code: "rekordbox-open", message: this.approvalMessage || "rekordbox is open on the Mac" } });
      // U1053: a phone that may remove unless a scenario says otherwise.
      return json(200, { version: 1, may_remove: true, ...this.approval });
    }
    // U1058: each phone's share and all phones', by the phone asking; a Mac without the route by default.
    if (url.pathname === "/api/v1/shares") {
      const found = this.shares && this.shares[phone];
      return found ? json(200, { version: 1, ...found }) : refuse(404, "not-found");
    }
    if (url.pathname === "/api/v1/landing") {
      return this.landingReply ? json(200, { version: 1, ...this.landingReply }) : refuse(404, "not-found");
    }
    if (url.pathname === "/api/v1/land") {
      this.lands.push(request.postDataJSON());
      const [code, error, reason, appliedBy] = this.landReplies.shift() || [200, null];
      if (error) {
        return json(code, { version: 1, error: { code: error, message: `refused: ${error}` },
          ...(reason ? { reason } : {}), ...(appliedBy ? { applied_by: appliedBy } : {}) });
      }
      return json(200, { version: 1, outcome: "applied", run_id: "land-run" });
    }
    if (url.pathname === "/api/v1/approve") {
      this.approvals.push({ ...request.postDataJSON(), ...(phone !== PHONE ? { phone } : {}) });
      const [code, error, reason, appliedBy] = this.approveReplies.shift() || [200, null];
      if (error) {
        return json(code, { version: 1, error: { code: error, message: `refused: ${error}` },
          ...(reason ? { reason } : {}), ...(appliedBy ? { applied_by: appliedBy } : {}) });
      }
      return json(200, { version: 1, outcome: code === 204 ? "nothing to apply" : "applied", run_id: "r9" });
    }
    return refuse(404, "not-found");
  }

  sent() { return this.batches.flatMap((b) => b.answers); }

  recordedIds() { return this.recorded.map((r) => r.id); }
}

async function open(browser, fake, { paired = true, width = 390, height = 844, scheme = "light", token = TOKEN,
  origin = ORIGIN, packSize = 0, quota = 0, phone = PHONE, insetTop = null, standalone = false, screenHeight = 0,
  persisted = null, liveQuota = 0, estimate = null } = {}) {
  const context = await browser.newContext({ viewport: { width, height }, colorScheme: scheme, hasTouch: false });
  if (standalone || screenHeight) {
    // An installed app as the system reports it (U1032): "ios" sets iOS's own
    // navigator.standalone, "display" only the display mode any system reports;
    // and a screen taller than the viewport handed the page.
    await context.addInitScript(([mode, tall]) => {
      if (mode) {
        const real = window.matchMedia.bind(window);
        window.matchMedia = (query) => (query === "(display-mode: standalone)"
          ? { matches: true, media: query, addEventListener() {}, removeEventListener() {} } : real(query));
      }
      if (mode === "ios") Object.defineProperty(Navigator.prototype, "standalone", { get: () => true, configurable: true });
      if (tall) Object.defineProperty(Object.getPrototypeOf(screen), "height", { get: () => tall, configurable: true });
    }, [standalone, screenHeight]);
  }
  await context.route(`${origin}/**`, (route) => fake.handle(route, phone));
  await context.route((url) => !url.href.startsWith(origin) && !url.protocol.startsWith("blob") && !url.protocol.startsWith("data"),
    (route) => { fake.outside = (fake.outside || []).concat(route.request().url()); return route.abort(); });
  if (paired) {
    await context.addInitScript(([t, p]) => {
      if (!localStorage.getItem("swipe.token")) { localStorage.setItem("swipe.token", t); localStorage.setItem("swipe.phone", p); }
    }, [token, phone]);
  }
  if (packSize) await context.addInitScript((n) => localStorage.setItem("swipe.packSize", String(n)), packSize);
  // U1042: the outbox's stores refused on cue, read from sessionStorage so a reload
  // keeps the cue: "ls" refuses its localStorage writes, "db" its IndexedDB database.
  await context.addInitScript(() => {
    const failing = (what) => (sessionStorage.getItem("outbox-fail") || "").split(",").includes(what);
    const setItem = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key, value) {
      if (this === window.localStorage && ((key === "swipe.outbox" && failing("ls"))
          || (key.startsWith("swipe.outbox") && failing("lsall")))) {
        throw new DOMException("the quota is reached", "QuotaExceededError");
      }
      return setItem.call(this, key, value);
    };
    const openDb = IDBFactory.prototype.open;
    IDBFactory.prototype.open = function (name, ...rest) {
      if (name === "swipe-outbox" && failing("db")) throw new DOMException("refused", "InvalidStateError");
      return openDb.call(this, name, ...rest);
    };
    // "dbwrite" refuses the writes to an outbox database already open, and "lsall"
    // every localStorage write of the outbox, its gone ids included.
    const put = IDBObjectStore.prototype.put;
    IDBObjectStore.prototype.put = function (...args) {
      if (this.name === "outbox" && failing("dbwrite")) throw new DOMException("the quota is reached", "QuotaExceededError");
      return put.apply(this, args);
    };
  });
  if (persisted !== null) {
    // Whether the browser granted persistent storage, as it answers.
    await context.addInitScript((granted) => {
      if (!navigator.storage) return;
      navigator.storage.persisted = () => Promise.resolve(granted);
      navigator.storage.persist = () => Promise.resolve(granted);
    }, persisted);
  }
  if (liveQuota) {
    // The browser refuses the space past liveQuota clips held at once, counting a
    // clip deleted as space given back (U1045), as a full Safari does.
    await context.addInitScript((n) => {
      const put = IDBObjectStore.prototype.put;
      const del = IDBObjectStore.prototype.delete;
      const held = new Set();
      IDBObjectStore.prototype.put = function (value, ...rest) {
        if (this.name === "media" && value && value.clip && !held.has(value.content_id)) {
          if (held.size >= n) throw new DOMException("the quota is reached", "QuotaExceededError");
          held.add(value.content_id);
        }
        return put.call(this, value, ...rest);
      };
      IDBObjectStore.prototype.delete = function (key) {
        if (this.name === "media") held.delete(String(key));
        return del.call(this, key);
      };
    }, liveQuota);
  }
  if (estimate === "none") {
    // A browser that gives no estimate of its space (U1047).
    await context.addInitScript(() => { if (navigator.storage) navigator.storage.estimate = undefined; });
  } else if (estimate) {
    // The browser's estimate (U1047): `base` used before the pack, then the bytes
    // of each clip and cover the pack stores, given back when one is deleted.
    await context.addInitScript(({ quota: offered, base }) => {
      const put = IDBObjectStore.prototype.put;
      const del = IDBObjectStore.prototype.delete;
      const held = new Map();
      const size = (part) => (part && part.bytes ? part.bytes.byteLength : 0);
      IDBObjectStore.prototype.put = function (value, ...rest) {
        if (this.name === "media" && value && value.clip) held.set(String(value.content_id), size(value.clip) + size(value.cover));
        return put.call(this, value, ...rest);
      };
      IDBObjectStore.prototype.delete = function (key) {
        if (this.name === "media") held.delete(String(key));
        return del.call(this, key);
      };
      navigator.storage.estimate = () => Promise.resolve({
        quota: offered, usage: base + [...held.values()].reduce((sum, n) => sum + n, 0) });
    }, estimate);
  }
  if (quota) {
    // The browser refuses the space for a track past the quota'th, as Safari does.
    await context.addInitScript((n) => {
      const put = IDBObjectStore.prototype.put;
      const seen = new Set();
      IDBObjectStore.prototype.put = function (value, ...rest) {
        if (value && value.clip && !seen.has(value.content_id)) {
          if (seen.size >= n) throw new DOMException("the quota is reached", "QuotaExceededError");
          seen.add(value.content_id);
        }
        return put.call(this, value, ...rest);
      };
    }, quota);
  }
  const page = await context.newPage();
  if (insetTop !== null) {
    const cdp = await context.newCDPSession(page);
    await cdp.send("Emulation.setSafeAreaInsetsOverride", { insets: { top: insetTop } });
  }
  page.setDefaultTimeout(8000);
  page.fake = fake;
  page.errors = [];
  page.on("pageerror", (error) => page.errors.push(String(error)));
  await page.clock.install();
  await page.goto(`${origin}/`);
  return page;
}

/** Wait until the service worker controls the page. */
async function controlled(page) {
  await page.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller !== null);
}

/** The pack's rows as the phone holds them: content id and the answer each waits on. */
function packRows(page) {
  return page.evaluate(() => new Promise((resolve, reject) => {
    // No version: the pack's own, whichever it is.
    const request = indexedDB.open("swipe-pack");
    request.onupgradeneeded = () => request.result.createObjectStore("tracks", { keyPath: "content_id" });
    request.onerror = () => reject(request.error);
    request.onsuccess = () => {
      const db = request.result;
      const all = db.transaction("tracks").objectStore("tracks").getAll();
      all.onsuccess = () => { db.close(); resolve(all.result.map((row) => ({ content_id: row.content_id, answer: row.answer }))); };
      all.onerror = () => reject(all.error);
    };
  }));
}

/** Wait until the pack holds n tracks. */
async function packed(page, n) {
  for (let i = 0; i < 400; i += 1) {
    if ((await packRows(page)).length >= n) return;
    await page.waitForTimeout(25);
  }
  throw new Error(`the pack holds ${(await packRows(page)).length}, not ${n}`);
}

/** No connection, or the connection back: the fake answers nothing, and the browser says so. */
async function offline(page, on) {
  page.fake.offline = on;
  await page.context().setOffline(on);
}

async function startDeck(page) {
  await page.click("#start-button");
  await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
  return shownId(page);
}

/** The waveform strip's state, waited for: loading, ready, flat (U1028). */
async function waveState(page, state) {
  await page.waitForFunction((s) => document.querySelector("#wave").dataset.state === s, state);
  await page.clock.runFor(50);
}

/** Each bar's height above the floor line, in canvas pixels, read off the strip. */
const barHeights = (page) => page.evaluate(() => {
  const canvas = document.querySelector("#wave canvas");
  const data = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height).data;
  const ratio = canvas.width / canvas.clientWidth;
  const count = 72;
  const gap = canvas.clientWidth / count > 4 ? 2 : 1;
  const bar = (canvas.clientWidth - gap * (count - 1)) / count;
  const floor = Math.round(canvas.clientHeight * 0.68) * ratio;
  const heights = [];
  for (let i = 0; i < count; i += 1) {
    const x = Math.round((i * (bar + gap) + bar / 2) * ratio);
    let tall = 0;
    for (let y = 0; y < floor; y += 1) if (data[(y * canvas.width + x) * 4 + 3] > 20) tall += 1;
    heights.push(tall);
  }
  return heights;
});

/** Where the playhead stands, in canvas pixels: the one opaque column along the strip's bottom row. */
const playhead = (page) => page.evaluate(() => {
  const canvas = document.querySelector("#wave canvas");
  const row = canvas.getContext("2d").getImageData(0, canvas.height - 1, canvas.width, 1).data;
  for (let x = 0; x < canvas.width; x += 1) if (row[x * 4 + 3] > 240) return x;
  return -1;
});

const shownId = (page) => page.$eval("#card", (el) => (el.hidden ? "" : el.dataset.id));
const outbox = (page) => page.evaluate(() => JSON.parse(localStorage.getItem("swipe.outbox") || "[]"));
/** The answers the outbox's own IndexedDB database holds (U1042). */
const outboxDb = (page) => page.evaluate(() => new Promise((resolve, reject) => {
  const request = indexedDB.open("swipe-outbox");
  request.onupgradeneeded = () => request.result.createObjectStore("outbox");
  request.onerror = () => reject(request.error);
  request.onsuccess = () => {
    const db = request.result;
    const got = db.transaction("outbox").objectStore("outbox").get("items");
    got.onsuccess = () => { db.close(); resolve(JSON.parse(got.result || "[]")); };
    got.onerror = () => reject(got.error);
  };
}));
/** Cue the outbox's stores to refuse ("ls", "db", both, or none) and reload. */
async function failStores(page, what) {
  await page.evaluate((w) => sessionStorage.setItem("outbox-fail", w), what);
  await page.reload();
}
const deckState = (page) => page.$eval("#app", (el) => el.dataset.deck);
const ids = (items) => items.map((one) => one.answer.id).sort();

/** Wait until at least n clips have been fetched, so n tracks are loaded. */
async function loaded(page, fake, n) {
  for (let i = 0; i < 200; i += 1) {
    if (fake.log.filter((r) => r.path.includes("/clip/")).length >= n) {
      await page.waitForFunction((k) => document.querySelector("#card-next") && !document.querySelector("#card-next").hidden, n);
      return;
    }
    await page.waitForTimeout(25);
  }
  throw new Error(`only ${fake.log.filter((r) => r.path.includes("/clip/")).length} clips loaded`);
}

async function drag(page, dx, dy) {
  const box = await page.locator("#card").boundingBox();
  const x = box.x + box.width / 2;
  const y = box.y + box.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  for (let i = 1; i <= 12; i += 1) await page.mouse.move(x + (dx * i) / 12, y + (dy * i) / 12);
  // Rest a moment, so the release is a drag and not a flick.
  await page.waitForTimeout(120);
  await page.mouse.move(x + dx, y + dy);
  await page.mouse.up();
}

async function swipe(page, kind) {
  const before = await shownId(page);
  const box = await page.locator("#card").boundingBox();
  const far = { like: [box.width * 0.6, 0], dislike: [-box.width * 0.6, 0], skip: [0, box.height * 0.45], favorite: [0, -box.height * 0.45] }[kind];
  await drag(page, far[0], far[1]);
  await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, before);
  assert.equal(await page.$eval("#card", (el) => getComputedStyle(el).transform), "none", "the next card is in the middle at once");
  return before;
}

async function send(page) {
  await page.clock.fastForward(11000);
}

async function settle(page, fake, count) {
  for (let i = 0; i < 100 && fake.sent().length < count; i += 1) await page.waitForTimeout(20);
}

async function shot(page, name) {
  if (!SHOTS) return;
  await page.waitForTimeout(350);
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`) });
}

/** The app put away or brought back, as iOS reports it. */
async function visibility(page, state) {
  await page.evaluate((s) => {
    Object.defineProperty(document, "visibilityState", { configurable: true, get: () => s });
    document.dispatchEvent(new Event("visibilitychange"));
  }, state);
}

const clipPaused = (page) => page.$eval("#clip", (a) => a.paused);
const undoShown = (page) => page.$eval("#quick-undo", (el) => !el.hidden);
/** The pack's unanswered rows of one source. */
function sourceRows(page, source) {
  return page.evaluate((wanted) => new Promise((resolve, reject) => {
    const request = indexedDB.open("swipe-pack");
    request.onerror = () => reject(request.error);
    request.onsuccess = () => {
      const db = request.result;
      const all = db.transaction("tracks").objectStore("tracks").getAll();
      all.onsuccess = () => { db.close(); resolve(all.result.filter((row) => row.source === wanted && !row.answer).length); };
      all.onerror = () => reject(all.error);
    };
  }), source);
}

/** Swipe until a deal names rows as released, the deck asking for one only once
 * no more than three wait behind the card (U1045). */
async function swipeUntilReleased(page, fake) {
  for (let i = 0; i < 8 && !fake.log.some((r) => /released=/.test(r.query)); i += 1) {
    await swipe(page, "skip");
    for (let j = 0; j < 40 && !fake.log.some((r) => /released=/.test(r.query)); j += 1) await page.waitForTimeout(25);
  }
  return fake.log.filter((r) => /released=/.test(r.query));
}

/** Open History and press Fill now, keeping every line the storage note showed. */
async function fillNow(page, size = 0) {
  await page.click("#history-button");
  if (size) await page.click(`#pack-sizes button[data-size="${size}"]`);
  await page.evaluate(() => {
    window.notes = [];
    new MutationObserver(() => window.notes.push(document.querySelector("#storage-note").textContent))
      .observe(document.querySelector("#storage-note"), { childList: true, characterData: true, subtree: true });
  });
  await page.click("#pack-fill");
}

/** Wait until the storage note matches, a fill being allowed a minute. */
async function noted(page, pattern) {
  await page.waitForFunction((source) => new RegExp(source).test(document.querySelector("#storage-note").textContent)
    && !document.querySelector("#pack-fill").disabled, pattern.source, { timeout: 90000 });
  return page.textContent("#storage-note");
}

const statusText = (page) => page.$eval("#mac-status", (el) => (el.hidden ? "" : el.textContent));

/** The Stats sheet opened, where the Approvals card lives (U1053), and closed. */
async function openStats(page) {
  await page.click("#stats-button");
  await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "stats");
}

async function closeStats(page) {
  await page.click("#screen-stats [data-close]");
  await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "deck");
}

/** The button that opens each sheet over the deck (U1228); a new sheet joins here. */
const SHEET_BUTTONS = { source: "#source-button", history: "#history-button", genres: "#genre-change", stats: "#stats-button" };

/** Every sheet the page has, each with a button here that opens it. */
async function sheetsOf(page) {
  const names = await page.$$eval(".screen.sheet", (all) => all.map((el) => el.id.replace("screen-", "")));
  assert.deepEqual([...names].sort(), Object.keys(SHEET_BUTTONS).sort(), "every sheet of the page is driven");
  return names;
}

async function openSheet(page, name) {
  await page.click(SHEET_BUTTONS[name]);
  await page.waitForFunction((s) => document.querySelector("#app").dataset.screen === s, name);
}

async function closeSheet(page, name) {
  await page.click(`#screen-${name} [data-close]`);
  await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "deck");
}

/** Approve automatically turned on, as a tap in Stats keeps it (U1053). */
async function autoOn(page) {
  await page.evaluate(() => localStorage.setItem("swipe.autoApprove", "on"));
}

/** U1053: nothing of the approval, and nothing of the Mac's line, has a box on the swipe screen. */
async function deckShowsNoApproval(page, label) {
  const shown = await page.evaluate(() => {
    const parts = ["#notice", "#mac-status", "#approval", "#approval-counts", "#approve-button", "#auto-approve", "#approval-note"];
    const deck = document.querySelector("#screen-deck");
    return {
      screen: document.querySelector("#app").dataset.screen,
      inDeck: parts.filter((s) => deck.contains(document.querySelector(s)) && document.querySelector(s).getClientRects().length > 0),
      anywhere: parts.filter((s) => document.querySelector(s).getClientRects().length > 0),
      words: /approv|your OK/i.test(deck.innerText),
    };
  });
  assert.equal(shown.screen, "deck", `the swipe screen is showing, ${label}`);
  assert.deepEqual(shown.inDeck, [], `nothing of the approval on the swipe screen, ${label}`);
  assert.deepEqual(shown.anywhere, [], `nothing of the approval drawn anywhere on the swipe screen, ${label}`);
  assert.equal(shown.words, false, `no approval words on the swipe screen, ${label}`);
}

const scenarios = {
  // U1047: as many tracks as the phone can safely keep.

  async fill_5000(browser) {
    // Fill now to 5000 against the fake: deals in fifties, stopping at the size.
    const fake = new Fake({ total: 5100, clipBytes: 40 });
    fake.noCovers = true;
    const page = await open(browser, fake, { origin: SECURE });
    await startDeck(page);
    await fillNow(page, 5000);
    await page.waitForFunction(() => /^Packing [1-9]\d* of 5000$/.test(document.querySelector("#storage-note").textContent));
    const text = await noted(page, /^Ready offline: 500[0-5] tracks/);
    assert.match(text, / MB used of [\d.]+ [MG]B the browser offers\./, "the ready line says the space used and offered");
    const held = await sourceRows(page, "");
    assert.ok(held >= 5000 && held < 5006, `the pack stops at its size: ${held}`);
    return page;
  },

  async fit_stops_at_margin(browser) {
    // As many as fit: the fill stops where the browser's estimate leaves the
    // greater of 500 MB and a tenth of its quota, so the answers keep their room.
    for (const quota of [1e9, 1e10]) {
      const margin = Math.max(500e6, quota / 10);
      const fake = new Fake({ total: 400, clipBytes: 450000 });
      fake.noCovers = true;
      // Room for forty clips of about 450 KB above the margin.
      const page = await open(browser, fake, { origin: SECURE, estimate: { quota, base: quota - margin - 40 * 450044 } });
      await startDeck(page);
      await fillNow(page, "fit");
      assert.equal(await page.evaluate(() => localStorage.getItem("swipe.packSize")), "fit");
      await page.waitForFunction(() => /^Packing \d+, as many as fit$/.test(document.querySelector("#storage-note").textContent));
      const text = await noted(page, /Ready offline/);
      assert.match(text, /^The pack stops here to leave room for your answers\. Ready offline: \d+ tracks/);
      const held = await sourceRows(page, "");
      assert.ok(held >= 35 && held <= 40, `the pack stops at the margin, ${quota}: ${held}`);
      const room = await page.evaluate(() => navigator.storage.estimate());
      assert.ok(room.quota - room.usage >= margin, "the margin is kept");
      // A deal later adds nothing while the margin holds.
      const deals = fake.log.filter((r) => r.path === "/api/v1/deal").length;
      await page.click("#pack-fill");
      await noted(page, /^The pack stops here/);
      assert.equal(fake.log.filter((r) => r.path === "/api/v1/deal").length, deals, "no deal past the margin");
      if (quota === 1e10) return page;
      await page.close();
    }
    return null;
  },

  async margin_binds_every_size(browser) {
    // A fixed size past what fits stops at the margin too.
    const quota = 1e9;
    const fake = new Fake({ total: 400, clipBytes: 450000 });
    fake.noCovers = true;
    const page = await open(browser, fake, { origin: SECURE, estimate: { quota, base: quota - 500e6 - 20 * 450044 } });
    await startDeck(page);
    await fillNow(page, 300);
    assert.match(await noted(page, /Ready offline/), /^The pack stops here to leave room for your answers\./);
    const held = await sourceRows(page, "");
    assert.ok(held >= 15 && held <= 20, `a fixed size stops at the margin: ${held}`);
    return page;
  },

  async margin_makes_room(browser) {
    // A pack filled to the margin from Whole library, then a playlist chosen
    // online: room is made outside it, as a full pack's is, and the deck deals.
    for (const size of ["fit", 300]) {
      const quota = 1e9;
      const fake = new Fake({ total: 400, clipBytes: 450000 });
      fake.noCovers = true;
      const page = await open(browser, fake, { origin: SECURE, estimate: { quota, base: quota - 500e6 - 20 * 450044 } });
      await startDeck(page);
      await fillNow(page, size);
      await noted(page, /^The pack stops here/);
      await page.click("#screen-history [data-close]");
      await page.click("#source-button");
      await page.waitForSelector('#tree button[data-playlist="11"]', { state: "attached" });
      await page.click("#tree summary");
      await page.click('#tree button[data-playlist="11"]');
      await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
      for (let i = 0; i < 400 && !fake.log.some((r) => r.path === "/api/v1/deal" && /playlist=11/.test(r.query)); i += 1) await page.waitForTimeout(25);
      assert.ok(fake.log.some((r) => r.path === "/api/v1/deal" && /playlist=11/.test(r.query)), `a deal for the playlist, ${size}`);
      for (let i = 0; i < 400 && !(await packRows(page)).some((r) => Number(r.content_id) > 20); i += 1) await page.waitForTimeout(25);
      await page.waitForTimeout(500);
      const rows = (await packRows(page)).filter((r) => !r.answer);
      assert.ok(rows.some((r) => Number(r.content_id) > 20), `the playlist's new tracks are held, ${size}`);
      assert.ok(rows.length <= 20, `room was made, not taken past the margin: ${rows.length}`);
      const room = await page.evaluate(() => navigator.storage.estimate());
      assert.ok(room.quota - room.usage >= 500e6, "the margin is kept");
      if (size === 300) return page;
      await page.close();
    }
    return null;
  },

  async margin_clips_fail(browser) {
    // At the margin, a deal whose clips all fail is said as the error and tried
    // again, never left on Loading.
    const quota = 1e9;
    const fake = new Fake({ total: 400, clipBytes: 450000 });
    fake.noCovers = true;
    const page = await open(browser, fake, { origin: SECURE, estimate: { quota, base: quota - 500e6 - 20 * 450044 } });
    await startDeck(page);
    await fillNow(page, 300);
    await noted(page, /^The pack stops here/);
    await page.click("#screen-history [data-close]");
    fake.clipFails = true;
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="14"]', { state: "attached" });
    await page.click("#tree summary");
    await page.click('#tree button[data-playlist="14"]');
    await page.waitForFunction(() => /clips would not load/.test(document.querySelector("#deck-error").textContent));
    fake.clipFails = false;
    await page.clock.fastForward(35000);
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    return page;
  },

  async margin_drained_refills(browser) {
    // As many as fit to the margin, every track swiped offline, then online: the
    // read back gives the room back and the deck deals again.
    const quota = 1e9;
    const fake = new Fake({ total: 400, clipBytes: 450000 });
    fake.noCovers = true;
    const page = await open(browser, fake, { origin: SECURE, estimate: { quota, base: quota - 500e6 - 20 * 450044 } });
    await startDeck(page);
    await fillNow(page, "fit");
    await noted(page, /^The pack stops here/);
    await page.click("#screen-history [data-close]");
    await offline(page, true);
    // The last swipe leaves no next card, which the helper waits for.
    for (let i = 0; i < 60 && (await page.getAttribute("#app", "data-deck")) === "card"; i += 1) {
      try { await swipe(page, "skip"); } catch { break; }
    }
    assert.notEqual(await page.getAttribute("#app", "data-deck"), "card", "the pack is drained");
    const deals = fake.log.filter((r) => r.path === "/api/v1/deal").length;
    await offline(page, false);
    await page.clock.fastForward(11000);
    for (let i = 0; i < 400 && (await page.getAttribute("#app", "data-deck")) !== "card"; i += 1) await page.waitForTimeout(25);
    assert.equal(await page.getAttribute("#app", "data-deck"), "card", "the deck deals again once the answers are read back");
    assert.ok(fake.log.filter((r) => r.path === "/api/v1/deal").length > deals);
    return page;
  },

  async fit_refused_keeps(browser) {
    // As many as fit, and the browser refuses the space mid fill: what is held stays.
    const fake = new Fake({ total: 200 });
    const page = await open(browser, fake, { origin: SECURE, quota: 70 });
    await startDeck(page);
    await fillNow(page, "fit");
    assert.match(await noted(page, /Ready offline/), /refused more space, so the pack holds 70/);
    assert.equal(await sourceRows(page, ""), 70, "a refusal keeps what was stored");
    return page;
  },

  async no_estimate_fit(browser) {
    // A browser with no estimate: as many as fit holds the old largest, 1000.
    const fake = new Fake({ total: 1100, clipBytes: 40 });
    fake.noCovers = true;
    const page = await open(browser, fake, { origin: SECURE, estimate: "none" });
    await startDeck(page);
    await fillNow(page, "fit");
    const text = await noted(page, /Ready offline: 100[0-5] tracks/);
    assert.ok(!/the browser offers/.test(text), "no space is claimed the browser did not say");
    // Another source filled after: 1000 in all, room made outside it.
    await page.click("#screen-history [data-close]");
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="11"]', { state: "attached" });
    await page.click("#tree summary");
    await page.click('#tree button[data-playlist="11"]');
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    await page.click("#history-button");
    await page.click("#pack-fill");
    await noted(page, /Ready offline/);
    const rows = (await packRows(page)).filter((r) => !r.answer).length;
    assert.ok(rows <= 1005, `as many as fit holds 1000 in all with no estimate: ${rows}`);
    return page;
  },

  async fill_stop(browser) {
    // Stop while Fill now runs: the fill ends at once, keeping what is held.
    const fake = new Fake({ total: 700 });
    const page = await open(browser, fake, { origin: SECURE });
    await startDeck(page);
    fake.delay = 30;
    await fillNow(page, 600);
    assert.equal(await page.isVisible("#pack-stop"), true, "Stop shows while the fill runs");
    await page.waitForFunction(() => /^Packing ([6-9]\d|\d{3,}) of 600$/.test(document.querySelector("#storage-note").textContent));
    await page.click("#pack-stop");
    const text = await noted(page, /Ready offline/);
    assert.match(text, /^Stopped\. Ready offline: \d+ tracks/);
    assert.equal(await page.isVisible("#pack-stop"), false, "Stop hides once the fill ends");
    const held = await sourceRows(page, "");
    assert.ok(held >= 60 && held < 600, `what was held stays: ${held}`);
    fake.delay = 0;
    const deals = fake.log.filter((r) => r.path === "/api/v1/deal").length;
    await page.waitForTimeout(600);
    assert.equal(fake.log.filter((r) => r.path === "/api/v1/deal").length, deals, "no deal after Stop");
    assert.equal(await sourceRows(page, ""), held);
    return page;
  },

  async pack_upgrade_v2(browser) {
    // A pack held under version 2 opens under version 3 with every row and clip,
    // answered rows kept for their read back, and the order index in place.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE, paired: true });
    await controlled(page);
    await page.evaluate(() => new Promise((resolve, reject) => {
      const gone = indexedDB.deleteDatabase("swipe-pack");
      gone.onerror = () => reject(gone.error);
      gone.onsuccess = () => resolve();
    }));
    await page.evaluate(() => new Promise((resolve, reject) => {
      const request = indexedDB.open("swipe-pack", 2);
      request.onupgradeneeded = () => {
        request.result.createObjectStore("tracks", { keyPath: "content_id" });
        request.result.createObjectStore("media", { keyPath: "content_id" });
      };
      request.onerror = () => reject(request.error);
      request.onsuccess = () => {
        const db = request.result;
        const tx = db.transaction(["tracks", "media"], "readwrite");
        const header = new Uint8Array([82, 73, 70, 70]);
        for (let n = 901; n <= 908; n += 1) {
          tx.objectStore("media").put({ content_id: String(n), clip: { bytes: header.buffer.slice(0), type: "audio/wav" }, cover: null });
          tx.objectStore("tracks").put({ content_id: String(n), track: { content_id: String(n), artist: "Old", title: `Kept ${n}`, genre: "Techno" },
            bytes: 4, source: "", seq: n, answer: n === 901 ? "a-old" : "" });
        }
        tx.oncomplete = () => { db.close(); resolve(); };
        tx.onerror = () => reject(tx.error);
      };
    }));
    // The answered row's answer waits in the outbox, so nothing prunes it.
    await page.evaluate((phone) => localStorage.setItem("swipe.outbox", JSON.stringify([{ answer: { phone, id: "a-old",
      content_id: "901", artist: "Old", title: "Kept 901", location: "/fixture/901.mp3", kind: "like",
      phone_time: new Date(Date.UTC(2026, 11, 4, 10, 0, 0)).toISOString() }, queuedAt: 0, sent: false }])), PHONE);
    fake.offline = true;
    await page.reload();
    await page.click("#start-button");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    assert.equal(await shownId(page), "902", "the oldest unanswered track held before the upgrade is shown");
    const after = await page.evaluate(() => new Promise((resolve, reject) => {
      const request = indexedDB.open("swipe-pack");
      request.onerror = () => reject(request.error);
      request.onsuccess = () => {
        const db = request.result;
        const tx = db.transaction(["tracks", "media"]);
        const out = { version: db.version, indexes: [...tx.objectStore("tracks").indexNames] };
        const rows = tx.objectStore("tracks").getAll();
        const media = tx.objectStore("media").getAll();
        tx.oncomplete = () => {
          db.close();
          resolve({ ...out, rows: rows.result.map((r) => [r.content_id, r.answer]), media: media.result.length });
        };
      };
    }));
    assert.equal(after.version, 3);
    assert.deepEqual(after.indexes, ["order"]);
    assert.equal(after.rows.length, 8, "every row is kept");
    assert.deepEqual(after.rows.find((r) => r[0] === "901"), ["901", "a-old"], "an answered row keeps its wait");
    assert.equal(after.media, 8, "every clip is kept");
    return page;
  },

  async take_reads_few(browser) {
    // A take at 5000 rows reads the rows it returns and no others: no getAll of
    // the rows, and a cursor step for each row taken.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE, paired: true });
    const read = await page.evaluate(async () => {
      const { Pack } = await import("/pack.js");
      const pack = new Pack();
      const db = await pack.open();
      await new Promise((resolve, reject) => {
        const tx = db.transaction(["tracks", "media"], "readwrite");
        const header = new Uint8Array([82, 73, 70, 70]);
        for (let n = 1; n <= 5000; n += 1) {
          const id = String(100000 + n);
          tx.objectStore("media").put({ content_id: id, clip: { bytes: header.buffer.slice(0), type: "audio/wav" }, cover: null });
          tx.objectStore("tracks").put({ content_id: id, track: { content_id: id, artist: "A", title: `T ${n}` },
            bytes: 4, source: "", seq: n, answer: n % 2 ? "" : `a-${n}` });
        }
        tx.oncomplete = resolve;
        tx.onerror = () => reject(tx.error);
      });
      const counted = { getAll: 0, steps: 0 };
      const getAll = IDBObjectStore.prototype.getAll;
      const indexAll = IDBIndex.prototype.getAll;
      const step = IDBCursor.prototype.continue;
      IDBObjectStore.prototype.getAll = function (...args) { if (this.name === "tracks") counted.getAll += 1; return getAll.apply(this, args); };
      IDBIndex.prototype.getAll = function (...args) { counted.getAll += 1; return indexAll.apply(this, args); };
      // Only the index's cursors: the app's own pack walks the rows' store as it starts.
      IDBCursor.prototype.continue = function (...args) { if (this.source instanceof IDBIndex) counted.steps += 1; return step.apply(this, args); };
      const taken = await pack.take("", new Set(["100001"]), 6);
      const total = await pack.counts([""]);
      IDBObjectStore.prototype.getAll = getAll;
      IDBIndex.prototype.getAll = indexAll;
      IDBCursor.prototype.continue = step;
      return { ids: taken.map((t) => t.content_id), counted, total: total.get("") };
    });
    assert.deepEqual(read.ids, ["100003", "100005", "100007", "100009", "100011", "100013"], "the oldest unanswered, the held one skipped");
    assert.equal(read.counted.getAll, 0, "no take or count reads every row");
    assert.ok(read.counted.steps <= 8, `a cursor step per row taken: ${read.counted.steps}`);
    assert.equal(read.total, 2500, "the count reads the index");
    return page;
  },

  // U1022: packing for a flight, the genres and the source kept offline.

  async flight_pack(browser) {
    // Six hundred chosen and filled at once, in deals of fifty, stopping at the size.
    const fake = new Fake({ total: 700 });
    const page = await open(browser, fake, { origin: SECURE });
    await startDeck(page);
    await page.click("#history-button");
    assert.equal(await page.getAttribute('#pack-sizes button[data-size="100"]', "aria-pressed"), "true", "100 is the default");
    await page.click("#screen-history [data-close]");
    fake.delay = 30;
    await fillNow(page, 600);
    assert.equal(await page.evaluate(() => localStorage.getItem("swipe.packSize")), "600");
    // Mid fill, a tap on a size and History opened again still read Packing.
    await page.waitForFunction(() => /^Packing [1-9]\d* of 600$/.test(document.querySelector("#storage-note").textContent));
    await page.click('#pack-sizes button[data-size="600"]');
    assert.match(await page.textContent("#storage-note"), /^Packing \d+ of 600$/);
    await page.click("#screen-history [data-close]");
    await page.click("#history-button");
    await page.waitForTimeout(300);
    assert.match(await page.textContent("#storage-note"), /^Packing \d+ of 600$/, "never Ready offline before the fill ends");
    fake.delay = 0;
    assert.equal(await page.getAttribute('#pack-sizes button[data-size="600"]', "aria-pressed"), "true");
    const text = await noted(page, /^Ready offline: 60[0-5] tracks/);
    assert.match(text, /MB, /);
    const held = await sourceRows(page, "");
    assert.ok(held >= 600 && held < 606, `the pack stops at its size, past it by less than one ordinary deal: ${held}`);
    const counts = fake.log.filter((r) => r.path === "/api/v1/deal").map((r) => Number(new URLSearchParams(r.query).get("count")));
    assert.ok(counts.every((n) => n >= 1 && n <= 50), "no deal asks for more than the contract's fifty");
    assert.ok(counts.filter((n) => n === 50).length >= 8, "Fill now deals in fifties");
    assert.ok(counts.length < 40, `${counts.length} deals, not a hundred`);
    const notes = await page.evaluate(() => window.notes);
    assert.ok(notes.some((n) => /^Packing \d+ of 600$/.test(n)), "progress is shown");
    const packingAt = notes.map((n) => /^Packing/.test(n));
    const during = notes.slice(packingAt.indexOf(true), packingAt.lastIndexOf(true));
    assert.ok(!during.some((n) => /Ready offline/.test(n)), "Ready offline is said only at the end");
    const shown = Number(/(\d+\.\d) MB/.exec(text)[1]);
    assert.ok(shown > 0.4 && shown < 0.7, `the size counts the clips stored: ${shown} MB`);
    return page;
  },

  async fill_stops(browser) {
    // Each way a fill can end is said, and what was stored stays.
    let fake = new Fake({ total: 30 });
    let page = await open(browser, fake, { origin: SECURE });
    await startDeck(page);
    await fillNow(page);
    assert.match(await noted(page, /Ready offline/), /^The Mac has no more tracks for this source\. Ready offline: 30 tracks/);
    // The Mac cut more clips since: a press asks it again.
    fake.total = 60;
    await page.click("#pack-fill");
    assert.match(await noted(page, /Ready offline: 60 tracks/), /^The Mac has no more tracks for this source\. Ready offline: 60 tracks/);
    await page.close();

    // A deck emptied, then filled again: the deck plays what came.
    fake = new Fake({ total: 3 });
    page = await open(browser, fake, { origin: SECURE });
    await startDeck(page);
    for (let i = 0; i < 2; i += 1) await swipe(page, "skip");
    await page.click('.act[data-kind="skip"]');
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "empty");
    fake.total = 20;
    await fillNow(page);
    await noted(page, /Ready offline/);
    await page.click("#screen-history [data-close]");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    await page.close();

    fake = new Fake({ total: 40 });
    page = await open(browser, fake, { origin: SECURE, quota: 8 });
    await startDeck(page);
    await packed(page, 8);
    await fillNow(page, 300);
    assert.match(await noted(page, /Ready offline/), /refused more space, so the pack holds 8/);
    await page.close();

    // A plane's Wi Fi: the browser says online, and nothing answers.
    fake = new Fake({ total: 400 });
    page = await open(browser, fake, { origin: SECURE, packSize: 12 });
    await startDeck(page);
    await packed(page, 12);
    fake.offline = true;
    await fillNow(page, 300);
    assert.match(await noted(page, /Ready offline/), /^The Mac could not be reached\. (The genre list could not be kept, so choosing a genre needs the Mac\. )?(The playlists could not be kept, so offline only Whole library can be chosen\. )?Ready offline: 12 tracks/);
    fake.offline = false;
    fake.refuseDeal = "Quit rekordbox and its agent, then deal again.";
    await page.click("#pack-fill");
    assert.match(await noted(page, /Ready offline/), /^Quit rekordbox and its agent, then deal again\. Ready offline: 12 tracks/);
    assert.equal(await sourceRows(page, ""), 12, "a refused fill keeps what was stored");
    return page;
  },

  async genres_offline(browser) {
    // Fill now keeps the genres, so the sheet offers them with no connection.
    const fake = new Fake({ total: 40 });
    const page = await open(browser, fake, { origin: SECURE, packSize: 12 });
    await controlled(page);
    await startDeck(page);
    await fillNow(page);
    await noted(page, /^Ready offline: 12 tracks/);
    await page.click("#screen-history [data-close]");
    await offline(page, true);
    await page.click("#genre-change");
    await page.waitForSelector("#genre-list button");
    assert.deepEqual(await page.$$eval("#genre-list button", (b) => b.map((x) => x.textContent)), GENRES);
    assert.match(await page.textContent("#genres-note"), /cannot be reached/);
    const id = await shownId(page);
    await page.click('#genre-list button:text-is("Minimal")');
    const held = await outbox(page);
    assert.ok(held.some((one) => one.answer.kind === "genre" && one.answer.value === "Minimal" && one.answer.content_id === id),
      "a genre chosen offline waits in the outbox");
    // Online again, a fresh list replaces the kept one.
    await offline(page, false);
    await page.click("#genre-change");
    await page.waitForFunction(() => /taxonomy/.test(document.querySelector("#genres-note").textContent));
    return page;
  },

  async long_flight_lands(browser) {
    // A flight's answers, more than one send may carry, all reach the Mac in sends of 200.
    const fake = new Fake();
    const answers = [];
    for (let n = 1; n <= 450; n += 1) {
      answers.push({ answer: { phone: PHONE, id: `a-${n}`, content_id: String(n), artist: `Artist ${n}`, title: `Track number ${n}`,
        location: `/fixture/${n}.mp3`, kind: "like", phone_time: new Date(Date.UTC(2026, 11, 4, 10, 0, n)).toISOString() },
      queuedAt: 0, sent: false });
    }
    const page = await open(browser, fake, { origin: SECURE, packSize: 12 });
    await page.evaluate((held) => { localStorage.setItem("swipe.outbox", JSON.stringify(held)); }, answers);
    await page.reload();
    await startDeck(page);
    for (let i = 0; i < 400 && fake.recorded.length < 450; i += 1) await page.waitForTimeout(25);
    assert.equal(fake.recorded.length, 450, "every answer is recorded");
    assert.ok(fake.batches.every((b) => b.answers.length <= 200), "no send carries more than 200");
    assert.equal((await outbox(page)).length, 0, "the phone holds none once read back");
    return page;
  },

  async pack_upgrade(browser) {
    // A pack held before the clips had their own store is moved across, and plays offline.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE, paired: true });
    await controlled(page);
    await page.evaluate(() => new Promise((resolve, reject) => {
      const gone = indexedDB.deleteDatabase("swipe-pack");
      gone.onerror = () => reject(gone.error);
      gone.onsuccess = () => resolve();
    }));
    await page.evaluate(() => new Promise((resolve, reject) => {
      const request = indexedDB.open("swipe-pack", 1);
      request.onupgradeneeded = () => request.result.createObjectStore("tracks", { keyPath: "content_id" });
      request.onerror = () => reject(request.error);
      request.onsuccess = () => {
        const db = request.result;
        const tx = db.transaction("tracks", "readwrite");
        const header = new Uint8Array([82, 73, 70, 70]);
        for (let n = 901; n <= 905; n += 1) {
          tx.objectStore("tracks").put({ content_id: String(n), track: { content_id: String(n), artist: "Old", title: `Kept ${n}`, genre: "Techno" },
            clip: { bytes: header.buffer.slice(0), type: "audio/wav" }, cover: null, source: "", seq: n, answer: "" });
        }
        tx.oncomplete = () => { db.close(); resolve(); };
        tx.onerror = () => reject(tx.error);
      };
    }));
    fake.offline = true;
    await page.reload();
    await page.click("#start-button");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    assert.equal(await shownId(page), "901", "the oldest track held before the upgrade is shown");
    assert.equal(await sourceRows(page, ""), 5);
    return page;
  },

  async source_kept_offline(browser) {
    // U1045: one pack serves every source. A pack filled from Whole library shows,
    // under each playlist, the tracks of it the phone holds, online and offline,
    // and choosing another source lets nothing go.
    const fake = new Fake();
    const page = await open(browser, fake, { packSize: 12 });
    await startDeck(page);
    await packed(page, 12);
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="11"]', { state: "attached" });
    await page.waitForFunction(() => /6 on this phone/.test(document.querySelector('#tree button[data-playlist="11"] small').textContent));
    assert.equal(await page.textContent('#tree button[data-playlist="11"] small'), "24 tracks, 6 on this phone");
    assert.equal(await page.textContent('#tree button[data-playlist="13"] small'), "80 tracks, 4 on this phone");
    assert.equal(await page.textContent('#tree button[data-playlist="14"] small'), "1 track, none on this phone");
    assert.equal(await page.textContent("#loaded-note"), "On this phone: 12 tracks ready offline");
    await page.click("#screen-source [data-close]");
    await offline(page, true);
    const deals = fake.log.filter((r) => r.path === "/api/v1/deal").length;
    await page.click("#source-button");
    // The tree comes from what the Mac gave last time.
    await page.waitForFunction(() => /gave last time/.test(document.querySelector("#tree-note").textContent));
    await page.waitForFunction(() => !document.querySelector('#tree button[data-playlist="11"]').disabled);
    assert.ok(await page.$eval('#tree button[data-playlist="14"]', (b) => b.disabled), "a playlist with none here cannot be chosen offline");
    assert.ok(await page.$eval('#tree button[data-playlist="12"]', (b) => b.disabled), "nor a smart one");
    await page.click("#tree summary");
    await page.click('#tree button[data-playlist="11"]');
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    assert.equal(await page.textContent("#source-name"), "Warm up");
    const odd = [];
    for (let i = 0; i < 6; i += 1) {
      odd.push(Number(await shownId(page)));
      if (i < 5) await swipe(page, "skip");
    }
    assert.ok(odd.every((id) => id % 2 === 1), `offline, Warm up deals only its members, ${odd}`);
    assert.equal(new Set(odd).size, 6, "each of Warm up's six once");
    assert.equal((await packRows(page)).length, 12, "a choice lets nothing go");
    await page.click("#source-button");
    await page.waitForFunction(() => /of them in Warm up/.test(document.querySelector("#loaded-note").textContent));
    await page.click("#tree summary");
    await page.click('#tree button[data-playlist="13"]');
    await page.waitForFunction(() => document.querySelector("#source-name").textContent === "Digging");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    assert.equal(Number(await shownId(page)) % 3, 0, "Digging deals its members");
    assert.equal(fake.log.filter((r) => r.path === "/api/v1/deal").length, deals, "offline, no deal reaches the Mac");
    await page.click("#source-button");
    await page.waitForFunction(() => !document.querySelector("#screen-source .choice[data-playlist=\"\"]").disabled);
    await page.click("#screen-source .choice[data-playlist=\"\"]");
    await page.waitForFunction(() => document.querySelector("#source-name").textContent === "Whole library");
    assert.equal((await packRows(page)).length, 12, "every row is still held");
    return page;
  },

  async full_pack_makes_room(browser) {
    // U1045: a full pack filling a playlist lets go the oldest tracks outside it,
    // and names each as released once on a later deal.
    const fake = new Fake();
    const page = await open(browser, fake, { packSize: 12 });
    await startDeck(page);
    await packed(page, 12);
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="11"]', { state: "attached" });
    await page.click("#tree summary");
    await page.click('#tree button[data-playlist="11"]');
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    for (let i = 0; i < 200 && !fake.log.some((r) => r.path === "/api/v1/deal" && /playlist=11/.test(r.query)); i += 1) await page.waitForTimeout(25);
    assert.ok(!/released=/.test(fake.log.find((r) => /playlist=11/.test(r.query)).query), "a switch alone lets nothing go");
    for (let i = 0; i < 200 && !(await packRows(page)).some((r) => Number(r.content_id) > 12); i += 1) await page.waitForTimeout(25);
    await page.waitForTimeout(300);
    const rows = (await packRows(page)).filter((r) => !r.answer);
    assert.equal(rows.length, 12, "the pack stays at its size");
    const kept = rows.map((r) => Number(r.content_id));
    assert.ok(kept.filter((id) => id <= 12).every((id) => id % 2 === 1), `the whole library's evens went first, ${kept}`);
    // Swipes top the pack up, and that deal names what went.
    const named = (await swipeUntilReleased(page, fake))
      .flatMap((r) => new URLSearchParams(r.query.replace(/^\?/, "")).get("released").split(","));
    assert.ok(named.length >= 1 && named.every((id) => Number(id) % 2 === 0 && Number(id) <= 12), `named ${named}`);
    assert.equal(new Set(named).size, named.length, "each is named once");
    return page;
  },

  async pack_kept_by_fill(browser) {
    // U1045: Fill now keeps the playlists, so a pack filled from Whole library sorts
    // by playlist offline though the source sheet was never opened online.
    const fake = new Fake();
    const page = await open(browser, fake, { packSize: 12 });
    await startDeck(page);
    await fillNow(page);
    await noted(page, /Ready offline/);
    await page.click("#screen-history [data-close]");
    await offline(page, true);
    await page.click("#source-button");
    await page.waitForFunction(() => /gave last time/.test(document.querySelector("#tree-note").textContent));
    await page.waitForFunction(() => /6 on this phone/.test(document.querySelector('#tree button[data-playlist="11"] small').textContent));
    assert.ok(!(await page.$eval('#tree button[data-playlist="11"]', (b) => b.disabled)));
    return page;
  },

  async pack_not_full_keeps(browser) {
    // U1045: a pack under its size lets nothing go when a playlist is dealt, and a
    // tree read again replaces the members, a track dealt from a playlist staying its.
    const fake = new Fake({ total: 30 });
    const page = await open(browser, fake, { packSize: 40 });
    await startDeck(page);
    await packed(page, 30);
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="11"]', { state: "attached" });
    await page.click("#tree summary");
    await page.click('#tree button[data-playlist="11"]');
    await page.waitForFunction(() => document.querySelector("#source-name").textContent === "Warm up");
    // More for the Mac to deal only now, so it is Warm up's deal that brings them.
    fake.total = 36;
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    await fillNow(page);
    await noted(page, /Ready offline/);
    await page.click("#screen-history [data-close]");
    await packed(page, 36);
    await page.waitForTimeout(500);
    assert.equal((await packRows(page)).length, 36, "nothing was let go from a pack under its size");
    assert.ok(!fake.log.some((r) => /released=/.test(r.query)), "nothing is named released");
    // Warm up is edited on the Mac: only track 2 stays. Its six dealt from it stay its own.
    fake.members["11"] = ["2"];
    await page.click("#source-button");
    await page.waitForFunction(() => /7 on this phone/.test(document.querySelector('#tree button[data-playlist="11"] small').textContent));
    return page;
  },

  async refused_pack_makes_room(browser) {
    // U1045: once the browser refuses space, a playlist with none on the phone is
    // still dealt, rows outside it making room, never a deck left loading.
    const fake = new Fake({ total: 60 });
    const page = await open(browser, fake, { packSize: 12, liveQuota: 8 });
    await startDeck(page);
    await packed(page, 8);
    await page.waitForTimeout(1000);
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="14"]', { state: "attached" });
    await page.click('#tree button[data-playlist="14"]');
    await page.waitForFunction(() => document.querySelector("#source-name").textContent === "Elsewhere");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card", null, { timeout: 10000 });
    assert.ok(fake.log.some((r) => /playlist=14/.test(r.query)), "Elsewhere was dealt");
    return page;
  },

  async refused_room_costs_one(browser) {
    // U1045: a browser that gives no space back for what goes (the quota model)
    // refuses the room made for a playlist; one track is let go for it, what the
    // deal brought is named released, and no further room is made.
    const fake = new Fake({ total: 60 });
    const page = await open(browser, fake, { packSize: 12, quota: 8 });
    await startDeck(page);
    await packed(page, 8);
    await page.waitForTimeout(1000);
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="14"]', { state: "attached" });
    await page.click('#tree button[data-playlist="14"]');
    await page.waitForFunction(() => document.querySelector("#source-name").textContent === "Elsewhere");
    await page.waitForTimeout(2500);
    assert.equal((await packRows(page)).length, 7, "one track was let go for the refused room, no more");
    const dealt14 = fake.dealt.filter((d) => /playlist=14/.test(d.query)).length;
    assert.equal(dealt14, 1, "no further deal once room made was refused");
    return page;
  },

  async shown_card_never_let_go(browser) {
    // U1045: a membership read later can move the cards the deck holds outside the
    // source; a full pack making room never lets them go, so none is named released.
    const fake = new Fake({ total: 60 });
    const page = await open(browser, fake, { packSize: 12 });
    await startDeck(page);
    await packed(page, 12);
    await page.waitForTimeout(800);
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="11"]', { state: "attached" });
    await page.click("#tree summary");
    await page.click('#tree button[data-playlist="11"]');
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    await page.waitForTimeout(2000);
    fake.members["11"] = [];
    await page.click("#source-button");
    await page.waitForFunction(() => /on this phone/.test(document.querySelector('#tree button[data-playlist="11"] small').textContent));
    await page.click("#screen-source [data-close]");
    const shown = [];
    for (let i = 0; i < 8 && (await deckState(page)) === "card"; i += 1) {
      shown.push(await shownId(page));
      await swipe(page, "skip");
      await page.waitForTimeout(400);
    }
    const named = fake.log.flatMap((r) => (new URLSearchParams(r.query.replace(/^\?/, "")).get("released") || "").split(",").filter(Boolean));
    assert.deepEqual(shown.filter((id) => named.includes(id)), [], `no card shown was named released, ${shown} / ${named}`);
    return page;
  },

  async mac_status(browser) {
    // U1009: one line about the Mac, read at start and after each sync; offline,
    // the last line read and how long ago. Reading it asks the Mac by GET only.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    const now = await page.evaluate(() => Date.now());
    fake.status = { reason: "none", waiting: 0, last_apply: {
      at: new Date(now - 2 * 3600 * 1000).toISOString(), run_id: "r1", actor: "app",
      removed: 9, favourited: 0, genres: 0 } };
    // Another phone's run under way, with nothing of this phone's waiting, is not said.
    fake.status = { ...fake.status, applying: true };
    await startDeck(page);
    await page.waitForFunction(() => /^Applied 2h ago: 9 deleted$/.test(document.querySelector("#mac-status").textContent));
    await packed(page, 40);
    // A sync's run under way is said, and read again until it ends.
    fake.status = { reason: "none", waiting: 1, last_apply: null, applying: true };
    await swipe(page, "dislike");
    await send(page);
    await page.waitForFunction(() => document.querySelector("#mac-status").textContent
      === "Applying your answers on the Mac");
    fake.status = { reason: "rekordbox_open", waiting: 3, last_apply: null, applying: false };
    await page.clock.fastForward(6000);
    await page.waitForFunction(() => document.querySelector("#mac-status").textContent
      === "3 answers waiting until rekordbox is closed");
    assert.equal(await page.$eval("#mac-status", (el) => el.dataset.waiting), "true");
    // U1048: the deck shows the wait as a dot on the Stats button.
    assert.equal(await page.$eval("#stats-button", (el) => el.dataset.waiting), "true");
    assert.equal(await page.$eval("#stats-button .dot", (el) => getComputedStyle(el).display), "block");
    await offline(page, true);
    await page.clock.fastForward(3 * 3600 * 1000);
    await page.reload();
    await startDeck(page);
    await page.waitForFunction(() => /, as of 3h ago$/.test(document.querySelector("#mac-status").textContent));
    assert.equal(await statusText(page), "3 answers waiting until rekordbox is closed, as of 3h ago");
    const asked = fake.log.filter((r) => r.path === "/api/v1/status");
    assert.ok(asked.length >= 2 && asked.every((r) => r.method === "GET"), "the status is read by GET only");
    await shot(page, "mac-status");
    return page;
  },

  async status_after_wait(browser) {
    // U1229: a run asked for waits for the swiping to stop. While something held the
    // last run the page says so and offers its Approve; it reads the status once more,
    // when the run starts, and that read sends no automatic Approve.
    const fake = new Fake();
    fake.status = { reason: "none", waiting: 0, last_apply: null, applying: false, starts_in: null, blockers: [] };
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    const reads = () => fake.log.filter((r) => r.path === "/api/v1/status").length;
    const line = (said) => page.waitForFunction((want) => document.querySelector("#mac-status").textContent.startsWith(want), said);
    fake.status = { reason: "rekordbox_open", waiting: 2, last_apply: null, applying: false, starts_in: 60, blockers: [] };
    await swipe(page, "dislike");
    await send(page);
    await line("No longer held: 2 answers");
    // The run applied them, and nothing but the page's own timer reads it.
    const before = reads();
    fake.status = { reason: "none", waiting: 0, applying: false, starts_in: null, blockers: [],
      last_apply: { at: new Date(await page.evaluate(() => Date.now())).toISOString(), run_id: "r1", actor: "app", removed: 2, favourited: 0, genres: 0 } };
    await page.clock.fastForward(55 * 1000);
    assert.equal(reads(), before, "not read before the run starts");
    await page.clock.fastForward(7 * 1000);
    await line("Applied");
    assert.equal(reads(), before + 1);
    await page.clock.fastForward(300 * 1000);
    assert.equal(reads(), before + 1, "read once, never on a loop");
    return page;
  },

  async reach_banner(browser) {
    // U1079: the phone off the tailnet, the browser still online: each request gets
    // no answer, so the banner says so with this phone's answers waiting and the
    // Tailscale step; the next answer from the Mac takes it away and they send.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await packed(page, 40);
    assert.equal(await page.$eval("#reach-banner", (el) => el.hidden), true, "no banner while the Mac answers");
    page.fake.offline = true;
    for (let i = 0; i < 12; i += 1) await swipe(page, i % 2 ? "like" : "dislike");
    await send(page);
    await page.waitForFunction(() => !document.querySelector("#reach-banner").hidden);
    assert.equal(await page.$eval("#reach-banner", (el) => el.textContent),
      "This phone cannot reach the Mac. 12 answers wait on this phone to send. "
      + "Open the Tailscale app on this phone and tap Connect, then come back to Sift.");
    assert.deepEqual(fake.sent(), [], "nothing reached the Mac");
    // The count follows the outbox while the banner shows.
    await swipe(page, "like");
    await page.waitForFunction(() => /13 answers wait/.test(document.querySelector("#reach-banner").textContent));
    await shot(page, "reach-banner");
    page.fake.offline = false;
    await page.clock.fastForward(60000);
    await page.waitForFunction(() => document.querySelector("#reach-banner").hidden);
    await settle(page, fake, 13);
    assert.equal(fake.sent().length, 13, "the answers it counted send as before");
    return page;
  },

  async reach_refused(browser) {
    // U1079: a Mac that answers with a refusal is reached: no banner, its own words.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    fake.refuseAll = 503;
    await page.click("#start-button");
    await page.waitForFunction(() => /Refused for the test \(503\)/.test(document.querySelector("#deck-error").textContent));
    assert.equal(await page.$eval("#reach-banner", (el) => el.hidden), true, "a 503 is not the banner");
    // No answer shows the banner; a refusal after it is an answer and takes it away.
    page.fake.offline = true;
    await page.evaluate(() => window.dispatchEvent(new Event("online")));
    await page.waitForFunction(() => !document.querySelector("#reach-banner").hidden);
    page.fake.offline = false;
    await page.clock.fastForward(16000);
    await page.waitForFunction(() => document.querySelector("#reach-banner").hidden);
    fake.refuseAll = 401;
    await page.reload();
    await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "pair"
      || document.querySelector("#app").dataset.screen === "start");
    if (await page.$eval("#app", (el) => el.dataset.screen) === "start") {
      await page.click("#start-button");
      await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "pair");
    }
    assert.equal(await page.$eval("#reach-banner", (el) => el.hidden), true, "a 401 is not the banner");
    return page;
  },

  async reach_nothing_unsent(browser) {
    // U1079: offline with nothing waiting, the banner says only that the Mac
    // cannot be reached and the step. Sift reads the Mac from Start on.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await packed(page, 40);
    page.fake.offline = true;
    await page.reload();
    await startDeck(page);
    await page.waitForFunction(() => !document.querySelector("#reach-banner").hidden);
    assert.equal(await page.$eval("#app", (el) => el.dataset.screen), "deck");
    assert.equal(await page.$eval("#reach-banner", (el) => el.textContent),
      "This phone cannot reach the Mac. Open the Tailscale app on this phone and tap Connect, then come back to Sift.");
    assert.equal(await page.$eval("#reach-banner", (el) => getComputedStyle(el).display), "block");
    // Tailscale back with nothing waiting to send: the Mac is asked again and the banner goes.
    page.fake.offline = false;
    await page.clock.fastForward(16000);
    await page.waitForFunction(() => document.querySelector("#reach-banner").hidden);
    // And coming back to the screen asks at once.
    page.fake.offline = true;
    await page.evaluate(() => window.dispatchEvent(new Event("online")));
    await page.waitForFunction(() => !document.querySelector("#reach-banner").hidden);
    page.fake.offline = false;
    await visibility(page, "hidden");
    await visibility(page, "visible");
    await page.waitForFunction(() => document.querySelector("#reach-banner").hidden);
    return page;
  },

  async mac_blockers(browser) {
    // U1080: every blocker the Mac reads live is named together; one alone keeps
    // its own words; none lifts a wait the list reads, and leaves a person's
    // wait in today's words; an older Mac with no list keeps the reason's line.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await packed(page, 40);
    const line = (text) => page.waitForFunction((t) => document.querySelector("#mac-status").textContent === t, text)
      .catch(async (error) => { throw new Error(`${error.message}: the line read "${await statusText(page)}"`); });
    const known = (code) => ({ code, known: true });
    fake.status = { reason: "backup_stale", waiting: 3, last_apply: null, applying: false,
      blockers: [known("rekordbox_open"), known("backup_stale")] };
    fake.approval = { waiting: false, digest: null, counts: { remove: 0, favourite: 0, genres: 0, vocals: 0 } };
    await swipe(page, "like");
    await send(page);
    await line("3 answers waiting until rekordbox is closed and a fresh backup");
    assert.equal(await page.$eval("#mac-status", (el) => el.dataset.waiting), "true");
    // Only the backup: today's words.
    fake.status = { ...fake.status, waiting: 1, blockers: [known("backup_stale")] };
    await swipe(page, "like");
    await send(page);
    await line("1 answer waiting for a fresh backup");
    // A check the Mac could not read is named, never read as clear.
    fake.status = { ...fake.status, reason: "none", waiting: 2, blockers: [{ code: "backup_stale", known: false }] };
    await swipe(page, "like");
    await send(page);
    await line("2 answers waiting until the Mac can read its backup ages");
    assert.equal(await page.$eval("#mac-status", (el) => el.dataset.waiting), "true", "a live blocker under reason none still waits");
    // Rekordbox open beside the volume away and its unread ages, in the Mac's order.
    fake.status = { ...fake.status, waiting: 2, blockers: [known("rekordbox_open"),
      { code: "backup_stale", known: false }, known("volume_away")] };
    await swipe(page, "like");
    await send(page);
    await line("2 answers waiting until rekordbox is closed, the Mac can read its backup ages and the library volume is back");
    // A code this phone does not know, alone or beside one it does, is never said as clear.
    fake.status = { ...fake.status, blockers: [known("lid_closed")] };
    await swipe(page, "like");
    await send(page);
    await line("2 answers waiting on the Mac");
    fake.status = { ...fake.status, waiting: 3, blockers: [known("rekordbox_open"), known("lid_closed")] };
    await swipe(page, "like");
    await send(page);
    await line("3 answers waiting on the Mac");
    // Rekordbox closed since the last run waited on it: lifted, and the next sync applies them.
    fake.status = { reason: "rekordbox_open", waiting: 2, last_apply: null, applying: false, blockers: [] };
    await swipe(page, "like");
    await send(page);
    await line("No longer held: 2 answers to apply at the next sync");
    // Nothing blocks, genres waiting on a person: the Approve, and nothing claimed to
    // block or to be clear, since a run may still refuse on what the list does not read.
    fake.status = { reason: "needs_person", waiting: 2, last_apply: null, applying: false, blockers: [] };
    fake.approval = { waiting: true, digest: "d1", counts: { remove: 0, favourite: 0, genres: 2, vocals: 0 } };
    await swipe(page, "like");
    await send(page);
    await page.waitForFunction(() => !document.querySelector("#approval").hidden);
    await line("2 answers waiting for your OK");
    // An older Mac sends no list: the reason's line, unchanged.
    fake.status = { reason: "rekordbox_open", waiting: 3, last_apply: null, applying: false };
    await swipe(page, "like");
    await send(page);
    await line("3 answers waiting until rekordbox is closed");
    await shot(page, "mac-blockers");
    return page;
  },

  async phone_landing(browser) {
    // U1187: a landing is shown only while the Mac offers it to this phone, its counts
    // and playlists, and one Approve landing sent with its run and digest, never alone.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await page.waitForFunction(() => !document.querySelector("#mac-status").hidden);
    assert.equal(await page.$eval("#landing", (el) => el.hidden), true, "an older Mac's 404 shows nothing");
    // Off for this phone: nothing of a landing.
    fake.landingReply = { enabled: false, waiting: false, run_id: null, digest: null, counts: null, playlists: [], note: "" };
    await packed(page, 40);
    await swipe(page, "like");
    await send(page);
    for (let tries = 0; tries < 100 && !fake.log.some((r) => r.path === "/api/v1/landing"); tries += 1) {
      await page.waitForTimeout(20);
    }
    assert.ok(fake.log.some((r) => r.path === "/api/v1/landing"), "the landing is read at a status read");
    await openStats(page);
    assert.equal(await page.$eval("#landing", (el) => el.hidden), true, "a phone it is off for is shown nothing");
    await closeStats(page);
    // On, one landing waits.
    fake.landingReply = { enabled: true, waiting: true, run_id: "land-run", digest: "L1",
      counts: { land: 12, set_aside: 1, present: 2 }, playlists: ["2026-12-01_fixture under INBOX (row 7)"], note: "" };
    await swipe(page, "like");
    await send(page);
    await page.waitForFunction(() => !document.querySelector("#landing").hidden);
    await openStats(page);
    assert.equal(await page.$eval("#landing-counts", (el) => el.textContent),
      "Landing waits: 12 tracks to land, 1 set aside, 2 already in the library; into 2026-12-01_fixture under INBOX (row 7)");
    assert.deepEqual(fake.lands, [], "nothing is approved without a tap");
    // The Mac's rules refuse: the reason stays in the card, and the landing is read again.
    fake.landReplies.push([409, "landing-waits", "rekordbox_open"]);
    await page.click("#land-button");
    // The reason shows first, and the landing again once it is read again (U1228).
    await page.waitForFunction(() => /^Landing not approved: refused: landing-waits$/.test(document.querySelector("#landing-note").textContent)
      && !document.querySelector("#landing").hidden);
    assert.deepEqual(fake.lands, [{ run_id: "land-run", digest: "L1" }]);
    assert.equal(await page.$eval("#landing", (el) => el.hidden), false, "still waiting, it is offered again");
    // Approved: landed, and nothing more is offered.
    fake.landingReply = { enabled: true, waiting: false, run_id: null, digest: null, counts: null, playlists: [], note: "" };
    await page.click("#land-button");
    await page.waitForFunction(() => document.querySelector("#landing-note").textContent === "Landing approved: landed on the Mac");
    assert.equal(await page.$eval("#landing", (el) => el.hidden), true);
    assert.equal(fake.lands.length, 2);
    // Another phone landed it first: said as landed, never as refused.
    fake.landingReply = { enabled: true, waiting: true, run_id: "land-run-2", digest: "L2",
      counts: { land: 1, set_aside: 0, present: 0 }, playlists: [], note: "" };
    await closeStats(page);
    await swipe(page, "like");
    await send(page);
    await page.waitForFunction(() => !document.querySelector("#landing").hidden);
    await openStats(page);
    assert.equal(await page.$eval("#landing-counts", (el) => el.textContent), "Landing waits: 1 track to land");
    fake.landReplies.push([409, "landing-nothing-waits", null, "Fixture Phone B"]);
    await page.click("#land-button");
    await page.waitForFunction(() => document.querySelector("#landing-note").textContent
      === "Already landed on the Mac, approved from Fixture Phone B");
    return page;
  },

  async phone_approval(browser) {
    // U1010: while answers wait for a person, the counts and one Approve, bound to
    // the digest the counts came with; a changed plan shows its new counts. Since
    // U1053 they are on the Stats sheet, by hand while Approve automatically is off.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await page.waitForFunction(() => !document.querySelector("#mac-status").hidden);
    assert.equal(await page.$eval("#approval", (el) => el.hidden), true);
    assert.ok(!fake.log.some((r) => r.path === "/api/v1/approval"), "nothing waits, so no counts are read");
    await packed(page, 40);
    fake.status = { reason: "needs_person", waiting: 2, last_apply: null, applying: false };
    fake.approval = { waiting: true, digest: "d1", counts: { remove: 2, favourite: 1, genres: 0, vocals: 1 } };
    await swipe(page, "dislike");
    await send(page);
    await page.waitForFunction(() => !document.querySelector("#approval").hidden);
    await deckShowsNoApproval(page, "with an Approve waiting by hand");
    assert.equal(await page.$eval("#stats-button", (el) => el.dataset.waiting), "true", "the dot says the Mac waits");
    await openStats(page);
    assert.equal(await page.$eval("#auto-approve", (el) => el.checked), false, "Approve automatically is off until turned on");
    assert.equal(await page.$eval("#approval-counts", (el) => el.textContent),
      "Ready to apply: 2 to delete, 1 favourite, 1 vocal tag");
    assert.equal(await page.$eval("#stats-mac", (el) => el.textContent), "2 answers waiting for your OK");
    await shot(page, "phone-approval");
    // The plan changed since: the Mac refuses, and the new counts are read.
    fake.approveReplies.push([409, "approval-stale"]);
    fake.approval = { waiting: true, digest: "d2", counts: { remove: 3, favourite: 1, genres: 2, vocals: 0 } };
    await page.click("#approve-button");
    await page.waitForFunction(() => document.querySelector("#approval-counts").textContent
      === "Ready to apply: 3 to delete, 1 favourite, 2 genres");
    assert.deepEqual(fake.approvals, [{ digest: "d1", by_hand: true }], "a tap says it is one (U1235)");
    // The Mac's rules refused: the status line says why, though the Mac's own status
    // reads a person is needed, until the next status read.
    fake.approveReplies.push([409, "approval-waits", "rekordbox_open"]);
    await page.click("#approve-button");
    await page.waitForFunction(() => document.querySelector("#mac-status").textContent
      === "2 answers waiting until rekordbox is closed" && document.querySelector("#approval").hidden);
    assert.match(await page.$eval("#approval-note", (el) => el.textContent), /^Not approved: refused: approval-waits, just now$/);
    // U1048: the deck shows no line now, so the refusal's wait is a dot on the Stats button.
    assert.equal(await page.$eval("#stats-button", (el) => el.dataset.waiting), "true", "a refused Approve's wait keeps the dot");
    // The next sync reads the status and the counts again.
    await closeStats(page);
    await swipe(page, "like");
    await send(page);
    await page.waitForFunction(() => !document.querySelector("#approval").hidden);
    assert.equal(await statusText(page), "2 answers waiting for your OK");
    await openStats(page);
    // Nothing left to apply by the time it ran is said so, never as applied.
    fake.approveReplies.push([204, null]);
    await page.click("#approve-button");
    await page.waitForFunction(() => document.querySelector("#toast").textContent === "Nothing to apply on the Mac.");
    // The status is read again after it and offers Approve afresh: the fake may change
    // only once that read is in, or it would take the button away (U1228).
    await page.waitForFunction(() => {
      const button = document.querySelector("#approve-button");
      return !document.querySelector("#approval").hidden && !button.hidden && !button.disabled;
    });
    // Approved: applied, and nothing more to approve.
    fake.status = { reason: "none", waiting: 0, applying: false, last_apply: {
      at: new Date(await page.evaluate(() => Date.now())).toISOString(), run_id: "r9",
      actor: "phone-0123456789ab", removed: 3, favourited: 1, genres: 2 } };
    fake.approval = { waiting: false, digest: null, counts: { remove: 0, favourite: 0, genres: 0, vocals: 0 } };
    await page.click("#approve-button");
    await page.waitForFunction(() => document.querySelector("#approval").hidden
      && /^Applied just now: 3 deleted, 1 favourited, 2 genres$/.test(document.querySelector("#mac-status").textContent));
    assert.equal(await page.$eval("#approval-note", (el) => el.textContent), "Approved: applied on the Mac, just now");
    assert.deepEqual(fake.approvals, ["d1", "d2", "d2", "d2"].map((digest) => ({ digest, by_hand: true })));
    assert.ok(fake.log.filter((r) => r.path === "/api/v1/approve").every((r) => r.method === "POST"));
    return page;
  },

  async status_notice(browser) {
    // U1033: the Mac's wait in plain words, singular and plural, and the line,
    // the counts and Approve on one card that fits a 320 wide phone in both themes.
    let last = null;
    for (const scheme of ["light", "dark"]) {
      const fake = new Fake();
      const page = await open(browser, fake, { origin: SECURE, width: 320, height: 568, scheme });
      await controlled(page);
      const now = await page.evaluate(() => Date.now());
      fake.status = { reason: "toString", waiting: 0, applying: false, last_apply: {
        at: new Date(now - 5 * 60 * 1000).toISOString(), run_id: "r1", actor: "app", removed: 0, favourited: 0, genres: 0, vocals: 1, energy: 2 } };
      await startDeck(page);
      await page.waitForFunction(() => document.querySelector("#mac-status").textContent === "Applied 5m ago: 1 vocals answer, 2 energy bands");
      // U1048: with no Approve offered, the line is read in the Stats sheet, not on the deck.
      assert.equal(await page.$eval("#notice", (el) => getComputedStyle(el).display), "none");
      assert.equal(await page.$eval("#stats-mac", (el) => el.textContent), "Applied 5m ago: 1 vocals answer, 2 energy bands");
      await packed(page, 40);
      fake.status = { reason: "backup_stale", waiting: 1, last_apply: null, applying: false };
      await swipe(page, "like");
      await send(page);
      await page.waitForFunction(() => document.querySelector("#mac-status").textContent === "1 answer waiting for a fresh backup");
      // A person is needed but no Approve is offered (the last run waited on
      // something else): no "your OK" is said.
      fake.status = { reason: "needs_person", waiting: 1, last_apply: null, applying: false };
      fake.approval = { waiting: false, digest: null, counts: { remove: 0, favourite: 0, genres: 0, vocals: 0 } };
      await swipe(page, "like");
      await send(page);
      await page.waitForFunction(() => document.querySelector("#mac-status").textContent === "1 answer waiting on the Mac");
      // Answers the next sync applies on its own.
      fake.status = { reason: "none", waiting: 3, last_apply: null, applying: false };
      await swipe(page, "like");
      await send(page);
      await page.waitForFunction(() => document.querySelector("#mac-status").textContent
        === "Nothing applied yet. 3 answers to apply at the next sync");
      fake.status = { reason: "needs_person", waiting: 1, last_apply: null, applying: false };
      fake.approval = { waiting: true, digest: "d1", counts: { remove: 3, favourite: 1, genres: 16, vocals: 20 } };
      await swipe(page, "like");
      await send(page);
      await page.waitForFunction(() => !document.querySelector("#approval").hidden);
      // U1053: the swipe screen shows none of it; the Stats sheet holds the line,
      // the counts and Approve, which fit a 320 wide phone.
      await deckShowsNoApproval(page, `at 320 in ${scheme}`);
      await openStats(page);
      await page.$eval("#approve-button", (el) => el.scrollIntoView({ block: "center" }));
      const report = await page.evaluate(() => {
        const box = (s) => document.querySelector(s).getBoundingClientRect();
        const inside = (r) => r.left >= -0.5 && r.right <= innerWidth + 0.5 && r.top >= -0.5 && r.bottom <= innerHeight + 0.5;
        return {
          status: document.querySelector("#stats-mac").textContent,
          counts: document.querySelector("#approval-counts").textContent,
          outside: ["#approval-counts", "#approve-button", "#auto-approve"].filter((p) => !inside(box(p))),
          sideBySide: box("#approve-button").left >= box("#approval-counts").right,
          cut: ["#approval-counts", "#approve-button"].filter((s) => {
            const el = document.querySelector(s);
            return el.scrollWidth > el.clientWidth + 0.5;
          }),
        };
      });
      assert.equal(report.status, "1 answer waiting for your OK");
      assert.equal(report.counts, "Ready to apply: 3 to delete, 1 favourite, 16 genres, 20 vocal tags");
      assert.deepEqual(report.cut, [], `nothing in the Approvals card is cut in ${scheme}`);
      assert.deepEqual(report.outside, [], `the Approvals card fits in ${scheme}`);
      assert.ok(report.sideBySide, `the counts and Approve share one row in ${scheme}`);
      await shot(page, `status-notice-320-${scheme}`);
      await closeStats(page);
      // The next read offers no Approve: "your OK" goes with it.
      fake.approval = { waiting: false, digest: null, counts: { remove: 0, favourite: 0, genres: 0, vocals: 0 } };
      await swipe(page, "like");
      await send(page);
      await page.waitForFunction(() => document.querySelector("#approval").hidden
        && document.querySelector("#mac-status").textContent === "1 answer waiting on the Mac");
      fake.status = { reason: "rekordbox_open", waiting: 1, last_apply: null, applying: false };
      await swipe(page, "like");
      await send(page);
      await page.waitForFunction(() => document.querySelector("#mac-status").textContent === "1 answer waiting until rekordbox is closed");
      fake.status = { reason: "needs_person", waiting: 1, last_apply: null, applying: false };
      fake.approval = { waiting: true, digest: "d2", counts: { remove: 1, favourite: 0, genres: 0, vocals: 0 } };
      await swipe(page, "like");
      await send(page);
      await page.waitForFunction(() => !document.querySelector("#approval").hidden);
      // The Mac refuses an Approve on a rule no OK lifts: "your OK" is no longer said.
      fake.approveReplies.push([409, "approval-waits", "needs_person"]);
      await openStats(page);
      await page.click("#approve-button");
      await page.waitForFunction(() => document.querySelector("#approval").hidden
        && document.querySelector("#mac-status").textContent === "1 answer waiting on the Mac");
      if (last) await last.close();
      last = page;
    }
    return last;
  },

  // U1053: Sift approves on its own, and the swipe screen shows only the music.

  async auto_approve(browser) {
    // Off for a phone that never set it; turned on in Stats, kept across a reload,
    // one Approve per digest with no tap; turned off, nothing is sent until a tap.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await packed(page, 40);
    fake.status = { reason: "needs_person", waiting: 1, last_apply: null, applying: false };
    fake.approval = { waiting: true, digest: "d1", counts: { remove: 1, favourite: 0, genres: 0, vocals: 0, energy: 23 } };
    await swipe(page, "dislike");
    await send(page);
    await page.waitForFunction(() => !document.querySelector("#approval").hidden);
    await page.waitForTimeout(200);
    assert.deepEqual(fake.approvals, [], "nothing is approved before the setting is turned on");
    await openStats(page);
    assert.equal(await page.$eval("#auto-approve", (el) => el.checked), false, "off for a phone that never set it");
    assert.equal(await page.$eval("#approve-button", (el) => el.hidden), false, "by hand, an Approve is offered");
    await page.click("#auto-approve");
    await page.waitForFunction(() => document.querySelector("#approval-note").textContent
      === "Approved automatically: applied on the Mac, just now");
    assert.deepEqual(fake.approvals, [{ digest: "d1" }], "one Approve, naming the digest read");
    assert.equal(await page.$eval("#approve-button", (el) => el.hidden), true, "no Approve to tap while it is on");
    // The same digest offered again, after a sync and after a reload: never approved twice here.
    await closeStats(page);
    await swipe(page, "like");
    await send(page);
    await page.waitForTimeout(300);
    assert.deepEqual(fake.approvals, [{ digest: "d1" }], "the same digest is not approved again");
    await deckShowsNoApproval(page, "approving automatically");
    await page.reload();
    await startDeck(page);
    await page.waitForFunction(() => !document.querySelector("#approval").hidden);
    await page.waitForTimeout(300);
    assert.deepEqual(fake.approvals, [{ digest: "d1" }], "nor after a reload");
    await openStats(page);
    assert.equal(await page.$eval("#auto-approve", (el) => el.checked), true, "the setting survives a reload");
    assert.equal(await page.$eval("#approval-note", (el) => el.textContent), "Approved automatically: applied on the Mac, just now",
      "the last outcome survives a reload");
    await closeStats(page);
    // A new plan: approved with no tap, and no toast on the swipe screen.
    fake.approval = { waiting: true, digest: "d2", counts: { remove: 0, favourite: 2, genres: 0, vocals: 0 } };
    await swipe(page, "favorite");
    await send(page);
    await page.waitForFunction(() => document.querySelectorAll("#toast:not([hidden])").length === 0);
    for (let i = 0; i < 50 && fake.approvals.length < 2; i += 1) await page.waitForTimeout(20);
    assert.ok(fake.approvals.some((a) => a.digest === "d2"), "a new digest is approved automatically");
    await page.waitForFunction(() => document.querySelector("#approval-note").textContent.startsWith("Approved automatically"));
    await page.waitForTimeout(300);
    assert.equal(await page.$eval("#toast", (el) => el.hidden), true, "no toast for an automatic Approve");
    await deckShowsNoApproval(page, "after an automatic Approve");
    const sent = fake.approvals.length;
    // Turned off: the counts and an Approve in Stats, and nothing sent until a tap.
    await openStats(page);
    await page.click("#auto-approve");
    await closeStats(page);
    fake.approval = { waiting: true, digest: "d3", counts: { remove: 2, favourite: 0, genres: 0, vocals: 0 } };
    await swipe(page, "dislike");
    await send(page);
    await page.waitForFunction(() => document.querySelector("#approval-counts").textContent === "Ready to apply: 2 to delete");
    await page.waitForTimeout(300);
    assert.equal(fake.approvals.length, sent, "off, nothing is sent");
    await openStats(page);
    assert.equal(await page.$eval("#auto-approve", (el) => el.checked), false);
    await page.click("#approve-button");
    for (let i = 0; i < 50 && fake.approvals.length === sent; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(fake.approvals.slice(sent), [{ digest: "d3", by_hand: true }], "a tap sends it");
    await shot(page, "auto-approve-stats");
    return page;
  },

  async auto_approve_refused(browser) {
    // Each refusal is shown in Stats in the Mac's words with the dot, and the digest
    // is not sent again until a later status read offers it.
    let last = null;
    for (const [code, error, reason] of [[409, "approval-waits", "rekordbox_open"], [409, "approval-waits", "backup_stale"],
      [409, "approval-stale", null]]) {
      const fake = new Fake();
      const page = await open(browser, fake, { origin: SECURE });
      await autoOn(page);
      await controlled(page);
      await startDeck(page);
      await packed(page, 40);
      fake.status = { reason: "needs_person", waiting: 1, last_apply: null, applying: false };
      fake.approval = { waiting: true, digest: "d1", counts: { remove: 1, favourite: 0, genres: 0, vocals: 0 } };
      fake.approveReplies.push([code, error, reason]);
      await swipe(page, "dislike");
      await send(page);
      for (let i = 0; i < 100 && !fake.approvals.length; i += 1) await page.waitForTimeout(20);
      await page.waitForFunction(() => /^Not approved: /.test(document.querySelector("#approval-note").textContent));
      await page.waitForTimeout(400);
      const label = reason || error;
      assert.deepEqual(fake.approvals, [{ digest: "d1" }], `sent once, not again, for ${label}`);
      assert.equal(await page.$eval("#stats-button", (el) => el.dataset.waiting), "true", `the dot stays for ${label}`);
      assert.equal(await page.$eval("#toast", (el) => el.hidden), true, `no toast for an automatic refusal, ${label}`);
      await deckShowsNoApproval(page, `refused for ${label}`);
      await openStats(page);
      assert.equal(await page.$eval("#approval-note", (el) => el.textContent), `Not approved: refused: ${error}, just now`,
        `the Mac's words for ${label}`);
      if (reason === "rekordbox_open") {
        assert.equal(await page.$eval("#stats-mac", (el) => el.textContent), "1 answer waiting until rekordbox is closed");
      }
      await shot(page, `auto-approve-refused-${label}`);
      await closeStats(page);
      // A later status read offers it again, and it goes once more.
      await swipe(page, "like");
      await send(page);
      for (let i = 0; i < 100 && fake.approvals.length < 2; i += 1) await page.waitForTimeout(20);
      assert.deepEqual(fake.approvals, [{ digest: "d1" }, { digest: "d1" }], `sent again from a later read for ${label}`);
      await page.waitForTimeout(300);
      assert.equal(fake.approvals.length, 2, `never in a loop for ${label}`);
      if (last) await last.close();
      last = page;
    }
    return last;
  },

  async auto_approve_never_removes(browser) {
    // A phone paired as never removes sends nothing for a plan that deletes, by hand
    // or on its own, and Stats says why; a plan with no removal it approves.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await autoOn(page);
    await controlled(page);
    await startDeck(page);
    await packed(page, 40);
    fake.status = { reason: "needs_person", waiting: 1, last_apply: null, applying: false };
    fake.approval = { waiting: true, digest: "d1", may_remove: false, counts: { remove: 2, favourite: 1, genres: 0, vocals: 0 } };
    await swipe(page, "favorite");
    await send(page);
    await page.waitForFunction(() => !document.querySelector("#approval").hidden);
    await page.waitForTimeout(300);
    assert.deepEqual(fake.approvals, [], "nothing sent for a plan that deletes");
    await deckShowsNoApproval(page, "never removes");
    await openStats(page);
    assert.equal(await page.$eval("#approval-note", (el) => el.textContent), "Not approved: this phone is paired as never "
      + "removes, and the plan deletes tracks. Approve from a phone that may delete, or at the Mac.");
    assert.equal(await page.$eval("#approve-button", (el) => el.hidden), true, "no Approve to tap");
    assert.notEqual(await page.$eval("#stats-mac", (el) => el.textContent), "1 answer waiting for your OK", "no OK is asked");
    // A read that does not say the phone may remove is read as never removes.
    await closeStats(page);
    fake.approval = { waiting: true, digest: "d0", may_remove: undefined, counts: { remove: 1, favourite: 0, genres: 0, vocals: 0 } };
    await swipe(page, "favorite");
    await send(page);
    await page.waitForFunction(() => document.querySelector("#approval-counts").textContent === "Ready to apply: 1 to delete");
    await page.waitForTimeout(300);
    assert.deepEqual(fake.approvals, [], "nothing sent when the Mac does not say the phone may remove");
    await openStats(page);
    // Off, still no Approve for it (R-2417).
    await page.click("#auto-approve");
    assert.equal(await page.$eval("#approve-button", (el) => el.hidden), true, "by hand, no Approve for a plan that deletes");
    await page.click("#auto-approve");
    await shot(page, "auto-approve-never-removes");
    await closeStats(page);
    // No removal in the plan: approved on its own.
    fake.approval = { waiting: true, digest: "d2", may_remove: false, counts: { remove: 0, favourite: 1, genres: 0, vocals: 0 } };
    await swipe(page, "favorite");
    await send(page);
    for (let i = 0; i < 100 && !fake.approvals.length; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(fake.approvals, [{ digest: "d2" }]);
    return page;
  },

  async auto_approve_over_limit(browser) {
    // U1235: a plan that removes more than the Mac applies unasked is sent on its own
    // once and refused, and Stats then offers one Approve to tap though automatic is on;
    // the tap says a person made it. A plan back within the limit goes on its own again.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await autoOn(page);
    await controlled(page);
    await startDeck(page);
    await packed(page, 40);
    const over = { remove: 73, limit: 50 };
    fake.status = { reason: "needs_person", waiting: 2, last_apply: null, applying: false, blockers: [], over_limit: over };
    fake.approval = { waiting: true, digest: "d1", over_limit: over, counts: { remove: 73, favourite: 0, genres: 0, vocals: 0 } };
    fake.approveReplies.push([409, "approval-over-limit"]);
    await swipe(page, "dislike");
    await send(page);
    for (let i = 0; i < 100 && !fake.approvals.length; i += 1) await page.waitForTimeout(20);
    await page.waitForFunction(() => !document.querySelector("#approve-button").hidden
      && !document.querySelector("#approve-button").disabled);
    await swipe(page, "like");
    await send(page);
    await page.waitForTimeout(400);
    assert.deepEqual(fake.approvals, [{ digest: "d1" }], "sent on its own once, never again while over the limit");
    await deckShowsNoApproval(page, "over the limit");
    await openStats(page);
    assert.equal(await page.$eval("#auto-approve", (el) => el.checked), true, "automatic stays on");
    assert.equal(await page.$eval("#stats-mac", (el) => el.textContent),
      "2 answers waiting for your OK: 73 to delete, over the Mac's limit of 50");
    await shot(page, "auto-approve-over-limit");
    await page.click("#approve-button");
    for (let i = 0; i < 100 && fake.approvals.length < 2; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(fake.approvals.slice(1), [{ digest: "d1", by_hand: true }], "the tap says a person made it");
    await closeStats(page);
    // The Mac could not count them: said so, never as none.
    fake.status = { ...fake.status, over_limit: { remove: null, limit: 50 } };
    fake.approval = { ...fake.approval, waiting: false, digest: null };
    await swipe(page, "like");
    await send(page);
    await page.waitForFunction(() => document.querySelector("#mac-status").textContent
      === "2 answers waiting on the Mac: the Mac could not count the deletes");
    // Within the limit: no tap needed.
    fake.status = { ...fake.status, over_limit: null };
    fake.approval = { waiting: true, digest: "d2", over_limit: null, counts: { remove: 50, favourite: 0, genres: 0, vocals: 0 } };
    await swipe(page, "like");
    await send(page);
    for (let i = 0; i < 100 && fake.approvals.length < 3; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(fake.approvals.slice(2), [{ digest: "d2" }]);
    return page;
  },

  async auto_approve_offline(browser) {
    // Offline nothing is sent and nothing shows; the Approve goes at the first read back online.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await autoOn(page);
    await controlled(page);
    await startDeck(page);
    await packed(page, 40);
    fake.status = { reason: "needs_person", waiting: 1, last_apply: null, applying: false };
    fake.approval = { waiting: true, digest: "d1", counts: { remove: 1, favourite: 0, genres: 0, vocals: 0 } };
    await offline(page, true);
    await swipe(page, "dislike");
    await send(page);
    await page.waitForTimeout(300);
    assert.deepEqual(fake.approvals, [], "offline, nothing is sent");
    await deckShowsNoApproval(page, "offline");
    await offline(page, false);
    for (let i = 0; i < 150 && !fake.approvals.length; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(fake.approvals, [{ digest: "d1" }], "sent at the first read back online");
    await deckShowsNoApproval(page, "back online");
    return page;
  },

  async auto_approve_closed_midflight(browser) {
    // Sift closed while the Mac runs an automatic Approve: the reply is never read,
    // so the reopened app sends it again rather than keeping it as sent for good.
    const fake = new Fake();
    let page = await open(browser, fake, { origin: SECURE });
    await autoOn(page);
    await controlled(page);
    await startDeck(page);
    await packed(page, 40);
    fake.status = { reason: "needs_person", waiting: 1, last_apply: null, applying: false };
    fake.approval = { waiting: true, digest: "d1", counts: { remove: 1, favourite: 0, genres: 0, vocals: 0 } };
    const answer = fake.handle.bind(fake);
    let hang = true;
    fake.handle = async (route) => {
      if (hang && new URL(route.request().url()).pathname === "/api/v1/approve") {
        fake.approvals.push(route.request().postDataJSON());
        return undefined; // the Mac has not answered when the app is closed
      }
      return answer(route);
    };
    await swipe(page, "dislike");
    await send(page);
    for (let i = 0; i < 100 && !fake.approvals.length; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(fake.approvals, [{ digest: "d1" }]);
    const context = page.context();
    await page.close({ runBeforeUnload: false });
    hang = false;
    // The Mac refused it while Sift was closed, and still offers d1. Reopen.
    fake.approveReplies.push([409, "approval-waits", "backup_stale"]);
    page = await context.newPage();
    page.setDefaultTimeout(8000);
    page.fake = fake;
    page.errors = [];
    page.on("pageerror", (error) => page.errors.push(String(error)));
    await page.clock.install();
    await page.goto(`${SECURE}/`);
    await startDeck(page);
    for (let i = 0; i < 100 && fake.approvals.length < 2; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(fake.approvals, [{ digest: "d1" }, { digest: "d1" }], "sent again at the first read after the reopen");
    await page.waitForFunction(() => /^Not approved: /.test(document.querySelector("#approval-note").textContent));
    return page;
  },

  async auto_approve_overlapping_reads(browser) {
    // Two status reads in flight, the earlier answered later, the Mac refusing a
    // changed plan: one Approve, never one per read.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await autoOn(page);
    await controlled(page);
    await startDeck(page);
    await packed(page, 40);
    fake.status = { reason: "needs_person", waiting: 1, last_apply: null, applying: false };
    fake.approval = { waiting: true, digest: "d1", counts: { remove: 1, favourite: 0, genres: 0, vocals: 0 } };
    const answer = fake.handle.bind(fake);
    const delays = [600, 50];
    fake.handle = async (route) => {
      if (new URL(route.request().url()).pathname === "/api/v1/approval" && delays.length) {
        await new Promise((resolve) => setTimeout(resolve, delays.shift()));
      }
      return answer(route);
    };
    fake.approveReplies.push([409, "approval-stale"], [409, "approval-stale"], [409, "approval-stale"]);
    await page.evaluate(() => window.dispatchEvent(new Event("online")));
    await page.waitForTimeout(20);
    await page.evaluate(() => window.dispatchEvent(new Event("online")));
    await page.waitForTimeout(1500);
    assert.deepEqual(fake.approvals, [{ digest: "d1" }], "one Approve for the digest, whatever order the reads land in");
    return page;
  },

  async cover_size(browser) {
    // The cover takes the room the notice gave back: as wide as the deck at 390 by
    // 844 with counts waiting, the gaps and the waveform giving way first on a
    // shorter frame, and every answer and button on screen at 390 by 664.
    const cases = [
      { label: "390x844", width: 390, height: 844, full: true },
      { label: "home-screen-393x852", width: 393, height: 793, standalone: "ios", screenHeight: 852, insetTop: 59 },
      { label: "390x664", width: 390, height: 664 },
    ];
    let last = null;
    for (const one of cases) {
      const fake = new Fake();
      const page = await open(browser, fake, { origin: SECURE, width: one.width, height: one.height,
        standalone: one.standalone, screenHeight: one.screenHeight, insetTop: one.insetTop ?? null });
      await controlled(page);
      await startDeck(page);
      await packed(page, 40);
      fake.status = { reason: "needs_person", waiting: 2, last_apply: null, applying: false };
      fake.approval = { waiting: true, digest: "d1", counts: { remove: 2, favourite: 0, genres: 0, vocals: 0, energy: 23 } };
      await swipe(page, "like");
      await send(page);
      await page.waitForFunction(() => !document.querySelector("#approval").hidden);
      await page.waitForTimeout(400);
      await deckShowsNoApproval(page, one.label);
      const report = await page.evaluate(() => {
        const box = (s) => document.querySelector(s).getBoundingClientRect();
        // The frame, which an iPhone's Home Screen app makes taller than the viewport it reports (U1032).
        const bottom = Math.max(innerHeight, box("#app").bottom);
        const inside = (r) => r.left >= -0.5 && r.right <= innerWidth + 0.5 && r.top >= -0.5 && r.bottom <= bottom + 0.5;
        const parts = ["#card", "#vocals-yes", "#vocals-no", "#energy-low", "#energy-medium", "#energy-high",
          "#genre-verify", "#genre-change",
          '.act[data-kind="like"]', '.act[data-kind="dislike"]', '.act[data-kind="skip"]', '.act[data-kind="favorite"]'];
        const deck = document.querySelector("#screen-deck");
        const style = getComputedStyle(deck);
        return {
          content: box("#stage").width,
          card: box("#card").width,
          cover: box("#card .cover-wrap").width,
          cardOverWave: box("#card").bottom - box("#wave").top,
          cardOverJudge: box("#card").bottom - box("#judge").top,
          wave: box("#wave").height,
          gap: parseFloat(style.rowGap),
          outside: parts.filter((p) => !inside(box(p))),
          scroll: document.scrollingElement.scrollHeight - bottom,
        };
      });
      console.log(`  ${one.label}: card ${report.card.toFixed(1)} of ${report.content}, wave ${report.wave.toFixed(1)}, gap ${report.gap.toFixed(1)}`);
      assert.deepEqual(report.outside, [], `every answer and button on screen at ${one.label}`);
      assert.ok(report.scroll <= 0, `no scrolling at ${one.label}`);
      assert.ok(report.cardOverWave <= 0.5 && report.cardOverJudge <= 0.5, `the card covers nothing at ${one.label}`);
      if (one.full) {
        assert.ok(report.content - report.card <= 3, `the card is as wide as the deck at ${one.label}, ${report.card} of ${report.content}`);
      } else {
        // The cover gives way only once the gaps and the waveform are at their floors.
        assert.ok(report.wave <= 30.5 && report.gap <= 12.5, `the gaps and the waveform gave way first at ${one.label}`);
      }
      await shot(page, `cover-${one.label}`);
      if (last) await last.close();
      last = page;
    }
    return last;
  },

  // U996: the pack the phone carries, offline, and the read back that drops a clip.

  async installable(browser) {
    // A manifest, its icons and a service worker that keeps the app's own files.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    const manifest = await page.evaluate(async () => {
      const link = document.querySelector('link[rel="manifest"]');
      return (await fetch(link.href)).json();
    });
    assert.equal(manifest.display, "standalone");
    assert.deepEqual(manifest.icons.map((icon) => icon.sizes).sort(), ["180x180", "512x512"]);
    assert.equal(await page.$eval('link[rel="apple-touch-icon"]', (l) => l.getAttribute("href")), "icon-180.png");
    const cached = await page.evaluate(async () => {
      const keys = [];
      for (const name of await caches.keys()) keys.push(...(await (await caches.open(name)).keys()).map((r) => new URL(r.url).pathname));
      return keys.sort();
    });
    for (const file of ["/", "/app.js", "/pack.js", "/manifest.webmanifest", "/icon-180.png"]) {
      assert.ok(cached.includes(file), `${file} is kept for offline`);
    }
    assert.ok(!cached.some((p) => p.startsWith("/api/")), "no route of the Mac's is kept by the worker");
    return page;
  },

  // U1028: the clip as a waveform with a playhead, and a tap or drag on it seeks.

  async waveform_draws(browser) {
    // A clip with sound draws bars of its peaks, louder toward its end.
    const fake = new Fake({ tone: true });
    const page = await open(browser, fake, { scheme: "dark" });
    await startDeck(page);
    await waveState(page, "ready");
    const bars = await barHeights(page);
    assert.ok(bars.length > 20, "the strip draws its bars");
    assert.ok(bars.at(-1) > bars[2] * 2, "the bars follow the clip's peaks, quiet at its start and loud at its end");
    assert.equal(await page.$eval("#wave", (el) => el.closest("#card")), null, "the strip is outside the card");
    assert.equal(await page.$eval("#wave", (el) => el.getAttribute("role")), "slider");
    await shot(page, "waveform-dark");
    assert.deepEqual(page.errors, []);
    return page;
  },

  async waveform_seeks(browser) {
    // A tap at three quarters moves playback there; a drag scrubs and seeks on
    // release, and never answers the card; the arrow keys step five seconds.
    const fake = new Fake({ tone: true });
    const page = await open(browser, fake);
    const first = await startDeck(page);
    await waveState(page, "ready");
    await page.waitForFunction(() => document.querySelector("#clip").duration > 0);
    const duration = await page.$eval("#clip", (a) => a.duration);
    const box = await page.locator("#wave").boundingBox();
    await page.mouse.click(box.x + box.width * 0.75, box.y + box.height / 2);
    let at = await page.$eval("#clip", (a) => a.currentTime);
    assert.ok(Math.abs(at - duration * 0.75) < duration * 0.06, `a tap seeks to three quarters, not ${at} of ${duration}`);
    await page.mouse.move(box.x + box.width * 0.9, box.y + box.height / 2);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width * 0.2, box.y + box.height / 2, { steps: 8 });
    await page.mouse.move(box.x - 60, box.y + box.height / 2, { steps: 4 });
    await page.mouse.up();
    at = await page.$eval("#clip", (a) => a.currentTime);
    assert.ok(at < duration * 0.06, `a drag past the start seeks to the start, not ${at}`);
    assert.equal(await shownId(page), first, "a drag on the strip never answers the card");
    assert.deepEqual(await outbox(page), [], "nothing is answered");
    // A tap gives the strip the focus, so the arrows step five seconds after it.
    await page.mouse.click(box.x + 2, box.y + box.height / 2);
    await page.keyboard.press("ArrowRight");
    at = await page.$eval("#clip", (a) => a.currentTime);
    assert.ok(at >= 4.5 && at <= 5.6, `the right arrow steps five seconds, not ${at}`);
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowLeft");
    at = await page.$eval("#clip", (a) => a.currentTime);
    assert.ok(at >= 4.5 && at <= 5.6, `the left arrow steps back five seconds, not ${at}`);
    await page.$eval("#clip", (a) => a.pause());
    await page.$eval("#clip", (a) => { a.currentTime = 9; });
    await page.waitForFunction(() => document.querySelector(".wave-elapsed").textContent === "0:09");
    assert.equal(await page.$eval(".wave-left", (el) => el.textContent), "-0:03", "the time left reads on the right");
    assert.equal(await page.$eval("#wave", (el) => el.getAttribute("aria-valuenow")), "9");
    assert.equal(await page.$eval("#wave", (el) => getComputedStyle(el).touchAction), "none", "a drag on a phone seeks, never scrolls");
    assert.equal(await page.$eval("#wave", (el) => el.getAttribute("aria-valuemax")), String(Math.round(duration)));
    assert.deepEqual(page.errors, []);
    return page;
  },

  async mixed_clip_lengths(browser) {
    // U1049: a deck holding clips cut at the old length and at the new plays,
    // seeks and draws each to its own length, never a fixed one.
    const fake = new Fake({ tone: true, toneSeconds: (n) => (n % 2 ? 12 : 20) });
    const page = await open(browser, fake);
    for (const want of [12, 20]) {
      if (want === 12) await startDeck(page);
      await waveState(page, "ready");
      await page.waitForFunction((w) => Math.abs(document.querySelector("#clip").duration - w) < 0.5, want);
      assert.equal(await page.$eval("#wave", (el) => el.getAttribute("aria-valuemax")), String(want));
      const box = await page.locator("#wave").boundingBox();
      await page.mouse.click(box.x + box.width * 0.75, box.y + box.height / 2);
      const at = await page.$eval("#clip", (a) => a.currentTime);
      assert.ok(Math.abs(at - want * 0.75) < want * 0.06, `a tap seeks to three quarters of ${want}, not ${at}`);
      assert.ok((await barHeights(page)).length > 20, "the strip draws its bars");
      if (want === 12) await swipe(page, "skip");
    }
    return page;
  },

  async waveform_playhead(browser) {
    // The playhead follows playback, a frame at a time, while the clip plays.
    const fake = new Fake({ tone: true });
    const page = await open(browser, fake);
    await startDeck(page);
    await waveState(page, "ready");
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    const before = await playhead(page);
    await page.waitForFunction(() => document.querySelector("#clip").currentTime > 1.2, null, { timeout: 6000 });
    await page.clock.runFor(100);
    const after = await playhead(page);
    assert.ok(after > before + 3, `the playhead moves with playback, from ${before} to ${after}`);
    const shades = await page.evaluate(() => {
      // The bar's middle, a little above the floor: solid once played, faint ahead.
      const canvas = document.querySelector("#wave canvas");
      const y = Math.round(canvas.height * 0.6);
      const alpha = (x) => canvas.getContext("2d").getImageData(x, y, 1, 1).data[3];
      return [alpha(Math.round(canvas.width * 0.03)), alpha(canvas.width - 3)];
    });
    assert.ok(shades[0] > 200 && shades[1] < 120, `the part played is drawn solid and the rest faint, not ${shades}`);
    await shot(page, "waveform");
    assert.deepEqual(page.errors, []);
    return page;
  },

  async waveform_offline(browser) {
    // Offline, from the pack, the strip still reads its peaks and draws.
    const fake = new Fake({ tone: true });
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await packed(page, 6);
    await offline(page, true);
    await page.reload();
    await startDeck(page);
    await waveState(page, "ready");
    const bars = await barHeights(page);
    assert.ok(bars.at(-1) > bars[2] * 2, "the bars are the clip's peaks with no connection");
    assert.deepEqual(page.errors, []);
    return page;
  },

  async waveform_undecodable(browser) {
    // A clip the decoder refuses gets flat bars, and the strip still seeks.
    const fake = new Fake({ tone: true });
    const page = await open(browser, fake);
    await page.addInitScript(() => {
      OfflineAudioContext.prototype.decodeAudioData = () => Promise.reject(new DOMException("no", "EncodingError"));
    });
    await page.reload();
    await startDeck(page);
    await waveState(page, "flat");
    // The first bar sits under the playhead at the start, so it is left out.
    const bars = (await barHeights(page)).slice(2);
    assert.ok(bars[0] > 0 && Math.max(...bars) - Math.min(...bars) <= 1, "the bars are flat");
    await page.waitForFunction(() => document.querySelector("#clip").duration > 0);
    const duration = await page.$eval("#clip", (a) => a.duration);
    const box = await page.locator("#wave").boundingBox();
    await page.mouse.click(box.x + box.width * 0.5, box.y + box.height / 2);
    const at = await page.$eval("#clip", (a) => a.currentTime);
    assert.ok(Math.abs(at - duration * 0.5) < duration * 0.06, `the flat strip still seeks, to ${at} of ${duration}`);
    assert.deepEqual(page.errors, []);
    return page;
  },

  async offline_swipes(browser) {
    // With no connection the app opens, plays from the pack and takes answers,
    // and closing and opening it again keeps every answer, each still undoable.
    const fake = new Fake();
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await packed(page, 40);
    await offline(page, true);
    await page.reload();
    await startDeck(page);
    const audio = await page.$eval("#clip", (a) => [a.dataset.id, a.src]);
    assert.equal(audio[0], await shownId(page));
    assert.ok(audio[1].startsWith("blob:"), "the clip plays from the pack");
    const given = [];
    for (const kind of ["like", "dislike", "skip"]) given.push(await swipe(page, kind));
    await send(page);
    await page.waitForTimeout(200);
    assert.deepEqual(fake.sent(), [], "nothing is sent with no connection");
    let held = await outbox(page);
    assert.ok(held.length === 3 && held.every((one) => !one.sent), "each answer given offline is still the phone's");
    await page.click("#history-button");
    await page.click("#history-list .undo >> nth=0");
    await page.click("#screen-history [data-close]");
    held = await outbox(page);
    assert.equal(held.length, 2, "an answer queued offline is undone");
    const undone = given.find((id) => !held.some((one) => one.answer.content_id === id));
    assert.equal((await packRows(page)).find((r) => r.content_id === undone).answer, "",
      "the undone track is back in the deck");
    // Closed and opened again, still offline: the queue is as it was left.
    await page.reload();
    await startDeck(page);
    assert.deepEqual((await outbox(page)).map((one) => one.answer.id), held.map((one) => one.answer.id),
      "the queue survives the app closing");
    return page;
  },

  async back_online(browser) {
    // Back online the queue is sent once; the clips answered leave the phone
    // only once read back, and the unanswered ones stay.
    const fake = new Fake({ total: 20 });
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await packed(page, 20);
    await offline(page, true);
    const given = [];
    for (const kind of ["like", "favorite", "skip"]) given.push(await swipe(page, kind));
    await send(page);
    let rows = await packRows(page);
    assert.deepEqual(rows.filter((r) => r.answer).map((r) => r.content_id).sort(), given.slice().sort(),
      "an answered clip waits on the phone until the Mac reads it back");
    await offline(page, false);
    await settle(page, fake, 3);
    for (let i = 0; i < 100 && (await packRows(page)).length > 17; i += 1) await page.waitForTimeout(25);
    rows = await packRows(page);
    assert.equal(fake.sent().length, 3, "each answer is sent once");
    assert.deepEqual(fake.recorded.map((r) => r.content_id).sort(), given.slice().sort());
    assert.ok(given.every((id) => !rows.some((r) => r.content_id === id)), "the answered clips are gone");
    assert.equal(rows.length, 17, "the unanswered clips stay");
    assert.deepEqual(await outbox(page), []);
    return page;
  },

  async lost_reply(browser) {
    // A send whose reply never arrives keeps the clip, and the same answer is
    // sent again, recorded once.
    const fake = new Fake({ total: 12, loseReplies: 1 });
    const page = await open(browser, fake, { origin: SECURE });
    await startDeck(page);
    await packed(page, 12);
    const id = await swipe(page, "dislike");
    await send(page);
    await settle(page, fake, 1);
    await page.waitForTimeout(100);
    assert.equal(fake.recorded.length, 1, "the Mac recorded it, though its reply was lost");
    assert.ok((await packRows(page)).some((r) => r.content_id === id), "no read back, so the clip stays");
    await page.clock.fastForward(6000);
    await settle(page, fake, 2);
    for (let i = 0; i < 100 && (await packRows(page)).some((r) => r.content_id === id); i += 1) await page.waitForTimeout(25);
    const sent = fake.sent();
    assert.equal(sent.length, 2);
    assert.equal(sent[0].id, sent[1].id, "sent again with the same id");
    assert.equal(fake.recorded.length, 1, "never a double record");
    assert.ok(!(await packRows(page)).some((r) => r.content_id === id), "the read back dropped the clip");
    return page;
  },

  async rapid_swipes(browser) {
    // Quick drags while the pack of 100 fills, with clips the size the Mac cuts:
    // a track swiped never comes back to the deck while its mark is written.
    const fake = new Fake({ total: 400, clipBytes: 360000 });
    const page = await open(browser, fake, { origin: SECURE });
    await startDeck(page);
    const shown = [];
    for (let i = 0; i < 40; i += 1) {
      const before = await shownId(page);
      if (!before) { await page.waitForTimeout(50); continue; }
      shown.push(before);
      const box = await page.locator("#card").boundingBox();
      const x = box.x + box.width / 2;
      const y = box.y + box.height / 2;
      await page.mouse.move(x, y);
      await page.mouse.down();
      for (let k = 1; k <= 4; k += 1) await page.mouse.move(x + 60 * k, y);
      await page.mouse.up();
      await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, before);
    }
    const answered = (await outbox(page)).map((one) => one.answer.content_id);
    assert.equal(new Set(answered).size, answered.length, `no track is answered twice: ${answered}`);
    assert.equal(new Set(shown).size, shown.length, `no track is shown twice: ${shown}`);
    return page;
  },

  async storage_refused(browser) {
    // The browser refuses the space for more than eight tracks: the pack holds
    // what it could and stops dealing, the deck plays on, and History says so.
    const fake = new Fake({ total: 40 });
    const page = await open(browser, fake, { origin: SECURE, quota: 8 });
    await startDeck(page);
    await packed(page, 8);
    await page.waitForTimeout(300);
    const deals = fake.log.filter((r) => r.path === "/api/v1/deal").length;
    for (let i = 0; i < 3; i += 1) await swipe(page, "skip");
    await page.waitForTimeout(800);
    assert.equal((await packRows(page)).length, 8, "the pack holds no more than the space it was given");
    assert.equal(fake.log.filter((r) => r.path === "/api/v1/deal").length, deals, "no deal it could not store");
    await page.click("#history-button");
    await page.waitForFunction(() => /refused more space, so the pack holds 8/.test(document.querySelector("#storage-note").textContent));
    return page;
  },

  async cleared_pack(browser) {
    // The system clears the clips while answers wait: no answer is lost, and the
    // pack is dealt again.
    const fake = new Fake({ total: 30 });
    const page = await open(browser, fake, { origin: SECURE, packSize: 10 });
    await controlled(page);
    await startDeck(page);
    await packed(page, 10);
    await offline(page, true);
    const given = [];
    for (const kind of ["like", "dislike", "skip", "favorite"]) given.push(await swipe(page, kind));
    await page.evaluate(() => new Promise((resolve, reject) => {
      const request = indexedDB.deleteDatabase("swipe-pack");
      request.onsuccess = resolve; request.onerror = reject;
    }));
    await page.reload();
    assert.equal((await outbox(page)).length, 4, "the queue is apart from the clips");
    await offline(page, false);
    await startDeck(page);
    await send(page);
    await settle(page, fake, 4);
    assert.deepEqual(fake.recorded.map((r) => r.content_id).sort(), given.slice().sort(), "every answer reached the Mac");
    await packed(page, 10);
    return page;
  },

  async two_phones(browser) {
    // Two phones on one library, each with its own pack and its own answers.
    const fake = new Fake({ total: 40 });
    const one = await open(browser, fake, { origin: SECURE, packSize: 12 });
    const two = await open(browser, fake, { origin: SECURE, packSize: 12, phone: "phone-2" });
    await startDeck(one);
    await packed(one, 12);
    await startDeck(two);
    await packed(two, 12);
    const ids = async (page) => (await packRows(page)).map((r) => r.content_id);
    const [first, second] = [await ids(one), await ids(two)];
    assert.ok(!first.some((id) => second.includes(id)), "each phone carries its own pack");
    const a = await swipe(one, "like");
    const b = await swipe(two, "dislike");
    await send(one);
    await send(two);
    await settle(one, fake, 2);
    for (let i = 0; i < 100 && ((await ids(one)).includes(a) || (await ids(two)).includes(b)); i += 1) await one.waitForTimeout(25);
    assert.deepEqual(fake.recorded.map((r) => [r.phone, r.content_id]).sort(), [["phone-1", a], ["phone-2", b]].sort());
    assert.ok(!(await ids(one)).includes(a) && !(await ids(two)).includes(b), "each read back drops its own clip");
    assert.ok(!(await ids(two)).includes(a) && !(await ids(one)).includes(b), "neither phone carries the other's");
    await two.close();
    return one;
  },

  async several_phones(browser) {
    // U1058: two phones on one library, each in its own browser context against one Mac.
    // Each phone's Stats shows its own share beside all phones'; when both approve one plan
    // at once, the Mac applies it once and the other phone says which phone applied it,
    // never that it was not approved; a phone whose share is everyone's shows no second line.
    const fake = new Fake({ total: 40 });
    const one = await open(browser, fake, { origin: SECURE, packSize: 12 });
    const two = await open(browser, fake, { origin: SECURE, packSize: 12, phone: "phone-2" });
    await autoOn(one);
    await autoOn(two);
    await startDeck(one);
    await packed(one, 12);
    await startDeck(two);
    await packed(two, 12);
    const ids = async (page) => (await packRows(page)).map((r) => r.content_id);
    const [first, second] = [await ids(one), await ids(two)];
    assert.ok(!first.some((id) => second.includes(id)), "each phone is dealt its own tracks");
    fake.shares = {
      "phone-1": { phone: { waiting: 1, applied: 3, held: 11 }, phones: { waiting: 2, applied: 5, held: 22 } },
      "phone-2": { phone: { waiting: 1, applied: 2, held: 11 }, phones: { waiting: 2, applied: 5, held: 22 } },
    };
    fake.status = { reason: "needs_person", waiting: 1, last_apply: null, applying: false };
    fake.approval = { waiting: true, digest: "d1", counts: { remove: 2, favourite: 0, genres: 0, vocals: 0, energy: 0 } };
    fake.approveReplies = [[200, null], [409, "approval-nothing-waits", null, "First phone"]];
    await swipe(one, "dislike");
    await swipe(two, "dislike");
    await send(one);
    await send(two);
    for (let i = 0; i < 200 && fake.approvals.length < 2; i += 1) await one.waitForTimeout(20);
    assert.equal(fake.approvals.length, 2, "both phones approve the digest they were shown");
    assert.deepEqual(fake.approvals.map((a) => a.digest), ["d1", "d1"]);
    const note = async (page) => {
      await page.waitForFunction(() => document.querySelector("#approval-note").textContent !== "");
      return page.$eval("#approval-note", (el) => el.textContent);
    };
    for (const page of [one, two]) await openStats(page);
    const notes = [await note(one), await note(two)].sort();
    assert.deepEqual(notes, [
      "Already applied on the Mac, approved from First phone, just now",
      "Approved automatically: applied on the Mac, just now",
    ], "one applied, the other says who applied it");
    assert.ok(!notes.some((said) => said.startsWith("Not approved")), "never said as refused");
    await one.waitForFunction(() => !document.querySelector("#stats-shares").hidden);
    assert.equal(await one.$eval("#stats-shares", (el) => el.textContent),
      "All phones: 2 waiting, 5 applied, 22 held. This phone: 1 waiting, 3 applied, 11 held.");
    await two.waitForFunction(() => !document.querySelector("#stats-shares").hidden);
    assert.equal(await two.$eval("#stats-shares", (el) => el.textContent),
      "All phones: 2 waiting, 5 applied, 22 held. This phone: 1 waiting, 2 applied, 11 held.");
    // A phone whose share is all of it: the line would only repeat the Mac's, so it is not shown.
    fake.shares["phone-1"] = { phone: { waiting: 0, applied: 5, held: 11 }, phones: { waiting: 0, applied: 5, held: 11 } };
    fake.status = { reason: "none", waiting: 0, last_apply: null, applying: false };
    await closeStats(one);
    await swipe(one, "like");
    await send(one);
    await openStats(one);
    await one.waitForFunction(() => document.querySelector("#stats-shares").hidden);
    await two.close();
    return one;
  },

  async refills_ahead(browser) {
    // Past the first deal, more are fetched before the loaded ones run out.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 6);
    const seen = new Set([await shownId(page)]);
    for (let i = 0; i < 14; i += 1) {
      await page.waitForTimeout(250);
      const before = await shownId(page);
      const t0 = Date.now();
      await page.click('.act[data-kind="skip"]');
      await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, before);
      assert.ok(Date.now() - t0 < 1000, `card ${i + 2} came from memory, not from a deal made once the deck ran dry`);
      assert.equal(await page.$eval("#app", (el) => el.dataset.deck), "card", `card ${i + 2} was ready`);
      const id = await shownId(page);
      assert.ok(!seen.has(id), `track ${id} is never shown twice`);
      seen.add(id);
    }
    assert.ok(fake.log.filter((r) => r.path === "/api/v1/deal").length >= 3, "the deck was dealt again");
    return page;
  },

  async three_wait_ahead(browser) {
    // Right after every swipe, before any refill could land, at least three
    // loaded tracks still wait behind the card shown.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 6);
    let shown = 1;
    let fewest = Infinity;
    for (let i = 0; i < 12; i += 1) {
      await page.waitForTimeout(450);
      const before = await shownId(page);
      await page.click('.act[data-kind="skip"]');
      await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, before);
      shown += 1;
      fewest = Math.min(fewest, fake.log.filter((r) => r.path.includes("/clip/")).length - shown);
    }
    assert.ok(fewest >= 3, `at fewest ${fewest} tracks waited ahead`);
    return page;
  },

  async refuses_other_addresses(browser) {
    // A clip or cover address off the Mac's own routes is never fetched, and
    // a track whose clip is refused is never shown.
    const fake = new Fake({ address: (n) => (n === 2 ? { clip: "https://elsewhere.example/clip" }
      : n === 3 ? { cover: "//elsewhere.example/cover.png" } : n === 4 ? { clip: "/api/v1/../../etc/clip" } : {}) });
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 4);
    const shown = [await shownId(page)];
    for (let i = 0; i < 3; i += 1) shown.push(await swipe(page, "skip"));
    assert.ok(!shown.includes("2") && !shown.includes("4"), `a refused clip is never shown, saw ${shown}`);
    assert.ok(shown.includes("3"), "a refused cover leaves the track with its own fallback");
    assert.deepEqual(fake.outside || [], []);
    const own = /^\/(?:$|[\w.-]+\.(?:html|js|css|webmanifest|png)$|api\/v1\/)/;
    assert.deepEqual(fake.paths.filter((p) => !own.test(p)), [], "no request off the app's files and routes");
    return page;
  },

  async refused_batch(browser) {
    // One answer the Mac refuses never holds back the others.
    const fake = new Fake({ refuse: "Minimal" });
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 5);
    await page.click("#genre-change");
    await page.waitForSelector("#genre-list button");
    await page.click('#genre-list button:has-text("Minimal")');
    const swiped = [];
    for (const kind of ["like", "skip", "dislike"]) swiped.push(await swipe(page, kind));
    await send(page);
    for (let i = 0; i < 200 && fake.recorded.length < 3; i += 1) await page.waitForTimeout(25);
    assert.deepEqual(fake.recorded.map((r) => r.content_id).sort(), swiped.slice().sort(), "every swipe reached the Mac");
    const refusalsThen = fake.refusals;
    await page.clock.fastForward(30000);
    await page.waitForTimeout(200);
    assert.equal(fake.refusals, refusalsThen, "the refused answer is not sent again");
    await page.click("#history-button");
    await page.waitForFunction(() => /refused by the Mac/.test(document.querySelector("#history-list").textContent));
    assert.equal(await page.$eval("#pending-count", (b) => b.textContent), "1");
    await page.click("#history-list .undo:has-text(\"Remove\")");
    assert.deepEqual(await outbox(page), []);
    // After a reload nothing is left to send.
    await page.reload();
    await page.waitForTimeout(200);
    assert.deepEqual(await outbox(page), []);
    return page;
  },

  async undo_clears_the_card(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    const id = await startDeck(page);
    await page.click("#vocals-yes");
    await page.click("#genre-verify");
    await page.click("#history-button");
    await page.waitForSelector("#history-list .undo");
    while (await page.$("#history-list .undo")) await page.click("#history-list .undo >> nth=0");
    await page.click("#screen-history [data-close]");
    assert.equal(await shownId(page), id);
    assert.deepEqual(await outbox(page), []);
    const marks = await page.evaluate(() => [
      document.querySelector("#vocals-yes").classList.contains("chosen"),
      document.querySelector("#genre-verify").classList.contains("chosen"),
    ]);
    assert.deepEqual(marks, [false, false], "an undone answer no longer shows as given");
    return page;
  },

  async undo_a_correction(browser) {
    // Undoing a correction puts back the mark the Mac already holds.
    const fake = new Fake();
    const page = await open(browser, fake);
    const id = await startDeck(page);
    await page.click("#vocals-yes");
    await page.click("#genre-verify");
    await send(page);
    await settle(page, fake, 2);
    await page.waitForFunction(() => JSON.parse(localStorage.getItem("swipe.outbox") || "[]").length === 0);
    await page.click("#vocals-no");
    await page.click("#genre-change");
    await page.waitForSelector("#genre-list button");
    await page.click('#genre-list button:has-text("Breaks")');
    assert.equal(await page.textContent("#genre-label"), "Breaks");
    await page.click("#history-button");
    await page.waitForSelector("#history-list .undo");
    while (await page.$("#history-list .undo")) await page.click("#history-list .undo >> nth=0");
    await page.click("#screen-history [data-close]");
    assert.equal(await shownId(page), id);
    const marks = await page.evaluate(() => [
      document.querySelector("#vocals-yes").classList.contains("chosen"),
      document.querySelector("#vocals-no").classList.contains("chosen"),
      document.querySelector("#genre-verify").classList.contains("chosen"),
      document.querySelector("#genre-label").textContent,
      document.querySelector("#genre-verify .tag").textContent,
    ]);
    assert.deepEqual(marks, [true, false, true, "Deep House", "verified"], "the marks the Mac holds are shown again");
    return page;
  },

  async failures_are_sent_again(browser) {
    // A failure other than the contract's 400 refusal parks nothing: the
    // answers wait and go once the Mac answers again.
    const fake = new Fake({ failAnswers: [429, 503, 408] });
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 4);
    const swiped = [await swipe(page, "like"), await swipe(page, "dislike")];
    await send(page);
    for (let i = 0; i < 4 && fake.recorded.length < 2; i += 1) {
      await page.waitForTimeout(150);
      await page.clock.fastForward(6000);
    }
    for (let i = 0; i < 100 && fake.recorded.length < 2; i += 1) await page.waitForTimeout(25);
    assert.deepEqual(fake.recorded.map((r) => r.content_id).sort(), swiped.slice().sort());
    await page.waitForFunction(() => JSON.parse(localStorage.getItem("swipe.outbox") || "[]").length === 0);
    return page;
  },

  async tap_during_flyoff(browser) {
    // A second tap while the card flies off answers nothing more.
    const fake = new Fake();
    const page = await open(browser, fake);
    const first = await startDeck(page);
    await loaded(page, fake, 4);
    await page.click('.act[data-kind="like"]');
    await page.click('.act[data-kind="dislike"]', { force: true });
    await page.click('.act[data-kind="skip"]', { force: true });
    await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, first);
    await page.waitForTimeout(400);
    assert.deepEqual((await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind]), [[first, "like"]]);
    return page;
  },

  async clips_fail(browser) {
    // Clips that will not load are waited out, never read as an empty source,
    // and the deck is not dealt again at once, which would mark more as dealt.
    const fake = new Fake({ clipFails: true });
    const page = await open(browser, fake);
    await page.click("#start-button");
    await page.waitForTimeout(2000);
    assert.equal(await page.$eval("#app", (el) => el.dataset.deck), "loading");
    assert.match(await page.textContent("#deck-error"), /would not load/);
    const deals = fake.log.filter((r) => r.path === "/api/v1/deal").length;
    assert.ok(deals <= 2, `dealt ${deals} times in two seconds`);
    return page;
  },

  async four_swipes(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 5);
    const shown = [];
    for (const kind of ["like", "dislike", "skip", "favorite"]) shown.push([await swipe(page, kind), kind]);
    const held = (await outbox(page)).map((one) => [one.answer.content_id, one.answer.kind]);
    assert.deepEqual(held, shown);
    await page.waitForTimeout(600);
    assert.equal(fake.sent().length, 0, "nothing is sent inside the hold");
    await send(page);
    await settle(page, fake, 4);
    const sent = fake.sent();
    assert.deepEqual(sent.map((a) => [a.content_id, a.kind]), shown);
    for (const a of sent) {
      assert.equal(a.phone, PHONE);
      assert.equal(a.location, `/fixture/${a.content_id}.mp3`);
      assert.ok(!("value" in a), "a swipe carries no value");
      assert.match(a.phone_time, /Z$/);
    }
    assert.equal(fake.batches[0].version, 1);
    await page.waitForFunction(() => JSON.parse(localStorage.getItem("swipe.outbox") || "[]").length === 0);
    return page;
  },

  async spring_back(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    const first = await startDeck(page);
    for (const [dx, dy] of [[40, 0], [-40, 0], [0, 40], [0, -40]]) {
      await drag(page, dx, dy);
      await page.waitForTimeout(350);
      assert.equal(await shownId(page), first);
    }
    assert.equal((await outbox(page)).length, 0);
    await send(page);
    await page.waitForTimeout(100);
    assert.equal(fake.batches.length, 0);
    return page;
  },

  async stamp_names_answer(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    const box = await page.locator("#card").boundingBox();
    const x = box.x + box.width / 2;
    const y = box.y + box.height / 2;
    for (const [kind, dx, dy] of [["like", 150, 0], ["dislike", -150, 0], ["skip", 0, 200], ["favorite", 0, -200]]) {
      await page.mouse.move(x, y);
      await page.mouse.down();
      await page.mouse.move(x + dx / 2, y + dy / 2);
      await page.mouse.move(x + dx, y + dy);
      const lean = await page.$eval("#card", (el) => [el.dataset.lean, getComputedStyle(el.querySelector(`.stamp[data-kind="${el.dataset.lean}"]`)).opacity]);
      assert.equal(lean[0], kind);
      assert.ok(Number(lean[1]) > 0.5, `the ${kind} stamp shows`);
      await page.mouse.move(x, y);
      await page.mouse.up();
      await page.waitForTimeout(300);
    }
    assert.equal((await outbox(page)).length, 0);
    return page;
  },

  async buttons_answer(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 5);
    const shown = [];
    for (const kind of ["dislike", "skip", "favorite", "like"]) {
      const before = await shownId(page);
      await page.click(`.act[data-kind="${kind}"]`);
      await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, before);
      shown.push([before, kind]);
    }
    assert.deepEqual((await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind]), shown);
    return page;
  },

  async no_request_at_swipe(browser) {
    // A pack of five deals as the deck streamed before the pack (U995).
    const fake = new Fake();
    const page = await open(browser, fake, { packSize: 5 });
    await startDeck(page);
    await loaded(page, fake, 5);
    await page.waitForTimeout(400);
    const dealsBefore = fake.log.filter((r) => r.path === "/api/v1/deal").length;
    for (const kind of ["like", "dislike", "skip"]) {
      const next = await page.$eval("#card-next", (el) => el.dataset.id);
      const t0 = Date.now();
      const before = await shownId(page);
      await page.click(`.act[data-kind="${kind}"]`);
      await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, before);
      const t1 = Date.now();
      assert.equal(await shownId(page), next, "the card shown is the one that waited underneath");
      const src = await page.$eval("#card .cover", (img) => img.getAttribute("src") || "");
      const audio = await page.$eval("#clip", (a) => [a.dataset.id, a.src]);
      assert.equal(audio[0], next);
      assert.ok(audio[1].startsWith("blob:"), "the clip plays from memory");
      if (Number(next) % 5) assert.ok(src.startsWith("blob:"), "the cover shows from memory");
      const during = fake.log.filter((r) => r.at >= t0 && r.at <= t1);
      assert.deepEqual(during, [], "no request between the swipe and the next card");
      await page.waitForTimeout(500);
    }
    assert.ok(fake.log.filter((r) => r.path === "/api/v1/deal").length > dealsBefore,
      "the swipes passed the refill point, so a deal was due and came after them");
    return page;
  },

  async slow_network(browser) {
    const fake = new Fake();
    const page = await open(browser, fake, { packSize: 5 });
    await startDeck(page);
    await loaded(page, fake, 6);
    await page.waitForTimeout(400);
    fake.delay = 60000;
    let swipes = 0;
    while (await page.$eval("#card-next", (el) => !el.hidden)) {
      const before = await shownId(page);
      const t0 = Date.now();
      await page.click('.act[data-kind="skip"]');
      await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, before);
      assert.ok(Date.now() - t0 < 1500, "the next card came from memory");
      const state = await page.evaluate(() => [document.querySelector("#app").dataset.deck, document.querySelector("#card").hidden]);
      assert.deepEqual(state, ["card", false], "a loaded card is shown, never an empty one");
      swipes += 1;
      if (swipes > 12) break;
    }
    assert.ok(swipes >= 3, `at least three cards were loaded ahead, saw ${swipes}`);
    await page.click('.act[data-kind="skip"]');
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck !== "card");
    assert.equal(await page.$eval("#app", (el) => el.dataset.deck), "loading", "the wait has its own screen");
    assert.ok(await page.isVisible("#deck-loading"));
    assert.ok(!(await page.isVisible("#card")), "never an empty card");
    return page;
  },

  async vocals_and_genre(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    const id = await startDeck(page);
    await page.click("#vocals-yes");
    assert.equal(await shownId(page), id);
    assert.ok(await page.$eval("#vocals-yes", (b) => b.classList.contains("chosen")));
    await page.click("#vocals-no");
    await page.click("#genre-verify");
    assert.equal(await shownId(page), id);
    await page.click("#genre-change");
    await page.waitForSelector("#genre-list button");
    await page.click('#genre-list button:has-text("Minimal")');
    assert.equal(await page.$eval("#app", (el) => el.dataset.screen), "deck");
    assert.equal(await shownId(page), id);
    assert.equal(await page.textContent("#genre-label"), "Minimal");
    const held = (await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind, o.answer.value]);
    assert.deepEqual(held, [[id, "vocals", "no"], [id, "genre", "Minimal"]], "a second answer of a kind replaces the unsent first");
    await send(page);
    await settle(page, fake, 2);
    assert.deepEqual(fake.sent().map((a) => [a.content_id, a.kind, a.value]), held);
    return page;
  },

  async genre_folders(browser) {
    // U1065: every genre folder by its name, its parent beside it, sending the word that files it.
    const fake = new Fake();
    fake.genresReply = { version: 1, taxonomy: "house", genres: ["Deep House", "Techno", "NonElectronic / Pop", "Rock"],
      folders: [
        { genre: "Deep House", folder: "Deep House", parent: null },
        { genre: "Techno", folder: "Techno", parent: null },
        { genre: "NonElectronic / Pop", folder: "Pop", parent: "NonElectronic" },
        { genre: "Rock", folder: "Rock", parent: "NonElectronic" },
      ] };
    const page = await open(browser, fake);
    const id = await startDeck(page);
    await page.click("#genre-change");
    await page.waitForSelector("#genre-list button");
    const shown = () => page.$$eval("#genre-list button", (b) => b.map((x) => [x.textContent, x.dataset.in || "", x.classList.contains("current")]));
    const own = fake.track(Number(id)).genre;
    assert.deepEqual(await shown(), [["Deep House", "", own === "Deep House"], ["Techno", "", own === "Techno"],
      ["Pop", "NonElectronic", false], ["Rock", "NonElectronic", false]], "each folder by its name, a sub with its parent, the track's own marked");
    const beside = await page.$eval('#genre-list button[data-in]', (b) => getComputedStyle(b, "::after").content);
    assert.equal(beside, '"NonElectronic"', "the parent is drawn beside the folder's name");
    await page.click('#genre-list button:text-is("Pop")');
    assert.equal(await shownId(page), id);
    const held = (await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind, o.answer.value]);
    assert.deepEqual(held, [[id, "genre", "NonElectronic / Pop"]], "the folder's word is sent, never its name");
    await page.click("#genre-change");
    await page.waitForSelector("#genre-list button.current");
    assert.deepEqual((await shown()).filter((one) => one[2]).map((one) => one[0]), ["Pop"], "the chosen folder is marked");
    // An older Mac's reply, genres alone, offers each genre by its word.
    fake.genresReply = null;
    await page.click("#screen-genres [data-close]");
    await page.click("#genre-change");
    await page.waitForFunction(() => document.querySelectorAll("#genre-list button").length === 5);
    assert.deepEqual((await shown()).map((one) => one[0]), GENRES);
    return page;
  },

  async energy_answer(browser) {
    // U1023: Low, Med and High beside Vocals, the model's band marked; a tap keeps the card.
    const fake = new Fake();
    const page = await open(browser, fake);
    const id = await startDeck(page);
    const band = fake.track(Number(id)).energy_band;
    const marks = () => page.evaluate(() => ["low", "medium", "high"].map((v) => {
      const b = document.querySelector(`#energy-${v}`);
      return [v, b.classList.contains("model"), b.classList.contains("chosen"), b.disabled];
    }));
    assert.deepEqual(await marks(), ["low", "medium", "high"].map((v) => [v, v === band, false, false]),
      "the model's band is marked and nothing is chosen");
    await page.click("#energy-high");
    assert.equal(await shownId(page), id, "an energy tap does not move the card on");
    assert.ok(await page.$eval("#energy-high", (b) => b.classList.contains("chosen")));
    await page.click("#energy-low");
    const held = (await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind, o.answer.value]);
    assert.deepEqual(held, [[id, "energy", "low"]], "a second energy answer replaces the unsent first");
    assert.ok(!(await page.$eval("#energy-high", (b) => b.classList.contains("chosen"))));
    await send(page);
    await settle(page, fake, 1);
    assert.deepEqual(fake.sent().map((a) => [a.content_id, a.kind, a.value]), held);
    await page.waitForFunction(() => JSON.parse(localStorage.getItem("swipe.outbox") || "[]").length === 0);
    await page.click("#history-button");
    await page.waitForFunction(() => /Energy: Low/.test(document.querySelector("#history-list").textContent));
    return page;
  },

  async energy_hand_answer_shown(browser) {
    // The standing hand answer the Mac holds is shown chosen, by hand.
    const fake = new Fake({ address: () => ({ hand_energy: "high" }) });
    const page = await open(browser, fake);
    await startDeck(page);
    assert.ok(await page.$eval("#energy-high", (b) => b.classList.contains("chosen")));
    assert.match(await page.textContent("#energy-high .tag"), /by hand/);
    return page;
  },

  async answer_words(browser) {
    // U1247: the answer a track is filed under reads "now" while nobody has set one by
    // hand, a hand answer reads "by hand" or "you" alone, and no button says model.
    const ids = ["vocals-yes", "vocals-no", "energy-low", "energy-medium", "energy-high", "energy-peak"];
    const label = { "vocals-yes": "Vocals", "vocals-no": "No vocals", "energy-low": "Low", "energy-medium": "Med",
      "energy-high": "High", "energy-peak": "Peak" };
    const read = (page) => page.evaluate((all) => all.map((id) => {
      const b = document.querySelector(`#${id}`);
      return [id, b.querySelector(".tag").textContent, b.classList.contains("model"), b.getAttribute("aria-label"),
        getComputedStyle(b).borderTopStyle];
    }), ids);
    // The words and the outlines a card should show; every other button shows neither.
    const holds = async (page, words, outlined, why) => {
      assert.deepEqual(await read(page), ids.map((id) => [id, words[id] || "", outlined.includes(id),
        words[id] === "now" ? `${label[id]}, current, not checked by you` : null,
        // A chosen button is drawn solid; the outline is dashed on the current answer beside it.
        outlined.includes(id) && !["you", "by hand"].includes(words[id]) ? "dashed" : "solid"]), why);
      assert.doesNotMatch(await page.evaluate(() => document.body.textContent), /\bmodel/i, why);
    };
    const dealt = async (given) => {
      const page = await open(browser, new Fake({ address: () => given }));
      await startDeck(page);
      return page;
    };
    const filed = { vocals: "yes", energy_band: "medium" };
    let page = await dealt(filed);
    await holds(page, { "vocals-yes": "now", "energy-medium": "now" }, ["vocals-yes", "energy-medium"], "no hand answer");
    // An answer given here: equal to the current one, then one that differs, then Peak.
    await page.click("#vocals-yes");
    await page.click("#energy-medium");
    await holds(page, { "vocals-yes": "you", "energy-medium": "you" }, ["vocals-yes", "energy-medium"], "given here, equal");
    await page.click("#vocals-no");
    await page.click("#energy-low");
    await holds(page, { "vocals-no": "you", "energy-low": "you" }, ["vocals-yes", "energy-medium"], "given here, differing");
    await page.click("#energy-peak");
    await holds(page, { "vocals-no": "you", "energy-peak": "you" }, ["vocals-yes", "energy-medium"], "Peak given here");
    // Taken back, the current answer reads now again.
    await page.click("#history-button");
    await page.waitForSelector("#history-list .undo");
    while (await page.$("#history-list .undo")) await page.click("#history-list .undo >> nth=0");
    await page.click("#screen-history [data-close]");
    await holds(page, { "vocals-yes": "now", "energy-medium": "now" }, ["vocals-yes", "energy-medium"], "both taken back");
    await page.close();
    for (const [given, words, outlined, why] of [
      [{ hand_vocals: "yes", hand_energy: "medium" }, { "vocals-yes": "by hand", "energy-medium": "by hand" },
        ["vocals-yes", "energy-medium"], "by hand, equal"],
      [{ hand_vocals: "no", hand_energy: "high" }, { "vocals-no": "by hand", "energy-high": "by hand" },
        ["vocals-yes", "energy-medium"], "by hand, differing"],
      [{ hand_energy: "peak" }, { "vocals-yes": "now", "energy-peak": "by hand" }, ["vocals-yes", "energy-medium"], "Peak by hand"],
      [{ energy_split: false }, { "vocals-yes": "now", "energy-medium": "no split" }, ["vocals-yes"], "no energy split"],
      [{ energy_band: null }, { "vocals-yes": "now" }, ["vocals-yes"], "no band"],
      [{ vocals: null, energy_band: undefined, energy_split: undefined, hand_vocals: undefined, hand_energy: undefined },
        {}, [], "an old pack with none of the fields"],
    ]) {
      page = await dealt({ ...filed, ...given });
      await holds(page, words, outlined, why);
      await page.close();
    }
    return null;
  },

  async answer_words_fit(browser) {
    // U1247: the longest word each button can show fits inside it at the phone's width, light and dark.
    for (const scheme of ["light", "dark"]) {
      for (const [name, given, longest] of [
        ["now", { vocals: "no", energy_band: "medium" }, "now"],
        ["by-hand", { vocals: "yes", energy_band: "medium", hand_vocals: "no", hand_energy: "peak" }, "by hand"],
        ["no-split", { vocals: "yes", energy_split: false }, "no split"],
      ]) {
        const page = await open(browser, new Fake({ address: () => given }), { scheme });
        await startDeck(page);
        const drawn = await page.$$eval(".vocals .big, .energy .big", (all) => all.map((b) => {
          const tag = b.querySelector(".tag");
          const box = b.getBoundingClientRect();
          const range = document.createRange();
          range.selectNodeContents(tag);
          const text = range.getBoundingClientRect();
          return { text: tag.textContent, lines: range.getClientRects().length,
            inside: !tag.textContent || (text.left >= box.left + 2 && text.right <= box.right - 2
              && text.top >= box.top && text.bottom <= box.bottom) };
        }));
        assert.ok(drawn.some((one) => one.text === longest), `${name} is on a button`);
        for (const one of drawn) assert.ok(one.inside && one.lines <= 1, `${name} ${scheme}: "${one.text}" fits its button`);
        await shot(page, `answers-${name}-${scheme}`);
        await page.close();
      }
    }
    return null;
  },

  async favourite_held(browser) {
    // U1063: a track the Mac dealt as a favourite shows the heart held, with its label.
    const fake = new Fake({ address: () => ({ favorite: true }) });
    const page = await open(browser, fake);
    await startDeck(page);
    const heart = await page.$eval(".act.favorite", (b) => [b.classList.contains("held"), b.getAttribute("aria-label")]);
    assert.deepEqual(heart, [true, "Favourite, already a favourite"]);
    // The card's stamp is unchanged, and the press still records one favourite answer.
    const id = await shownId(page);
    await page.click(".act.favorite");
    await page.waitForFunction((was) => document.querySelector("#card").dataset.id !== was, id);
    assert.deepEqual((await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind]), [[id, "favorite"]]);
    return page;
  },

  async favourite_plain(browser) {
    // U1063: a track that is no favourite shows the usual heart.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    const heart = await page.$eval(".act.favorite", (b) => [b.classList.contains("held"), b.getAttribute("aria-label")]);
    assert.deepEqual(heart, [false, "Favourite"]);
    return page;
  },

  async favourite_old_pack(browser) {
    // U1063: a track dealt with no favourite field, a pack from before it, shows the usual heart.
    const fake = new Fake({ address: () => ({ favorite: undefined }) });
    const page = await open(browser, fake);
    await startDeck(page);
    assert.equal(await page.$eval(".act.favorite", (b) => b.classList.contains("held")), false);
    return page;
  },

  async favourite_pressed_offline(browser) {
    // U1063: offline, a favourite answered on this phone holds the heart at once for that
    // track, and the next card, no favourite, shows the usual heart.
    const fake = new Fake();
    const page = await open(browser, fake);
    const id = await startDeck(page);
    await loaded(page, fake, 2);
    await offline(page, true);
    const atOnce = await page.evaluate(() => {
      const button = document.querySelector(".act.favorite");
      button.click();
      return [button.classList.contains("held"), button.getAttribute("aria-label")];
    });
    assert.deepEqual(atOnce, [true, "Favourite, already a favourite"]);
    await page.waitForFunction((was) => document.querySelector("#card").dataset.id !== was, id);
    assert.equal(await page.$eval(".act.favorite", (b) => b.classList.contains("held")), false);
    assert.deepEqual((await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind]), [[id, "favorite"]]);
    return page;
  },

  async favourite_undone_shows_the_usual_heart(browser) {
    // U1063 review: a favourite pressed and then undone from History leaves no held heart
    // when its track comes back round.
    const fake = new Fake();
    const page = await open(browser, fake);
    const id = await startDeck(page);
    await loaded(page, fake, 2);
    await page.click(".act.favorite");
    await page.waitForFunction((was) => document.querySelector("#card").dataset.id !== was, id);
    await page.click("#history-button");
    await page.click("#history-list .undo >> nth=0");
    await page.click("#screen-history [data-close]");
    for (let i = 0; i < 30 && (await shownId(page)) !== id; i += 1) {
      const now = await shownId(page);
      await page.click(".act.skip");
      await page.waitForFunction((was) => document.querySelector("#card").dataset.id !== was, now);
    }
    assert.equal(await shownId(page), id, "the undone track comes back round");
    const heart = await page.$eval(".act.favorite", (b) => [b.classList.contains("held"), b.getAttribute("aria-label")]);
    assert.deepEqual(heart, [false, "Favourite"]);
    return page;
  },

  async energy_no_split(browser) {
    // A bucket with no energy split disables the buttons, with a note.
    const fake = new Fake({ address: () => ({ energy_split: false, energy_band: null }) });
    const page = await open(browser, fake);
    await startDeck(page);
    const disabled = await page.evaluate(() => ["low", "medium", "high"].map((v) => document.querySelector(`#energy-${v}`).disabled));
    assert.deepEqual(disabled, [true, true, true]);
    assert.match(await page.textContent("#energy-medium .tag"), /no split/);
    await page.click("#energy-low", { force: true });
    assert.deepEqual(await outbox(page), [], "a disabled button records nothing");
    return page;
  },

  async energy_pack_before_update(browser) {
    // A track dealt with no word on the split (a pack from before U1023, or a
    // taxonomy the Mac could not read) takes an energy answer, with no mark.
    const fake = new Fake({ address: () => ({ energy_split: undefined, energy_band: undefined, hand_energy: undefined }) });
    const page = await open(browser, fake);
    const id = await startDeck(page);
    const state = await page.evaluate(() => ["low", "medium", "high"].map((v) => {
      const b = document.querySelector(`#energy-${v}`);
      return [b.disabled, b.classList.contains("model"), b.querySelector(".tag").textContent];
    }));
    assert.deepEqual(state, [[false, false, ""], [false, false, ""], [false, false, ""]]);
    await page.click("#energy-medium");
    assert.deepEqual((await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind, o.answer.value]),
      [[id, "energy", "medium"]]);
    return page;
  },

  async energy_no_split_shows_no_marks(browser) {
    // A bucket with no split shows neither the model's band nor a hand answer as given.
    const fake = new Fake({ address: () => ({ energy_split: false, energy_band: "high", hand_energy: "low" }) });
    const page = await open(browser, fake);
    await startDeck(page);
    const marks = await page.evaluate(() => ["low", "medium", "high"].map((v) => {
      const b = document.querySelector(`#energy-${v}`);
      return [b.classList.contains("model"), b.classList.contains("chosen")];
    }));
    assert.deepEqual(marks, [[false, false], [false, false], [false, false]]);
    return page;
  },

  async energy_undo_a_correction(browser) {
    // Undoing an energy correction puts back the answer the Mac already holds.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await page.click("#energy-high");
    await send(page);
    await settle(page, fake, 1);
    await page.waitForFunction(() => JSON.parse(localStorage.getItem("swipe.outbox") || "[]").length === 0);
    await page.click("#energy-low");
    await page.click("#history-button");
    await page.waitForSelector("#history-list .undo");
    await page.click("#history-list .undo >> nth=0");
    await page.click("#screen-history [data-close]");
    const marks = await page.evaluate(() => [
      document.querySelector("#energy-high").classList.contains("chosen"),
      document.querySelector("#energy-low").classList.contains("chosen"),
      document.querySelector("#energy-high .tag").textContent,
    ]);
    assert.ok(marks[0] && !marks[1], "the answer the Mac holds is shown again");
    assert.match(marks[2], /you/);
    return page;
  },

  async energy_peak_answer(browser) {
    // U1126: Peak after High, never the model's band; a tap sends peak and the history says Peak.
    const fake = new Fake();
    const page = await open(browser, fake);
    const id = await startDeck(page);
    const order = await page.$$eval(".energy button", (bs) => bs.map((b) => b.dataset.value));
    assert.deepEqual(order, ["low", "medium", "high", "peak"], "Peak is the fourth button, after High");
    assert.ok(!(await page.$eval("#energy-peak", (b) => b.classList.contains("model") || b.disabled)));
    await page.click("#energy-peak");
    assert.equal(await shownId(page), id, "a Peak tap does not move the card on");
    assert.ok(await page.$eval("#energy-peak", (b) => b.classList.contains("chosen")));
    assert.match(await page.textContent("#energy-peak .tag"), /you/);
    await page.click("#energy-high");
    await page.click("#energy-peak");
    const held = (await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind, o.answer.value]);
    assert.deepEqual(held, [[id, "energy", "peak"]], "the latest energy answer replaces the unsent one");
    await send(page);
    await settle(page, fake, 1);
    assert.deepEqual(fake.sent().map((a) => [a.content_id, a.kind, a.value]), held);
    await page.click("#history-button");
    await page.waitForFunction(() => /Energy: Peak/.test(document.querySelector("#history-list").textContent));
    return page;
  },

  async energy_peak_by_hand(browser) {
    // The Mac deals hand_energy peak for a track whose file carries the Peak mark: by hand.
    const fake = new Fake({ address: () => ({ hand_energy: "peak", energy_band: "high" }) });
    const page = await open(browser, fake);
    await startDeck(page);
    assert.ok(await page.$eval("#energy-peak", (b) => b.classList.contains("chosen")));
    assert.match(await page.textContent("#energy-peak .tag"), /by hand/);
    assert.equal(await page.textContent("#energy-high .tag"), "", "a person has set the band, so High is not said as current");
    assert.ok(await page.$eval("#energy-high", (b) => b.classList.contains("model")), "the level's band keeps its outline");
    assert.ok(!(await page.$eval("#energy-high", (b) => b.classList.contains("chosen"))));
    return page;
  },

  async energy_peak_no_split(browser) {
    // A genre with no energy split shows no Peak, as it shows no Low, Med or High.
    const fake = new Fake({ address: () => ({ energy_split: false, energy_band: null, hand_energy: "peak" }) });
    const page = await open(browser, fake);
    await startDeck(page);
    assert.ok(await page.$eval("#energy-peak", (b) => b.disabled && !b.classList.contains("chosen")));
    await page.click("#energy-peak", { force: true });
    assert.deepEqual(await outbox(page), [], "a disabled Peak records nothing");
    return page;
  },

  async energy_peak_undo(browser) {
    // Peak then Undo before it is sent: nothing waits, nothing is sent.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 3);
    await offline(page, true);
    await page.click("#energy-peak");
    await page.click("#history-button");
    await page.waitForSelector("#history-list .undo");
    assert.match(await page.textContent("#history-list"), /Energy: Peak/);
    const energyId = (await outbox(page)).find((o) => o.answer.kind === "energy").answer.id;
    await page.click(`#history-list li[data-id="${energyId}"] .undo`);
    await page.click("#screen-history [data-close]");
    assert.ok(!(await page.$eval("#energy-peak", (b) => b.classList.contains("chosen"))), "the undone mark is gone");
    assert.deepEqual((await outbox(page)).filter((o) => o.answer.kind === "energy"), [], "nothing waits");
    await offline(page, false);
    await page.evaluate(() => window.dispatchEvent(new Event("online")));
    await send(page);
    await page.waitForTimeout(300);
    assert.deepEqual(fake.sent().filter((a) => a.kind === "energy"), [], "the undone Peak is never sent");
    return page;
  },

  async energy_offline_undo(browser) {
    // An energy answer given offline is held and undoable, and sent on return.
    const fake = new Fake();
    const page = await open(browser, fake);
    const id = await startDeck(page);
    await loaded(page, fake, 3);
    await offline(page, true);
    await page.click("#energy-medium");
    await page.click("#vocals-yes");
    await send(page);
    await page.waitForTimeout(200);
    assert.deepEqual(fake.sent(), [], "nothing is sent with no connection");
    await page.click("#history-button");
    await page.waitForSelector("#history-list .undo");
    assert.match(await page.textContent("#history-list"), /Energy: Medium/);
    const energyId = (await outbox(page)).find((o) => o.answer.kind === "energy").answer.id;
    await page.click(`#history-list li[data-id="${energyId}"] .undo`);
    await page.click("#screen-history [data-close]");
    assert.ok(!(await page.$eval("#energy-medium", (b) => b.classList.contains("chosen"))), "the undone mark is gone");
    await page.click("#energy-high");
    await offline(page, false);
    await page.evaluate(() => window.dispatchEvent(new Event("online")));
    await send(page);
    await settle(page, fake, 2);
    assert.deepEqual(fake.sent().map((a) => [a.content_id, a.kind, a.value]).sort(),
      [[id, "energy", "high"], [id, "vocals", "yes"]], "sent on return, the undone one never");
    return page;
  },

  async genre_verify(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    const id = await startDeck(page);
    await page.click("#genre-verify");
    assert.deepEqual((await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind, o.answer.value]), [[id, "genre", "verified"]]);
    assert.equal(await shownId(page), id);
    return page;
  },

  async undo_unsent(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 4);
    const kept = await swipe(page, "like");
    const undone = await swipe(page, "dislike");
    await page.click("#history-button");
    await page.waitForSelector(`#history-list li[data-id] .undo`);
    const target = (await outbox(page)).find((o) => o.answer.content_id === undone).answer.id;
    await page.click(`#history-list li[data-id="${target}"] .undo`);
    assert.deepEqual((await outbox(page)).map((o) => o.answer.content_id), [kept]);
    await send(page);
    await settle(page, fake, 1);
    await page.waitForTimeout(100);
    assert.deepEqual(fake.sent().map((a) => [a.content_id, a.kind]), [[kept, "like"]]);
    // Once sent, the history shows the Mac's state and offers no undo.
    await page.click("#screen-history [data-close]");
    await page.click("#history-button");
    await page.waitForFunction(() => document.querySelectorAll("#history-list li").length === 1
      && !document.querySelector("#history-list .undo"));
    assert.match(await page.textContent("#history-list li"), /waiting/);
    return page;
  },

  // U1021: the words Keep and Delete, the quick undo after a Delete, and pause.

  async keep_delete_words(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    assert.match(await page.textContent("#screen-start .lede"), /right to keep, left to delete, down to skip, up to favourite/);
    await startDeck(page);
    await loaded(page, fake, 4);
    const stamps = await page.$$eval("#card .stamp", (els) => els.map((el) => [el.dataset.kind, el.textContent]));
    assert.deepEqual(stamps, [["like", "Keep"], ["dislike", "Delete"], ["skip", "Skip"], ["favorite", "Favourite"]]);
    const buttons = await page.$$eval(".act", (els) => els.map((el) => [el.dataset.kind, el.getAttribute("aria-label")]));
    assert.deepEqual(buttons, [["dislike", "Delete"], ["skip", "Skip"], ["favorite", "Favourite"], ["like", "Keep"]]);
    const shape = (kind) => page.$eval(`.act[data-kind="${kind}"] path`, (el) => el.getAttribute("d"));
    assert.match(await shape("favorite"), /^M12 20s/, "Favourite is the heart");
    assert.match(await shape("like"), /^m5 12\.5/, "Keep is the check mark");
    const kept = await swipe(page, "like");
    const deleted = await swipe(page, "dislike");
    assert.deepEqual((await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind]),
      [[kept, "like"], [deleted, "dislike"]], "the stored kinds are unchanged");
    await page.click("#history-button");
    await page.waitForFunction(() => document.querySelectorAll("#history-list .kind").length === 2);
    assert.deepEqual(await page.$$eval("#history-list .kind", (els) => els.map((el) => el.textContent)), ["Deleted", "Kept"]);
    return page;
  },

  async quick_undo(browser) {
    // Delete, then Undo inside five seconds: the same track is back on top and nothing is sent.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 4);
    assert.equal(await undoShown(page), false);
    const deleted = await swipe(page, "dislike");
    const next = await shownId(page);
    assert.equal(await undoShown(page), true, "a Delete offers Undo");
    await page.clock.fastForward(4000);
    await page.click("#quick-undo-button");
    await page.waitForFunction((id) => document.querySelector("#card").dataset.id === id, deleted);
    assert.equal(await page.$eval("#clip", (a) => a.dataset.id), deleted, "its clip is loaded again");
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    assert.equal(await page.$eval("#clip", (a) => a.error && a.error.code), null, "its clip is still in memory");
    assert.ok(await page.$eval("#card .cover", (img) => img.hidden || img.naturalWidth > 0), "its cover is still in memory");
    assert.equal(await page.$eval("#card-next", (el) => el.dataset.id), next, "the card it uncovered waits behind it");
    assert.equal(await undoShown(page), false);
    assert.deepEqual(await outbox(page), []);
    await send(page);
    await page.waitForTimeout(200);
    assert.deepEqual(fake.sent(), [], "the undone Delete never reaches the Mac");
    assert.equal((await packRows(page)).find((r) => r.content_id === deleted).answer, "", "the pack holds it unanswered");
    // The deck goes on from it, with nothing dealt twice.
    assert.equal(await swipe(page, "like"), deleted);
    assert.equal(await shownId(page), next);
    return page;
  },

  async quick_undo_guards(browser) {
    // The Undo covers no other button, goes when a sheet opens or the next card
    // starts to fly, and does nothing to a card already leaving.
    const fake = new Fake();
    const page = await open(browser, fake, { width: 320, height: 568 });
    await startDeck(page);
    await loaded(page, fake, 5);
    const a = await swipe(page, "dislike");
    const bar = await page.locator("#quick-undo").boundingBox();
    for (const other of ["#vocals-yes", "#vocals-no", "#genre-verify", "#genre-change", ".act >> nth=0", ".act >> nth=3", "#pause-button", "#history-button"]) {
      const box = await page.locator(other).boundingBox();
      const apart = bar.y + bar.height <= box.y || box.y + box.height <= bar.y || bar.x + bar.width <= box.x || box.x + box.width <= bar.x;
      assert.ok(apart, `the Undo does not cover ${other}`);
    }
    await page.click("#genre-change");
    assert.equal(await undoShown(page), false, "a sheet dismisses the Undo");
    await page.click("#screen-genres [data-close]");
    const b = await swipe(page, "dislike");
    // A tap on Favourite starts the next card's fly off; an Undo in that moment is ignored.
    const c = await shownId(page);
    await page.evaluate(() => {
      document.querySelector('.act[data-kind="favorite"]').click();
      document.querySelector("#quick-undo-button").click();
    });
    await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, c);
    assert.equal(await undoShown(page), false, "the next answer dismisses the Undo as it starts");
    assert.deepEqual((await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind]),
      [[a, "dislike"], [b, "dislike"], [c, "favorite"]], "each answer is for the card it was given to");
    // The same after a drag: the card is leaving, so the Undo leaves it alone.
    const e = await swipe(page, "dislike");
    const f = await shownId(page);
    const box = await page.locator("#card").boundingBox();
    await drag(page, box.width * 0.6, 0);
    await page.evaluate(() => document.querySelector("#quick-undo-button").click());
    await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, f);
    const given = (await outbox(page)).map((o) => [o.answer.content_id, o.answer.kind]);
    assert.deepEqual(given.slice(-2), [[e, "dislike"], [f, "like"]], "the Keep is for the card dragged");
    // An Undo from History takes the bar with it.
    const d = await swipe(page, "dislike");
    await page.click("#history-button");
    const target = (await outbox(page)).find((o) => o.answer.content_id === d).answer.id;
    await page.click(`#history-list li[data-id="${target}"] .undo`);
    assert.equal(await undoShown(page), false);
    return page;
  },

  async quick_undo_expires(browser) {
    // Delete, then five seconds: the Undo goes and the Delete is sent when its hold ends.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 4);
    const deleted = await swipe(page, "dislike");
    await page.clock.fastForward(5100);
    assert.equal(await undoShown(page), false, "the Undo goes after five seconds");
    assert.deepEqual(fake.sent(), [], "nothing is sent while the Undo shows");
    await send(page);
    await settle(page, fake, 1);
    assert.deepEqual(fake.sent().map((a) => [a.content_id, a.kind]), [[deleted, "dislike"]]);
    return page;
  },

  async quick_undo_next_swipe(browser) {
    // A new swipe dismisses the Undo and its Delete goes; a second Delete offers its own.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 5);
    const first = await swipe(page, "dislike");
    const kept = await swipe(page, "like");
    assert.equal(await undoShown(page), false, "the next swipe dismisses the Undo");
    const second = await swipe(page, "dislike");
    const third = await swipe(page, "dislike");
    await page.click("#quick-undo-button");
    await page.waitForFunction((id) => document.querySelector("#card").dataset.id === id, third);
    assert.deepEqual((await outbox(page)).map((o) => o.answer.content_id), [first, kept, second],
      "only the last Delete is taken back");
    await send(page);
    await settle(page, fake, 3);
    assert.deepEqual(fake.sent().map((a) => [a.content_id, a.kind]), [[first, "dislike"], [kept, "like"], [second, "dislike"]]);
    return page;
  },

  async pause_holds(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 4);
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    assert.equal(await page.getAttribute("#pause-button", "aria-label"), "Pause");
    await page.click("#pause-button");
    assert.equal(await clipPaused(page), true, "pause stops the clip");
    assert.equal(await page.getAttribute("#pause-button", "aria-label"), "Play");
    const left = await swipe(page, "like");
    assert.notEqual(await page.$eval("#clip", (a) => a.dataset.id), left, "the next clip is loaded");
    await page.waitForTimeout(150);
    assert.equal(await clipPaused(page), true, "the next track stays silent while paused");
    await page.click("#pause-button");
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    assert.equal(await page.getAttribute("#pause-button", "aria-label"), "Pause");
    await swipe(page, "skip");
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    return page;
  },

  async hidden_pauses(browser) {
    // Put away, the clip pauses; back, it plays only if it was not paused by hand.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 4);
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    await visibility(page, "hidden");
    assert.equal(await clipPaused(page), true, "put away, the clip pauses");
    await visibility(page, "visible");
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
    assert.equal(await clipPaused(page), true, "pagehide pauses it too");
    await visibility(page, "visible");
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    // A card that arrives while the app is put away stays silent until it is back.
    await visibility(page, "hidden");
    const before = await shownId(page);
    await page.evaluate(() => document.querySelector('.act[data-kind="like"]').click());
    await page.waitForFunction((id) => document.querySelector("#card").dataset.id !== id, before);
    await page.waitForTimeout(150);
    assert.equal(await clipPaused(page), true, "a card that arrives hidden is silent");
    await visibility(page, "visible");
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    await page.click("#pause-button");
    await visibility(page, "hidden");
    await visibility(page, "visible");
    await page.waitForTimeout(150);
    assert.equal(await clipPaused(page), true, "paused by hand, it stays paused on return");
    // Away from the deck, a return plays nothing.
    await page.click("#pause-button");
    await page.evaluate(() => { document.querySelector("#clip").pause(); document.querySelector("#app").dataset.screen = "pair"; });
    await visibility(page, "hidden");
    await visibility(page, "visible");
    await page.waitForTimeout(150);
    assert.equal(await clipPaused(page), true, "no clip plays on the pairing screen");
    return page;
  },

  async sheets_while_loading(browser) {
    // U1228: a sheet opened as a deal loads, and closed before or after it lands,
    // leaves the deck showing what the deal brought: a card, a refusal or nothing.
    const drawn = (page) => page.evaluate(() => ({
      deck: document.querySelector("#app").dataset.deck,
      loading: !document.querySelector("#deck-loading").hidden,
      empty: !document.querySelector("#deck-empty").hidden,
      error: document.querySelector("#deck-error").textContent,
      card: document.querySelector("#card").hidden ? "" : document.querySelector("#card").dataset.id,
      answers: [...document.querySelectorAll(".act")].every((el) => !el.disabled),
    }));
    const refusal = "rekordbox is open on the Mac";
    const endings = {
      card: { setup: {}, landed: () => document.querySelector("#app").dataset.deck === "card",
        shows: { deck: "card", loading: false, empty: false, error: "", card: "1", answers: true } },
      empty: { setup: { total: 0 }, landed: () => document.querySelector("#app").dataset.deck === "empty",
        shows: { deck: "empty", loading: false, empty: true, error: "", card: "", answers: false } },
      refused: { setup: { refuseDeal: refusal }, landed: () => document.querySelector("#deck-error").textContent !== "",
        shows: { deck: "loading", loading: true, empty: false, error: refusal, card: "", answers: false } },
    };
    for (const name of Object.keys(SHEET_BUTTONS)) {
      // The genre button is off until a card shows, so its sheet cannot open as a deal loads.
      if (name === "genres") continue;
      for (const [ending, { setup, landed, shows }] of Object.entries(endings)) {
        for (const closedFirst of [false, true]) {
          const label = `${name}, ${ending}, closed ${closedFirst ? "before" : "after"} the deal lands`;
          const fake = new Fake(setup);
          let land;
          fake.dealHeld = new Promise((resolve) => { land = resolve; });
          const page = await open(browser, fake);
          await sheetsOf(page);
          await page.click("#start-button");
          await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "loading");
          assert.ok(await page.$eval("#genre-change", (el) => el.disabled), "no genre sheet without a card");
          await openSheet(page, name);
          if (closedFirst) await closeSheet(page, name);
          land();
          await page.waitForFunction(landed).catch(() => { throw new Error(`the deck never drew the deal: ${label}`); });
          if (!closedFirst) await closeSheet(page, name);
          assert.deepEqual(await drawn(page), shows, label);
          if (ending === "refused") {
            // The Mac deals again: the deck asks on its own and the card comes.
            fake.refuseDeal = "";
            await page.clock.fastForward(31000);
            await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
          }
          if (ending !== "empty") await swipe(page, "skip");
          assert.deepEqual(page.errors, [], label);
          await page.context().close();
        }
      }
    }
    return null;
  },

  async sheets_away_and_back(browser) {
    // U1228: the app put away and brought back with a sheet open leaves the clip and
    // its button agreeing, whether it played or was paused by hand.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 4);
    const button = () => page.getAttribute("#pause-button", "aria-label");
    for (const name of await sheetsOf(page)) {
      await page.waitForFunction(() => !document.querySelector("#clip").paused);
      await openSheet(page, name);
      await visibility(page, "hidden");
      assert.equal(await clipPaused(page), true, `put away with ${name} open, the clip pauses`);
      await visibility(page, "visible");
      await closeSheet(page, name);
      assert.equal(await clipPaused(page), false, `back with ${name} open, the clip plays`);
      assert.equal(await button(), "Pause", `the button agrees after ${name}`);
      await page.click("#pause-button");
      await openSheet(page, name);
      await visibility(page, "hidden");
      await visibility(page, "visible");
      await closeSheet(page, name);
      assert.equal(await clipPaused(page), true, `paused by hand, it stays paused through ${name}`);
      assert.equal(await button(), "Play", `the button agrees, paused, after ${name}`);
      await page.click("#pause-button");
    }
    return page;
  },

  async lock_screen_pause(browser) {
    // The lock screen's pause and play reach the same flag as the button.
    const fake = new Fake();
    const page = await open(browser, fake);
    await page.context().addInitScript(() => {
      window.__media = {};
      navigator.mediaSession.setActionHandler = (action, handler) => { window.__media[action] = handler; };
    });
    await page.reload();
    await startDeck(page);
    await loaded(page, fake, 4);
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    await page.evaluate(() => window.__media.pause());
    assert.equal(await clipPaused(page), true);
    assert.equal(await page.getAttribute("#pause-button", "aria-label"), "Play");
    await swipe(page, "like");
    await page.waitForTimeout(150);
    assert.equal(await clipPaused(page), true, "a lock screen pause holds across tracks");
    await page.evaluate(() => window.__media.play());
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    // From the lock screen, with the app put away, play plays.
    await page.evaluate(() => window.__media.pause());
    await visibility(page, "hidden");
    await page.evaluate(() => window.__media.play());
    await page.waitForFunction(() => !document.querySelector("#clip").paused);
    return page;
  },

  async pairing(browser) {
    const fake = new Fake();
    const page = await open(browser, fake, { paired: false });
    assert.equal(await page.$eval("#app", (el) => el.dataset.screen), "pair");
    await shot(page, "pair");
    await page.fill("#pair-code", "WRONG1");
    await page.click("#pair-submit");
    await page.waitForSelector("#pair-error:not([hidden])");
    assert.match(await page.textContent("#pair-error"), /not accepted/);
    assert.equal(await page.$eval("#app", (el) => el.dataset.screen), "pair");
    assert.equal(await page.evaluate(() => localStorage.getItem("swipe.token")), null);
    await page.fill("#pair-code", CODE);
    await page.click("#pair-submit");
    await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "start");
    assert.equal(await page.evaluate(() => localStorage.getItem("swipe.token")), TOKEN);
    await shot(page, "start");
    await startDeck(page);
    return page;
  },

  async revoked_token(browser) {
    const fake = new Fake();
    const page = await open(browser, fake, { token: "token-revoked" });
    await page.click("#start-button");
    await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "pair");
    assert.equal(await page.evaluate(() => localStorage.getItem("swipe.token")), null);
    return page;
  },

  async empty_deck(browser) {
    const fake = new Fake({ total: 0 });
    const page = await open(browser, fake);
    await page.click("#start-button");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "empty");
    assert.ok(await page.isVisible("#deck-empty"));
    assert.ok(!(await page.isVisible("#card")));
    await shot(page, "empty");
    return page;
  },

  async new_downloads(browser) {
    // U1068: New downloads sits above Whole library with the Mac's count; offline a
    // held track belongs to it by its day added, newest first; and empty, it says so.
    // The fake's days run January to April, every seventh none: March on is new.
    const since = "2026-03-01";
    const fake = new Fake();
    fake.newWindow = { days: 30, since, count: 17 };
    const page = await open(browser, fake, { packSize: 12 });
    await startDeck(page);
    await packed(page, 12);
    await page.click("#source-button");
    await page.waitForFunction(() => !document.querySelector("#new-choice").hidden
      && /on this phone/.test(document.querySelector("#new-count").textContent));
    const held = (await packRows(page)).map((row) => Number(row.content_id));
    const day = (n) => fake.track(n).added;
    const fresh = held.filter((n) => day(n) && day(n) >= since);
    assert.ok(fresh.length && fresh.length < held.length, `the pack holds some new tracks, ${fresh}`);
    assert.equal(await page.textContent("#new-count"), `17 new in the last 30 days, ${fresh.length} on this phone`);
    assert.ok(await page.$eval("#new-choice", (el) => el.nextElementSibling.dataset.playlist === ""),
      "New downloads sits above Whole library");
    await page.click("#screen-source [data-close]");
    // Offline: the count is the pack's, and the deck is the held new tracks, newest first.
    await offline(page, true);
    await page.click("#source-button");
    await page.waitForFunction((n) => document.querySelector("#new-count").textContent === `${n} on this phone`, fresh.length);
    assert.ok(!(await page.$eval("#new-choice", (el) => el.disabled)), "a source with tracks here can be chosen offline");
    await page.click("#new-choice");
    await page.waitForFunction(() => document.querySelector("#source-name").textContent === "New downloads");
    assert.equal(await page.evaluate(() => localStorage.getItem("swipe.order")), "newest", "it starts newest first");
    const newest = [...fresh].sort((a, b) => (day(a) === day(b) ? a - b : day(a) < day(b) ? 1 : -1)).map(String);
    await page.waitForFunction((id) => document.querySelector("#card").dataset.id === id, newest[0]);
    const seen = [];
    for (let i = 1; i < fresh.length; i += 1) seen.push(await swipe(page, "skip"));
    seen.push(await shownId(page));
    assert.deepEqual(seen, newest, "every held new track, newest first, and nothing older");
    const box = await page.locator("#card").boundingBox();
    await drag(page, 0, box.height * 0.45);
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck !== "card");
    // Online again: the deal names the source and the order, and no playlist, and
    // deals only new tracks.
    await offline(page, false);
    await page.evaluate(() => window.dispatchEvent(new Event("online")));
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card", null, { timeout: 30000 });
    const next = Number(await shownId(page));
    assert.ok(day(next) >= since && !held.includes(next), `a new track dealt online, ${next}`);
    const asked = fake.log.filter((r) => r.path === "/api/v1/deal" && /source=new/.test(r.query));
    assert.ok(asked.length && asked.every((r) => /order=newest/.test(r.query) && !/playlist=/.test(r.query)), "a deal for New downloads");
    // The order chosen after still applies, the shuffle sent by name.
    await page.click("#source-button");
    await page.click('#deck-order [data-order="shuffle"]');
    assert.equal(await page.getAttribute('#deck-order [data-order="shuffle"]', "aria-pressed"), "true");
    await page.click("#screen-source [data-close]");
    await page.evaluate(async () => {
      const api = await import("./api.js");
      const { wantedOrder } = await import("./pack.js");
      await api.deal(1, api.NEW_SOURCE, [], wantedOrder());
    });
    const last = fake.log.filter((r) => r.path === "/api/v1/deal").pop();
    assert.equal(last.query, "?count=1&order=shuffle&source=new", "the phone's order overrides newest");
    await shot(page, "new_downloads");
    // A Mac before U1068 names no window, and New downloads is not offered.
    const old = new Fake();
    const before = await open(browser, old, { packSize: 6 });
    await startDeck(before);
    await before.click("#source-button");
    await before.waitForSelector('#tree button[data-playlist="11"]', { state: "attached" });
    assert.ok(await before.$eval("#new-choice", (el) => el.hidden), "an older Mac offers no New downloads");
    await before.context().close();
    // A window with nothing in it says so in plain words.
    const none = new Fake();
    none.newWindow = { days: 30, since: "2027-01-01", count: 0 };
    const empty = await open(browser, none, { packSize: 6 });
    await startDeck(empty);
    await empty.click("#source-button");
    await empty.waitForFunction(() => /^0 new in the last 30 days/.test(document.querySelector("#new-count").textContent));
    await empty.click("#new-choice");
    await empty.waitForFunction(() => document.querySelector("#app").dataset.deck === "empty");
    assert.equal(await empty.textContent("#empty-title"), "Nothing new in the last 30 days");
    await shot(empty, "new_downloads_empty");
    await empty.context().close();
    return page;
  },

  async source_chooser(browser) {
    // The fake deals one sequence to every source, so a pack of twelve leaves it some.
    const fake = new Fake();
    const page = await open(browser, fake, { packSize: 12 });
    await startDeck(page);
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="11"]', { state: "attached" });
    await page.click("#tree summary");
    assert.ok(await page.$eval('#tree button[data-playlist="12"]', (b) => b.disabled), "a smart playlist cannot be dealt from");
    await shot(page, "source");
    await page.click('#tree button[data-playlist="11"]');
    // U1045: the deck shows Warm up's tracks already on the phone at once, and a
    // deal for Warm up fills the pack behind them.
    await page.waitForFunction(() => document.querySelector("#source-name").textContent === "Warm up");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    for (let i = 0; i < 200 && !fake.log.some((r) => /playlist=11/.test(r.query)); i += 1) await page.waitForTimeout(25);
    const deals = fake.log.filter((r) => r.path === "/api/v1/deal");
    assert.match(deals[deals.length - 1].query, /playlist=11/);
    assert.ok(!/playlist=/.test(deals[0].query), "the whole library is the default");
    // U1045: the switch lets nothing go; the deal that filled the full pack for Warm
    // up made room, and a later deal names what went (U1027).
    assert.ok(deals.every((r) => !/released=/.test(r.query)), "nothing is released at the switch");
    await page.waitForTimeout(500);
    const later = await swipeUntilReleased(page, fake);
    const named = new URLSearchParams(later[0].query.replace(/^\?/, "")).get("released");
    assert.ok(named && named.split(",").length >= 3, `the room made was named, ${later[0].query}`);
    assert.ok(later.length === 1, "a release is sent once");
    return page;
  },

  async deck_order(browser) {
    // U1046: the order is the phone's own. A change reorders the tracks already
    // on the phone at once, offline, by the day added, a day's tracks as they came
    // and a track with no day last; and the deals after it ask the Mac for it.
    const fake = new Fake();
    const page = await open(browser, fake, { packSize: 12 });
    await startDeck(page);
    await packed(page, 12);
    const held = (await packRows(page)).map((row) => Number(row.content_id)).sort((a, b) => a - b);
    const day = (n) => fake.track(n).added;
    const expect = (newest) => {
      const dated = held.filter((n) => day(n)).sort((a, b) => (day(a) === day(b) ? a - b
        : (day(a) < day(b)) === newest ? 1 : -1));
      return dated.concat(held.filter((n) => !day(n))).map(String);
    };
    assert.ok(held.some((n) => !day(n)), "the pack holds a track with no day");
    await offline(page, true);
    await page.click("#source-button");
    await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "source");
    assert.equal(await page.getAttribute('#deck-order [data-order="shuffle"]', "aria-pressed"), "true");
    const seen = async (order, newest) => {
      await page.click(`#deck-order [data-order="${order}"]`);
      assert.equal(await page.getAttribute(`#deck-order [data-order="${order}"]`, "aria-pressed"), "true");
      await page.click("#screen-source [data-close]");
      await page.waitForFunction((id) => document.querySelector("#app").dataset.deck === "card"
        && document.querySelector("#card").dataset.id === id, expect(newest)[0]);
      const order_ = [];
      for (let i = 0; i < 4; i += 1) {
        order_.push(await shownId(page));
        await swipe(page, "skip");
      }
      return order_;
    };
    assert.deepEqual(await seen("newest", true), expect(true).slice(0, 4));
    assert.equal(await page.evaluate(() => localStorage.getItem("swipe.order")), "newest");
    // What is left, the oldest first: the four skipped are answered and gone from the deck.
    await page.click("#source-button");
    await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "source");
    const answered = new Set(expect(true).slice(0, 4));
    const rest = expect(false).filter((id) => !answered.has(id));
    await page.click('#deck-order [data-order="oldest"]');
    await page.click("#screen-source [data-close]");
    await page.waitForFunction((id) => document.querySelector("#card").dataset.id === id, rest[0]);
    assert.equal(fake.log.filter((r) => r.path === "/api/v1/deal" && /order=/.test(r.query)).length, 0,
      "nothing was asked of the Mac offline");
    await offline(page, false);
    await fillNow(page);
    await noted(page, /Ready offline/);
    assert.ok(fake.log.some((r) => r.path === "/api/v1/deal" && /order=oldest/.test(r.query)),
      "a deal after the change asks the Mac for the order");
    assert.ok(fake.log.filter((r) => r.path === "/api/v1/deal").slice(0, 2).every((r) => !/order=/.test(r.query)),
      "the shuffle sends no order");
    return page;
  },

  async switch_midfill(browser) {
    // U1027: a switch while a deal is in flight lets go what that deal brought and
    // the pack never took, so every track dealt is held or named as released.
    const fake = new Fake({ delay: 120, total: 200 });
    const page = await open(browser, fake, { packSize: 30 });
    await startDeck(page);
    for (let i = 0; i < 400 && fake.dealt.length < 2; i += 1) await page.waitForTimeout(10);
    await page.waitForTimeout(200);
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="11"]', { state: "attached" });
    await page.click("#tree summary");
    await page.click('#tree button[data-playlist="11"]');
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    await page.waitForTimeout(3000);
    // What the room making let go is named on the next deal (U1045), and the last
    // room made waits for a deal still to come, so a track neither held nor named
    // is one let go from outside Warm up, never one of its own.
    const held = new Set((await packRows(page)).map((r) => String(r.content_id)));
    const deals = fake.log.filter((r) => r.path === "/api/v1/deal");
    const named = deals.flatMap((r) => (new URLSearchParams(r.query.replace(/^\?/, "")).get("released") || "")
      .split(",").filter(Boolean));
    assert.equal(new Set(named).size, named.length, "no row is named as released twice");
    const whole = fake.dealt.filter((d) => !/playlist=/.test(d.query)).flatMap((d) => d.ids);
    const stranded = whole.filter((id) => !held.has(id) && !named.includes(id));
    assert.ok(stranded.every((id) => Number(id) % 2 === 0), `only tracks outside Warm up were let go, ${stranded}`);
    return page;
  },

  async layout_narrow(browser) {
    for (const scheme of ["light", "dark"]) {
      const fake = new Fake();
      const page = await open(browser, fake, { width: 320, height: 568, scheme });
      await startDeck(page);
      await loaded(page, fake, 3);
      await page.waitForTimeout(300);
      const report = await page.evaluate(() => {
        const box = (s) => document.querySelector(s).getBoundingClientRect();
        const inside = (r) => r.left >= -0.5 && r.right <= innerWidth + 0.5 && r.top >= -0.5 && r.bottom <= innerHeight + 0.5;
        const parts = ["#card", "#vocals-yes", "#vocals-no", "#energy-low", "#energy-medium", "#energy-high",
          "#genre-verify", "#genre-change",
          '.act[data-kind="like"]', '.act[data-kind="dislike"]', '.act[data-kind="skip"]', '.act[data-kind="favorite"]', "#source-button", "#history-button"];
        return {
          overflow: document.documentElement.scrollWidth - innerWidth,
          outside: parts.filter((p) => !inside(box(p))),
          cardOverJudge: box("#card").bottom - box("#judge").top,
          judgeOverActions: box("#judge").bottom - box(".actions").top,
          coverWidth: box("#card .cover-wrap").width,
          background: getComputedStyle(document.body).backgroundColor,
        };
      });
      assert.ok(report.overflow <= 0, `no sideways scroll in ${scheme}, ${report.overflow}`);
      assert.deepEqual(report.outside, [], `everything on screen in ${scheme}`);
      assert.ok(report.cardOverJudge <= 0.5, `the card does not cover the buttons in ${scheme}`);
      assert.ok(report.judgeOverActions <= 0.5, `the buttons do not overlap in ${scheme}`);
      assert.ok(report.coverWidth >= 150, `the cover is still large in ${scheme}, ${report.coverWidth}`);
      const dark = scheme === "dark";
      const [r] = report.background.match(/\d+/g).map(Number);
      assert.equal(r < 80, dark, `the ${scheme} theme is applied, ${report.background}`);
      await shot(page, `deck-320-${scheme}`);
      await page.close();
    }
    return null;
  },

  async spacing(browser) {
    // U1032: the deck shares the height, with the four buttons near the bottom,
    // on a small, a common and a tall iPhone.
    let last = null;
    for (const [width, height] of [[375, 667], [393, 852], [430, 932]]) {
      const fake = new Fake();
      const page = await open(browser, fake, { width, height });
      await startDeck(page);
      await loaded(page, fake, 3);
      await page.waitForTimeout(300);
      const report = await page.evaluate(() => {
        const box = (s) => document.querySelector(s).getBoundingClientRect();
        return {
          below: innerHeight - box(".actions").bottom,
          cardToWave: box("#wave").top - box("#card").bottom,
          waveToJudge: box("#judge").top - box("#wave").bottom,
          rowGap: box("#energy-low").top - box("#vocals-yes").bottom,
          judgeToActions: box(".act.like").top - box("#judge").bottom,
          cover: box("#card .cover-wrap").width,
        };
      });
      const label = `${width}x${height}`;
      assert.ok(report.below <= 16, `the buttons sit near the bottom at ${label}, ${report.below}`);
      assert.ok(report.cardToWave >= 12, `the waveform keeps clear of the card at ${label}, ${report.cardToWave}`);
      const air = height >= 852 ? 13 : 10;
      assert.ok(report.waveToJudge >= air, `the answers keep clear of the waveform at ${label}, ${report.waveToJudge}`);
      assert.ok(report.rowGap >= 8, `the answer rows breathe at ${label}, ${report.rowGap}`);
      assert.ok(report.judgeToActions >= 12, `the buttons keep clear of the answers at ${label}, ${report.judgeToActions}`);
      assert.ok(report.cover >= 160, `the cover stays large at ${label}, ${report.cover}`);
      await shot(page, `spacing-${width}x${height}`);
      if (last) await last.close();
      last = page;
    }
    return last;
  },

  async frame_standalone(browser) {
    // U1032: an iPhone's Home Screen app that reports a viewport shorter than its
    // screen by its own top inset takes the screen's height; anything else keeps
    // the viewport's.
    const cases = [
      { name: "the island iPhone's short app", standalone: "ios", screenHeight: 852, height: 793, inset: 59, frame: 852 },
      { name: "a healthy app", standalone: "ios", screenHeight: 852, height: 852, inset: 59, frame: 852 },
      { name: "a Safari tab", standalone: false, screenHeight: 852, height: 793, inset: 59, frame: 793 },
      { name: "a keyboard", standalone: "ios", screenHeight: 852, height: 500, inset: 59, frame: 500 },
      { name: "landscape", standalone: "ios", screenHeight: 439, height: 380, width: 852, inset: 59, frame: 380 },
      { name: "an SE's in call bar", standalone: "ios", screenHeight: 667, height: 647, width: 375, inset: 20, frame: 647 },
      { name: "a short app by more than its inset", standalone: "ios", screenHeight: 852, height: 793, inset: 47, frame: 793 },
      { name: "an installed app elsewhere", standalone: "display", screenHeight: 900, height: 850, width: 520, inset: 50, frame: 850 },
    ];
    let last = null;
    for (const one of cases) {
      const fake = new Fake();
      const page = await open(browser, fake, { width: one.width || 393, height: one.height, standalone: one.standalone,
        screenHeight: one.screenHeight, insetTop: one.inset });
      await startDeck(page);
      await loaded(page, fake, 3);
      const frame = await page.evaluate(() => document.querySelector("#app").getBoundingClientRect().height);
      assert.equal(Math.round(frame), one.frame, `the frame is ${one.frame} tall for ${one.name}`);
      if (one.frame === 852 && one.height === 793) {
        // A turn to landscape and back clears the frame, then sets it again.
        await page.setViewportSize({ width: 852, height: 380 });
        await page.waitForTimeout(100);
        const turned = await page.evaluate(() => document.querySelector("#app").getBoundingClientRect().height);
        assert.equal(Math.round(turned), 380, "a turn to landscape clears the frame");
        await page.setViewportSize({ width: 393, height: 793 });
        await page.waitForTimeout(100);
        const back = await page.evaluate(() => document.querySelector("#app").getBoundingClientRect().height);
        assert.equal(Math.round(back), 852, "a turn back sets it again");
      }
      if (last) await last.close();
      last = page;
    }
    return last;
  },

  async top_inset(browser) {
    // U1020: in a Safari tab the top bar keeps below the status area, which reports
    // no inset there; the Home Screen app and other browsers keep to their inset.
    const cases = [
      { mode: "browser", ios: true, inset: 0, top: 62 },
      { mode: "browser", ios: true, inset: 59, top: 62 },
      { mode: "browser", ios: true, inset: 70, top: 70 },
      { mode: "standalone", ios: true, inset: 59, top: 59 },
      { mode: "standalone", ios: true, inset: 0, top: 0 },
      { mode: "browser", ios: false, inset: 0, top: 0 },
      { mode: "browser", ios: false, inset: 47, top: 47 },
    ];
    for (const one of cases) {
      const fake = new Fake({ css: one.ios ? webkitCss(one.mode) : null });
      const page = await open(browser, fake, { insetTop: one.inset });
      await startDeck(page);
      await loaded(page, fake, 3);
      const report = await page.evaluate(() => {
        const top = (s) => document.querySelector(s).getBoundingClientRect().top;
        return { bar: top(".topbar"), source: top("#source-button"), history: top("#history-button"),
          height: document.querySelector(".topbar").getBoundingClientRect().height,
          glow: getComputedStyle(document.querySelector("#app"), "::before").position };
      });
      const label = `${one.ios ? "Safari" : "Chromium"} ${one.mode}, inset ${one.inset}`;
      assert.equal(report.bar, one.top, `the top bar starts at ${one.top} in ${label}`);
      assert.ok(report.source >= one.top + 4 && report.history >= one.top + 4, `the controls sit below ${one.top} in ${label}`);
      assert.equal(report.height, 52, `the top bar keeps its height in ${label}`);
      assert.notEqual(report.glow, "fixed", `the glow is no fixed element Safari tints from in ${label}`);
      if (one.ios && one.mode === "browser" && one.inset === 0) await shot(page, "safari-tab-390");
      await page.close();
    }
    // A short phone in a Safari tab: the short rule still applies and everything fits.
    const fake = new Fake({ css: webkitCss("browser") });
    const page = await open(browser, fake, { width: 375, height: 553 });
    await startDeck(page);
    await loaded(page, fake, 3);
    await page.waitForTimeout(300);
    const report = await page.evaluate(() => {
      const box = (s) => document.querySelector(s).getBoundingClientRect();
      const parts = ["#card", "#vocals-yes", "#energy-low", "#energy-high", "#genre-verify", '.act[data-kind="like"]', "#source-button"];
      return { bar: box(".topbar"), outside: parts.filter((p) => box(p).bottom > innerHeight + 0.5),
        cardOverJudge: box("#card").bottom - box("#judge").top, cover: box("#card .cover-wrap").width };
    });
    assert.equal(report.bar.top, 62, "the short phone keeps the floor");
    assert.equal(report.bar.height, 44, "the short phone rule still applies");
    assert.deepEqual(report.outside, [], "everything is on screen on a short phone");
    assert.ok(report.cardOverJudge <= 0.5, "the card does not cover the buttons on a short phone");
    assert.ok(report.cover >= 120, `the cover is still large on a short phone, ${report.cover}`);
    await shot(page, "safari-tab-375-short");
    return page;
  },

  async topbar_above_glow(browser) {
    // U1043: the top bar is its own layer above the glow, and nothing filtered or
    // translucent is composited with it, in a Safari tab, the Home Screen app and
    // Chromium, light and dark.
    const cases = [
      { css: webkitCss("browser"), label: "Safari tab", insetTop: 0 },
      { css: webkitCss("standalone"), label: "Home Screen app", insetTop: 59 },
      { css: null, label: "Chromium", insetTop: null },
    ];
    for (const scheme of ["light", "dark"]) {
      for (const one of cases) {
        const fake = new Fake({ css: one.css });
        const page = await open(browser, fake, { scheme, insetTop: one.insetTop });
        await startDeck(page);
        await loaded(page, fake, 3);
        const report = await page.evaluate(() => {
          const app = document.querySelector("#app");
          const bar = document.querySelector(".topbar");
          const glow = getComputedStyle(app, "::before");
          const own = getComputedStyle(bar);
          const flat = (el) => {
            const style = getComputedStyle(el);
            const backdrop = style.backdropFilter || style.webkitBackdropFilter || "none";
            return style.filter === "none" && backdrop === "none" && Number(style.opacity) === 1;
          };
          const ancestors = [];
          for (let el = bar; el; el = el.parentElement) ancestors.push(el);
          return {
            position: own.position, z: own.zIndex, glowZ: glow.zIndex,
            glowFilter: glow.filter, glowBackdrop: glow.backdropFilter || glow.webkitBackdropFilter || "none",
            glowImage: glow.backgroundImage,
            notFlat: ancestors.filter((el) => !flat(el)).map((el) => el.id || el.className || el.tagName),
            isolated: getComputedStyle(app).isolation,
            parent: bar.parentElement.id,
          };
        });
        const label = `${one.label}, ${scheme}`;
        assert.equal(report.parent, "app", `the top bar sits directly in #app in ${label}`);
        assert.notEqual(report.position, "static", `the top bar is positioned in ${label}`);
        assert.ok(Number.isInteger(Number(report.z)) && report.z !== "auto", `the top bar has a z-index in ${label}`);
        assert.ok(Number(report.z) > Number(report.glowZ), `the top bar is above the glow in ${label}`);
        assert.ok(Number(report.z) >= 1, `the top bar is above the deck's flow in ${label}`);
        assert.equal(report.glowFilter, "none", `the glow carries no filter in ${label}`);
        assert.equal(report.glowBackdrop, "none", `the glow carries no backdrop filter in ${label}`);
        assert.match(report.glowImage, /^radial-gradient\(/, `the glow is still a radial light in ${label}`);
        assert.deepEqual(report.notFlat, [], `nothing filtered or translucent holds the top bar in ${label}`);
        assert.equal(report.isolated, "isolate", `#app keeps its own stacking context in ${label}`);
        // U1060: the element drawing each control's text and icon, and every
        // ancestor, has no filter, backdrop filter, mask or opacity under 1; the
        // glass is a layer behind it. Each sheet head's title and close too.
        const soft = (selectors) => {
          const flat = (el) => {
            const style = getComputedStyle(el);
            const backdrop = style.backdropFilter || style.webkitBackdropFilter || "none";
            const mask = style.maskImage || style.webkitMaskImage || "none";
            return style.filter === "none" && backdrop === "none" && mask === "none" && Number(style.opacity) === 1;
          };
          const out = [];
          for (const s of selectors) {
            const found = document.querySelector(s);
            if (!found) { out.push(`${s} missing`); continue; }
            // The svg and the words inside it draw the control too, so they are walked.
            const chain = [...found.querySelectorAll("*")];
            for (let el = found; el; el = el.parentElement) chain.push(el);
            for (const el of chain) {
              if (!flat(el)) out.push(`${s}: ${el.id || el.getAttribute("class") || el.tagName}`);
            }
          }
          return out;
        };
        const controls = ["#stats-button", "#source-button", "#pause-button", "#history-button"];
        assert.deepEqual(await page.evaluate(soft, controls), [], `no control's content is filtered, masked or translucent in ${label}`);
        if (one.label === "Safari tab") await shot(page, `topbar-sharp-${scheme}`);
        await page.click("#history-button");
        await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "history");
        await page.waitForTimeout(300);
        const heads = ["#history-title", "#screen-history .close"];
        assert.deepEqual(await page.evaluate(soft, heads), [], `no sheet head's content is filtered, masked or translucent in ${label}`);
        await page.close();
      }
    }
    return null;
  },

  async floating_glass(browser) {
    // U1044: the top controls are glass buttons over a soft veil reaching the
    // screen's top edge, a card dragged up passes under them, and each sheet's
    // list scrolls under its floating header; in a Safari tab, the Home Screen
    // app and Chromium, light and dark.
    const cases = [
      { css: webkitCss("browser"), label: "Safari tab", insetTop: 0, top: 62 },
      { css: webkitCss("standalone"), label: "Home Screen app", insetTop: 59, top: 59 },
      { css: null, label: "Chromium", insetTop: null, top: 0 },
    ];
    const glassOf = (selectors) => selectors.map((s) => {
      const el = document.querySelector(s);
      const style = getComputedStyle(el);
      const box = el.getBoundingClientRect();
      // U1060: the fill and the blur are on the layer behind the content.
      const glass = getComputedStyle(el, "::before");
      const tail = glass.backgroundColor.match(/\/\s*([\d.]+)\s*\)$/) || glass.backgroundColor.match(/^rgba\(.*,\s*([\d.]+)\)$/);
      return { s, backdrop: glass.backdropFilter || glass.webkitBackdropFilter || "none",
        alpha: tail ? Number(tail[1]) : 1, w: box.width, h: box.height, edge: style.borderTopStyle,
        behind: glass.position === "absolute" && Number(glass.zIndex) < 0 && style.isolation === "isolate",
        // The element's own fill is clear, so nothing covers the glass layer.
        clear: style.backgroundColor === "rgba(0, 0, 0, 0)" || style.backgroundColor === "transparent" };
    });
    const checkGlass = (rows, label) => {
      for (const row of rows) {
        assert.match(row.backdrop, /blur\(/, `${row.s} blurs what is behind it in ${label}`);
        assert.ok(row.alpha > 0.2 && row.alpha < 0.95, `${row.s} is translucent in ${label}, alpha ${row.alpha}`);
        assert.equal(row.edge, "solid", `${row.s} has its light edge in ${label}`);
        assert.ok(row.behind, `${row.s}'s glass sits behind its content in ${label}`);
        assert.ok(row.clear, `${row.s}'s own fill does not cover its glass in ${label}`);
        assert.ok(row.h >= 40 && row.w >= 40, `${row.s} is at least 40 px in ${label}, ${row.w} by ${row.h}`);
      }
    };
    for (const scheme of ["light", "dark"]) {
      for (const one of cases) {
        const label = `${one.label}, ${scheme}`;
        const fake = new Fake({ css: one.css });
        const page = await open(browser, fake, { scheme, insetTop: one.insetTop });
        await startDeck(page);
        await loaded(page, fake, 3);
        checkGlass(await page.evaluate(glassOf, ["#stats-button", "#source-button", "#pause-button", "#history-button"]), label);
        const veil = await page.evaluate(() => {
          const bar = document.querySelector(".topbar");
          const style = getComputedStyle(bar, "::before");
          const top = bar.getBoundingClientRect().top;
          return { position: style.position, backdrop: style.backdropFilter || style.webkitBackdropFilter || "none",
            reach: top + parseFloat(style.top), bottom: top + parseFloat(style.height) + parseFloat(style.top),
            barTop: top, barBottom: bar.getBoundingClientRect().bottom, pointer: style.pointerEvents,
            // U1057: where the mask stops being solid, read from its first stop.
            mask: style.maskImage && style.maskImage !== "none" ? style.maskImage : style.webkitMaskImage,
            fade: parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--veil-fade")),
            cardTop: document.querySelector("#card").getBoundingClientRect().top };
        });
        assert.equal(veil.barTop, one.top, `the top bar keeps its place in ${label}`);
        assert.equal(veil.position, "absolute", `the veil is absolute, never fixed, in ${label}`);
        assert.match(veil.backdrop, /blur\(/, `the veil blurs what passes under it in ${label}`);
        assert.ok(veil.reach <= 0.5, `the veil reaches the screen's top edge in ${label}, ${veil.reach}`);
        assert.ok(veil.bottom >= veil.barBottom, `the veil reaches the controls' foot in ${label}`);
        // U1057: solid down to the controls' foot, fading only below them, with the card's top under the fade.
        assert.match(veil.mask, /calc\(100% - (20px|var\(--veil-fade\))\)/, `the mask is solid to a fade length above the veil's end in ${label}, ${veil.mask}`);
        assert.ok(veil.fade >= 12, `the fade is a soft edge in ${label}, ${veil.fade}`);
        assert.ok(veil.bottom - veil.fade >= veil.barBottom - 0.5, `the veil is solid to the controls' foot in ${label}, ${veil.bottom - veil.fade} against ${veil.barBottom}`);
        assert.ok(veil.bottom > veil.barBottom + 10, `the fade is below the controls in ${label}`);
        assert.ok(veil.bottom - veil.fade <= veil.barBottom + 1, `the solid part ends at the controls' foot in ${label}`);
        assert.ok(veil.cardTop < veil.bottom, `the card's top passes under the fade in ${label}, ${veil.cardTop} against ${veil.bottom}`);
        assert.equal(veil.pointer, "none", `the veil takes no touches in ${label}`);

        // A card dragged up passes under the controls, then springs back.
        const before = await page.evaluate(() => {
          const card = document.querySelector("#card").getBoundingClientRect();
          const button = document.querySelector("#source-button").getBoundingClientRect();
          return { x: card.x + card.width / 2, y: card.y + card.height / 2, lift: card.top - button.top + 12,
            hx: button.x + button.width / 2, hy: button.y + button.height / 2 };
        });
        await page.mouse.move(before.x, before.y);
        await page.mouse.down();
        for (let i = 1; i <= 8; i += 1) await page.mouse.move(before.x, before.y - (before.lift * i) / 8);
        const under = await page.evaluate(([x, y]) => {
          const card = document.querySelector("#card").getBoundingClientRect();
          const hit = document.elementFromPoint(x, y);
          return { covered: card.top < y && card.left < x && card.right > x, onBar: !!hit && !!hit.closest(".topbar") };
        }, [before.hx, before.hy]);
        assert.ok(under.covered, `the dragged card reaches the source picker in ${label}`);
        assert.ok(under.onBar, `the source picker stays above a dragged card in ${label}`);
        if (one.label !== "Chromium") await shot(page, `glass-drag-${one.label === "Safari tab" ? "tab" : "app"}-${scheme}`);
        for (let i = 7; i >= 0; i -= 1) await page.mouse.move(before.x, before.y - (before.lift * i) / 8);
        await page.mouse.up();
        if (one.label !== "Chromium") await shot(page, `glass-deck-${one.label === "Safari tab" ? "tab" : "app"}-${scheme}`);

        // The history sheet: the body scrolls from the sheet's top, under a floating head.
        await page.click("#history-button");
        await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "history");
        await page.waitForTimeout(300);
        checkGlass(await page.evaluate(glassOf, ["#screen-history .close", "#history-title"]), `${label}, history`);
        const sheet = await page.evaluate(() => {
          const root = document.querySelector("#screen-history");
          const head = root.querySelector(".sheet-head").getBoundingClientRect();
          const body = root.querySelector(".sheet-body");
          const first = body.firstElementChild.getBoundingClientRect();
          const veil = getComputedStyle(root, "::before");
          return { sheetTop: root.getBoundingClientRect().top, bodyTop: body.getBoundingClientRect().top,
            headTop: head.top, headBottom: head.bottom, firstTop: first.top,
            veil: veil.backdropFilter || veil.webkitBackdropFilter || "none", veilPosition: veil.position,
            veilBottom: root.getBoundingClientRect().top + parseFloat(veil.top) + parseFloat(veil.height) };
        });
        assert.equal(sheet.bodyTop, sheet.sheetTop, `the list scrolls from the sheet's top in ${label}`);
        assert.equal(sheet.headTop, one.top, `the sheet's head floats at the top inset in ${label}`);
        assert.ok(sheet.firstTop >= sheet.headBottom, `at rest the first row starts below the head in ${label}`);
        // U1057: and below the veil's fade, so it is sharp at rest.
        assert.ok(sheet.firstTop >= sheet.veilBottom - 0.5, `at rest the first row starts below the fade in ${label}, ${sheet.firstTop} against ${sheet.veilBottom}`);
        assert.match(sheet.veil, /blur\(/, `the sheet's veil blurs the list under it in ${label}`);
        assert.equal(sheet.veilPosition, "absolute", `the sheet's veil is absolute in ${label}`);
        if (one.label !== "Chromium") await shot(page, `glass-history-${one.label === "Safari tab" ? "tab" : "app"}-${scheme}`);
        const scrolled = await page.evaluate(() => {
          const root = document.querySelector("#screen-history");
          const body = root.querySelector(".sheet-body");
          const filler = document.createElement("div");
          filler.id = "u1044-filler";
          filler.style.height = "2000px";
          filler.style.background = "repeating-linear-gradient(#d9822b 0 24px, transparent 24px 48px)";
          body.prepend(filler);
          body.scrollTop = 400;
          const head = root.querySelector(".sheet-head").getBoundingClientRect();
          const title = root.querySelector("h2").getBoundingClientRect();
          const close = root.querySelector(".close").getBoundingClientRect();
          const stack = document.elementsFromPoint((title.right + close.left) / 2, head.top + head.height / 2);
          return { under: stack.some((el) => el.id === "u1044-filler"), scrollTop: body.scrollTop };
        });
        assert.ok(scrolled.scrollTop > 0, `the history sheet scrolls in ${label}`);
        assert.ok(scrolled.under, `a scrolled list passes under the sheet's head in ${label}`);
        if (one.label !== "Chromium") await shot(page, `glass-scrolled-${one.label === "Safari tab" ? "tab" : "app"}-${scheme}`);
        // The genre sheet's first row sits right at its head's foot: never under it.
        await page.click("#screen-history .close");
        await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "deck");
        await page.click("#genre-change");
        await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "genres");
        await page.waitForTimeout(300);
        const genres = await page.evaluate(() => {
          const root = document.querySelector("#screen-genres");
          return { headBottom: root.querySelector(".sheet-head").getBoundingClientRect().bottom,
            firstTop: root.querySelector(".sheet-body").firstElementChild.getBoundingClientRect().top,
            fade: parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--veil-fade")) };
        });
        assert.ok(genres.firstTop >= genres.headBottom + genres.fade - 0.5, `at rest the first genre starts below the head and its fade in ${label}`);
        assert.deepEqual(page.errors, [], `no script error in ${label}`);
        await page.close();
      }
    }
    return null;
  },

  async stats_page(browser) {
    // U1048: the Stats sheet counts the swipes and answers given here, an undo
    // taken off its day; the Deletes waiting add the unsent ones and the Mac's
    // count, kept for offline with its age; storage shows the clips and a ring.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 3);
    // The deck shows no status line now; the Stats button carries it.
    assert.equal(await page.$eval("#notice", (el) => getComputedStyle(el).display), "none", "no status line on the deck");
    await page.click("#energy-high");
    await page.click("#vocals-yes");
    await page.click("#vocals-no");
    const verified = await page.evaluate(() => document.querySelector("#genre-label").textContent);
    await page.click("#genre-verify");
    await swipe(page, "like");
    await swipe(page, "like");
    await swipe(page, "dislike");
    await swipe(page, "skip");
    await swipe(page, "favorite");
    await swipe(page, "dislike");
    // The quick undo takes the last Delete back, and its count with it.
    await page.click("#quick-undo-button");
    fake.approval = { waiting: true, digest: "d1", counts: { remove: 7, favourite: 0, genres: 0, vocals: 0 } };
    // The fake origin is not a secure context, so the browser gives no storage
    // estimate here; a phone's is stood in for.
    await page.evaluate(() => Object.defineProperty(navigator, "storage", { configurable: true,
      value: { estimate: async () => ({ usage: 52e6, quota: 2e9 }), persisted: async () => true } }));
    await page.click("#stats-button");
    await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "stats");
    await page.waitForFunction(() => /^7 at the Mac/.test(document.querySelector("#removal-mac").textContent));
    const read = () => page.evaluate(() => ({
      legend: [...document.querySelectorAll("#swipe-legend li")].map((li) => [li.dataset.kind, li.querySelector("strong").textContent]),
      sifted: document.querySelector("#swipe-donut .donut-figure").textContent,
      parts: document.querySelectorAll("#swipe-donut .donut-part").length,
      today: document.querySelector("#swipe-days .day:last-of-type").dataset.total,
      days: document.querySelectorAll("#swipe-days .day").length,
      energy: [...document.querySelectorAll("#energy-meters .meter")].map((m) => [m.querySelector(".meter-label").textContent, m.querySelector(".meter-value").textContent]),
      vocals: [...document.querySelectorAll("#vocal-meters .meter")].map((m) => [m.querySelector(".meter-label").textContent, m.querySelector(".meter-value").textContent]),
      genres: [...document.querySelectorAll("#genre-meters .meter")].map((m) => [m.querySelector(".meter-label").textContent, m.querySelector(".meter-value").textContent]),
      total: document.querySelector("#removal-total").textContent,
      phone: document.querySelector("#removal-phone").textContent,
      mac: document.querySelector("#removal-mac").textContent,
      storage: document.querySelector("#storage-lines").textContent,
      ring: !document.querySelector("#storage-ring").hidden && !!document.querySelector("#storage-ring svg"),
      macLine: document.querySelector("#stats-mac").textContent,
    }));
    let shown = await read();
    assert.deepEqual(shown.legend, [["like", "2"], ["dislike", "1"], ["skip", "1"], ["favorite", "1"]], "each kind counted, the undone Delete taken off");
    assert.equal(shown.sifted, "5");
    assert.equal(shown.parts, 4, "four segments in the donut");
    assert.equal(shown.days, 14, "fourteen days of bars");
    assert.equal(shown.today, "5", "today's bar holds today's swipes");
    assert.deepEqual(shown.energy, [["Low", "0"], ["Med", "0"], ["High", "1"], ["Peak", "0"]], "the energy answer counted, Peak beside them (U1126)");
    assert.deepEqual(shown.vocals, [["Vocals", "0"], ["No vocals", "1"]], "a second vocals answer replaces the first");
    assert.deepEqual(shown.genres, [[verified, "1"]], "a verified genre counts as the track's genre");
    assert.match(shown.phone, /^[01] Deletes? on this phone/, "the unsent Deletes are counted on the phone");
    const onPhone = Number(shown.phone.split(" ")[0]);
    assert.equal(shown.total, String(onPhone + 7), "the total adds the phone's and the Mac's");
    assert.match(shown.storage, /MB of clips and covers/, "the clips' size is shown");
    assert.match(shown.storage, /tracks? ready offline/);
    assert.ok(shown.ring, "with an estimate, the ring shows");
    assert.match(shown.storage, /52\.0 MB used of 2\.0 GB the browser allows/, "the estimate is said in words too");
    assert.notEqual(shown.macLine, "", "the Mac's line is read in Stats");
    await shot(page, "stats-top");
    await page.$eval("#screen-stats .sheet-body", (b) => { b.scrollTop = 520; });
    await shot(page, "stats-scrolled");
    // Offline: the kept count shows with its age, never a zero.
    await page.click("#screen-stats .close");
    await offline(page, true);
    await page.click("#stats-button");
    await page.waitForFunction(() => /as of/.test(document.querySelector("#removal-mac").textContent));
    shown = await read();
    assert.match(shown.mac, /^7 at the Mac as of /, "offline the kept count shows with its age");
    await page.click("#screen-stats .close");
    await offline(page, false);
    // A refused read with nothing kept says the Mac's count is unknown.
    await page.evaluate(() => localStorage.removeItem("swipe.removals"));
    fake.approvalRefused = 503;
    await page.click("#stats-button");
    await page.waitForFunction(() => /unknown/.test(document.querySelector("#removal-mac").textContent));
    shown = await read();
    assert.match(shown.mac, /rekordbox is open on the Mac/);
    const phoneNow = Number(shown.phone.split(" ")[0]);
    assert.equal(shown.total, phoneNow ? `${phoneNow}+` : "?", "an unknown Mac count is never shown as nothing");
    // Any other refusal says the Mac's own words, never rekordbox.
    await page.click("#screen-stats .close");
    fake.approvalMessage = "there is no rekordbox database";
    await page.click("#stats-button");
    await page.waitForFunction(() => /no rekordbox database/.test(document.querySelector("#removal-mac").textContent));
    fake.approvalRefused = 0;
    await page.click("#screen-stats .close");
    // History's Undo of a Delete takes it off today's count.
    await swipe(page, "dislike");
    await page.click("#history-button");
    await page.waitForFunction(() => document.querySelector("#history-list .undo"));
    await page.click("#history-list .undo");
    await page.click("#screen-history .close");
    await page.click("#stats-button");
    await page.waitForFunction(() => document.querySelector("#swipe-legend li[data-kind=dislike] strong").textContent === "1");
    await page.click("#screen-stats .close");
    await page.waitForFunction(() => document.querySelector("#app").dataset.screen === "deck");
    return page;
  },

  async stats_no_estimate(browser) {
    // U1048: a browser with no storage estimate shows the clips' size and no ring.
    const fake = new Fake();
    const page = await open(browser, fake);
    await page.evaluate(() => Object.defineProperty(navigator, "storage", { configurable: true,
      value: { persisted: async () => false } }));
    await startDeck(page);
    await loaded(page, fake, 3);
    await page.click("#stats-button");
    await page.waitForFunction(() => /MB of clips/.test(document.querySelector("#storage-lines").textContent));
    assert.equal(await page.$eval("#storage-ring", (el) => el.hidden), true, "no ring without an estimate");
    assert.doesNotMatch(await page.$eval("#storage-lines", (el) => el.textContent), /allows/, "no made up quota");
    return page;
  },

  async stats_tally(browser) {
    // U1048: the tally's day keys, its undo from the day given, and its cap.
    const fake = new Fake();
    const page = await open(browser, fake);
    const result = await page.evaluate(async () => {
      const stats = await import("./stats.js");
      const store = new Map();
      const storage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) };
      const yesterday = new Date(Date.now() - 86400000).toISOString();
      stats.take({ kind: "like", phone_time: yesterday, content_id: "1" }, {}, storage);
      stats.take({ kind: "like", phone_time: new Date().toISOString(), content_id: "2" }, {}, storage);
      stats.untake({ kind: "like", phone_time: yesterday, content_id: "1" }, storage);
      const afterUndo = stats.summary(stats.readTally(storage));
      stats.take({ kind: "genre", value: "verified", content_id: "9" }, { genre: "Techno" }, storage);
      for (let i = 0; i < stats.TRACKS_MAX + 5; i += 1) stats.take({ kind: "energy", value: "low", content_id: String(1000 + i) }, {}, storage);
      const tally = stats.readTally(storage);
      // A swipe's undo finds the day it was counted on even when its time reads as another day
      // (the phone's time zone changed on a flight).
      stats.take({ kind: "skip", id: "s1", phone_time: yesterday, content_id: "3" }, {}, storage);
      stats.untake({ kind: "skip", id: "s1", phone_time: new Date().toISOString(), content_id: "3" }, storage);
      const movedUndo = stats.summary(stats.readTally(storage)).days[12].byKind.skip;
      // An undone answer takes off only its own, and the one before counts again.
      stats.take({ kind: "vocals", id: "a", value: "yes", content_id: "5" }, {}, storage);
      stats.take({ kind: "vocals", id: "b", value: "no", content_id: "5" }, {}, storage);
      stats.untake({ kind: "vocals", id: "b", value: "no", content_id: "5" }, storage);
      const restored = stats.summary(stats.readTally(storage)).vocals;
      stats.untake({ kind: "vocals", id: "zz", value: "yes", content_id: "5" }, storage);
      const untouched = stats.summary(stats.readTally(storage)).vocals;
      return { movedUndo, restored, untouched, yesterday: afterUndo.days[12].total, today: afterUndo.today, kept: Object.keys(tally.tracks).length,
        genreGone: !("t9" in tally.tracks), newest: `t${1000 + stats.TRACKS_MAX + 4}` in tally.tracks, max: stats.TRACKS_MAX,
        key: stats.dayKey(new Date(2026, 11, 4, 23, 30)) };
    });
    assert.equal(result.yesterday, 0, "the undo came off the day it was given");
    assert.equal(result.movedUndo, 0, "the undo found the day the swipe was counted on");
    assert.deepEqual(result.restored, { yes: 1, no: 0 }, "the answer before an undone one counts again");
    assert.deepEqual(result.untouched, { yes: 1, no: 0 }, "an undo of another answer leaves this one");
    assert.equal(result.today, 1);
    assert.equal(result.kept, result.max, "the tracks kept are capped");
    assert.ok(result.genreGone && result.newest, "the oldest are dropped first");
    assert.equal(result.key, "2026-12-04", "a day is the phone's own calendar day");
    return page;
  },

  async screens(browser) {
    // A screenshot of each screen at a common iPhone width, for the record.
    for (const scheme of ["light", "dark"]) {
      const fake = new Fake();
      const page = await open(browser, fake, { scheme });
      await startDeck(page);
      await loaded(page, fake, 3);
      await page.waitForTimeout(500);
      await shot(page, `deck-${scheme}`);
      const box = await page.locator("#card").boundingBox();
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.down();
      await page.mouse.move(box.x + box.width / 2 + 90, box.y + box.height / 2 + 10);
      await shot(page, `drag-like-${scheme}`);
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.up();
      await page.waitForTimeout(300);
      await page.click("#vocals-yes");
      await page.click("#genre-change");
      await page.waitForSelector("#genre-list button");
      await shot(page, `genres-${scheme}`);
      await page.click("#screen-genres [data-close]");
      await swipe(page, "like");
      await page.click("#history-button");
      await page.waitForSelector("#history-list li");
      await shot(page, `history-${scheme}`);
      await page.close();
    }
    return null;
  },

  // U1042: an answer is never lost silently.

  async unsaved_stops(browser) {
    // Neither store takes the answer: the deck stops at once and says how many are
    // unsaved, History counts them, and Try again saves them once a store takes them.
    const fake = new Fake();
    const page = await open(browser, fake);
    await failStores(page, "ls,db");
    await startDeck(page);
    await loaded(page, fake, 3);
    const id = await swipe(page, "like");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "unsaved");
    const line = await page.textContent("#unsaved-line");
    assert.match(line, /^Answers cannot be saved on this phone: 1 answer unsaved\./);
    assert.ok(await page.isVisible("#unsaved-retry"), "Try again is offered");
    assert.ok(!(await page.isVisible("#card")), "no card is dealt while an answer is unsaved");
    assert.ok(await page.$eval('.act[data-kind="like"]', (b) => b.disabled), "the answer buttons are off");
    await page.click("#history-button");
    assert.match(await page.textContent("#unsent-note"), /^1 answer not yet on the Mac; 1 change not saved on this phone\./);
    await page.click("#screen-history [data-close]");
    await page.evaluate(() => sessionStorage.setItem("outbox-fail", "db"));
    await page.click("#unsaved-retry");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    assert.deepEqual((await outbox(page)).map((one) => one.answer.content_id), [id], "saved once a store took it");
    return page;
  },

  async unsaved_one_store(browser) {
    // localStorage refuses but IndexedDB takes each answer: the deck deals on, and
    // a start with localStorage back restores every answer from IndexedDB.
    const fake = new Fake();
    const page = await open(browser, fake);
    await failStores(page, "ls");
    await startDeck(page);
    await loaded(page, fake, 3);
    for (const kind of ["like", "dislike"]) await swipe(page, kind);
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    assert.deepEqual(await outbox(page), [], "localStorage took nothing");
    const held = await outboxDb(page);
    assert.equal(held.length, 2, "IndexedDB holds both");
    await failStores(page, "");
    for (let i = 0; i < 100 && (await outbox(page)).length < 2; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(ids(await outbox(page)), ids(held), "the start wrote the union back to localStorage");
    return page;
  },

  async idb_missing(browser) {
    // No IndexedDB for the outbox: localStorage alone saves, and the deck deals on.
    const fake = new Fake();
    const page = await open(browser, fake);
    await failStores(page, "db");
    await startDeck(page);
    await loaded(page, fake, 3);
    for (const kind of ["skip", "favorite"]) await swipe(page, kind);
    assert.equal(await deckState(page), "card", "the deck deals on");
    await page.reload();
    assert.equal((await outbox(page)).length, 2, "localStorage kept both");
    return page;
  },

  async one_store_cleared(browser) {
    // Either store cleared between starts: every answer comes back from the other,
    // and an answer the Mac read back leaves both.
    const fake = new Fake({ total: 12 });
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await packed(page, 12);
    await offline(page, true);
    for (const kind of ["like", "dislike", "skip"]) await swipe(page, kind);
    for (let i = 0; i < 100 && (await outboxDb(page)).length < 3; i += 1) await page.waitForTimeout(20);
    const given = ids(await outbox(page));
    assert.deepEqual(ids(await outboxDb(page)), given, "both stores hold every answer");
    await page.evaluate(() => localStorage.removeItem("swipe.outbox"));
    await page.reload();
    for (let i = 0; i < 100 && (await outbox(page)).length < 3; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(ids(await outbox(page)), given, "localStorage cleared: IndexedDB restored them");
    await page.evaluate(() => new Promise((resolve, reject) => {
      const request = indexedDB.deleteDatabase("swipe-outbox");
      request.onsuccess = resolve; request.onerror = reject; request.onblocked = resolve;
    }));
    await page.reload();
    for (let i = 0; i < 100 && (await outboxDb(page)).length < 3; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(ids(await outboxDb(page)), given, "IndexedDB cleared: localStorage restored it");
    await offline(page, false);
    await page.clock.fastForward(11000);
    await settle(page, fake, 3);
    for (let i = 0; i < 100 && ((await outbox(page)).length || (await outboxDb(page)).length); i += 1) await page.waitForTimeout(20);
    assert.deepEqual(await outbox(page), [], "read back: gone from localStorage");
    const gone = await page.evaluate(() => JSON.parse(localStorage.getItem("swipe.outbox.gone") || "[]"));
    assert.ok(given.every((one) => gone.includes(one)), "a read back answer is remembered as gone");
    assert.deepEqual(await outboxDb(page), [], "read back: gone from IndexedDB");
    assert.equal(fake.recorded.length, 3);
    return page;
  },

  async undone_stays_gone(browser) {
    // An undo IndexedDB never took: the start reads the answer as gone from
    // localStorage's list and takes it out of IndexedDB too, never back to the Mac.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 3);
    await swipe(page, "dislike");
    for (let i = 0; i < 100 && (await outboxDb(page)).length < 1; i += 1) await page.waitForTimeout(20);
    await page.evaluate(() => sessionStorage.setItem("outbox-fail", "dbwrite"));
    await page.click("#quick-undo-button");
    await page.waitForTimeout(100);
    assert.deepEqual(await outbox(page), [], "the undo left localStorage");
    assert.equal((await outboxDb(page)).length, 1, "IndexedDB lags behind the undo");
    await failStores(page, "");
    for (let i = 0; i < 100 && (await outboxDb(page)).length; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(await outbox(page), [], "the undone answer does not come back");
    assert.deepEqual(await outboxDb(page), [], "and leaves IndexedDB too");
    await page.clock.fastForward(11000);
    await page.waitForTimeout(200);
    assert.deepEqual(fake.sent(), [], "it is never sent");
    return page;
  },

  async undo_unsaved_stops(browser) {
    // An undo neither store takes stops the deck as an unsaved answer does, and
    // once Try again saves it the undone answer never reaches the Mac.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 3);
    await swipe(page, "dislike");
    for (let i = 0; i < 100 && (await outboxDb(page)).length < 1; i += 1) await page.waitForTimeout(20);
    await page.evaluate(() => sessionStorage.setItem("outbox-fail", "lsall,dbwrite"));
    await page.click("#quick-undo-button");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "unsaved");
    assert.match(await page.textContent("#unsaved-line"),
      /^Answers cannot be saved on this phone: 1 answer unsaved\..*leaving Sift sends an answer you took back\.$/);
    await page.evaluate(() => sessionStorage.setItem("outbox-fail", ""));
    await page.click("#unsaved-retry");
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    await page.reload();
    await page.waitForTimeout(200);
    assert.deepEqual(await outbox(page), [], "the undo was saved");
    await page.clock.fastForward(11000);
    await page.waitForTimeout(300);
    assert.deepEqual(fake.sent(), [], "the undone dislike never reaches the Mac");
    return page;
  },

  async undo_one_store(browser) {
    // One store refusing: an undo the other took leaves the deck dealing, and the
    // undone answer is never sent after a restart.
    for (const cue of ["lsall", "dbwrite"]) {
      const fake = new Fake();
      const page = await open(browser, fake);
      await startDeck(page);
      await loaded(page, fake, 3);
      await page.evaluate((c) => sessionStorage.setItem("outbox-fail", c), cue);
      await swipe(page, "dislike");
      await page.waitForTimeout(200);
      await page.click("#quick-undo-button");
      await page.waitForTimeout(300);
      assert.equal(await deckState(page), "card", `the deck deals on with ${cue} refusing`);
      await page.reload();
      await page.waitForTimeout(300);
      await page.clock.fastForward(11000);
      await page.waitForTimeout(300);
      assert.deepEqual(fake.sent(), [], `the undone answer is not sent with ${cue} refusing`);
      assert.deepEqual(page.errors, []);
      await page.close();
    }
    return null;
  },

  async db_cleared_counts_again(browser) {
    // localStorage refusing, the browser clears the outbox's database: what it held
    // is no longer counted as saved, and the reopened database takes every answer again.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 5);
    await page.evaluate(() => sessionStorage.setItem("outbox-fail", "ls"));
    await swipe(page, "skip");
    await swipe(page, "like");
    for (let i = 0; i < 100 && (await outboxDb(page)).length < 2; i += 1) await page.waitForTimeout(20);
    // The deck says the answers are lost and then saved again: read the database only
    // after that, since the clearing closes a connection opened while it runs (U1228).
    await page.evaluate(() => {
      const app = document.querySelector("#app");
      window.decks = [];
      new MutationObserver(() => window.decks.push(app.dataset.deck)).observe(app, { attributeFilter: ["data-deck"] });
    });
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Storage.clearDataForOrigin", { origin: await page.evaluate(() => location.origin), storageTypes: "indexeddb" });
    await page.waitForFunction(() => window.decks.includes("unsaved") && window.decks.at(-1) === "card");
    assert.equal((await outboxDb(page)).length, 2, "the reopened database holds both answers again");
    await swipe(page, "favorite");
    for (let i = 0; i < 100 && (await outboxDb(page)).length < 3; i += 1) await page.waitForTimeout(20);
    assert.equal(await deckState(page), "card");
    await failStores(page, "");
    // The start joins the two stores after the page has loaded (U1228).
    await page.waitForFunction(() => JSON.parse(localStorage.getItem("swipe.outbox") || "[]").length >= 3);
    assert.equal((await outbox(page)).length, 3, "a start finds every answer");
    return page;
  },

  async prune_waits_for_merge(browser) {
    // An answer only IndexedDB holds keeps its clip through the start's prune.
    const fake = new Fake({ total: 12 });
    const page = await open(browser, fake, { origin: SECURE });
    await controlled(page);
    await startDeck(page);
    await packed(page, 12);
    await offline(page, true);
    await swipe(page, "dislike");
    for (let i = 0; i < 100 && (await outboxDb(page)).length < 1; i += 1) await page.waitForTimeout(20);
    const answerId = (await outbox(page))[0].answer.id;
    assert.ok((await packRows(page)).some((r) => r.answer === answerId), "the clip is held");
    await page.evaluate(() => localStorage.removeItem("swipe.outbox"));
    await page.reload();
    for (let i = 0; i < 100 && (await outbox(page)).length < 1; i += 1) await page.waitForTimeout(20);
    await page.waitForTimeout(500);
    assert.ok((await packRows(page)).some((r) => r.answer === answerId), "the start's prune kept its clip");
    return page;
  },

  async db_closed_reopens(browser) {
    // The browser clears the outbox's database mid session: the next answer
    // opens it afresh and both stores hold every answer again.
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await loaded(page, fake, 4);
    await swipe(page, "skip");
    for (let i = 0; i < 100 && (await outboxDb(page)).length < 1; i += 1) await page.waitForTimeout(20);
    await page.evaluate(() => new Promise((resolve) => {
      const request = indexedDB.deleteDatabase("swipe-outbox");
      request.onsuccess = resolve; request.onerror = resolve; request.onblocked = resolve;
    }));
    await page.waitForTimeout(100);
    await swipe(page, "like");
    await swipe(page, "skip");
    for (let i = 0; i < 100 && (await outboxDb(page)).length < 3; i += 1) await page.waitForTimeout(20);
    assert.deepEqual(ids(await outboxDb(page)), ids(await outbox(page)), "IndexedDB holds every answer again");
    return page;
  },

  async tab_warning(browser) {
    // In a tab the start says the browser may clear answers and how to keep them,
    // and Fill now says it as it packs; from the Home Screen neither does.
    const fake = new Fake({ total: 20 });
    const page = await open(browser, fake, { packSize: 100 });
    assert.ok(await page.isVisible("#tab-note"), "a tab start shows the Home Screen line");
    assert.match(await page.textContent("#tab-note"), /may clear answers not yet on the Mac.*Add to Home Screen/);
    await startDeck(page);
    await fillNow(page);
    await noted(page, /Ready offline/);
    assert.ok(await page.isVisible("#fill-tab-note"), "Fill now says it in a tab");
    assert.equal(await page.textContent("#fill-tab-note"), await page.textContent("#tab-note"));
    const home = await open(browser, new Fake({ total: 20 }), { standalone: "ios", packSize: 100 });
    assert.ok(await home.$eval("#tab-note", (el) => el.hidden), "a Home Screen start does not");
    assert.ok(!(await page.$eval("#tab-note", (el) => el.hidden)));
    await startDeck(home);
    await fillNow(home);
    await noted(home, /Ready offline/);
    assert.ok(await home.$eval("#fill-tab-note", (el) => el.hidden), "nor does its Fill now");
    assert.deepEqual(home.errors, []);
    return page;
  },

  async persisted_shown(browser) {
    // Whether the browser keeps Sift's storage shows beside Ready offline and beside
    // History's count of answers not yet on the Mac, which matches the outbox.
    for (const granted of [false, true]) {
      const fake = new Fake();
      const page = await open(browser, fake, { origin: SECURE, persisted: granted });
      await startDeck(page);
      await loaded(page, fake, 3);
      await offline(page, true);
      for (const kind of ["like", "skip"]) await swipe(page, kind);
      await page.click("#history-button");
      await page.waitForFunction(() => /Sift's storage/.test(document.querySelector("#unsent-note").textContent));
      const note = await page.textContent("#unsent-note");
      assert.equal(note, `${(await outbox(page)).length} answers not yet on the Mac. `
        + (granted ? "The browser keeps Sift's storage." : "The browser may clear Sift's storage."));
      await page.waitForFunction(() => /^Ready offline/.test(document.querySelector("#storage-note").textContent));
      assert.match(await page.textContent("#storage-note"), granted ? /kept by the browser/ : /may be cleared by the browser/);
      await page.click("#screen-history [data-close]");
      assert.deepEqual(page.errors, []);
      if (!granted) await page.close();
      else return page;
    }
    return null;
  },
};

async function run(name) {
  const { chromium } = require("playwright");
  const browser = await chromium.launch();
  try {
    const scenario = scenarios[name];
    if (!scenario) throw new Error(`no scenario ${name}`);
    const page = await scenario(browser);
    if (page) {
      assert.deepEqual(page.errors, [], "no script error on the page");
      assert.deepEqual(page.fake.outside || [], [], "nothing is asked of any other host");
    }
  } finally {
    await browser.close();
  }
}

async function main() {
  const name = process.argv[2];
  if (name === "--list") { console.log(Object.keys(scenarios).join("\n")); return 0; }
  const names = name === "--all" ? Object.keys(scenarios) : [name];
  let failed = 0;
  for (const one of names) {
    try {
      await run(one);
      console.log(`pass ${one}`);
    } catch (error) {
      failed += 1;
      console.log(`FAIL ${one}`);
      console.error(error && error.stack ? error.stack : String(error));
    }
  }
  if (names.length > 1) console.log(`${names.length - failed} passed, ${failed} failed`);
  return failed ? 1 : 0;
}

main().then((code) => process.exit(code), (error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
