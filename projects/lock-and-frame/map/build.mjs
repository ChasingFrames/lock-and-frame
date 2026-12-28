// "How it works" as four separate machines, one per step, in the anatomy skill's style.
//   node map/build.mjs <cues.json> <out.json>     cues: {fps, said:[cad, blender, camera, hyperframes, video], shots:[[from, to], ...]}
// Every frame is drawn here from scene time alone, so the clips are the same every run.
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const SKILL = process.env.ANATOMY_SKILL || `${(await import("node:os")).homedir().replace(/\\/g, "/")}/.claude/skills/anatomy`;
const k = await import(pathToFileURL(`${SKILL}/kit/iso-kit.mjs`));
const G = await import(pathToFileURL(`${SKILL}/kit/lathe.mjs`));

const C = JSON.parse(readFileSync(process.argv[2], "utf8"));
const W = 1920;
const H = 1080;
const XS = [0, 0, 0, 0]; // each machine has the frame to itself
const AMBER = "#D98A2B";
const ivory = (svg) => `<g class="ivory">${svg}</g>`; // the one bright thing on each machine
let P; // set for the machine being drawn

const at = (p) => k.iso(p, P);
const S = (paths, tone = "mid", extra = {}) => k.solidSvg(paths, { tone, crease: "lo", ...extra });
const L = (d, tone = "lo") => k.lineSvg(d, { tone });
const D = (pts, size = 0.6, tone = "mid") => k.dotsSvg(pts, { size, tone });
const slab = (x, y, z, w, d, h, tone = "mid", r = 2, bevel = 0.8) => S(k.slabOf({ x, y, w, d, r }, z, h, P, 4, bevel), tone);
const post = (x, y, z, r, h, tone = "mid", steps = 24) => S(k.cylinder(x, y, r, z, h, P, steps, 0.6), tone);
const turned = (profile, o, axis, tone = "hi") => S(G.solidOf(profile, G.frameAlong(o, axis), P), tone);
const circle = (o, axis, s, r, tone = "mid") => L(G.circleOf(G.frameAlong(o, axis), s, r, P, 40), tone);
const depth = (x, y, z = 0) => k.depthOf([x, y, z], P);
const clamp = (v) => Math.min(1, Math.max(0, v));
const ease = (v) => v * v * (3 - 2 * v);
const span = (t, a, b) => clamp((t - a) / (b - a));
const seeded = (n) => { const v = Math.sin(n * 91.7 + 3.1) * 43758.5453; return v - Math.floor(v); };

const [tCad, tBlend, tCam, tHf, tVid] = C.said;
const starts = [tCad, tBlend, tCam, tHf];

// ---- the plate each machine stands on ------------------------------------------------------
const PLATES = [{ x: -92, y: -46, w: 184, d: 106, r: 8 }, { x: -76, y: -52, w: 152, d: 108, r: 8 },
                { x: -82, y: -62, w: 164, d: 132, r: 8 }, { x: -78, y: -62, w: 160, d: 120, r: 8 }];
const TALL = [92, 182, 92, 92];
function frameFor(i) {
  const B = PLATES[i];
  P = k.fitProjection([...k.boxCorners(B, -18, 3.4), [0, 0, TALL[i]], ...(i === 3 ? [[-46, -52, 98], [46, -52, 98]] : [])], W, 760, { pad: 20, azimuth: 68, elevation: 30 });
  P.origin = [P.origin[0], P.origin[1] + 130];
}
function plate(i) {
  const B = PLATES[i];
  const out = [`<path class="iso-halo" d="${k.haloOf(B, -18, 6, P)}"/>`];
  for (const [x, y] of k.corners(B, 16).sort((a, b) => depth(...a) - depth(...b))) out.push(post(x, y, -18, 6.5, 5, "lo"), post(x, y, -13, 4.5, 4, "lo"));
  out.push(slab(B.x, B.y, -9, B.w, B.d, 12.4, "mid", B.r, 1.4));
  out.push(L(k.planOutline(k.insetPlan(B, 4), 3.4, P), "lo"));
  const ticks = k.topTicks(B.x + 14, B.x + B.w - 14, 3, 5, B.y + B.d - 9, 3.5, [2, 3.8], P);
  out.push(L(ticks.minor, "lo"), L(ticks.major, "mid"));
  const screws = k.corners(B, 8);
  out.push(L(screws.map(([x, y]) => k.ring(x, y, 2.2, 3.4, P, 16)).join(""), "mid"), D(screws.map(([x, y]) => at([x, y, 3.4])), 1.6));
  return out.join("");
}

