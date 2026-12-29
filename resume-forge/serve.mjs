/* ============================================================
 * ResumeForge 静态服务：零依赖，可直接在服务器跑，也用于本地预览
 *   node serve.mjs [--port 8787] [--root .]
 * 特性：正确 MIME、长缓存（assets）、html 不缓存、gzip、目录索引、404 页
 * ============================================================ */
import { createServer } from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import { extname, join, resolve, sep } from 'node:path';
import { gzipSync } from 'node:zlib';

const argv = process.argv.slice(2);
function opt(name, def) {
  const i = argv.indexOf('--' + name);
  return i >= 0 && argv[i + 1] ? argv[i + 1] : def;
}

const ROOT = resolve(opt('root', '.'));
const PORT = Number(opt('port', process.env.PORT || 8787));
const HOST = opt('host', process.env.HOST || '0.0.0.0');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.txt': 'text/plain; charset=utf-8',
  '.md': 'text/markdown; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
  '.webmanifest': 'application/manifest+json; charset=utf-8',
  '.woff2': 'font/woff2',
  '.woff': 'font/woff',
};
const COMPRESS = /^(text|application\/(json|xml)|image\/svg)/;
const LONG_CACHE = /^\/(assets|mp\/mp)/;

function safePath(urlPath) {
  const p = decodeURIComponent(urlPath.split('?')[0]);
  let target = resolve(join(ROOT, p));
  if (target !== ROOT && !target.startsWith(ROOT + sep)) return null;
  return target;
}

async function resolveFile(target) {
  try {
    const st = await stat(target);
    if (st.isDirectory()) {
      const idx = join(target, 'index.html');
      const st2 = await stat(idx);
      return { file: idx, size: st2.size };
    }
    return { file: target, size: st.size };
  } catch (e) {
    return null;
  }
}

const server = createServer(async (req, res) => {
  const urlPath = req.url || '/';
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    res.writeHead(405, { Allow: 'GET, HEAD' });
    res.end();
    return;
  }

  const target = safePath(urlPath);
  if (!target) { res.writeHead(400); res.end('bad path'); return; }

  const found = await resolveFile(target);
  if (!found) {
    const err = await resolveFile(join(ROOT, '404.html'));
    if (err) {
      const body = await readFile(err.file);
      res.writeHead(404, { 'Content-Type': MIME['.html'], 'Content-Length': Buffer.byteLength(body) });
      res.end(req.method === 'HEAD' ? undefined : body);
      return;
    }
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('404');
    return;
  }

  const ext = extname(found.file).toLowerCase();
  const type = MIME[ext] || 'application/octet-stream';
  const body = await readFile(found.file);

  const headers = {
    'Content-Type': type,
    'X-Content-Type-Options': 'nosniff',
    'Cache-Control': LONG_CACHE.test(urlPath)
      ? 'public, max-age=604800, immutable'
      : ext === '.html' ? 'no-cache' : 'public, max-age=86400',
  };

  const acceptGzip = /\bgzip\b/.test(req.headers['accept-encoding'] || '');
  let payload = body;
  if (acceptGzip && COMPRESS.test(type) && body.length > 900) {
    payload = gzipSync(body, { level: 9 });
    headers['Content-Encoding'] = 'gzip';
    headers['Vary'] = 'Accept-Encoding';
  }
  headers['Content-Length'] = payload.length;

  res.writeHead(200, headers);
  res.end(req.method === 'HEAD' ? undefined : payload);
});

server.listen(PORT, HOST, () => {
  process.stdout.write(`ResumeForge static server: http://127.0.0.1:${PORT}\nroot=${ROOT}\n`);
});
