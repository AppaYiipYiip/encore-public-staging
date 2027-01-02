// The Away from home page (W-04, docs/22 section 5, docs/36 section 3): the address phones outside the house use, what Tailscale on the computer says, how long its key lasts, and the one
// thing a page may do: switch the address on or off for a Tailscale that is already set up. Installing Tailscale and signing in to it stay at the computer's terminal: a sign-in link joins the
// computer to the network of whoever completes it, so no page is allowed to show one.
import { Problem, api } from "/encore/web/api.js";
import { el, fold } from "/encore/web/dom.js";

const DAY = 24 * 3600 * 1000;

function keyWords(ms) {
  const days = Math.floor((ms - Date.now()) / DAY);
  if (days < 0) return "It has expired: phones outside your home cannot reach the server.";
  return `It needs renewing in ${days} day${days === 1 ? "" : "s"}.`;
}

export async function renderAway(main) {
  const head = el(
    "div",
    { class: "ahead" },
    el(
      "div",
      { class: "tx" },
      el("h1", {}, "Away from home"),
      el("p", { class: "lead" }, "So you and your people can listen outside your home, with no router settings."),
    ),
  );
  const how = el(
    "div",
    { class: "card" },
    el("h2", {}, "How it works"),
    el("p", { class: "muted" }, "A service called Tailscale gives your server an address that works from anywhere. Your router stays as it is."),
    el("p", { class: "muted" }, "Phones that are signed in learn the address by themselves, and invitations carry it."),
  );
  const status = el("p", { class: "muted", role: "status" });
  const problem = el("p", { class: "error", role: "alert" });
  const body = el("div", {});
  main.replaceChildren(head, problem, status, el("div", { class: "cols" }, body, how));

  // The server is recreated after it has answered: ask again every few seconds until it is back, and say so in words if it is not.
  async function afterRestart(tries) {
    for (let i = 0; i < tries; i++) {
      await new Promise((resolve) => setTimeout(resolve, 4000));
      try {
        await api("GET", "/admin/away");
        status.textContent = "";
        await load();
        return;
      } catch {
        // not back yet
      }
    }
    problem.textContent = "The server has not come back yet. Reload this page in a moment.";
  }

  async function act(path, working) {
    problem.textContent = "";
    status.textContent = working;
    try {
      const done = await api("POST", path);
      status.textContent = `${done.done} The server restarts to learn the new address; this page comes back in a few seconds.`;
      afterRestart(8);
    } catch (error) {
      status.textContent = "";
      problem.textContent = error instanceof Problem ? error.message : "That did not work. Try again.";
      await load();
    }
  }

  async function load() {
    try {
      const answer = await api("GET", "/admin/away");
      const nodes = [];
      const setUp = answer.tailscale === "ready";
      if (answer.address) {
        nodes.push(
          el(
            "div",
            { class: "card" },
            el("h2", {}, "On"),
            el("p", { class: "muted" }, "Outside your home, phones use this address:"),
            el("p", { class: "keybox addr", id: "away-address" }, answer.address),
            el("p", { class: "muted" }, "To check it, switch Wi-Fi off on your phone and play a song."),
            answer.keyExpiresAt ? el("p", { class: "muted" }, keyWords(answer.keyExpiresAt)) : null,
          ),
        );
      } else {
        nodes.push(el("div", { class: "card" }, el("h2", {}, "Not set up"), el("p", { class: "muted" }, "Phones reach your music at home only.")));
      }
      if (!answer.installed) {
        nodes.push(
          el(
            "div",
            { class: "card need", role: "note" },
            el(
              "div",
              { class: "tx" },
              el("p", { class: "nm" }, "It cannot be switched from this page yet."),
              el("p", { class: "muted" }, "Setting it up is done once, on the computer that runs Encore."),
              fold(
                "What to type on that computer",
                el("p", {}, "To switch it on:"),
                el("p", { class: "keybox addr" }, "sudo encore funnel on"),
                el("p", {}, "To also get the on and off button on this page:"),
                el("p", { class: "keybox addr" }, "sudo encore helper install"),
              ),
            ),
          ),
        );
      } else if (!setUp) {
        nodes.push(
          el(
            "div",
            { class: "card need", role: "note" },
            el(
              "div",
              { class: "tx" },
              el(
                "p",
                { class: "nm" },
                answer.tailscale === "signedout" ? "Your server can't be reached from outside: Tailscale says this computer is signed out." : "Tailscale is not on the computer that runs Encore yet.",
              ),
              el("p", { class: "muted" }, "Setting it up needs a sign-in, which is done once at that computer, never from a page."),
              fold("What to type on that computer", el("p", { class: "keybox addr" }, answer.how)),
            ),
          ),
        );
      } else {
        const toggle = answer.address
          ? el("button", { type: "button", id: "away-off" }, "Turn off")
          : el("button", { type: "button", class: "primary", id: "away-on" }, "Turn on");
        const typed = answer.address ? null : fold("Or type it on that computer", el("p", { class: "keybox addr" }, answer.how));
        toggle.addEventListener("click", () => {
          toggle.disabled = true;
          return answer.address ? act("/admin/away/off", "Turning it off…") : act("/admin/away/on", "Turning it on…");
        });
        nodes.push(el("div", { class: "row" }, toggle));
        if (typed) nodes.push(typed);
      }
      body.replaceChildren(...nodes);
    } catch (error) {
      problem.textContent = error instanceof Problem ? error.message : "The page did not load. Try again.";
    }
  }

  await load();
}
