// The admin site (docs/36 section 2, `15` section 4): the sign-in, the frame the pages go in (the rail of the drawings) and the pages that are built. Every word that
// comes from the server (a name, a sentence) is written into the page as text, never as markup.
import { Problem, api, hasSession, signIn, signOut } from "/encore/web/api.js";
import { gate, mark } from "/encore/web/brand.js";
import { el, fold, icon } from "/encore/web/dom.js";
import { renderAway } from "/encore/web/away.js";
import { renderBackups } from "/encore/web/backups.js";
import { renderCards } from "/encore/web/cards.js";
import { renderHome } from "/encore/web/home.js";
import { renderPeople } from "/encore/web/people.js";
import { renderQuality } from "/encore/web/quality.js";
import { renderStorage } from "/encore/web/storage.js";

const app = document.getElementById("app");

function show(...nodes) {
  app.replaceChildren(...nodes);
}

function signInPage(message) {
  const problem = el("p", { class: "error", role: "alert" }, message || "");
  const user = el("input", { type: "text", id: "user", autocomplete: "username", autocapitalize: "none", spellcheck: "false", required: true });
  const password = el("input", { type: "password", id: "password", autocomplete: "current-password", required: true });
  const button = el("button", { class: "primary", type: "submit" }, "Sign in");
  const title = el("h1", {}, "Sign in");
  const form = el(
    "form",
    { class: "login" },
    title,
    el("p", { class: "muted" }, "Use the account you made when you set up this server."),
    el("label", { for: "user" }, "Username"),
    user,
    el("label", { for: "password" }, "Password"),
    password,
    problem,
    button,
    fold(
      "Forgot your password?",
      el("p", {}, "A new one is made on the computer that runs Encore, not here. Have your recovery key ready. On that computer, type:"),
      el("p", { class: "keybox addr" }, "sudo encore reset-password YOURUSERNAME"),
    ),
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    button.disabled = true;
    problem.textContent = "";
    try {
      await signIn(user.value.trim(), password.value);
      password.value = "";
      await start();
    } catch (error) {
      problem.textContent = error instanceof Problem ? error.message : "Signing in did not work. Try again.";
      button.disabled = false;
    }
  });
  show(gate(form));
  user.focus({ preventScroll: true });
  // which server this is, so a person can see they are at their own; the page does not wait for it
  serverName().then((name) => {
    if (name !== "your server") title.textContent = `Sign in to ${name}`;
  });
}

// The same cards as the first run, any time after it (REQ-INS-15): an installed server never sees the setup pages again.
function renderFeatures(main, _me, _name, pages) {
  const box = el("div", {});
  const saved = el("p", { class: "good", role: "status" });
  main.replaceChildren(el("div", { class: "wizard" }, saved, box));
  let running = null;
  const draw = (words) => {
    saved.textContent = words;
    running = renderCards(box, { onDone: () => draw("Saved."), openPage: (id) => pages.go(id), doneLabel: "Save" });
  };
  draw("");
  return { stop: () => running && running.then((made) => made.stop()) };
}

// The pages that exist, in the order of the rail. The rail lists only these: a page that is not built is not a dead button. A page's render may return `{stop}` (a timer
// to clear when the Host goes elsewhere).
const PAGES = [
  { id: "home", label: "Home", icon: "home", render: renderHome },
  { id: "storage", label: "Storage", icon: "disk", render: renderStorage },
  { id: "people", label: "People", icon: "people", render: renderPeople },
  { id: "features", label: "Features", icon: "sparkle", render: renderFeatures },
  { id: "quality", label: "Higher quality", icon: "music", render: renderQuality },
  { id: "away", label: "Away from home", icon: "globe", render: renderAway },
  { id: "backups", label: "Backups", icon: "backup", render: renderBackups },
];

function frame(me, name) {
  const main = el("main", { class: "amain" });
  const out = el("button", { type: "button", class: "navi out" }, icon("logout"), el("span", {}, "Sign out"));
  out.addEventListener("click", async () => {
    stop();
    await signOut();
    signInPage("");
  });
  const buttons = PAGES.map((page) => {
    const button = el("button", { type: "button", class: "navi" }, icon(page.icon), el("span", {}, page.label));
    button.addEventListener("click", () => go(page.id));
    return [page, button];
  });
  const rail = el(
    "aside",
    { class: "arail" },
    el("div", { class: "brand-x" }, mark(), el("span", {}, "Encore")),
    ...buttons.map(([, button]) => button),
    el("span", { class: "sp" }),
    out,
    el("div", { class: "srv" }, el("span", { class: "nm" }, name), el("span", { class: "sm" }, `Signed in as ${me.person.name}`)),
  );
  show(el("div", { class: "adm" }, rail, main));

  let current = null;
  function stop() {
    if (current && current.stop) current.stop();
    current = null;
  }
  // The page is named in the address (#/people), so a reload and a link come back to the same page.
  function go(id) {
    const page = PAGES.find((p) => p.id === id) || PAGES[0];
    stop();
    for (const [p, button] of buttons) {
      if (p === page) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    }
    history.replaceState(null, "", "#/" + page.id);
    window.scrollTo(0, 0);
    const pages = { go, has: (n) => PAGES.some((p) => p.id === n), label: (n) => (PAGES.find((p) => p.id === n) || {}).label || "" };
    try {
      const made = page.render(main, me.person, name, pages);
      if (made && typeof made.then === "function") {
        made.catch(() => main.replaceChildren(el("p", { class: "error" }, "This page did not load. Reload it to try again.")));
      } else {
        current = made;
      }
    } catch {
      main.replaceChildren(el("p", { class: "error" }, "This page did not load. Reload it to try again."));
    }
  }
  go(window.location.hash.replace(/^#\//, ""));
}

async function serverName() {
  try {
    const info = await api("GET", "/info");
    return info.name || "your server";
  } catch {
    return "your server";
  }
}

function sentencePage(title, className, words) {
  show(el("main", { class: "plain" }, mark(), el("h1", {}, title), el("p", { class: className }, words)));
}

async function start() {
  if (!hasSession()) {
    signInPage("");
    return;
  }
  try {
    const me = await api("GET", "/admin/session");
    frame(me, await serverName());
  } catch (error) {
    if (error instanceof Problem && error.status === 403) {
      await signOut();
      signInPage("Only the owner of this server can use these pages.");
    } else if (error instanceof Problem && error.status === 401) {
      signInPage(error.message);
    } else if (error instanceof Problem && error.status === 404) {
      sentencePage("Not here", "lead", "These pages only open from your home network.");
    } else {
      sentencePage("Encore", "error", error instanceof Problem ? error.message : "Something went wrong.");
    }
  }
}

start();
