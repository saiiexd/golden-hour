// Render the film frame by frame and encode it with ffmpeg.
//
//   npm run dev                       (in another terminal), then:
//   npm run record -- [--url http://localhost:5173] [--city hyderabad] [--fps 30]
//                     [--size 1920x1080] [--gl gpu|swiftshader] [--out ../out/x.mp4]
//
// Every frame is rendered on demand through window.goldenHour.seek(t), so the
// video is smooth however slow the renderer is. Needs ffmpeg on PATH and a
// Chromium (CHROME env var, else the Playwright copy in ~/.cache/ms-playwright).
import { spawn } from 'node:child_process';
import { globSync, mkdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, resolve } from 'node:path';
import puppeteer from 'puppeteer-core';

const arg = (name, fallback) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : fallback;
};
const url = arg('url', 'http://localhost:5173');
const city = arg('city', 'hyderabad');
const fps = Number(arg('fps', '30'));
const [width, height] = arg('size', '1920x1080').split('x').map(Number);
const gl = arg('gl', 'gpu');
const out = resolve(arg('out', `../out/golden-hour-${city}.mp4`));

const chrome = process.env.CHROME
  ?? globSync(`${homedir()}/.cache/ms-playwright/chromium-*/chrome-linux64/chrome`).sort().at(-1);
if (!chrome) throw new Error('No Chromium found: set CHROME=/path/to/chrome');

const glArgs = gl === 'gpu'
  ? ['--use-gl=angle', '--use-angle=gl-egl', '--ignore-gpu-blocklist', '--enable-gpu'] // Vulkan gave no WebGL2 here
  : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
const browser = await puppeteer.launch({
  executablePath: chrome,
  headless: true,
  args: [...glArgs, `--window-size=${width},${height}`, '--hide-scrollbars'],
});
const page = await browser.newPage();
await page.setViewport({ width, height, deviceScaleFactor: 1 });
page.on('pageerror', (e) => console.error('page error:', e.message));
await page.goto(`${url}/?mode=film&play=0&city=${city}`, { waitUntil: 'load' });
await page.waitForSelector('body[data-ready=true]', { timeout: 120000 });

const renderer = await page.evaluate(() => {
  const c = document.createElement('canvas').getContext('webgl2');
  const info = c?.getExtension('WEBGL_debug_renderer_info');
  return info ? c.getParameter(info.UNMASKED_RENDERER_WEBGL) : 'unknown';
});
const seconds = await page.evaluate(() => window.goldenHour.seconds);
const frames = Math.round(seconds * fps);
console.log(`renderer: ${renderer}\n${frames} frames at ${width}x${height}, ${fps} fps -> ${out}`);

mkdirSync(dirname(out), { recursive: true });
const ffmpeg = spawn('ffmpeg', [
  '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-i', '-',
  '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out,
], { stdio: ['pipe', 'inherit', 'inherit'] });
const done = new Promise((ok, fail) => ffmpeg.on('close', (code) => (code === 0 ? ok() : fail(new Error(`ffmpeg exited ${code}`)))));

const started = Date.now();
for (let i = 0; i < frames; i++) {
  await page.evaluate((t) => window.goldenHour.seek(t), i / fps);
  const png = await page.screenshot({ type: 'png' });
  if (!ffmpeg.stdin.write(png)) await new Promise((r) => ffmpeg.stdin.once('drain', r));
  if (i % fps === 0) process.stdout.write(`\r${i}/${frames} (${((Date.now() - started) / 1000).toFixed(0)} s)`);
}
ffmpeg.stdin.end();
await done;
await browser.close();
console.log(`\ndone in ${((Date.now() - started) / 1000).toFixed(0)} s: ${out}`);
