"""Three chess pieces and the glass ball, breaking slowly, drawn as wireframes from the real GLB files.
    python wire/render.py                 writes assets/video/wire.webm (0:20: pieces and ball, transparent)
    python wire/render.py ball            writes assets/video/wire-ball.webm (0:55: the ball alone, slow, then held)
    python wire/render.py cad             writes assets/video/wire-cad.webm (0:36: the six pieces, one by one)
    add a folder to any                only saves a few stills there
"""
import base64
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SANDBOX = ROOT / "assets"
SHELL = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"
FPS = 30
# start: when the ball cracks. settle: how long before the end it stops moving and holds.
THREE_UP = [["bishop", -92, -6, 0], ["king", -50, -26, 0.4], ["knight", -22, 16, -0.5]]
SIX = [["pawn", -122, 12, 0], ["rook", -76, -8, 0], ["knight", -28, 10, -0.6], ["bishop", 20, -8, 0], ["queen", 70, 10, 0], ["king", 122, -8, 0.4]]
SHOTS = {
    "cad": {"milk": 3.6, "fills": {"knight": [3.6, 0.5], "bishop": [4.4, 0.67], "queen": [5.1, 0.83], "king": [5.8, 1.0]}, "W": 1216, "H": 684, "seconds": 19.1, "out": "wire-cad.webm", "pieces": SIX, "ball": False, "x": 0, "look": [0, 48], "near": 450, "far": 410, "height": 155, "swing": [-0.36, 0.36], "every": 1.0, "start": 0, "settle": 0, "spread": 0},
    "intro": {"W": 880, "H": 495, "seconds": 4.5, "out": "wire.webm", "pieces": THREE_UP, "ball": True, "swing": [-0.3, 0.25], "every": 0, "x": 68, "look": [8, 46], "near": 415, "far": 415, "height": 148, "start": 0.5, "settle": 0, "spread": 0.9},
    "ball": {"W": 1200, "H": 900, "seconds": 7.33, "out": "wire-ball.webm", "pieces": [], "ball": True, "swing": [-0.3, 0.25], "every": 0, "x": 0, "look": [0, 42], "near": 370, "far": 610, "spread": 2.6, "height": 140, "start": 1.58, "settle": 0.9},
}

