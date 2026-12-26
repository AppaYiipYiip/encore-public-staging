// The Storage page (P3-13): one bar of what is on the disk that holds the music, its legend with sizes, and the Host's two limits. The server counts on its own
// time; while it does, the page asks again and draws what is already known.
import { Problem, api } from "/encore/web/api.js";
import { el } from "/encore/web/dom.js";

const AGAIN_MS = 3000;

// Decimal sizes, as disks are sold. A part that is there is never written as 0.
export function size(bytes) {
  const units = ["B", "kB", "MB", "GB", "TB"];
  let value = bytes;
  let unit = 0;
  while (value >= 999.5 && unit < units.length - 1) {
    value /= 1000;
    unit += 1;
  }
  return `${value >= 100 || unit === 0 ? Math.round(value) : value.toFixed(1)} ${units[unit]}`;
}

function share(bytes, total) {
  if (!bytes) return "0%";
  const percent = (bytes * 100) / total;
  return percent < 0.1 ? "<0.1%" : `${percent < 10 ? percent.toFixed(1) : Math.round(percent)}%`;
}

function bar(parts) {
  const total = parts.reduce((sum, part) => sum + part.bytes, 0) || 1;
  const track = el("div", { class: "sbar", role: "img", "aria-label": parts.map((p) => `${p.label} ${size(p.bytes)}`).join(", ") });
  for (const part of parts) {
    if (!part.bytes) continue;
    const piece = el("i", { class: `s-${part.id}` });
    piece.style.flexGrow = String(part.bytes / total); // set here: the page's policy refuses a style attribute
    track.append(piece);
  }
  const legend = el(
    "ul",
    { class: "slegend" },
    ...parts.map((part) =>
      el(
        "li",
        { "data-part": part.id },
        el("i", { class: `sdot s-${part.id}`, "aria-hidden": "true" }),
        el("span", { class: "nm" }, part.label),
        el("span", { class: "muted" }, `${size(part.bytes)} (${share(part.bytes, total)})`),
      ),
    ),
  );
  return [track, legend];
}

export function renderStorage(main) {
  const used = el("div", { class: "card", id: "used" }, el("p", { class: "muted" }, "Asking your server..."));
  const room = el("input", { type: "text", id: "storage-gb", inputmode: "decimal", autocomplete: "off", placeholder: "No limit" });
  const megabytes = el("input", { type: "text", id: "song-mb", inputmode: "numeric", autocomplete: "off" });
  const minutes = el("input", { type: "text", id: "song-minutes", inputmode: "numeric", autocomplete: "off" });
  const kept = el("p", { class: "stt", id: "kept" });
  const saved = el("p", { class: "good", role: "status" });
  const problem = el("p", { class: "error", role: "alert" });
  const save = el("button", { type: "submit", class: "primary" }, "Save");
  const form = el(
    "form",
    { class: "card", id: "limits" },
    el("h2", {}, "Limits"),
    kept,
    el("label", { for: "storage-gb" }, "Room for the songs Encore keeps (GB)"),
    room,
    el("p", { class: "hint" }, "Leave it empty for no limit. It never counts or touches your own music."),
    el("label", { for: "song-mb" }, "Biggest single song to keep (MB)"),
    megabytes,
    el("p", { class: "hint" }, "About 72 MB is one hour of a song at the usual quality. Lossless copies may be up to 700 MB until you change this."),
    el("label", { for: "song-minutes" }, "Longest single song to keep (minutes)"),
    minutes,
    el("p", { class: "hint" }, "A song over either of these still plays. Nothing already kept is ever removed."),
    problem,
    saved,
    save,
  );
  main.replaceChildren(el("div", { class: "ahead" }, el("div", { class: "tx" }, el("h1", {}, "Storage"))), used, form);

  let filled = false;
  let stored = null; // the limits as the server has them: a song limit that was not changed is not sent, so it does not count as the Host's choice
  let stopped = false;
  let timer = null;

  function draw(answer) {
    const nodes = [];
    const disk = answer.disk;
    if (disk) nodes.push(el("h2", {}, `${size(disk.freeBytes)} free of ${size(disk.totalBytes)}`));
    else nodes.push(el("p", { class: "error" }, "Your server cannot see the disk that holds your music."));
    if (answer.countedAt) nodes.push(...bar(answer.parts));
    else nodes.push(el("p", { class: "muted" }, "Encore is counting your files. This can take a few minutes for a big library."));
    if (answer.countedAt && answer.counting) nodes.push(el("p", { class: "faint" }, "Counting again..."));
    if (disk) nodes.push(el("p", { class: "faint" }, `Encore stops keeping songs when less than ${size(answer.keepingFreeBytes)} is free.`));
    used.replaceChildren(...nodes);

    const limits = answer.limits;
    stored = limits;
    const most = limits.storageGb === null ? null : limits.storageGb * 1e9;
    if (answer.keptBytes === null) kept.textContent = "";
    else if (most === null) kept.textContent = `Encore keeps ${size(answer.keptBytes)} of songs.`;
    else kept.textContent = `Encore keeps ${size(answer.keptBytes)} of ${size(most)}.`;
    if (answer.state === "full") kept.textContent += " The limit is reached: no more songs are kept until you raise it.";
    else if (answer.state === "nearly") kept.textContent += " It is nearly full.";
    if (!filled) {
      filled = true; // once: what the Host is typing is never written over
      room.value = limits.storageGb === null ? "" : String(limits.storageGb);
      megabytes.value = String(limits.maxSongMb);
      minutes.value = String(limits.maxSongMinutes);
    }
  }

  function show(answer) {
    if (stopped) return;
    draw(answer);
    clearTimeout(timer);
    if (answer.counting) timer = setTimeout(load, AGAIN_MS);
  }

  async function load() {
    try {
      show(await api("GET", "/admin/storage"));
    } catch (error) {
      if (!stopped) used.replaceChildren(el("p", { class: "error" }, error instanceof Problem ? error.message : "The page did not load. Try again."));
    }
  }

  const number = (input) => Number(input.value.trim().replace(",", "."));

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    problem.textContent = "";
    saved.textContent = "";
    save.disabled = true;
    try {
      const body = { storageGb: room.value.trim() === "" ? null : number(room), maxSongMb: number(megabytes), maxSongMinutes: number(minutes) };
      if (Number.isNaN(body.storageGb) || Number.isNaN(body.maxSongMb) || Number.isNaN(body.maxSongMinutes)) {
        problem.textContent = "Write the limits as numbers.";
      } else {
        if (stored && body.maxSongMb === stored.maxSongMb) delete body.maxSongMb;
        if (stored && body.maxSongMinutes === stored.maxSongMinutes) delete body.maxSongMinutes;
        filled = false;
        show(await api("PUT", "/admin/storage", body));
        saved.textContent = "Saved.";
      }
    } catch (error) {
      problem.textContent = error instanceof Problem ? error.message : "Saving did not work. Try again.";
    } finally {
      save.disabled = false;
    }
  });

  load();
  return {
    stop: () => {
      stopped = true;
      clearTimeout(timer);
    },
  };
}
