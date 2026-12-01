// The deck held in memory: tracks whose clip and cover are already loaded, so a
// swipe shows the next card from memory with no request at that moment.

import * as api from "./api.js";

/** How many loaded tracks wait behind the one shown, at least: a refill starts
 * while no more than this many wait, so a swipe never leaves fewer. */
export const AHEAD = 3;
/** How many tracks one deal asks for. */
export const DEAL_SIZE = 6;
/** The wait before a failed deal is asked again, doubled each time up to the cap. */
const RETRY_MS = 1500;
const RETRY_CAP_MS = 30000;

export class TrackQueue {
  constructor({ onChange = () => {}, source = "" } = {}) {
    this.onChange = onChange;
    this.source = source;
    this.current = null;
    this.ready = [];
    this.exhausted = false;
    this.error = null;
    this.filling = null;
    this.retry = RETRY_MS;
    this.timer = null;
    this.generation = 0;
    this.controller = new AbortController();
  }

  /** Drop everything loaded and deal again from another source. */
  reset(source) {
    this.generation += 1;
    this.controller.abort();
    this.controller = new AbortController();
    clearTimeout(this.timer);
    for (const track of [this.current, ...this.ready]) release(track);
    this.source = source;
    this.current = null;
    this.ready = [];
    this.exhausted = false;
    this.error = null;
    this.filling = null;
    this.retry = RETRY_MS;
    this.fill();
    this.onChange();
  }

  /** What the screen shows: a card, a wait for the first, or the empty deck. */
  get status() {
    if (this.current) return "card";
    if (this.exhausted && !this.filling) return "empty";
    return "loading";
  }

  /** Every content id held, shown or waiting, so a deal never repeats one. */
  held() {
    return new Set([this.current, ...this.ready].filter(Boolean).map((t) => t.content_id));
  }

  /** The card leaves: the next loaded one is shown at once, and a refill is
   * started after the swipe rather than at it. */
  advance() {
    const gone = this.current;
    this.current = this.ready.shift() || null;
    setTimeout(() => release(gone), 1000);
    setTimeout(() => this.fill(), 350);
    this.onChange();
    return this.current;
  }

  /** Deal more while no more than AHEAD wait behind the card; one deal at a time. */
  fill() {
    if (this.filling || this.exhausted) return this.filling;
    if (this.current && this.ready.length > AHEAD) return null;
    const generation = this.generation;
    this.filling = this.load(generation).finally(() => {
      if (generation !== this.generation) return;
      this.filling = null;
      if (!this.current && this.ready.length) this.current = this.ready.shift();
      this.onChange();
      if (!this.exhausted && !this.error && (!this.current || this.ready.length <= AHEAD)) this.fill();
    });
    return this.filling;
  }

  async load(generation) {
    let reply;
    try {
      reply = await api.deal(DEAL_SIZE, this.source);
      this.error = null;
    } catch (error) {
      if (generation !== this.generation) return;
      if (error.status === 401) { this.error = error; return; }
      if (error.status === 404) { this.error = error; this.exhausted = true; return; }
      this.failed(generation, error);
      return;
    }
    if (generation !== this.generation) return;
    const held = this.held();
    const fresh = (reply.tracks || []).filter((t) => t && t.content_id && !held.has(t.content_id));
    if (!fresh.length) { this.exhausted = true; return; }
    const signal = this.controller.signal;
    const loads = fresh.map((track) => loadTrack(track, signal));
    let added = 0;
    for (const pending of loads) {
      const track = await pending;
      if (generation !== this.generation) { release(track); continue; }
      if (!track) continue;
      added += 1;
      if (!this.current) this.current = track; else this.ready.push(track);
      this.onChange();
    }
    // A deal whose clips would not load is a failure to wait out, never an empty
    // source: dealing again at once would only record more tracks as dealt.
    if (added) this.retry = RETRY_MS;
    else if (generation === this.generation) this.failed(generation,
      new api.ApiError(0, "clips", "The Mac dealt tracks whose clips would not load."));
  }

  failed(generation, error) {
    this.error = error;
    clearTimeout(this.timer);
    this.timer = setTimeout(() => {
      if (generation !== this.generation) return;
      this.error = null;
      this.fill();
    }, this.retry);
    this.retry = Math.min(this.retry * 2, RETRY_CAP_MS);
  }
}

/** A track with its clip and cover in memory, or null when its clip would not load. */
async function loadTrack(track, signal) {
  const [clip, cover] = await Promise.allSettled([
    api.media(track.clip, signal),
    track.cover ? api.media(track.cover, signal) : Promise.reject(new Error("no cover")),
  ]);
  if (clip.status !== "fulfilled") return null;
  return {
    ...track,
    clipUrl: URL.createObjectURL(clip.value),
    coverUrl: cover.status === "fulfilled" ? URL.createObjectURL(cover.value) : "",
  };
}

function release(track) {
  if (!track) return;
  if (track.clipUrl) URL.revokeObjectURL(track.clipUrl);
  if (track.coverUrl) URL.revokeObjectURL(track.coverUrl);
}
