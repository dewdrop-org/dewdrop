#!/usr/bin/env node
// Assemble dist/, the folder that gets uploaded: node build.mjs [--serve]
//
//   public/                        the site, copied as it is
//   engine/engine.ts               bundled to js/engine.js
//   ../build/language-service/     dewdrop.wasm, gzipped (from `just language-service`)
//   ../stdlib/                     the runtime files the playground adds to a build
//   ../scripts/install.{sh,ps1}    the installers the home page points at
//   ../benchmarks/**/RESULTS*.md   turned into js/bench-data.js by bench-data.mjs

import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import zlib from 'node:zlib';
import { build } from 'esbuild';
import { writeBenchData } from './bench-data.mjs';

const here = import.meta.dirname, repo = path.join(here, '..'), dist = path.join(here, 'dist');
const from = (...p) => path.join(repo, ...p), to = (...p) => path.join(dist, ...p);

const compiler = from('build', 'language-service', 'dewdrop.wasm');
if (!fs.existsSync(compiler)) {
  console.error('build/language-service/dewdrop.wasm is missing. Run `just language-service` in the repo first.');
  process.exit(1);
}

// The benchmarks page reads its numbers from the results files in this commit.
writeBenchData();

fs.rmSync(dist, { recursive: true, force: true });
fs.cpSync(path.join(here, 'public'), dist, { recursive: true });
fs.mkdirSync(to('wasm'));

await build({ entryPoints: [path.join(here, 'engine', 'engine.ts')], outfile: to('js', 'engine.js'), bundle: true, format: 'iife', target: 'es2022', minify: true, logLevel: 'warning' });

// The compiler and its runtime files have to come from the same commit.
fs.writeFileSync(to('wasm', 'dewdrop.wasm.gz'), zlib.gzipSync(fs.readFileSync(compiler), { level: 9 }));
for (const name of ['rust_rt.dew', 'k1_rt.dew', 'zig_rt.dew']) fs.copyFileSync(from('stdlib', name), to('wasm', name));

const text = (...p) => fs.readFileSync(from(...p), 'utf8');
const bundle = (name, files) => fs.writeFileSync(to('wasm', name), JSON.stringify(Object.fromEntries(files)));
bundle('c-libc.json', fs.readdirSync(from('stdlib')).sort()
  .filter((name) => /^libc_.*\.dew$/.test(name) || name === 'math.dew' || name === 'time.dew')
  .map((name) => [name, text('stdlib', name)]));
bundle('c-headers.json', fs.readdirSync(from('stdlib', 'libc', 'include'), { recursive: true }).sort()
  .filter((name) => name.endsWith('.h'))
  .map((name) => [name.replaceAll('\\', '/'), text('stdlib', 'libc', 'include', name)]));

for (const name of ['install.sh', 'install.ps1']) fs.copyFileSync(from('scripts', name), to(name));

// Addresses from the previous site that people may have linked to.
const MOVED = {
  docs: '/docs.html',
  playground: '/playground.html',
  downloads: '/docs.html#install',
  changelog: 'https://github.com/dewdrop-org/dewdrop/releases',
};
for (const [old, now] of Object.entries(MOVED)) {
  fs.mkdirSync(to(old));
  fs.writeFileSync(to(old, 'index.html'), `<!doctype html>\n<meta charset="utf-8">\n<title>Moved</title>\n<meta http-equiv="refresh" content="0; url=${now}">\n<link rel="canonical" href="${new URL(now, 'https://dewdrop.sh')}">\n<a href="${now}">This page moved</a>\n`);
}

const size = fs.readdirSync(dist, { recursive: true, withFileTypes: true }).filter((f) => f.isFile()).reduce((sum, f) => sum + fs.statSync(path.join(f.parentPath, f.name)).size, 0);
console.log(`Built dist/, ${(size / 1e6).toFixed(1)} MB`);

if (process.argv.includes('--serve')) {
  const TYPES = { html: 'text/html', css: 'text/css', js: 'text/javascript', json: 'application/json', svg: 'image/svg+xml', png: 'image/png', woff2: 'font/woff2' };
  const port = Number(process.env.PORT ?? 8000);
  http.createServer((req, res) => {
    let file = path.join(dist, decodeURIComponent(new URL(req.url, 'http://x').pathname));
    if (file.startsWith(dist) && fs.statSync(file, { throwIfNoEntry: false })?.isDirectory()) file = path.join(file, 'index.html');
    if (!file.startsWith(dist) || !fs.existsSync(file)) { res.writeHead(404).end('Not found'); return; }
    res.writeHead(200, { 'content-type': TYPES[path.extname(file).slice(1)] ?? 'application/octet-stream', 'cache-control': 'no-store' });
    fs.createReadStream(file).pipe(res);
  }).listen(port, '127.0.0.1', () => console.log(`http://localhost:${port}`));
}
