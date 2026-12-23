import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { createRoads, createSites } from './roads.js';
import { createFilm, FILM_SECONDS } from './film.js';

// URL options:
//   ?city=hyderabad   which exported city to load
//   ?t=6&mix=1        freeze at 6 minutes, with the new hospital (repeatable screenshots)
//   ?play=0           no autoplay;  ?bloom=0  no glow
//   ?mode=film        the scripted 24 s film (captured by web/scripts/record.mjs)
const params = new URLSearchParams(location.search);
const city = params.get('city') ?? 'hyderabad';
const filmMode = params.get('mode') === 'film';
const $ = (id) => document.getElementById(id);

async function load(slug) {
  const base = `${import.meta.env.BASE_URL}data/${slug}/`;
  const get = async (name) => {
    const res = await fetch(base + name);
    if (!res.ok) throw new Error(`${name}: HTTP ${res.status}. Run the pipeline export for "${slug}".`);
    return res;
  };
  const manifest = await (await get('manifest.json')).json();
  const [v, i] = await Promise.all([get('vertices.bin'), get('indices.bin')]);
  return {
    manifest,
    vertices: new Float32Array(await v.arrayBuffer()),
    indices: new Uint32Array(await i.arrayBuffer()),
  };
}

// Share of study-area road nodes still farther than `minutes`, from the exported curve.
function shareBeyond(curve, minutes, step = 0.1) {
  const k = Math.min(minutes / step, curve.length - 1);
  const lo = Math.floor(k);
  const hi = Math.min(lo + 1, curve.length - 1);
  return curve[lo] + (curve[hi] - curve[lo]) * (k - lo);
}

