// The clip as a waveform (U1028): a row of bars, its peaks, with the part played
// in the accent and a playhead that follows playback; a tap or a drag on it seeks
// within the clip. The peaks are read in the browser from the clip bytes the
// phone already holds, so the strip draws offline from the pack; nothing here
// fetches. A clip the decoder refuses gets flat bars and still seeks, since
// seeking needs only the audio element.

export const BARS = 72;
/** How far an arrow key moves the playhead, in seconds. */
export const STEP_S = 5;
/** The height of a bar when there are no peaks to draw, as a share of the strip. */
const FLAT = 0.12;
/** Where the bars stand, as a share of the strip's height; the reflection fills the rest. */
const REST_LINE = 0.68;
/** How strongly the reflection shows. */
const REFLECTION = 0.32;
/** How many clips' peaks are kept, so a card undone back draws at once. */
const KEPT = 16;

/** The clip's peaks, `count` values from 0 to 1, or null when it cannot be decoded. */
export async function peaks(blob, count = BARS) {
  const Context = globalThis.OfflineAudioContext || globalThis.webkitOfflineAudioContext;
  if (!Context || !blob) return null;
  try {
    const bytes = await blob.arrayBuffer();
    const decoded = await new Context(1, 1, 44100).decodeAudioData(bytes);
    return bucket(decoded, count);
  } catch {
    return null;
  }
}

/** The loudest sample of each of `count` equal spans, over every channel, scaled to the loudest. */
export function bucket(decoded, count) {
  const channels = [];
  for (let i = 0; i < decoded.numberOfChannels; i += 1) channels.push(decoded.getChannelData(i));
  const length = decoded.length;
  const out = new Array(count).fill(0);
  if (!length) return null;
  for (let bar = 0; bar < count; bar += 1) {
    const from = Math.floor((bar * length) / count);
    const to = Math.max(from + 1, Math.floor(((bar + 1) * length) / count));
    let peak = 0;
    for (const data of channels) {
      for (let i = from; i < to && i < length; i += 1) {
        const value = Math.abs(data[i]);
        if (value > peak) peak = value;
      }
    }
    out[bar] = peak;
  }
  const loudest = Math.max(...out);
  return loudest > 0 ? out.map((value) => value / loudest) : null;
}

