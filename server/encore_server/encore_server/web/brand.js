// Encore's mark, and the welcome the sign-in and first-run pages share. The welcome is the phone app's: made-up covers fly in and gather into the equalizer mark. It is
// drawn here on a canvas, from nothing but this file. It is a decoration, never a gate: the form beside it can be used from the first moment, a key or a press ends it,
// and a person who asks for reduced motion sees the finished mark, still.
import { el } from "/encore/web/dom.js";

const SVG = "http://www.w3.org/2000/svg";

// The launcher icon's five bars in a 100 by 100 box: [left, height, how many covers make it].
const BARS = [
  [3.5, 46, 4],
  [23.5, 68, 6],
  [43.5, 100, 9],
  [63.5, 76, 7],
  [83.5, 40, 4],
];
const BAR_WIDTH = 13;
const DURATION_MS = 1700;
const ART = 64;

export function mark(extra = "") {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", "0 0 100 100");
  svg.setAttribute("class", "mark " + extra);
  svg.setAttribute("aria-hidden", "true");
  for (const [x, height] of BARS) {
    const bar = document.createElementNS(SVG, "rect");
    const box = { x, y: (100 - height) / 2, width: BAR_WIDTH, height, rx: BAR_WIDTH / 2 };
    for (const [name, value] of Object.entries(box)) bar.setAttribute(name, value);
    svg.append(bar);
  }
  return svg;
}

let welcomed = false; // once for a load of the page: signing out and back does not play it again

// The two halves of a signing-in page: the brand and what it is on one side, [content] on the other (one above the other on a narrow screen).
export function gate(content) {
  const big = mark("big");
  const flight = el("canvas", { class: "flight", "aria-hidden": "true" });
  const words = el("div", { class: "hero-words" }, el("p", { class: "wordmark" }, "Encore"), el("p", { class: "tagline" }, "Your music, from your own server."));
  const stage = el("div", { class: "stage" }, flight, el("div", { class: "hero" }, big, words));
  const page = el("main", { class: "gate" }, stage, el("div", { class: "side" }, content));
  if (!welcomed) {
    welcomed = true;
    // the page is put on the screen by the caller: the welcome needs its size, so it starts with the next frame
    requestAnimationFrame(() => welcome(stage, flight, big, words));
  }
  return page;
}

// One made-up sleeve, drawn once; a frame only moves it.
function sleeve(index) {
  const art = document.createElement("canvas");
  art.width = art.height = ART;
  const pen = art.getContext("2d");
  const hue = (index * 47) % 360;
  const wash = pen.createLinearGradient(0, 0, 0, ART);
  wash.addColorStop(0, `hsl(${hue} 55% 42%)`);
  wash.addColorStop(1, `hsl(${(hue + 55) % 360} 62% 60%)`);
  pen.fillStyle = wash;
  pen.fillRect(0, 0, ART, ART);
  pen.fillStyle = pen.strokeStyle = "rgba(255, 255, 255, 0.32)";
  pen.beginPath();
  if (index % 4 === 0) {
    pen.arc(ART * 0.5, ART * 0.42, ART * 0.22, 0, Math.PI * 2);
    pen.fill();
  } else if (index % 4 === 1) {
    pen.fillRect(ART * 0.18, ART * 0.24, ART * 0.3, ART * 0.42);
    pen.arc(ART * 0.68, ART * 0.55, ART * 0.12, 0, Math.PI * 2);
    pen.fill();
  } else if (index % 4 === 2) {
    pen.moveTo(0, ART);
    pen.lineTo(ART, ART * 0.35);
    pen.lineTo(ART, ART);
    pen.fill();
  } else {
    pen.lineWidth = 4;
    pen.arc(ART * 0.5, ART * 0.5, ART * 0.3, 0, Math.PI * 2);
    pen.stroke();
  }
  return art;
}

// The same scattering every time, so that the welcome looks the same every time.
function dice(seed) {
  let state = seed;
  return () => {
    state = (state * 48271) % 2147483647;
    return state / 2147483647;
  };
}

const easeOut = (t) => 1 - (1 - t) ** 3;
const easeInOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const between = (t, from, to) => Math.min(1, Math.max(0, (t - from) / (to - from)));