SCENE = r"""async ([chess, glass, O]) => {
  const { W, H, seconds: SECONDS } = O;
  const { THREE, GLTFLoader } = window.CF3D;
  const load = (b64) => new GLTFLoader().loadAsync('data:model/gltf-binary;base64,' + b64);
  const [set, ball] = [await load(chess), await load(glass)];
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setSize(W, H); renderer.setClearColor(0x000000, 0);
  document.body.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(24, W / H, 1, 3000);
  const hidden = new THREE.MeshBasicMaterial({ colorWrite: false, polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 2 });
  const lines = (color, opacity) => new THREE.LineBasicMaterial({ color, transparent: true, opacity });
  const meshesOf = (root) => { const out = []; root.traverse((o) => o.isMesh && out.push(o.geometry)); return out; };

  const sections = (geometry) => {
    const g = geometry.index ? geometry.toNonIndexed() : geometry, p = g.attributes.position, out = [];
    g.computeBoundingBox();
    const planes = [];
    for (let y = 1.5; y < g.boundingBox.max.y; y += 5) planes.push([new THREE.Vector3(0, 1, 0), y, null]);
    for (let i = 0; i < 8; i++) { const a = (i * Math.PI) / 8; planes.push([new THREE.Vector3(Math.cos(a), 0, Math.sin(a)), 0, null]); }
    const v = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
    for (let f = 0; f < p.count; f += 3) {
      v.forEach((q, j) => q.fromBufferAttribute(p, f + j));
      for (const [n, c] of planes) {
        const d = v.map((q) => q.dot(n) - c + 1e-4), cut = [];
        for (let j = 0; j < 3; j++) {
          const k = (j + 1) % 3;
          if (d[j] < 0 !== d[k] < 0) cut.push(v[j].clone().lerp(v[k], d[j] / (d[j] - d[k])));
        }
        if (cut.length === 2) out.push(...cut);
      }
    }
    return new THREE.BufferGeometry().setFromPoints(out);
  };

  // the milky fill: it rises up each piece, translucent like opal glass, then firms into a lit solid
  const milky = () => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { uLevel: { value: 0 }, uSet: { value: 0 }, uAlpha: { value: 1 } },
    vertexShader: `varying vec3 vN; varying vec3 vView; varying float vY;
      void main() {
        vec4 w = modelMatrix * vec4(position, 1.0); vec4 mv = viewMatrix * w;
        vY = w.y; vView = -mv.xyz; vN = normalMatrix * normal;
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: `uniform float uLevel; uniform float uSet; uniform float uAlpha; varying vec3 vN; varying vec3 vView; varying float vY;
      void main() {
        vec3 n = normalize(vN), v = normalize(vView), k = normalize(vec3(-0.55, 0.6, 0.55));
        float key = max(dot(n, k), 0.0), side = max(dot(n, normalize(vec3(0.85, 0.15, 0.3))), 0.0);
        float rim = pow(1.0 - max(dot(n, v), 0.0), 2.2), spec = pow(max(dot(reflect(-k, n), v), 0.0), 30.0);
        vec3 solid = vec3(0.13, 0.18, 0.20) + vec3(0.62, 0.71, 0.73) * key + vec3(0.85, 0.54, 0.23) * side * side * 0.55
                   + vec3(0.50, 0.75, 0.78) * rim * 0.35 + spec * 0.45;
        vec3 milk = vec3(0.86, 0.93, 0.94) * (0.80 + 0.20 * key);
        float front = 1.0 - smoothstep(uLevel - 18.0, uLevel, vY);
        gl_FragColor = vec4(mix(milk, solid, uSet * uAlpha), front * mix(0.30 + 0.40 * rim, uAlpha, uSet));
      }`,
  });

  // three pieces, standing still: each hides its own far side
  const standing = [];
  for (const [name, x, z, turn] of O.pieces) {
    const group = new THREE.Group();
    const skin = milky();
    let tall = 0;
    for (const source of meshesOf(set.scene.getObjectByName(name))) {
      const geometry = source.clone().rotateX(-Math.PI / 2);
      if (!geometry.attributes.normal) geometry.computeVertexNormals();
      geometry.computeBoundingBox(); tall = Math.max(tall, geometry.boundingBox.max.y);
      group.add(new THREE.Mesh(geometry, hidden));
      if (O.milk) { const fill = new THREE.Mesh(geometry, skin); fill.renderOrder = -1; group.add(fill); }
      group.add(new THREE.LineSegments(sections(geometry), lines(0x7fb8c0, 0.75)));
      group.add(new THREE.LineSegments(new THREE.EdgesGeometry(geometry, 28), lines(0xbfe3e7, 0.95)));
    }
    group.userData = { skin, tall, fill: O.fills?.[name] };
    group.position.set(x, 0, z); group.rotation.y = turn; scene.add(group); standing.push(group);
  }

  // the ball: every shard is its own object, turning and drifting out from the centre
  const seeded = (n) => { const v = Math.sin(n * 91.7 + 3.1) * 43758.5453; return v - Math.floor(v); };
  const centre = new THREE.Vector3(O.x, 42, 0);
  const shards = [];
  if (O.ball) ball.scene.traverse((o) => {
    if (!o.isMesh) return;
    const geometry = o.geometry.clone().rotateX(-Math.PI / 2).scale(1.25, 1.25, 1.25);
    geometry.computeBoundingBox();
    const middle = geometry.boundingBox.getCenter(new THREE.Vector3());
    geometry.translate(-middle.x, -middle.y, -middle.z);
    const i = shards.length;
    const piece = new THREE.LineSegments(new THREE.EdgesGeometry(geometry, 12), lines(0xeaf6f7, 0.9));
    const skin = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ color: 0x7fb8c0, transparent: true, opacity: 0.025, depthWrite: false, side: THREE.DoubleSide }));
    piece.add(skin); scene.add(piece);
    shards.push({ piece, middle, axis: new THREE.Vector3(seeded(i) - 0.5, seeded(i + 50) - 0.5, seeded(i + 99) - 0.5).normalize(),
                  spin: 0.4 + seeded(i + 7) * 1.1, reach: 0.55 + seeded(i + 21) * 0.6, delay: seeded(i + 33) * 0.18 });
  });

  window.renderAt = (t) => {
    const u = Math.min(1, Math.max(0, (t - O.start) / (SECONDS - O.settle - O.start)));
    for (const s of shards) {
      const v = Math.min(1, Math.max(0, (u - s.delay * 0.6) / (1 - s.delay * 0.6)));
      const k = O.settle ? v * v * (3 - 2 * v) : Math.pow(v, 1.5);
      s.piece.position.copy(s.middle).multiplyScalar(1 + k * s.reach * O.spread).add(centre);
      s.piece.position.y -= 7 * k * k;
      s.piece.quaternion.setFromAxisAngle(s.axis, s.spin * k);
    }
    // with "every" set, the pieces come in one after another
    if (O.every) standing.forEach((group, i) => {
      const shown = Math.min(1, Math.max(0, (t - 0.4 - i * O.every) / 0.7));
      group.visible = shown > 0;
      group.position.y = -10 * (1 - shown) * (1 - shown);
      // the pawn and rook stay wireframe; from the knight rightwards each piece fills a step more solid
      const [from, solid] = group.userData.fill ?? [Infinity, 0];
      const ramp = (v) => { const x = Math.min(1, Math.max(0, v)); return x * x * (3 - 2 * x); };
      const since = t - from, set = ramp((since - 0.7) / 1.0);
      const u = group.userData.skin.uniforms;
      u.uLevel.value = ramp(since / 1.1) * (group.userData.tall + 20) - 1;
      u.uSet.value = set; u.uAlpha.value = solid || 1;
      const fade = 0.8 * set * Math.max(0, (solid - 0.4) / 0.6);
      group.traverse((o) => { if (o.isLineSegments) { o.material.userData.full ??= o.material.opacity; o.material.opacity = o.material.userData.full * shown * (1 - fade); } });
    });
    const a = O.swing[0] + (O.swing[1] - O.swing[0]) * (t / SECONDS);
    const d = O.near + (O.far - O.near) * u * u * (3 - 2 * u);
    camera.position.set(Math.sin(a) * d, O.height, Math.cos(a) * d);
    camera.lookAt(O.look[0], O.look[1], 0);
    renderer.render(scene, camera);
  };
  return shards.length;
}"""


