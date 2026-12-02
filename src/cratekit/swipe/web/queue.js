// The deck held in memory: tracks whose clip and cover are already loaded, so a
// swipe shows the next card from memory with no request at that moment. The deck
// is taken from the pack the phone carries (pack.js), which deals from the Mac
// when it runs low and plays on with no connection.

import { DEAL_SIZE } from "./pack.js";

/** How many loaded tracks wait behind the one shown, at least: a refill starts
 * while no more than this many wait, so a swipe never leaves fewer. */
export const AHEAD = 3;
export { DEAL_SIZE };
/** The wait before a failed deal is asked again, doubled each time up to the cap. */
const RETRY_MS = 1500;
const RETRY_CAP_MS = 30000;

export class TrackQueue {
  constructor({ pack, onChange = () => {}, source = "" } = {}) {
    this.pack = pack;
    this.onChange = onChange;
    this.source = source;
    this.current = null;
    // The card that just left, kept loaded until the next swipe so a quick undo can put it back.
    this.last = null;
    this.ready = [];
    this.exhausted = false;
    this.error = null;
    this.filling = null;
    this.retry = RETRY_MS;
    this.timer = null;
    this.generation = 0;
    // A full pack never lets go what this deck holds in memory (U1045).
    if (pack) pack.showing = () => new Set([...this.held(), ...(this.last ? [this.last.content_id] : [])]);
  }

  /** Drop everything loaded and deal again from another source. */
  reset(source) {
    this.generation += 1;
    clearTimeout(this.timer);
    for (const track of [this.current, ...this.ready, this.last]) release(track);
    this.last = null;
    this.source = source;
    this.switching = this.pack.switchTo(source);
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

  /** A track may have come back to the pack (an undo): look in it again. */
  revive() {
    this.exhausted = false;
    this.fill();
  }

  /** The card leaves: the next loaded one is shown at once, and a refill is
   * started after the swipe rather than at it. */
  advance() {
    const before = this.last;
    this.last = this.current;
    this.current = this.ready.shift() || null;
    setTimeout(() => release(before), 1000);
    setTimeout(() => this.fill(), 350);
    this.onChange();
    return this.current;
  }

  /** Deal more while no more than AHEAD wait behind the card; one deal at a time. */
  fill() {
    if (this.filling || this.exhausted) return this.filling;
    if (this.current && this.ready.length > AHEAD) return null;
    const generation = this.generation;
    let added = 0;
    this.filling = this.load(generation).then((count) => { added = count; }, (error) => {
      if (generation === this.generation) this.failed(generation, error);
    }).finally(() => {
      if (generation !== this.generation) return;
      this.filling = null;
      if (!this.current && this.ready.length) this.current = this.ready.shift();
      this.onChange();
      // Only a fill that brought tracks asks again at once: an empty one waits for
      // the pack to say it holds more, never in a tight loop.
      if (added && !this.exhausted && !this.error && (!this.current || this.ready.length <= AHEAD)) this.fill();
    });
    return this.filling;
  }

  /** Take tracks from the pack, dealing more into it first when it has none to
   * give; the pack keeps topping itself up behind the deck. Returns how many came. */
  async load(generation) {
    await this.switching;
    let tracks = await this.pack.take(this.source, this.held(), DEAL_SIZE);
    if (generation !== this.generation) { tracks.forEach(release); return 0; }
    if (tracks.length) {
      this.error = null;
      this.pack.topUp(this.source);
    } else {
      const result = await this.pack.topUp(this.source);
      if (generation !== this.generation) return 0;
      if (result.error) {
        const error = result.error;
        if (error.status === 401) { this.error = error; return 0; }
        if (error.status === 404) { this.error = error; this.exhausted = true; return 0; }
        this.failed(generation, error);
        return 0;
      }
      this.error = null;
      tracks = await this.pack.take(this.source, this.held(), DEAL_SIZE);
      if (generation !== this.generation) { tracks.forEach(release); return 0; }
      if (!tracks.length) {
        if (result.exhausted) this.exhausted = true;
        return 0;
      }
    }
    for (const track of tracks) {
      if (!this.current) this.current = track; else this.ready.push(track);
    }
    this.retry = RETRY_MS;
    this.onChange();
    return tracks.length;
  }

  /** A quick undo: the card that just left goes back on top, its clip and cover
   * still loaded. False when it is not the last card to leave. */
  restore(contentId) {
    const track = this.last;
    if (!track || track.content_id !== contentId) return false;
    this.last = null;
    if (this.current) this.ready.unshift(this.current);
    this.current = track;
    this.onChange();
    return true;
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

function release(track) {
  if (!track) return;
  if (track.clipUrl) URL.revokeObjectURL(track.clipUrl);
  if (track.coverUrl) URL.revokeObjectURL(track.coverUrl);
}