function welcome(stage, canvas, big, words) {
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (still.matches || document.hidden || !stage.isConnected) return;
  const pen = canvas.getContext("2d");
  if (!pen) return;
  const around = stage.getBoundingClientRect();
  const spot = big.getBoundingClientRect();
  // the flight stays above the words: nothing is ever drawn across them
  const floor = words.getBoundingClientRect().top - around.top - 4;
  if (!around.width || !spot.width || floor <= 0) return;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(around.width * ratio);
  canvas.height = Math.round(around.height * ratio);
  const unit = spot.width / 100;
  const origin = { x: spot.left - around.left, y: spot.top - around.top };
  const accent = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim();
  const roll = dice(1977);
  const size = BAR_WIDTH * unit * 2.3;
  const covers = [];
  for (const [x, height, count] of BARS) {
    const tall = (height * unit) / count;
    for (let row = 0; row < count; row++) {
      const edge = Math.floor(roll() * 3);
      const side = roll() * floor * 0.8;
      covers.push({
        art: sleeve(covers.length),
        from:
          edge === 0
            ? { x: roll() * around.width, y: -size - roll() * 60 }
            : { x: edge === 1 ? -size - roll() * 40 : around.width + size + roll() * 40, y: side },
        to: { x: origin.x + (x + BAR_WIDTH / 2) * unit, y: origin.y + ((100 - height) / 2) * unit + (row + 0.5) * tall },
        tall,
        delay: roll() * 0.14,
        spin: (roll() - 0.5) * 1.1,
        lift: (10 + roll() * 22) * unit * 0.4,
        scale: 0.75 + roll() * 0.45,
      });
    }
  }

  let done = false;
  const end = () => {
    if (done) return;
    done = true;
    big.classList.remove("waiting");
    canvas.classList.add("gone");
    for (const name of ["keydown", "pointerdown", "resize"]) window.removeEventListener(name, end);
    document.removeEventListener("visibilitychange", end);
  };
  for (const name of ["keydown", "pointerdown", "resize"]) window.addEventListener(name, end);
  document.addEventListener("visibilitychange", end);
  still.addEventListener("change", end, { once: true });
  big.classList.add("waiting");

  let began = null;
  function frame(now) {
    if (done) return;
    if (!stage.isConnected) return end();
    if (began === null) began = now;
    const t = Math.min(1, (now - began) / DURATION_MS);
    pen.setTransform(ratio, 0, 0, ratio, 0, 0);
    pen.clearRect(0, 0, around.width, around.height);
    pen.save();
    pen.beginPath();
    pen.rect(0, 0, around.width, floor);
    pen.clip();
    // they shrink as they arrive, so the five bars are seen made of little covers; then they take the mark's green, and the mark's round ends close over them
    const settle = easeInOut(between(t, 0.36, 0.7));
    const tint = between(t, 0.74, 0.9);
    const solid = between(t, 0.86, 1);
    for (const cover of covers) {
      const flown = easeOut(between(t, cover.delay, 0.68));
      const x = cover.from.x + (cover.to.x - cover.from.x) * flown;
      const y = cover.from.y + (cover.to.y - cover.from.y) * flown - Math.sin(flown * Math.PI) * cover.lift;
      const loose = size * cover.scale * (0.7 + 0.3 * flown);
      // a hair apart while they are still covers, so that each one is seen
      const gap = (1 - tint) * unit;
      const wide = loose + (BAR_WIDTH * unit - loose) * settle;
      const tall = loose + (cover.tall + 0.6 - gap - loose) * settle;
      pen.save();
      pen.translate(x, y);
      pen.rotate(cover.spin * (1 - flown));
      pen.globalAlpha = 1 - solid;
      pen.drawImage(cover.art, -wide / 2, -tall / 2, wide, tall);
      pen.globalAlpha = tint * (1 - solid);
      pen.fillStyle = accent;
      pen.fillRect(-wide / 2, -tall / 2, wide, tall);
      pen.restore();
    }
    if (solid > 0 && pen.roundRect) {
      pen.globalAlpha = solid;
      pen.fillStyle = accent;
      for (const [x, height] of BARS) {
        pen.beginPath();
        pen.roundRect(origin.x + x * unit, origin.y + ((100 - height) / 2) * unit, BAR_WIDTH * unit, height * unit, (BAR_WIDTH / 2) * unit);
        pen.fill();
      }
    }
    pen.restore();
    if (t < 1) requestAnimationFrame(frame);
    else end();
  }
  requestAnimationFrame(frame);
}
