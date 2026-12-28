// The 3D story behind the page: a solar field under a moving sun, the forecast as a
// ribbon of light, and miners whose sealed capsules open. data-scene moves the camera.
import * as THREE from "three";

const canvas = document.getElementById("sky");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "low-power" });
} catch {
  document.documentElement.classList.add("no-webgl");
}
if (renderer) start();

function glowTexture(inner, outer) {
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  const grad = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  grad.addColorStop(0, inner);
  grad.addColorStop(0.25, outer);
  grad.addColorStop(1, "rgba(0,0,0,0)");
  g.fillStyle = grad;
  g.fillRect(0, 0, 256, 256);
  return new THREE.CanvasTexture(c);
}

function start() {
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.6));
  let calm = still;                // one still picture per scene: reduced motion, or a slow machine
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x070a12);
  scene.fog = new THREE.Fog(0x070a12, 28, 80);
  const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 200);

  scene.add(new THREE.HemisphereLight(0x6d86c9, 0x0a0a12, 0.7));
  const sunLight = new THREE.DirectionalLight(0xffc066, 2.6);
  scene.add(sunLight);

  // sun and corona
  const sun = new THREE.Group();
  sun.add(new THREE.Mesh(new THREE.SphereGeometry(2.1, 48, 48), new THREE.MeshBasicMaterial({ color: 0xffc35c, fog: false })));
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTexture("rgba(255,220,150,.95)", "rgba(255,140,50,.35)"),
    blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
  halo.scale.set(17, 17, 1);
  sun.add(halo);
  scene.add(sun);

  // stars
  const stars = new Float32Array(900 * 3);
  for (let i = 0; i < stars.length; i += 3) {
    stars[i] = (Math.random() - 0.5) * 140;
    stars[i + 1] = Math.random() * 45 + 4;
    stars[i + 2] = -Math.random() * 60 - 8;
  }
  const starGeo = new THREE.BufferGeometry();
  starGeo.setAttribute("position", new THREE.BufferAttribute(stars, 3));
  scene.add(new THREE.Points(starGeo, new THREE.PointsMaterial({ color: 0x9fb4e8, size: 0.11, fog: false, transparent: true, opacity: 0.7 })));

  // solar field: instanced panels that track the sun
  const COLS = 34, ROWS = 22;
  const panels = new THREE.InstancedMesh(new THREE.BoxGeometry(1.35, 0.06, 0.8),
    new THREE.MeshStandardMaterial({ color: 0x1b2c5c, metalness: 0.85, roughness: 0.28 }), COLS * ROWS);
  const dummy = new THREE.Object3D();
  scene.add(panels);
  const height = (x, z) => Math.sin(x * 0.16) * 0.7 + Math.cos(z * 0.21) * 0.6 - 4.2;
  function placePanels(tilt) {
    let i = 0;
    for (let c = 0; c < COLS; c++) {
      for (let r = 0; r < ROWS; r++) {
        const x = (c - COLS / 2) * 1.7, z = (r - ROWS / 2) * 1.5 - 4;
        dummy.position.set(x, height(x, z), z);
        dummy.rotation.set(0.42, 0, tilt);
        dummy.updateMatrix();
        panels.setMatrixAt(i++, dummy.matrix);
      }
    }
    panels.instanceMatrix.needsUpdate = true;
  }

  // forecast ribbon: the q10..q90 band and the q50 line of an illustrative day
  const N = 160;
  const band = new THREE.BufferGeometry();
  const bandPos = new Float32Array(N * 2 * 3);
  const index = [];
  for (let i = 0; i < N - 1; i++) index.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 1, 2 * i + 3, 2 * i + 2);
  band.setIndex(index);
  band.setAttribute("position", new THREE.BufferAttribute(bandPos, 3));
  const bandMat = new THREE.MeshBasicMaterial({ color: 0xff8a3d, transparent: true, opacity: 0.24, side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending, depthWrite: false });
  const line = new THREE.BufferGeometry();
  const linePos = new Float32Array(N * 3);
  line.setAttribute("position", new THREE.BufferAttribute(linePos, 3));
  const ribbon = new THREE.Group();
  ribbon.add(new THREE.Mesh(band, bandMat));
  ribbon.add(new THREE.Line(line, new THREE.LineBasicMaterial({ color: 0xffe2ae })));
  scene.add(ribbon);
  function drawRibbon(t, spread) {
    for (let i = 0; i < N; i++) {
      const u = i / (N - 1), x = (u - 0.5) * 26;
      const day = Math.pow(Math.sin(u * Math.PI), 1.6) * 4.6;
      const cloud = (Math.sin(u * 21 + t * 0.9) * 0.28 + Math.sin(u * 47 - t * 1.4) * 0.14) * Math.sin(u * Math.PI);
      const mid = day + cloud - 1.6, half = (0.12 + u * 1.1) * spread * Math.sin(u * Math.PI);
      const z = Math.sin(u * 5 + t * 0.35) * 0.5 + 1;
      bandPos.set([x, mid - half, z, x, mid + half, z], i * 6);
      linePos.set([x, mid, z + 0.02], i * 3);
    }
    band.attributes.position.needsUpdate = true;
    line.attributes.position.needsUpdate = true;
  }

  // miners: honest ones in amber, copies in grey
  const glow = glowTexture("rgba(255,255,255,1)", "rgba(140,200,255,.25)");
  const miners = [];
  for (let i = 0; i < 9; i++) {
    const honest = i % 3 === 0;
    const body = new THREE.Mesh(new THREE.OctahedronGeometry(0.34),
      new THREE.MeshStandardMaterial({ color: honest ? 0xffb43a : 0x8b93a8, emissive: honest ? 0xff8a1e : 0x222833, flatShading: true }));
    const shell = new THREE.Mesh(new THREE.IcosahedronGeometry(0.62, 0),
      new THREE.MeshBasicMaterial({ color: 0x7ad7ff, wireframe: true, transparent: true, opacity: 0 }));
    const aura = new THREE.Sprite(new THREE.SpriteMaterial({ map: glow, color: honest ? 0xffb43a : 0x7a86a6,
      blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0.5 }));
    aura.scale.set(2.2, 2.2, 1);
    const beamGeo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
    const beam = new THREE.Line(beamGeo, new THREE.LineBasicMaterial({ color: honest ? 0xffcf7a : 0x6d7690, transparent: true, opacity: 0 }));
    const group = new THREE.Group();
    group.add(body, shell, aura);
    scene.add(group, beam);
    miners.push({ group, body, shell, aura, beam, honest, angle: (i / 9) * Math.PI * 2 });
  }

  // camera and state for each scene: [x, y, z, look y, spread, sealed, beams, payout]
  const SCENES = [
    [0, 2.6, 19, 1.0, 1.0, 0, 0, 0],
    [7, 3.2, 14, 1.2, 0.35, 1, 0, 0],
    [-8, 4.5, 14, 0.8, 0.7, 0, 1, 0],
    [3, 1.0, 12, 0.6, 1.5, 0, 0.35, 0],
    [0, 7.5, 17, 0.2, 0.8, 0, 0.6, 1],
    [-4, 1.8, 22, 1.6, 1.1, 0, 0, 0],
  ];
  const state = [...SCENES[0]];
  let target = SCENES[0], px = 0, py = 0;

  const watcher = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      target = SCENES[Number(e.target.dataset.scene)] || SCENES[0];
      if (calm) frame(0);
    }
  }, { rootMargin: "-45% 0px -45% 0px" });
  document.querySelectorAll("[data-scene]").forEach((el) => watcher.observe(el));
  addEventListener("pointermove", (e) => { px = e.clientX / innerWidth - 0.5; py = e.clientY / innerHeight - 0.5; }, { passive: true });

  function frame(ms) {
    const t = calm ? 2 : ms / 1000;
    const ease = calm ? 1 : 0.045;
    for (let i = 0; i < state.length; i++) state[i] += (target[i] - state[i]) * ease;
    const [cx, cy, cz, look, spread, sealed, beams, pay] = state;

    const arc = calm ? 0.9 : 0.9 + Math.sin(t * 0.09) * 0.55;
    const narrow = camera.aspect < 0.9;
    sun.position.set(Math.cos(arc) * (narrow ? 9 : 17), Math.sin(arc) * 8.5 + 1.5, -18);
    sunLight.position.copy(sun.position);
    placePanels(Math.cos(arc) * -0.5);
    drawRibbon(t, spread);

    miners.forEach((m, i) => {
      const a = m.angle + t * 0.12;
      const x = Math.cos(a) * 9.5, z = Math.sin(a) * 3.2 + 1;
      const y = 3.4 + Math.sin(t * 0.8 + i) * 0.35 + (m.honest ? pay * 1.3 : -pay * 1.8);
      m.group.position.set(x, y, z);
      m.body.rotation.set(t * 0.6 + i, t * 0.8, 0);
      m.shell.rotation.set(-t * 0.4, t * 0.3 + i, 0);
      m.shell.material.opacity = sealed * 0.9;
      m.body.scale.setScalar(m.honest ? 1 + pay * 0.6 : 1 - pay * 0.6);
      m.aura.material.opacity = m.honest ? 0.45 + pay * 0.5 : 0.35 * (1 - pay);
      const u = (i + 1) / 10, p = m.beam.geometry.attributes.position;
      p.setXYZ(0, x, y, z);
      p.setXYZ(1, (u - 0.5) * 26, Math.pow(Math.sin(u * Math.PI), 1.6) * 4.6 - 1.6, 1);
      p.needsUpdate = true;
      m.beam.material.opacity = beams * (m.honest ? 0.85 : 0.35 * (1 - pay));
    });

    const back = narrow ? 1.55 : 1;
    camera.position.set(cx + px * 1.6, cy - py * 1.0, cz * back);
    camera.lookAt(0, look, 0);
    renderer.render(scene, camera);
  }

  function resize() {
    renderer.setSize(innerWidth, innerHeight, false);
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    if (calm) frame(0);
  }
  addEventListener("resize", resize);
  resize();

  if (still) return;
  let paused = false, last = 0, count = 0, total = 0;
  // Average the first frames. A machine without a usable GPU gets still pictures instead of a stutter.
  function animate(ms) {
    frame(ms);
    if (last && count < 30) {
      total += Math.min(ms - last, 1000);
      if (++count >= 5 && total / count > 90) {
        calm = true;
        renderer.setAnimationLoop(null);
        frame(0);
      }
    }
    last = ms;
  }
  const run = () => {
    last = 0;
    renderer.setAnimationLoop(paused || calm || document.hidden ? null : animate);
  };
  run();
  document.addEventListener("visibilitychange", run);
  addEventListener("sunbar:motion", (e) => { paused = e.detail.paused; run(); });
}
