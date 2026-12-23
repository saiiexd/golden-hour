import * as THREE from 'three';

// Every street segment carries its arrival time (minutes) at each vertex.
// The shader lights a street once uTime passes that arrival time, so the
// whole wave animation is one uniform update per frame.

const vertexShader = /* glsl */ `
  attribute vec2 aTime;   // x: before, y: after the new hospital
  attribute float aStudy; // 1 inside the study area, 0 in the buffer ring
  uniform float uMix;
  varying float vT;
  varying float vTb;
  varying float vTa;
  varying float vStudy;

  void main() {
    vTb = aTime.x;
    vTa = aTime.y;
    vT = mix(aTime.x, aTime.y, uMix);
    vStudy = aStudy;
    // data is x = east, y = north; three.js ground plane is XZ with -Z = north
    vec3 p = vec3(position.x, 0.0, -position.y);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
  }
`;

const fragmentShader = /* glsl */ `
  uniform float uTime;
  uniform float uGap;
  uniform float uMix;
  uniform float uFront;
  uniform float uReveal; // 0 -> 1 once the clock passes the gap threshold
  uniform float uPulse;  // 0..1 breathing, driven by the clock
  varying float vT;
  varying float vTb;
  varying float vTa;
  varying float vStudy;

  vec3 ramp(float k) {
    vec3 c0 = vec3(0.980, 0.820, 0.470);
    vec3 c1 = vec3(0.960, 0.690, 0.230);
    vec3 c2 = vec3(0.900, 0.440, 0.120);
    vec3 c3 = vec3(0.640, 0.200, 0.050);
    vec3 c4 = vec3(0.330, 0.090, 0.150);
    k = clamp(k, 0.0, 1.0) * 4.0;
    if (k < 1.0) return mix(c0, c1, k);
    if (k < 2.0) return mix(c1, c2, k - 1.0);
    if (k < 3.0) return mix(c2, c3, k - 2.0);
    return mix(c3, c4, k - 3.0);
  }

  void main() {
    float reached = step(vT, uTime);
    vec3 lit = ramp(vT / (2.0 * uGap));

    float front = reached * (1.0 - smoothstep(0.0, uFront, uTime - vT));
    lit = mix(lit, vec3(1.6, 1.55, 1.4), front);

    float rescued = uMix * step(uGap, vTb) * step(vTa, uGap);
    lit = mix(lit, vec3(0.42, 1.15, 1.02), rescued);

    vec3 dark = vec3(0.150, 0.170, 0.250);
    vec3 col = mix(dark, lit, reached);
    float alpha = mix(0.55, 0.8, reached) + 0.2 * front;

    // The gap: study-area streets still beyond the threshold breathe in crimson.
    float gapStreet = uReveal * step(uGap, vT) * vStudy;
    vec3 ember = vec3(0.70, 0.14, 0.20) * (0.55 + 0.45 * uPulse);
    col = mix(col, ember, gapStreet);
    alpha = mix(alpha, 0.95, gapStreet);

    col *= mix(0.32, 1.0, vStudy);
    gl_FragColor = vec4(pow(col, vec3(2.2)), alpha); // sRGB -> linear; OutputPass converts back
  }
`;

export function createRoads(manifest, vertices, indices) {
  const geometry = new THREE.BufferGeometry();
  const buffer = new THREE.InterleavedBuffer(vertices, manifest.vertexStride);
  geometry.setAttribute('position', new THREE.InterleavedBufferAttribute(buffer, 2, 0));
  geometry.setAttribute('aTime', new THREE.InterleavedBufferAttribute(buffer, 2, 2));
  geometry.setAttribute('aStudy', new THREE.InterleavedBufferAttribute(buffer, 1, 4));
  geometry.setIndex(new THREE.BufferAttribute(indices, 1));

  const material = new THREE.ShaderMaterial({
    vertexShader,
    fragmentShader,
    uniforms: {
      uTime: { value: 0 },
      uGap: { value: manifest.gapMinutes },
      uMix: { value: 0 },
      uFront: { value: 0.6 },
      uReveal: { value: 0 },
      uPulse: { value: 0 },
    },
    transparent: true,
    depthWrite: false,
  });

  const lines = new THREE.LineSegments(geometry, material);
  lines.frustumCulled = false; // position is 2D, so three's automatic bounds would be wrong
  return lines;
}

const pointVertex = /* glsl */ `
  uniform float uSize;
  uniform float uPixelRatio;
  void main() {
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    gl_PointSize = uSize * uPixelRatio;
  }
`;

const ringFragment = /* glsl */ `
  uniform vec3 uColor;
  uniform float uOpacity;
  uniform float uPhase; // 0 -> 1, ring grows and fades
  void main() {
    float r = length(gl_PointCoord - 0.5) * 2.0;
    float ring = 1.0 - smoothstep(0.0, 0.06, abs(r - uPhase));
    float a = ring * (1.0 - uPhase) * uOpacity;
    if (a < 0.01) discard;
    gl_FragColor = vec4(pow(uColor, vec3(2.2)) * 1.4, a);
  }
`;

const pointFragment = /* glsl */ `
  uniform vec3 uColor;
  uniform float uOpacity;
  void main() {
    float r = length(gl_PointCoord - 0.5) * 2.0;
    float core = 1.0 - smoothstep(0.18, 0.26, r);
    float halo = (1.0 - smoothstep(0.2, 1.0, r)) * 0.35;
    float a = max(core, halo) * uOpacity;
    if (a < 0.01) discard;
    gl_FragColor = vec4(pow(uColor, vec3(2.2)) * (core > 0.5 ? 1.6 : 1.0), a);
  }
`;

export function createSites(points, { color, size, ring = false }) {
  const positions = new Float32Array(points.length * 3);
  points.forEach((p, i) => positions.set([p.x, 0, -p.y], i * 3));
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const material = new THREE.ShaderMaterial({
    vertexShader: pointVertex,
    fragmentShader: ring ? ringFragment : pointFragment,
    uniforms: {
      uColor: { value: new THREE.Color().setHex(color, THREE.LinearSRGBColorSpace) }, // raw sRGB; shader linearises
      uPhase: { value: 0 },
      uSize: { value: size },
      uOpacity: { value: 1 },
      uPixelRatio: { value: 1 },
    },
    transparent: true,
    depthWrite: false,
  });
  const sites = new THREE.Points(geometry, material);
  sites.frustumCulled = false;
  sites.renderOrder = 1;
  return sites;
}
