// Renderiza un reel: node render.mjs pagina.html tiempos.json voz.wav salida.mp4 [desde hasta]
// Antes de pintar, mezcla voz, música y efectos (mezclar.py) con los momentos que define la página.
// Abre la página en Chromium sin ventana, pinta cada fotograma (30 fps, 1080x1920) y lo une con la voz.
import { createRequire } from 'module';
import { spawn, spawnSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import { pathToFileURL } from 'url';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const [html, tiemposPath, voz, salida, desdeArg, hastaArg] = process.argv.slice(2);
const FPS = 30, W = 1080, H = 1920;
const tiempos = JSON.parse(fs.readFileSync(tiemposPath, 'utf8'));
const desde = desdeArg ? +desdeArg : 0;
const hasta = hastaArg ? +hastaArg : tiempos.duracion;
const muestra = salida.endsWith('.jpg'); // modo foto: un solo fotograma en t = desde

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
page.on('console', (m) => { if (m.type() === 'error') console.error('[página]', m.text()); });
page.on('pageerror', (e) => console.error('[página]', e.message));
await page.addInitScript((t) => { window.TIEMPOS = t; }, tiempos);
await page.goto(pathToFileURL(path.resolve(html)).href);
await page.waitForFunction(() => window.listo === true, null, { timeout: 120000 });

if (muestra) {
  // Varias fotos: desde = "1,4.5,9" -> salida_1.jpg, salida_4.5.jpg...
  for (const t of String(desdeArg || '0').split(',').map(Number)) {
    await page.evaluate((t) => window.pintar(t), t);
    await page.screenshot({ path: salida.replace(/\.jpg$/, `_${t}.jpg`), type: 'jpeg', quality: 80 });
  }
  await browser.close();
  process.exit(0);
}

// Audio: voz + música + efectos (los momentos los define la página)
const efectos = await page.evaluate(() => (window.efectosLista ? window.efectosLista() : null));
let audio = voz;
if (efectos) {
  const ef = salida.replace(/\.mp4$/, '.efectos.json');
  audio = salida.replace(/\.mp4$/, '.mezcla.wav');
  fs.writeFileSync(ef, JSON.stringify(efectos, null, 1));
  const kit = path.dirname(new URL(import.meta.url).pathname);
  const r = spawnSync('python3', [path.join(kit, 'mezclar.py'), voz, ef, efectos.estilo, audio], { stdio: 'inherit' });
  if (r.status !== 0) throw new Error('Falló la mezcla de audio');
}

const total = Math.round((hasta - desde) * FPS);
const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
  '-ss', String(desde), '-t', String(hasta - desde), '-i', audio,
  '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11',
  '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', String(FPS),
  '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest', '-movflags', '+faststart', salida],
  { stdio: ['pipe', 'inherit', 'inherit'] });

const t0 = Date.now();
for (let f = 0; f < total; f++) {
  const t = desde + f / FPS;
  await page.evaluate((t) => window.pintar(t), t);
  const buf = await page.screenshot({ type: 'jpeg', quality: 92 });
  if (!ff.stdin.write(buf)) await new Promise((ok) => ff.stdin.once('drain', ok));
  if (f % 150 === 0) console.log(`fotograma ${f}/${total} (${((Date.now() - t0) / 1000).toFixed(0)} s)`);
}
ff.stdin.end();
await new Promise((ok) => ff.on('close', ok));
await browser.close();
console.log('Listo:', salida);
