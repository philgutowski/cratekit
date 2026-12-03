// The pack: the tracks this phone carries, each with its clip and cover, held in
// the browser's own storage (IndexedDB) so the deck plays with no connection. The
// answers live apart, in outbox.js, with their own lifetime: clearing the pack
// loses no answer. A track swiped stays in the pack, marked with its answer's id,
// until the Mac's reply names that answer as recorded; only that read back
// deletes its clip and cover, never the send.
//
// One pack serves every source (U1045): a track belongs to Whole library always,
// and to a playlist when it was dealt from it or the Mac's playlist tree names it
// a member, so choosing a playlist offline shows the tracks of it the phone holds.
// Choosing another source lets nothing go; only a deal for a full pack, or one at
// the margin the pack leaves the answers (U1047), makes room, letting go the
// oldest unanswered tracks outside the chosen source.

import * as api from "./api.js";

/** How many unanswered tracks the phone carries, unless its setting says otherwise. */
export const PACK_SIZE = 100;
/** How many tracks one deal asks for. */
export const DEAL_SIZE = 6;
/** The most rows one deal names as let go, the Mac's own bound (U1027). */
export const RELEASED_MAX = 1000;
/** How many one deal asks for while Fill now packs for a trip: the contract's largest. */
export const FILL_DEAL_SIZE = 50;
/** The sizes the History sheet offers; a thousand clips are about 450 MB at
 * thirty seconds, about 630 MB at 45 (U1049). */
export const PACK_SIZES = [100, 300, 600, 1000, 2000, 5000];
/** The setting that fills until the browser's estimate reaches the margin (U1047). */
export const FIT = "fit";
/** What "As many as fit" holds where the browser gives no estimate: the old largest. */
export const FIT_FALLBACK = 1000;
/** As many as fit has no size of its own: the margin or the Mac's end stops it. */
const FIT_CEILING = 1e6;
/** The space the pack always leaves the origin, so the outbox's answers (U1042)
 * have room: the greater of this and MARGIN_SHARE of the browser's quota. */
export const MARGIN_BYTES = 500e6;
export const MARGIN_SHARE = 0.1;
/** A track's clip and cover, counted before any is held to measure by. */
const TRACK_BYTES = 450e3;
/** Where the chosen size is kept; app.js writes it, this file only reads it. */
export const SIZE_KEY = "swipe.packSize";
/** The orders the deck may take (U1046): the Mac's shuffle, or by the day added. */
export const ORDERS = ["shuffle", "newest", "oldest"];
/** Where the chosen order is kept; app.js writes it, this file only reads it. */
export const ORDER_KEY = "swipe.order";
/** The outcomes of an answers reply that say the Mac holds the answer. */
export const READ_BACK = new Set(["recorded", "already recorded"]);

const DB_NAME = "swipe-pack";
const STORE = "tracks";
// The clips and covers, apart from the rows (version 2, U1022): every count and
// deal reads the rows, and a thousand clips read with them would be 450 MB at
// thirty seconds, 630 MB at 45 (U1049).
const MEDIA = "media";
// The unanswered rows in arrival order (version 3, U1047): a take walks it and
// reads only the rows it returns, a count reads no row at all.
const ORDER = "order";
const VERSION = 3;
const UNANSWERED = () => IDBKeyRange.bound(["", -Infinity], ["", Infinity]);