// ---- 1: a small lathe turns a blank into a pawn -------------------------------------------
const pawnR = (s) => {
  const knots = [[0, 17], [5, 17], [8, 12], [12, 9], [30, 6], [33, 11], [37, 11], [39, 6], [42, 9], [46, 11.5], [51, 11.5], [56, 8], [60, 1.5]];
  for (let i = 1; i < knots.length; i++)
    if (s <= knots[i][0]) return knots[i - 1][1] + ((knots[i][1] - knots[i - 1][1]) * (s - knots[i - 1][0])) / (knots[i][0] - knots[i - 1][0]);
  return 1.5;
};
function lathe(t) {
  const x = XS[0];
  const z = 46;
  const u = ease(span(t, tCad - 0.4, tCad + 1.1));
  const cut = 62 * u; // the tool has passed everything left of this
  const spin = t * 9;
  const out = [];
  out.push(slab(x - 66, -20, 3.4, 132, 8, 8, "mid"), slab(x - 66, 12, 3.4, 132, 8, 8, "mid")); // bed rails
  out.push(slab(x - 68, -20, 11.4, 30, 40, 48, "mid", 4, 1)); // headstock
  out.push(L([20, 27, 34].map((h) => k.lineOnTop([x - 64, 20], [x - 42, 20], h, P)).join(""), "faint"));
  out.push(turned([[0, 13], [6, 13]], [x - 38, 0, z], [1, 0, 0], "mid"), circle([x - 38, 0, z], [1, 0, 0], 6, 8, "hi"));
  const prof = [];
  for (let s = 0; s <= 60; s += 1.5) prof.push([s, s < cut ? pawnR(s) : 17]);
  out.push(ivory(turned(prof, [x - 32, 0, z], [1, 0, 0], "hi")));
  for (let i = 0; i < 3; i++) {
    const a = spin + (i * 2 * Math.PI) / 3;
    if (Math.sin(a) > -0.2) out.push(D([at([x - 29, 17 * Math.sin(a) * 0.96, z + 17 * Math.cos(a) * 0.96])], 0.8, "hi"));
  }
  out.push(turned([[0, 2], [6, 7], [9, 7]], [x + 28, 0, z], [1, 0, 0], "mid"));
  out.push(slab(x + 37, -16, 11.4, 22, 32, 44, "mid", 4, 1)); // tailstock
  out.push(post(x + 59, 0, 41, 6, 8, "mid"), L(k.knurl(x + 59, 0, 6, 41, 49, 22, P), "lo"));
  const tx = x - 30 + Math.min(cut, 58);
  out.push(slab(tx - 9, 16, 11.4, 18, 24, 10, "mid"), post(tx, 30, 21.4, 4, 9, "mid"), slab(tx - 3, 14, 30, 6, 18, 5, "hi", 1, 0.4));
  out.push(post(tx + 5, 37, 21.4, 3, 5, "lo"), L(k.knurl(tx + 5, 37, 3, 21.4, 26.4, 14, P), "lo"));
  if (u > 0 && u < 1) for (let i = 0; i < 9; i++) {
    const p = (t * 2.3 + seeded(i)) % 1;
    out.push(D([at([tx + (seeded(i + 9) - 0.5) * 16 + p * 8, 14 + p * 34, z - 8 - p * p * 34])], 0.7, "hi"));
  }
  // motor behind the headstock, its belt, and the tailstock handwheel
  const motor = slab(x - 66, -42, 3.4, 26, 18, 24, "mid", 5, 1) + turned([[0, 6], [4, 6]], [x - 40, -33, 18], [1, 0, 0], "mid") +
    L(k.segment([x - 38, -33, 24], [x - 38, -6, z + 12], P) + k.segment([x - 38, -33, 12], [x - 38, 8, z - 12], P), "mid");
  const wheel = turned([[0, 9], [3, 9]], [x + 59, 0, 26], [1, 0, 0], "mid") + circle([x + 59, 0, 26], [1, 0, 0], 3, 7, "hi") +
    [0, 1, 2].map((i) => { const F = G.frameAlong([x + 59, 0, 26], [1, 0, 0]); return L(k.segment(G.pointOf(F, 3, 0, 0), G.pointOf(F, 3, 7, u * 7 + (i * 2 * Math.PI) / 3), P), "hi"); }).join("");
  return motor + out.join("") + wheel;
}

