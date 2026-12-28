/*
 * PhysicsBake: plays back a rigid-body bake written by blender/simulate.py.
 *
 * A bake is JSON: centimetres, JS axes (Y up), time in seconds since the release.
 *   { segments: [{ start, fps, offset, count }], bodies: [{ name, model, part, static, frames }] }
 * frames holds, per stored frame, px, py, pz, qx, qy, qz, qw: the pose of the body's
 * bounding-box centre. Draw each body from the same part with fromCad() then centre(),
 * exactly as simulate.py builds it, and the poses line up vertex for vertex.
 */
(function () {
  "use strict";

  const { THREE } = window.CF3D;

  // A text-to-cad part's raw mesh data (millimetres, +Z up) to scene units (cm, +Y up).
  function fromCad(geometry) {
    geometry.rotateX(-Math.PI / 2);
    geometry.scale(0.1, 0.1, 0.1);
    return geometry;
  }

  // Move the geometry so its bounding-box centre is the origin; returns where the centre was.
  function centre(geometry) {
    geometry.computeBoundingBox();
    const c = new THREE.Vector3();
    geometry.boundingBox.getCenter(c);
    geometry.translate(-c.x, -c.y, -c.z);
    return c;
  }

  function attach(doc) {
    if (!doc || !Array.isArray(doc.bodies) || !Array.isArray(doc.segments) || !doc.segments.length) {
      throw new Error("not a simulate.py bake (no bodies or segments)");
    }
    const segments = doc.segments;
    const last = segments[segments.length - 1];
    const length = last.start + (last.count - 1) / last.fps; // seconds after the release
    const qa = new THREE.Quaternion();
    const qb = new THREE.Quaternion();
    const va = new THREE.Vector3();
    const vb = new THREE.Vector3();

    // Body i's pose tau seconds after the release. Before the release it holds its first
    // stored pose (settled); after the end of the bake it holds its last.
    function pose(i, tau, outPos, outQuat) {
      const f = doc.bodies[i].frames;
      if (doc.bodies[i].static || f.length <= 7) {
        outPos.set(f[0], f[1], f[2]);
        outQuat.set(f[3], f[4], f[5], f[6]);
        return;
      }
      tau = Math.max(0, tau);
      let seg = last;
      for (const sg of segments) {
        if (tau <= sg.start + (sg.count - 1) / sg.fps) {
          seg = sg;
          break;
        }
      }
      const x = Math.max(0, Math.min(seg.count - 1, (tau - seg.start) * seg.fps));
      const k = Math.max(0, Math.min(seg.count - 2, Math.floor(x)));
      const u = Math.min(1, x - k);
      const a = (seg.offset + k) * 7;
      const b = a + 7;
      va.set(f[a], f[a + 1], f[a + 2]);
      vb.set(f[b], f[b + 1], f[b + 2]);
      outPos.lerpVectors(va, vb, u);
      qa.set(f[a + 3], f[a + 4], f[a + 5], f[a + 6]);
      qb.set(f[b + 3], f[b + 4], f[b + 5], f[b + 6]);
      outQuat.slerpQuaternions(qa, qb, u);
    }

    return { bodies: doc.bodies, length, pose };
  }

  window.PhysicsBake = { fromCad, centre, attach };
})();