function done(request) {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

/** The phone's setting: a size, or FIT. */
export function wantedSetting() {
  let held = "";
  try { held = localStorage.getItem(SIZE_KEY) || ""; } catch { /* the default */ }
  if (held === FIT) return FIT;
  const size = Number(held);
  return Number.isInteger(size) && size > 0 ? size : PACK_SIZE;
}

/** The size the phone's setting asks for, or the default; as many as fit asks
 * for no size, the margin stopping it. */
export function wantedSize() {
  const setting = wantedSetting();
  return setting === FIT ? FIT_CEILING : setting;
}

/** What the browser says the origin uses and may use, with the margin the pack
 * leaves, or null when it says nothing usable. */
export async function room() {
  const storage = navigator.storage;
  if (!storage || !storage.estimate) return null;
  try {
    const { usage, quota } = await storage.estimate();
    if (!Number.isFinite(usage) || !Number.isFinite(quota) || quota <= 0) return null;
    return { usage, quota, margin: Math.max(MARGIN_BYTES, quota * MARGIN_SHARE) };
  } catch {
    return null;
  }
}

/** The order the phone's setting asks for, or the shuffle. */
export function wantedOrder() {
  let held = "";
  try { held = localStorage.getItem(ORDER_KEY) || ""; } catch { /* the default */ }
  return ORDERS.includes(held) ? held : "shuffle";
}

/** Rows in the order asked: as they arrived for the shuffle, else by the track's
 * day added, newest or oldest first, a day's rows as they arrived, no day last. */
export function ordered(rows, order) {
  const byArrival = [...rows].sort((a, b) => a.seq - b.seq);
  if (order !== "newest" && order !== "oldest") return byArrival;
  const day = (row) => (row.track && typeof row.track.added === "string" ? row.track.added : "");
  const dated = byArrival.filter((row) => day(row));
  const sign = order === "newest" ? -1 : 1;
  dated.sort((a, b) => (day(a) < day(b) ? -sign : day(a) > day(b) ? sign : 0));
  return dated.concat(byArrival.filter((row) => !day(row)));
}

export class Pack {
  constructor({ onChange = () => {} } = {}) {
    this.onChange = onChange;
    this.opening = null;
    // Set when the browser refused the space: the pack holds no more than it did.
    this.cap = 0;
    // Set when the browser refused space even after room was made (U1045).
    this.roomRefused = false;
    this.run = null;
    // Set by the last reading of the room: the margin left no space for a track.
    this.atMargin = false;
    // Set when the room, not the size, bounds the next deal.
    this.roomBound = false;
    // How many tracks the last reading of the room had space for, null with no reading.
    this.roomFit = null;
    // Set by Stop while Fill now runs (U1047).
    this.halted = false;
    this.exhausted = new Set();
    this.seq = Date.now();
    // Tracks swiped whose mark is not yet written: kept out of the deck at once,
    // since the write is a read and a put the deck may otherwise take between.
    this.gone = new Set();
    // Rows let go unanswered to make room for another source, named on the next
    // deal so the Mac drops their unanswered hold (U1027). Kept in memory only: a
    // release lost to a reload leaves the row held as it was before.
    this.released = new Set();
    // Each playlist's members by its id, from the Mac's tree (U1045); empty until read.
    this.members = new Map();
    // New downloads' first day, from the Mac's playlists reply (U1068); null until read.
    this.newSince = null;
    // The ids the deck holds in memory, never let go to make room (U1045); the
    // deck sets it, since a membership read later can move a shown card outside.
    this.showing = () => new Set();
  }

  /** The playlists' members from the Mac's tree: every plain playlist node's
   * `members`, replacing what was known, so a track the Mac no longer lists goes. */
  setMembers(items) {
    const members = new Map();
    const walk = (nodes) => {
      for (const node of nodes || []) {
        if (node && node.kind === "playlist" && Array.isArray(node.members)) {
          members.set(String(node.id), new Set(node.members.map(String)));
        }
        if (node && Array.isArray(node.children)) walk(node.children);
      }
    };
    walk(items);
    this.members = members;
  }

  /** New downloads as the Mac last gave it, `{days, since, count}`, or null (U1068). */
  setNew(window) {
    this.newSince = window && typeof window.since === "string" ? window.since : null;
  }

  /** Whether a held row belongs to this source: Whole library holds every row, a
   * playlist the rows dealt from it and those its members name, and New downloads
   * the rows added on or after its first day, by the day each carries (U1068). */
  holds(source, row) {
    if (source === "") return true;
    if (source === api.NEW_SOURCE && this.newSince) {
      const added = row.track ? row.track.added : row.added;
      return typeof added === "string" && added >= this.newSince;
    }
    if (row.source === source) return true;
    const members = this.members.get(source);
    return Boolean(members && members.has(row.content_id));
  }

  size() { return this.cap ? Math.min(this.cap, wantedSize()) : wantedSize(); }
  // The cap counts every row held, answered ones too: they take space until read back.

  open() {
    if (!this.opening) {
      this.opening = new Promise((resolve, reject) => {
        const request = indexedDB.open(DB_NAME, VERSION);
        request.onupgradeneeded = (event) => upgrade(request.result, request.transaction, event.oldVersion);
        request.onsuccess = () => {
          const db = request.result;
          // Storage cleared or deleted elsewhere: let it go, and open afresh next time.
          db.onversionchange = () => { db.close(); this.opening = null; };
          db.onclose = () => { this.opening = null; };
          resolve(db);
        };
        request.onerror = () => { this.opening = null; reject(request.error); };
      });
    }
    return this.opening;
  }

  async rows() {
    const db = await this.open();
    return done(db.transaction(STORE).objectStore(STORE).getAll());
  }

  async write(change) {
    const db = await this.open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction([STORE, MEDIA], "readwrite");
      tx.oncomplete = () => resolve();
      tx.onabort = () => reject(tx.error || new DOMException("aborted", "AbortError"));
      try { change(tx.objectStore(STORE), tx.objectStore(MEDIA)); } catch (error) { try { tx.abort(); } catch { /* gone */ } reject(error); }
    });
  }

  /** Change the rows matching a test, or delete them when the change returns null,
   * read and written in one transaction, so no other change lands between. */
  async update(test, change) {
    let count = 0;
    await this.write((store, media) => {
      const cursor = store.openCursor();
      cursor.onsuccess = () => {
        const at = cursor.result;
        if (!at) return;
        if (test(at.value)) {
          count += 1;
          const next = change(at.value);
          if (next) at.update(next); else { at.delete(); media.delete(at.value.content_id); }
        }
        at.continue();
      };
    });
    return count;
  }

  /** Unanswered tracks of this source in the order the setting asks (U1046), first
   * dealt first for the shuffle, not in `held`, with their media in memory. */
  async take(source, held, limit) {
    let rows = [];
    if (limit > 0) {
      // Walked in arrival order on the index (U1047): the shuffle ends at the last
      // row taken, an order by day added reads every unanswered row and sorts them.
      const order = wantedOrder();
      const all = order === "newest" || order === "oldest";
      const db = await this.open();
      await new Promise((resolve, reject) => {
        const cursor = db.transaction(STORE).objectStore(STORE).index(ORDER).openCursor(UNANSWERED());
        cursor.onerror = () => reject(cursor.error);
        cursor.onsuccess = () => {
          const at = cursor.result;
          if (!at) { resolve(); return; }
          const row = at.value;
          if (this.holds(source, row) && !held.has(row.content_id) && !this.gone.has(row.content_id)) rows.push(row);
          if (!all && rows.length >= limit) resolve(); else at.continue();
        };
      });
      rows = ordered(rows, order).slice(0, limit);
    }
    if (!rows.length) return [];
    // Only the clips taken are read, never the whole pack's.
    const db = await this.open();
    const store = db.transaction(MEDIA).objectStore(MEDIA);
    const media = await Promise.all(rows.map((row) => done(store.get(row.content_id))));
    return rows.flatMap((row, i) => {
      const one = media[i];
      if (!one || !one.clip) return [];
      // The blob is kept beside its address so the waveform reads its peaks (U1028).
      const clip = new Blob([one.clip.bytes], { type: one.clip.type });
      return [{
        ...row.track,
        clipBlob: clip,
        clipUrl: URL.createObjectURL(clip),
        coverUrl: one.cover ? URL.createObjectURL(new Blob([one.cover.bytes], { type: one.cover.type })) : "",
      }];
    });
  }

  async unanswered(source) {
    return (await this.counts([source])).get(source);
  }

  /** How many unanswered tracks each of these sources holds, read in one pass on
   * the index: Whole library is counted without reading a row (U1047). */
  async counts(sources) {
    const db = await this.open();
    const index = db.transaction(STORE).objectStore(STORE).index(ORDER);
    const whole = done(index.count(UNANSWERED()));
    let rows = [];
    if (sources.some((source) => source !== "")) {
      rows = await new Promise((resolve, reject) => {
        const found = [];
        const cursor = index.openCursor(UNANSWERED());
        cursor.onerror = () => reject(cursor.error);
        cursor.onsuccess = () => {
          const at = cursor.result;
          if (!at) { resolve(found); return; }
          found.push({ source: at.value.source, content_id: at.value.content_id,
            added: at.value.track ? at.value.track.added : null });
          at.continue();
        };
      });
    }
    const all = await whole;
    return new Map(sources.map((source) => [source,
      source === "" ? all : rows.filter((row) => this.holds(source, row)).length]));
  }

  /** A swipe was given: the track leaves the deck, its clip stays until read back. */
  answered(contentId, answerId) {
    const id = String(contentId);
    this.gone.add(id);
    return this.update((row) => row.content_id === id, (row) => ({ ...row, answer: answerId }))
      .finally(() => this.gone.delete(id));
  }

  /** The answer was taken back on the phone: the track returns to the deck. */
  unanswer(answerId) {
    return this.update((row) => row.answer === answerId, (row) => ({ ...row, answer: "" }));
  }

  /** The Mac's reply: a track whose answer it names as recorded leaves the phone. */
  readBack(results) {
    const held = new Set((results || []).filter((r) => READ_BACK.has(r.outcome)).map((r) => String(r.id)));
    if (!held.size) return Promise.resolve(0);
    // A pack that stopped at the margin has room again: the deck deals once more (U1047).
    return this.update((row) => row.answer && held.has(row.answer), () => null)
      .then((gone) => { if (gone && this.atMargin) this.onChange(); return gone; });
  }

  /** A row marked with an answer the outbox no longer holds was read back, or its
   * answer was lost with the outbox: either way its clip has nothing left to wait for. */
  prune(liveIds) {
    return this.update((row) => row.answer && !liveIds.has(row.answer), () => null);
  }

  /** Another source was chosen: a deal for the old one stops, and nothing held
   * goes, since one pack serves every source (U1045). */
  switchTo(source) {
    this.exhausted.delete(source);
    if (this.run && this.run.source !== source) this.run.stop = true;
    return Promise.resolve(0);
  }

  /** Make room for `count` new tracks of this source in a full pack: the oldest
   * unanswered tracks outside it go, each named on the next deal as let go, so
   * the Mac may deal it again (U1027). Read and deleted in one transaction. */
  async makeRoom(source, count) {
    const all = await this.rows();
    const rows = all.filter((row) => !row.answer);
    // A refused browser counts every row it stores, answered ones too.
    // At the margin (U1047), the tracks that do not fit go too.
    const tight = this.roomFit === null ? 0 : count - Math.max(0, this.roomFit);
    const over = Math.max(rows.length + count - this.size(), this.cap ? all.length + count - this.cap : 0, tight);
    if (over <= 0) return 0;
    const shown = this.showing();
    const go = new Set(rows.filter((row) => !this.holds(source, row) && !shown.has(row.content_id))
      .sort((a, b) => a.seq - b.seq).slice(0, over).map((row) => row.content_id));
    if (!go.size) return 0;
    const letGo = [];
    const dropped = await this.update((row) => go.has(row.content_id) && !row.answer && !this.gone.has(row.content_id),
      (row) => { letGo.push(String(row.content_id)); return null; });
    for (const id of letGo) this.released.add(id);
    return dropped;
  }

  /** What the browser says it keeps for this app, for the history to show. */
  async usage() {
    const rows = await this.rows().catch(() => []);
    const storage = navigator.storage || {};
    const kept = storage.persisted ? await storage.persisted().catch(() => false) : false;
    return {
      tracks: rows.filter((row) => !row.answer).length,
      waiting: rows.filter((row) => row.answer).length,
      // Counted from the clips stored, since a browser's estimate can be far off.
      bytes: rows.reduce((sum, row) => sum + (row.bytes || 0), 0),
      kept: Boolean(kept),
      size: this.size(),
      refused: Boolean(this.cap),
      // What the browser says, or null when it says nothing (U1047).
      room: await room(),
    };
  }

  /** Deal from the Mac until the pack holds its size of this source. Resolves at the
   * next deal stored, `{added}`, or with `{error}`, or `{added: 0, exhausted}` when
   * the Mac has nothing more, or `{added: 0}` when the pack is already full. */
  topUp(source, dealSize = DEAL_SIZE) {
    if (this.run && this.run.source !== source) this.run.stop = true;
    const run = !this.run || this.run.stop ? this.start(source) : this.run;
    // Fill now joins a top up already running and makes its deals larger.
    run.count = Math.max(run.count, dealSize);
    return new Promise((resolve) => run.waiters.push(resolve));
  }

  /** Fill now: deal in fifties until the pack holds its size of this source, telling
   * `onProgress` how many it holds after each deal. Resolves with why it stopped:
   * `full`, `exhausted` (the Mac has no more), `refused` (the browser's space), or
   * `error` with the Mac's refusal or its silence (status 0). */
  async fill(source, onProgress = () => {}) {
    // A press asks the Mac again: it may have cut more clips since it last had none.
    this.exhausted.delete(source);
    this.halted = false;
    for (;;) {
      const result = await this.topUp(source, FILL_DEAL_SIZE);
      const held = await this.unanswered(source).catch(() => 0);
      onProgress(held);
      if (this.halted) return { held, stop: "stopped" };
      if (result.added) continue;
      if (result.error) return { held, stop: "error", error: result.error };
      if (this.cap) return { held, stop: "refused" };
      if (this.atMargin) return { held, stop: "room" };
      if (result.exhausted || this.exhausted.has(source)) return { held, stop: "exhausted" };
      return { held, stop: "full" };
    }
  }

  /** Stop, while Fill now runs: the deal in flight is let go, what is held stays. */
  halt() {
    this.halted = true;
    if (this.run) this.run.stop = true;
  }

  start(source) {
    const run = { source, stop: false, waiters: [], count: DEAL_SIZE };
    const tell = (result) => {
      const waiting = run.waiters;
      run.waiters = [];
      for (const resolve of waiting) resolve(result);
    };
    this.run = run;
    (async () => {
      // Yield first, so the caller's waiter is in place before a run with nothing
      // to deal ends and tells nobody.
      await null;
      try {
        let short;
        while (!run.stop && !this.exhausted.has(source) && (short = await this.short(source)) > 0) {
          // A fill's fifty shrinks to what the pack is short of, never below an ordinary deal.
          const added = await this.dealOnce(source, run, Math.min(run.count, this.roomBound ? short : Math.max(short, DEAL_SIZE)));
          tell({ added, exhausted: this.exhausted.has(source) });
          if (added) this.onChange();
        }
      } catch (error) {
        tell({ added: 0, error });
      } finally {
        if (this.run === run) this.run = null;
        tell({ added: 0, exhausted: this.exhausted.has(source) });
      }
    })();
    return run;
  }

  /** How many tracks of this source the pack is short of its size, 0 when it is
   * full or the browser has refused it more space. */
  async short(source) {
    const rows = await this.rows();
    // A refused browser deals for this source only while rows outside it can make room.
    // Once room made was refused, a capped pack deals no more until the app opens again.
    if (this.cap && rows.length >= this.cap
      && (this.roomRefused || !rows.some((row) => !row.answer && !this.holds(source, row)))) return 0;
    const holding = rows.filter((row) => this.holds(source, row) && !row.answer).length;
    return this.fits(source, Math.max(0, this.size() - holding), rows, holding);
  }

  /** At most `short`, and no more than the browser's estimate holds above the
   * margin, for every size: the answers keep their room (U1047). With no estimate
   * as many as fit holds FIT_FALLBACK in all. A pack at the margin still deals
   * for a source holding less than an ordinary pack, making room as a full pack
   * does (U1045), so another source never waits on a deal that cannot come. */
  async fits(source, short, rows, holding) {
    this.atMargin = false;
    this.roomBound = false;
    this.roomFit = null;
    if (!short) return 0;
    const space = await room();
    let fit;
    if (space) {
      const held = rows.filter((row) => row.bytes > 0);
      const each = held.length ? held.reduce((sum, row) => sum + row.bytes, 0) / held.length : TRACK_BYTES;
      fit = Math.floor((space.quota - space.usage - space.margin) / Math.max(each, 1));
    } else if (wantedSetting() === FIT) {
      fit = FIT_FALLBACK - rows.filter((row) => !row.answer).length;
    } else {
      return short;
    }
    this.roomFit = fit;
    if (fit >= 1) {
      // Bound by the room, a deal asks for no more than fits, not an ordinary deal's six.
      this.roomBound = fit < short;
      return Math.min(short, fit);
    }
    const shown = this.showing();
    const spare = rows.some((row) => !row.answer && !this.holds(source, row) && !shown.has(row.content_id));
    const want = Math.max(0, (wantedSetting() === FIT ? PACK_SIZE : this.size()) - holding);
    if (spare && want) return Math.min(short, want);
    this.atMargin = true;
    return 0;
  }

  async dealOnce(source, run, count) {
    // Taken out while the deal is in flight, so a deal beside it never names them
    // again, and put back when no reply comes.
    const named = [...this.released].slice(0, RELEASED_MAX);
    for (const id of named) this.released.delete(id);
    let reply;
    try {
      reply = await api.deal(count, source, named, wantedOrder());
    } catch (error) {
      for (const id of named) this.released.add(id);
      throw error;
    }
    const have = new Set((await this.rows()).map((row) => row.content_id));
    const fresh = (reply.tracks || []).filter((t) => t && t.content_id && !have.has(String(t.content_id)));
    if (!fresh.length) { this.exhausted.add(source); return 0; }
    // The clips are read first, so a deal whose clips fail lets nothing go to make room.
    const loaded = [];
    for (const track of fresh) {
      // The source changed while this deal was in flight: what it dealt and the
      // pack never took is let go, to be named on the next deal.
      if (run.stop) { this.released.add(String(track.content_id)); continue; }
      const row = await fetchRow(track, source, this.seq += 1);
      if (row) loaded.push(row);
    }
    // A full pack makes room for this source before it takes the deal (U1045).
    // Once the browser has refused space, room is made one track at a time, so a
    // refusal costs at most the one track let go for it.
    const before = (await this.rows()).length;
    let made = !run.stop && loaded.length && !this.cap ? await this.makeRoom(source, loaded.length) : 0;
    let added = 0;
    // A deal reading the room stores no more than fits beside what was let go (U1047).
    const fitting = this.roomFit === null || this.cap ? Infinity : Math.max(0, this.roomFit) + made;
    for (const [at, row] of loaded.entries()) {
      if (run.stop || added >= fitting) { this.released.add(row.row.content_id); continue; }
      this.released.delete(row.row.content_id);
      if (this.cap) made += await this.makeRoom(source, 1);
      try {
        await this.write((store, media) => { media.put(row.media); store.put(row.row); });
      } catch (error) {
        if (!error || error.name !== "QuotaExceededError") throw error;
        // The browser refused the space: carry what is held, and deal no more.
        // What this deal brought and never stored is named as let go (U1045).
        for (const left of loaded.slice(at)) this.released.add(left.row.content_id);
        const held = (await this.rows()).length;
        // Room made and still refused: the browser gives no space back for what
        // went, so the cap stays where it was and no further room is made.
        if (made) this.roomRefused = true;
        this.cap = Math.max(1, made ? Math.max(this.cap, Math.min(before, held + made)) : held);
        run.stop = true;
        break;
      }
      added += 1;
    }
    // Tracks loaded, none fitted and no room could be made: the run ends here,
    // never dealing again for nothing. A deal whose clips all failed is the error.
    if (!added && !run.stop && !fitting && loaded.length) { this.atMargin = true; run.stop = true; }
    if (!added && !run.stop && (fitting || !loaded.length)) {
      throw new api.ApiError(0, "clips", "The Mac dealt tracks whose clips would not load.");
    }
    return added;
  }
}

