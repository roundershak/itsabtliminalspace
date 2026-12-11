#!/usr/bin/env node
// Deterministic frame renderer: headless Chromium (software WebGL) -> raw RGBA -> ffmpeg/x264.
// Usage: node engine/render.mjs --scene projects/x/scene.js --format vertical --out file.mp4
//        [--fps 30] [--start 0] [--end N] [--scale 1] [--timeline t.json] [--still 4.5 --png out.png]
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startServer } from './server.mjs';
// Use the project's playwright if installed, else the machine-wide one (pre-installed browser).
const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require(process.env.PLAYWRIGHT_PATH || '/opt/node-tools/node_modules/playwright')); }

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = Object.fromEntries(process.argv.slice(2).reduce((a, v, i, arr) => {
  if (v.startsWith('--')) a.push([v.slice(2), arr[i + 1] && !arr[i + 1].startsWith('--') ? arr[i + 1] : true]);
  return a; }, []));
const FORMATS = { vertical: [1080, 1920], horizontal: [1920, 1080] };
const format = args.format || 'vertical';
const scale = Number(args.scale || 1);
const [W, H] = FORMATS[format].map(v => Math.round(v * scale / 2) * 2);
const fps = Number(args.fps || 30);
const timeline = args.timeline ? JSON.parse(fs.readFileSync(args.timeline, 'utf8')) : null;
const params = args.params ? JSON.parse(args.params) : {};

let ff = null, frameCount = 0, stillPath = null;
async function onFrame(buf) {
  if (stillPath) { // single PNG still
    const p = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${W}x${H}`, '-i', '-', '-vf', 'vflip', stillPath]);
    p.stdin.end(buf); await new Promise(r => p.on('close', r)); return;
  }
  frameCount++;
  if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
}

const server = await startServer(ROOT, onFrame);
const port = server.address().port;
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--disable-gpu-vsync'] });
const page = await browser.newPage({ viewport: { width: Math.min(W, 1920), height: Math.min(H, 1920) } });
const seen = new Map();
page.on('console', m => { const t = m.text(); if (t.includes('GPU stall')) return; if (m.type() === 'error' || m.type() === 'warning' || args.verbose) { const n = (seen.get(t) || 0) + 1; seen.set(t, n); if (n <= 2) console.log('[page]', t.slice(0, 4000)); } });
page.on('pageerror', e => { console.error('[pageerror]', e); process.exit(1); });
const cfg = { width: W, height: H, format, fps, scene: '/' + args.scene, timeline, params };
await page.goto(`http://127.0.0.1:${port}/engine/stage.html#` + encodeURIComponent(JSON.stringify(cfg)));
await page.waitForFunction(() => window.__ready === true, null, { timeout: 300000 });
const duration = await page.evaluate(() => window.__duration);
if (args.events) { fs.writeFileSync(args.events, JSON.stringify({ duration, events: await page.evaluate(() => window.__events) }, null, 1)); console.log('events ->', args.events); if (args['events-only']) { await browser.close(); server.close(); process.exit(0); } }

if (args.still !== undefined) {
  for (const s of String(args.still).split(',')) {
    stillPath = (args.png || 'still.png').replace('%t', s);
    await page.evaluate(i => window.__renderFrame(i), Math.round(Number(s) * fps));
    console.log('still', stillPath);
  }
} else {
  const total = Math.round(duration * fps);
  const start = Number(args.start || 0), end = Math.min(Number(args.end || total), total);
  ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${W}x${H}`, '-r', String(fps), '-i', '-',
    '-vf', 'vflip,format=yuv420p', '-c:v', 'libx264', '-preset', args.preset || 'slow', '-crf', String(args.crf || 16),
    '-tune', 'grain', '-x264-params', 'aq-mode=3', '-movflags', '+faststart', args.out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const t0 = Date.now();
  for (let i = start; i < end; i++) {
    await page.evaluate(i => window.__renderFrame(i), i);
    if ((i - start) % 30 === 0) {
      const el = (Date.now() - t0) / 1000, done = i - start + 1;
      console.log(`frame ${i}/${end}  ${(done / el).toFixed(2)} fps  eta ${((end - i) / (done / el) / 60).toFixed(1)} min`);
    }
  }
  ff.stdin.end();
  await new Promise(r => ff.on('close', r));
  console.log(`wrote ${args.out} (${frameCount} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s)`);
}
await browser.close();
server.close();
