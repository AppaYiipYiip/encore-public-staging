// The Home page (W-02, docs/15 section 4): one sentence that says how things are, what needs the Host first, then one plain tile per part, and beside them what a new phone
// and new music need. Counts only, never titles. A part that Encore cannot know says so in words; nothing here is drawn as "all good" unless the server said it.
import { Problem, api } from "/encore/web/api.js";
import { el, fold, icon } from "/encore/web/dom.js";

const REFRESH_MS = 30000;
const PICTURES = { "music-server": "music", library: "music", youtube: "play", away: "globe", disk: "disk", backup: "backup", people: "people", today: "clock", "seen-address": "shield" };
// The order on the screen: the four that are settings, then the wide one for the disk, then the two counts.
const ORDER = ["library", "seen-address", "music-server", "youtube", "away", "backup", "disk", "people", "today"];
// Rows that are no tile of their own: the version goes at the foot, the helper has nothing to say unless it is broken (and then the notice at the top says it, with the way
// to put it right), and how visitors are seen only when somebody should do something about it.
const NO_TILE = new Set(["encore", "helper"]);
const ONLY_WHEN_WRONG = new Set(["seen-address"]);
// Where a tile leads, when there is a page about it.
const LEADS_TO = { disk: "storage", people: "people", away: "away", backup: "backups" };

