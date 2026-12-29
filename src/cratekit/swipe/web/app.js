// The phone screen: one track at a time, a swipe answers it, the next is already loaded.

import * as api from "./api.js";
import { NEW_SOURCE } from "./api.js";
import { bindDrag, flyOff } from "./gesture.js";
import { Outbox, QUICK_UNDO_MS, SWIPES } from "./outbox.js";
import { FIT, ORDERS, ORDER_KEY, PACK_SIZES, Pack, SIZE_KEY, wantedOrder, wantedSetting } from "./pack.js";
import { TrackQueue } from "./queue.js";
import * as stats from "./stats.js";
import { Wave } from "./wave.js";

const $ = (selector, root = document) => root.querySelector(selector);
const app = $("#app");
const audio = $("#clip");
const card = $("#card");
const under = $("#card-next");
const wave = new Wave($("#wave"), audio);

// The sheets that open over the deck, named here alone (U1228): the deck goes on
// being drawn and its clip played under each, so closing one shows it as it stands.
const SHEETS = new Set(["source", "history", "genres", "stats"]);

/** Whether the deck is on the screen, itself or under a sheet. */
function deckShown() {
  return app.dataset.screen === "deck" || SHEETS.has(app.dataset.screen);
}

// The Home Screen app on some iOS versions hands the page a viewport shorter
// than its screen by the status bar it draws under, so a frame of 100dvh left a
// band of empty paper below the four buttons (U1032). Only there, on an iPhone
// with a notch or an island, in portrait and short by its own top inset, does
// the frame take the screen's height. A Safari tab, an installed app on any
// other system, an older iPhone's in call bar, a keyboard and every other
// browser keep 100dvh.
const INSET_SLACK = 8;
function fitFrame() {
  app.style.removeProperty("--frame-height");
  const inset = parseFloat(getComputedStyle(app).paddingTop) || 0;
  const short = screen.height - window.innerHeight;
  const portrait = window.innerHeight > window.innerWidth;
  if (navigator.standalone === true && portrait && inset >= 40 && Math.abs(short - inset) <= INSET_SLACK) {
    app.style.setProperty("--frame-height", `${screen.height}px`);
  }
}
fitFrame();
window.addEventListener("resize", fitFrame);
const SOURCE_KEY = "swipe.source";
/** The genres the Mac last gave, kept so the genre sheet works with no connection. */
const GENRES_KEY = "swipe.genres";
// The Mac's playlist tree with each playlist's members, kept for offline (U1045).
const TREE_KEY = "swipe.tree";
// New downloads as the Mac last gave it, `{days, since, count}`, kept for offline (U1068).
const NEW_KEY = "swipe.new";

const KIND_LABEL = {
  like: "Kept", dislike: "Deleted", skip: "Skipped", favorite: "Favourited",
  vocals: "Vocals", genre: "Genre", energy: "Energy", undo: "Undone",
};
// An energy answer in words, as the history shows it.
const ENERGY_WORDS = { low: "Low", medium: "Medium", high: "High", peak: "Peak" };
// Peak (U1126) after High: the band only a person's mark files a track into, so the
// Mac never deals it as the band a track is filed in and shows it chosen only by hand.
const ENERGY = ["low", "medium", "high", "peak"];

let source = readSource();
let busy = false;
let sheetReturn = "deck";
// Paused by hand: holds across tracks until play is tapped.
let paused = false;

// The pack and the outbox are separate stores: a clip leaves the phone only when
// the Mac's reply to the answers names its answer as recorded.
const pack = new Pack({ onChange: () => queue.fill() });
pack.setMembers(keptTree() || []);
pack.setNew(keptNew());
const outbox = new Outbox({ onChange: renderSaved, onReadBack: (results) => pack.readBack(results).catch(() => 0)
  .finally(() => { refreshStatus(); }) });
const queue = new TrackQueue({ pack, onChange: renderDeck, source: source.id });

function readSource() {
  try {
    const held = JSON.parse(localStorage.getItem(SOURCE_KEY) || "null");
    if (held && typeof held.id === "string") return { id: held.id, name: String(held.name || "Playlist") };
  } catch { /* the default */ }
  return { id: "", name: "Whole library" };
}

/** Whether Sift runs as the Home Screen app, where Safari's seven day clearing of a
 * site's storage does not reach (U1042); in a browser tab it does. */
function standalone() {
  if (navigator.standalone === true) return true;
  try { return window.matchMedia("(display-mode: standalone)").matches; } catch { return false; }
}

const TAB_LINE = "In a browser tab, the browser may clear answers not yet on the Mac. "
  + "To keep them, add Sift to the Home Screen: tap Share, then Add to Home Screen.";

function show(screen) {
  app.dataset.screen = screen;
}

function toast(text) {
  const box = $("#toast");
  box.textContent = text;
  box.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { box.hidden = true; }, 2200);
}

// Pairing.

$("#pair-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const error = $("#pair-error");
  const button = $("#pair-submit");
  error.hidden = true;
  button.disabled = true;
  try {
    await api.pair($("#pair-code").value.trim(), $("#pair-name").value.trim());
    $("#pair-code").value = "";
    outbox.schedule();
    show("start");
  } catch (failure) {
    error.textContent = failure.status === 403 || failure.status === 401
      ? "That code was not accepted. Codes work once and expire, so ask the Mac for a new one."
      : failure.status === 429 ? "Too many tries. Wait a minute, then ask the Mac for a new code."
        : failure.message;
    error.hidden = false;
  } finally {
    button.disabled = false;
  }
});

api.onUnpaired(() => {
  dismissUndo();
  audio.pause();
  show("pair");
});

// The one tap iOS needs before audio may play.

function silentClip() {
  const rate = 8000;
  const samples = 800;
  const buffer = new ArrayBuffer(44 + samples);
  const view = new DataView(buffer);
  const text = (at, value) => [...value].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  text(0, "RIFF"); view.setUint32(4, 36 + samples, true); text(8, "WAVE"); text(12, "fmt ");
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, rate, true); view.setUint32(28, rate, true); view.setUint16(32, 1, true);
  view.setUint16(34, 8, true); text(36, "data"); view.setUint32(40, samples, true);
  new Uint8Array(buffer, 44).fill(128);
  return URL.createObjectURL(new Blob([buffer], { type: "audio/wav" }));
}

$("#start-button").addEventListener("click", () => {
  audio.src = silentClip();
  audio.dataset.id = "";
  audio.play().catch(() => {});
  show("deck");
  queue.reset(source.id);
  refreshStatus();
});

// The deck.

function hue(text) {
  let hash = 0;
  for (const c of String(text)) hash = (hash * 31 + c.charCodeAt(0)) >>> 0;
  return hash % 360;
}

function initials(track) {
  const words = `${track.artist || ""} ${track.title || ""}`.split(/\s+/).filter(Boolean);
  return words.slice(0, 2).map((w) => w[0].toUpperCase()).join("") || "?";
}

function fillCard(element, track) {
  const img = $(".cover", element);
  const fallback = $(".cover-fallback", element);
  element.hidden = !track;
  if (!track) return;
  element.dataset.id = track.content_id;
  $(".artist", element).textContent = track.artist || "Unknown artist";
  $(".title", element).textContent = track.title || "Untitled";
  if (track.coverUrl) {
    if (img.getAttribute("src") !== track.coverUrl) img.src = track.coverUrl;
    img.hidden = false;
    fallback.hidden = true;
  } else {
    img.removeAttribute("src");
    img.hidden = true;
    fallback.hidden = false;
    fallback.textContent = initials(track);
    fallback.style.setProperty("--h", hue(track.content_id));
  }
}

function glowFrom(track) {
  if (!track || !track.coverUrl) { app.style.removeProperty("--glow"); return; }
  if (track.glow) { app.style.setProperty("--glow", track.glow); return; }
  const img = new Image();
  img.onload = () => {
    try {
      const canvas = document.createElement("canvas");
      canvas.width = 1; canvas.height = 1;
      const context = canvas.getContext("2d");
      context.drawImage(img, 0, 0, 1, 1);
      const [r, g, b] = context.getImageData(0, 0, 1, 1).data;
      track.glow = `rgb(${r} ${g} ${b})`;
      if (queue.current === track) app.style.setProperty("--glow", track.glow);
    } catch { /* no glow */ }
  };
  img.src = track.coverUrl;
}

/** One Vocals or Energy button (U1247): the answer a person set reads "by hand", or
 * "you" for one given on this phone. The answer the track is filed under is
 * outlined in dashes unless it is the one chosen, and reads "now" only while nobody
 * has set one by hand. Nothing says who did not set it: a band moved on the account
 * reads as the Mac's own (R-3329). */
