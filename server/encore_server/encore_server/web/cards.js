// "What do you want Encore to do?": the add-ons as cards someone switches on or off, on two pages, then a page to check, then one apply (REQ-INS-15 and 16,
// docs/35). The same pages are shown after the first account is made and as an admin page. What the cards are, their words, their order and which one needs which
// all come from the server (`GET /admin/addons`); nothing here keeps a list of its own.
import { Problem, api } from "/encore/web/api.js";
import { el, fold, icon, sheet } from "/encore/web/dom.js";

const TITLES = ["Where your songs come from", "How you and your people use it"];
const RESTART_WAIT_MS = 120000;
export const SOULSEEK = "lossless";
export const ACCEPT_WORDS = "I have read this and I take responsibility";

// The card is offered when the server offers it, and Soulseek only where Encore can run it itself.
const offered = (item) => item.card !== null && (item.id !== SOULSEEK || item.states.includes("runs"));
// Switched on the computer, not from a page: the card says how things stand and what to type.
const elsewhere = (item) => Boolean(item.hostManaged);

/** Draws the pages in [root]. [onDone] is called when the choices are saved and the server answers again; [openPage] (the admin pages) opens another admin page. */
export async function renderCards(root, { onDone, openPage = null, doneLabel = "Continue" }) {
  let listing;
  const draft = new Map(); // id -> wants it on
  const accepted = new Map(); // id -> version of the risk text that was accepted
  let soulseek = null; // what the Soulseek sheet collected, sent when the choices are applied
  let step = 0; // 0, 1: the two pages; 2: check; 3: applying
  let stopped = false;

  const items = () => listing.items;
  const byId = (id) => items().find((i) => i.id === id);
  const isOn = (item) => item.state !== null && item.state !== "off";
  const wants = (item) => (draft.has(item.id) ? draft.get(item.id) : isOn(item));
  const parentsOn = (item) => item.needs.every((id) => byId(id) && wants(byId(id)));
  // A card that needs another is shown only while that one is on.
  const visible = (item) => offered(item) && parentsOn(item);
  const onPage = (page) => items().filter((i) => offered(i) && i.card.page === page).sort((a, b) => a.card.order - b.card.order);

  function set(item, on) {
    draft.set(item.id, on);
    if (!on) {
      accepted.delete(item.id);
      if (item.id === SOULSEEK) soulseek = null;
      // what needs this one goes with it
      for (const other of items()) if (other.needs.includes(item.id) && wants(other)) set(other, false);
    }
  }

  function toggle(item) {
    if (wants(item)) {
      set(item, false);
      draw();
    } else if (item.id === SOULSEEK) {
      askSoulseek(item);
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

  function askSoulseek(item) {
    const name = el("input", { type: "text", id: "slsk-name", autocomplete: "off", autocapitalize: "none", spellcheck: "false", maxlength: "64" });
    const password = el("input", { type: "password", id: "slsk-password", autocomplete: "new-password", maxlength: "128" });
    const nothing = el("input", { type: "radio", name: "slsk-share", id: "slsk-nothing", checked: true });
    const library = el("input", { type: "radio", name: "slsk-share", id: "slsk-library" });
    const problem = el("p", { class: "error", role: "alert" });
    const body = el(
      "div",
      {},
      el("p", { class: "risktext" }, item.riskText),
      el("label", { for: "slsk-name" }, "Soulseek name (optional)"),
      name,
      el("label", { for: "slsk-password" }, "Soulseek password (optional)"),
      password,
      el("p", { class: "hint" }, "Leave both empty and Encore makes an account for this server."),
      el("p", { class: "nm share-title" }, "What this server shares with others"),
      el("label", { class: "check", for: "slsk-nothing" }, nothing, " Share nothing"),
      el("label", { class: "check", for: "slsk-library" }, library, " Share my whole library, read-only"),
      problem,
    );
    sheet(item.card.name, body, [
      { label: "Cancel" },
      {
        label: ACCEPT_WORDS,
        kind: "primary",
        run: () => {
          const who = name.value.trim();
          if (Boolean(who) !== Boolean(password.value)) {
            problem.textContent = "Give both the name and the password, or neither.";
            return false;
          }
          soulseek = { riskTextVersion: item.riskTextVersion, share: library.checked ? "library" : "nothing" };
          if (who) Object.assign(soulseek, { name: who, password: password.value });
          set(item, true);
          draw();
        },
      },
    ]);
  }

  // What a card that is switched on the computer says: how it stands, and the one thing to do.
  function standing(item) {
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

  function card(item, child) {
    const head = [el("span", { class: "pic" }, icon(item.card.icon)), el("span", { class: "pc-name" }, item.card.name), el("span", { class: "pc-line" }, item.card.line)];
    if (elsewhere(item)) {
      const now = standing(item);
      const open = openPage
        ? el("button", { type: "button", class: "small" }, "Open " + (item.id === "away" ? "Away from home" : "Backups"))
        : null;
      if (open) open.addEventListener("click", () => openPage(item.id));
      return el(
        "div",
        { class: "pcard set-there" + (isOn(item) ? " on" : ""), "data-addon": item.id },
        ...head,
        el("span", { class: "pc-state" }, now.words),
        fold("How to change it", el("p", {}, now.help), el("p", { class: "keybox addr" }, now.command)),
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
    return button;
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
    for (const item of onPage(step + 1)) {
      draft.delete(item.id);
      accepted.delete(item.id);
      if (item.id === SOULSEEK) soulseek = null;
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
    const list = onPage(number);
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
      if (!draft.has(item.id) || elsewhere(item) || item.id === SOULSEEK || wants(item) === isOn(item)) continue;
      states[item.id] = wants(item) ? "runs" : "off";
      if (wants(item) && accepted.has(item.id)) versions[item.id] = accepted.get(item.id);
    }
    return { states, versions };
  }

  function check() {
    const rows = [1, 2].flatMap((number) =>
      onPage(number)
        .filter(visible)
        .map((item) => {
          const words = elsewhere(item) ? standing(item).words : wants(item) ? "On" : "Off";
          const extra = item.id === SOULSEEK && soulseek ? (soulseek.share === "library" ? ", sharing your library" : ", sharing nothing") : "";
          return el(
            "div",
            { class: "sum-row", "data-sum": item.id },
            el("div", { class: "tx" }, el("span", { class: "nm" }, item.card.name), el("span", { class: "sm" }, words + extra)),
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
      if (soulseek) {
        await api("POST", "/admin/soulseek/setup", soulseek);
        soulseek = null;
      } else if (soulseekItem && offered(soulseekItem) && draft.get(SOULSEEK) === false && isOn(soulseekItem)) {
        await api("PUT", "/admin/addons/" + SOULSEEK, { state: "off" });
      }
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