async function main() {
  const { manifest, vertices, indices } = await load(city);
  const gap = manifest.gapMinutes;
  const endMinutes = 2 * gap;
  if (filmMode) document.body.classList.add('film');

  const canvas = $('scene');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  const pixelRatio = Math.min(window.devicePixelRatio, 2);
  renderer.setPixelRatio(pixelRatio);
  // Colours in this app are written as sRGB; OutputPass converts linear -> sRGB once,
  // so the clear colour and shader outputs are given to it in linear space.
  renderer.setClearColor(new THREE.Color().setRGB(7 / 255, 6 / 255, 11 / 255, THREE.SRGBColorSpace).convertSRGBToLinear());

  const scene = new THREE.Scene();
  const roads = createRoads(manifest, vertices, indices);
  const hospitals = createSites(manifest.hospitals, { color: 0xffffff, size: 16 });
  const newSite = createSites([manifest.newSite], { color: 0x5eead4, size: 34 });
  const newRing = createSites([manifest.newSite], { color: 0x5eead4, size: 150, ring: true });
  scene.add(roads, hospitals, newSite, newRing);
  for (const s of [hospitals, newSite, newRing]) s.material.uniforms.uPixelRatio.value = pixelRatio;

  // Framing: camera south of the city, looking north and down.
  const b = manifest.bounds;
  const span = Math.max(b.maxX - b.minX, b.maxY - b.minY);
  const camera = new THREE.PerspectiveCamera(30, 1, span / 1000, span * 20);
  const baseDistance = (span / 2 / Math.tan(THREE.MathUtils.degToRad(15))) * 1.05;
  const centre = new THREE.Vector3((b.minX + b.maxX) / 2, 0, -(b.minY + b.maxY) / 2);
  const site = new THREE.Vector3(manifest.newSite.x, 0, -manifest.newSite.y);

  const target = new THREE.Vector3();
  function placeCamera({ az, el, dist, focus }) {
    target.lerpVectors(centre, site, focus);
    const a = THREE.MathUtils.degToRad(az);
    const e = THREE.MathUtils.degToRad(el);
    const d = baseDistance * dist;
    camera.position.set(
      target.x + d * Math.sin(a) * Math.cos(e),
      d * Math.sin(e),
      target.z + d * Math.cos(a) * Math.cos(e),
    );
    camera.lookAt(target);
  }
  placeCamera({ az: 0, el: 58, dist: 1, focus: 0 });

  const controls = filmMode ? null : new OrbitControls(camera, canvas);
  if (controls) {
    controls.target.copy(centre);
    controls.enableDamping = true;
    controls.maxPolarAngle = THREE.MathUtils.degToRad(80);
    controls.minDistance = span * 0.05;
    controls.maxDistance = span * 6;
  }

  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  if (params.get('bloom') !== '0') composer.addPass(new UnrealBloomPass(new THREE.Vector2(1, 1), 0.55, 0.35, 0.92));
  composer.addPass(new OutputPass());

  function resize() {
    const w = window.innerWidth;
    const h = window.innerHeight;
    renderer.setSize(w, h, false);
    composer.setPixelRatio(pixelRatio);
    composer.setSize(w, h);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize);
  resize();

  // ---- HUD ------------------------------------------------------------------------
  $('city').textContent = manifest.label;
  $('note').textContent = manifest.note;
  $('attribution').textContent = manifest.attribution + '.';
  $('legend-gap').textContent = `${gap} min`;
  const beforePct = (100 * shareBeyond(manifest.coverage.before, gap)).toFixed(1);
  const afterPct = (100 * shareBeyond(manifest.coverage.after, gap)).toFixed(1);

  // Apply one moment of the story to the scene and the HUD.
  function apply({ minutes, mix, reveal, seconds }) {
    const u = roads.material.uniforms;
    u.uTime.value = minutes;
    u.uMix.value = mix;
    u.uReveal.value = reveal;
    u.uPulse.value = 0.5 + 0.5 * Math.sin(seconds * 2.6);

    newSite.material.uniforms.uOpacity.value = mix;
    newRing.material.uniforms.uOpacity.value = mix;
    newRing.material.uniforms.uPhase.value = (seconds * 0.6) % 1;
    newSite.visible = newRing.visible = mix > 0.01;

    const curve = mix > 0.5 ? manifest.coverage.after : manifest.coverage.before;
    $('minutes').textContent = minutes.toFixed(1);
    $('dark-share').textContent = `${(100 * shareBeyond(curve, minutes)).toFixed(1)}%`;

    const beyond = $('beyond');
    beyond.style.opacity = String(reveal);
    beyond.innerHTML = mix > 0.5
      ? `<b>${beforePct}% → ${afterPct}%</b> of roads beyond ${gap} min, with one new hospital`
      : `<b>${beforePct}%</b> of roads are more than ${gap} min from a hospital`;
  }

  // ---- film mode: deterministic, seekable ---------------------------------------------
  if (filmMode) {
    const film = createFilm(manifest, shareBeyond);
    const caption = $('caption');
    let current = 0;
    const seek = (t) => {
      current = t;
      const s = film(t);
      apply(s);
      placeCamera(s.shot);
      caption.textContent = s.caption;
      caption.style.opacity = String(s.captionOpacity);
      composer.render();
    };
    // record.mjs calls seek(frame / fps) for every frame; in a normal browser it plays in real time.
    window.goldenHour = { seek, seconds: FILM_SECONDS };
    window.addEventListener('resize', () => seek(current)); // a resize clears the canvas
    $('status').hidden = true;
    document.body.dataset.ready = 'true';
    if (params.get('play') !== '0') {
      const start = performance.now();
      const tick = (now) => {
        seek(((now - start) / 1000) % (FILM_SECONDS + 2));
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    } else {
      seek(Number(params.get('ft') ?? 0));
    }
    return;
  }

  // ---- interactive mode -----------------------------------------------------------------
  const scrub = $('scrub');
  scrub.max = String(endMinutes);
  const state = {
    minutes: Number(params.get('t') ?? 0),
    playing: params.get('play') !== '0' && !params.has('t'),
    mix: Number(params.get('mix') ?? 0),
    mixTarget: Number(params.get('mix') ?? 0),
  };
  const playSeconds = 10; // 0 -> 2 x gap minutes

  const setPlaying = (on) => {
    state.playing = on;
    $('play').textContent = on ? 'Pause' : 'Play';
    $('play').setAttribute('aria-label', on ? 'Pause' : 'Play');
  };
  setPlaying(state.playing);
  $('play').addEventListener('click', () => {
    if (!state.playing && state.minutes >= endMinutes) state.minutes = 0;
    setPlaying(!state.playing);
  });
  scrub.addEventListener('input', () => {
    state.minutes = Number(scrub.value);
    setPlaying(false);
  });
  const addButton = $('add');
  const setAdded = (on) => {
    state.mixTarget = on ? 1 : 0;
    addButton.setAttribute('aria-pressed', String(on));
    addButton.textContent = on ? 'Remove new hospital' : 'Add one hospital';
  };
  setAdded(state.mixTarget === 1);
  addButton.addEventListener('click', () => {
    setAdded(state.mixTarget === 0);
    // Past the threshold the change shows at once; earlier, replay so the new wave is seen.
    if (state.minutes < gap) {
      state.minutes = 0;
      setPlaying(true);
    }
  });

  const timer = new THREE.Timer();
  function frame(now) {
    timer.update(now);
    const dt = Math.min(timer.getDelta(), 0.1);
    if (state.playing) {
      state.minutes += (dt * endMinutes) / playSeconds;
      if (state.minutes >= endMinutes) {
        state.minutes = endMinutes;
        setPlaying(false);
      }
    }
    state.mix += (state.mixTarget - state.mix) * Math.min(1, dt * 3);
    if (Math.abs(state.mixTarget - state.mix) < 1e-3) state.mix = state.mixTarget;

    const reveal = Math.min(1, Math.max(0, (state.minutes - gap) / 1.0));
    apply({ minutes: state.minutes, mix: state.mix, reveal, seconds: timer.getElapsed() });
    if (document.activeElement !== scrub) scrub.value = String(state.minutes);

    controls.update();
    composer.render();
    requestAnimationFrame(frame);
  }

  $('status').hidden = true;
  document.body.dataset.ready = 'true';
  requestAnimationFrame(frame);
}

main().catch((err) => {
  $('status').textContent = err.message;
  console.error(err);
});
