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
                { x: -82, y: -62, w: 164, d: 132, r: 8 }, { x: -80, y: -48, w: 160, d: 114, r: 8 }];
const TALL = [92, 182, 92, 92];
function frameFor(i) {
  const B = PLATES[i];
  P = k.fitProjection([...k.boxCorners(B, -18, 3.4), [0, 0, TALL[i]], ...(i === 3 ? [[-59, -30, 95], [59, -30, 95]] : [])], W, 760, { pad: 20, azimuth: i === 3 ? 80 : 68, elevation: 30 });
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

// ---- 4: the work of the first three steps plugs into a director's monitor, and it plays the film ----
const SCREEN = { x: -52, w: 104, y: -14, z: 24, h: 58.5 }; // 16:9, the whole film frame with its bars
const FILM_FROM = 1.1; // seconds into the finished shot, where the lights come on
function pawnToken(x, y, z) {
  return ivory(turned([[0, 9], [2.5, 9], [4, 6.4], [6, 4.8], [14, 3.2], [15.4, 5.6], [17.2, 5.6], [18, 3.2]], [x, y, z], [0, 0, 1]) + S(G.sphereOf([x, y, z + 22], 5.4, P, { steps: 32 }), "hi"));
}
function ballToken(x, y, z) {
  const o = [x, y, z + 11];
  const F = (a) => G.frameAlong(o, a);
  return ivory(S(G.sphereOf(o, 11, P, { steps: 40 }), "hi") + L(G.circleOf(F([0, 0, 1]), 0, 11, P, 48), "mid") + L(G.circleOf(F([1, 0.35, 0.3]), 0, 11, P, 48), "mid") + L(G.circleOf(F([-0.5, 1, 0.45]), 0, 11, P, 48), "mid"));
}
function cameraToken(x, y, z) {
  return ivory(post(x, y, z, 6, 3, "mid", 20) + post(x, y, z + 3, 2.6, 5, "mid", 16) + slab(x - 9, y - 5, z + 8, 15, 10, 10, "hi", 1.5, 0.6) +
    turned([[0, 3.6], [5, 3.6], [5.4, 4.8], [9, 5]], [x + 6, y, z + 13], [1, 0, 0]) + circle([x + 6, y, z + 13], [1, 0, 0], 9, 3.4, "hi") +
    [x - 6, x + 2].map((rx) => turned([[0, 4], [3, 4]], [rx, y - 1.5, z + 22], [0, 1, 0]) + circle([rx, y - 1.5, z + 22], [0, 1, 0], 3, 1.6, "hi")).join(""));
}
const PLUGS = [[-46, pawnToken], [0, ballToken], [46, cameraToken]];
const landsAt = (n) => tHf + 0.3 + n * 0.2;
const onAt = landsAt(2) + 0.22;
function monitor(t) {
  const out = [];
  const lit = ease(span(t, onAt, onAt + 0.35));
  const { x, w, y, z, h } = SCREEN;
  // three sockets, each cabled to the monitor; the cable lights once its part is in
  PLUGS.forEach(([px], n) => {
    const run = [[px, 20], [px, px ? -16 : -10]];
    out.push(L(k.onTop(run, 3.7, P), "mid"));
    const go = span(t, landsAt(n), landsAt(n) + 0.25);
    if (go > 0) out.push(`<path d="${k.onTop(run, 3.8, P)}" pathLength="1" stroke="${AMBER}" stroke-width="4" stroke-dasharray="1" stroke-dashoffset="${1 - go}" fill="none"/>`);
  });
  // stand, body, glass
  out.push(slab(-30, -40, 3.4, 60, 30, 4, "mid", 4), post(-14, -24, 7.4, 4, 14, "mid"), post(14, -24, 7.4, 4, 14, "mid"));
  out.push(slab(x - 7, y - 16, z - 9, w + 14, 16, h + 15, "mid", 3, 1.2));
  const face = (u0, z0, u1, z1) => k.pathOf([[u0, z0], [u1, z0], [u1, z1], [u0, z1]].map(([a, b]) => at([a, y + 0.1, b])), true);
  out.push(`<path d="${face(x - 1.4, z - 1.4, x + w + 1.4, z + h + 1.4)}" fill="#070b0d" stroke="#86a0a5" stroke-width="1.5"/>`);
  out.push(D([[x - 4, z - 6], [x + w + 4, z - 6], [x - 4, z + h + 3.4], [x + w + 4, z + h + 3.4]].map(([a, b]) => at([a, y + 0.1, b])), 2));
  for (const kx of [28, 37, 46]) out.push(turned([[0, 2.4], [2.4, 2.4]], [kx, y, z - 5.2], [0, 1, 0], "mid"), circle([kx, y, z - 5.2], [0, 1, 0], 2.4, 1.3, "hi"));
  out.push(L([-1.6, 0, 1.6].map((v) => k.segment([-48, y + 0.1, z - 5.2 + v], [-28, y + 0.1, z - 5.2 + v], P)).join(""), "lo"));
  // tally lamp: on while the film plays
  out.push(slab(-6, y - 11, z + h + 6, 12, 6, 3.4, "mid", 1.5, 0.4));
  if (lit > 0) {
    const [cx, cy] = at([0, y - 5, z + h + 8]);
    out.push(`<circle cx="${cx}" cy="${cy}" r="${20 * lit}" fill="${AMBER}" opacity=".25"/><circle cx="${cx}" cy="${cy}" r="8" fill="${AMBER}" opacity="${lit}"/>`);
    // light from the picture falling on the plate
    const pool = k.onTop([[x + 6, y + 6], [x + w - 6, y + 6], [x + w + 8, 44], [x - 8, 44]], 3.6, P, true);
    out.push(`<path d="${pool}" fill="#7FB8C0" opacity="${0.26 * lit}" style="filter:blur(16px)"/>`);
  }
  PLUGS.forEach(([px, token], n) => {
    const at0 = landsAt(n) - 0.36;
    const fall = span(t, at0, landsAt(n));
    const since = t - landsAt(n);
    out.push(post(px, 34, 3.4, 16, 5, "mid", 40), L(k.knurl(px, 34, 16, 4.4, 7.6, 44, P), "lo"));
    out.push(since < 0 ? L(k.ring(px, 34, 12.5, 8.4, P, 40), "mid") : `<path d="${k.ring(px, 34, 13.6, 8.5, P, 48)}" stroke="${AMBER}" stroke-width="4" fill="none"/>`);
    if (since > 0 && since < 0.4) out.push(`<path d="${k.ring(px, 34, 16 + since * 34, 3.7, P, 48)}" stroke="${AMBER}" stroke-width="3" fill="none" opacity="${1 - since / 0.4}"/>`);
    if (fall > 0) out.push(`<g opacity="${clamp(fall * 5)}">${token(px, 34, 8.4 + 62 * (1 - fall * fall))}</g>`);
  });
  // the real footage is laid on the glass by map/render.py: which film frame, and where the corners go
  const [o, r, d] = [[x, z + h], [x + w, z + h], [x, z]].map(([a, b]) => at([a, y + 0.2, b]));
  const film = lit > 0 ? { frame: Math.round((FILM_FROM + t - onAt) * 30), open: lit, origin: o, right: [r[0] - o[0], r[1] - o[1]], down: [d[0] - o[0], d[1] - o[1]] } : null;
  return { svg: out.join(""), film };
}

// ---- the name under each, and the frames ---------------------------------------------------
const NAMES = [["CAD models", "text-to-cad builds the pieces"], ["Blender", "figures out how they move"], ["The camera", "I frame it"], ["HyperFrames", "makes the video"]];
const caption = (i) => `<text x="${W / 2}" y="946" text-anchor="middle" class="name" fill="#ecf0f0"><tspan fill="${AMBER}">${i + 1}</tspan> · ${NAMES[i][0]}</text>` +
  `<text x="${W / 2}" y="1000" text-anchor="middle" class="sub">${NAMES[i][1]}</text>`;
const MACHINES = [lathe, drop, track, monitor];
const shots = C.shots.map(([from, to], i) => {
  frameFor(i);
  const base = plate(i);
  const count = Math.round((to - from) * C.fps);
  return Array.from({ length: count }, (_, n) => {
    const drawn = MACHINES[i](from + n / C.fps);
    return drawn.svg ? { svg: base + drawn.svg + caption(i), film: drawn.film } : { svg: base + drawn + caption(i) };
  });
});
writeFileSync(process.argv[3], JSON.stringify({ width: W, height: H, fps: C.fps, css: k.ISO_CSS, shots }));
console.log("frames", shots.map((s) => s.length).join(" "));
