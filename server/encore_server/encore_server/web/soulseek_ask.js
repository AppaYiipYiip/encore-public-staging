// The questions before Encore runs Soulseek itself (docs/35 "Runs"), as one sheet: the warning with the person's own yes under it, the account, what is shared ("Nothing" is
// ticked), and the router port, folded away. Used by the Higher quality page: askSoulseek({ onDone(status), onCancel() }). The setup and admin cards use
// askSoulseekCard, which also offers connecting the slskd the Host already runs.
import { Problem, api } from "/encore/web/api.js";
import { el, fold, sheet } from "/encore/web/dom.js";

const TITLE = "Songs from Soulseek";

function words(error, otherwise) {
  return error instanceof Problem ? error.message : otherwise;
}

// The warning, one short line each.
export function warningLines(status) {
  return status.riskText.split("\n").map((text) => el("p", {}, text));
}

function choice(name, value, checked, title, text) {
  const input = el("input", { type: "radio", name, value, checked });
  return el("label", { class: "choice" }, input, el("span", { class: "tx" }, el("span", { class: "nm" }, title), text ? el("span", { class: "sm" }, text) : null));
}

const picked = (set) => set.querySelector("input[type=radio]:checked")?.value;

// The four answers; one folder shows a list of the folders to pick from. [preset] is the one ticked to begin with, if any.
function sharing(folders, preset) {
  const list = el("select", { id: "share-folder", "aria-label": "Folder to share" }, el("option", { value: "" }, "Choose a folder…"), ...folders.map((name) => el("option", { value: name }, name)));
  const pick = el("div", { hidden: true }, list);
  const set = el(
    "fieldset",
    { class: "choices", "data-ask": "share" },
    el("legend", {}, "What do you want to share?"),
    folders.length ? choice("share", "folder", false, "One folder I choose", "Best for music you are allowed to share: your own recordings, or music released for free.") : null,
    pick,
    choice("share", "downloads", false, "Only songs Encore got from Soulseek", "Starts empty. Some people will still refuse you for a long time."),
    choice("share", "library", false, "My whole music library", "Fewest refusals. You give copies of all your music to strangers."),
    choice("share", "nothing", preset === "nothing", "Nothing", "Allowed. Some people will refuse to send to you."),
    el("p", { class: "hint" }, "Only music files are offered, told by the ending of their name (such as .flac, .mp3 or .m4a). Nothing else in a folder is. A folder added later joins within an hour."),
  );
  set.addEventListener("change", () => {
    pick.hidden = picked(set) !== "folder";
  });
  return {
    set,
    complete: () => Boolean(picked(set)) && (picked(set) !== "folder" || Boolean(list.value)),
    body: () => (picked(set) === "folder" ? { share: "folder", folder: list.value } : { share: picked(set) }),
  };
}

// The account: the one kept here, or one Encore makes, or the person's own.
function account(status) {
  const kept = status.run.name;
  const set = el(
    "fieldset",
    { class: "choices", "data-ask": "account" },
    el("legend", {}, "Your Soulseek account"),
    kept
      ? choice("account", "keep", true, `Keep the account here (${kept})`, "")
      : choice("account", "make", true, "Make one for me", "Encore makes a name and a password, keeps them and shows them to you."),
    choice("account", "own", false, "I already have one", ""),
  );
  const name = el("input", { type: "text", id: "soulseek-name", autocomplete: "off", autocapitalize: "none", spellcheck: "false", maxlength: "30" });
  const password = el("input", { type: "password", id: "soulseek-password", autocomplete: "new-password" });
  const own = el("div", { hidden: true }, el("label", { for: "soulseek-name" }, "Soulseek name"), name, el("label", { for: "soulseek-password" }, "Soulseek password"), password);
  set.addEventListener("change", () => {
    own.hidden = picked(set) !== "own";
  });
  return {
    node: el("div", {}, set, own, el("p", { class: "hint" }, "Do not sign in with this name in another program, or this one stops.")),
    complete: () => picked(set) !== "own" || Boolean(name.value && password.value),
    // neither name nor password: Encore makes one, or uses the one it made before
    body: async () => {
      if (picked(set) === "own") return { name: name.value, password: password.value };
      if (picked(set) === "keep" && !status.run.made) {
        const found = await api("GET", "/admin/soulseek/account");
        return { name: found.name, password: found.password };
      }
      return {};
    },
  };
}

// A sheet whose main button stays off until [ready] says so. [send] does the work; a refusal is shown and the sheet stays open.
function ask(title, content, label, ready, send, onCancel) {
  const problem = el("p", { class: "error", role: "alert" });
  const body = el("div", {}, ...content, problem);
  let done = false;
  const dialog = sheet(title, body, [
    { label: "Cancel" },
    {
      label,
      kind: "primary",
      run: async () => {
        problem.textContent = "";
        try {
          await send();
          done = true;
        } catch (error) {
          problem.textContent = words(error, "That did not work. Try again.");
          return false;
        }
        return true;
      },
    },
  ]);
  const main = dialog.querySelector(".row.end button.primary");
  const update = () => {
    main.disabled = !ready();
  };
  body.addEventListener("change", update);
  body.addEventListener("input", update);
  update();
  dialog.addEventListener("close", () => {
    if (!done && onCancel) onCancel();
  });
  return dialog;
}

function cannot(text, onCancel) {
  const dialog = sheet(TITLE, el("p", {}, text), [{ label: "Close" }]);
  if (onCancel) dialog.addEventListener("close", onCancel);
  return dialog;
}

