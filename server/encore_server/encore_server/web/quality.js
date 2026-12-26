// Higher-quality songs (docs/35): how much of the library is lossless, and lossless copies from Soulseek, through the program Encore runs itself or through the person's own
// slskd (address and key, folded away). Nothing is connected or switched on before the warning, with its two buttons. One song at a time: find it, ask for its lossless copy,
// watch how it goes. A key is typed here and never shown again; the Soulseek password of Encore's own account is shown only when asked for.
import { Problem, api } from "/encore/web/api.js";
import { el, fold, icon, sheet } from "/encore/web/dom.js";
import { askSharing, askSoulseek, warningLines } from "/encore/web/soulseek_ask.js";

const ACTIVE = new Set(["queued", "searching", "downloading", "checking", "adding"]);

function words(error, otherwise) {
  return error instanceof Problem ? error.message : otherwise;
}

function line(ok, title, text, ...more) {
  return el(
    "div",
    { class: "hrow " + (ok ? "ok" : "warn") },
    el("span", { class: "badge" }, icon(ok ? "check" : "alert")),
    el("span", { class: "tx" }, el("span", { class: "nm" }, title), el("span", { class: "sm" }, text), ...more),
  );
}

// The warning, then Cancel and the person's own yes (the words the server gives). Nothing is ticked beforehand.
function warn(status, run) {
  sheet("Before you turn this on", el("div", {}, ...warningLines(status)), [
    { label: "Cancel" },
    { label: status.acceptLabel, kind: "primary", run },
  ]);
}

const SHARED = {
  nothing: "You are sharing nothing.",
  downloads: "You share the songs Encore got from Soulseek.",
  library: "You share your whole music library.",
};

function figure(value, label) {
  return el("div", { class: "figure" }, el("span", { class: "stt" }, String(value)), el("span", { class: "sm" }, label));
}

function libraryCard(counts) {
  const figures = [figure(counts.lossless, "lossless"), figure(counts.other, "not lossless")];
  if (counts.unknown) figures.push(figure(counts.unknown, "cannot tell"));
  return el(
    "div",
    { class: "card", "data-card": "library" },
    el("h2", {}, "Your library"),
    el("div", { class: "figures" }, ...figures),
    el("meter", { min: "0", max: String(Math.max(1, counts.total)), value: String(counts.lossless), "aria-label": "Songs that are lossless" }),
    el(
      "p",
      { class: "muted" },
      counts.total
        ? `${counts.lossless} of ${counts.total} songs are lossless (FLAC or another format that keeps every sound of the original).`
        : "No songs have been listed in your library yet.",
    ),
  );
}

// What Soulseek has done for this server so far: what the pace of searching is judged by.
function activityCard(activity) {
  return el(
    "div",
    { class: "card", "data-card": "activity" },
    el("h2", {}, "Soulseek so far"),
    el(
      "div",
      { class: "figures" },
      figure(activity.searches, "searches"),
      figure(activity.found, "songs found"),
      figure(activity.refusals, "refusals"),
      figure(activity.waits, "waits"),
      figure(activity.bans, "ban messages"),
    ),
    el("p", { class: "muted" }, `After a few quick ones, Encore searches at most once every ${activity.searchEveryS} seconds.`),
  );
}

