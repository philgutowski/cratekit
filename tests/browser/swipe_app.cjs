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
const TOKEN = "token-good";
const PHONE = "phone-1";
const CODE = "K7Q2XM";
const SHOTS = process.env.SWIPE_SHOTS || "";
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json" };

function silentWav() {
  const samples = 800;
  const buffer = Buffer.alloc(44 + samples, 128);
  buffer.write("RIFF", 0); buffer.writeUInt32LE(36 + samples, 4); buffer.write("WAVE", 8);
  buffer.write("fmt ", 12); buffer.writeUInt32LE(16, 16); buffer.writeUInt16LE(1, 20);
  buffer.writeUInt16LE(1, 22); buffer.writeUInt32LE(8000, 24); buffer.writeUInt32LE(8000, 28);
  buffer.writeUInt16LE(1, 32); buffer.writeUInt16LE(8, 34); buffer.write("data", 36);
  buffer.writeUInt32LE(samples, 40);
  return buffer;
}

function cover(id) {
  const hue = (Number(id) * 47) % 360;
  return Buffer.from(
    `<svg xmlns="http://www.w3.org/2000/svg" width="300" height="300"><rect width="300" height="300" fill="hsl(${hue} 60% 45%)"/><circle cx="150" cy="150" r="90" fill="hsl(${(hue + 90) % 360} 70% 70%)"/></svg>`);
}

const GENRES = ["Deep House", "Techno", "Minimal", "Breaks", "Disco"];

/** The fake service: what contract.json promises, recorded so a test can read it. */
class Fake {
  constructor({ total = 40, delay = 0, address = null, refuse = "", clipFails = false, failAnswers = [] } = {}) {
    this.total = total;
    this.failAnswers = failAnswers;
    this.clipFails = clipFails;
    this.refuse = refuse;
    this.address = address;
    this.next = 1;
    this.delay = delay;
    this.log = [];
    this.batches = [];
    this.recorded = [];
  }

  track(n) {
    return {
      content_id: String(n), artist: `Artist ${n}`, title: `Track number ${n}`,
      genre: n % 2 ? "Deep House" : "Techno", location: `/fixture/${n}.mp3`,
      vocals: n % 3 === 0 ? "yes" : "no", hand_vocals: null, favorite: false,
      clip: `/api/v1/clip/${n}`, cover: n % 5 === 0 ? null : `/api/v1/cover/${n}`,
      ...(this.address ? this.address(n) : {}),
    };
  }

  async handle(route) {
    const request = route.request();
    const url = new URL(request.url());
    const at = Date.now();
    this.paths = (this.paths || []).concat(url.pathname);
    if (!url.pathname.startsWith("/api/")) {
      const file = path.join(WEB, url.pathname === "/" ? "index.html" : url.pathname.slice(1));
      if (!file.startsWith(WEB) || !fs.existsSync(file)) return route.fulfill({ status: 404, body: "" });
      return route.fulfill({ status: 200, contentType: TYPES[path.extname(file)] || "application/octet-stream",
        body: fs.readFileSync(file) });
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
      const count = Number(url.searchParams.get("count"));
      const tracks = [];
      while (tracks.length < count && this.next <= this.total) tracks.push(this.track(this.next++));
      return json(200, { version: 1, left: this.total - this.next + 1, tracks });
    }
    let match = url.pathname.match(/^\/api\/v1\/clip\/(\d+)$/);
    if (match && this.clipFails) return refuse(500, "clip-unreadable");
    if (match) return route.fulfill({ status: 200, contentType: "audio/wav", body: silentWav() });
    match = url.pathname.match(/^\/api\/v1\/cover\/(\d+)$/);
    if (match) return route.fulfill({ status: 200, contentType: "image/svg+xml", body: cover(match[1]) });
    if (url.pathname === "/api/v1/genres") return json(200, { version: 1, taxonomy: "house", genres: GENRES });
    if (url.pathname === "/api/v1/playlists") {
      return json(200, { version: 1, items: [
        { id: "10", name: "Sets", kind: "folder", tracks: null, children: [
          { id: "11", name: "Warm up", kind: "playlist", tracks: 24, children: [] },
          { id: "12", name: "Recent", kind: "smart", tracks: null, children: [] },
        ] },
        { id: "13", name: "Digging", kind: "playlist", tracks: 80, children: [] },
      ] });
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
      return json(200, { version: 1, results });
    }
    if (url.pathname === "/api/v1/history") return json(200, { version: 1, answers: this.recorded });
    return refuse(404, "not-found");
  }

  sent() { return this.batches.flatMap((b) => b.answers); }

  recordedIds() { return this.recorded.map((r) => r.id); }
}

async function open(browser, fake, { paired = true, width = 390, height = 844, scheme = "light", token = TOKEN } = {}) {
  const context = await browser.newContext({ viewport: { width, height }, colorScheme: scheme, hasTouch: false });
  await context.route(`${ORIGIN}/**`, (route) => fake.handle(route));
  await context.route((url) => !url.href.startsWith(ORIGIN) && !url.protocol.startsWith("blob") && !url.protocol.startsWith("data"),
    (route) => { fake.outside = (fake.outside || []).concat(route.request().url()); return route.abort(); });
  if (paired) {
    await context.addInitScript(([t, p]) => {
      if (!localStorage.getItem("swipe.token")) { localStorage.setItem("swipe.token", t); localStorage.setItem("swipe.phone", p); }
    }, [token, PHONE]);
  }
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  page.fake = fake;
  page.errors = [];
  page.on("pageerror", (error) => page.errors.push(String(error)));
  await page.clock.install();
  await page.goto(`${ORIGIN}/`);
  return page;
}

async function startDeck(page) {
  await page.click("#start-button");
  await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
  return shownId(page);
}

const shownId = (page) => page.$eval("#card", (el) => (el.hidden ? "" : el.dataset.id));
const outbox = (page) => page.evaluate(() => JSON.parse(localStorage.getItem("swipe.outbox") || "[]"));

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

const scenarios = {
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
    const own = /^\/(?:$|[\w.]+\.(?:html|js|css)$|api\/v1\/)/;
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
    const fake = new Fake();
    const page = await open(browser, fake);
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
    const page = await open(browser, fake);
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

  async source_chooser(browser) {
    const fake = new Fake();
    const page = await open(browser, fake);
    await startDeck(page);
    await page.click("#source-button");
    await page.waitForSelector('#tree button[data-playlist="11"]', { state: "attached" });
    await page.click("#tree summary");
    assert.ok(await page.$eval('#tree button[data-playlist="12"]', (b) => b.disabled), "a smart playlist cannot be dealt from");
    await shot(page, "source");
    await page.click('#tree button[data-playlist="11"]');
    await page.waitForFunction(() => document.querySelector("#app").dataset.deck === "card");
    assert.equal(await page.textContent("#source-name"), "Warm up");
    const deals = fake.log.filter((r) => r.path === "/api/v1/deal");
    assert.match(deals[deals.length - 1].query, /playlist=11/);
    assert.ok(!/playlist=/.test(deals[0].query), "the whole library is the default");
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
        const parts = ["#card", "#vocals-yes", "#vocals-no", "#genre-verify", "#genre-change",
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
