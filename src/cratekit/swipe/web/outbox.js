// Answers held on the phone until the Mac reads them back. An answer waits HOLD_MS
// before it is sent, so an undo has a window; once sent it is the Mac's, and only
// a result for its id takes it off the phone. Kept in storage, so a reload loses none.

import * as api from "./api.js";

export const HOLD_MS = 10000;
const KEY = "swipe.outbox";
const RETRY_MS = 5000;

export const SWIPES = ["like", "dislike", "skip", "favorite"];

function newId() {
  if (crypto.randomUUID) return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

export class Outbox {
  constructor({ onChange = () => {}, hold = HOLD_MS } = {}) {
    this.onChange = onChange;
    this.hold = hold;
    this.items = load();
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
    // A second vocals or genre answer for the row replaces an unsent one.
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

  unsent() { return this.items.filter((one) => !one.sent).map((one) => one.answer); }

  save() {
    try { localStorage.setItem(KEY, JSON.stringify(this.items)); } catch { /* held in memory */ }
    this.onChange();
    this.schedule();
  }

  schedule() {
    clearTimeout(this.timer);
    if (!this.items.length || this.sending) return;
    const due = Math.min(...this.items.map((one) => (one.sent ? this.retryAt : one.queuedAt + this.hold)));
    this.timer = setTimeout(() => this.flush(), Math.max(0, due - Date.now()));
  }

  /** Send every answer whose hold has passed, and any sent one not yet read back. */
  async flush({ all = false } = {}) {
    if (this.sending) return this.sending;
    const now = Date.now();
    const going = this.items.filter((one) => one.sent || all || one.queuedAt + this.hold <= now);
    // Unpaired, nothing is sent and nothing is scheduled: pairing schedules again.
    if (!api.session.paired()) return null;
    if (!going.length) { this.schedule(); return null; }
    for (const one of going) { one.sent = true; one.answer.phone = one.answer.phone || api.session.phone; }
    this.save();
    this.sending = api.sendAnswers(going.map((one) => one.answer)).then((reply) => {
      const read = new Map((reply.results || []).map((r) => [String(r.id), r]));
      this.results = [...read.values(), ...this.results].slice(0, 200);
      this.items = this.items.filter((one) => !read.has(one.answer.id));
    }).catch(() => { /* kept as sent, and sent again after the retry wait */ }).finally(() => {
      this.sending = null;
      this.retryAt = Date.now() + RETRY_MS;
      this.save();
    });
    return this.sending;
  }
}

function load() {
  try {
    const items = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(items) ? items.filter((one) => one && one.answer && one.answer.id) : [];
  } catch {
    return [];
  }
}
