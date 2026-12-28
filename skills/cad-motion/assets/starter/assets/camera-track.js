/*
 * CameraTrack: one camera for a cad-motion scene, from three sources in order:
 *   1. the rig's free camera while he is framing (tools/camera-rig sets it),
 *   2. the keys saved in assets/camera.json (a Hermite curve through every key),
 *   3. the scene's own built-in move.
 *
 * A camera is { pos: [x,y,z], look: [x,y,z], lensMm, aperture, focus, autoFocus }.
 * Everything is a pure function of film time t, so any frame can be drawn out of order.
 */
(function () {
  "use strict";

  const num = (v) => typeof v === "number" && isFinite(v);
  const vec = (v) => Array.isArray(v) && v.length === 3 && v.every(num);

  // Only well-formed keys survive; no keys means "use the built-in move".
  function validDoc(doc) {
    if (!doc || !Array.isArray(doc.keys) || doc.keys.length === 0) return null;
    const keys = doc.keys
      .filter((k) => k && num(k.t) && vec(k.pos) && vec(k.look) && num(k.lensMm) && num(k.aperture))
      .map((k) => ({ t: k.t, pos: k.pos.slice(), look: k.look.slice(), lensMm: k.lensMm, aperture: k.aperture, focus: num(k.focus) ? k.focus : 60 }))
      .sort((a, b) => a.t - b.t);
    if (keys.length === 0) return null;
    // restAtEnds is the older single switch for both ends.
    return { keys, autoFocus: doc.autoFocus !== false, easeStart: !!doc.easeStart || !!doc.restAtEnds, easeEnd: !!doc.easeEnd || !!doc.restAtEnds };
  }

  // One value along the keys: a cubic through every key, so the move has no corners.
  function track(doc, t, get) {
    const keys = doc.keys;
    const n = keys.length;
    if (n === 1 || t <= keys[0].t) return get(keys[0]);
    if (t >= keys[n - 1].t) return get(keys[n - 1]);
    let i = 0;
    while (i < n - 2 && t > keys[i + 1].t) i++;
    const a = keys[i];
    const b = keys[i + 1];
    const dt = b.t - a.t;
    const u = (t - a.t) / dt;
    const slope = (k) => {
      // An eased end leaves or arrives at rest: the curve's slope there is zero.
      if (k === 0) return doc.easeStart ? 0 : (get(keys[1]) - get(keys[0])) / (keys[1].t - keys[0].t);
      if (k === n - 1) return doc.easeEnd ? 0 : (get(keys[n - 1]) - get(keys[n - 2])) / (keys[n - 1].t - keys[n - 2].t);
      return (get(keys[k + 1]) - get(keys[k - 1])) / (keys[k + 1].t - keys[k - 1].t);
    };
    const u2 = u * u;
    const u3 = u2 * u;
    return (2 * u3 - 3 * u2 + 1) * get(a) + (u3 - 2 * u2 + u) * dt * slope(i) + (-2 * u3 + 3 * u2) * get(b) + (u3 - u2) * dt * slope(i + 1);
  }

  const lensToFov = (sensorMm, mm) => (2 * Math.atan(sensorMm / 2 / mm) * 180) / Math.PI;
  const fovToLens = (sensorMm, deg) => sensorMm / 2 / Math.tan((deg * Math.PI) / 360);

  /*
   * create({ sensorMm, builtIn(t) -> camera, autoFocus(t, pos, look) -> distance })
   * returns { load(json), at(t), apply(threeCamera, t), rig }.
   * `rig` is the set of hooks tools/camera-rig/index.html drives; the film never calls them.
   */
  function create(opts) {
    const sensorMm = opts.sensorMm || 13.9;
    const builtIn = opts.builtIn;
    const autoFocus = opts.autoFocus || ((t, p, l) => Math.hypot(l[0] - p[0], l[1] - p[1], l[2] - p[2]));
    let doc = null;
    let free = null;

    function keyed(t) {
      const pos = [0, 1, 2].map((i) => track(doc, t, (k) => k.pos[i]));
      const look = [0, 1, 2].map((i) => track(doc, t, (k) => k.look[i]));
      return {
        pos,
        look,
        lensMm: Math.max(8, track(doc, t, (k) => k.lensMm)),
        aperture: Math.max(0, track(doc, t, (k) => k.aperture)),
        focus: doc.autoFocus ? autoFocus(t, pos, look) : Math.max(1, track(doc, t, (k) => k.focus)),
        autoFocus: doc.autoFocus,
      };
    }
    const pathCamera = (t) => (doc ? keyed(t) : builtIn(t));

    function at(t) {
      if (!free) return pathCamera(t);
      return {
        pos: free.pos,
        look: free.look,
        lensMm: free.lensMm,
        aperture: free.aperture,
        focus: free.autoFocus ? autoFocus(t, free.pos, free.look) : free.focus,
        autoFocus: !!free.autoFocus,
      };
    }

    function apply(camera, t) {
      const c = at(t);
      camera.position.set(c.pos[0], c.pos[1], c.pos[2]);
      camera.lookAt(c.look[0], c.look[1], c.look[2]);
      const fov = lensToFov(sensorMm, c.lensMm);
      if (Math.abs(camera.fov - fov) > 1e-7) {
        camera.fov = fov;
        camera.updateProjectionMatrix();
      }
      camera.updateMatrixWorld(true);
      return c;
    }

    return {
      load(json) {
        doc = validDoc(json);
      },
      at,
      apply,
      rig: {
        setKeys(d) {
          doc = validDoc(d);
        },
        setFree(c) {
          free = c || null;
        },
        pathCamera,
        builtInCamera: builtIn,
        autoFocus,
      },
    };
  }

  window.CameraTrack = { validDoc, track, lensToFov, fovToLens, create };
})();
