// 逐帧渲染 three.js 场景为 PNG。
// node tools/render3d.js scenes/title/index.html build/title_frames 300 [fps=25]
// 页面需要暴露 window.ready (Promise) 和 window.renderAt(t秒)。
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const [, , page_rel, outDir, nFramesArg, fpsArg, startArg] = process.argv;
const nFrames = parseInt(nFramesArg, 10);
const fps = parseFloat(fpsArg || '25');
const start = parseInt(startArg || '0', 10);

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json',
  '.ttf': 'font/ttf', '.png': 'image/png', '.jpg': 'image/jpeg' };

const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) {
    res.writeHead(404); res.end(); return;
  }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
  fs.createReadStream(p).pipe(res);
});

(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const port = server.address().port;
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 768, height: 576 } });
  page.on('console', m => console.log('[page]', m.text()));
  page.on('pageerror', e => { console.error('[pageerror]', e); process.exit(1); });
  await page.goto(`http://127.0.0.1:${port}/${page_rel}`);
  await page.evaluate(() => window.ready);
  const t0 = Date.now();
  for (let i = start; i < nFrames; i++) {
    const url = await page.evaluate(t => window.renderAt(t), i / fps);
    const b64 = url.slice(url.indexOf(',') + 1);
    fs.writeFileSync(path.join(outDir, `f${String(i).padStart(5, '0')}.png`), Buffer.from(b64, 'base64'));
    if (i % 50 === 0) console.log(`frame ${i}/${nFrames}  ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  }
  await browser.close();
  server.close();
  console.log('done', nFrames - start, 'frames');
})();