function renderAnswer(button, filed, hand, local, note = "") {
  const value = button.dataset.value;
  const now = filed === value && !hand;
  button.classList.toggle("chosen", hand === value);
  button.classList.toggle("model", filed === value);
  $(".tag", button).textContent = hand === value ? (local ? "you" : "by hand") : now ? "now" : note;
  if (now) button.setAttribute("aria-label", `${$("span", button).textContent}, current`);
  else button.removeAttribute("aria-label");
}

function renderJudge(track) {
  const yes = $("#vocals-yes");
  const no = $("#vocals-no");
  for (const button of [yes, no]) {
    renderAnswer(button, track ? track.vocals : null, track ? (track.handLocal || track.hand_vocals) : null,
      Boolean(track && track.handLocal));
    button.disabled = !track;
  }
  // Energy (U1023): the band the track is filed in marked, the hand answer chosen. A
  // track whose bucket the Mac says does not split by energy takes none; one dealt
  // with no word on the split (a pack from before U1023, a taxonomy the Mac could not
  // read) takes one, with no band marked, since the Mac records it either way.
  const split = Boolean(track) && track.energy_split !== false;
  for (const value of ENERGY) {
    const button = $(`#energy-${value}`);
    if (!button) continue;
    renderAnswer(button, split ? track.energy_band : null, split ? (track.energyLocal || track.hand_energy) : null,
      Boolean(track && track.energyLocal), track && !split && value === "medium" ? "no split" : "");
    button.disabled = !split;
  }
  const group = $(".energy");
  if (group) group.title = track && !split ? "This genre is not sorted by energy" : "";
  const genre = track ? (track.genreLocal || track.genre) : "";
  $("#genre-label").textContent = genre || "No genre";
  const verify = $("#genre-verify");
  verify.classList.toggle("chosen", Boolean(track && track.genreAnswered));
  $(".tag", verify).textContent = track && track.genreAnswered ? (track.genreLocal ? "chosen" : "verified") : "tap to verify";
  verify.disabled = !track || !genre;
  $("#genre-change").disabled = !track;
}

/** The heart shows a track that is a favourite already (U1063): one the Mac dealt as a
 * favourite, Pink or in All Favorites, or one this phone has just favourited. A pack
 * from before the field reads as no favourite. Pressing it still answers favourite. */
let favouring = "";

function renderFavourite(track) {
  const button = $(".act.favorite");
  const held = Boolean(track) && (track.favorite === true || favouring === track.content_id);
  button.classList.toggle("held", held);
  button.setAttribute("aria-label", held ? "Favourite, already a favourite" : "Favourite");
}

function renderDeck() {
  if (!deckShown()) return;
  // An answer neither store took stops the deck: nothing more is answered until it is saved (U1042).
  const unsaved = outbox.unsaved();
  const status = unsaved ? "unsaved" : queue.status;
  const track = queue.current;
  $("#deck-unsaved").hidden = !unsaved;
  $("#unsaved-line").textContent = !unsaved ? ""
    : outbox.saving() ? "Saving the answer on this phone."
      : `Answers cannot be saved on this phone: ${plural(unsaved, "answer")} unsaved. Free some space or leave private browsing, then try again.`
        + (outbox.unsavedRemovals() ? " Until it saves, leaving Sift sends an answer you took back." : "");
  $("#unsaved-retry").hidden = !unsaved || outbox.saving();
  $("#deck-loading").hidden = status !== "loading";
  $("#deck-empty").hidden = status !== "empty";
  // New downloads empty says so in plain words (U1068).
  const fresh = source.id === NEW_SOURCE;
  $("#empty-title").textContent = fresh ? `Nothing new in the last ${newDays()} days` : "Nothing left here";
  $("#empty-line").textContent = fresh ? "Every track added lately is answered or waiting. Sync to bring in more."
    : "Every track from this source is answered or waiting.";
  $("#deck-error").textContent = queue.error && queue.error.status !== 401 ? queue.error.message : "";
  app.dataset.deck = status;
  if (!busy) {
    fillCard(card, track);
    fillCard(under, queue.ready[0] || null);
  }
  renderJudge(track);
  renderFavourite(track);
  for (const button of document.querySelectorAll(".act")) button.disabled = !track || Boolean(unsaved);
  if (track && audio.dataset.id !== track.content_id) {
    audio.src = track.clipUrl;
    audio.dataset.id = track.content_id;
    if (!paused && document.visibilityState !== "hidden") audio.play().catch(() => {});
    glowFrom(track);
  }
  if (!track) {
    audio.pause();
    audio.dataset.id = "";
  }
  wave.show(track);
}

// U1079: whether the last request reached the Mac. A request with no answer at
// all shows the banner; any answer, a refusal included, takes it away.
let unreachable = false;

function reachLine() {
  const waiting = outbox.pending().length;
  return "This phone cannot reach the Mac. "
    + (waiting ? `${plural(waiting, "answer")} ${waiting === 1 ? "waits" : "wait"} on this phone to send. ` : "")
    + "Open the Tailscale app on this phone and tap Connect, then come back to Sift.";
}

function renderReach() {
  const banner = $("#reach-banner");
  banner.hidden = !unreachable;
  banner.textContent = unreachable ? reachLine() : "";
}

// While the banner shows the Mac is asked again, on a timer and each time the
// app comes back to the screen, so it goes once Tailscale is back even with
// nothing waiting to send.
const REACH_AGAIN_MS = 15000;

function reachAgain() {
  clearTimeout(reachAgain.timer);
  if (unreachable) reachAgain.timer = setTimeout(() => { refreshStatus(); reachAgain(); }, REACH_AGAIN_MS);
}

api.onReach((answered) => {
  if (unreachable === !answered) return;
  unreachable = !answered;
  renderReach();
  reachAgain();
});

document.addEventListener("visibilitychange", () => {
  if (unreachable && document.visibilityState === "visible") refreshStatus();
});

function renderBadge() {
  const waiting = outbox.items.length;
  const badge = $("#pending-count");
  badge.textContent = String(waiting);
  badge.hidden = waiting === 0;
}

// Whether the browser granted persistent storage, as the pack reads it; null until read.
let kept = null;

async function readKept() {
  const storage = navigator.storage || {};
  kept = storage.persisted ? Boolean(await storage.persisted().catch(() => false)) : false;
  renderUnsent();
}

/** History's line: the answers not yet on the Mac, always, and whether the browser keeps them. */
function renderUnsent() {
  const unsaved = outbox.unsaved();
  $("#unsent-note").textContent = `${plural(outbox.items.length, "answer")} not yet on the Mac`
    + (unsaved ? `; ${plural(unsaved, "change")} not saved on this phone` : "") + ". "
    + (kept === null ? "" : kept ? "The browser keeps Sift's storage." : "The browser may clear Sift's storage.");
}

/** The outbox changed or a store answered: the badge, History's line and the deck. */
function renderSaved() {
  renderBadge();
  renderReach();
  renderUnsent();
  renderDeck();
}

$("#unsaved-retry").addEventListener("click", () => outbox.save());

// Pause and play, by hand, from the lock screen, and when the app is put away.

/** Play the shown card's clip, unless paused by hand, the app is put away (the
 * lock screen's play aside), or no deck is on the screen. */
function resume({ hidden = false } = {}) {
  const track = queue.current;
  if (paused || (!hidden && document.visibilityState === "hidden") || !deckShown()
      || !track || audio.dataset.id !== track.content_id) return;
  audio.play().catch(() => {});
}

function setPaused(on, { hidden = false } = {}) {
  paused = on;
  const button = $("#pause-button");
  button.dataset.paused = String(on);
  button.setAttribute("aria-label", on ? "Play" : "Pause");
  if (on) audio.pause(); else resume({ hidden });
}

$("#pause-button").addEventListener("click", () => setPaused(!paused));
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden") audio.pause(); else resume();
});
window.addEventListener("pagehide", () => audio.pause());
if ("mediaSession" in navigator) {
  try {
    navigator.mediaSession.setActionHandler("pause", () => setPaused(true));
    navigator.mediaSession.setActionHandler("play", () => setPaused(false, { hidden: true }));
  } catch { /* no lock screen controls */ }
}

// The quick Undo after a Delete. It shows inside the outbox's hold, so the answer
// is still the phone's while it shows; the next swipe, its time ending or a sheet
// opening dismisses it.

let quick = null;

function dismissUndo() {
  if (quick) clearTimeout(quick.timer);
  quick = null;
  $("#quick-undo").hidden = true;
}