export function renderQuality(main) {
  const head = el(
    "div",
    { class: "ahead" },
    el(
      "div",
      { class: "tx" },
      el("h1", {}, "Higher-quality songs"),
      el("p", { class: "lead" }, "Get a lossless copy of a song you pick from Soulseek. Your files are never changed: the copy is added beside them."),
    ),
  );
  const problem = el("p", { class: "error", role: "alert" });
  const library = el("div", {});
  const seen = el("div", {});
  const connection = el("div", { class: "hlist one" });
  const switchCard = el("div", { class: "card", "data-card": "switch" });
  const getCard = el("div", { class: "card", "data-card": "get", hidden: true });
  const asked = el("div", { class: "card", "data-card": "asked", hidden: true });

  const address = el("input", { type: "text", id: "slskd-address", autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "http://192.168.1.10:5030" });
  const key = el("input", { type: "password", id: "slskd-key", autocomplete: "off", spellcheck: "false" });
  const save = el("button", { type: "submit", class: "primary" }, "Save and check");
  const form = el(
    "form",
    {},
    el("p", { class: "muted" }, "The program on your network that is on Soulseek. Encore only asks it for the songs you pick."),
    el("label", { for: "slskd-address" }, "Address"),
    address,
    el("label", { for: "slskd-key" }, "API key"),
    key,
    el("p", { class: "hint" }, "Set in slskd's own settings. It is not shown again after you save it."),
    el("div", { class: "row end" }, save),
  );
  const own = el("details", { class: "card fold", "data-card": "slskd" }, el("summary", {}, "I already run slskd"), form);

  const search = el("input", { type: "text", id: "song-search", autocomplete: "off", placeholder: "Artist or title" });
  const find = el("button", { type: "submit" }, "Find");
  const results = el("div", { class: "picks" });
  const searchForm = el("form", { class: "row" }, el("div", { class: "grow" }, search), find);
  getCard.append(el("h2", {}, "Get one song"), el("label", { for: "song-search" }, "Find a song in your library"), searchForm, results);

  main.replaceChildren(
    head,
    problem,
    el("div", { class: "cols" }, el("div", {}, switchCard, getCard, asked, own), el("div", {}, library, connection, seen)),
  );

  let timer = null;
  let stopped = false;
  let latest = null;
  let opened = false;

  // what to type only helps the person who runs their own slskd: Encore's own shares its folder by itself
  const toType = (status) =>
    status.downloads.ok || status.mode === "runs"
      ? null
      : fold("What to type on the computer that runs Encore", el("p", { class: "keybox addr" }, status.downloadsCommand));

  function show(status) {
    latest = status;
    library.replaceChildren(libraryCard(status.counts));
    seen.replaceChildren(...(status.mode === "off" && !status.activity.searches ? [] : [activityCard(status.activity)]));
    if (document.activeElement !== address) address.value = status.address;
    key.placeholder = status.keySet ? "Saved. Leave empty to keep it" : "";
    // opened by itself once, for a person who uses their own; after that it stays as they left it
    if (!opened) own.open = status.mode === "yours" || (status.keySet && status.mode === "off");
    opened = true;
    const rows = [];
    if (status.mode !== "off" || status.keySet) {
      rows.push(line(status.connection.ok, "Soulseek", status.connection.words));
      rows.push(line(status.downloads.ok, "Downloads", status.downloads.words, toType(status)));
    }
    if (!status.library.ok) rows.push(line(false, "Your music folder", status.library.words));
    connection.replaceChildren(...rows);
    showSwitch(status);
    const ready = status.on && status.connection.ok && status.downloads.ok && status.library.ok;
    getCard.hidden = !ready;
    showAsked(status.requests);
    if (timer !== null) clearTimeout(timer);
    timer = null;
    const waiting = status.mode === "runs" && ["starting", "paused", "nodns"].includes(status.connection.state);
    if (!stopped && (waiting || status.requests.some((r) => ACTIVE.has(r.state)))) timer = setTimeout(load, 3000);
  }

  function accountLine(status) {
    const see = el("button", { type: "button", class: "small" }, "Show the password");
    const shown = el("p", { class: "keybox addr", hidden: true });
    see.addEventListener("click", async () => {
      try {
        const found = await api("GET", "/admin/soulseek/account");
        shown.textContent = found.password;
        shown.hidden = false;
        see.hidden = true;
      } catch (error) {
        problem.textContent = words(error, "That did not work. Try again.");
      }
    });
    const again = el("button", { type: "button", class: "small", id: "change-share" }, "Change");
    again.addEventListener("click", () => askSharing({ onDone: show }));
    const share = status.run.share === "folder" ? `You share the folder ${status.run.folder}.` : SHARED[status.run.share] || SHARED.nothing;
    return el(
      "div",
      {},
      el("p", {}, `Soulseek name: ${status.run.name}`),
      el("p", { class: "muted" }, "Do not sign in with this name in another program."),
      see,
      shown,
      el("p", {}, share + " ", again),
    );
  }

  function getButton(label, id, kind) {
    const button = el("button", { type: "button", class: kind, id }, label);
    button.addEventListener("click", () => askSoulseek({ onDone: show }));
    return button;
  }

  function reconnectButton() {
    const button = el("button", { type: "button", id: "reconnect" }, "Reconnect");
    button.addEventListener("click", async () => {
      button.disabled = true;
      problem.textContent = "";
      try {
        show(await api("POST", "/admin/soulseek/reconnect"));
      } catch (error) {
        problem.textContent = words(error, "That did not work. Try again.");
        button.disabled = false;
      }
    });
    return button;
  }

  let drawn = "";

  function showSwitch(status) {
    // the card is drawn again only when what it says changed
    const says = JSON.stringify([status.mode, status.accepted, status.on, status.address, status.keySet, status.run, status.connection, status.downloads, status.library]);
    if (says === drawn) return;
    drawn = says;
    const title = el("h2", {}, status.mode === "off" ? "Off" : status.accepted ? "On" : "Waiting for you");
    const off = el("button", { type: "button", id: "turn-off" }, "Turn off");
    off.addEventListener("click", () => change({ state: "off" }, off));
    // why no song can be asked for right now, said here where the person is looking and not only in the side column
    const stopping = [status.connection, status.downloads, status.library].filter((check) => !check.ok).map((check) => el("p", { class: "warnwords" }, check.words));
    let body;
    if (status.mode !== "off" && !status.accepted) {
      const read = el("button", { type: "button", class: "primary", id: "turn-on" }, "Read the warning…");
      read.addEventListener("click", () => warn(status, () => change({ state: status.mode, riskTextVersion: status.riskTextVersion }, read)));
      body = [el("p", { class: "warnwords" }, status.connection.words), el("div", { class: "row end" }, off, read)];
    } else if (status.mode === "runs") {
      const buttons = [off];
      if (["elsewhere", "refused"].includes(status.connection.state)) buttons.push(reconnectButton());
      if (status.connection.state === "refused") buttons.push(getButton("Use another account…", "another-account", ""));
      body = [accountLine(status), ...stopping, el("div", { class: "row end" }, ...buttons)];
    } else if (status.mode === "yours") {
      body = [el("p", { class: "muted" }, "Encore asks your slskd only for the songs you pick on this page."), ...stopping, toType(status), el("div", { class: "row end" }, off)];
    } else {
      body = [el("p", { class: "muted" }, "Nothing is asked of Soulseek while this is off.")];
      if (status.keySet) {
        const on = el("button", { type: "button", id: "turn-on" }, "Turn on with my slskd…");
        on.addEventListener("click", () => warn(status, () => change({ state: "yours", riskTextVersion: status.riskTextVersion }, on)));
        body.push(el("div", { class: "row end" }, on));
      }
      if (status.run.available) body.push(el("div", { class: "row end" }, getButton("Get lossless songs…", "turn-on-runs", "primary")));
      else body.push(el("p", { class: "muted", "data-unavailable": true }, status.run.unavailable));
    }
    switchCard.replaceChildren(title, ...body.filter(Boolean));
  }

  async function change(body, button) {
    button.disabled = true;
    problem.textContent = "";
    try {
      await api("PUT", "/admin/addons/lossless", body);
    } catch (error) {
      problem.textContent = words(error, "That did not work. Try again.");
    }
    await load();
  }

  function changeShare(request) {
    if (!request.changeShare) return null;
    const button = el("button", { type: "button", class: "small" }, "Change what I share");
    button.addEventListener("click", () => askSharing({ onDone: show }));
    return button;
  }

  function showAsked(requests) {
    asked.hidden = !requests.length;
    asked.replaceChildren(
      el("h2", {}, "Asked for"),
      el(
        "div",
        { class: "picks" },
        ...requests.map((r) =>
          el(
            "div",
            { class: "pick", "data-state": r.state },
            el("span", { class: "tx" }, el("span", { class: "nm" }, r.title), el("span", { class: "sm" }, r.artist), el("span", { class: "sm " + (r.state === "failed" ? "warnwords" : "") }, r.words)),
            changeShare(r),
            el("span", { class: "pill-tag " + (r.state === "done" ? "acc" : r.state === "failed" ? "warn" : "") }, r.state === "done" ? "Added" : r.state === "failed" ? "Not added" : "Working"),
          ),
        ),
      ),
    );
  }

  function showResults(items) {
    results.replaceChildren(
      ...(items.length
        ? items.map((song) => {
            const get = el("button", { type: "button", class: "small" }, "Get lossless copy");
            get.addEventListener("click", async () => {
              get.disabled = true;
              problem.textContent = "";
              try {
                await api("POST", "/admin/soulseek/get", { ref: song.ref });
                results.replaceChildren();
                search.value = "";
              } catch (error) {
                problem.textContent = words(error, "That did not work. Try again.");
                get.disabled = false;
              }
              await load();
            });
            return el("div", { class: "pick" }, el("span", { class: "tx" }, el("span", { class: "nm" }, song.title), el("span", { class: "sm" }, song.artist)), get);
          })
        : [el("p", { class: "muted" }, "No song without a lossless copy matches that.")]),
    );
  }

  searchForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    problem.textContent = "";
    find.disabled = true;
    try {
      const answer = await api("GET", "/admin/soulseek/songs?q=" + encodeURIComponent(search.value));
      showResults(answer.items);
    } catch (error) {
      problem.textContent = words(error, "The search did not work. Try again.");
    }
    find.disabled = false;
  });

  async function connect(accepting) {
    save.disabled = true;
    try {
      const body = { address: address.value, key: key.value };
      if (accepting) body.riskTextVersion = latest.riskTextVersion;
      const status = await api("POST", "/admin/soulseek/connect", body);
      key.value = "";
      show(status);
    } catch (error) {
      problem.textContent = words(error, "That was not saved. Try again.");
    }
    save.disabled = false;
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    problem.textContent = "";
    if (latest === null) return;
    // connecting is turning Soulseek on as far as the warning goes: it comes first
    if (latest.accepted) connect(false);
    else warn(latest, () => connect(true));
  });

  async function load() {
    try {
      const status = await api("GET", "/admin/soulseek");
      if (!stopped) show(status);
    } catch (error) {
      if (!stopped) problem.textContent = words(error, "This page did not load. Try again.");
    }
  }

  load();

  return {
    stop() {
      stopped = true;
      if (timer !== null) clearTimeout(timer);
    },
  };
}
