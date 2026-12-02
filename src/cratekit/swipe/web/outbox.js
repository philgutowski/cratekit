// Answers held on the phone until the Mac reads them back. An answer waits HOLD_MS
// before it is sent, so an undo has a window; once sent it is the Mac's, and only
// a result for its id takes it off the phone. Kept in storage, so a reload loses none,
// and apart from the pack (pack.js), so clearing the clips loses no answer. While
// the browser says it is offline nothing is sent, so an answer given offline stays
// the phone's, and undoable, until the phone next reaches the Mac.
//
// Kept twice (U1042): every save writes localStorage and this file's own IndexedDB
// database together, and a start reads the union of both by answer id, so one store
// cleared or failing loses nothing the other holds. An answer neither store took is
// counted as unsaved, and the deck stops dealing while any is.

import * as api from "./api.js";

export const HOLD_MS = 10000;
/** How long the quick Undo shows after a Delete: inside the hold, so the answer
 * it offers to take back has not been sent while it shows. */
export const QUICK_UNDO_MS = 5000;
const KEY = "swipe.outbox";
/** The outbox's own IndexedDB database, apart from the pack's swipe-pack. */
export const DB_NAME = "swipe-outbox";
const DB_STORE = "outbox";
const DB_KEY = "items";
const RETRY_MS = 5000;
/** The most answers one send carries: a flight's worth sent whole would pass the
 * Mac's body limit, so the rest follow at once in sends of this size. */
export const BATCH_MAX = 200;

export const SWIPES = ["like", "dislike", "skip", "favorite"];

