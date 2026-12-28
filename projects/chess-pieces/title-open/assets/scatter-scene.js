/*
 * Chess scatter: a deterministic Three.js scene for HyperFrames.
 *
 * Version 5. A glass ball drops onto the board and shatters. From the moment it breaks,
 * every shard and every piece moves as Blender's rigid-body simulation moved it
 * (blender/simulate.py, baked to assets/physics.json). Every frame is a pure function of
 * film time t (seconds): the ball and the pieces follow closed-form ballistic paths, time
 * ramps from a fast drop into x40 slow motion across the hit, the camera rides a dolly
 * track, and the post chain
 * (depth of field, bloom, anamorphic streak, grade, grain) is seeded by the frame.
 * Nothing reads a clock and nothing carries state from one frame to the next.
 *
 * Units are centimetres. The meshes come from cad/src/chess_set.py and
 * cad/src/glass_shards.py (text-to-cad), exported to assets/models/.
 *
 * Tune the look in CFG below.
 */
(function () {
  "use strict";

  const { THREE, GLTFLoader, RectAreaLightUniformsLib } = window.CF3D;

  const CFG = {
    width: 1920,
    height: 1080,
    duration: 9.5,

    // --- slow motion -----------------------------------------------------------
    slowmo: 0.025, // real seconds per film second: x40, about 1200 fps played at 30
    hitAt: 0.75, // film seconds: the ball lands
    rateIn: 0.12, // real seconds per film second while the ball falls, about x8 slow
    rampFrom: 0.45, // the ramp into full slow motion straddles the hit
    rampTo: 0.95,
    outFrom: 5.4, // after the title lands, time ramps back out of slow motion
    outTo: 6.6,
    rateOut: 0.6, // real seconds per film second at the end: everything comes down and lands
    shardSpeed: [210, 470], // cm/s: how fast the shards cross the board
    heroShardSpeed: 300, // the shard that takes the king: sets when he goes
    grit: 110, // glints of glass dust
    impact: [-8.25, 8.25], // x, z of the hit: the centre of an empty square
    gravity: 981,

    // --- the glass ball ----------------------------------------------------------
    ballRadius: 2.8, // cm, about one square across
    ballIn: [55, -400, -35], // cm/s at the moment it lands

    seed: 20261110,
    pieces: 24,
    lensClearance: 38, // cm: no piece flies closer to the lens than this
    physics: "assets/physics/bake-04.json", // Blender's bake; set to null for the aimed flights of v4

    // --- camera: a dolly track, left to right, pushing in ------------------------
    fov: 24, // vertical field of view: about a 33 mm on Super 35
    sensorMm: 13.9, // sensor height the 16:9 frame covers, for reading the lens in mm
    camFrom: [-17, 10.6, 75],
    camTo: [10.5, 9.4, 60],
    lookFrom: [-8, 8.6, 0],
    lookTo: [-2.2, 9.6, -3],

    // --- lens ---------------------------------------------------------------------
    aperture: 4200, // circle of confusion, px = aperture * |1/focus - 1/depth|
    maxCoc: 30,
    rackFrom: 2.6, // the focus pull from the ball to the king, in film seconds
    rackTo: 4.2,

    // --- practicals: every light is in the shot -------------------------------------
    teal: [0.16, 0.74, 0.86], // the tube, linear RGB
    amber: [1.0, 0.42, 0.06], // the window
    tubePos: [21.5, 21, -25],
    tubeLean: 0.3, // radians, top leaning to the left
    tubeLength: 74,
    windowPos: [5, 15.5, -140],
    windowSize: [17, 25],
    keyIntensity: 13000, // tube: shadow-casting key
    tubeAreaIntensity: 15, // tube: the long highlight on lacquer
    windowIntensity: 11, // window: warm rim
    fill: 0.4, // hemisphere fill, about a twelfth of the key on the shadow side

    exposure: 0.9,
    bloom: 0.4,
    streak: 0.2,
    grain: 0.05,
  };

  // ---- small helpers ----------------------------------------------------------------

  function mulberry32(a) {
    return function () {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let x = Math.imul(a ^ (a >>> 15), 1 | a);
      x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x;
      return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
    };
  }
  const clamp01 = (v) => Math.max(0, Math.min(1, v));
  const lerp = (a, b, u) => a + (b - a) * u;
  const smooth = (a, b, v) => {
    const u = clamp01((v - a) / (b - a));
    return u * u * (3 - 2 * u);
  };
  const v3 = (a) => new THREE.Vector3(a[0], a[1], a[2]);

  // Dolly: constant speed on the track once it is rolling, still moving at the out point.
  function dollyEase(t) {
    const u = clamp01((t + 0.5) / (CFG.duration + 1.2));
    return u * u * (3 - 2 * u) * 0.35 + u * 0.65;
  }

  // Time: film seconds to real seconds since the hit (negative while the ball falls).
  // The rate eases from rateIn to slowmo across the hit and out to rateOut at the end; the
  // integral is tabulated once.
  const TAU = (function () {
    const n = Math.round(CFG.duration * 480);
    const dt = CFG.duration / n;
    const rate = (t) =>
      CFG.slowmo +
      (CFG.rateIn - CFG.slowmo) * (1 - smooth(CFG.rampFrom, CFG.rampTo, t)) +
      (CFG.rateOut - CFG.slowmo) * smooth(CFG.outFrom, CFG.outTo, t);
    const acc = new Float64Array(n + 1);
    for (let i = 0; i < n; i++) acc[i + 1] = acc[i] + 0.5 * (rate(i * dt) + rate((i + 1) * dt)) * dt;
    const read = (t) => {
      const x = clamp01(t / CFG.duration) * n;
      const i = Math.min(n - 1, Math.floor(x));
      return acc[i] + (acc[i + 1] - acc[i]) * (x - i);
    };
    const atHit = read(CFG.hitAt);
    return (t) => read(t) - atHit;
  })();

  // The ball: one parabola in.
  function ballAt(tau) {
    const t = Math.min(tau, 0); // it does not come back up: at tau = 0 it breaks
    const v = CFG.ballIn;
    return [
      CFG.impact[0] + v[0] * t,
      CFG.ballRadius + v[1] * t - 0.5 * CFG.gravity * t * t,
      CFG.impact[1] + v[2] * t,
    ];
  }

  // The tube is dark until the ball lands. The hit strikes it: a flash, two false
  // starts, then it holds.
  function tubeLevel(t) {
    const s = t - CFG.hitAt;
    if (s < 0) return 0;
    if (s < 0.07) return 1;
    if (s < 0.22) return 0;
    if (s < 0.29) return 0.75;
    if (s < 0.4) return 0.1;
    const u = clamp01((s - 0.4) / 0.6);
    return 0.55 + 0.45 * (1 - Math.pow(1 - u, 3));
  }

  // ---- shaders ------------------------------------------------------------------------

  const VERT = /* glsl */ `
    varying vec2 vUv;
    void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }
  `;

  const DOF_FRAG = /* glsl */ `
    precision highp float;
    varying vec2 vUv;
    uniform sampler2D tColor;
    uniform sampler2D tDepth;
    uniform vec2 uPx;
    uniform float uNear, uFar, uFocus, uAperture, uFrame;
    const float MAX_COC = ${CFG.maxCoc.toFixed(1)};
    const float RAD = 1.0;
    float hash(vec2 p) {
      vec3 p3 = fract(vec3(p.xyx) * 0.1031);
      p3 += dot(p3, p3.yzx + 33.33);
      return fract((p3.x + p3.y) * p3.z);
    }
    vec3 tap(vec2 uv) { return min(texture2D(tColor, uv).rgb, vec3(7.0)); }
    float dist(float d) { return (uNear * uFar) / (uFar - d * (uFar - uNear)); }
    float coc(float z) { return clamp(abs(1.0 / uFocus - 1.0 / z) * uAperture, 0.0, MAX_COC); }
    void main() {
      float cz = dist(texture2D(tDepth, vUv).x);
      float cs = coc(cz);
      vec3 col = tap(vUv);
      float tot = 1.0;
      float radius = RAD;
      float spin = hash(gl_FragCoord.xy + uFrame * 3.17) * 6.2831853;
      for (float ang = spin; radius < MAX_COC; ang += 2.39996323) {
        vec2 tc = vUv + vec2(cos(ang), sin(ang)) * uPx * radius;
        vec3 sc = tap(tc);
        float sz = dist(texture2D(tDepth, tc).x);
        float ss = coc(sz);
        if (sz > cz) ss = clamp(ss, 0.0, cs * 2.0);
        float m = smoothstep(radius - 0.5, radius + 0.5, ss);
        col += mix(col / tot, sc, m);
        tot += 1.0;
        radius += RAD / radius;
      }
      gl_FragColor = vec4(col / tot, 1.0);
    }
  `;

  const DOWN_FRAG = /* glsl */ `
    precision highp float;
    varying vec2 vUv;
    uniform sampler2D tColor;
    uniform vec2 uPx;
    uniform float uThreshold;
    vec3 pick(vec2 o) {
      vec3 c = min(texture2D(tColor, vUv + o * uPx).rgb, vec3(24.0));
      float l = max(c.r, max(c.g, c.b));
      return c * smoothstep(uThreshold, uThreshold + 0.6, l);
    }
    void main() {
      vec3 c = pick(vec2(-1.0, -1.0)) + pick(vec2(1.0, -1.0)) + pick(vec2(-1.0, 1.0)) + pick(vec2(1.0, 1.0));
      gl_FragColor = vec4(c * 0.25, 1.0);
    }
  `;

  const BLUR_FRAG = /* glsl */ `
    precision highp float;
    varying vec2 vUv;
    uniform sampler2D tColor;
    uniform vec2 uStep;
    void main() {
      vec3 c = texture2D(tColor, vUv).rgb * 0.227027;
      c += (texture2D(tColor, vUv + uStep * 1.0).rgb + texture2D(tColor, vUv - uStep * 1.0).rgb) * 0.1945946;
      c += (texture2D(tColor, vUv + uStep * 2.0).rgb + texture2D(tColor, vUv - uStep * 2.0).rgb) * 0.1216216;
      c += (texture2D(tColor, vUv + uStep * 3.0).rgb + texture2D(tColor, vUv - uStep * 3.0).rgb) * 0.054054;
      c += (texture2D(tColor, vUv + uStep * 4.0).rgb + texture2D(tColor, vUv - uStep * 4.0).rgb) * 0.016216;
      gl_FragColor = vec4(c, 1.0);
    }
  `;

  const FINAL_FRAG = /* glsl */ `
    precision highp float;
    varying vec2 vUv;
    uniform sampler2D tColor, tB1, tB2, tB3, tStreak;
    uniform float uExposure, uBloom, uStreak, uGrain, uFrame, uFade;
    uniform vec2 uRes;
    float hash(vec2 p) {
      vec3 p3 = fract(vec3(p.xyx) * 0.1031);
      p3 += dot(p3, p3.yzx + 33.33);
      return fract((p3.x + p3.y) * p3.z);
    }
    vec3 aces(vec3 x) {
      return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
    }
    void main() {
      vec3 c = texture2D(tColor, vUv).rgb;
      vec3 bloom = texture2D(tB1, vUv).rgb * 0.5 + texture2D(tB2, vUv).rgb * 0.32 + texture2D(tB3, vUv).rgb * 0.18;
      vec3 streak = texture2D(tStreak, vUv).rgb;
      c += bloom * uBloom + streak * uStreak;
      c *= uExposure * uFade;

      // lens falloff
      vec2 q = vUv - 0.5;
      q.x *= 1.15;
      c *= mix(0.42, 1.0, smoothstep(0.86, 0.22, length(q)));

      c = aces(c);

      // print: cool the shadows a touch, keep the practicals saturated
      float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
      c = mix(c, c * vec3(0.9, 1.02, 1.06), (1.0 - l) * 0.55);
      c = mix(vec3(l), c, 1.06);
      c = pow(max(c, 0.0), vec3(1.0 / 2.2));

      // grain: two sizes, heavier in the mids and shadows, new every frame
      vec2 p = gl_FragCoord.xy;
      float g1 = hash(p + uFrame * 17.13) - 0.5;
      float g2 = hash(floor(p * 0.5) + uFrame * 9.71 + 311.0) - 0.5;
      float g = g1 * 0.65 + g2 * 0.55;
      c += g * uGrain * (1.0 - 0.55 * l) * uFade;

      gl_FragColor = vec4(c, 1.0);
    }
  `;

  // ---- build --------------------------------------------------------------------------

  function mount(canvas, options) {
    options = options || {};
    const W = CFG.width;
    const H = CFG.height;

    const renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: false,
      alpha: false,
      powerPreference: "high-performance",
      preserveDrawingBuffer: true,
    });
    renderer.setPixelRatio(1);
    renderer.setSize(W, H, false);
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.setClearColor(0x000000, 1);
    RectAreaLightUniformsLib.init();

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x000000);
    scene.fog = new THREE.FogExp2(new THREE.Color().setRGB(0.001, 0.004, 0.005), 0.0032);

    const camera = new THREE.PerspectiveCamera(CFG.fov, W / H, 6, 520);

    const teal = new THREE.Color().setRGB(CFG.teal[0], CFG.teal[1], CFG.teal[2]);
    const amber = new THREE.Color().setRGB(CFG.amber[0], CFG.amber[1], CFG.amber[2]);

    // -- set: table, board, back wall ---------------------------------------------------
    const table = new THREE.Mesh(
      new THREE.PlaneGeometry(700, 700),
      new THREE.MeshStandardMaterial({ color: 0x060708, roughness: 0.5, metalness: 0 }),
    );
    table.rotation.x = -Math.PI / 2;
    table.position.y = -1.3;
    table.receiveShadow = true;
    scene.add(table);

    const plinth = new THREE.Mesh(
      new THREE.BoxGeometry(48.4, 1.1, 48.4),
      new THREE.MeshStandardMaterial({ color: 0x050607, roughness: 0.3 }),
    );
    plinth.position.y = -0.75;
    plinth.receiveShadow = true;
    plinth.castShadow = true;
    scene.add(plinth);

    const SQ = 5.5;
    const squareGeo = new THREE.BoxGeometry(SQ - 0.07, 0.4, SQ - 0.07);
    const lightSq = new THREE.InstancedMesh(
      squareGeo,
      new THREE.MeshStandardMaterial({ color: 0x6c6a64, roughness: 0.32 }),
      32,
    );
    const darkSq = new THREE.InstancedMesh(
      squareGeo,
      new THREE.MeshStandardMaterial({ color: 0x0a0c0d, roughness: 0.13 }),
      32,
    );
    {
      const m = new THREE.Matrix4();
      let li = 0;
      let di = 0;
      for (let i = 0; i < 8; i++) {
        for (let j = 0; j < 8; j++) {
          m.makeTranslation((i - 3.5) * SQ, -0.2, (j - 3.5) * SQ);
          if ((i + j) % 2 === 0) darkSq.setMatrixAt(di++, m);
          else lightSq.setMatrixAt(li++, m);
        }
      }
    }
    lightSq.receiveShadow = true;
    darkSq.receiveShadow = true;
    scene.add(lightSq, darkSq);

    const wall = new THREE.Mesh(
      new THREE.PlaneGeometry(900, 400),
      new THREE.MeshStandardMaterial({ color: 0x0c0e0f, roughness: 0.95 }),
    );
    wall.position.set(0, 120, -146);
    scene.add(wall);

    // -- practical one: the teal tube ---------------------------------------------------
    const tubeMat = new THREE.MeshBasicMaterial({ color: 0x000000, fog: false });
    const tube = new THREE.Mesh(new THREE.CylinderGeometry(0.85, 0.85, CFG.tubeLength, 20, 1), tubeMat);
    tube.position.copy(v3(CFG.tubePos));
    tube.rotation.z = CFG.tubeLean;
    scene.add(tube);

    const boardAim = new THREE.Vector3(-4, 5, 4);

    const tubeArea = new THREE.RectAreaLight(teal, 0, 2.2, CFG.tubeLength);
    tubeArea.position.copy(tube.position);
    tubeArea.lookAt(boardAim);
    tubeArea.rotateZ(CFG.tubeLean);
    scene.add(tubeArea);

    const key = new THREE.SpotLight(teal, 0, 0, 0.62, 1, 2);
    key.position.copy(tube.position).add(new THREE.Vector3(0, 6, 0));
    key.target.position.copy(boardAim);
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    key.shadow.camera.near = 10;
    key.shadow.camera.far = 140;
    key.shadow.bias = -0.0006;
    key.shadow.normalBias = 0.04;
    scene.add(key, key.target);

    // -- practical two: the amber window --------------------------------------------------
    const winCanvas = document.createElement("canvas");
    winCanvas.width = 256;
    winCanvas.height = 384;
    {
      const g = winCanvas.getContext("2d");
      const base = g.createLinearGradient(0, 0, 0, 384);
      base.addColorStop(0, "#e7a03a");
      base.addColorStop(0.55, "#d98a2b");
      base.addColorStop(1, "#a85a16");
      g.fillStyle = base;
      g.fillRect(0, 0, 256, 384);
      // curtain folds
      for (let x = 0; x < 256; x++) {
        const fold = 0.5 + 0.5 * Math.sin(x * 0.19) * Math.sin(x * 0.043 + 1.3);
        g.fillStyle = "rgba(60,20,0," + (0.42 * fold).toFixed(3) + ")";
        g.fillRect(x, 0, 1, 384);
      }
      // mullions
      g.fillStyle = "rgba(30,10,0,0.55)";
      g.fillRect(124, 0, 8, 384);
      g.fillRect(0, 150, 256, 7);
    }
    const winTex = new THREE.CanvasTexture(winCanvas);
    winTex.colorSpace = THREE.SRGBColorSpace;
    const winMat = new THREE.MeshBasicMaterial({ map: winTex, fog: false });
    winMat.color.setRGB(1.25, 1.25, 1.25);
    const win = new THREE.Mesh(new THREE.PlaneGeometry(CFG.windowSize[0], CFG.windowSize[1]), winMat);
    win.position.copy(v3(CFG.windowPos));
    scene.add(win);

    const winArea = new THREE.RectAreaLight(amber, CFG.windowIntensity, CFG.windowSize[0], CFG.windowSize[1]);
    winArea.position.copy(win.position).add(new THREE.Vector3(0, 0, 1));
    winArea.lookAt(new THREE.Vector3(0, 6, 0));
    scene.add(winArea);

    // -- fill: a twelfth of the key, cool, from above ---------------------------------------
    const fill = new THREE.HemisphereLight(
      new THREE.Color().setRGB(0.05, 0.16, 0.19),
      new THREE.Color(0x000000),
      0,
    );
    scene.add(fill);

    // -- what the lacquer reflects: the two practicals in a black room ----------------------
    const envScene = new THREE.Scene();
    envScene.background = new THREE.Color(0x000000);
    {
      const t = new THREE.Mesh(
        new THREE.BoxGeometry(3.2, CFG.tubeLength, 3.2),
        new THREE.MeshBasicMaterial({ color: new THREE.Color().setRGB(teal.r * 26, teal.g * 26, teal.b * 26) }),
      );
      t.position.copy(tube.position);
      t.rotation.z = CFG.tubeLean;
      const w = new THREE.Mesh(
        new THREE.PlaneGeometry(CFG.windowSize[0] * 1.4, CFG.windowSize[1] * 1.4),
        new THREE.MeshBasicMaterial({ color: new THREE.Color().setRGB(amber.r * 7, amber.g * 7, amber.b * 7) }),
      );
      w.position.copy(win.position);
      envScene.add(t, w);
    }
    const pmrem = new THREE.PMREMGenerator(renderer);
    const envLit = pmrem.fromScene(envScene, 0.015, 1, 600).texture;
    envScene.children[0].visible = false; // the tube, before it strikes
    const envDark = pmrem.fromScene(envScene, 0.015, 1, 600).texture;
    scene.environment = envDark;
    pmrem.dispose();

    // -- post chain ----------------------------------------------------------------------------
    const depthTex = new THREE.DepthTexture(W, H);
    depthTex.type = THREE.UnsignedIntType;
    const rtMain = new THREE.WebGLRenderTarget(W, H, {
      type: THREE.HalfFloatType,
      samples: 4,
      depthBuffer: true,
      depthTexture: depthTex,
    });
    const mkRT = (w, h) =>
      new THREE.WebGLRenderTarget(w, h, {
        type: THREE.HalfFloatType,
        depthBuffer: false,
        minFilter: THREE.LinearFilter,
        magFilter: THREE.LinearFilter,
      });
    const rtDof = mkRT(W, H);
    const rtHalf = mkRT(W / 2, H / 2);
    const rtQ = mkRT(W / 4, H / 4);
    const rtQ2 = mkRT(W / 4, H / 4);
    const rtE = mkRT(W / 8, H / 8);
    const rtE2 = mkRT(W / 8, H / 8);
    const rtS = mkRT(W / 16, H / 16);
    const rtS2 = mkRT(W / 16, H / 16);
    const rtStreak = mkRT(W / 4, H / 4);
    const rtStreak2 = mkRT(W / 4, H / 4);

    const quadScene = new THREE.Scene();
    const quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
    quad.frustumCulled = false;
    quadScene.add(quad);
    const mat = (frag, uniforms) =>
      new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: frag, uniforms, depthTest: false, depthWrite: false });

    const dofMat = mat(DOF_FRAG, {
      tColor: { value: rtMain.texture },
      tDepth: { value: depthTex },
      uPx: { value: new THREE.Vector2(1 / W, 1 / H) },
      uNear: { value: camera.near },
      uFar: { value: camera.far },
      uFocus: { value: 60 },
      uAperture: { value: CFG.aperture },
      uFrame: { value: 0 },
    });
    const downMat = mat(DOWN_FRAG, {
      tColor: { value: null },
      uPx: { value: new THREE.Vector2() },
      uThreshold: { value: 0 },
    });
    const blurMat = mat(BLUR_FRAG, { tColor: { value: null }, uStep: { value: new THREE.Vector2() } });
    const finalMat = mat(FINAL_FRAG, {
      tColor: { value: rtDof.texture },
      tB1: { value: rtQ.texture },
      tB2: { value: rtE.texture },
      tB3: { value: rtS.texture },
      tStreak: { value: rtStreak.texture },
      uExposure: { value: CFG.exposure },
      uBloom: { value: CFG.bloom },
      uStreak: { value: CFG.streak },
      uGrain: { value: CFG.grain },
      uFrame: { value: 0 },
      uFade: { value: 1 },
      uRes: { value: new THREE.Vector2(W, H) },
    });

    function pass(material, target) {
      quad.material = material;
      renderer.setRenderTarget(target);
      renderer.render(quadScene, quadCam);
    }
    function down(src, dst, threshold) {
      downMat.uniforms.tColor.value = src.texture;
      downMat.uniforms.uPx.value.set(0.5 / src.width, 0.5 / src.height);
      downMat.uniforms.uThreshold.value = threshold;
      pass(downMat, dst);
    }
    function blur(src, dst, sx, sy) {
      blurMat.uniforms.tColor.value = src.texture;
      blurMat.uniforms.uStep.value.set(sx / src.width, sy / src.height);
      pass(blurMat, dst);
    }

    // -- the pieces ---------------------------------------------------------------------------
    const ivory = new THREE.MeshPhysicalMaterial({
      color: 0xd6d2c6,
      roughness: 0.36,
      clearcoat: 0.5,
      clearcoatRoughness: 0.3,
    });
    const ebony = new THREE.MeshPhysicalMaterial({
      color: 0x0b0d0e,
      roughness: 0.2,
      clearcoat: 1,
      clearcoatRoughness: 0.1,
    });

    // Solid glass. The view ray is refracted in and out of the sphere exactly (two
    // surfaces), so the room behind it appears small and upside down, as in a lens ball.
    // What it shows is still a screen-space lookup of the frame behind it: it cannot
    // show anything off screen, and it does not trace light through itself.
    const glass = new THREE.MeshPhysicalMaterial({
      color: 0xffffff,
      roughness: 0.0,
      metalness: 0,
      transmission: 1,
      ior: 1.5,
      thickness: CFG.ballRadius, // read as the sphere's radius by the ray below
      specularIntensity: 1,
      envMapIntensity: 2.2,
    });
    glass.onBeforeCompile = (shader) => {
      const head =
        "vec3 getVolumeTransmissionRay( const in vec3 n, const in vec3 v, const in float thickness, const in float ior, const in mat4 modelMatrix );\n";
      const body = THREE.ShaderChunk.transmission_pars_fragment.replace(
        "vec3 getVolumeTransmissionRay(",
        "vec3 getVolumeTransmissionRayFlat(",
      );
      const sphere = `
        #ifdef USE_TRANSMISSION
        vec3 getVolumeTransmissionRay( const in vec3 n, const in vec3 v, const in float thickness, const in float ior, const in mat4 modelMatrix ) {
          vec3 nn = normalize( n );
          vec3 d1 = normalize( refract( - v, nn, 1.0 / ior ) );
          float chord = 2.0 * thickness * max( dot( d1, - nn ), 0.0 );
          vec3 n2 = normalize( nn + d1 * ( chord / thickness ) );
          vec3 d2 = refract( d1, - n2, ior );
          if ( dot( d2, d2 ) < 1e-6 ) d2 = reflect( d1, - n2 );
          return d1 * chord + normalize( d2 ) * ${(42).toFixed(1)};
        }
        #endif
      `;
      shader.fragmentShader = shader.fragmentShader.replace(
        "#include <transmission_pars_fragment>",
        "#ifdef USE_TRANSMISSION\n" + head + "#endif\n" + body + sphere,
      );
    };
    glass.customProgramCacheKey = () => "cf-glass-sphere";
    const ball = new THREE.Mesh(new THREE.SphereGeometry(CFG.ballRadius, 96, 64), glass);
    ball.castShadow = true;
    scene.add(ball);
    const ballPos = new THREE.Vector3();

    // -- the shards ---------------------------------------------------------------------------
    // The ball, cut into pieces in CAD. At the instant of impact they sit exactly where the
    // ball was; then each flies on its own parabola. One shard is aimed at each chess piece
    // and launches it when it lands; the rest go out and up, over the pieces.
    const shardGlass = new THREE.MeshPhysicalMaterial({
      color: 0xffffff,
      roughness: 0.05,
      metalness: 0,
      transmission: 1,
      ior: 1.5,
      thickness: 1.1,
      attenuationColor: new THREE.Color().setRGB(0.62, 0.93, 0.88), // the green of thick glass
      attenuationDistance: 2.4,
      specularIntensity: 1,
      envMapIntensity: 3.2,
    });
    // Broken glass shows itself by its edges: a thin teal rim that follows the tube's level.
    const shardRim = { value: 0 };
    shardGlass.onBeforeCompile = (shader) => {
      shader.uniforms.uRim = shardRim;
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", "#include <common>\nuniform float uRim;")
        .replace(
          "#include <emissivemap_fragment>",
          `#include <emissivemap_fragment>
          {
            float cfRim = pow(1.0 - abs(dot(normalize(normal), normalize(vViewPosition))), 3.0);
            totalEmissiveRadiance += vec3(0.3, 0.95, 1.0) * cfRim * uRim;
          }`,
        );
    };
    shardGlass.customProgramCacheKey = () => "cf-shard-glass";
    const shards = [];
    const grit = new THREE.InstancedMesh(
      new THREE.TetrahedronGeometry(0.12),
      new THREE.MeshStandardMaterial({ color: 0xf2f6f6, roughness: 0.3, metalness: 0 }), // frosted dust: it shows where the light is
      CFG.grit,
    );
    grit.frustumCulled = false;
    grit.visible = false;
    scene.add(grit);
    const gritData = [];

    function buildShards(file) {
      const centre = new THREE.Vector3();
      file.scene.traverse((o) => {
        if (!o.isMesh) return;
        const geo = o.geometry.clone();
        geo.rotateX(-Math.PI / 2); // CAD is +Z up
        geo.scale(0.1, 0.1, 0.1); // mm to cm
        geo.computeBoundingBox();
        geo.boundingBox.getCenter(centre);
        geo.translate(-centre.x, -centre.y, -centre.z);
        geo.computeBoundingSphere();
        const mesh = new THREE.Mesh(geo, shardGlass);
        mesh.visible = false;
        mesh.matrixAutoUpdate = false;
        scene.add(mesh);
        shards.push({
          mesh,
          off: centre.clone(), // where it sat in the ball
          size: geo.boundingSphere.radius,
          start: new THREE.Vector3(),
          v1: new THREE.Vector3(),
          v2: new THREE.Vector3(),
          hitAt: Infinity,
          hitPos: new THREE.Vector3(),
          axis: new THREE.Vector3(0, 1, 0),
          spin: 0,
          taken: false,
        });
      });
      if (shards.length < 8) throw new Error("glass_shards.glb has too few shards");
    }

    function aimShards(specs, rand) {
      const gr = CFG.gravity;
      const cx = CFG.impact[0];
      const cz = CFG.impact[1];
      const T_END = TAU(CFG.duration);
      for (const sh of shards) {
        sh.start.set(cx + sh.off.x, CFG.ballRadius + sh.off.y, cz + sh.off.z);
        sh.azimuth = Math.atan2(sh.off.z, sh.off.x);
        sh.axis.set(rand() - 0.5, rand() - 0.5, rand() - 0.5).normalize();
        sh.spin = (6 + 26 * rand()) * (rand() < 0.5 ? 1 : -1);
      }

      // Does a shard on this path clear every piece but its target?
      const clears = (sh, ux, uz, speed, vy, reach, target) => {
        for (const o of specs) {
          if (o === target) continue;
          const px = o.x0 - sh.start.x;
          const pz = o.z0 - sh.start.z;
          const along = px * ux + pz * uz;
          if (along <= 0.5 || along >= reach) continue;
          if (Math.abs(px * uz - pz * ux) > 2.4 + sh.size * 0.5) continue;
          const tt = along / speed;
          const y = sh.start.y + vy * tt - 0.5 * gr * tt * tt;
          if (y < o.lp.height + 0.5 + sh.size * 0.4) return false;
        }
        return true;
      };

      // Nearest pieces first: each takes the free shard that faces it most squarely.
      const order = specs.slice().sort(
        (a, b) => Math.hypot(a.x0 - cx, a.z0 - cz) - Math.hypot(b.x0 - cx, b.z0 - cz),
      );
      for (const spec of order) {
        const az = Math.atan2(spec.z0 - cz, spec.x0 - cx);
        let best = null;
        let bestScore = Infinity;
        for (const sh of shards) {
          if (sh.taken) continue;
          let da = Math.abs(sh.azimuth - az);
          if (da > Math.PI) da = 2 * Math.PI - da;
          const score = da - sh.size * 0.15;
          if (score < bestScore) {
            bestScore = score;
            best = sh;
          }
        }
        best.taken = true;
        const px = spec.x0 - best.start.x;
        const pz = spec.z0 - best.start.z;
        const flat = Math.hypot(px, pz);
        const ux = px / flat;
        const uz = pz / flat;
        const reach = Math.max(0.5, flat - 1.3);
        const aimY = Math.min(spec.lp.height * 0.62, spec.lp.height - 0.6);
        const slowest = Math.max(CFG.shardSpeed[0], reach / 0.135); // every piece is hit inside the shot
        let pick = null;
        for (let attempt = 0; attempt < 14; attempt++) {
          const speed = spec.hero
            ? CFG.heroShardSpeed + attempt * 12
            : lerp(slowest, Math.max(slowest, CFG.shardSpeed[1]), rand());
          const tt = reach / speed;
          const vy = (aimY - best.start.y + 0.5 * gr * tt * tt) / tt;
          pick = { speed, tt, vy };
          if (clears(best, ux, uz, speed, vy, reach, spec)) break;
        }
        best.v1.set(ux * pick.speed, pick.vy, uz * pick.speed);
        best.hitAt = pick.tt;
        best.hitPos.set(best.start.x + ux * reach, aimY, best.start.z + uz * reach);
        // It glances off: slower, up and to one side.
        const turn = (rand() < 0.5 ? 1 : -1) * (0.7 + 1.1 * rand());
        const keep = 0.28 + 0.22 * rand();
        best.v2.set(
          (ux * Math.cos(turn) - uz * Math.sin(turn)) * pick.speed * keep,
          50 + 150 * rand(),
          (ux * Math.sin(turn) + uz * Math.cos(turn)) * pick.speed * keep,
        );
        spec.launch = pick.tt;
      }

      // The shards with no piece to hit.
      for (const sh of shards) {
        if (sh.taken) continue;
        const flat = Math.hypot(sh.off.x, sh.off.z);
        for (let attempt = 0; attempt < 24; attempt++) {
          const a = flat > 0.25 ? sh.azimuth + (rand() - 0.5) * 0.7 : rand() * Math.PI * 2;
          const speed = 110 + 300 * rand();
          const vy = 90 + 300 * rand() + Math.max(0, sh.off.y) * 40;
          sh.v1.set(Math.cos(a) * speed, vy, Math.sin(a) * speed);
          if (clears(sh, Math.cos(a), Math.sin(a), speed, vy, speed * T_END, null)) break;
        }
      }

      // Dust: bright specks thrown wide.
      const dust = mulberry32(CFG.seed + 7);
      for (let i = 0; i < CFG.grit; i++) {
        const a = dust() * Math.PI * 2;
        const speed = 120 + 520 * dust();
        gritData.push({
          x: cx + (dust() - 0.5) * 3,
          y: 0.3 + dust() * 4,
          z: cz + (dust() - 0.5) * 3,
          vx: Math.cos(a) * speed,
          vy: 40 + 420 * dust(),
          vz: Math.sin(a) * speed,
          axis: new THREE.Vector3(dust() - 0.5, dust() - 0.5, dust() - 0.5).normalize(),
          spin: 20 + 60 * dust(),
          scale: 0.5 + 1.2 * dust(),
        });
      }
    }

    const sPos = new THREE.Vector3();
    const sRot = new THREE.Quaternion();
    const sScale = new THREE.Vector3(1, 1, 1);
    const sMat = new THREE.Matrix4();
    function updateShards(tau) {
      const gr = CFG.gravity;
      const broken = tau >= 0;
      ball.visible = !broken;
      grit.visible = broken;
      for (const sh of shards) {
        sh.mesh.visible = broken;
        if (!broken) continue;
        if (phys && sh.phys) {
          poseAt(sh.phys, tau, sPos, sRot);
          sScale.set(1, 1, 1);
          sh.mesh.matrix.compose(sPos, sRot, sScale);
          sh.mesh.matrixWorldNeedsUpdate = true;
          continue;
        }
        if (tau <= sh.hitAt) {
          sPos.copy(sh.start).addScaledVector(sh.v1, tau);
          sPos.y -= 0.5 * gr * tau * tau;
        } else {
          const dt = tau - sh.hitAt;
          sPos.copy(sh.hitPos).addScaledVector(sh.v2, dt);
          sPos.y -= 0.5 * gr * dt * dt;
        }
        if (sPos.y < sh.size * 0.35) sPos.y = sh.size * 0.35; // come to rest on the board
        sRot.setFromAxisAngle(sh.axis, sh.spin * tau); // no turn at tau = 0: the ball is whole
        sScale.set(1, 1, 1);
        sh.mesh.matrix.compose(sPos, sRot, sScale);
        sh.mesh.matrixWorldNeedsUpdate = true;
      }
      if (!broken) return;
      for (let i = 0; i < gritData.length; i++) {
        const d = gritData[i];
        // It flies until it lands, then lies where it fell.
        const land = (d.vy + Math.sqrt(d.vy * d.vy + 2 * gr * Math.max(0, d.y - 0.06))) / gr;
        const tf = Math.min(tau, land);
        sPos.set(d.x + d.vx * tf, Math.max(0.06, d.y + d.vy * tf - 0.5 * gr * tf * tf), d.z + d.vz * tf);
        sRot.setFromAxisAngle(d.axis, d.spin * tf);
        sScale.set(d.scale, d.scale, d.scale);
        sMat.compose(sPos, sRot, sScale);
        grit.setMatrixAt(i, sMat);
      }
      grit.instanceMatrix.needsUpdate = true;
    }

    const pieces = [];
    let hero = null;

    function prep(src) {
      const geo = src.clone();
      geo.rotateX(-Math.PI / 2); // CAD is +Z up
      geo.scale(0.1, 0.1, 0.1); // mm to cm
      geo.computeBoundingBox();
      const bb = geo.boundingBox;
      const height = bb.max.y - bb.min.y;
      const pivot = height * 0.4; // roughly the centre of mass of a weighted piece
      geo.translate(0, -(bb.min.y + pivot), 0);
      geo.computeBoundingSphere();
      return { geo, pivot, radius: geo.boundingSphere.radius, height };
    }

    function layOut(lib) {
      const rand = mulberry32(CFG.seed);
      const T_END = TAU(CFG.duration);
      const g = CFG.gravity;

      // Every square except the hero king's and the one the ball lands on.
      const squares = [];
      for (let i = 0; i < 8; i++) {
        for (let j = 0; j < 8; j++) {
          const onImpact = Math.hypot((i - 3.5) * SQ - CFG.impact[0], (j - 3.5) * SQ - CFG.impact[1]) < 1;
          if (!(i === 4 && j === 3) && !onImpact) squares.push([i, j]);
        }
      }
      for (let k = squares.length - 1; k > 0; k--) {
        const r = Math.floor(rand() * (k + 1));
        const tmp = squares[k];
        squares[k] = squares[r];
        squares[r] = tmp;
      }

      const cast = ["king", "queen", "queen", "rook", "rook", "rook", "bishop", "bishop", "bishop", "knight", "knight", "knight", "knight"];
      while (cast.length < CFG.pieces - 1) cast.push("pawn");

      const specs = [{ type: "king", square: [4, 3], white: true, hero: true }];
      cast.forEach((type, n) => specs.push({ type, square: squares[n], white: n % 2 === 1 }));

      const sample = (p, tau) => {
        const ti = Math.max(0, tau - p.launch);
        return [p.x0 + p.vx * ti, p.pivot + p.vy * ti - 0.5 * g * ti * ti, p.z0 + p.vz * ti, ti];
      };

      // Aim the shards first, so every piece leaves the board because something hit it.
      for (const spec of specs) {
        spec.lp = lib[spec.type];
        spec.x0 = (spec.square[0] - 3.5) * SQ;
        spec.z0 = (spec.square[1] - 3.5) * SQ;
      }
      aimShards(specs, rand);

      for (const spec of specs) {
        const lp = spec.lp;
        const x0 = spec.x0;
        const z0 = spec.z0;
        const dx = x0 - CFG.impact[0];
        const dz = z0 - CFG.impact[1];
        const d = Math.hypot(dx, dz);
        const launch = spec.launch; // when its shard lands
        const air = Math.max(0, T_END - launch);

        let chosen = null;
        for (let attempt = 0; attempt < 40 && !chosen; attempt++) {
          const swing = (rand() - 0.5) * 1.1;
          const ca = Math.cos(swing);
          const sa = Math.sin(swing);
          const ux = (dx * ca - dz * sa) / (d || 1);
          const uz = (dx * sa + dz * ca) / (d || 1);
          const light = spec.type === "pawn" ? 1.25 : spec.type === "king" || spec.type === "queen" ? 0.85 : 1;
          const near = Math.exp(-d / 10); // the pieces beside the ball take the most
          const vh = (22 + 62 * rand() + 45 * near) * light;
          // Hard enough that it is still above the board when the shot ends.
          const vyMin = air > 0 ? (0.5 * g * air * air + lp.radius * 0.95 - lp.pivot) / air : 0;
          const vy = Math.max(70, vyMin) + (18 + 70 * rand() + 80 * near) * light;
          const axis = new THREE.Vector3(uz + (rand() - 0.5) * 0.8, (rand() - 0.5) * 0.7, -ux + (rand() - 0.5) * 0.8).normalize();
          const cand = {
            type: spec.type,
            white: spec.white,
            hero: !!spec.hero,
            x0,
            z0,
            pivot: lp.pivot,
            radius: lp.radius,
            launch,
            vx: ux * vh,
            vz: uz * vh,
            vy,
            axis,
            spin: (4.5 + 8.5 * rand()) * (rand() < 0.5 ? 1 : -1),
            yaw: rand() * Math.PI * 2,
          };
          if (spec.hero) {
            // The king goes over slowly, towards camera right, and stays readable.
            cand.vx = 9;
            cand.vz = 5;
            cand.vy = Math.max(70, vyMin) + 52;
            cand.axis = new THREE.Vector3(0.35, 0.1, -0.93).normalize();
            cand.spin = 6.2;
            cand.yaw = 0.4;
          }
          let ok = true;
          for (let s = 0; s <= 20 && ok; s++) {
            const film = (CFG.duration * s) / 20;
            const tau = TAU(film);
            const a = sample(cand, tau);
            if (a[3] <= 0.005) continue;
            // Keep the lens clear: a piece this close is only a flat blur over the title.
            const e = dollyEase(film);
            const lens = Math.hypot(
              a[0] - lerp(CFG.camFrom[0], CFG.camTo[0], e),
              a[1] - lerp(CFG.camFrom[1], CFG.camTo[1], e),
              a[2] - lerp(CFG.camFrom[2], CFG.camTo[2], e),
            );
            if (lens < CFG.lensClearance && !spec.hero) {
              ok = false;
              break;
            }
            for (const other of pieces) {
              const b = sample(other, tau);
              if (b[3] <= 0.005 && !other.hero) continue;
              const gap = Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
              if (gap < (cand.radius + other.radius) * 0.62) {
                ok = false;
                break;
              }
            }
          }
          if (ok || spec.hero || attempt === 39) chosen = cand;
        }

        const mesh = new THREE.Mesh(lp.geo, chosen.white ? ivory : ebony);
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        mesh.matrixAutoUpdate = false;
        scene.add(mesh);
        chosen.mesh = mesh;
        pieces.push(chosen);
        if (chosen.hero) hero = chosen;
      }
    }

    // -- physics playback ------------------------------------------------------------------------
    // assets/physics.json holds, per object, its position and rotation on every frame of the
    // simulation (JS axes, centimetres, seconds since the ball broke). Between two frames the
    // position is interpolated straight and the rotation along the shortest arc.
    let phys = null;
    const pq = new THREE.Quaternion();
    const pq2 = new THREE.Quaternion();
    const pv = new THREE.Vector3();
    const pv2 = new THREE.Vector3();

    function attachPhysics(doc) {
      if (!doc || !doc.fps || !Array.isArray(doc.pieces) || !Array.isArray(doc.shards)) return;
      if (doc.pieces.length !== pieces.length) {
        console.warn("[scatter] physics.json has", doc.pieces.length, "pieces, the scene has", pieces.length);
        return;
      }
      // Shards are matched by where they sat in the ball.
      const used = new Set();
      for (const sh of shards) {
        let best = -1;
        let bestD = Infinity;
        doc.shards.forEach((d, i) => {
          if (used.has(i)) return;
          const dd = Math.hypot(d.off[0] - sh.off.x, d.off[1] - sh.off.y, d.off[2] - sh.off.z);
          if (dd < bestD) {
            bestD = dd;
            best = i;
          }
        });
        if (best < 0 || bestD > 0.05) {
          console.warn("[scatter] a shard has no match in physics.json", bestD);
          return;
        }
        used.add(best);
        sh.phys = doc.shards[best].frames;
      }
      pieces.forEach((pc, i) => (pc.phys = doc.pieces[i].frames));
      const segments = Array.isArray(doc.segments)
        ? doc.segments
        : [{ start: 0, fps: doc.fps, offset: 0, count: doc.frames }];
      phys = { segments, end: segments[segments.length - 1] };
    }

    // An object's pose tau seconds after the break, from its baked frames.
    function poseAt(frames, tau, outPos, outRot) {
      let seg = phys.end;
      for (const sg of phys.segments) {
        if (tau <= sg.start + (sg.count - 1) / sg.fps) {
          seg = sg;
          break;
        }
      }
      const x = Math.max(0, Math.min(seg.count - 1, (tau - seg.start) * seg.fps));
      const i = Math.min(seg.count - 2, Math.floor(x));
      const u = x - i;
      const a = (seg.offset + i) * 7;
      const b = a + 7;
      pv.set(frames[a], frames[a + 1], frames[a + 2]);
      pv2.set(frames[b], frames[b + 1], frames[b + 2]);
      outPos.lerpVectors(pv, pv2, u);
      pq.set(frames[a + 3], frames[a + 4], frames[a + 5], frames[a + 6]);
      pq2.set(frames[b + 3], frames[b + 4], frames[b + 5], frames[b + 6]);
      outRot.slerpQuaternions(pq, pq2, u);
    }

    // Where the king is, for the focus pull: the bake when there is one, else his aimed flight.
    const heroP = new THREE.Vector3();
    const heroQ = new THREE.Quaternion();
    function heroAt(tau) {
      if (!hero) return [0, 5, 0];
      if (phys && hero.phys && tau >= 0) {
        poseAt(hero.phys, tau, heroP, heroQ);
        return [heroP.x, heroP.y, heroP.z];
      }
      const ti = Math.max(0, tau - hero.launch);
      return [hero.x0 + hero.vx * ti, hero.pivot + hero.vy * ti - 0.5 * CFG.gravity * ti * ti, hero.z0 + hero.vz * ti];
    }

    // -- camera ------------------------------------------------------------------------------------
    // Three sources, in order: the rig's free camera while you are framing, the keyframes in
    // assets/camera.json (written by tools/camera-rig), and the built-in dolly move.
    const lensToFov = (mm) => (2 * Math.atan(CFG.sensorMm / 2 / mm) * 180) / Math.PI;
    const fovToLens = (deg) => CFG.sensorMm / 2 / Math.tan((deg * Math.PI) / 360);
    let camDoc = null; // { keys: [{ t, pos, look, lensMm, focus, aperture }], autoFocus, easeStart, easeEnd }
    let camFree = null; // { pos, look, lensMm, focus, aperture, autoFocus }

    function validDoc(doc) {
      if (!doc || !Array.isArray(doc.keys) || doc.keys.length === 0) return null;
      const num = (v) => typeof v === "number" && isFinite(v);
      const vec = (v) => Array.isArray(v) && v.length === 3 && v.every(num);
      const keys = doc.keys
        .filter((k) => k && num(k.t) && vec(k.pos) && vec(k.look) && num(k.lensMm) && num(k.aperture))
        .map((k) => ({
          t: k.t,
          pos: k.pos.slice(),
          look: k.look.slice(),
          lensMm: k.lensMm,
          aperture: k.aperture,
          focus: num(k.focus) ? k.focus : 60,
        }))
        .sort((a, b) => a.t - b.t);
      if (keys.length === 0) return null;
      // restAtEnds is the older single switch for both ends.
      return {
        keys,
        autoFocus: doc.autoFocus !== false,
        easeStart: !!doc.easeStart || !!doc.restAtEnds,
        easeEnd: !!doc.easeEnd || !!doc.restAtEnds,
      };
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
      return (
        (2 * u3 - 3 * u2 + 1) * get(a) +
        (u3 - 2 * u2 + u) * dt * slope(i) +
        (-2 * u3 + 3 * u2) * get(b) +
        (u3 - u2) * dt * slope(i + 1)
      );
    }

    // The original focus plan: hold where the ball lands, then rack to the king.
    function autoFocus(t, cp, cl) {
      const dx = cl[0] - cp[0];
      const dy = cl[1] - cp[1];
      const dz = cl[2] - cp[2];
      const dl = Math.hypot(dx, dy, dz) || 1;
      const tau = TAU(t);
      const bp = ballAt(tau);
      const [kx, ky, kz] = heroAt(tau);
      const depth = (x, y, z) => ((x - cp[0]) * dx + (y - cp[1]) * dy + (z - cp[2]) * dz) / dl;
      return lerp(depth(bp[0], bp[1], bp[2]), depth(kx, ky, kz), smooth(CFG.rackFrom, CFG.rackTo, t));
    }

    function builtInCamera(t) {
      const e = dollyEase(t);
      const cp = [0, 1, 2].map((i) => lerp(CFG.camFrom[i], CFG.camTo[i], e));
      const cl = [0, 1, 2].map((i) => lerp(CFG.lookFrom[i], CFG.lookTo[i], e));
      return { pos: cp, look: cl, lensMm: fovToLens(CFG.fov), aperture: CFG.aperture, focus: autoFocus(t, cp, cl), autoFocus: true };
    }

    function keyedCamera(t, doc) {
      const cp = [0, 1, 2].map((i) => track(doc, t, (k) => k.pos[i]));
      const cl = [0, 1, 2].map((i) => track(doc, t, (k) => k.look[i]));
      return {
        pos: cp,
        look: cl,
        lensMm: Math.max(8, track(doc, t, (k) => k.lensMm)),
        aperture: Math.max(0, track(doc, t, (k) => k.aperture)),
        focus: doc.autoFocus ? autoFocus(t, cp, cl) : Math.max(1, track(doc, t, (k) => k.focus)),
        autoFocus: doc.autoFocus,
      };
    }

    function pathCamera(t) {
      return camDoc ? keyedCamera(t, camDoc) : builtInCamera(t);
    }

    function resolveCamera(t) {
      if (!camFree) return pathCamera(t);
      const c = camFree;
      return {
        pos: c.pos,
        look: c.look,
        lensMm: c.lensMm,
        aperture: c.aperture,
        focus: c.autoFocus ? autoFocus(t, c.pos, c.look) : c.focus,
        autoFocus: !!c.autoFocus,
      };
    }

    // -- one frame ---------------------------------------------------------------------------------
    const qYaw = new THREE.Quaternion();
    const qSpin = new THREE.Quaternion();
    const UP = new THREE.Vector3(0, 1, 0);
    const pos = new THREE.Vector3();
    const one = new THREE.Vector3(1, 1, 1);
    const camPos = new THREE.Vector3();
    const look = new THREE.Vector3();
    const fwd = new THREE.Vector3();
    const heroPos = new THREE.Vector3();
    const g = CFG.gravity;

    function update(t) {
      const tau = TAU(t);

      const bp = ballAt(tau);
      ballPos.set(bp[0], bp[1], bp[2]);
      ball.position.copy(ballPos);
      updateShards(tau);

      for (const p of pieces) {
        if (phys && p.phys && tau >= 0) {
          poseAt(p.phys, tau, pos, qSpin);
          p.mesh.matrix.compose(pos, qSpin, one);
          p.mesh.matrixWorldNeedsUpdate = true;
          if (p.hero) heroPos.copy(pos);
          continue;
        }
        const ti = Math.max(0, tau - p.launch);
        pos.set(p.x0 + p.vx * ti, p.pivot + p.vy * ti - 0.5 * g * ti * ti, p.z0 + p.vz * ti);
        qYaw.setFromAxisAngle(UP, p.yaw);
        qSpin.setFromAxisAngle(p.axis, p.spin * ti);
        qSpin.multiply(qYaw);
        p.mesh.matrix.compose(pos, qSpin, one);
        p.mesh.matrixWorldNeedsUpdate = true;
        if (p.hero) heroPos.copy(pos);
      }

      const cam = resolveCamera(t);
      camPos.set(cam.pos[0], cam.pos[1], cam.pos[2]);
      look.set(cam.look[0], cam.look[1], cam.look[2]);
      camera.position.copy(camPos);
      camera.lookAt(look);
      const fovNow = lensToFov(cam.lensMm);
      if (Math.abs(camera.fov - fovNow) > 1e-7) {
        camera.fov = fovNow;
        camera.updateProjectionMatrix();
      }
      camera.updateMatrixWorld(true);
      dofMat.uniforms.uFocus.value = cam.focus;
      dofMat.uniforms.uAperture.value = cam.aperture;

      // Practicals.
      const lvl = tubeLevel(t);
      tubeMat.color.setRGB(teal.r, teal.g, teal.b).multiplyScalar(0.012 + 4.6 * lvl);
      key.intensity = CFG.keyIntensity * lvl;
      tubeArea.intensity = CFG.tubeAreaIntensity * lvl;
      fill.intensity = CFG.fill * (0.15 + 0.85 * lvl);
      shardRim.value = 0.12 + 0.75 * lvl;
      scene.environment = lvl > 0.01 ? envLit : envDark;
      scene.environmentIntensity = lvl > 0.01 ? 0.25 + 0.75 * lvl : 1;

      finalMat.uniforms.uFade.value = smooth(0.0, 0.22, t);
      finalMat.uniforms.uFrame.value = Math.round(t * 60);
      dofMat.uniforms.uFrame.value = Math.round(t * 60);
    }

    function draw(t) {
      update(t);
      renderer.setRenderTarget(rtMain);
      renderer.render(scene, camera);
      pass(dofMat, rtDof);
      down(rtDof, rtHalf, 1.05);
      down(rtHalf, rtQ, 0);
      blur(rtQ, rtQ2, 1.2, 0);
      blur(rtQ2, rtQ, 0, 1.2);
      down(rtQ, rtE, 0);
      blur(rtE, rtE2, 1.3, 0);
      blur(rtE2, rtE, 0, 1.3);
      down(rtE, rtS, 0);
      blur(rtS, rtS2, 1.4, 0);
      blur(rtS2, rtS, 0, 1.4);
      // anamorphic streak: three widening horizontal passes
      blur(rtQ, rtStreak2, 2.5, 0);
      blur(rtStreak2, rtStreak, 6.5, 0);
      blur(rtStreak, rtStreak2, 15, 0);
      blur(rtStreak2, rtStreak, 4, 0);
      pass(finalMat, null);
    }

    // -- load, then expose a pure render(t) ------------------------------------------------------------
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
    const load = (url) => new Promise((resolve, reject) => loader.load(url, resolve, undefined, reject));

    // A saved camera move, if there is one. No keys means the built-in move.
    const savedMove = fetch("assets/camera.json")
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null);

    const bake = CFG.physics
      ? fetch(CFG.physics)
          .then((r) => (r.ok ? r.json() : null))
          .catch(() => null)
      : Promise.resolve(null);

    const built = Promise.all([load("assets/models/chess_set.glb"), load("assets/models/glass_shards.glb"), savedMove, bake])
      .then(([set, broken, move, baked]) => {
        camDoc = validDoc(move);
        const lib = {};
        set.scene.traverse((o) => {
          if (o.isMesh && o.name) lib[o.name.replace(/[^a-z]/gi, "").toLowerCase()] = prep(o.geometry);
        });
        for (const name of ["pawn", "rook", "knight", "bishop", "queen", "king"]) {
          if (!lib[name]) throw new Error("chess_set.glb has no mesh named " + name);
        }
        buildShards(broken);
        layOut(lib);
        attachPhysics(baked);
        // Compile the whole ball, then the broken one, so no shader is first built inside a seek.
        update(0);
        return Promise.resolve(renderer.compileAsync(scene, camera));
      })
      .then(() => {
        update(CFG.hitAt + 1);
        return Promise.resolve(renderer.compileAsync(scene, camera));
      })
      .then(() => {
        ready = true;
        draw(wanted);
        lastT = wanted;
      });
    built.catch((err) => console.error("[scatter] build failed:", err));

    // Hooks for tools/camera-rig. The film itself never calls these.
    const rig = {
      setKeys(doc) {
        camDoc = validDoc(doc);
      },
      setFree(cam) {
        camFree = cam || null;
      },
      pathCamera,
      builtInCamera,
      autoFocus,
      redraw() {
        if (!ready) return;
        lastT = wanted;
        draw(wanted);
      },
    };

    // The opening state for blender/simulate.py: where every piece stands and where every
    // shard sits and is aimed. Read it in a browser with window.CFScatter after the scene loads.
    function physicsSetup() {
      const r = (v) => Math.round(v * 10000) / 10000;
      return {
        units: "cm, JS axes (y up)",
        impact: CFG.impact.slice(),
        ballRadius: CFG.ballRadius,
        ballIn: CFG.ballIn.slice(),
        pieces: pieces.map((pc) => ({
          type: pc.type,
          white: !!pc.white,
          hero: !!pc.hero,
          x0: r(pc.x0),
          z0: r(pc.z0),
          yaw: r(pc.yaw),
          pivot: r(pc.pivot),
        })),
        shards: shards.map((sh) => ({
          off: [r(sh.off.x), r(sh.off.y), r(sh.off.z)],
          start: [r(sh.start.x), r(sh.start.y), r(sh.start.z)],
          v: [r(sh.v1.x), r(sh.v1.y), r(sh.v1.z)],
          aimed: !!sh.taken,
        })),
        hasPhysics: !!phys,
      };
    }

    return {
      renderAt,
      ready: built,
      config: CFG,
      rig,
      physicsSetup,
      debug: { scene, camera, pieces, shards, renderer },
    };
  }

  window.CFScatter = { mount, CFG };
})();
