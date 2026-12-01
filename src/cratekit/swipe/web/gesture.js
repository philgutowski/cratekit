// The drag on the top card: it follows the finger, names the answer it would give,
// and on release either flies off with that answer or springs back with none.

/** The share of the card's width (sideways) or height (up and down) a drag must pass. */
export const THRESHOLD_X = 0.3;
export const THRESHOLD_Y = 0.22;
/** A quick flick passes at a shorter distance, in pixels per millisecond. */
const FLICK_SPEED = 0.6;
const FLICK_MIN = 0.12;

/** The answer a drag of dx, dy on a card of width by height would give, or "". */
export function answerFor(dx, dy, width, height, speed = 0) {
  const sideways = Math.abs(dx) >= Math.abs(dy);
  const share = sideways ? Math.abs(dx) / width : Math.abs(dy) / height;
  const needed = speed >= FLICK_SPEED ? FLICK_MIN : (sideways ? THRESHOLD_X : THRESHOLD_Y);
  if (share < needed) return "";
  if (sideways) return dx > 0 ? "like" : "dislike";
  return dy > 0 ? "skip" : "favorite";
}

/** How strongly the drag leans to each answer, 0 to 1, for the stamps. */
export function leaning(dx, dy, width, height) {
  const sideways = Math.abs(dx) >= Math.abs(dy);
  const share = sideways ? Math.abs(dx) / width / THRESHOLD_X : Math.abs(dy) / height / THRESHOLD_Y;
  const kind = sideways ? (dx > 0 ? "like" : "dislike") : (dy > 0 ? "skip" : "favorite");
  return { kind: dx === 0 && dy === 0 ? "" : kind, amount: Math.min(1, share) };
}

/**
 * Bind the drag to a card element. onLean(kind, amount) shows the stamp;
 * onAnswer(kind) is called once the card has flown off; nothing is called for a
 * drag that springs back.
 */
export function bindDrag(card, { onLean, onAnswer }) {
  let start = null;
  let last = null;

  const move = (event) => {
    if (!start || event.pointerId !== start.id) return;
    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;
    last = { dx, dy, t: event.timeStamp, x: event.clientX, y: event.clientY, prev: last };
    card.style.transform = `translate(${dx}px, ${dy}px) rotate(${dx / 18}deg)`;
    const lean = leaning(dx, dy, card.offsetWidth, card.offsetHeight);
    onLean(lean.kind, lean.amount);
  };

  const end = (event) => {
    if (!start || event.pointerId !== start.id) return;
    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;
    const prev = last && last.prev;
    const span = prev ? Math.max(1, event.timeStamp - prev.t) : 1;
    const speed = prev ? Math.hypot(event.clientX - prev.x, event.clientY - prev.y) / span : 0;
    start = null;
    last = null;
    card.classList.remove("dragging");
    const kind = event.type === "pointercancel" ? "" : answerFor(dx, dy, card.offsetWidth, card.offsetHeight, speed);
    if (!kind) {
      card.style.transform = "";
      onLean("", 0);
      return;
    }
    flyOff(card, kind).then(() => onAnswer(kind));
  };

  card.addEventListener("pointerdown", (event) => {
    if (start || event.button > 0 || card.classList.contains("leaving")) return;
    if (event.target.closest("button")) return;
    start = { id: event.pointerId, x: event.clientX, y: event.clientY };
    last = null;
    card.classList.add("dragging");
    try { card.setPointerCapture(event.pointerId); } catch { /* synthetic pointer */ }
  });
  card.addEventListener("pointermove", move);
  card.addEventListener("pointerup", end);
  card.addEventListener("pointercancel", end);
}

/** Send the card off the screen in the answer's direction. */
export function flyOff(card, kind) {
  const far = Math.max(window.innerWidth, window.innerHeight) * 1.3;
  const to = {
    like: [far, 40, 24], dislike: [-far, 40, -24], skip: [0, far, 0], favorite: [0, -far, 0],
  }[kind];
  card.classList.add("leaving");
  card.style.transform = `translate(${to[0]}px, ${to[1]}px) rotate(${to[2]}deg)`;
  return new Promise((resolve) => setTimeout(resolve, 220));
}
