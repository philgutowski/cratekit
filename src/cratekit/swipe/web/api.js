// The phone's client for the Mac's routes, contract.json version 1.
// Same origin only: every address is a path, so nothing here can reach another host.

export const VERSION = 1;
export const PREFIX = "/api/v1";
export const PATHS = {
  pair: `${PREFIX}/pair`,
  playlists: `${PREFIX}/playlists`,
  deal: `${PREFIX}/deal`,
  clip: `${PREFIX}/clip/`,
  cover: `${PREFIX}/cover/`,
  genres: `${PREFIX}/genres`,
  answers: `${PREFIX}/answers`,
  history: `${PREFIX}/history`,
  status: `${PREFIX}/status`,
  approval: `${PREFIX}/approval`,
  shares: `${PREFIX}/shares`,
  approve: `${PREFIX}/approve`,
  landing: `${PREFIX}/landing`,
  land: `${PREFIX}/land`,
};

const TOKEN_KEY = "swipe.token";
const PHONE_KEY = "swipe.phone";

/** A refusal or a failure, with the status the Mac answered (0 for no answer). */
export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

function read(key) {
  try { return localStorage.getItem(key) || ""; } catch { return ""; }
}

function write(key, value) {
  try {
    if (value) localStorage.setItem(key, value); else localStorage.removeItem(key);
  } catch { /* private mode: held for this page only */ }
}

export const session = {
  token: read(TOKEN_KEY),
  phone: read(PHONE_KEY),
  paired() { return Boolean(this.token && this.phone); },
  save(token, phone) {
    this.token = token; this.phone = phone;
    write(TOKEN_KEY, token); write(PHONE_KEY, phone);
  },
  forget() { this.save("", ""); },
};

/** Listeners told when the Mac refuses the token, so the app shows pairing again. */
const unpairedListeners = new Set();
export function onUnpaired(listener) { unpairedListeners.add(listener); }

// U1079: told false when a request gets no answer at all, true when the Mac
// answers anything, a refusal included.
const reachListeners = new Set();
export function onReach(listener) { reachListeners.add(listener); }
function reached(answered) { for (const listener of reachListeners) listener(answered); }

/** Only a same origin path under the prefix is ever fetched. */
export function sameOriginPath(address) {
  return typeof address === "string" && address.startsWith(`${PREFIX}/`) && !address.includes("//")
    && !address.includes("..");
}

async function call(path, { method = "GET", body, signal, raw = false } = {}) {
  const headers = {};
  if (session.token) headers.Authorization = `Bearer ${session.token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(path, {
      method, headers, signal, cache: "no-store", credentials: "omit",
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (error && error.name === "AbortError") throw error;
    reached(false);
    throw new ApiError(0, "network", "The Mac did not answer.");
  }
  reached(true);
  if (response.status === 401) {
    session.forget();
    for (const listener of unpairedListeners) listener();
    throw new ApiError(401, "unpaired", "This phone is not paired.");
  }
  if (!response.ok) {
    let code = "refused";
    let message = `The Mac refused (${response.status}).`;
    let reason = "";
    let appliedBy = "";
    try {
      const document = await response.json();
      if (document && document.error) {
        code = String(document.error.code || code);
        message = String(document.error.message || message);
        // U1010: an Approve the Mac's rules refused names the status code that says why.
        if (typeof document.reason === "string") reason = document.reason;
        // U1058: an Approve another phone's Approve already applied names that phone.
        if (typeof document.applied_by === "string") appliedBy = document.applied_by;
      }
    } catch { /* not JSON: the status says enough */ }
    const error = new ApiError(response.status, code, message);
    error.reason = reason;
    error.appliedBy = appliedBy;
    throw error;
  }
  if (raw) return response.blob();
  const document = await response.json();
  if (!document || document.version !== VERSION) {
    throw new ApiError(response.status, "version",
      "The Mac speaks another version of the swipe routes. Update Cratekit on both.");
  }
  return document;
}

export async function pair(code, name) {
  const saved = session.token;
  session.token = "";
  try {
    const reply = await call(PATHS.pair, { method: "POST", body: { code, name } });
    if (!reply.token || !reply.phone) throw new ApiError(200, "pair", "The Mac sent no token.");
    session.save(String(reply.token), String(reply.phone));
    return reply;
  } catch (error) {
    session.token = saved;
    throw error;
  }
}

export const playlists = () => call(PATHS.playlists);

/** New downloads' id as the phone keeps a source (U1068); no playlist id has an @. */
export const NEW_SOURCE = "@new";

export function deal(count, playlist, released = [], order = "shuffle") {
  const query = new URLSearchParams({ count: String(count) });
  // New downloads is newest first unless the phone sends its order, so it always does.
  if (order && (order !== "shuffle" || playlist === NEW_SOURCE)) query.set("order", order);
  if (playlist === NEW_SOURCE) query.set("source", "new");
  else if (playlist) query.set("playlist", playlist);
  if (released.length) query.set("released", released.join(","));
  return call(`${PATHS.deal}?${query}`);
}

/** A clip or cover, fetched with the token into memory. */
export function media(address, signal) {
  if (!sameOriginPath(address)) {
    return Promise.reject(new ApiError(0, "address", "The Mac dealt an address off its own routes."));
  }
  return call(address, { raw: true, signal });
}

export const genres = () => call(PATHS.genres);

export const sendAnswers = (answers) =>
  call(PATHS.answers, { method: "POST", body: { version: VERSION, answers } });

export const history = (limit = 50) => call(`${PATHS.history}?limit=${limit}`);

/** The Mac's status: why answers wait, the last apply, and this phone's count waiting. */
export const status = () => call(PATHS.status);

/** What waits at the Mac's apply gate (U1010): the counts and the digest they were read from. */
export const approval = () => call(PATHS.approval);

/** U1058: this phone's share of the work and all phones' together, each {waiting, applied, held}. */
export const shares = () => call(PATHS.shares);

/**
 * Approve the plan those counts were read from; the Mac refuses one that changed since.
 * byHand says a person tapped it (U1235): without it the Mac holds a plan over its removal limit.
 */
export const approve = (digest, { byHand = false } = {}) => call(PATHS.approve, {
  method: "POST", body: byHand ? { digest, by_hand: true } : { digest } });

/** U1187: the landing waiting at its gate, shown only to a phone the Mac turned landing approval on for. */
export const landing = () => call(PATHS.landing);

/** Approve that landing, by its run and the digest its counts were read from; never sent automatically. */
export const land = (runId, digest) => call(PATHS.land, { method: "POST", body: { run_id: runId, digest } });