async function folders() {
  try {
    return (await api("GET", "/admin/soulseek/folders")).folders;
  } catch {
    return [];
  }
}

const OWN = "I already run my own";
const RUNS = "Encore runs it";

function ownFields(status) {
  const address = el("input", {
    type: "text",
    id: "slskd-own-address",
    autocomplete: "off",
    autocapitalize: "none",
    spellcheck: "false",
    placeholder: "http://192.168.1.10:5030",
  });
  const key = el("input", { type: "password", id: "slskd-own-key", autocomplete: "off", spellcheck: "false" });
  if (status.address) address.value = status.address;
  key.placeholder = status.keySet ? "Saved. Leave empty to keep it" : "";
  return {
    address,
    key,
    node: el(
      "div",
      {},
      el("p", {}, "The address and API key of the slskd you already run. Encore asks it only for the songs you pick, and does not start a second one."),
      el("label", { for: "slskd-own-address" }, "Address"),
      address,
      el("label", { for: "slskd-own-key" }, "API key"),
      key,
      el("p", { class: "hint" }, "Set in slskd's own settings. It is not shown again after you save it."),
      el("p", { class: "hint" }, "The address must be one this Encore server can reach. In Docker, localhost means Encore itself: use that computer's network address."),
    ),
    complete: () => Boolean(address.value) && (Boolean(key.value) || status.keySet),
  };
}

// The setup and admin cards: Encore runs it, or the Host's own slskd. Where this computer cannot run the program, only the second is offered.
export async function askSoulseekCard({ onDone, onCancel } = {}) {
  let status;
  try {
    status = await api("GET", "/admin/soulseek");
  } catch (error) {
    return cannot(words(error, "This did not load. Try again."), onCancel);
  }
  if (!status.run.available) return askOwnSlskd({ onDone, onCancel, status });
  const set = el(
    "fieldset",
    { class: "choices", "data-ask": "way" },
    el("legend", {}, "How should Soulseek run?"),
    choice("way", "runs", false, RUNS, "Encore sets up the Soulseek program on this computer."),
    choice("way", "own", false, OWN, "Use the slskd you already run: its address and API key."),
  );
  let next = false;
  const dialog = ask(
    TITLE,
    [set],
    "Continue",
    () => Boolean(picked(set)),
    async () => {
      next = true;
      if (picked(set) === "own") await askOwnSlskd({ onDone, onCancel, status });
      else await askSoulseek({ onDone, onCancel });
    },
    () => {
      if (!next && onCancel) onCancel();
    },
  );
  return dialog;
}

// Connected, but a song arrives only once Encore can read slskd's download folder, which is shared on the computer itself.
function oneStepLeft(status) {
  sheet(
    TITLE,
    el(
      "div",
      {},
      el("p", {}, "Connected. One step is left before a song can arrive."),
      el("p", {}, status.downloads.words),
      el("p", {}, "On the computer that runs Encore:"),
      el("p", {}, el("code", {}, status.downloadsCommand)),
    ),
    [{ label: "Close" }],
  );
}

// Address and key of the Host's own slskd, the same save as the Higher quality page, then the add-on is Yours.
export async function askOwnSlskd({ onDone, onCancel, status } = {}) {
  if (!status) {
    try {
      status = await api("GET", "/admin/soulseek");
    } catch (error) {
      return cannot(words(error, "This did not load. Try again."), onCancel);
    }
  }
  const own = ownFields(status);
  return ask(
    OWN,
    [...warningLines(status), own.node],
    status.acceptLabel,
    own.complete,
    async () => {
      // "check": that slskd is asked first. A wrong key or a dead address is said here, and nothing is saved or changed.
      await api("POST", "/admin/soulseek/connect", {
        address: own.address.value,
        key: own.key.value,
        riskTextVersion: status.riskTextVersion,
        check: true,
      });
      await api("PUT", "/admin/addons/lossless", { state: "yours", riskTextVersion: status.riskTextVersion });
      own.key.value = "";
      // asked again now that the Host's own is in use: before, this spoke of Encore's own where that one ran
      const now = await api("GET", "/admin/soulseek");
      if (onDone) onDone();
      if (!now.downloads.ok) oneStepLeft(now);
    },
    onCancel,
  );
}

export async function askSoulseek({ onDone, onCancel } = {}) {
  let status;
  try {
    status = await api("GET", "/admin/soulseek");
  } catch (error) {
    return cannot(words(error, "This did not load. Try again."), onCancel);
  }
  if (!status.run.available) return cannot(status.run.unavailable, onCancel);
  const who = account(status);
  const share = sharing(await folders(), "nothing");
  const port = fold("Router port", el("p", {}, "It stays closed. Soulseek works without it, with fewer people to get songs from."));
  return ask(
    TITLE,
    [...warningLines(status), who.node, share.set, port],
    status.acceptLabel,
    () => who.complete() && share.complete(),
    async () => {
      const body = { riskTextVersion: status.riskTextVersion, ...share.body(), ...(await who.body()) };
      const answer = await api("POST", "/admin/soulseek/setup", body);
      if (onDone) onDone(answer);
    },
    onCancel,
  );
}

// "What do you share" alone, for changing it later.
export async function askSharing({ onDone } = {}) {
  const share = sharing(await folders());
  return ask(
    "What you share",
    [share.set],
    "Save",
    () => share.complete(),
    async () => {
      const answer = await api("POST", "/admin/soulseek/share", share.body());
      if (onDone) onDone(answer);
    },
  );
}
