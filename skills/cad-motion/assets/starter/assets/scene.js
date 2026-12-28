/*
 * __NAME__: starter scene.
 *
 * One object under a warm key light and a cool edge light, drawn into a wide-range picture,
 * then one last pass for tone, vignette and grain. Replace the placeholder solid by setting
 * CFG.model to a GLB from text-to-cad (and CFG.part to the node to use).
 *
 * Camera: CameraTrack (assets/camera-track.js) plays the keys in assets/camera.json when
 * there are any, else the built-in push-in below. tools/camera-rig drives the same hooks.
 * Physics: set CFG.physics to a bake from blender/simulate.py and every body in it is drawn
 * from its own GLB part and posed from the bake; the single object is left out.
 *
 * Units are centimetres, +Y up. Every frame is a pure function of film time t.
 */
(function () {
  "use strict";

  const { THREE, GLTFLoader } = window.CF3D;

  const DEFAULTS = { finish: "marble", turn: 40 };

  const CFG = {
    width: 1920,
    height: 1080,
    duration: __DURATION__,
    model: null, // e.g. "assets/models/chess_set.glb"
    part: null, // node name inside the GLB, e.g. "rook"; null takes the first mesh
    // camera
    fov: 24, // vertical, degrees, for the built-in move
    sensorMm: 13.9, // sensor height the 16:9 frame covers, for reading the lens in mm
    dof: false, // the starter has no depth-of-field pass; keys still carry focus and aperture
    aperture: 0,
    camera: "assets/camera.json", // keys written by tools/camera-rig; empty keys = built-in move
    // physics
    physics: null, // e.g. "assets/physics/bake-01.json"
    releaseAt: 1.0, // film second the bake's release lands on
    slowmo: 1.0, // bake seconds per film second (0.25 = four times slower)
    exposure: 1.0,
    grain: 0.03,
  };

  const lerp = (a, b, u) => a + (b - a) * u;
  const smooth = (a, b, v) => {
    const u = Math.max(0, Math.min(1, (v - a) / (b - a)));
    return u * u * (3 - 2 * u);
  };

  const VERT = /* glsl */ `
    varying vec2 vUv;
    void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }
  `;
  const FINAL_FRAG = /* glsl */ `
    precision highp float;
    varying vec2 vUv;
    uniform sampler2D tColor;
    uniform float uExposure, uGrain, uFrame, uFade;
    float hash(vec2 p) {
      vec3 p3 = fract(vec3(p.xyx) * 0.1031);
      p3 += dot(p3, p3.yzx + 33.33);
      return fract((p3.x + p3.y) * p3.z);
    }
    vec3 aces(vec3 x) {
      return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
    }
    void main() {
      vec3 c = aces(texture2D(tColor, vUv).rgb * uExposure) * uFade;
      c *= mix(0.6, 1.0, smoothstep(0.9, 0.3, length(vUv - 0.5)));
      c = pow(c, vec3(1.0 / 2.2));
      c += (hash(gl_FragCoord.xy + uFrame * 17.13) - 0.5) * uGrain;
      gl_FragColor = vec4(c, 1.0);
    }
  `;

  const fetchJson = (url) =>
    url
      ? fetch(url)
          .then((r) => (r.ok ? r.json() : null))
          .catch(() => null)
      : Promise.resolve(null);

  // A part's raw mesh from a GLB: the whole name in any case (shard_05 is shard_05); a name with no digits also
  // matches by letters alone. Node transforms ignored.
  function findPart(gltf, part, url) {
    const meshes = [];
    gltf.scene.traverse((o) => o.isMesh && meshes.push(o));
    let found = meshes[0];
    if (part) {
      const want = String(part).toLowerCase();
      const letters = (s) => String(s).replace(/[^a-z]/gi, "").toLowerCase();
      found = meshes.find((o) => (o.name || "").toLowerCase() === want);
      if (!found && !/\d/.test(want)) found = meshes.find((o) => letters(o.name || "") === letters(want));
    }
    const src = found ? found.geometry : null;
    if (!src) throw new Error(url + " has no part named " + part);
    return src.clone();
  }

  function mount(canvas, vars) {
    // A setting that was not supplied keeps its default. (vars.rig is set by the camera rig.)
    const opt = Object.assign({}, DEFAULTS);
    for (const k of Object.keys(vars || {})) {
      if (vars[k] !== undefined && vars[k] !== null && vars[k] !== "") opt[k] = vars[k];
    }
    const W = CFG.width;
    const H = CFG.height;

    const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: "high-performance", preserveDrawingBuffer: true });
    renderer.setPixelRatio(1);
    renderer.setSize(W, H, false);
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.setClearColor(0x000000, 1);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(CFG.fov, W / H, 1, 3000);

    const material =
      opt.finish === "ink"
        ? new THREE.MeshPhysicalMaterial({ color: 0x14181a, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.15 })
        : new THREE.MeshPhysicalMaterial({ color: 0xd9d5cc, roughness: 0.38, clearcoat: 0.25, clearcoatRoughness: 0.4 });

    const floor = new THREE.Mesh(new THREE.CircleGeometry(300, 64), new THREE.MeshStandardMaterial({ color: 0x090909, roughness: 0.9 }));
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);

    const key = new THREE.SpotLight(new THREE.Color().setRGB(1.0, 0.9, 0.76), 1400, 0, 0.5, 0.8, 2);
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    key.shadow.bias = -0.0006;
    key.target.position.set(0, 3, 0);
    scene.add(key, key.target);
    const rim = new THREE.DirectionalLight(new THREE.Color().setRGB(0.5, 0.7, 1.0), 0.35);
    rim.position.set(14, 10, -16);
    scene.add(rim);

    const rtScene = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4, depthBuffer: true });
    const quadScene = new THREE.Scene();
    const quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const finalMat = new THREE.ShaderMaterial({
      vertexShader: VERT,
      fragmentShader: FINAL_FRAG,
      depthTest: false,
      depthWrite: false,
      uniforms: {
        tColor: { value: rtScene.texture },
        uExposure: { value: CFG.exposure },
        uGrain: { value: CFG.grain },
        uFrame: { value: 0 },
        uFade: { value: 1 },
      },
    });
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), finalMat);
    quad.frustumCulled = false;
    quadScene.add(quad);

    // -- camera ---------------------------------------------------------------------------
    const subject = new THREE.Vector3(0, 2.5, 0); // what auto focus holds; updated once the object is in
    const lensMm = window.CameraTrack.fovToLens(CFG.sensorMm, CFG.fov);
    function builtIn(t) {
      const d = lerp(27, 24, smooth(0, 1, t / CFG.duration)); // a slow push in
      const pos = [0, 4.6, d];
      const look = [0, 2.5, 0];
      return { pos, look, lensMm, aperture: CFG.aperture, focus: autoFocus(t, pos, look), autoFocus: true };
    }
    function autoFocus(t, p, l) {
      const dx = l[0] - p[0];
      const dy = l[1] - p[1];
      const dz = l[2] - p[2];
      const dl = Math.hypot(dx, dy, dz) || 1;
      return Math.max(1, ((subject.x - p[0]) * dx + (subject.y - p[1]) * dy + (subject.z - p[2]) * dz) / dl);
    }
    const cam = window.CameraTrack.create({ sensorMm: CFG.sensorMm, builtIn, autoFocus });

    // -- objects ----------------------------------------------------------------------------
    let figure = null;
    let bake = null;
    const bodies = []; // { mesh } in bake order
    const bPos = new THREE.Vector3();
    const bQuat = new THREE.Quaternion();

    function update(t) {
      const u = t / CFG.duration;
      const turn = (Number(opt.turn) || 0) * (Math.PI / 180);
      if (figure) figure.rotation.y = lerp(-turn / 2, turn / 2, smooth(0, 1, u));
      if (bake) {
        const tau = (t - CFG.releaseAt) * CFG.slowmo;
        bodies.forEach((b, i) => {
          bake.pose(i, tau, bPos, bQuat);
          b.mesh.position.copy(bPos);
          b.mesh.quaternion.copy(bQuat);
        });
      }
      const a = lerp(-1.2, 0.9, smooth(0, 1, u)); // the key travels: the shading moves
      key.position.set(Math.sin(a) * 22, 15, Math.cos(a) * 22);
      cam.apply(camera, t);
      finalMat.uniforms.uFrame.value = Math.round(t * 60);
      finalMat.uniforms.uFade.value = smooth(0, 0.35, t);
    }
    function draw(t) {
      update(t);
      renderer.setRenderTarget(rtScene);
      renderer.render(scene, camera);
      renderer.setRenderTarget(null);
      renderer.render(quadScene, quadCam);
    }

    let ready = false;
    let lastT = null;
    let wanted = 0;
    function renderAt(t) {
      t = Math.max(0, Math.min(CFG.duration, t));
      wanted = t;
      if (!ready) return;
      if (lastT !== null && Math.abs(lastT - t) < 1e-6) return;
      lastT = t;
      draw(t);
    }

    const loader = new GLTFLoader();
    const glbs = {};
    const loadGlb = (url) => (glbs[url] = glbs[url] || new Promise((resolve, reject) => loader.load(url, resolve, undefined, reject)));

    // One object, or every body of a physics bake.
    function buildFigure() {
      const geometry = CFG.model
        ? loadGlb(CFG.model).then((gltf) => window.PhysicsBake.fromCad(findPart(gltf, CFG.part, CFG.model)))
        : Promise.resolve(new THREE.TorusKnotGeometry(1.6, 0.55, 220, 32));
      return geometry.then((g) => {
        g.computeBoundingBox();
        g.translate(0, -g.boundingBox.min.y, 0); // stand it on the floor
        subject.set(0, (g.boundingBox.max.y - g.boundingBox.min.y) / 2, 0);
        figure = new THREE.Mesh(g, material);
        figure.castShadow = true;
        figure.receiveShadow = true;
        scene.add(figure);
      });
    }
    function buildBodies(doc) {
      bake = window.PhysicsBake.attach(doc);
      return Promise.all(
        bake.bodies.map((b) =>
          loadGlb(b.model).then((gltf) => {
            const g = window.PhysicsBake.fromCad(findPart(gltf, b.part, b.model));
            window.PhysicsBake.centre(g); // the bake poses the bounding-box centre
            const mesh = new THREE.Mesh(g, material);
            mesh.castShadow = true;
            mesh.receiveShadow = true;
            scene.add(mesh);
            return { mesh };
          }),
        ),
      ).then((list) => {
        bodies.push(...list);
        // Auto focus holds the first moving body where it ends up.
        const i = Math.max(0, bake.bodies.findIndex((b) => !b.static));
        bake.pose(i, 1e9, bPos, bQuat);
        subject.copy(bPos);
      });
    }

    const built = Promise.all([fetchJson(CFG.camera), fetchJson(CFG.physics)])
      .then(([move, doc]) => {
        cam.load(move);
        if (CFG.physics && !doc) throw new Error("no bake at " + CFG.physics);
        return doc ? buildBodies(doc) : buildFigure();
      })
      .then(() => {
        update(0);
        return renderer.compileAsync(scene, camera);
      })
      .then(() => {
        ready = true;
        draw(wanted);
        lastT = wanted;
      });
    built.catch((err) => console.error("[scene] build failed:", err));

    // Hooks for tools/camera-rig. The film itself never calls these.
    const rig = Object.assign({}, cam.rig, {
      redraw() {
        if (!ready) return;
        lastT = wanted;
        draw(wanted);
      },
    });

    return { renderAt, ready: built, config: CFG, options: opt, rig };
  }

  window.Scene = { mount, CFG, DEFAULTS };
})();