/** A dealt track with its clip and cover read into bytes, or null when its clip would not load. */
async function fetchRow(track, source, seq) {
  const [clip, cover] = await Promise.allSettled([
    api.media(track.clip).then(bytesOf),
    track.cover ? api.media(track.cover).then(bytesOf) : Promise.reject(new Error("no cover")),
  ]);
  if (clip.status !== "fulfilled") return null;
  const { clip: _clip, cover: _cover, ...facts } = track;
  const id = String(track.content_id);
  const picture = cover.status === "fulfilled" ? cover.value : null;
  return {
    row: {
      content_id: id,
      track: { ...facts, content_id: id },
      bytes: clip.value.bytes.byteLength + (picture ? picture.bytes.byteLength : 0),
      source,
      seq,
      answer: "",
    },
    media: { content_id: id, clip: clip.value, cover: picture },
  };
}

/** Version 2 keeps the clips and covers in their own store: a pack held under
 * version 1 is moved across in the upgrade, so no dealt track is lost. Version 3
 * adds the order index (U1047), every row kept, its answer and arrival made keys
 * the index can hold. */
function upgrade(db, tx, from) {
  if (from < 1) db.createObjectStore(STORE, { keyPath: "content_id" });
  const media = from < 2 ? db.createObjectStore(MEDIA, { keyPath: "content_id" }) : tx.objectStore(MEDIA);
  const store = tx.objectStore(STORE);
  if (from < 3) store.createIndex(ORDER, ["answer", "seq"]);
  if (from < 1) return;
  const cursor = store.openCursor();
  cursor.onsuccess = () => {
    const at = cursor.result;
    if (!at) return;
    let row = at.value;
    if (from < 2) {
      const { clip, cover, ...rest } = row;
      if (!clip) { at.delete(); at.continue(); return; }
      media.put({ content_id: rest.content_id, clip, cover: cover || null });
      row = { ...rest, bytes: clip.bytes.byteLength + (cover ? cover.bytes.byteLength : 0) };
    }
    const answer = typeof row.answer === "string" ? row.answer : String(row.answer || "");
    const seq = Number.isFinite(row.seq) ? row.seq : 0;
    at.update({ ...row, answer, seq });
    at.continue();
  };
}

async function bytesOf(blob) {
  return { bytes: await blob.arrayBuffer(), type: blob.type || "application/octet-stream" };
}
