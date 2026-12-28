// Camera rig server for this project.
//
//   node tools/camera-rig/server.mjs
//
// Serves the rig page at http://localhost:4175/rig and the project's own files beside it,
// and writes the camera move you save to assets/camera.json. It listens on this machine
// only, reads nothing outside the project folder, and writes that one file.

import { createServer } from "node:http";
import { readFile, writeFile, stat } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..", "..");
const CAMERA = path.join(ROOT, "assets", "camera.json");
const PORT = Number(process.env.RIG_PORT) || 4175;

const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".glb": "model/gltf-binary",
  ".ttf": "font/ttf",
  ".woff2": "font/woff2",
  ".png": "image/png",
  ".jpg": "image/jpeg",
};

const num = (v) => typeof v === "number" && Number.isFinite(v);
const vec = (v) => Array.isArray(v) && v.length === 3 && v.every(num);

// Keep only what a camera move is made of, so nothing else can be written to disk.
function clean(doc) {
  if (!doc || !Array.isArray(doc.keys)) throw new Error("no keys");
  if (doc.keys.length > 64) throw new Error("too many keys");
  const keys = doc.keys.map((k) => {
    if (!k || !num(k.t) || !vec(k.pos) || !vec(k.look) || !num(k.lensMm) || !num(k.aperture)) {
      throw new Error("a key is missing a value");
    }
    const round = (v) => Math.round(v * 1000) / 1000;
    return {
      t: round(Math.min(30, Math.max(0, k.t))),
      pos: k.pos.map(round),
      look: k.look.map(round),
      lensMm: round(k.lensMm),
      focus: num(k.focus) ? round(k.focus) : 60,
      aperture: round(k.aperture),
    };
  });
  keys.sort((a, b) => a.t - b.t);
  return {
    version: 1,
    autoFocus: doc.autoFocus !== false,
    easeStart: !!doc.easeStart || !!doc.restAtEnds,
    easeEnd: !!doc.easeEnd || !!doc.restAtEnds,
    keys,
  };
}

function send(res, code, body, type) {
  res.writeHead(code, { "Content-Type": type || "text/plain; charset=utf-8", "Cache-Control": "no-store" });
  res.end(body);
}

async function serveFile(res, file) {
  const full = path.resolve(ROOT, file);
  if (full !== ROOT && !full.startsWith(ROOT + path.sep)) return send(res, 403, "outside the project");
  try {
    const info = await stat(full);
    if (!info.isFile()) return send(res, 404, "not found");
    send(res, 200, await readFile(full), TYPES[path.extname(full).toLowerCase()] || "application/octet-stream");
  } catch {
    send(res, 404, "not found");
  }
}

const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost");
  const route = decodeURIComponent(url.pathname);

  if (route === "/" || route === "/rig") return serveFile(res, "tools/camera-rig/index.html");

  if (route === "/api/camera" && req.method === "GET") return serveFile(res, "assets/camera.json");

  if (route === "/api/camera" && req.method === "POST") {
    let body = "";
    req.on("data", (chunk) => {
      body += chunk;
      if (body.length > 200000) req.destroy();
    });
    req.on("end", async () => {
      try {
        const doc = clean(JSON.parse(body));
        await writeFile(CAMERA, JSON.stringify(doc, null, 2) + "\n", "utf8");
        send(res, 200, JSON.stringify({ ok: true, keys: doc.keys.length }), TYPES[".json"]);
      } catch (err) {
        send(res, 400, JSON.stringify({ ok: false, error: String(err.message || err) }), TYPES[".json"]);
      }
    });
    return;
  }

  // The opening state for blender/simulate.py, posted by the page (see physicsSetup()).
  if (route === "/api/physics-setup" && req.method === "POST") {
    let body = "";
    req.on("data", (chunk) => {
      body += chunk;
      if (body.length > 400000) req.destroy();
    });
    req.on("end", async () => {
      try {
        const doc = JSON.parse(body);
        if (!Array.isArray(doc.pieces) || !Array.isArray(doc.shards)) throw new Error("not a physics setup");
        await writeFile(path.join(ROOT, "blender", "setup.json"), JSON.stringify(doc, null, 2) + "\n", "utf8");
        send(res, 200, JSON.stringify({ ok: true, pieces: doc.pieces.length, shards: doc.shards.length }), TYPES[".json"]);
      } catch (err) {
        send(res, 400, JSON.stringify({ ok: false, error: String(err.message || err) }), TYPES[".json"]);
      }
    });
    return;
  }

  if (req.method !== "GET") return send(res, 405, "method not allowed");
  return serveFile(res, route.replace(/^\/+/, ""));
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`Camera rig: http://localhost:${PORT}/rig`);
  console.log(`Saving to:  ${CAMERA}`);
});