function offerUndo(given) {
  dismissUndo();
  quick = { answer: given, timer: setTimeout(dismissUndo, QUICK_UNDO_MS) };
  $("#quick-undo").hidden = false;
}

$("#quick-undo-button").addEventListener("click", () => {
  // While the next card flies off, the answer it is about to give is for the card shown.
  if (busy || card.classList.contains("leaving")) return;
  const given = quick && quick.answer;
  dismissUndo();
  if (!given) return;
  if (!outbox.undo(given.id)) { toast("Already sent to the Mac."); return; }
  stats.untake(given);
  if (queue.restore(given.content_id)) pack.unanswer(given.id).catch(() => 0);
  else putBack(given);
});

/** Record an answer and count it for the Stats sheet (U1048). */
function give(track, kind, value = "") {
  // A second vocals, energy or genre answer replaces an unsent one in the outbox,
  // so the one it replaces is taken off the tally first.
  if (!SWIPES.includes(kind)) {
    for (const one of outbox.items) {
      if (!one.sent && one.answer.content_id === track.content_id && one.answer.kind === kind) stats.untake(one.answer);
    }
  }
  const given = outbox.add(track, kind, value);
  stats.take(given, track);
  return given;
}

/** Answer the card shown with a swipe kind, after it has left the screen. */
function answer(kind) {
  const track = queue.current;
  if (!track) return;
  dismissUndo();
  const given = give(track, kind);
  favouring = "";
  pack.answered(track.content_id, given.id).catch(() => 0);
  if (kind === "dislike") offerUndo(given);
  // The card is reused: it returns to the middle with no transition, the style
  // flushed before the transition is put back, or it would slide back in view.
  card.classList.add("arriving");
  card.classList.remove("leaving");
  card.style.transform = "";
  busy = false;
  queue.advance();
  void card.offsetWidth;
  card.classList.remove("arriving");
}

function stamp(kind, amount) {
  card.dataset.lean = kind;
  card.style.setProperty("--lean", String(amount));
}

bindDrag(card, {
  onLean: stamp,
  onAnswer: (kind) => { stamp("", 0); answer(kind); },
});

for (const button of document.querySelectorAll(".act")) {
  button.addEventListener("click", () => {
    const kind = button.dataset.kind;
    if (busy || card.classList.contains("leaving") || !queue.current || !SWIPES.includes(kind)) return;
    busy = true;
    dismissUndo();
    stamp(kind, 1);
    if (kind === "favorite") {
      favouring = queue.current.content_id;
      renderFavourite(queue.current);
    }
    flyOff(card, kind).then(() => { stamp("", 0); answer(kind); });
  });
}

for (const button of [$("#vocals-yes"), $("#vocals-no")]) {
  button.addEventListener("click", () => {
    const track = queue.current;
    if (!track) return;
    remember(track, "vocals");
    give(track, "vocals", button.dataset.value);
    track.handLocal = button.dataset.value;
    renderJudge(track);
  });
}

for (const value of ENERGY) {
  const button = $(`#energy-${value}`);
  // A shell cached from before U1023 has no energy buttons; the next load brings them.
  if (button) button.addEventListener("click", () => {
    const track = queue.current;
    if (!track || track.energy_split === false) return;
    remember(track, "energy");
    give(track, "energy", value);
    track.energyLocal = value;
    renderJudge(track);
  });
}

$("#genre-verify").addEventListener("click", () => {
  const track = queue.current;
  if (!track || !(track.genreLocal || track.genre)) return;
  remember(track, "genre");
  if (track.genreLocal) give(track, "genre", track.genreLocal);
  else give(track, "genre", "verified");
  track.genreAnswered = true;
  renderJudge(track);
});

$("#genre-change").addEventListener("click", () => openSheet("genres"));

$("#empty-again").addEventListener("click", () => queue.reset(source.id));
$("#empty-source").addEventListener("click", () => openSheet("source"));

// Sheets.

function openSheet(name) {
  dismissUndo();
  if (app.dataset.screen === "deck") sheetReturn = "deck";
  show(name);
  if (name === "source") loadTree();
  if (name === "history") loadHistory();
  if (name === "genres") loadGenres();
  if (name === "stats") loadStats();
}

for (const close of document.querySelectorAll("[data-close]")) {
  close.addEventListener("click", () => show(sheetReturn));
}

$("#source-button").addEventListener("click", () => {
  if (app.dataset.screen === "deck") openSheet("source");
});
$("#history-button").addEventListener("click", () => {
  if (app.dataset.screen === "deck") openSheet("history");
});
$("#stats-button").addEventListener("click", () => {
  if (app.dataset.screen === "deck") openSheet("stats");
});

// Whether the Mac answered the playlist tree in this opening of the source sheet.
// Offline, a source can still be chosen: one pack serves every source, so a choice
// lets nothing go (U1045), and only a source with tracks on this phone is offered.
let reachable = false;
const KEPT_NOTE = "The Mac cannot be reached: these are the playlists it gave last time. "
  + "A playlist with tracks on this phone can be chosen.";
const KEPT_NOTE_REFUSED = "These are the playlists it gave last time.";

function choose(id, name) {
  dismissUndo();
  if (id !== source.id) {
    source = { id, name };
    try { localStorage.setItem(SOURCE_KEY, JSON.stringify(source)); } catch { /* this page only */ }
    $("#source-name").textContent = name;
    queue.reset(id);
  }
  show("deck");
}

$('#screen-source .choice[data-playlist=""]').addEventListener("click", () => choose("", "Whole library"));
// New downloads starts newest first (U1068); the order chosen after still applies.
$("#new-choice").addEventListener("click", () => {
  if (source.id !== NEW_SOURCE) {
    try { localStorage.setItem(ORDER_KEY, "newest"); } catch { /* the deal still asks newest */ }
    showOrder();
  }
  choose(NEW_SOURCE, "New downloads");
});

/** The deck's order (U1046), kept on the phone: a change takes the held deck again
 * from the pack in the new order at once, with no connection needed, and later
 * deals ask the Mac for it. */
function showOrder() {
  for (const button of document.querySelectorAll("#deck-order button")) {
    button.setAttribute("aria-pressed", String(button.dataset.order === wantedOrder()));
  }
}

for (const button of document.querySelectorAll("#deck-order button")) {
  if (!ORDERS.includes(button.dataset.order)) continue;
  button.addEventListener("click", () => {
    if (button.dataset.order === wantedOrder()) return;
    try { localStorage.setItem(ORDER_KEY, button.dataset.order); } catch { /* the default stands */ }
    showOrder();
    dismissUndo();
    queue.reset(source.id);
  });
}
showOrder();

function treeItem(node) {
  const item = document.createElement("li");
  if (node.kind === "folder") {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = node.name;
    const list = document.createElement("ul");
    for (const child of node.children || []) list.append(treeItem(child));
    details.append(summary, list);
    item.append(details);
    return item;
  }
  const button = document.createElement("button");
  button.type = "button";
  button.className = "leaf";
  button.dataset.playlist = node.id;
  const name = document.createElement("span");
  name.textContent = node.name;
  const count = document.createElement("small");
  button.append(name, count);
  if (node.kind === "playlist") {
    count.dataset.tracks = node.tracks == null ? "" : String(node.tracks);
    count.textContent = count.dataset.tracks;
    button.addEventListener("click", () => choose(node.id, node.name));
  } else {
    button.disabled = true;
    count.textContent = node.kind === "smart" ? "smart" : "";
  }
  button.classList.toggle("current", node.id === source.id);
  item.append(button);
  return item;
}

async function loadTree() {
  const tree = $("#tree");
  const note = $("#tree-note");
  reachable = false;
  note.textContent = "Loading playlists";
  try {
    const items = await refreshTree();
    tree.replaceChildren(...items.map(treeItem));
    note.textContent = items.length ? "" : "The library has no playlists.";
    reachable = navigator.onLine !== false;
  } catch (failure) {
    const kept = keptTree();
    if (kept) {
      tree.replaceChildren(...kept.map(treeItem));
      note.textContent = failure.status === 0 ? KEPT_NOTE : `${failure.message} ${KEPT_NOTE_REFUSED}`;
    } else {
      note.textContent = `${failure.message} Only the tracks on this phone can be swiped.`;
    }
  }
  if (app.dataset.screen === "source") showLoaded(reachable);
}