function clock(seconds) {
  const whole = Math.max(0, Math.floor(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

/** The strip bound to the audio element: one track at a time, through `show`. */
export class Wave {
  constructor(strip, audio) {
    this.strip = strip;
    this.audio = audio;
    this.canvas = strip.querySelector("canvas");
    this.elapsed = strip.parentElement.querySelector(".wave-elapsed");
    this.left = strip.parentElement.querySelector(".wave-left");
    this.track = null;
    this.bars = null;
    this.frame = 0;
    this.scrub = null;
    this.said = "";
    // Peaks by content id: a track undone back to the deck is a new object.
    this.kept = new Map();
    audio.addEventListener("play", () => this.run());
    for (const name of ["pause", "seeked", "durationchange", "loadedmetadata", "emptied"]) {
      audio.addEventListener(name, () => this.draw());
    }
    strip.addEventListener("pointerdown", (event) => this.down(event));
    strip.addEventListener("pointermove", (event) => this.move(event));
    strip.addEventListener("pointerup", (event) => this.up(event));
    strip.addEventListener("pointercancel", () => { this.scrub = null; this.draw(); });
    strip.addEventListener("keydown", (event) => this.key(event));
    if (globalThis.ResizeObserver) new ResizeObserver(() => this.draw()).observe(strip);
  }

  /** Draw this track's clip, reading its peaks once and keeping them by content id. */
  show(track) {
    if (track === this.track) return;
    this.track = track;
    this.scrub = null;
    const known = track ? this.kept.get(track.content_id) : undefined;
    this.bars = known || null;
    this.strip.dataset.state = !track ? "none" : known ? "ready" : known === null ? "flat" : "loading";
    this.draw();
    if (!track || known !== undefined) return;
    peaks(track.clipBlob).then((found) => {
      this.kept.delete(track.content_id);
      this.kept.set(track.content_id, found);
      if (this.kept.size > KEPT) this.kept.delete(this.kept.keys().next().value);
      if (this.track !== track) return;
      this.bars = found;
      this.strip.dataset.state = found ? "ready" : "flat";
      this.draw();
    });
  }

  get duration() {
    const { duration } = this.audio;
    return Number.isFinite(duration) && duration > 0 ? duration : 0;
  }

  /** Where the playhead is, from 0 to 1. */
  get at() {
    if (this.scrub !== null) return this.scrub;
    return this.duration ? Math.min(1, this.audio.currentTime / this.duration) : 0;
  }

  seek(share) {
    const share01 = Math.min(1, Math.max(0, share));
    if (this.duration) this.audio.currentTime = Math.min(share01 * this.duration, this.duration - 0.01);
    this.draw();
  }

  shareOf(event) {
    const box = this.strip.getBoundingClientRect();
    return box.width ? (event.clientX - box.left) / box.width : 0;
  }

  down(event) {
    if (!this.track || event.button > 0) return;
    event.preventDefault();
    // preventDefault keeps the focus where it was, so the strip takes it itself.
    this.strip.focus({ preventScroll: true });
    this.strip.setPointerCapture?.(event.pointerId);
    this.scrub = Math.min(1, Math.max(0, this.shareOf(event)));
    this.draw();
  }

  move(event) {
    if (this.scrub === null) return;
    this.scrub = Math.min(1, Math.max(0, this.shareOf(event)));
    this.draw();
  }

  up(event) {
    if (this.scrub === null) return;
    const share = Math.min(1, Math.max(0, this.shareOf(event)));
    this.scrub = null;
    this.seek(share);
  }

  key(event) {
    if (!this.track || !this.duration) return;
    const now = this.audio.currentTime;
    const to = { ArrowLeft: now - STEP_S, ArrowRight: now + STEP_S, Home: 0, End: this.duration }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    this.seek(to / this.duration);
  }

  /** One frame a refresh while the clip plays, and none while it is paused. */
  run() {
    if (this.frame) return;
    const tick = () => {
      this.draw();
      this.frame = this.audio.paused ? 0 : requestAnimationFrame(tick);
    };
    this.frame = requestAnimationFrame(tick);
  }

  describe() {
    const total = this.duration;
    const now = this.at * total;
    const said = `${Math.floor(now)}/${Math.round(total)}`;
    if (said === this.said) return;
    this.said = said;
    this.strip.setAttribute("aria-valuemax", String(Math.round(total)));
    this.strip.setAttribute("aria-valuenow", String(Math.round(now)));
    this.strip.setAttribute("aria-valuetext", `${clock(now)} of ${clock(total)}`);
    // Elapsed on the left and remaining on the right, as a deck's display reads.
    if (this.elapsed) this.elapsed.textContent = this.track ? clock(now) : "";
    if (this.left) this.left.textContent = this.track && total ? `-${clock(total - Math.floor(now))}` : "";
  }

  draw() {
    this.describe();
    const { canvas } = this;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    const ratio = globalThis.devicePixelRatio || 1;
    if (canvas.width !== Math.round(width * ratio)) canvas.width = Math.round(width * ratio);
    if (canvas.height !== Math.round(height * ratio)) canvas.height = Math.round(height * ratio);
    const context = canvas.getContext("2d");
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, width, height);
    if (!this.track) return;
    const style = getComputedStyle(this.strip);
    const rest = style.getPropertyValue("--wave-rest").trim() || "gray";
    const played = style.getPropertyValue("--wave-played").trim() || "orange";
    const head = style.getPropertyValue("--wave-head").trim() || "black";
    const count = this.bars ? this.bars.length : BARS;
    const gap = width / count > 4 ? 2 : 1;
    const bar = Math.max(1, (width - gap * (count - 1)) / count);
    const x = this.at * width;
    // The bars stand on a floor line, and below it their reflection, fainter
    // and shorter, as a preview's waveform reads on a store's page.
    const floor = Math.round(height * REST_LINE);
    const below = height - floor - 1;
    for (let i = 0; i < count; i += 1) {
      const level = this.bars ? Math.max(FLAT, this.bars[i]) : FLAT;
      const left = i * (bar + gap);
      context.fillStyle = left + bar / 2 <= x ? played : rest;
      const tall = Math.max(2, level * floor);
      context.globalAlpha = 1;
      context.fillRect(left, floor - tall, bar, tall);
      context.globalAlpha = REFLECTION;
      context.fillRect(left, floor + 1, bar, Math.max(1, level * below));
    }
    context.globalAlpha = 1;
    context.fillStyle = head;
    context.fillRect(Math.min(width - 2, Math.max(0, x - 1)), 0, 2, height);
  }
}
