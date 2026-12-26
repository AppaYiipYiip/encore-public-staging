// The Backups page (W-04, docs/15 section 4, docs/36 section 3): when each backup was made, how big, who made it, a button to make one now, and how to put one back, which is a
// command on the server and never a button, so that nobody restores by mistake (the drawn sentence). A backup holds the accounts, playlists and likes and the keys this install needs;
// only the backup key the Host saved can open it. The button asks the computer's helper; without it the page says how to get it.
import { Problem, api } from "/encore/web/api.js";
import { ago, el, fold, icon } from "/encore/web/dom.js";

function size(bytes) {
  if (bytes >= 1e9) return `${(bytes / 1e9).toFixed(1)} GB`;
  if (bytes >= 1e6) return `${Math.round(bytes / 1e6)} MB`;
  return `${Math.max(1, Math.round(bytes / 1e3))} KB`;
}

function when(ms) {
  const d = new Date(ms);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function row(item) {
  return el(
    "div",
    { class: "hrow " + (item.locked ? "ok" : "warn"), "data-backup": item.name },
    el("span", { class: "badge" }, icon(item.locked ? "lock" : "alert")),
    el(
      "span",
      { class: "tx" },
      el("span", { class: "nm" }, when(item.madeAt)),
      el("span", { class: "stt " + (item.locked ? "ok" : "warn") }, item.locked ? "Locked" : "Not locked"),
      el(
        "span",
        { class: "sm" },
        `${size(item.bytes)} · ${item.pool === "admin" ? "made from this page" : "made by the computer"} · ${ago(item.madeAt)}`,
      ),
    ),
  );
}

// The music files and the move: both go into one folder picked at the computer (a page never says where), and both run on after the answer.
function musicCards(music, move, start) {
  const picked = Boolean(music.place);
  const button = (label, id, path) => {
    const b = el("button", { type: "button", id }, label);
    b.disabled = music.running;
    b.addEventListener("click", () => start(b, path));
    return b;
  };
  const pick = () => fold("What to type on the computer", el("p", { class: "keybox addr" }, music.how));
  const last = music.running
    ? "A copy is running now. Look again later."
    : music.last
      ? `${music.last.ok ? "Last copy" : "The last copy did not finish"}, ${ago(music.last.at)}: ${music.last.message}`
      : "No copy yet.";
  return [
    el(
      "div",
      { class: "card" },
      el("h2", {}, "Your music files"),
      el("p", { class: "muted" }, "Copies new and changed files to another place. Nothing is ever deleted there."),
      el("p", { class: "muted" }, picked ? `Goes to ${music.place}. ${last}` : "First pick where the copy goes, once, on the computer."),
      picked ? button("Back up my music", "copy-music", "/admin/backups/music") : pick(),
    ),
    el(
      "div",
      { class: "card" },
      el("h2", {}, "Moving to another computer"),
      el("p", { class: "muted" }, "Puts your music and a fresh locked backup into that place. Install Encore on the new computer, then restore there."),
      picked ? button("Pack for a move", "pack-move", "/admin/backups/move") : null,
      fold("What to type on the new computer", el("p", { class: "keybox addr" }, move.restore)),
    ),
  ];
}

export async function renderBackups(main) {
  const head = el(
    "div",
    { class: "ahead" },
    el(
      "div",
      { class: "tx" },
      el("h1", {}, "Backups"),
      el(
        "p",
        { class: "lead" },
        "A copy of your accounts, playlists and likes. Encore normally makes one by itself every night. Your music is copied separately, below.",
      ),
    ),
  );
  const status = el("p", { class: "muted", role: "status" });
  const problem = el("p", { class: "error", role: "alert" });
  const body = el("div", {});
  const about = el("div", {});
  const make = el("button", { type: "button", class: "primary", id: "make-backup", hidden: true }, "Back up now");
  head.append(el("div", { class: "acts" }, make));
  main.replaceChildren(head, status, problem, el("div", { class: "cols" }, body, about));

  async function load() {
    try {
      const answer = await api("GET", "/admin/backups");
      const nodes = [];
      make.hidden = !answer.installed;
      if (!answer.installed) {
        nodes.push(
          el(
            "div",
            { class: "card need", role: "note" },
            el(
              "div",
              { class: "tx" },
              el("p", { class: "nm" }, "This page cannot make or list backups yet."),
              el("p", { class: "muted" }, "Switching that on is done once, on the computer that runs Encore."),
              fold("What to type on that computer", el("p", { class: "keybox addr" }, answer.how), el("p", {}, "To make one backup right now:"), el("p", { class: "keybox addr" }, "sudo encore backup")),
            ),
          ),
        );
      } else {
        nodes.push(
          answer.items.length
            ? el("div", { class: "hlist one" }, ...answer.items.map(row))
            : el("div", { class: "card" }, el("p", { class: "muted" }, "There is no backup yet. Back up now makes the first.")),
        );
      }
      if (answer.installed) nodes.push(...musicCards(answer.music, answer.move, start));
      body.replaceChildren(...nodes);
      about.replaceChildren(
        el(
          "div",
          { class: "card" },
          el("h2", {}, "What is in a backup"),
          el("p", { class: "muted" }, "Accounts, playlists, likes and the keys your server needs, so keep it private."),
          el("p", { class: "muted" }, "A locked backup can only be opened with the backup key you saved. Encore does not keep that key."),
        ),
        el(
          "div",
          { class: "card" },
          el("h2", {}, "Putting one back"),
          el("p", { class: "muted" }, "It replaces what is on the server now, so it is done on the computer that runs Encore, never with a button. Have your backup key ready."),
          fold("What to type on that computer", el("p", { class: "keybox addr" }, answer.restore)),
        ),
      );
    } catch (error) {
      problem.textContent = error instanceof Problem ? error.message : "The backups did not load. Try again.";
    }
  }

  async function start(button, path) {
    button.disabled = true;
    problem.textContent = "";
    try {
      const done = await api("POST", path);
      status.textContent = done.done || "Started.";
    } catch (error) {
      status.textContent = "";
      problem.textContent = error instanceof Problem ? error.message : "That did not start. Try again.";
    }
    await load();
  }

  make.addEventListener("click", async () => {
    make.disabled = true;
    problem.textContent = "";
    status.textContent = "Copying the databases…";
    try {
      const done = await api("POST", "/admin/backups");
      status.textContent = done.done || "A backup was made.";
    } catch (error) {
      status.textContent = "";
      problem.textContent = error instanceof Problem ? error.message : "The backup did not work. Try again.";
    }
    make.disabled = false;
    await load();
  });

  await load();
}