/** Ask the Mac for the tree, hand its members to the pack and keep it. */
async function refreshTree() {
  const reply = await api.playlists();
  const items = reply.items || [];
  pack.setMembers(items);
  keepTree(items);
  // A Mac before U1068 names no window, and New downloads is not offered.
  const window_ = reply.new && typeof reply.new.since === "string" ? reply.new : null;
  pack.setNew(window_);
  try { localStorage.setItem(NEW_KEY, JSON.stringify(window_)); } catch { /* read online only */ }
  return items;
}

function keptNew() {
  try {
    const kept = JSON.parse(localStorage.getItem(NEW_KEY) || "null");
    return kept && typeof kept.since === "string" ? kept : null;
  } catch {
    return null;
  }
}

/** The days New downloads reaches back, as the Mac last gave them. */
function newDays() {
  const kept = keptNew();
  return kept && Number.isInteger(kept.days) ? kept.days : 30;
}

/** The tree as the Mac gave it, kept so the sheet and the pack read it offline. */
function keepTree(items) {
  try { localStorage.setItem(TREE_KEY, JSON.stringify(items)); } catch { /* read online only */ }
}

function keptTree() {
  try {
    const kept = JSON.parse(localStorage.getItem(TREE_KEY) || "null");
    return Array.isArray(kept) ? kept : null;
  } catch {
    return null;
  }
}

/** How many tracks the phone holds, and how many of them each source holds, at
 * the top of the source sheet and on each playlist's row (U1045); with the Mac out
 * of reach a source with none of its tracks here cannot be chosen. */
async function showLoaded(open) {
  const leaves = [...document.querySelectorAll("#tree button.leaf")]
    .filter((leaf) => $("small", leaf).dataset.tracks !== undefined);
  const window_ = keptNew();
  const ids = [...new Set(["", source.id, ...(window_ ? [NEW_SOURCE] : []),
    ...leaves.map((leaf) => leaf.dataset.playlist)])];
  const held = await pack.counts(ids).catch(() => new Map());
  const on = (id) => held.get(id) || 0;
  $("#loaded-note").textContent = `On this phone: ${on("")} tracks ready offline`
    + (source.id ? `, ${on(source.id)} of them in ${source.name}` : "");
  const whole = $('#screen-source .choice[data-playlist=""]');
  whole.classList.toggle("current", source.id === "");
  // New downloads (U1068): the Mac's count of tracks in it with no answer, read
  // when it last answered, and how many of them this phone holds now.
  const fresh = $("#new-choice");
  fresh.hidden = !window_;
  if (window_) {
    const days = Number.isInteger(window_.days) ? window_.days : 30;
    const mac = Number.isInteger(window_.count) && open ? `${window_.count} new in the last ${days} days, ` : "";
    $("#new-count").textContent = `${mac}${on(NEW_SOURCE) ? `${on(NEW_SOURCE)} on this phone` : "none on this phone"}`;
    fresh.classList.toggle("current", source.id === NEW_SOURCE);
    fresh.disabled = !open && source.id !== NEW_SOURCE && !on(NEW_SOURCE);
  }
  whole.disabled = !open && source.id !== "" && !on("");
  for (const leaf of leaves) {
    const id = leaf.dataset.playlist;
    const count = $("small", leaf);
    leaf.classList.toggle("current", id === source.id);
    const total = count.dataset.tracks ? `${count.dataset.tracks} ${count.dataset.tracks === "1" ? "track" : "tracks"}, ` : "";
    count.textContent = `${total}${on(id) ? `${on(id)} on this phone` : "none on this phone"}`;
    // Offline, a playlist with none of its tracks here has nothing to deal.
    leaf.disabled = !open && id !== source.id && !on(id);
  }
}

async function loadGenres() {
  const list = $("#genre-list");
  const note = $("#genres-note");
  list.replaceChildren();
  note.textContent = "Loading genres";
  let reply;
  try {
    // Asked each time the sheet opens, so a genre the Mac no longer declares is never offered.
    reply = await keepGenres();
    note.textContent = reply.taxonomy ? `From the ${reply.taxonomy} taxonomy` : "";
  } catch (failure) {
    reply = keptGenres();
    if (!reply) { note.textContent = failure.message; return; }
    // The Mac still checks each genre when the answer reaches it.
    note.textContent = failure.status === 0
      ? "The Mac cannot be reached: these are the genres it gave last time."
      : `${failure.message} These are the genres the Mac gave last time.`;
  }
  const track = queue.current;
  const held = track ? (track.genreLocal || track.genre) : "";
  list.replaceChildren(...offeredFolders(reply).map(({ genre, folder, parent }) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = folder;
    // The bucket folder holding it, drawn beside the name (U1065).
    if (parent) button.dataset.in = parent;
    button.classList.toggle("current", genre === held);
    button.addEventListener("click", () => {
      const now = queue.current;
      if (now) {
        remember(now, "genre");
        give(now, "genre", genre);
        now.genreLocal = genre;
        now.genreAnswered = true;
      }
      show("deck");
      renderJudge(queue.current);
    });
    item.append(button);
    return item;
  }));
}

/** The genre folders a genres reply offers (U1065): its `folders`, each shown by
 * its name and sending its genre; from an older Mac, or a list kept before, each
 * genre named as itself. */
function offeredFolders(reply) {
  const given = (Array.isArray(reply.folders) ? reply.folders : [])
    .filter((one) => one && typeof one.genre === "string" && one.genre);
  if (given.length) {
    return given.map((one) => ({ genre: one.genre, folder: one.folder || one.genre, parent: one.parent || "" }));
  }
  return (reply.genres || []).map((genre) => ({ genre, folder: genre, parent: "" }));
}

/** Ask the Mac for its genres and keep the answer for a time with no connection. */
async function keepGenres() {
  const reply = await api.genres();
  try {
    localStorage.setItem(GENRES_KEY, JSON.stringify({
      taxonomy: reply.taxonomy || "", genres: reply.genres || [], folders: reply.folders || [],
    }));
  } catch { /* shown this time only */ }
  return reply;
}

function keptGenres() {
  try {
    const kept = JSON.parse(localStorage.getItem(GENRES_KEY) || "null");
    return kept && Array.isArray(kept.genres) && kept.genres.length ? kept : null;
  } catch {
    return null;
  }
}

const MARKS = { vocals: ["handLocal"], genre: ["genreLocal", "genreAnswered"], energy: ["energyLocal"] };

/** Keep the card's vocals, energy or genre mark as it stood before the phone's unsent
 * answer of that kind, the mark the Mac holds, so an undo can put it back. */
function remember(track, kind) {
  if (outbox.hasUnsent(track.content_id, kind)) return;
  track.base = track.base || {};
  track.base[kind] = Object.fromEntries(MARKS[kind].map((field) => [field, track[field]]));
}

/** Put back on the card the mark an undone vocals, energy or genre answer replaced. */
function forget(entry) {
  const track = queue.current;
  const marks = MARKS[entry.kind];
  if (!track || track.content_id !== entry.content_id || !marks) return;
  const before = (track.base && track.base[entry.kind]) || {};
  for (const field of marks) {
    if (before[field] === undefined) delete track[field]; else track[field] = before[field];
  }
  renderJudge(track);
}

/** A swipe taken back: its track returns to the deck from the pack. */
function putBack(entry) {
  if (!SWIPES.includes(entry.kind)) return;
  pack.unanswer(entry.id).then(() => queue.revive(), () => 0);
}

function historyRow(entry, { undoable = false, refused = "" } = {}) {
  const item = document.createElement("li");
  item.dataset.id = entry.id;
  const what = document.createElement("div");
  what.className = "what";
  const title = document.createElement("strong");
  title.textContent = entry.title || "Untitled";
  const artist = document.createElement("span");
  artist.textContent = entry.artist || "Unknown artist";
  what.append(title, artist);
  const state = document.createElement("div");
  state.className = "state";
  const kind = document.createElement("span");
  kind.className = `kind ${entry.kind}`;
  const value = entry.kind === "energy" ? (ENERGY_WORDS[entry.value] || entry.value) : entry.value;
  kind.textContent = (KIND_LABEL[entry.kind] || entry.kind) + (value ? `: ${value}` : "");
  const where = document.createElement("small");
  where.textContent = refused ? `refused by the Mac: ${refused}`
    : undoable ? "on this phone" : [entry.state, entry.reason].filter(Boolean).join(", ");
  state.append(kind, where);
  item.append(what, state);
  if (undoable) {
    const undo = document.createElement("button");
    undo.type = "button";
    undo.className = "undo";
    undo.textContent = "Undo";
    undo.addEventListener("click", () => {
      if (quick && quick.answer.id === entry.id) dismissUndo();
      if (outbox.undo(entry.id)) {
        stats.untake(entry);
        item.remove();
        forget(entry);
        putBack(entry);
        toast("Taken back. The Mac never saw it.");
      } else {
        toast("Already sent to the Mac.");
        loadHistory();
      }
    });
    item.append(undo);
  }
  if (refused) {
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "undo";
    remove.textContent = "Remove";
    remove.addEventListener("click", () => {
      if (outbox.discard(entry.id)) { stats.untake(entry); item.remove(); forget(entry); putBack(entry); }
    });
    item.append(remove);
  }
  return item;
}