// ---- 2: a drop tower lets the glass ball go -----------------------------------------------
function drop(t) {
  const x = XS[1];
  const out = [];
  out.push(slab(x - 52, -34, 3.4, 104, 68, 7, "mid", 4));
  out.push(L(k.planOutline({ x: x - 44, y: -26, w: 88, d: 52, r: 3 }, 10.4, P), "lo"));
  for (const px of [x - 46, x + 46]) {
    out.push(post(px, -26, 10.4, 7, 5, "mid"), post(px, -26, 15.4, 3.6, 120, "mid", 16), post(px, -26, 135.4, 5.4, 5, "mid"));
    out.push(L([44, 74, 104].map((h) => k.sideArc(px, -26, 3.6, h, P, 12)).join(""), "faint"));
  }
  out.push(slab(x - 50, -30, 126, 100, 9, 9, "mid", 3));
  const fall = 0.55;
  const hit = tBlend + 0.55 + fall;
  const open = ease(span(t, tBlend + 0.4, tBlend + 0.55));
  out.push(slab(x - 5, -24, 118, 10, 24, 8, "mid"), post(x, 0, 114, 4, 8, "mid"));
  for (const side of [-1, 1]) out.push(slab(x + side * (13 + 8 * open) - 2.5, -5, 92, 5, 10, 24, "mid", 1, 0.4), slab(x + side * (9 + 8 * open) - 4, -5, 90, 8, 10, 4, "mid", 1, 0.3));
  // scale up the post
  for (let h = 20; h <= 120; h += 5) out.push(L(k.segment([x + 46, -22, h], [x + 46 + (h % 25 === 20 ? 9 : 5), -22, h], P), h % 25 === 20 ? "mid" : "lo"));
  if (t < hit) {
    const p = span(t, tBlend + 0.55, hit);
    const z = 104 - (104 - 26) * p * p;
    out.push(ivory(S(G.sphereOf([x, 0, z], 16, P, { steps: 32 }), "hi")));
    out.push(L(G.circleOf(G.frameAlong([x, 0, z], [0, 0, 1]), 0, 16, P, 40), "lo"));
  } else {
    const dt = t - hit;
    const shards = [];
    for (let i = 0; i < 17; i++) {
      const a = (i / 17) * 2 * Math.PI + seeded(i) * 0.5;
      const reach = 14 + seeded(i + 5) * 34;
      const p = span(dt, 0, 0.45 + seeded(i + 11) * 0.45);
      const r = reach * (1 - (1 - p) * (1 - p));
      const size = 3.4 + seeded(i + 17) * 5.5;
      const z = 10.4 + 4 * (seeded(i + 23) * 14) * p * (1 - p) + (1 - p) * 12;
      const cx = x + r * Math.cos(a);
      const cy = r * Math.sin(a) * 0.62;
      const rot = a + seeded(i + 31) * 5 + p * 4;
      const tri = [0, 2.2, 4.1].map((q, j) => [cx + Math.cos(rot + q) * size * (j ? 0.8 : 1.25), cy + Math.sin(rot + q) * size * (j ? 0.8 : 1.25)]);
      shards.push({ z: depth(cx, cy), svg: S(k.extrude(tri, z, 2 + seeded(i + 41) * 4, P, {}), "hi") });
    }
    out.push(ivory(shards.sort((a, b) => a.z - b.z).map((s) => s.svg).join("")));
    if (dt < 0.5) out.push(`<g opacity="${1 - dt / 0.5}">${L(k.ring(x, 0, 10 + dt * 90, 10.6, P, 48), "hi")}</g>`);
  }
  // an impact gauge at the front: the needle kicks when the ball lands
  const kick = t < hit ? 0 : Math.exp(-(t - hit) * 2.4) * Math.cos((t - hit) * 14);
  const needle = -2.2 + (t < hit ? 0 : 2.6 * Math.min(1, (t - hit) * 9) * (0.45 + 0.55 * Math.abs(kick)));
  const gy = 42;
  out.push(post(x + 52, gy, 3.4, 13, 7, "mid", 40), L(k.ring(x + 52, gy, 11, 10.4, P, 40), "hi"));
  const dial = k.radialTicks(x + 52, gy, 10.5, 24, 6, 10.4, [1.6, 3], P, -2.4, 4.8);
  out.push(L(dial.minor, "lo"), L(dial.major, "mid"));
  out.push(`<path d="${k.lineOnTop([x + 52, gy], [x + 52 + 9 * Math.sin(needle), gy - 9 * Math.cos(needle)], 10.8, P)}" stroke="${AMBER}" stroke-width="3" fill="none"/>`, D([at([x + 52, gy, 11])], 2.2, "hi"));
  return out.join("");
}

