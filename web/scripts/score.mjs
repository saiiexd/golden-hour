// Add the soundtrack to a recorded film (replaces any existing audio; video is copied, not re-encoded).
//
//   npm run score -- [--film ../out/golden-hour-hyderabad.mp4]
//
// The score follows the film's timeline (src/film.js):
//   0 to 10 s     waves spread: a heartbeat speeds up from 66 to 92 bpm under the music
//   10 s          crimson streets appear: the music ducks, a low boom, the heart skips a beat
//   13.5 to 19 s  the new hospital: the music lifts, the heartbeat slows to 60 bpm and fades
//   21.5 to 24 s  everything fades out
// The mix is loudness-normalised to -16 LUFS (two passes). Clips and credits: web/audio/.
import { execFileSync, spawnSync } from 'node:child_process';
import { renameSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { FILM_SECONDS } from '../src/film.js';

const arg = (name, fallback) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : fallback;
};
const film = resolve(arg('film', '../out/golden-hour-hyderabad.mp4'));
const audio = join(dirname(fileURLToPath(import.meta.url)), '..', 'audio');

const END = FILM_SECONDS;
const BOOM_AT = 10.0;
const lerp = (a, b, k) => a + (b - a) * Math.min(1, Math.max(0, k));
const smooth = (k) => { k = Math.min(1, Math.max(0, k)); return k * k * (3 - 2 * k); };

// Heart rate (bpm) and loudness (0..1) at film time t.
const bpm = (t) => (t < 13.5 ? lerp(66, 92, (t - 1.5) / 8.5) : lerp(92, 60, smooth((t - 13.5) / 5.5)));
const level = (t) => (t < 13.5 ? lerp(0.35, 1, (t - 0.4) / 4) : lerp(1, 0.3, (t - 13.5) / 6.5));

// Music gain keyframes [time, gain], linear in between: duck under the boom, lift for the new hospital.
const MUSIC_GAIN = [[0, 1], [9.85, 1], [10.05, 0.4], [11.6, 1], [13.5, 1], [15.5, 1.55], [18, 1.55], [20.5, 1.1]];
const piecewise = (keys) => keys.slice(1).reduceRight((rest, [t1, g1], i) => {
  const [t0, g0] = keys[i];
  return `if(lt(t,${t1}),${g0}+(${g1 - g0})*(t-${t0})/${t1 - t0},${rest})`;
}, String(keys.at(-1)[1]));

const beats = [];
for (let t = 0.4; t < 20.5; t += 60 / bpm(t)) {
  if (t >= BOOM_AT && t < BOOM_AT + 0.7) continue; // the skipped beat
  beats.push({ t, gain: 0.42 * level(t) });
}

const norm = 'aformat=sample_rates=48000:channel_layouts=stereo';
const ms = (t) => Math.round(t * 1000);
const graph = [
  `[1:a]${norm},atrim=0:${END},volume='${piecewise(MUSIC_GAIN)}':eval=frame,afade=t=out:st=21.5:d=2.5[music]`,
  `[2:a]${norm},asplit=${beats.length}${beats.map((_, i) => `[h${i}]`).join('')}`,
  ...beats.map((b, i) => `[h${i}]adelay=${ms(b.t)}|${ms(b.t)},volume=${b.gain.toFixed(3)}[d${i}]`),
  `${beats.map((_, i) => `[d${i}]`).join('')}amix=inputs=${beats.length}:normalize=0[heart]`,
  `[3:a]${norm},adelay=${ms(BOOM_AT)}|${ms(BOOM_AT)},volume=1.8[boom]`,
  `[music][heart][boom]amix=inputs=3:normalize=0,apad,atrim=0:${END}`,
].join(';');
const inputs = ['-i', film, '-i', join(audio, 'music.mp3'), '-i', join(audio, 'heartbeat.mp3'), '-i', join(audio, 'boom.mp3')];
const target = 'I=-16:TP=-1.5:LRA=11';

// Pass 1: measure loudness (loudnorm prints its JSON on stderr).
const pass1 = spawnSync('ffmpeg', ['-hide_banner', '-nostats', ...inputs, '-filter_complex',
  `${graph},loudnorm=${target}:print_format=json[out]`, '-map', '[out]', '-f', 'null', '-'],
{ encoding: 'utf8', maxBuffer: 1 << 26 });
const json = pass1.stderr.match(/\{[^{}]*"input_i"[^{}]*\}/);
if (pass1.status !== 0 || !json) throw new Error(`loudness measurement failed:\n${pass1.stderr.slice(-2000)}`);
const m = JSON.parse(json[0]);

// Pass 2: apply, mux with the untouched video.
const tmp = film.replace(/\.mp4$/, '.scoring.mp4');
execFileSync('ffmpeg', ['-hide_banner', '-v', 'error', '-y', ...inputs, '-filter_complex',
  `${graph},loudnorm=${target}:measured_I=${m.input_i}:measured_TP=${m.input_tp}:measured_LRA=${m.input_lra}:measured_thresh=${m.input_thresh}:offset=${m.target_offset}:linear=true[out]`,
  '-map', '0:v', '-map', '[out]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
  '-t', String(END), '-movflags', '+faststart', tmp], { stdio: 'inherit' });
renameSync(tmp, film);
console.log(`scored ${film}: ${beats.length} heartbeats, measured ${m.input_i} LUFS -> -16 LUFS`);
