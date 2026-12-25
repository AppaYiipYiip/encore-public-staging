// Higher-quality songs (docs/35, the "Yours" state): how much of the library is lossless, the person's own slskd (address and key), the warning before it can be switched
// on, and one song at a time: find it, ask for its lossless copy, watch how it goes. The key is typed here and never shown again.
import { Problem, api } from "/encore/web/api.js";
import { el, fold, icon, sheet } from "/encore/web/dom.js";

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

export function renderQuality(main) {
  const head = el(
    "div",
    { class: "ahead" },
    el(
      "div",
      { class: "tx" },
      el("h1", {}, "Higher-quality songs"),
      el("p", { class: "lead" }, "Get a lossless copy of a song you pick, through your own slskd. Your files are never changed: the copy is added beside them."),
    ),
  );
  const problem = el("p", { class: "error", role: "alert" });
  const library = el("div", {});
  const connection = el("div", { class: "hlist one" });
  const switchCard = el("div", { class: "card", "data-card": "switch" });
  const getCard = el("div", { class: "card", "data-card": "get", hidden: true });
  const asked = el("div", { class: "card", "data-card": "asked", hidden: true });

  const address = el("input", { type: "text", id: "slskd-address", autocomplete: "off", autocapitalize: "none", spellcheck: "false", placeholder: "http://192.168.1.10:5030" });
  const key = el("input", { type: "password", id: "slskd-key", autocomplete: "off", spellcheck: "false" });
  const save = el("button", { type: "submit", class: "primary" }, "Save and check");
  const form = el(
    "form",
    { class: "card", "data-card": "slskd" },
    el("h2", {}, "Your slskd"),
    el("p", { class: "muted" }, "The program on your network that is on Soulseek. Encore only asks it for the songs you pick."),
    el("label", { for: "slskd-address" }, "Address"),
    address,
    el("label", { for: "slskd-key" }, "API key"),
    key,
    el("p", { class: "hint" }, "Set in slskd's own settings. It is not shown again after you save it."),
    el("div", { class: "row end" }, save),
  );

  const search = el("input", { type: "text", id: "song-search", autocomplete: "off", placeholder: "Artist or title" });
  const find = el("button", { type: "submit" }, "Find");
  const results = el("div", { class: "picks" });
  const searchForm = el("form", { class: "row" }, el("div", { class: "grow" }, search), find);
  getCard.append(el("h2", {}, "Get one song"), el("label", { for: "song-search" }, "Find a song in your library"), searchForm, results);

  main.replaceChildren(
    head,
    problem,
    el("div", { class: "cols" }, el("div", {}, switchCard, getCard, asked, form), el("div", {}, library, connection)),
  );

  let timer = null;
  let stopped = false;

  function show(status) {
    library.replaceChildren(libraryCard(status.counts));
    if (document.activeElement !== address) address.value = status.address;
    key.placeholder = status.keySet ? "Saved. Leave empty to keep it" : "";
    const rows = [line(status.connection.ok, "slskd", status.connection.words)];
    rows.push(
      line(
        status.downloads.ok,
        "Its download folder",
        status.downloads.words,
        status.downloads.ok
          ? null
          : fold("What to type on the computer that runs Encore", el("p", { class: "keybox addr" }, status.downloadsCommand)),
      ),
    );
    if (!status.library.ok) rows.push(line(false, "Your music folder", status.library.words));
    connection.replaceChildren(...rows);
    showSwitch(status);
    const ready = status.on && status.connection.ok && status.downloads.ok && status.library.ok;
    getCard.hidden = !ready;
    showAsked(status.requests);
    if (timer !== null) clearTimeout(timer);
    timer = null;
    if (!stopped && status.requests.some((r) => ACTIVE.has(r.state))) timer = setTimeout(load, 3000);
  }

  function showSwitch(status) {
    const title = el("h2", {}, status.on ? "On" : "Off");
    let body;
    if (status.on) {
      const off = el("button", { type: "button", id: "turn-off" }, "Turn off");
      off.addEventListener("click", () => change({ state: "off" }, off));
      // why no song can be asked for right now, said here where the person is looking and not only in the side column
      const stopping = [status.connection, status.downloads, status.library].filter((check) => !check.ok).map((check) => el("p", { class: "warnwords" }, check.words));
      if (!status.downloads.ok) stopping.push(fold("What to type on the computer that runs Encore", el("p", { class: "keybox addr" }, status.downloadsCommand)));
      body = [el("p", { class: "muted" }, "Encore asks your slskd only for the songs you pick on this page."), ...stopping, el("div", { class: "row end" }, off)];
    } else if (!status.address || !status.keySet) {
      body = [el("p", { class: "muted" }, "Enter your slskd's address and key below. Then you can turn this on.")];
    } else {
      const on = el("button", { type: "button", class: "primary", id: "turn-on" }, "Turn on…");
      on.addEventListener("click", () => {
        sheet("Before you turn this on", el("p", {}, status.riskText), [
          { label: "Cancel" },
          { label: "I accept, turn it on", kind: "primary", run: () => change({ state: "yours", riskTextVersion: status.riskTextVersion }, on) },
        ]);
      });
      body = [el("p", { class: "muted" }, "Nothing is asked of Soulseek while this is off."), el("div", { class: "row end" }, on)];
    }
    switchCard.replaceChildren(title, ...body);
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

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    problem.textContent = "";
    save.disabled = true;
    try {
      const status = await api("POST", "/admin/soulseek/connect", { address: address.value, key: key.value });
      key.value = "";
      show(status);
    } catch (error) {
      problem.textContent = words(error, "That was not saved. Try again.");
    }
    save.disabled = false;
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