async function loadHistory() {
  const list = $("#history-list");
  const note = $("#history-note");
  const local = outbox.items.slice().reverse();
  showStorage();
  renderUnsent();
  const rows = local.map((one) => historyRow(one.answer, { undoable: !one.sent && !one.refused, refused: one.refused || "" }));
  list.replaceChildren(...rows);
  note.textContent = "Loading what the Mac recorded";
  try {
    const reply = await api.history(50);
    const shown = new Set(local.map((one) => one.answer.id));
    const sent = (reply.answers || []).filter((entry) => !shown.has(String(entry.id)));
    list.append(...sent.map((entry) => historyRow(entry, { undoable: false })));
    note.textContent = list.children.length ? "" : "No answers yet.";
  } catch (failure) {
    note.textContent = failure.message;
  }
}

/** What the phone carries, and whether the browser keeps it, under the pack controls. */
// While Fill now runs, how far it has come, so nothing else writes Ready offline early.
let packing = null;

async function showStorage(lead = "") {
  const line = $("#storage-note");
  const setting = wantedSetting();
  for (const button of document.querySelectorAll("#pack-sizes button")) {
    button.setAttribute("aria-pressed", String(button.dataset.size === String(setting)));
  }
  if (packing) {
    line.textContent = setting === FIT ? `Packing ${packing.held}, as many as fit` : `Packing ${Math.min(packing.held, setting)} of ${setting}`;
    return;
  }
  readKept();
  try {
    line.textContent = lead + readyLine(await pack.usage());
  } catch {
    line.textContent = lead;
  }
}

function readyLine(held) {
  const megabytes = (held.bytes / 1e6).toFixed(1);
  return `Ready offline: ${held.tracks} tracks, ${megabytes} MB, `
    + (held.kept ? "kept by the browser." : "may be cleared by the browser when space runs short; it is fetched again.")
    + (held.waiting ? ` ${held.waiting} answered, kept until the Mac reads them back.` : "")
    + (held.refused ? ` The browser refused more space, so the pack holds ${held.size}.` : "")
    + (held.room ? ` ${space(held.room.usage)} used of ${space(held.room.quota)} the browser offers.` : "");
}

/** A size in bytes as the ready line says it (U1047). */
function space(bytes) {
  return bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${(bytes / 1e6).toFixed(1)} MB`;
}

for (const button of document.querySelectorAll("#pack-sizes button")) {
  if (button.dataset.size !== FIT && !PACK_SIZES.includes(Number(button.dataset.size))) continue;
  button.addEventListener("click", () => {
    try { localStorage.setItem(SIZE_KEY, button.dataset.size); } catch { /* the default stands */ }
    showStorage();
  });
}

const STOPPED = {
  full: "",
  exhausted: "The Mac has no more tracks for this source. ",
  refused: "",
  room: "The pack stops here to leave room for your answers. ",
  stopped: "Stopped. ",
};

// Stop, while Fill now runs (U1047): what is held stays.
$("#pack-stop").addEventListener("click", () => pack.halt());

$("#pack-fill").addEventListener("click", async () => {
  const fill = $("#pack-fill");
  if (fill.disabled) return;
  fill.disabled = true;
  // In a tab the fill says first that the browser may clear the answers (U1042).
  $("#fill-tab-note").textContent = standalone() ? "" : TAB_LINE;
  $("#fill-tab-note").hidden = standalone();
  packing = { held: 0 };
  $("#pack-stop").hidden = false;
  showStorage();
  // The genre sheet's list, kept for the flight even if the sheet is never opened.
  // Never held past a few seconds after the fill: a genres call left hanging ends the wait.
  const genres = keepGenres().then(() => true, () => false);
  const genresOrLate = () => Promise.race([genres, new Promise((resolve) => setTimeout(() => resolve(false), 5000))]);
  // The playlists and their members too (U1045), so a pack filled from Whole
  // library sorts by playlist offline without the source sheet ever opened.
  const playlists = refreshTree().then(() => true, () => false);
  try {
    const done = await pack.fill(source.id, (held) => { packing = { held }; showStorage(); });
    let lead = STOPPED[done.stop] || "";
    if (done.stop === "error") {
      lead = done.error && done.error.status === 0 ? "The Mac could not be reached. " : `${(done.error && done.error.message) || "The fill stopped."} `;
    }
    if (done.held) queue.revive();
    if (!(await genresOrLate()) && !keptGenres()) lead += "The genre list could not be kept, so choosing a genre needs the Mac. ";
    if (!(await Promise.race([playlists, new Promise((resolve) => setTimeout(() => resolve(false), 5000))])) && !keptTree()) {
      lead += "The playlists could not be kept, so offline only Whole library can be chosen. ";
    }
    packing = null;
    await showStorage(lead);
  } finally {
    packing = null;
    $("#pack-stop").hidden = true;
    fill.disabled = false;
  }
});

// The Mac's status (U1009): one line, read at start, after each sync and back
// online, and kept, so offline it shows the last line read and how long ago.

const STATUS_KEY = "swipe.status";
// While a run is under way, the status is read again this often until it ends.
const STATUS_AGAIN_MS = 5000;
// Each reason the Mac holds answers, said as a DJ would (U1033): alone, and
// with how many of this phone's answers wait on it.
const WAITS = {
  rekordbox_open: { alone: "Waiting until rekordbox is closed on the Mac",
    mine: (n) => `${answers(n)} waiting until rekordbox is closed` },
  backup_stale: { alone: "Waiting for a fresh backup on the Mac",
    mine: (n) => `${answers(n)} waiting for a fresh backup` },
  // The Mac's code for a person needed also covers a last run that waited on
  // anything else, so "your OK" is said only while an Approve is offered.
  needs_person: { alone: "Waiting on the Mac", mine: (n) => `${answers(n)} waiting on the Mac`,
    asking: (n) => (n ? `${answers(n)} waiting for your OK` : "Waiting for your OK") },
};

function waitFor(reason) {
  return Object.hasOwn(WAITS, String(reason)) ? WAITS[reason] : null;
}

// What holds answers right now, read live by the Mac's own gate checks (U1080),
// each said as a DJ would; one the Mac could not read is said as such.
const BLOCKERS = {
  rekordbox_open: { known: "rekordbox is closed", unknown: "the Mac can tell rekordbox is closed" },
  backup_stale: { known: "a fresh backup", unknown: "the Mac can read its backup ages" },
  volume_away: { known: "the library volume is back", unknown: "the Mac can find the library volume" },
};

// The last run's waits the live list reads, so an empty list says they lifted.
const LIFTED = new Set(["rekordbox_open", "backup_stale"]);

// The Mac's live list, or null from an older Mac that sends none.
function blockersOf(facts) {
  return Array.isArray(facts.blockers) ? facts.blockers : null;
}

// "until rekordbox is closed and a fresh backup"; a stale backup alone keeps
// its own words; null when the Mac named one this phone cannot say.
function blockedBy(blockers) {
  const said = blockers.map((one) => (one && Object.hasOwn(BLOCKERS, String(one.code))
    ? BLOCKERS[one.code][one.known === true ? "known" : "unknown"] : null));
  if (!said.length || said.includes(null)) return null;
  if (said.length === 1 && said[0] === BLOCKERS.backup_stale.known) return "for a fresh backup";
  return `until ${said.length === 1 ? said[0] : `${said.slice(0, -1).join(", ")} and ${said.at(-1)}`}`;
}

function plural(n, one, many = `${one}s`) {
  return `${n} ${n === 1 ? one : many}`;
}

function answers(n) {
  return plural(n, "answer");
}

function ago(ms) {
  const minutes = Math.floor(Math.max(0, ms) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  return hours < 48 ? `${hours}h ago` : `${Math.floor(hours / 24)}d ago`;
}

// Only this phone's own answers under way are said as applying: a run another
// phone started is the Mac's business, as its reason is.
function applyingMine(facts, fresh) {
  return Boolean(facts.applying && fresh && Number(facts.waiting));
}

function statusLine(facts, now, fresh, asking = false) {
  const mine = Number(facts.waiting) || 0;
  if (applyingMine(facts, fresh)) return "Applying your answers on the Mac";
  // The reason is the Mac's, over every phone's answers: said here only when
  // this phone has answers of its own waiting, or its own Approve was refused (U1010).
  const wait = waitFor(facts.reason);
  // U1080: every blocker holding them now, over the last run's one reason. An
  // empty list clears only what it reads, so only a wait it covers is said lifted.
  const live = mine && !facts.refused ? blockersOf(facts) : null;
  if (live && live.length) return `${answers(mine)} waiting ${blockedBy(live) || "on the Mac"}`;
  if (live && LIFTED.has(facts.reason)) {
    return asking ? `No longer held: ${answers(mine)} waiting for your OK`
      : `No longer held: ${answers(mine)} to apply at the next sync`;
  }
  // U1235: held for removing more than the Mac applies with nobody at its gate.
  if (facts.reason === "needs_person" && facts.overLimit && (mine || asking)) return overLine(facts.overLimit, mine, asking);
  if (wait && asking && wait.asking) return wait.asking(mine);
  if (wait && mine) return wait.mine(mine);
  if (wait && facts.refused) return wait.alone;
  let line = lastLine(facts.last_apply, now);
  if (mine) line += `. ${answers(mine)} to apply at the next sync`;
  return line;
}

/** "3 answers waiting for your OK: 73 to delete, over the Mac's limit of 50" (U1235). */
function overLine(over, mine, asking) {
  const wait = WAITS.needs_person;
  return `${asking ? wait.asking(mine) : wait.mine(mine)}: ${over.remove === null
    ? "the Mac could not count the deletes" : `${over.remove} to delete, over the Mac's limit of ${over.limit}`}`;
}

// The Mac's {remove, limit}, or null when nothing is held over its limit, or an older Mac says none.
function overLimitOf(sent) {
  if (!sent || typeof sent !== "object" || !Number.isInteger(sent.limit)) return null;
  return { remove: Number.isInteger(sent.remove) ? sent.remove : null, limit: sent.limit };
}

/** What the last apply did, and when. */
function lastLine(last, now) {
  if (!last) return "Nothing applied yet";
  const at = Date.parse(last.at);
  let line = Number.isNaN(at) ? "Applied" : `Applied ${ago(now - at)}`;
  const done = [];
  if (last.removed) done.push(`${last.removed} deleted`);
  if (last.favourited) done.push(`${last.favourited} favourited`);
  if (last.genres) done.push(plural(Number(last.genres), "genre"));
  if (last.vocals) done.push(plural(Number(last.vocals), "vocals answer"));
  if (last.energy) done.push(plural(Number(last.energy), "energy band"));
  if (done.length) line += `: ${done.join(", ")}`;
  return line;
}

function readStatus() {
  try {
    const held = JSON.parse(localStorage.getItem(STATUS_KEY) || "null");
    if (held && held.facts && typeof held.readAt === "number") return held;
  } catch { /* none kept */ }
  return null;
}

let heldStatus = readStatus();

let statusFresh = false;
// The Approve offered by hand, set by renderApproval below (U1010, U1053).
let shownApproval = null;

function renderStatus(fresh = statusFresh) {
  statusFresh = fresh;
  const element = $("#mac-status");
  const held = heldStatus;
  if (!held) { element.hidden = true; renderMacStats(); return; }
  const now = Date.now();
  element.textContent = statusLine(held.facts, now, fresh, Boolean(shownApproval)) + (fresh ? "" : `, as of ${ago(now - held.readAt)}`);
  const blocked = Boolean(blockersOf(held.facts) && blockersOf(held.facts).length);
  element.dataset.waiting = String(Boolean((waitFor(held.facts.reason) || blocked) && Number(held.facts.waiting))
    && !applyingMine(held.facts, fresh));
  element.hidden = false;
  renderMacStats();
}

// Stats (U1048): the sheet shows the Mac's line the deck no longer shows, and
// the Stats button carries a dot while the Mac waits on something.
function renderMacStats() {
  const element = $("#mac-status");
  // A wait of this phone's own answers, or this phone's own Approve refused (U1010).
  const refused = Boolean(heldStatus && heldStatus.facts.refused && waitFor(heldStatus.facts.reason));
  $("#stats-button").dataset.waiting = String(!element.hidden && (element.dataset.waiting === "true" || refused));
  $("#stats-mac").textContent = element.hidden ? "Not heard from yet" : element.textContent;
  const last = heldStatus ? lastLine(heldStatus.facts.last_apply, Date.now()) : "";
  $("#stats-last").textContent = last && !element.textContent.startsWith(last) ? `Last sync: ${last}` : "";
}

const MEGA = 1e6;
function size(bytes) {
  return bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${(bytes / MEGA).toFixed(bytes >= 1e8 ? 0 : 1)} MB`;
}

