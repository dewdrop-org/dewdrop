#!/usr/bin/env node
// Run everything the site offers to run, through the built engine: npm run build && npm test
// Every language pair, each playground example, and each docs sample with a "Run it" link.

import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const dist = path.join(import.meta.dirname, 'dist');
const read = (...p) => fs.readFileSync(path.join(dist, ...p), 'utf8');

let settle;
const worker = {
  WebAssembly, TextEncoder, TextDecoder, DecompressionStream, Blob, Response, performance, console, setTimeout, clearTimeout,
  fetch: async (url) => new Response(fs.readFileSync(path.join(dist, 'js', url))),
  importScripts: (name) => vm.runInContext(read('js', name), worker),
  postMessage: (data) => { if (data.type === 'done') settle(data); },
};
worker.self = worker;
vm.runInContext(read('js', 'engine.js'), vm.createContext(worker));
const run = (files, prove) => new Promise((resolve) => {
  settle = resolve;
  worker.onmessage({ data: { type: 'run', files, args: ['--opt=release', ...(prove ? ['--prove'] : [])], wat: true } });
});

const page = vm.createContext({});
vm.runInContext(`${read('js', 'langs.js')}\n${read('js', 'playground.js').split('\n(() => {')[0]}\nglobalThis.all = { LANGS, EXAMPLES };`, page);
const { LANGS, EXAMPLES } = page.all;

const unescape = (html) => html.replace(/<\/?\w+>/g, '').replaceAll('&lt;', '<').replaceAll('&gt;', '>').replaceAll('&amp;', '&');
const PRE = /<pre data-file="([^"]+)">([\s\S]*?)<\/pre>/g, TOGETHER = /<div class="together">([\s\S]*?)<\/div>/g;
const files = (html) => Object.fromEntries([...html.matchAll(PRE)].map(([, name, code]) => [name, `${unescape(code)}\n`]));
const docs = read('docs.html');
const samples = [...[...docs.matchAll(TOGETHER)].map(([, html]) => files(html)), ...[...docs.replace(TOGETHER, '').matchAll(PRE)].map(([html]) => files(html))];

const cases = [
  ...LANGS.flatMap((main) => LANGS.filter((lib) => lib !== main).map((lib) => ({
    name: `${main.name} calls ${lib.name}`, want: '42',
    files: { [`main.${main.ext}`]: `${main.main}\n`, [`area.${lib.ext}`]: `${lib.lib}\n` },
  }))),
  ...Object.entries(EXAMPLES).map(([name, code]) => ({ name: `example ${name}`, files: code })),
  ...samples.map((code, n) => ({ name: `docs sample ${n + 1}`, files: code })),
];

let failed = 0;
for (const { name, files: code, want } of cases) {
  const text = Object.values(code).join('\n'), stops = text.includes('exit code 70');
  const got = await run(code, /^\s*(requires|returns\s*\(|invariant)/m.test(text));
  try {
    assert(got.ran, got.text || JSON.stringify(got.problems));
    assert.equal(Boolean(got.trap), stops, got.trap ?? 'should have stopped');
    if (want) assert.equal(got.text.trim() || String(got.code), want);
    assert.match(got.wat, /^\(module/);
  } catch (error) {
    failed += 1;
    console.error(`FAIL ${name}: ${error.message}`);
  }
}
console.log(`${cases.length - failed} of ${cases.length} passed`);
process.exit(failed ? 1 : 0);
