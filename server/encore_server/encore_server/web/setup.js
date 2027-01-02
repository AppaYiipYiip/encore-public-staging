// The first run in the browser (docs/15 section 2, docs/36 section 2): the Host opens the link the installer showed, chooses the name and password of their account, and lands on
// the admin pages signed in. The setup code is in the address it was opened by: it is read once, taken out of the address bar at once, and kept only in this script's memory.
import { Problem, api, keepSession } from "/encore/web/api.js";
import { gate, mark } from "/encore/web/brand.js";
import { renderCards } from "/encore/web/cards.js";
import { el, fold } from "/encore/web/dom.js";

const app = document.getElementById("app");
const show = (...nodes) => app.replaceChildren(...nodes);

// The code goes out of the address bar (history, a screenshot, a shared screen) before anything else happens.
const params = new URLSearchParams(window.location.search);
let code = (params.get("code") || "").trim();
history.replaceState(null, "", "/encore/setup");

function plain(title, ...paragraphs) {
  show(el("main", { class: "plain" }, mark(), el("h1", {}, title), ...paragraphs.map((text) => el("p", { class: "lead" }, text))));
}

function closed() {
  const link = el("a", { href: "/encore/admin" }, "Sign in");
  show(
    el(
      "main",
      { class: "plain" },
      mark(),
      el("h1", {}, "This server is already set up"),
      el("p", { class: "lead" }, "Its owner has an account. ", link, " with it."),
      fold(
        "Just made it and missed the recovery key?",
        el("p", {}, "Sign in, then make a new one on the computer that runs Encore (the old one stops working):"),
        el("p", { class: "keybox addr" }, "sudo encore recovery-key"),
      ),
    ),
  );
}

// After the account and its recovery key: what the server should do, as cards (REQ-INS-15). It is here once; later it is the Features page.
function choose() {
  history.replaceState(null, "", "/encore/setup");
  const box = el("div", {});
  show(el("main", { class: "wizard solo" }, el("p", { class: "brand-x" }, mark(), el("span", {}, "Encore")), box));
  window.scrollTo(0, 0);
  renderCards(box, { onDone: () => window.location.replace("/encore/admin#/home") });
}

function askForCode(message) {
  const problem = el("p", { class: "error", role: "alert" }, message || "");
  const input = el("input", { type: "text", id: "code", autocomplete: "off", autocapitalize: "characters", spellcheck: "false", maxlength: "12", required: true });
  const button = el("button", { class: "primary", type: "submit" }, "Continue");
  const form = el(
    "form",
    { class: "login" },
    el("h1", {}, "Set up your server"),
    el("p", { class: "muted" }, "Type the setup code. It was shown when Encore was installed."),
    el("label", { for: "code" }, "Setup code"),
    input,
    problem,
    button,
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    code = input.value.trim();
    button.disabled = true;
    await begin();
  });
  show(gate(form));
  input.focus({ preventScroll: true });
}

// The recovery key (docs/36 section 6): shown once, with the way to use it, a print button, and a "saved it" box that has to be ticked before going on. The server keeps only a
// hash of it; a lost one is replaced from the computer (sudo encore recovery-key), never looked up.
function recoveryKeyPage(username, key) {
  const saved = el("input", { type: "checkbox", id: "saved" });
  const go = el("button", { class: "primary", type: "button", disabled: true }, "Continue");
  const print = el("button", { class: "small", type: "button" }, "Print this page");
  // This is the only time the key is shown: while it is not ticked as saved, leaving the page asks first.
  const leaving = (event) => {
    event.preventDefault();
    event.returnValue = "";
  };
  window.addEventListener("beforeunload", leaving);
  saved.addEventListener("change", () => {
    go.disabled = !saved.checked;
    if (saved.checked) window.removeEventListener("beforeunload", leaving);
    else window.addEventListener("beforeunload", leaving);
  });
  print.addEventListener("click", () => window.print());
  go.addEventListener("click", () => {
    window.removeEventListener("beforeunload", leaving);
    choose();
  });
  show(
    gate(
      el(
        "div",
        { class: "login" },
        el("h1", {}, "Your recovery key"),
        el("p", { class: "muted" }, "Keep it somewhere safe, on paper is best. You need it if you forget your password. It is shown only now: Encore keeps no copy of it."),
        el("p", { class: "keybox key", id: "key", "aria-label": "Your recovery key" }, key),
        print,
        fold(
          "How to use it",
          el("p", {}, "On the computer that runs Encore, type this, then the key when asked:"),
          el("p", { class: "keybox addr" }, `sudo encore reset-password ${username}`),
          el("p", {}, "Lost the key? Make a new one there (the old one stops working):"),
          el("p", { class: "keybox addr" }, "sudo encore recovery-key"),
        ),
        el("label", { class: "check", for: "saved" }, saved, " I have saved my recovery key"),
        go,
      ),
    ),
  );
  saved.focus({ preventScroll: true });
}

