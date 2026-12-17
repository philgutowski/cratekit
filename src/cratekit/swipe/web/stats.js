// The Stats sheet (U1048): a tally of what this phone answered, kept in local
// storage so it reads offline, and the charts drawn from it and from what the app
// already holds. Nothing here asks the Mac for anything; app.js passes it what it read.

/** Where the tally is kept. */
export const TALLY_KEY = "swipe.tally";
/** Where the last count of removals waiting at the Mac's gate is kept. */
export const REMOVALS_KEY = "swipe.removals";
/** How many days the swipes chart shows, today last. */
export const DAYS_SHOWN = 14;
/** How many tracks' vocals, energy and genre answers are kept, the oldest dropped first. */
export const TRACKS_MAX = 3000;
/** How many answers of one kind are kept per track, so an undo can bring back the one before. */
export const ANSWERS_KEPT = 4;
/** How many swipes' days are kept by answer id, so an undo finds its day after the phone's
 * time zone changed (a flight); only an unsent answer can be undone, so a few hundred is ample. */
export const SWIPE_DAYS_MAX = 500;
/** How many genres the genre bars show. */
export const GENRES_SHOWN = 5;

export const SWIPE_KINDS = ["like", "dislike", "skip", "favorite"];
const JUDGED = ["vocals", "energy", "genre"];
const SWIPE_WORDS = { like: "Keep", dislike: "Delete", skip: "Skip", favorite: "Favourite" };
const ENERGY_WORDS = { low: "Low", medium: "Med", high: "High", peak: "Peak" };
const VOCAL_WORDS = { yes: "Vocals", no: "No vocals" };