function when(ms) {
  const d = new Date(ms);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function clock(ms) {
  const d = new Date(ms);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

// "Last checked" is measured on THIS browser's clock from the moment the answer arrived, never against the server's clock: a laptop whose clock is a few minutes out would
// otherwise say "47 minutes ago" on a fresh page (the same class of mistake as the picture tickets, B-115).
function checked(arrivedAt, now) {
  const s = Math.max(0, Math.round((now - arrivedAt) / 1000));
  if (s < 20) return "Last checked a moment ago.";
  const minutes = Math.max(1, Math.round(s / 60));
  return `Last checked ${minutes} minute${minutes === 1 ? "" : "s"} ago.`;
}

// What a tile says as words: the server's own words, with the two times a computer's clock is better placed to write (when YouTube is resting until, when the last backup was made).
function wordsOf(row) {
  if (row.id === "youtube" && row.restingUntil) return `Resting until ${clock(row.restingUntil)}`;
  if (row.id === "backup" && row.at) return when(row.at);
  return row.words;
}

function tile(row, go) {
  const page = LEADS_TO[row.id];
  let link = null;
  if (page) {
    link = el("button", { type: "button", class: "small link" }, row.id === "people" ? "Manage people" : "Open");
    link.addEventListener("click", () => go(page));
  }
  const used = row.total ? el("meter", { min: "0", max: String(row.total), value: String(row.used), high: String(row.total * 0.9), optimum: "0", "aria-hidden": "true" }) : null;
  return el(
    "div",
    { class: `hrow ${row.state}${row.id === "disk" ? " wide" : ""}`, "data-row": row.id },
    el("span", { class: "badge" }, icon(PICTURES[row.id] || "check")),
    el(
      "span",
      { class: "tx" },
      el("span", { class: "nm" }, row.title),
      el("span", { class: "stt " + row.state }, wordsOf(row)),
      used,
      row.detail ? el("span", { class: "sm" }, row.detail) : null,
      link,
    ),
  );
}

function needNode(need, go, label) {
  const open = need.page && go && label ? el("button", { type: "button", class: "small" }, "Open " + label) : null;
  if (open) open.addEventListener("click", () => go(need.page));
  const how = need.commands ? fold("What to type on that computer", ...need.commands.map((command) => el("p", { class: "keybox addr" }, command))) : null;
  return el("div", { class: "card need", role: "note" }, icon("alert"), el("div", { class: "tx" }, el("p", { class: "nm" }, need.words), el("p", { class: "muted" }, need.detail), how, open));
}

// The addresses a person types in the app: the server's own home and away addresses, else the one this page was opened by (the same list web/people.js uses for an invitation).
async function addresses() {
  try {
    const server = await api("GET", "/server");
    if (server.addresses && server.addresses.length) return server.addresses;
  } catch {
    // the address this page was opened by is still true
  }
  return [{ kind: "here", url: window.location.origin }];
}

function phoneCard(appUrl, places) {
  const nodes = [el("h2", {}, "Connect a phone"), el("p", { class: "muted" }, "In the Encore app, type this address:")];
  for (const place of places) {
    if (places.length > 1) nodes.push(el("p", { class: "faint" }, place.kind === "away" ? "Away from home" : "At home"));
    nodes.push(el("p", { class: "keybox addr" }, place.url));
    if (/^https?:\/\/(localhost|127\.|\[::1\])/i.test(place.url)) {
      nodes.push(el("p", { class: "faint" }, "This address only works on the computer that runs Encore. A phone needs that computer's address on your network."));
    }
  }
  // Only when there is somewhere to get it: a sentence saying there is no download helps nobody.
  if (appUrl && /^https?:\/\//i.test(appUrl)) nodes.push(el("p", {}, "No app yet? ", el("a", { href: appUrl }, "Get the Encore app")));
  else if (appUrl) nodes.push(el("p", {}, `The phone app: ${appUrl}`));
  return el("div", { class: "card", id: "connect" }, ...nodes);
}

function musicCard(music) {
  const songs = typeof music.songs === "number" ? music.songs : null;
  const nodes = [el("h2", {}, songs === 0 ? "Add your music" : "Your music")];
  if (songs) nodes.push(el("p", { class: "stt" }, `${songs.toLocaleString()} song${songs === 1 ? "" : "s"}`));
  else if (songs === 0) nodes.push(el("p", { class: "muted" }, "No songs yet."));
  const where = music.folder && !music.insideContainer ? `this folder on the computer that runs Encore: ${music.folder}` : "the music folder you chose when you installed Encore";
  nodes.push(el("p", { class: "muted" }, `Put your music files in ${where}. Encore finds them by itself.`));
  if (music.scanning) nodes.push(el("p", { class: "muted" }, "Encore is still looking through your music: the number can grow."));
  return el("div", { class: "card", id: "music" }, ...nodes);
}

export function renderHome(main, me, serverName, pages) {
  const summary = el("p", { class: "lead", id: "summary" }, "Asking your server...");
  const status = el("div", { class: "status" }, el("i", { class: "dot", "aria-hidden": "true" }), summary);
  const head = el("div", { class: "ahead" }, el("div", { class: "tx" }, el("h1", {}, "Home"), status));
  const body = el("div", { class: "home-main" });
  const side = el("div", { class: "home-side" });
  const version = el("p", { class: "foot" });
  const problem = el("p", { class: "error", role: "alert" });
  main.replaceChildren(head, problem, el("div", { class: "home" }, body, side), version);
  let answer = null;
  let arrivedAt = 0;
  let failed = false;
  let pending = 0;
  let latest = 0; // the newest load: an older one that answers late must change nothing

  Promise.all([api("GET", "/admin/start"), addresses()])
    .then(([facts, places]) => side.replaceChildren(phoneCard(facts.appUrl, places), musicCard(facts.music || {})))
    .catch(() => {});

  function paintSummary() {
    if (pending || failed || !answer) return;
    status.className = "status " + (answer.summary.state === "good" ? "good" : "needs");
    summary.textContent = `${answer.summary.words} ${checked(arrivedAt, Date.now())}`;
  }

  async function load() {
    const mine = ++latest;
    pending += 1;
    const slow = setTimeout(() => {
      if (mine === latest) summary.textContent = "Asking your server...";
    }, 2000);
    try {
      const fresh = await api("GET", "/admin/health");
      if (mine !== latest) return; // a newer load is the one that is shown
      answer = fresh;
      arrivedAt = Date.now();
      failed = false;
      problem.textContent = "";
      const go = (id) => pages && pages.go && pages.has(id) && pages.go(id);
      const known = (id) => !!(pages && pages.has && pages.has(id));
      const label = (id) => (known(id) && pages.label ? pages.label(id) : "");
      const shown = answer.rows
        .filter((r) => !NO_TILE.has(r.id) && !(ONLY_WHEN_WRONG.has(r.id) && r.state !== "warn" && r.state !== "down"))
        .sort((a, b) => ORDER.indexOf(a.id) - ORDER.indexOf(b.id));
      body.replaceChildren(
        ...answer.needsYou.map((n) => needNode(known(n.page) ? n : { ...n, page: null }, go, label(n.page))),
        el("div", { class: "hlist" }, ...shown.map((row) => tile(row, go))),
      );
      const own = answer.rows.find((r) => r.id === "encore");
      version.textContent = own ? own.words : "";
    } catch (error) {
      if (mine !== latest) return; // a newer load is the one that is shown
      failed = true;
      status.className = "status needs";
      problem.textContent = error instanceof Problem ? error.message : "The page did not load. Try again.";
      summary.textContent = arrivedAt
        ? `Your server did not answer. This is what it said at ${clock(arrivedAt)}.`
        : error instanceof Problem
          ? error.message
          : "Your server did not answer. Check that it is on, then try again.";
      for (const list of body.querySelectorAll(".hlist")) list.classList.add("stale");
    } finally {
      pending -= 1;
      clearTimeout(slow);
      paintSummary();
    }
  }

  load();
  const timer = setInterval(() => {
    if (!document.hidden) load();
  }, REFRESH_MS);
  const tick = setInterval(paintSummary, 10000);
  // a tab that was in the background comes back with a fresh answer, not a minutes-old one
  const visible = () => {
    if (!document.hidden) load();
  };
  document.addEventListener("visibilitychange", visible);
  return {
    stop: () => {
      clearInterval(timer);
      clearInterval(tick);
      document.removeEventListener("visibilitychange", visible);
    },
  };
}