async function loadStats() {
  // Read afresh, so "ago" is said from now in both of the Mac card's lines.
  renderStatus();
  renderSifting();
  renderRemovals(null);
  renderStorage();
  try {
    const reply = await api.approval();
    const remove = Number(reply.counts && reply.counts.remove);
    if (!Number.isInteger(remove) || remove < 0) throw new Error("no count");
    stats.keepRemovals(remove, Date.now());
    renderRemovals({ remove, fresh: true });
  } catch (failure) {
    // The Mac's own words where it answered (rekordbox open, no database), else no answer.
    const said = failure && failure.status && failure.message
      ? String(failure.message).replace(/\.$/, "").replace(/^\w/, (c) => c.toLowerCase()) : "";
    renderRemovals({ failed: said || "the Mac did not answer" });
  }
}

function renderSifting() {
  const shown = stats.summary(stats.readTally());
  const words = stats.WORDS;
  $("#swipe-donut").replaceChildren(stats.donut(stats.SWIPE_KINDS.map((kind) => (
    { kind, value: shown.kinds[kind], colour: words.colours[kind] })), String(shown.sifted), "sifted"));
  $("#swipe-legend").replaceChildren(stats.legend(shown.kinds));
  $("#swipe-days").replaceChildren(stats.dayBars(shown.days));
  $("#swipe-pace").textContent = `${plural(shown.today, "swipe")} today, ${shown.average} a day on the days you sift.`;
  $("#energy-meters").replaceChildren(...(Object.values(shown.energy).some(Boolean) ? [stats.meterRows(ENERGY.map((band, i) => (
    { label: words.energy[band], value: shown.energy[band],
      colour: `color-mix(in srgb, var(--accent) ${40 + i * 20}%, var(--card))` })))] : []));
  $("#vocal-meters").replaceChildren(...(shown.vocals.yes || shown.vocals.no ? [stats.meterRows([
    { label: words.vocals.yes, value: shown.vocals.yes, colour: "var(--favorite)" },
    { label: words.vocals.no, value: shown.vocals.no, colour: "var(--skip)" }])] : []));
  $("#genre-meters").replaceChildren(...(shown.topGenres.length ? [stats.meterRows(shown.topGenres.map(([genre, n]) => (
    { label: genre, value: n, colour: "var(--like)" })))] : []));
  const since = new Date(shown.since);
  $("#stats-since").textContent = `Counted on this phone since ${Number.isNaN(since.getTime()) ? "it started" : since.toLocaleDateString()}.`;
}

/** The Deletes waiting: those still on the phone, and those at the Mac's gate. */
function renderRemovals(macRead) {
  const onPhone = outbox.pending().filter((one) => !one.sent && one.answer.kind === "dislike").length;
  const kept = stats.readRemovals();
  const atMac = macRead && macRead.fresh ? macRead.remove : kept ? kept.remove : null;
  const box = $(".removal");
  box.dataset.known = String(atMac !== null);
  $("#removal-total").textContent = atMac !== null ? String(onPhone + atMac) : onPhone ? `${onPhone}+` : "?";
  const whole = Math.max(1, onPhone + (atMac || 0));
  $(".split-phone").style.flex = `${onPhone} 0 0`;
  $(".split-mac").style.flex = `${atMac === null ? whole : atMac} 0 0`;
  $("#removal-split").hidden = !onPhone && !atMac && atMac !== null;
  $("#removal-phone").textContent = `${plural(onPhone, "Delete")} on this phone, not sent yet`;
  let mac;
  if (macRead && macRead.fresh) mac = `${atMac} at the Mac, removed at the next apply`;
  else if (kept) mac = `${kept.remove} at the Mac as of ${ago(Date.now() - kept.readAt)}`
    + (macRead && macRead.failed ? `, since ${macRead.failed}` : "");
  else mac = macRead && macRead.failed ? `How many wait at the Mac is unknown: ${macRead.failed}` : "Asking the Mac";
  $("#removal-mac").textContent = mac;
}