/** The phone's own calendar day of a time, as YYYY-MM-DD. */
export function dayKey(when) {
  const date = when instanceof Date ? when : new Date(when);
  if (Number.isNaN(date.getTime())) return "";
  const two = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())}`;
}

function fresh(now = new Date()) {
  return { since: now.toISOString(), days: {}, tracks: {}, swipeDays: {} };
}

/** The tally kept, or a new one where none is kept or it cannot be read. */
export function readTally(storage = globalThis.localStorage) {
  try {
    const held = JSON.parse(storage.getItem(TALLY_KEY) || "null");
    if (held && typeof held.since === "string" && held.days && typeof held.days === "object"
      && held.tracks && typeof held.tracks === "object") {
      if (!held.swipeDays || typeof held.swipeDays !== "object") held.swipeDays = {};
      return held;
    }
  } catch { /* none kept, or unreadable */ }
  return fresh();
}

function writeTally(tally, storage) {
  try { storage.setItem(TALLY_KEY, JSON.stringify(tally)); return true; } catch { return false; }
}

// A track's key carries a letter, so the keys keep the order they were written in:
// an all digit key would be sorted as a number and the cap would drop the wrong ones.
const trackKey = (contentId) => `t${contentId}`;

/** Count an answer given on this phone; a genre verified counts as the track's genre. */
export function take(answer, track = {}, storage = globalThis.localStorage) {
  const tally = readTally(storage);
  if (SWIPE_KINDS.includes(answer.kind)) {
    const key = dayKey(answer.phone_time);
    if (!key) return false;
    const day = tally.days[key] || (tally.days[key] = {});
    day[answer.kind] = (day[answer.kind] || 0) + 1;
    if (answer.id) {
      tally.swipeDays[String(answer.id)] = key;
      const ids = Object.keys(tally.swipeDays);
      for (const old of ids.slice(0, Math.max(0, ids.length - SWIPE_DAYS_MAX))) delete tally.swipeDays[old];
    }
  } else if (JUDGED.includes(answer.kind)) {
    const key = trackKey(answer.content_id);
    const row = tally.tracks[key] || {};
    delete tally.tracks[key];
    const value = answer.kind === "genre" && answer.value === "verified" ? String(track.genre || "") : String(answer.value || "");
    if (!value) return false;
    // Each kind keeps its last few answers, newest last, by answer id: an undo
    // takes off only its own, and the one before it counts again.
    const given = (Array.isArray(row[answer.kind]) ? row[answer.kind] : []).filter((one) => one[0] !== String(answer.id || ""));
    given.push([String(answer.id || ""), value]);
    row[answer.kind] = given.slice(-ANSWERS_KEPT);
    tally.tracks[key] = row;
    const keys = Object.keys(tally.tracks);
    for (const old of keys.slice(0, Math.max(0, keys.length - TRACKS_MAX))) delete tally.tracks[old];
  } else {
    return false;
  }
  return writeTally(tally, storage);
}

/** Take back the count of an answer undone on this phone, from the day it was given. */
export function untake(answer, storage = globalThis.localStorage) {
  const tally = readTally(storage);
  if (SWIPE_KINDS.includes(answer.kind)) {
    const id = String(answer.id || "");
    const day = tally.days[tally.swipeDays[id] || dayKey(answer.phone_time)];
    delete tally.swipeDays[id];
    if (!day || !day[answer.kind]) return false;
    day[answer.kind] -= 1;
  } else if (JUDGED.includes(answer.kind)) {
    const row = tally.tracks[trackKey(answer.content_id)];
    const given = row && Array.isArray(row[answer.kind]) ? row[answer.kind] : [];
    const kept = given.filter((one) => one[0] !== String(answer.id || ""));
    if (kept.length === given.length) return false;
    if (kept.length) row[answer.kind] = kept; else delete row[answer.kind];
    if (!Object.keys(row).length) delete tally.tracks[trackKey(answer.content_id)];
  } else {
    return false;
  }
  return writeTally(tally, storage);
}

/** What the charts show, read from a tally. */
export function summary(tally, now = new Date()) {
  const kinds = Object.fromEntries(SWIPE_KINDS.map((kind) => [kind, 0]));
  let sifted = 0;
  let activeDays = 0;
  for (const day of Object.values(tally.days)) {
    let any = 0;
    for (const kind of SWIPE_KINDS) {
      const n = Math.max(0, Number(day[kind]) || 0);
      kinds[kind] += n;
      any += n;
    }
    sifted += any;
    if (any) activeDays += 1;
  }
  const days = [];
  for (let back = DAYS_SHOWN - 1; back >= 0; back -= 1) {
    const date = new Date(now.getFullYear(), now.getMonth(), now.getDate() - back);
    const held = tally.days[dayKey(date)] || {};
    const byKind = Object.fromEntries(SWIPE_KINDS.map((kind) => [kind, Math.max(0, Number(held[kind]) || 0)]));
    days.push({ key: dayKey(date), date, byKind, total: SWIPE_KINDS.reduce((sum, kind) => sum + byKind[kind], 0) });
  }
  const energy = { low: 0, medium: 0, high: 0, peak: 0 };
  const vocals = { yes: 0, no: 0 };
  const genres = new Map();
  const last = (given) => (Array.isArray(given) && given.length ? given[given.length - 1][1] : "");
  for (const row of Object.values(tally.tracks)) {
    const band = last(row.energy);
    const sung = last(row.vocals);
    const genre = last(row.genre);
    if (band in energy) energy[band] += 1;
    if (sung in vocals) vocals[sung] += 1;
    if (genre) genres.set(genre, (genres.get(genre) || 0) + 1);
  }
  const topGenres = [...genres].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, GENRES_SHOWN);
  return { kinds, sifted, days, today: days[days.length - 1].total,
    average: activeDays ? Math.round(sifted / activeDays) : 0, energy, vocals, topGenres, since: tally.since };
}

/** The last count of removals waiting at the Mac's gate, with when it was read, or null. */
export function readRemovals(storage = globalThis.localStorage) {
  try {
    const held = JSON.parse(storage.getItem(REMOVALS_KEY) || "null");
    if (held && Number.isInteger(held.remove) && held.remove >= 0 && typeof held.readAt === "number") return held;
  } catch { /* none kept */ }
  return null;
}

export function keepRemovals(remove, readAt, storage = globalThis.localStorage) {
  try { storage.setItem(REMOVALS_KEY, JSON.stringify({ remove, readAt })); } catch { /* this page only */ }
}

// Drawing. Every chart is inline SVG or plain elements, coloured from the app's
// own variables, so light and dark follow the page.

// The SVG namespace, read from an element the HTML parser made, so no address is
// written in the app's files.
let svgSpace = "";
function svgNamespace() {
  if (!svgSpace) {
    const holder = document.createElement("div");
    holder.innerHTML = "<svg></svg>";
    svgSpace = holder.firstChild.namespaceURI;
  }
  return svgSpace;
}

function el(name, attrs = {}, ...children) {
  const node = name.startsWith("svg:") ? document.createElementNS(svgNamespace(), name.slice(4)) : document.createElement(name);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "text") node.textContent = value;
    else if (key === "style") node.style.cssText = value;
    else node.setAttribute(key, value);
  }
  for (const child of children) if (child) node.append(child);
  return node;
}

const COLOURS = { like: "var(--like)", dislike: "var(--dislike)", skip: "var(--skip)", favorite: "var(--favorite)" };

/** A ring of segments around a figure; an empty ring when every value is nothing. */
export function donut(segments, figure, caption, { size = 132, width = 14 } = {}) {
  const radius = (size - width) / 2;
  const around = 2 * Math.PI * radius;
  const total = segments.reduce((sum, one) => sum + one.value, 0);
  const svg = el("svg:svg", { viewBox: `0 0 ${size} ${size}`, class: "donut", role: "img",
    "aria-label": `${caption}: ${figure}` });
  svg.append(el("svg:circle", { cx: size / 2, cy: size / 2, r: radius, class: "donut-track", "stroke-width": width }));
  let offset = 0;
  for (const one of segments) {
    if (!one.value || !total) continue;
    const length = (one.value / total) * around;
    // A hairline gap between segments, never wider than a short segment.
    const gap = segments.filter((s) => s.value).length > 1 ? Math.min(3, length / 3) : 0;
    svg.append(el("svg:circle", { cx: size / 2, cy: size / 2, r: radius, class: "donut-part", "data-kind": one.kind || "",
      "stroke-width": width, "stroke-dasharray": `${Math.max(0, length - gap)} ${around}`,
      "stroke-dashoffset": String(-offset), transform: `rotate(-90 ${size / 2} ${size / 2})`,
      style: `stroke: ${one.colour}` }));
    offset += length;
  }
  svg.append(el("svg:text", { x: size / 2, y: size / 2 - 2, class: "donut-figure", "text-anchor": "middle", text: figure }));
  svg.append(el("svg:text", { x: size / 2, y: size / 2 + 18, class: "donut-caption", "text-anchor": "middle", text: caption }));
  return svg;
}

/** The last days' swipes as stacked columns, today last and marked. */
export function dayBars(days, { width = 320, height = 120 } = {}) {
  const top = Math.max(1, ...days.map((day) => day.total));
  const slot = width / days.length;
  const bar = Math.max(6, slot * 0.58);
  const chart = height - 18;
  const svg = el("svg:svg", { viewBox: `0 0 ${width} ${height}`, class: "days", role: "img",
    "aria-label": `Swipes on each of the last ${days.length} days, today ${days[days.length - 1].total}` });
  svg.append(el("svg:line", { x1: 0, x2: width, y1: chart + 0.5, y2: chart + 0.5, class: "days-base" }));
  days.forEach((day, i) => {
    const x = i * slot + (slot - bar) / 2;
    const group = el("svg:g", { class: "day", "data-day": day.key, "data-total": String(day.total) });
    let y = chart;
    for (const kind of SWIPE_KINDS) {
      const h = (day.byKind[kind] / top) * (chart - 4);
      if (h <= 0) continue;
      y -= h;
      group.append(el("svg:rect", { x, y, width: bar, height: h, rx: Math.min(3, bar / 2), style: `fill: ${COLOURS[kind]}` }));
    }
    if (!day.total) group.append(el("svg:rect", { x, y: chart - 2, width: bar, height: 2, rx: 1, class: "day-empty" }));
    const today = i === days.length - 1;
    group.append(el("svg:text", { x: x + bar / 2, y: height - 3, "text-anchor": "middle",
      class: today ? "day-label today" : "day-label", text: "SMTWTFS"[day.date.getDay()] }));
    svg.append(group);
  });
  return svg;
}

/** Labelled horizontal bars, each against the largest. */
export function meterRows(rows) {
  const top = Math.max(1, ...rows.map((row) => row.value));
  return el("div", { class: "meters" }, ...rows.map((row) => el("div", { class: "meter" },
    el("span", { class: "meter-label", text: row.label }),
    el("span", { class: "meter-track" }, el("span", { class: "meter-fill",
      style: `width: ${(row.value / top) * 100}%; background: ${row.colour || "var(--accent)"}` })),
    el("span", { class: "meter-value", text: String(row.value) }))));
}

/** A legend of the swipe kinds with their counts. */
export function legend(kinds) {
  return el("ul", { class: "legend" }, ...SWIPE_KINDS.map((kind) => el("li", { "data-kind": kind },
    el("span", { class: "swatch", style: `background: ${COLOURS[kind]}` }),
    el("span", { text: SWIPE_WORDS[kind] }), el("strong", { text: String(kinds[kind]) }))));
}

export const WORDS = { swipe: SWIPE_WORDS, energy: ENERGY_WORDS, vocals: VOCAL_WORDS, colours: COLOURS };
export { el };
