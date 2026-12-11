// Tiny static server + frame sink. Frames are POSTed as raw RGBA bytes and
// handed to a consumer callback in order (the renderer drives frames serially).
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.ttf': 'font/ttf',
  '.otf': 'font/otf', '.wasm': 'application/wasm' };

export function startServer(root, onFrame) {
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, 'http://x');
    if (req.method === 'POST' && url.pathname === '/__frame') {
      const chunks = [];
      req.on('data', c => chunks.push(c));
      req.on('end', async () => {
        try { await onFrame(Buffer.concat(chunks), Number(url.searchParams.get('i'))); res.end('ok'); }
        catch (e) { res.statusCode = 500; res.end(String(e)); }
      });
      return;
    }
    const p = path.join(root, decodeURIComponent(url.pathname));
    if (!p.startsWith(root)) { res.statusCode = 403; return res.end(); }
    fs.readFile(p, (err, data) => {
      if (err) { res.statusCode = 404; return res.end('not found'); }
      res.setHeader('Content-Type', MIME[path.extname(p)] || 'application/octet-stream');
      res.setHeader('Cache-Control', 'no-store');
      res.end(data);
    });
  });
  return new Promise(r => server.listen(0, '127.0.0.1', () => r(server)));
}