async function renderStorage() {
  let held = null;
  try { held = await pack.usage(); } catch { /* shown as unknown */ }
  let estimate = null;
  try { estimate = navigator.storage && navigator.storage.estimate ? await navigator.storage.estimate() : null; } catch { /* none */ }
  const used = estimate && Number(estimate.usage) > 0 ? Number(estimate.usage) : null;
  const quota = estimate && Number(estimate.quota) > 0 ? Number(estimate.quota) : null;
  const ring = $("#storage-ring");
  if (used !== null && quota !== null) {
    const share = Math.min(1, used / quota);
    const percent = share > 0 && share < 0.01 ? "<1%" : `${Math.round(share * 100)}%`;
    ring.replaceChildren(stats.donut([{ value: used, colour: "var(--accent)" }, { value: Math.max(0, quota - used), colour: "transparent" }],
      percent, "of allowed"));
    ring.hidden = false;
  } else {
    ring.replaceChildren();
    ring.hidden = true;
  }
  const lines = [];
  const line = (strong, rest) => {
    const p = document.createElement("p");
    const b = document.createElement("strong");
    b.textContent = strong;
    p.append(b, rest);
    lines.push(p);
  };
  if (held) {
    line(size(held.bytes), " of clips and covers");
    line(String(held.tracks), held.tracks === 1 ? " track ready offline" : " tracks ready offline");
    if (held.waiting) line(String(held.waiting), " answered, kept until the Mac reads them back");
  } else {
    line("Unknown", ", the pack could not be read");
  }
  if (used !== null && quota !== null) line(size(used), ` used of ${size(quota)} the browser allows`);
  if (held) lines.push(Object.assign(document.createElement("p"), {
    textContent: held.kept ? "Kept by the browser." : "The browser may clear it when space runs short." }));
  $("#storage-lines").replaceChildren(...lines);
}

// Each status read is counted, so an automatic Approve refused is sent again only
// from a later read (U1053). A read an Approve itself asked for passes
// { auto: false }, so an automatic Approve never starts another and never loops.
let statusReads = 0;

async function refreshStatus({ auto = true } = {}) {
  if (!api.session.paired()) return;
  try {
    const reply = await api.status();
    const facts = { reason: String(reply.reason || "none"), last_apply: reply.last_apply || null,
      waiting: Number(reply.waiting) || 0, applying: reply.applying === true,
      // U1080: kept only as the Mac sent it, a list, so an older Mac's reads as none sent.
      blockers: Array.isArray(reply.blockers) ? reply.blockers.filter((one) => one && typeof one === "object")
        .map((one) => ({ code: String(one.code), known: one.known === true })) : null,
      overLimit: overLimitOf(reply.over_limit) };
    heldStatus = { facts, readAt: Date.now() };
    try { localStorage.setItem(STATUS_KEY, JSON.stringify(heldStatus)); } catch { /* this page only */ }
    renderStatus(true);
    clearTimeout(refreshStatus.timer);
    // U1229: a run asked for starts once the swiping stops, and is read once then. That
    // read sends no automatic Approve, so a wait never repeats one.
    const startsIn = Number(reply.starts_in) || 0;
    if (facts.applying) refreshStatus.timer = setTimeout(refreshStatus, STATUS_AGAIN_MS);
    else if (startsIn > 0) refreshStatus.timer = setTimeout(() => refreshStatus({ auto: false }), (startsIn + 1) * 1000);
    statusReads += 1;
    refreshApproval(facts, { read: statusReads, auto });
    refreshLanding();
    refreshShares();
  } catch {
    renderStatus(false);
    hideApproval();
    hideLanding();
    // A blip while a run is under way is read again, never left on the run before.
    clearTimeout(refreshStatus.timer);
    if (heldStatus && heldStatus.facts.applying) refreshStatus.timer = setTimeout(refreshStatus, STATUS_AGAIN_MS);
  }
}

// Approve (U1010): while answers wait for a person, any paired phone is offered
// the counts of what the Mac's plan does and one Approve, bound to the digest the
// counts were read from. Nothing else of the plan is shown, by Phillip's choice.
// Since U1053 all of it lives on the Stats sheet, never on the swipe screen, and
// with Approve automatically on the phone sends that same Approve with no tap.

// What an Approve does, as a DJ counts it (U1033).
function countsLine(counts) {
  const parts = [];
  if (Number(counts.remove)) parts.push(`${Number(counts.remove)} to delete`);
  if (Number(counts.favourite)) parts.push(plural(Number(counts.favourite), "favourite"));
  if (Number(counts.genres)) parts.push(plural(Number(counts.genres), "genre"));
  if (Number(counts.vocals)) parts.push(plural(Number(counts.vocals), "vocal tag"));
  if (Number(counts.energy)) parts.push(plural(Number(counts.energy), "energy band"));
  return `Ready to apply: ${parts.length ? parts.join(", ") : "nothing new"}`;
}

// Approve automatically (U1053), kept on this phone. Off until the person holding
// the phone turns it on: CLAUDE.md reads a phone's Approve as a person answering
// the gate, so the automatic one is that person's standing answer, given here.
const AUTO_KEY = "swipe.autoApprove";
const AUTO_DEFAULT = false;
// The last Approve's outcome, kept so Stats says it after a close and reopen.
const OUTCOME_KEY = "swipe.lastApproval";

function autoApprove() {
  try {
    const kept = localStorage.getItem(AUTO_KEY);
    if (kept === "on" || kept === "off") return kept === "on";
  } catch { /* the default */ }
  return AUTO_DEFAULT;
}

// U1058: this phone's share and all phones' together, as the Mac last counted them, or null.
let heldShares = null;

/** One phone's share in words: answers waiting and applied, and tracks held in a deal. */
function shareWords(share) {
  const n = (value) => Number(value) || 0;
  return `${n(share.waiting)} waiting, ${n(share.applied)} applied, ${n(share.held)} held`;
}

function renderShares() {
  const element = $("#stats-shares");
  const found = heldShares;
  // Shown once all phones' counts differ from this phone's: until then the two lines would say one thing.
  const shown = Boolean(found && ["waiting", "applied", "held"].some(
    (key) => Number(found.phones[key]) !== Number(found.phone[key])));
  element.hidden = !shown;
  element.textContent = shown ? `All phones: ${shareWords(found.phones)}. This phone: ${shareWords(found.phone)}.` : "";
}

async function refreshShares() {
  try {
    const reply = await api.shares();
    if (reply && reply.phone && reply.phones) heldShares = { phone: reply.phone, phones: reply.phones };
  } catch { /* a Mac from before U1058, or none: this phone's own tally stands alone */ }
  renderShares();
}

// The counts and digest last read while answers wait, or null.
let offered = null;
// The last automatic Approve: the digest, the status read it came from, whether
// the Mac refused it, and whether its reply is still awaited, kept across a close
// and reopen. A digest is approved automatically once; one refused, again only
// from a later status read that offers it, the first read after a reopen being
// later. One whose reply this page never read (the app closed while the Mac ran
// it) is read at a reopen as refused, so it is sent again rather than lost; the
// Mac's lock and digest refuse a plan already applied.
const SENT_KEY = "swipe.autoApproved";
let autoSent = readSent();

function readSent() {
  try {
    const kept = JSON.parse(localStorage.getItem(SENT_KEY) || "null");
    if (kept && typeof kept.digest === "string") {
      return { digest: kept.digest, read: 0, refused: kept.refused === true || kept.pending === true, pending: false };
    }
  } catch { /* none kept */ }
  return null;
}

function keepSent() {
  try {
    localStorage.setItem(SENT_KEY, JSON.stringify({ digest: autoSent.digest, refused: autoSent.refused, pending: autoSent.pending }));
  } catch { /* this page only */ }
}

/** A plan that deletes, offered to a phone the Mac does not say may delete (R-2417). */
function neverRemoves(shown) {
  return Number(shown.counts.remove) > 0 && shown.mayRemove !== true;
}

const NEVER_REMOVES = "Not approved: this phone is paired as never removes, and the plan deletes tracks. "
  + "Approve from a phone that may delete, or at the Mac.";

function keepOutcome(said) {
  try { localStorage.setItem(OUTCOME_KEY, JSON.stringify({ said, at: Date.now() })); } catch { /* this page only */ }
}