def main():
    models = [base64.b64encode((SANDBOX / "models" / f"{n}.glb").read_bytes()).decode() for n in ("chess_set", "glass_shards")]
    args = sys.argv[1:]
    name = args.pop(0) if args and args[0] in SHOTS else "intro"
    O = SHOTS[name]
    W, H, SECONDS = O["W"], O["H"], O["seconds"]
    stills = Path(args[0]) if args else None
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(SHELL), args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": W, "height": H})
        page.set_content('<style>html,body{margin:0;background:transparent}canvas{display:block;filter:drop-shadow(0 0 3px rgba(127,184,192,.55))}</style>')
        page.add_script_tag(path=str(SANDBOX / "lib/three-r170.cf.min.js"))
        print("shards", page.evaluate(SCENE, [*models, O]))
        frames = round(SECONDS * FPS)

        def shot(i, **kw):
            page.evaluate("t => window.renderAt(t)", i / FPS)
            return page.screenshot(omit_background=True, **kw)

        if stills:
            for i in [round((O["milk"] + s) * FPS) for s in (0.9, 2.6, 7.0)] if O.get("milk") else (0, frames // 2, frames - 1):
                shot(i, path=str(stills / f"{name}-{i:03d}.png"))
        else:
            enc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
                                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "18", "-g", "30", "-auto-alt-ref", "0",
                                    str(ROOT / "assets/video" / O["out"])], stdin=subprocess.PIPE)
            for i in range(frames):
                enc.stdin.write(shot(i))
            enc.stdin.close()
            if enc.wait():
                sys.exit("ffmpeg failed")
        browser.close()
    print("done")


main()