function newId() {
  if (crypto.randomUUID) return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

export class Outbox {
  constructor({ onChange = () => {}, onReadBack = () => {}, hold = HOLD_MS } = {}) {
    this.onChange = onChange;
    this.onReadBack = onReadBack;
    this.hold = hold;
    this.items = load();
    // Answer ids a store has taken: whatever localStorage took last, and what the
    // last IndexedDB write that succeeded held.
    this.lsSaved = new Set(this.items.map((one) => one.answer.id));
    this.dbSaved = new Set();
    this.dbWrites = 0;
    this.db = openDb();
    // The second store is read, and merged in, before anything is written to it.
    this.ready = this.merge();
    this.sending = null;
    this.timer = null;
    this.results = [];
    this.retryAt = 0;
    this.schedule();
  }

  /** Record one answer for a track as dealt. Returns the answer. */
  add(track, kind, value = "") {
    const answer = {
      phone: api.session.phone,
      id: newId(),
      content_id: track.content_id,
      artist: track.artist || "",
      title: track.title || "",
      location: track.location || "",
      kind,
      phone_time: new Date().toISOString(),
    };
    if (value) answer.value = value;
    // A second vocals, energy or genre answer for the row replaces an unsent one.
    if (!SWIPES.includes(kind)) {
      this.items = this.items.filter((item) =>
        item.sent || item.answer.content_id !== track.content_id || item.answer.kind !== kind);
    }
    this.items.push({ answer, queuedAt: Date.now(), sent: false });
    this.save();
    return answer;
  }

  /** Take back an answer the Mac has not been sent. False when it already went. */
  undo(id) {
    const item = this.items.find((one) => one.answer.id === id);
    if (!item || item.sent) return false;
    this.items = this.items.filter((one) => one !== item);
    this.save();
    return true;
  }

  /** Whether an answer of this kind for the row waits on the phone, unsent. */
  hasUnsent(contentId, kind) {
    return this.items.some((one) => !one.sent && !one.refused
      && one.answer.content_id === contentId && one.answer.kind === kind);
  }

  /** Drop an answer the Mac refused on its own, which can never be sent as it is. */
  discard(id) {
    const item = this.items.find((one) => one.answer.id === id);
    if (!item || !item.refused) return false;
    this.items = this.items.filter((one) => one !== item);
    this.save();
    return true;
  }

  /** Answers still to reach the Mac, a refused one aside. */
  pending() { return this.items.filter((one) => !one.refused); }

  /** Answers neither store holds: while any is, nothing more may be answered. */
  unsaved() {
    return this.items.filter((one) => !this.lsSaved.has(one.answer.id) && !this.dbSaved.has(one.answer.id)).length;
  }

  /** Whether an IndexedDB write is still under way, so an unsaved count may yet clear. */
  saving() { return this.dbWrites > 0; }

  /** Write both stores with the answers as they stand. */
  save() {
    const snapshot = this.items.slice();
    try {
      localStorage.setItem(KEY, JSON.stringify(snapshot));
      this.lsSaved = new Set(snapshot.map((one) => one.answer.id));
    } catch {
      // Refused (full, or a private tab): localStorage keeps what it last took, and
      // only IndexedDB can hold the rest.
    }
    this.dbWrites += 1;
    // Chained, so the writes land in order and never before the start's read, and
    // each writes the answers as they stand when it runs, the start's merge included.
    this.ready = this.ready.then(async () => {
      const now = this.items.slice();
      const ok = await writeDb(this.db, JSON.stringify(now));
      // A failed write leaves the database as it last committed.
      if (ok) this.dbSaved = new Set(now.map((one) => one.answer.id));
    }).finally(() => {
      this.dbWrites -= 1;
      this.onChange();
    });
    this.onChange();
    this.schedule();
  }

  /** On start: the answers only IndexedDB holds join those localStorage held, by id,
   * and both stores are written with the union. */
  async merge() {
    const stored = await readDb(this.db);
    const have = new Set(this.items.map((one) => one.answer.id));
    const missing = stored.filter((one) => !have.has(one.answer.id));
    // Sent ones go out again at once; an unsent one keeps its place in the hold.
    if (missing.length) this.items = [...missing, ...this.items];
    const text = JSON.stringify(this.items);
    try {
      if (missing.length) localStorage.setItem(KEY, text);
      this.lsSaved = new Set(this.items.map((one) => one.answer.id));
    } catch { /* localStorage keeps what it held */ }
    this.dbSaved = new Set(stored.map((one) => one.answer.id));
    if (missing.length || stored.length !== this.items.length) {
      const now = this.items.slice();
      if (await writeDb(this.db, JSON.stringify(now))) this.dbSaved = new Set(now.map((one) => one.answer.id));
    }
    this.onChange();
    this.schedule();
  }

  schedule() {
    clearTimeout(this.timer);
    const live = this.pending();
    if (!live.length || this.sending) return;
    const due = Math.min(...live.map((one) => (one.sent ? this.retryAt : one.queuedAt + this.hold)));
    this.timer = setTimeout(() => this.flush(), Math.max(0, due - Date.now()));
  }

  /** Send every answer whose hold has passed, and any sent one not yet read back.
   *
   * A batch the Mac refuses is refused whole, so one bad answer would hold back
   * every other: a refused batch is split, its answers sent one at a time, and
   * only an answer refused alone is parked, shown in the history with the Mac's
   * reason and never sent again. */
  async flush({ all = false } = {}) {
    if (this.sending) return this.sending;
    // Unpaired, nothing is sent and nothing is scheduled: pairing schedules again.
    if (!api.session.paired()) return null;
    // Offline, nothing is marked sent: the 'online' event sends it.
    if (navigator.onLine === false) return null;
    const now = Date.now();
    let going = this.pending().filter((one) => one.sent || all || one.queuedAt + this.hold <= now);
    const split = going.filter((one) => one.split);
    if (split.length) going = [split[0]];
    going = going.slice(0, BATCH_MAX);
    if (!going.length) { this.schedule(); return null; }
    for (const one of going) {
      // Stamped as it is first sent, so an answer made before a new pairing is this phone's now.
      if (!one.sent) one.answer.phone = api.session.phone;
      one.sent = true;
    }
    this.save();
    let wait = RETRY_MS;
    this.sending = api.sendAnswers(going.map((one) => one.answer)).then((reply) => {
      const read = new Map((reply.results || []).map((r) => [String(r.id), r]));
      this.results = [...read.values(), ...this.results].slice(0, 200);
      this.items = this.items.filter((one) => !read.has(one.answer.id));
      this.onReadBack(reply.results || []);
      // The next split answer goes at once only when this one was read back:
      // one the Mac left out waits like any other, never in a tight loop.
      if (going.every((one) => read.has(one.answer.id)) && this.items.some((one) => one.split)) wait = 0;
      // A full send read back leaves more behind it: they go at once.
      if (going.length === BATCH_MAX && going.every((one) => read.has(one.answer.id))) wait = 0;
    }).catch((error) => {
      if (!refusedWhole(error)) return;
      wait = 0;
      if (going.length === 1) {
        going[0].refused = error.message;
        going[0].split = false;
      } else {
        for (const one of going) one.split = true;
      }
    }).finally(() => {
      this.sending = null;
      this.retryAt = Date.now() + wait;
      this.save();
    });
    return this.sending;
  }
}

/** The contract's one refusal of a batch, which sending it again unchanged cannot
 * cure; any other failure is waited out and sent again. */
function refusedWhole(error) {
  return Boolean(error) && error.status === 400;
}

function clean(items) {
  return Array.isArray(items) ? items.filter((one) => one && one.answer && one.answer.id) : [];
}

function load() {
  try {
    return clean(JSON.parse(localStorage.getItem(KEY) || "[]"));
  } catch {
    return [];
  }
}

/** The outbox's database, or null where the browser has none or refuses it. */
function openDb() {
  return new Promise((resolve) => {
    try {
      const request = indexedDB.open(DB_NAME, 1);
      request.onupgradeneeded = () => request.result.createObjectStore(DB_STORE);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => resolve(null);
      request.onblocked = () => resolve(null);
    } catch {
      resolve(null);
    }
  });
}

/** The answers the database holds, none where it cannot be read. */
async function readDb(opening) {
  const db = await opening;
  if (!db) return [];
  return new Promise((resolve) => {
    try {
      const request = db.transaction(DB_STORE).objectStore(DB_STORE).get(DB_KEY);
      request.onsuccess = () => {
        try { resolve(clean(JSON.parse(request.result || "[]"))); } catch { resolve([]); }
      };
      request.onerror = () => resolve([]);
    } catch {
      resolve([]);
    }
  });
}

/** Write the answers whole; true only once the transaction has committed. */
async function writeDb(opening, text) {
  const db = await opening;
  if (!db) return false;
  return new Promise((resolve) => {
    try {
      const tx = db.transaction(DB_STORE, "readwrite");
      tx.objectStore(DB_STORE).put(text, DB_KEY);
      tx.oncomplete = () => resolve(true);
      tx.onerror = () => resolve(false);
      tx.onabort = () => resolve(false);
    } catch {
      resolve(false);
    }
  });
}