function keptOutcome() {
  try {
    const kept = JSON.parse(localStorage.getItem(OUTCOME_KEY) || "null");
    if (kept && typeof kept.said === "string" && typeof kept.at === "number") return kept;
  } catch { /* none kept */ }
  return null;
}

function renderApproval() {
  const shown = offered;
  const never = Boolean(shown && neverRemoves(shown));
  // Over the Mac's limit an Approve is a person's tap, automatic or not (U1235).
  const byHand = Boolean(shown && !never && (!autoApprove() || shown.overLimit));
  shownApproval = byHand ? shown : null;
  $("#auto-approve").checked = autoApprove();
  $("#approval").hidden = !shown;
  $("#approve-button").hidden = !byHand;
  if (shown) $("#approval-counts").textContent = countsLine(shown.counts);
  const kept = keptOutcome();
  const note = never ? NEVER_REMOVES : kept ? `${kept.said}, ${ago(Date.now() - kept.at)}` : "";
  $("#approval-note").textContent = note;
  $("#approval-note").hidden = !note;
  renderStatus();
}

function hideApproval() {
  const was = offered;
  offered = null;
  if (was || shownApproval) renderApproval();
}

async function refreshApproval(facts, { read = 0, auto = false } = {}) {
  // Only when answers wait for something the next sync will not do on its own.
  if (facts.reason === "none" || facts.applying) { hideApproval(); return; }
  try {
    const reply = await api.approval();
    if (reply.waiting !== true || typeof reply.digest !== "string" || !reply.digest) { hideApproval(); return; }
    offered = { digest: reply.digest, counts: reply.counts || {}, mayRemove: reply.may_remove,
      overLimit: overLimitOf(reply.over_limit) };
    renderApproval();
    $("#approve-button").disabled = false;
    if (auto && autoApprove() && !neverRemoves(offered) && (!autoSent || autoSent.digest !== offered.digest
      || (autoSent.refused && read > autoSent.read && !offered.overLimit))) {
      autoSent = { digest: offered.digest, read, refused: false, pending: true };
      keepSent();
      approve(offered, { automatic: true });
    }
  } catch {
    hideApproval();
  }
}

/** Send one Approve for the counts shown, by a tap or, automatically, with none. */
async function approve(shown, { automatic = false } = {}) {
  $("#approve-button").disabled = true;
  const tried = autoSent;
  try {
    const reply = await api.approve(shown.digest, { byHand: !automatic });
    if (automatic && tried) {
      tried.pending = false;
      if (tried === autoSent) keepSent();
    }
    const applied = reply.outcome === "applied";
    keepOutcome(`${automatic ? "Approved automatically" : "Approved"}: ${applied ? "applied on the Mac" : "nothing was left to apply"}`);
    if (!automatic) toast(applied ? "Applied on the Mac." : "Nothing to apply on the Mac.");
  } catch (error) {
    if (error.appliedBy) {
      // Another phone's Approve applied this plan first (U1058): said as applied, never as refused.
      if (automatic && tried) {
        tried.pending = false;
        if (tried === autoSent) keepSent();
      }
      keepOutcome(`Already applied on the Mac, approved from ${error.appliedBy}`);
      if (!automatic) toast(`Already applied, approved from ${error.appliedBy}.`);
      offered = null;
      renderApproval();
      refreshStatus({ auto: false });
      return;
    }
    // Kept pending, which a reopen reads as refused too.
    if (automatic && tried) tried.refused = true;
    if (error.status !== 401) {
      keepOutcome(`Not approved: ${String(error.message || "the Mac did not answer").replace(/\.$/, "")}`);
      if (!automatic) toast(error.message);
    }
    if (error.code === "approval-waits" && waitFor(error.reason) && heldStatus) {
      // The Mac's rules refused: the line in Stats and the dot on the Stats button (U1048) say why until the next status
      // read after the next sync, since with applying on its own off nothing on
      // the Mac lifts that wait. The counts wait for that read too.
      heldStatus = { facts: { ...heldStatus.facts, reason: error.reason, applying: false, refused: true }, readAt: Date.now() };
      offered = null;
      renderApproval();
      renderStatus(true);
      return;
    }
  }
  // A plan changed since, or applied: the status and the counts are read again,
  // and nothing is approved automatically from that read.
  offered = null;
  renderApproval();
  refreshStatus({ auto: false });
}

$("#approve-button").addEventListener("click", () => {
  if (shownApproval) approve(shownApproval);
});

$("#auto-approve").addEventListener("change", (event) => {
  try { localStorage.setItem(AUTO_KEY, event.target.checked ? "on" : "off"); } catch { /* this page only */ }
  renderApproval();
  // Turned on with answers waiting: the next status read approves them, read now.
  if (event.target.checked) refreshStatus();
});

// A landing (U1187, decided by Phillip on 2026-12-22, "Yes with app rules"):
// shown only to a phone the Mac turned landing approval on for, its counts and
// the INBOX playlists and nothing else of the plan, and one Approve landing,
// tapped, never sent automatically. The Mac lands it under the menu bar app's
// own rule and refuses, writing nothing, whatever that rule refuses.
let shownLanding = null;

function landingLine(shown) {
  const counts = shown.counts;
  const parts = [`${plural(counts.land, "track")} to land`];
  if (counts.set_aside) parts.push(`${counts.set_aside} set aside`);
  if (counts.present) parts.push(`${counts.present} already in the library`);
  const into = shown.playlists.length ? `; into ${shown.playlists.join(", ")}` : "";
  return `Landing waits: ${parts.join(", ")}${into}`;
}

function renderLanding(note = "") {
  const shown = shownLanding;
  $("#landing").hidden = !shown;
  if (shown) $("#landing-counts").textContent = landingLine(shown);
  $("#landing-note").textContent = note;
  $("#landing-note").hidden = !note;
}

function hideLanding() {
  if (!shownLanding && $("#landing").hidden) return;
  shownLanding = null;
  renderLanding();
}

function landingOf(reply) {
  const counts = reply && reply.counts;
  if (!reply || reply.waiting !== true || typeof reply.digest !== "string" || !reply.digest
    || typeof reply.run_id !== "string" || !reply.run_id || !counts || !Array.isArray(reply.playlists)) return null;
  const whole = ["land", "set_aside", "present"].every((name) => Number.isInteger(counts[name]) && counts[name] >= 0);
  return whole ? { runId: reply.run_id, digest: reply.digest, counts, playlists: reply.playlists.map(String) } : null;
}

async function refreshLanding() {
  try {
    const reply = await api.landing();
    shownLanding = landingOf(reply);
    renderLanding(shownLanding ? "" : String((reply && reply.note) || ""));
    $("#land-button").disabled = false;
  } catch {
    // An older Mac (404), or none: nothing of a landing is shown.
    hideLanding();
  }
}

async function approveLanding(shown) {
  $("#land-button").disabled = true;
  let note = "";
  try {
    await api.land(shown.runId, shown.digest);
    note = "Landing approved: landed on the Mac";
    toast("Landed on the Mac.");
  } catch (error) {
    if (error.appliedBy) {
      note = `Already landed on the Mac, approved from ${error.appliedBy}`;
    } else if (error.status !== 401) {
      note = `Landing not approved: ${String(error.message || "the Mac did not answer").replace(/\.$/, "")}`;
      toast(error.message);
    }
  }
  shownLanding = null;
  renderLanding(note);
  // Read again, so a landing changed since shows its new counts; the note stays until then.
  try {
    const reply = await api.landing();
    shownLanding = landingOf(reply);
    renderLanding(note || String((reply && reply.note) || ""));
  } catch { /* the note stays */ }
  $("#land-button").disabled = false;
}

$("#land-button").addEventListener("click", () => {
  if (shownLanding) approveLanding(shownLanding);
});

// Offline: the app's files from the service worker, the deck from the pack.

if ("serviceWorker" in navigator && window.isSecureContext) {
  navigator.serviceWorker.register("sw.js").catch(() => {});
}
if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => false);
// Pruned once both stores are read, so an answer only IndexedDB held keeps its clip.
outbox.ready.then(() => pack.prune(new Set(outbox.items.map((one) => one.answer.id)))).catch(() => 0);
window.addEventListener("online", () => {
  outbox.flush();
  refreshStatus();
  if (app.dataset.screen === "deck") queue.revive();
});

// Start.

$("#source-name").textContent = source.name;
renderBadge();
renderApproval();
readKept();
// Once per start, in a tab: the browser may clear the answers (U1042).
$("#tab-note").textContent = standalone() ? "" : TAB_LINE;
$("#tab-note").hidden = standalone();
show(api.session.paired() ? "start" : "pair");
