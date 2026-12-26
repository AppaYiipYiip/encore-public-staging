// The questions before Encore runs Soulseek itself (docs/35 "Runs"), as one sheet: the warning with the person's own yes under it, the account, what is shared (nothing is
// ticked), and the router port, folded away. Used by the Higher quality page and by the setup cards: askSoulseek({ onDone(status), onCancel() }).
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

// The four answers, nothing ticked; one folder shows a list of the folders to pick from.
function sharing(folders) {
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
    choice("share", "nothing", false, "Nothing", "Allowed. Some people will refuse to send to you."),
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

export async function askSoulseek({ onDone, onCancel } = {}) {
  let status;
  try {
    status = await api("GET", "/admin/soulseek");
  } catch (error) {
    return cannot(words(error, "This did not load. Try again."), onCancel);
  }
  if (!status.run.available) return cannot(status.run.unavailable, onCancel);
  const who = account(status);
  const share = sharing(await folders());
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
