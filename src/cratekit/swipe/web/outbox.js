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
// counted as unsaved, and the deck stops dealing while any is. An answer taken off
// the phone (read back, undone, removed, replaced) leaves its id in both stores'
// list of gone ids, so a store that lagged behind cannot bring it back.

import * as api from "./api.js";

export const HOLD_MS = 10000;
/** How long the quick Undo shows after a Delete: inside the hold, so the answer
 * it offers to take back has not been sent while it shows. */
export const QUICK_UNDO_MS = 5000;
const KEY = "swipe.outbox";
/** The outbox's own IndexedDB database, apart from the pack's database. */
export const DB_NAME = "swipe-outbox";
const DB_STORE = "outbox";
const DB_KEY = "items";
const GONE_KEY = "swipe.outbox.gone";
const DB_GONE = "gone";
/** How many gone ids are kept: far more than a store can lag behind by. */
const GONE_MAX = 2000;
/** How often, and how far apart, a lost database is opened again. */
const REOPEN_TRIES = 5;
const REOPEN_MS = 1000;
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
    this.gone = loadGone();
    this.items = load();
    // Answer ids a store has taken: whatever localStorage took last, and what the
    // last IndexedDB write that succeeded held.
    this.lsSaved = new Set(this.items.map((one) => one.answer.id));
    this.dbSaved = new Set();
    // The same for the gone ids: a removal neither store took is unsaved too, since
    // a start would bring the answer back from the store that still holds it.
    this.lsGoneSaved = new Set(this.gone);
    this.dbGoneSaved = new Set();
    this.dbWrites = 0;
    this.reopens = 0;
    this.db = openDb(() => this.reopen());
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
      this.drop((item) => !item.sent && item.answer.content_id === track.content_id && item.answer.kind === kind);
    }
    this.items.push({ answer, queuedAt: Date.now(), sent: false });
    this.save();
    return answer;
  }

  /** Take back an answer the Mac has not been sent. False when it already went. */
  undo(id) {
    const item = this.items.find((one) => one.answer.id === id);
    if (!item || item.sent) return false;
    this.drop((one) => one === item);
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
    this.drop((one) => one === item);
    this.save();
    return true;
  }

  /** Answers still to reach the Mac, a refused one aside. */
  pending() { return this.items.filter((one) => !one.refused); }

  /** Take answers off the phone, their ids remembered as gone. */
  drop(test) {
    const going = this.items.filter(test);
    if (!going.length) return;
    this.items = this.items.filter((one) => !going.includes(one));
    this.gone = [...this.gone, ...going.map((one) => one.answer.id)].slice(-GONE_MAX);
  }

  /** The browser closed the database under us (its data cleared or deleted): what it
   * held is no longer counted as saved, and the answers are written to it afresh once
   * it opens again. An open refused while a clear runs is tried again, a few times. */
  reopen() {
    this.dbSaved = new Set();
    this.dbGoneSaved = new Set();
    this.onChange();
    this.db = openDb(() => this.reopen());
    this.db.then((db) => {
      if (db) { this.reopens = 0; this.save(); return; }
      if (this.reopens < REOPEN_TRIES) { this.reopens += 1; setTimeout(() => this.reopen(), REOPEN_MS); }
    });
  }

  /** Removals neither store holds: a start would bring their answers back. */
  unsavedRemovals() {
    return this.gone.filter((id) => !this.lsGoneSaved.has(id) && !this.dbGoneSaved.has(id)).length;
  }

  /** Answers, and removals, neither store holds: while any is, nothing more may be answered. */
  unsaved() {
    const answers = this.items.filter((one) => !this.lsSaved.has(one.answer.id) && !this.dbSaved.has(one.answer.id));
    return answers.length + this.unsavedRemovals();
  }

  /** Whether an IndexedDB write is still under way, so an unsaved count may yet clear. */
  saving() { return this.dbWrites > 0; }

  /** Write both stores with the answers as they stand. */
  save() {
    const snapshot = this.items.slice();
    try {
      // The gone ids first: an answer list written without them could be undone by the other store.
      localStorage.setItem(GONE_KEY, JSON.stringify(this.gone));
      this.lsGoneSaved = new Set(this.gone);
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
      const left = this.gone.slice();
      const ok = await writeDb(this.db, JSON.stringify(now), JSON.stringify(left));
      // A failed write leaves the database as it last committed.
      if (ok) {
        this.dbSaved = new Set(now.map((one) => one.answer.id));
        this.dbGoneSaved = new Set(left);
      }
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
    const { items: stored, gone } = await readDb(this.db);
    // An id either store saw leave is gone from both.
    const lsGone = new Set(this.gone);
    this.gone = [...new Set([...gone, ...this.gone])].slice(-GONE_MAX);
    const left = new Set(this.gone);
    const lagged = this.items.some((one) => left.has(one.answer.id));
    this.items = this.items.filter((one) => !left.has(one.answer.id));
    const have = new Set(this.items.map((one) => one.answer.id));
    const missing = stored.filter((one) => !have.has(one.answer.id) && !left.has(one.answer.id));
    // Sent ones go out again at once; an unsent one keeps its place in the hold.
    if (missing.length) this.items = [...missing, ...this.items];
    const text = JSON.stringify(this.items);
    try {
      if (missing.length || lagged || gone.some((id) => !lsGone.has(id))) {
        localStorage.setItem(GONE_KEY, JSON.stringify(this.gone));
        this.lsGoneSaved = new Set(this.gone);
        localStorage.setItem(KEY, text);
      }
      this.lsSaved = new Set(this.items.map((one) => one.answer.id));
    } catch { /* localStorage keeps what it held */ }
    this.dbSaved = new Set(stored.map((one) => one.answer.id));
    this.dbGoneSaved = new Set(gone);
    if (missing.length || stored.length !== this.items.length || this.gone.length !== gone.length) {
      const now = this.items.slice();
      const left = this.gone.slice();
      if (await writeDb(this.db, JSON.stringify(now), JSON.stringify(left))) {
        this.dbSaved = new Set(now.map((one) => one.answer.id));
        this.dbGoneSaved = new Set(left);
      }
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
      this.drop((one) => read.has(one.answer.id));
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

function loadGone() {
  try {
    const ids = JSON.parse(localStorage.getItem(GONE_KEY) || "[]");
    return Array.isArray(ids) ? ids.map(String) : [];
  } catch {
    return [];
  }
}

function load() {
  try {
    return clean(JSON.parse(localStorage.getItem(KEY) || "[]"));
  } catch {
    return [];
  }
}

/** The outbox's database, or null where the browser has none or refuses it. When
 * the browser closes it (its data cleared or deleted elsewhere), onLost opens it afresh. */
function openDb(onLost = () => {}) {
  return new Promise((resolve) => {
    try {
      const request = indexedDB.open(DB_NAME, 1);
      request.onupgradeneeded = () => request.result.createObjectStore(DB_STORE);
      request.onsuccess = () => {
        const db = request.result;
        let lost = false;
        const lose = () => { if (!lost) { lost = true; onLost(); } };
        db.onversionchange = () => { db.close(); lose(); };
        db.onclose = lose;
        resolve(db);
      };
      request.onerror = () => resolve(null);
      request.onblocked = () => resolve(null);
    } catch {
      resolve(null);
    }
  });
}

/** The answers and gone ids the database holds, none where it cannot be read. */
async function readDb(opening) {
  const none = { items: [], gone: [] };
  const db = await opening;
  if (!db) return none;
  return new Promise((resolve) => {
    try {
      const store = db.transaction(DB_STORE).objectStore(DB_STORE);
      const items = store.get(DB_KEY);
      const gone = store.get(DB_GONE);
      gone.onsuccess = () => {
        try {
          const ids = JSON.parse(gone.result || "[]");
          resolve({ items: clean(JSON.parse(items.result || "[]")), gone: Array.isArray(ids) ? ids.map(String) : [] });
        } catch {
          resolve(none);
        }
      };
      gone.onerror = () => resolve(none);
      items.onerror = () => resolve(none);
    } catch {
      resolve(none);
    }
  });
}

/** Write the answers and gone ids whole, together; true only once committed. */
async function writeDb(opening, text, goneText) {
  const db = await opening;
  if (!db) return false;
  return new Promise((resolve) => {
    try {
      const tx = db.transaction(DB_STORE, "readwrite");
      tx.objectStore(DB_STORE).put(text, DB_KEY);
      tx.objectStore(DB_STORE).put(goneText, DB_GONE);
      tx.oncomplete = () => resolve(true);
      tx.onerror = () => resolve(false);
      tx.onabort = () => resolve(false);
    } catch {
      resolve(false);
    }
  });
}