// ---- 3: a camera on a circular track frames a king ----------------------------------------
function camera(angle, x) {
  const R = 50;
  const [cx, cy] = [x + R * Math.cos(angle), R * Math.sin(angle) * 0.82];
  const fl = Math.hypot(x - cx, -cy);
  const f = [(x - cx) / fl, -cy / fl];
  const s = [-f[1], f[0]];
  const xy = (along, side) => [cx + f[0] * along + s[0] * side, cy + f[1] * along + s[1] * side];
  const box = (a0, a1, b0, b1) => [xy(a0, b0), xy(a1, b0), xy(a1, b1), xy(a0, b1)];
  const E = (ring, z, h, tone = "mid") => S(k.extrude(ring, z, h, P, { bevel: 0.6 }), tone);
  const V = G.viewOf(P);
  const facing = f[0] * V[0] + f[1] * V[1] > 0;
  const out = [];
  const wheels = [[-7, -6.5], [7, -6.5], [-7, 6.5], [7, 6.5]].map(([a, b]) => xy(a, b)).sort((p, q) => depth(...p) - depth(...q));
  for (const [wx, wy] of wheels) out.push(post(wx, wy, 6, 2.8, 2.6, "mid", 14));
  out.push(E(box(-10, 10, -8.5, 8.5), 8.6, 3.4), post(cx, cy, 12, 3.4, 20, "mid", 18), E(box(-5, 5, -5, 5), 32, 3));
  const lens = () => {
    const o = xy(8, 0);
    const F = G.frameAlong([o[0], o[1], 41], [f[0], f[1], 0]);
    return S(G.solidOf([[0, 4.6], [5, 4.6], [5.5, 6], [11, 6.4]], F, P), "hi") + (facing ? L(G.circleOf(F, 11, 4.4, P, 28), "lit") + L(G.circleOf(F, 11, 2, P, 20), "hi") : "");
  };
  if (!facing) out.push(lens());
  out.push(E(box(-10, 8, -6, 6), 35, 13, "hi"));
  if (facing) out.push(lens());
  for (const o of [xy(-5.5, 0), xy(3, 0)].sort((p, q) => depth(...p) - depth(...q))) {
    const F = G.frameAlong([o[0] - s[0] * 2, o[1] - s[1] * 2, 53], [s[0], s[1], 0]);
    const face = V[0] * s[0] + V[1] * s[1] > 0 ? 4 : 0;
    out.push(S(G.solidOf([[0, 5.2], [4, 5.2]], F, P), "mid"), L(G.circleOf(F, face, 2, P, 16), "hi"));
  }
  return out.join("");
}
function track(t) {
  const x = XS[2];
  const angle = 2.55 - ease(span(t, tCam - 0.1, tCam + 1.9)) * 2.1;
  const oval = (r) => k.onTop(Array.from({ length: 72 }, (_, i) => [x + r * Math.cos((i / 72) * 2 * Math.PI), r * 0.82 * Math.sin((i / 72) * 2 * Math.PI)]), 5, P, true);
  const out = [];
  for (let i = 0; i < 28; i++) {
    const a = (i / 28) * 2 * Math.PI;
    out.push(L(k.lineOnTop([x + 43 * Math.cos(a), 43 * 0.82 * Math.sin(a)], [x + 57 * Math.cos(a), 57 * 0.82 * Math.sin(a)], 3.8, P), "mid"));
  }
  out.push(L(oval(46), "hi"), L(oval(54), "hi"));
  const king = post(x, 0, 3.4, 16, 6, "mid") + L(k.knurl(x, 0, 16, 3.4, 9.4, 40, P), "lo") +
    turned([[0, 11], [3, 11], [4, 8], [8, 6.5], [30, 4], [31, 7.4], [33, 7.4], [34, 5], [42, 7.2], [44, 4]], [x, 0, 9.4], [0, 0, 1]) +
    slab(x - 1.5, -1.5, 53.4, 3, 3, 5, "hi", 0.5, 0) + slab(x - 5, -1.5, 58.4, 10, 3, 3, "hi", 0.5, 0) + slab(x - 1.5, -1.5, 61.4, 3, 3, 4, "hi", 0.5, 0);
  const degrees = k.radialTicks(x, 0, 36, 60, 5, 3.5, [2, 4], P);
  out.push(L(degrees.minor, "lo"), L(degrees.major, "mid"));
  const cam = camera(angle, x);
  const near = depth(x + 50 * Math.cos(angle), 41 * Math.sin(angle)) > depth(x, 0);
  out.push(near ? ivory(king) + cam : cam + ivory(king));
  const aim = [at([x + 36 * Math.cos(angle), 30 * Math.sin(angle), 41]), at([x, 0, 36])];
  if (near) out.push(`<path d="M${aim[0]} L${aim[1]}" stroke="${AMBER}" stroke-width="1.6" stroke-dasharray="5 5" fill="none"/>`);
  return out.join("");
}

