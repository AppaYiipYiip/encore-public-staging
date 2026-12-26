// "What do you want Encore to do?": the add-ons as cards someone switches on or off, on two pages, then a page to check, then one apply (REQ-INS-15 and 16,
// docs/35). The same pages are shown after the first account is made and as an admin page. What the cards are, their words, their order and which one needs which
// all come from the server (`GET /admin/addons`); nothing here keeps a list of its own.
import { Problem, api } from "/encore/web/api.js";
import { el, fold, icon, sheet } from "/encore/web/dom.js";

const TITLES = ["Where your songs come from", "How you and your people use it"];
const RESTART_WAIT_MS = 120000;
export const SOULSEEK = "lossless";

// The card is offered when the server offers it, and Soulseek only where Encore can run it itself.
const offered = (item) => item.card !== null && (item.id !== SOULSEEK || item.states.includes("runs"));
// Switched on the computer, not from a page: the card says how things stand and what to type.
const elsewhere = (item) => Boolean(item.hostManaged);

/** Draws the pages in [root]. [onDone] is called when the choices are saved and the server answers again; [openPage] (the admin pages) opens another admin page. */
export async function renderCards(root, { onDone, openPage = null, doneLabel = "Continue" }) {
  let listing;
  const draft = new Map(); // id -> wants it on
  const accepted = new Map(); // id -> version of the risk text that was accepted
  let step = 0; // 0, 1: the two pages; 2: check; 3: applying
  let stopped = false;

  const items = () => listing.items;
  const byId = (id) => items().find((i) => i.id === id);
  const stored = (item) => item.state !== null && item.state !== "off";
  // one with a warning nobody accepted, whose need is off, does nothing: it shows as off, so that switching the need on never looks like a yes to it. Accepted,
  // it shows as it is stored: switching the need on brings it back
  const isOn = (item) => stored(item) && (!item.riskText || item.riskAccepted || item.needs.every((id) => byId(id) && stored(byId(id))));
  const wants = (item) => (draft.has(item.id) ? draft.get(item.id) : isOn(item));
  const parentsOn = (item) => item.needs.every((id) => byId(id) && wants(byId(id)));
  // A card that needs another is shown only while that one is on.
  const visible = (item) => offered(item) && parentsOn(item);
  const cardsOn = (page) => items().filter((i) => offered(i) && i.card.page === page).sort((a, b) => a.card.order - b.card.order);

  // Only what the person touched is kept. What needs a card that is off is hidden and not sent, so it comes back by itself when the answer is taken back (Skip, or
  // switching it on again); the server switches it off with its need when that is really saved.
  function set(item, on) {
    draft.set(item.id, on);
    if (!on) accepted.delete(item.id);
  }

  function toggle(item) {
    if (wants(item)) {
      set(item, false);
      draw();
    } else if (item.id === SOULSEEK) {
      askSoulseek();
    } else if (item.riskText) {
      askRisk(item);
    } else {
      set(item, true);
      draw();
    }
  }

  // A tap alone never turns a risk on: the server's own words, then an explicit yes.
  function askRisk(item) {
    sheet(item.card.name, el("p", { class: "risktext" }, item.riskText), [
      { label: "Cancel" },
      {
        label: "Yes, turn it on",
        kind: "primary",
        run: () => {
          accepted.set(item.id, item.riskTextVersion);
          set(item, true);
          draw();
        },
      },
    ]);
  }

  // Soulseek's warning and questions are built once, in soulseek_ask.js (it shows the server's own words and turns it on itself). It comes with the add-on's "runs"
  // state, so it is only asked for where that card is shown.
  async function askSoulseek() {
    try {
      const sheets = await import("/encore/web/soulseek_ask.js");
      sheets.askSoulseek({
        onDone: async () => {
          listing = await api("GET", "/admin/addons");
          draft.delete(SOULSEEK);
          draw();
        },
        onCancel: draw,
      });
    } catch {
      root.append(el("p", { class: "error", role: "alert" }, "That did not open. Reload the page and try again."));
    }
  }

  // What a card that is switched on the computer says: how it stands, and the one thing to do.
  function standing(item) {
    if (item.state === "yours") {
      return item.id === "away"
        ? { words: "Using your own address", help: "Phones learn the address by themselves. To change it, use your own again.", command: "" }
        : { words: "Using your own folder", help: "Nightly copies go to the folder you chose.", command: "" };
    }
    if (item.id === "away") {
      return isOn(item)
        ? { words: "On", help: "Phones learn the address by themselves. To switch it off, on the computer that runs Encore:", command: "sudo encore funnel off" }
        : { words: "Not set up", help: "Listening at home works. To set it up, on the computer that runs Encore:", command: "sudo encore funnel on" };
    }
    if (item.state === null) {
      return { words: "Not known yet", help: "The computer has not said whether it makes one. To look, on that computer:", command: "sudo encore autobackup status" };
    }
    return isOn(item)
      ? { words: "On, every night", help: "To switch it off, on the computer that runs Encore:", command: "sudo encore autobackup off" }
      : { words: "Off", help: "To switch it on, on the computer that runs Encore:", command: "sudo encore autobackup on" };
  }

  function askYours(item) {
    const away = item.id === "away";
    const input = el("input", {
      type: "text",
      id: away ? "away-own-address" : "backup-own-place",
      autocomplete: "off",
      autocapitalize: "none",
      spellcheck: "false",
      placeholder: away ? "https://music.example" : "/mnt/backups",
    });
    const problem = el("p", { class: "error", role: "alert" });
    sheet(away ? "Use your own address" : "Use your own folder", el("div", {}, el("p", {}, away ? "The address phones already use to reach this server from outside your house." : "A folder on this computer, or one mounted on it."), input, problem), [
      { label: "Cancel" },
      {
        label: "Use this",
        kind: "primary",
        run: async () => {
          problem.textContent = "";
          try {
            const body = away ? { state: "yours", address: input.value } : { state: "yours", path: input.value };
            await api("PUT", "/admin/addons/" + item.id, body);
            listing = await api("GET", "/admin/addons");
            draw();
          } catch (error) {
            problem.textContent = error instanceof Problem ? error.message : "That was not saved. Try again.";
            return false;
          }
          return true;
        },
      },
    ]);
  }

  function card(item, child) {
    const head = [el("span", { class: "pic" }, icon(item.card.icon)), el("span", { class: "pc-name" }, item.card.name), el("span", { class: "pc-line" }, item.card.line)];
    if (item.cannot) {
      const why = el("span", { class: "pc-line" }, item.cannot);
      return el("div", { class: "pcard set-there", "data-addon": item.id }, ...head, el("span", { class: "pc-state" }, "Not possible here"), why);
    }
    if (elsewhere(item)) {
      const now = standing(item);
      const open = openPage
        ? el("button", { type: "button", class: "small" }, "Open " + (item.id === "away" ? "Away from home" : "Backups"))
        : null;
      if (open) open.addEventListener("click", () => openPage(item.id));
      const own = item.states.includes("yours")
        ? el("button", { type: "button", class: "small", "data-yours": item.id }, "Use your own")
        : null;
      if (own) own.addEventListener("click", () => askYours(item));
      return el(
        "div",
        { class: "pcard set-there" + (isOn(item) ? " on" : ""), "data-addon": item.id },
        ...head,
        el("span", { class: "pc-state" }, now.words),
        fold("How to change it", el("p", {}, now.help), now.command ? el("p", { class: "keybox addr" }, now.command) : null),
        own,
        open,
      );
    }
    const on = wants(item);
    const button = el(
      "button",
      { type: "button", class: "pcard" + (on ? " on" : "") + (child ? " child" : ""), role: "switch", "aria-checked": String(on), "data-addon": item.id },
      ...head,
      !on && item.riskText ? el("span", { class: "pc-read" }, "Read first") : null,
      el("span", { class: "pc-foot" }, el("span", { class: "knob", "aria-hidden": "true" }), el("span", {}, on ? "On" : "Off")),
    );
    button.addEventListener("click", () => toggle(item));
    // on without anybody's yes (from before it was asked for): its warning stands under it, with the yes and the way to switch it off
    if (!on || !item.riskText || item.riskAccepted || accepted.has(item.id) || item.id === SOULSEEK) return button;
    const answer = (label, kind, run) => {
      const b = el("button", { type: "button", class: kind }, label);
      b.addEventListener("click", run);
      return b;
    };
    return el(
      "div",
      { class: "pc-unread-wrap" },
      button,
      el(
        "div",
        { class: "pc-unread", "data-unread": item.id },
        el("p", { class: "risktext" }, item.riskText),
        el(
          "div",
          { class: "row end" },
          answer("Turn it off", "small", () => {
            set(item, false);
            draw();
          }),
          answer("Keep it on", "small primary", () => {
            accepted.set(item.id, item.riskTextVersion);
            draw();
          }),
        ),
      ),
    );
  }

  // "Connect what you already run": the card switches on Encore's own Soulseek program; a person's own is connected on the Higher quality page.
  function yours(item) {
    if (item.id !== SOULSEEK || !item.states.includes("yours")) return null;
    return el(
      "p",
      { class: "muted", "data-yours": item.id },
      "Already run your own slskd? Connect it on the Higher quality page. ",
      openPage ? button("Open Higher quality", "small", () => openPage("quality")) : null,
    );
  }

  // One cell per card that stands alone, with what needs it under it.
  function grid(list) {
    const mine = new Set(list.map((i) => i.id));
    const cells = list
      .filter((i) => !i.needs.some((n) => mine.has(n)) && visible(i))
      .map((item) => {
        const children = list.filter((c) => c.needs.includes(item.id) && visible(c));
        return el(
          "div",
          { class: "cell" },
          card(item),
          yours(item),
          ...children.map((c) => el("div", { class: "under" }, card(c, true))),
        );
      });
    return el("div", { class: "cards" }, ...cells);
  }

  function foot(...buttons) {
    return el("div", { class: "wfoot" }, ...buttons);
  }

  function button(label, kind, run) {
    const b = el("button", { type: "button", class: kind }, label);
    b.addEventListener("click", run);
    return b;
  }

  function go(next) {
    step = next;
    draw();
    window.scrollTo(0, 0);
  }

  function skip() {
    // leaves this page's answers as the server has them: it is not a "no"
    for (const item of cardsOn(step + 1)) {
      draft.delete(item.id);
      accepted.delete(item.id);
    }
    go(step + 1);
  }

  function steps() {
    const names = ["Songs", "Using it", "Check"];
    return el(
      "ol",
      { class: "steps", "aria-label": "Steps" },
      ...names.map((n, i) => el("li", { class: i === step ? "now" : i < step ? "done" : "" }, n)),
    );
  }

  function page(number) {
    const list = cardsOn(number);
    const plain = list.filter((i) => !i.card.folded);
    const folded = list.filter((i) => i.card.folded && visible(i));
    return [
      steps(),
      el("h1", {}, TITLES[number - 1]),
      el("p", { class: "lead" }, number === 1 ? "Switch on what you want. You can change any of it later." : "The same here. Nothing is final."),
      grid(plain),
      folded.length ? fold("For people who run servers", grid(folded)) : null,
      foot(
        number === 1 ? null : button("Back", "", () => go(step - 1)),
        button("Skip", "quiet", skip),
        el("span", { class: "sp" }),
        button("Continue", "primary", () => go(step + 1)),
      ),
    ];
  }

  function changes() {
    const states = {};
    const versions = {};
    for (const item of items()) {
      if (elsewhere(item) || item.id === SOULSEEK || !parentsOn(item)) continue;
      // the yes goes with it, also for one that was on already
      if (accepted.has(item.id) && wants(item)) versions[item.id] = accepted.get(item.id);
      if (draft.has(item.id) && wants(item) !== isOn(item)) states[item.id] = wants(item) ? "runs" : "off";
    }
    return { states, versions };
  }

  function check() {
    const rows = [1, 2].flatMap((number) =>
      cardsOn(number)
        .filter(visible)
        .map((item) => {
          const words = item.cannot ? "Not possible here" : elsewhere(item) ? standing(item).words : wants(item) ? "On" : "Off";
          return el(
            "div",
            { class: "sum-row", "data-sum": item.id },
            el("div", { class: "tx" }, el("span", { class: "nm" }, item.card.name), el("span", { class: "sm" }, words)),
            button("Change", "small", () => go(number - 1)),
          );
        }),
    );
    const waits = Object.keys(changes().states).length > 0 || items().some((i) => i.restartNeeded);
    return [
      steps(),
      el("h1", {}, "Check what you chose"),
      el("p", { class: "lead" }, "Change any of them without losing the others."),
      el("div", { class: "card sum" }, ...rows),
      waits
        ? el(
            "p",
            { class: "muted", id: "restart-note" },
            listing.selfRestart
              ? "The server restarts to take this up. Music playing from it pauses for a moment."
              : `These start to work when the server restarts: ${listing.restartHow}`,
          )
        : null,
      el("p", { class: "error", role: "alert", id: "apply-problem" }),
      foot(button("Back", "", () => go(1)), el("span", { class: "sp" }), button(doneLabel, "primary", apply)),
    ];
  }

  async function waitForRestart(status) {
    const until = Date.now() + RESTART_WAIT_MS;
    while (Date.now() < until && !stopped) {
      await new Promise((resolve) => setTimeout(resolve, 1500));
      try {
        const now = await api("GET", "/admin/addons");
        // the old process can still answer for a moment: it is done when nothing waits any more
        if (!now.items.some((i) => i.restartNeeded)) return true;
      } catch {
        // not back yet
      }
    }
    status.textContent = "";
    return false;
  }

  async function apply() {
    const problem = root.querySelector("#apply-problem");
    const buttons = root.querySelectorAll("button");
    buttons.forEach((b) => (b.disabled = true));
    problem.textContent = "";
    try {
      const soulseekItem = byId(SOULSEEK);
      if (soulseekItem && draft.get(SOULSEEK) === false && isOn(soulseekItem)) await api("PUT", "/admin/addons/" + SOULSEEK, { state: "off" });
      const { states, versions } = changes();
      const answer = await api("POST", "/admin/addons/choose", { states, riskTextVersions: versions });
      if (answer.restarting) {
        step = 3;
        const status = el("p", { class: "lead", role: "status" }, "Restarting the server so that it does what you chose…");
        root.replaceChildren(el("h1", {}, "One moment"), status);
        if (await waitForRestart(status)) return onDone();
        root.replaceChildren(
          el("h1", {}, "The server has not come back yet"),
          el("p", { class: "lead" }, "What you chose is saved. Give it a minute, then reload this page."),
          foot(button("Reload", "primary", () => window.location.reload())),
        );
        return undefined;
      }
      if (answer.items.some((i) => i.restartNeeded)) {
        step = 3;
        root.replaceChildren(
          el("h1", {}, "Saved"),
          el("p", { class: "lead" }, "These start to work when the server restarts. On the computer that runs it, type:"),
          el("p", { class: "keybox addr" }, answer.restartHow),
          foot(el("span", { class: "sp" }), button("Continue", "primary", onDone)),
        );
        return undefined;
      }
      return onDone();
    } catch (error) {
      buttons.forEach((b) => (b.disabled = false));
      problem.textContent = error instanceof Problem ? error.message : "That did not work. Try again.";
      return undefined;
    }
  }

  function draw() {
    if (step === 3) return;
    root.replaceChildren(...(step < 2 ? page(step + 1) : check()).filter(Boolean));
  }

  root.classList.add("cardflow");
  try {
    listing = await api("GET", "/admin/addons");
  } catch (error) {
    root.replaceChildren(
      el("p", { class: "error", role: "alert" }, error instanceof Problem ? error.message : "The page did not load. Reload it to try again."),
      foot(el("span", { class: "sp" }), button("Continue", "primary", onDone)),
    );
    return { stop: () => undefined };
  }
  draw();
  return { stop: () => (stopped = true) };
}