function ownerForm(serverName) {
  const problem = el("p", { class: "error", role: "alert" });
  const name = el("input", { type: "text", id: "name", autocomplete: "name", maxlength: "80" });
  const user = el("input", { type: "text", id: "user", autocomplete: "username", autocapitalize: "none", spellcheck: "false", required: true, maxlength: "32" });
  const password = el("input", { type: "password", id: "password", autocomplete: "new-password", required: true, minlength: "8", maxlength: "128" });
  const again = el("input", { type: "password", id: "again", autocomplete: "new-password", required: true, minlength: "8", maxlength: "128" });
  const reveal = el("input", { type: "checkbox", id: "reveal" });
  reveal.addEventListener("change", () => {
    password.type = again.type = reveal.checked ? "text" : "password";
  });
  const button = el("button", { class: "primary", type: "submit" }, "Create my account");
  const form = el(
    "form",
    { class: "login" },
    el("h1", {}, "Welcome to Encore"),
    el("p", { class: "muted" }, `Make your account for "${serverName}". You will look after it, and you can invite other people afterwards.`),
    el("label", { for: "name" }, "Your name"),
    name,
    el("label", { for: "user" }, "Username"),
    user,
    el("p", { class: "hint" }, "What you type to sign in: 3 or more letters or numbers, no spaces."),
    el("label", { for: "password" }, "Password"),
    password,
    el("p", { class: "hint" }, "At least 8 characters."),
    el("label", { for: "again" }, "Type it again"),
    again,
    el("label", { class: "check", for: "reveal" }, reveal, " Show the password"),
    problem,
    button,
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    problem.textContent = "";
    if (password.value !== again.value) {
      problem.textContent = "The two passwords are not the same.";
      return;
    }
    button.disabled = true;
    try {
      const body = { username: user.value.trim(), password: password.value };
      if (name.value.trim()) body.name = name.value.trim();
      const answer = await api("POST", "/setup/owner", body, { "X-Setup-Code": code });
      keepSession(answer.deviceToken);
      password.value = again.value = "";
      code = "";
      if (answer.recoveryKey) recoveryKeyPage(body.username, answer.recoveryKey);
      else choose();
    } catch (error) {
      problem.textContent = error instanceof Problem ? error.message : "Your account could not be made. Try again.";
      if (error instanceof Problem && error.status === 404) closed();
      button.disabled = false;
    }
  });
  const own = el("button", { class: "small", type: "button" }, "Use the music server I already have");
  own.addEventListener("click", () => ownServerForm(serverName));
  form.append(fold("Already run a music server (Navidrome)?", el("p", {}, "Encore can use it instead of its own. Nothing in it is changed."), own));
  show(gate(form));
  name.focus({ preventScroll: true });
}

// The other answer to the first run (P3-11): the Host's own Navidrome. Its administrator is the owner here; no password is chosen.
function ownServerForm(serverName) {
  const problem = el("p", { class: "error", role: "alert" });
  const address = el("input", { type: "text", id: "address", autocomplete: "url", autocapitalize: "none", spellcheck: "false", required: true, placeholder: "192.168.1.10:4533" });
  const user = el("input", { type: "text", id: "user", autocomplete: "username", autocapitalize: "none", spellcheck: "false", required: true, maxlength: "64" });
  const password = el("input", { type: "password", id: "password", autocomplete: "current-password", required: true, maxlength: "256" });
  const button = el("button", { class: "primary", type: "submit" }, "Check and use it");
  const back = el("button", { class: "small", type: "button" }, "Back");
  back.addEventListener("click", () => ownerForm(serverName));
  const form = el(
    "form",
    { class: "login" },
    el("h1", {}, "Your music server"),
    el("p", { class: "muted" }, "Encore signs in to it, reads and plays. It changes no account, playlist or file there. The only thing it writes is its own folder, Encore, inside your music folder."),
    el("label", { for: "address" }, "Its address"),
    address,
    el("label", { for: "user" }, "An administrator's name there"),
    user,
    el("label", { for: "password" }, "That password"),
    password,
    problem,
    button,
    back,
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    problem.textContent = "";
    button.disabled = true;
    try {
      const body = { address: address.value.trim(), username: user.value.trim(), password: password.value };
      const answer = await api("POST", "/setup/music-server", body, { "X-Setup-Code": code });
      keepSession(answer.deviceToken);
      password.value = "";
      code = "";
      await connected(answer.musicServer);
    } catch (error) {
      problem.textContent = error instanceof Problem ? error.message : "Your music server could not be connected. Try again.";
      if (error instanceof Problem && error.status === 404) closed();
      button.disabled = false;
    }
  });
  show(gate(form));
  address.focus({ preventScroll: true });
}

// The server starts again to use the other music server: wait for it, then say what was found.
async function connected(found) {
  plain("Connecting", "Encore is starting again to use your music server. This takes a few seconds.");
  for (let attempt = 0; attempt < 60; attempt += 1) {
    await new Promise((resolve) => window.setTimeout(resolve, attempt === 0 ? 3000 : 1000));
    try {
      await api("GET", "/info");
      break;
    } catch {
      // not back yet
    }
  }
  const go = el("button", { class: "primary", type: "button" }, "Continue");
  go.addEventListener("click", choose);
  const count = typeof found.songs === "number" ? ` It holds ${found.songs} ${found.songs === 1 ? "song" : "songs"}.` : "";
  show(
    gate(
      el(
        "div",
        { class: "login" },
        el("h1", {}, "Your music server is connected"),
        el("p", { class: "muted" }, `Sign in to Encore with the same name and password you use there.${count}`),
        ...found.warnings.map((text) => el("p", { class: "error" }, text)),
        go,
      ),
    ),
  );
}

async function begin() {
  if (!code) {
    askForCode("");
    return;
  }
  try {
    const state = await api("GET", "/setup/state", undefined, { "X-Setup-Code": code });
    ownerForm(state.serverName || "your server");
  } catch (error) {
    if (error instanceof Problem && error.status === 404) closed();
    else if (error instanceof Problem && (error.status === 403 || error.status === 429)) askForCode(error.message);
    else plain("Your server did not answer", error instanceof Problem ? error.message : "Check that it is on, then reload this page.");
  }
}

begin();