// ---- 4: a plotter draws the video one frame at a time, and a screen plays the frames back ----
const COUNT = 12;
// one moment of the shot, as flat shapes in picture space (u across, v up): the ball arrives, breaks, the king goes
function picture(n) {
  const s = n / (COUNT - 1);
  const box = (u0, v0, u1, v1, fill) => ({ pts: [[u0, v0], [u1, v0], [u1, v1], [u0, v1]], fill });
  const round = (u, v, r, fill, sides = 14) => ({ pts: Array.from({ length: sides }, (_, i) => [u + r * 0.62 * Math.cos((i / sides) * 2 * Math.PI), v + r * Math.sin((i / sides) * 2 * Math.PI)]), fill });
  const out = [box(0, 0, 1, 1, "#0b1215"), box(0, 0, 1, 0.26, "#1b272c")];
  for (let i = 0; i < 6; i++) out.push(box(0.04 + i * 0.165, 0.03 + (i % 2) * 0.11, 0.04 + i * 0.165 + 0.082, 0.14 + (i % 2) * 0.11, "#33454c"));
  out.push({ pts: [[0.56, 1], [0.6, 1], [0.79, 0.26], [0.75, 0.26]], fill: "#9fe0e8" }, box(0.07, 0.46, 0.19, 0.74, AMBER));
  // the king tips over once the shards reach it
  const tip = ease(span(s, 0.62, 1)) * 1.25;
  const king = [[-0.09, 0], [0.09, 0], [0.06, 0.07], [0.035, 0.34], [0.065, 0.37], [0.045, 0.42], [0.012, 0.42], [0.012, 0.47], [0.04, 0.47], [0.04, 0.51], [0.012, 0.51], [0.012, 0.56], [-0.012, 0.56], [-0.012, 0.51], [-0.04, 0.51], [-0.04, 0.47], [-0.012, 0.47], [-0.012, 0.42], [-0.045, 0.42], [-0.065, 0.37], [-0.035, 0.34], [-0.06, 0.07]];
  out.push({ pts: king.map(([u, v]) => [0.72 + (u * Math.cos(tip) + v * Math.sin(tip)) * 1.05, 0.2 + (v * Math.cos(tip) - u * Math.sin(tip))]), fill: "#e8f1f2" });
  if (s < 0.3) out.push(round(0.16 + (s / 0.3) * 0.32, 0.78 - (s / 0.3) ** 2 * 0.4, 0.16, "#cfeef2"));
  else {
    const d = (s - 0.3) / 0.7;
    for (let i = 0; i < 11; i++) {
      const a = (i / 11) * 2 * Math.PI + seeded(i) * 0.6;
      const r = 0.04 + d * (0.2 + seeded(i + 4) * 0.34);
      const [u, v] = [0.48 + r * Math.cos(a) * 0.8, 0.38 + r * Math.sin(a) - d * d * 0.12];
      const size = 0.075 + seeded(i + 9) * 0.05;
      const turn = a + d * 4 * (seeded(i + 2) - 0.5);
      out.push({ pts: [0, 2.3, 4.2].map((q) => [u + Math.cos(turn + q) * size * 0.62, Math.max(0.03, v + Math.sin(turn + q) * size)]), fill: i % 3 ? "#cfeef2" : "#7FB8C0" });
    }
  }
  return out;
}
const paint = (n, map) => picture(n).map((q) => `<path d="${k.pathOf(q.pts.map(([u, v]) => at(map(u, v))), true)}" fill="${q.fill}"/>`).join("");

