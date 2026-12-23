// The scripted film: a pure function of time, so every frame can be rendered
// on its own (frame-by-frame capture, no dropped frames, same result every run).

export const FILM_SECONDS = 24;

const clamp01 = (x) => Math.min(1, Math.max(0, x));
const ease = (x) => {
  x = clamp01(x);
  return x * x * (3 - 2 * x);
};
const lerp = (a, b, k) => a + (b - a) * k;

// Camera keyframes. az: degrees around the target (0 = from the south),
// el: degrees above the ground, dist: multiple of the base framing distance,
// focus: 0 = city centre, 1 = the new hospital site.
const SHOTS = [
  { t: 0, az: 0, el: 74, dist: 1.22, focus: 0 },
  { t: 10, az: -10, el: 56, dist: 0.98, focus: 0 },
  { t: 13, az: -16, el: 50, dist: 0.74, focus: 0.55 },
  { t: 18, az: -24, el: 44, dist: 0.5, focus: 0.9 },
  { t: 24, az: -6, el: 62, dist: 1.05, focus: 0.15 },
];

function shotAt(t) {
  let i = 0;
  while (i < SHOTS.length - 2 && t > SHOTS[i + 1].t) i++;
  const a = SHOTS[i];
  const b = SHOTS[i + 1];
  const k = ease((t - a.t) / (b.t - a.t));
  return {
    az: lerp(a.az, b.az, k),
    el: lerp(a.el, b.el, k),
    dist: lerp(a.dist, b.dist, k),
    focus: lerp(a.focus, b.focus, k),
  };
}

export function createFilm(manifest, shareBeyond) {
  const gap = manifest.gapMinutes;
  const before = (100 * shareBeyond(manifest.coverage.before, gap)).toFixed(1);
  const after = (100 * shareBeyond(manifest.coverage.after, gap)).toFixed(1);
  const captions = [
    [0.6, 4.2, `${manifest.label}. ${manifest.hospitals.length} hospitals.`],
    [4.6, 9.6, 'From each one, a wave spreads along the real streets, minute by minute.'],
    [10.4, 13.6, `After ${gap} minutes, ${before}% of the road network is still out of reach.`],
    [14.0, 18.0, 'One new hospital, placed where it rescues the most streets…'],
    [18.4, 24.0, `…cuts that to ${after}%.`],
  ];

  return function at(t) {
    const caption = captions.find(([s, e]) => t >= s && t < e);
    let captionOpacity = 0;
    if (caption) {
      const [s, e] = caption;
      captionOpacity = Math.min(ease((t - s) / 0.5), ease((e - t) / 0.5));
    }
    return {
      minutes: t < 1.5 ? 0 : Math.min(gap, (gap * (t - 1.5)) / 8.5),
      reveal: ease((t - 10) / 1.2),
      mix: ease((t - 13.5) / 4),
      seconds: t, // drives the pulse, deterministic
      shot: shotAt(t),
      caption: caption ? caption[2] : '',
      captionOpacity,
    };
  };
}
