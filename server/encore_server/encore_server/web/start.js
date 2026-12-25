// The "What now" page: what the owner does right after the account is made, reachable from Home.
// Every fact is the server's own (the app address it was given, the addresses it tells its phones about,
// the music folder it reads and the music server's scan count): nothing here is invented.
import { Problem, api } from "/encore/web/api.js";
import { el, icon } from "/encore/web/dom.js";

// The addresses a person types in the app: the server's own home and away addresses, else the one this page was opened by
// (the same list web/people.js uses for an invitation).
async function addresses() {
  try {
    const server = await api("GET", "/server");
    if (server.addresses && server.addresses.length) return server.addresses;
  } catch {
    // the address this page was opened by is still true
  }
  return [{ kind: "here", url: window.location.origin }];
}

function kindWords(kind) {
  if (kind === "away") return "Away from home";
  if (kind === "home") return "At home";
  return "This page";
}

function appSection(appUrl) {
  const rows = [];
  if (!appUrl) rows.push(el("p", { class: "muted" }, "The phone app has no public download yet."));
  else if (/^https?:\/\//i.test(appUrl)) rows.push(el("p", {}, "Get the phone app here: ", el("a", { href: appUrl }, appUrl)));
  else rows.push(el("p", { class: "muted" }, `The phone app: ${appUrl}`));
  return rows;
}

function musicSection(music) {
  const rows = [];
  if (music.folder && music.insideContainer) {
    rows.push(
      el(
        "p",
        { class: "muted" },
        `The music folder: ${music.folder}, inside Encore's container. On the computer it is the folder you chose when you installed Encore.`,
      ),
    );
  } else if (music.folder) {
    rows.push(el("p", { class: "muted" }, `The music folder: ${music.folder}.`));
  } else {
    rows.push(el("p", { class: "muted" }, "The music folder is not known."));
  }
  if (music.folder) rows.push(el("p", {}, "Put your music files in that folder: Encore finds them by itself."));
  if (music.songs === null || music.songs === undefined) rows.push(el("p", { class: "muted" }, "The music server could not say how many songs it found."));
  else if (music.songs === 0) rows.push(el("p", { class: "muted" }, "No songs were found yet."));
  else rows.push(el("p", { class: "muted" }, `${music.songs} song${music.songs === 1 ? "" : "s"} found.`));
  if (music.scanning) rows.push(el("p", { class: "muted" }, "A scan is running now: the count can still grow."));
  return rows;
}

export async function renderStart(main, me, serverName, pages) {
  const head = el(
    "div",
    { class: "ahead" },
    el(
      "div",
      { class: "tx" },
      el("h1", {}, "What now"),
      el("p", { class: "lead" }, `Your server, ${serverName}, is ready. Here is what to do next.`),
    ),
  );
  const problem = el("p", { class: "error", role: "alert" });
  const body = el("div", {});
  main.replaceChildren(head, problem, body);

  let facts;
  let places;
  try {
    [facts, places] = await Promise.all([api("GET", "/admin/start"), addresses()]);
  } catch (error) {
    problem.textContent = error instanceof Problem ? error.message : "This page did not load. Try again.";
    return;
  }

  const invite = el("button", { type: "button", class: "primary" }, icon("user-plus"), el("span", {}, "Invite someone"));
  invite.addEventListener("click", () => pages.go("people"));

  body.replaceChildren(
    el(
      "div",
      { class: "card" },
      el("h2", {}, "The phone app"),
      ...appSection(facts.appUrl),
      el("p", { class: "nm" }, "Address to type in the app:"),
      ...places.flatMap((place) => [el("p", { class: "faint" }, kindWords(place.kind)), el("p", { class: "keybox addr" }, place.url)]),
    ),
    el("div", { class: "card" }, el("h2", {}, "Your music"), ...musicSection(facts.music || {})),
    el(
      "div",
      { class: "card" },
      el("h2", {}, "Your people"),
      el("p", { class: "muted" }, "Each person you invite listens with their own account, library and playlists."),
      invite,
    ),
  );
}