function printer(t) {
  const out = [];
  const begin = tHf - 0.15;
  const each = 0.23;
  const drawn = clamp((t - begin) / (each * COUNT)) * COUNT; // frames finished, with the part of the next one
  const playing = drawn >= COUNT;
  const shown = playing ? Math.floor((t - begin - each * COUNT) * 9) % COUNT : Math.max(0, Math.min(COUNT - 1, Math.floor(drawn) - 1));
  const cell = (n) => ({ x: -56 + (n % 4) * 29, y: -20 + Math.floor(n / 4) * 21, w: 25, h: 17 });
  // the screen at the back, on two posts
  const SW = 84, SH = 47, sx = -42, sy = -48, sz = 26;
  out.push(slab(-26, sy - 9, 3.4, 52, 16, 4, "mid", 3), post(-16, sy - 3, 7.4, 3, sz - 7.4, "mid", 16), post(16, sy - 3, 7.4, 3, sz - 7.4, "mid", 16));
  out.push(slab(sx - 4, sy - 5, sz - 4, SW + 8, 5, SH + 8, "mid", 2, 1));
  const onScreen = (u, v) => [sx + u * SW, sy + 0.2, sz + v * SH];
  if (drawn >= 1) out.push(paint(shown, onScreen));
  else out.push(`<path d="${k.pathOf([[0, 0], [1, 0], [1, 1], [0, 1]].map(([u, v]) => at(onScreen(u, v))), true)}" fill="#0b1215"/>`);
  out.push(D([at([sx - 1, sy, sz - 2]), at([sx + SW + 1, sy, sz - 2]), at([sx - 1, sy, sz + SH + 2]), at([sx + SW + 1, sy, sz + SH + 2])], 2));
  if (playing) out.push(`<path d="${k.pathOf([at([sx, sy + 0.3, sz - 2.4]), at([sx + SW * (((t - begin - each * COUNT) * 9) % COUNT) / COUNT, sy + 0.3, sz - 2.4])])}" stroke="${AMBER}" stroke-width="5" fill="none"/>`);
  // the bed of frames, between two rails
  const rail = (y) => slab(-66, y, 3.4, 132, 5, 4, "mid", 1.5, 0.5) + slab(-70, y - 1.5, 3.4, 6, 8, 7, "mid", 1.5) + slab(64, y - 1.5, 3.4, 6, 8, 7, "mid", 1.5);
  out.push(rail(-30));
  for (let n = 0; n < COUNT; n++) {
    const c = cell(n);
    out.push(slab(c.x - 1.2, c.y - 1.2, 3.4, c.w + 2.4, c.h + 2.4, 1.2, "lo", 1.5, 0));
    const onBed = (u, v) => [c.x + u * c.w, c.y + (1 - v) * c.h, 4.8];
    if (n < Math.floor(drawn)) out.push(paint(n, onBed));
    else if (n === Math.floor(drawn) && drawn > 0) {
      // the frame being drawn fills from the left, under the head
      const part = drawn - n;
      out.push(`<clipPath id="wipe"><path d="${k.pathOf([[0, 0], [part, 0], [part, 1], [0, 1]].map(([u, v]) => at(onBed(u, v))), true)}"/></clipPath><g clip-path="url(#wipe)">${paint(n, onBed)}</g>`);
    }
    if (playing && n === shown) out.push(`<path d="${k.pathOf([[0, 0], [1, 0], [1, 1], [0, 1]].map(([u, v]) => at(onBed(u, v))), true)}" stroke="${AMBER}" stroke-width="4" fill="none"/>`);
  }
  out.push(rail(45));
  // the gantry: a bridge riding the rails, with the head travelling across it
  const n = Math.min(COUNT - 1, Math.floor(drawn));
  const c = cell(n);
  const park = ease(span(t, begin + each * COUNT, begin + each * COUNT + 0.5));
  const hx = (c.x + (drawn >= COUNT ? 1 : drawn - n) * c.w) * (1 - park) + 71 * park;
  const hy = (c.y + c.h / 2) * (1 - park) + -16 * park;
  out.push(post(hx, -27.5, 7.4, 3.4, 22, "mid", 18), post(hx, 47.5, 7.4, 3.4, 22, "mid", 18));
  out.push(slab(hx - 4, -33, 29.4, 8, 86, 6, "mid", 2, 0.8), D([at([hx, -29, 35.4]), at([hx, 49, 35.4])], 2));
  out.push(slab(hx - 6, hy - 6, 24, 12, 12, 17, "hi", 2.5, 0.8), post(hx, hy, 41, 3, 5, "mid", 16), post(hx, hy, 16, 2, 8, "mid", 12));
  if (drawn > 0 && !playing) out.push(`<path d="${k.pathOf([at([hx, hy, 16]), at([hx, hy, 5])])}" stroke="${AMBER}" stroke-width="3" fill="none"/>`,
    `<circle cx="${at([hx, hy, 5])[0]}" cy="${at([hx, hy, 5])[1]}" r="7" fill="${AMBER}"/>`);
  return out.join("");
}

// ---- the name under each, and the frames ---------------------------------------------------
const NAMES = [["CAD models", "text-to-cad builds the pieces"], ["Blender", "figures out how they move"], ["The camera", "I frame it"], ["HyperFrames", "makes the video"]];
const caption = (i) => `<text x="${W / 2}" y="946" text-anchor="middle" class="name" fill="#ecf0f0"><tspan fill="${AMBER}">${i + 1}</tspan> · ${NAMES[i][0]}</text>` +
  `<text x="${W / 2}" y="1000" text-anchor="middle" class="sub">${NAMES[i][1]}</text>`;
const MACHINES = [lathe, drop, track, printer];
const shots = C.shots.map(([from, to], i) => {
  frameFor(i);
  const base = plate(i);
  const count = Math.round((to - from) * C.fps);
  return Array.from({ length: count }, (_, n) => base + MACHINES[i](from + n / C.fps) + caption(i));
});
writeFileSync(process.argv[3], JSON.stringify({ width: W, height: H, fps: C.fps, css: k.ISO_CSS, shots }));
console.log("frames", shots.map((s) => s.length).join(" "));
