// The admin site's one way to talk to its server (docs/36 section 2). The device token lives in sessionStorage: it goes when the tab closes, the page never
// writes it anywhere else, and every request carries it as a bearer token (no cookie, so nothing here can be made to act by another site).

const BASE = "/encore/api/v1";
const KEY = "encore.admin.token";
// How long a page waits for a read, or for a sign-in (the first page a person meets: it must never wait for ever), before it
// says the server did not answer. A change (making the account, removing a person, a backup) is never cut off: the server may
// still finish it, and its answer can hold what is shown only once (the recovery key).
const WAIT_MS = 10000;

export class Problem extends Error {
  constructor(status, code, message, retryAfterMs = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.retryAfterMs = retryAfterMs;
  }
}

// The first run (setup.js) is signed in by the server's own answer, which is a browser session like any other.
export function keepSession(token) {
  sessionStorage.setItem(KEY, token);
}

export function hasSession() {
  return sessionStorage.getItem(KEY) !== null;
}

export async function api(method, path, body, extraHeaders) {
  method = method.toUpperCase();
  const headers = { Accept: "application/json", ...(extraHeaders || {}) };
  const token = sessionStorage.getItem(KEY);
  if (token !== null) headers.Authorization = "Bearer " + token;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const control = new AbortController();
  // A page waits for what it only READS, and for a sign-in (the first page a person meets, which must never leave the
  // button disabled with no sentence). A change is never cut off: the server may still finish it.
  const waits = method === "GET" || path === "/auth/login";
  const timer = waits ? setTimeout(() => control.abort(), WAIT_MS) : null;
  let response;
  try {
    response = await fetch(BASE + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
      credentials: "omit",
      referrerPolicy: "no-referrer",
      signal: control.signal,
    });
  } catch {
    if (control.signal.aborted) {
      throw new Problem(0, "timeout", "Your server did not answer in time. Check that it is on, then try again.");
    }
    throw new Problem(0, "offline", "Your server did not answer. Check that it is on, then try again.");
  } finally {
    if (timer !== null) clearTimeout(timer);
  }
  let data = {};
  try {
    data = await response.json();
  } catch {
    // The abort may land while the answer is being read: that is the timeout, not an empty success.
    if (control.signal.aborted) {
      throw new Problem(0, "timeout", "Your server did not answer in time. Check that it is on, then try again.");
    }
    data = {};
  }
  if (!response.ok) {
    if (response.status === 401) sessionStorage.removeItem(KEY);
    const error = data && data.error ? data.error : {};
    const wait = typeof error.retryAfterMs === "number" ? error.retryAfterMs : null;
    throw new Problem(response.status, error.code || "error", error.message || "Something went wrong.", wait);
  }
  return data;
}

// A browser device: the server ends it after 12 hours unused or 7 days in all, whatever this tab says (docs/36 section 2).
export async function signIn(username, password) {
  const data = await api("POST", "/auth/login", { username, password, deviceName: "Browser (admin pages)", deviceKind: "web" });
  sessionStorage.setItem(KEY, data.deviceToken);
  return data;
}

export async function signOut() {
  try {
    await api("POST", "/auth/logout");
  } catch {
    // The device is gone on the server already, or the server is not there: either way this tab forgets it.
  }
  sessionStorage.removeItem(KEY);
}
