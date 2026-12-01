// The pack: the tracks this phone carries, each with its clip and cover, held in
// the browser's own storage (IndexedDB) so the deck plays with no connection. The
// answers live apart, in outbox.js, with their own lifetime: clearing the pack
// loses no answer. A track swiped stays in the pack, marked with its answer's id,
// until the Mac's reply names that answer as recorded; only that read back
// deletes its clip and cover, never the send.

import * as api from "./api.js";

/** How many unanswered tracks the phone carries, unless its setting says otherwise. */
export const PACK_SIZE = 100;
/** How many tracks one deal asks for. */
export const DEAL_SIZE = 6;
/** The most rows one deal names as let go, the Mac's own bound (U1027). */
export const RELEASED_MAX = 1000;
/** The outcomes of an answers reply that say the Mac holds the answer. */
export const READ_BACK = new Set(["recorded", "already recorded"]);

const SIZE_KEY = "swipe.packSize";
const DB_NAME = "swipe-pack";
const STORE = "tracks";

function done(request) {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

/** The size the phone's setting asks for, or the default. */
export function wantedSize() {
  let held = 0;
  try { held = Number(localStorage.getItem(SIZE_KEY) || 0); } catch { /* the default */ }
  return Number.isInteger(held) && held > 0 ? held : PACK_SIZE;
}

export class Pack {
  constructor({ onChange = () => {} } = {}) {
    this.onChange = onChange;
    this.opening = null;
    // Set when the browser refused the space: the pack holds no more than it did.
    this.cap = 0;
    this.run = null;
    this.exhausted = new Set();
    this.seq = Date.now();
    // Tracks swiped whose mark is not yet written: kept out of the deck at once,
    // since the write is a read and a put the deck may otherwise take between.
    this.gone = new Set();
    // Rows let go unanswered when the source changed, named on the next deal so
    // the Mac drops their unanswered hold (U1027). Kept in memory only: a release
    // lost to a reload leaves the row held as it was before.
    this.released = new Set();
  }

  size() { return this.cap ? Math.min(this.cap, wantedSize()) : wantedSize(); }
  // The cap counts every row held, answered ones too: they take space until read back.

  open() {
    if (!this.opening) {
      this.opening = new Promise((resolve, reject) => {
        const request = indexedDB.open(DB_NAME, 1);
        request.onupgradeneeded = () => request.result.createObjectStore(STORE, { keyPath: "content_id" });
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
      const tx = db.transaction(STORE, "readwrite");
      tx.oncomplete = () => resolve();
      tx.onabort = () => reject(tx.error || new DOMException("aborted", "AbortError"));
      try { change(tx.objectStore(STORE)); } catch (error) { try { tx.abort(); } catch { /* gone */ } reject(error); }
    });
  }

  /** Change the rows matching a test, or delete them when the change returns null,
   * read and written in one transaction, so no other change lands between. */
  async update(test, change) {
    let count = 0;
    await this.write((store) => {
      const cursor = store.openCursor();
      cursor.onsuccess = () => {
        const at = cursor.result;
        if (!at) return;
        if (test(at.value)) {
          count += 1;
          const next = change(at.value);
          if (next) at.update(next); else at.delete();
        }
        at.continue();
      };
    });
    return count;
  }

  /** Unanswered tracks of this source, oldest first, not in `held`, with their media in memory. */
  async take(source, held, limit) {
    const rows = (await this.rows())
      .filter((row) => row.source === source && !row.answer && !held.has(row.content_id)
        && !this.gone.has(row.content_id))
      .sort((a, b) => a.seq - b.seq)
      .slice(0, limit);
    return rows.map((row) => ({
      ...row.track,
      clipUrl: URL.createObjectURL(new Blob([row.clip.bytes], { type: row.clip.type })),
      coverUrl: row.cover ? URL.createObjectURL(new Blob([row.cover.bytes], { type: row.cover.type })) : "",
    }));
  }

  async unanswered(source) {
    return (await this.rows()).filter((row) => row.source === source && !row.answer).length;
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
    return this.update((row) => row.answer && held.has(row.answer), () => null);
  }

  /** A row marked with an answer the outbox no longer holds was read back, or its
   * answer was lost with the outbox: either way its clip has nothing left to wait for. */
  prune(liveIds) {
    return this.update((row) => row.answer && !liveIds.has(row.answer), () => null);
  }

  /** Another source was chosen: what was dealt from the old one and not answered
   * goes, and is named on the next deal as let go, so the Mac may deal it again. */
  switchTo(source) {
    this.exhausted.delete(source);
    if (this.run && this.run.source !== source) this.run.stop = true;
    const letGo = [];
    return this.update((row) => row.source !== source && !row.answer, (row) => {
      letGo.push(String(row.content_id));
      return null;
    }).then((count) => {
      for (const id of letGo) this.released.add(id);
      return count;
    }).catch(() => 0);
  }

  /** What the browser says it keeps for this app, for the history to show. */
  async usage() {
    const rows = await this.rows().catch(() => []);
    const storage = navigator.storage || {};
    const [estimate, kept] = await Promise.all([
      storage.estimate ? storage.estimate().catch(() => null) : null,
      storage.persisted ? storage.persisted().catch(() => false) : false,
    ]);
    return {
      tracks: rows.filter((row) => !row.answer).length,
      waiting: rows.filter((row) => row.answer).length,
      bytes: estimate ? estimate.usage || 0 : rows.reduce((sum, row) => sum + row.clip.bytes.byteLength
        + (row.cover ? row.cover.bytes.byteLength : 0), 0),
      kept: Boolean(kept),
      size: this.size(),
      refused: Boolean(this.cap),
    };
  }

  /** Deal from the Mac until the pack holds its size of this source. Resolves at the
   * next deal stored, `{added}`, or with `{error}`, or `{added: 0, exhausted}` when
   * the Mac has nothing more, or `{added: 0}` when the pack is already full. */
  topUp(source) {
    if (this.run && this.run.source !== source) this.run.stop = true;
    const run = !this.run || this.run.stop ? this.start(source) : this.run;
    return new Promise((resolve) => run.waiters.push(resolve));
  }

  start(source) {
    const run = { source, stop: false, waiters: [] };
    const tell = (result) => {
      const waiting = run.waiters;
      run.waiters = [];
      for (const resolve of waiting) resolve(result);
    };
    this.run = run;
    (async () => {
      try {
        while (!run.stop && !this.exhausted.has(source) && await this.wants(source)) {
          const added = await this.dealOnce(source, run);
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

  /** Whether the pack is short of its size of this source, and has the space for more. */
  async wants(source) {
    const rows = await this.rows();
    if (this.cap && rows.length >= this.cap) return false;
    return rows.filter((row) => row.source === source && !row.answer).length < this.size();
  }

  async dealOnce(source, run) {
    // Taken out while the deal is in flight, so a deal beside it never names them
    // again, and put back when no reply comes.
    const named = [...this.released].slice(0, RELEASED_MAX);
    for (const id of named) this.released.delete(id);
    let reply;
    try {
      reply = await api.deal(DEAL_SIZE, source, named);
    } catch (error) {
      for (const id of named) this.released.add(id);
      throw error;
    }
    const have = new Set((await this.rows()).map((row) => row.content_id));
    const fresh = (reply.tracks || []).filter((t) => t && t.content_id && !have.has(String(t.content_id)));
    if (!fresh.length) { this.exhausted.add(source); return 0; }
    let added = 0;
    for (const track of fresh) {
      // The source changed while this deal was in flight: what it dealt and the
      // pack never took is let go, as switchTo lets go what the pack held.
      if (run.stop) { this.released.add(String(track.content_id)); continue; }
      const row = await fetchRow(track, source, this.seq += 1);
      if (!row) continue;
      if (run.stop) { this.released.add(row.content_id); continue; }
      this.released.delete(row.content_id);
      try {
        await this.write((store) => store.put(row));
      } catch (error) {
        if (!error || error.name !== "QuotaExceededError") throw error;
        // The browser refused the space: carry what is held, and deal no more.
        this.cap = Math.max(1, (await this.rows()).length);
        run.stop = true;
        break;
      }
      added += 1;
    }
    if (!added && !run.stop) {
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
  return {
    content_id: String(track.content_id),
    track: { ...facts, content_id: String(track.content_id) },
    clip: clip.value,
    cover: cover.status === "fulfilled" ? cover.value : null,
    source,
    seq,
    answer: "",
  };
}

async function bytesOf(blob) {
  return { bytes: await blob.arrayBuffer(), type: blob.type || "application/octet-stream" };
}
