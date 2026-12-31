#!/usr/bin/env node
/**
 * Split Astro's static `dist/` output into two deployable site roots:
 *   - `dist/`       -> https://dewdrop.sh       (main site + /docs/* redirects)
 *   - `dist-docs/`  -> https://docs.dewdrop.sh  (standalone documentation site)
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const websiteRoot = path.resolve(__dirname, '..');
const distDir = path.join(websiteRoot, 'dist');
const docsSrcDir = path.join(distDir, 'docs');
const distDocsDir = path.join(websiteRoot, 'dist-docs');
const DOCS_ORIGIN = 'https://docs.dewdrop.sh';

function redirectHtml(targetUrl) {
  return `<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta http-equiv="refresh" content="0; url=${targetUrl}" />
    <link rel="canonical" href="${targetUrl}" />
    <title>Redirecting to ${targetUrl}</title>
    <script>window.location.replace(${JSON.stringify(targetUrl)});</script>
  </head>
  <body>
    <p>Redirecting to <a href="${targetUrl}">${targetUrl}</a>…</p>
  </body>
</html>
`;
}

function collectNestedRoutes(rootDir, relPrefix = '') {
  const routes = [];
  for (const entry of fs.readdirSync(rootDir, { withFileTypes: true })) {
    if (!entry.isDirectory()) continue;
    const rel = relPrefix ? `${relPrefix}/${entry.name}` : entry.name;
    const full = path.join(rootDir, entry.name);
    if (fs.existsSync(path.join(full, 'index.html'))) {
      routes.push(rel);
    }
    routes.push(...collectNestedRoutes(full, rel));
  }
  return routes;
}

if (!fs.existsSync(docsSrcDir)) {
  console.error('[split-docs] Missing dist/docs — run `astro build` first.');
  process.exit(1);
}

// 1. Assemble standalone docs.dewdrop.sh root in dist-docs/
fs.rmSync(distDocsDir, { recursive: true, force: true });
fs.mkdirSync(distDocsDir, { recursive: true });

for (const shared of ['_astro', 'favicon.svg', 'favicon.ico', 'apple-touch-icon.png', 'dewdrop.svg', 'dewdrop-192.png', 'dewdrop-512.png', 'search-index.json']) {
  const src = path.join(distDir, shared);
  if (fs.existsSync(src)) {
    fs.cpSync(src, path.join(distDocsDir, shared), { recursive: true });
  }
}

for (const entry of fs.readdirSync(docsSrcDir, { withFileTypes: true })) {
  const src = path.join(docsSrcDir, entry.name);
  const dst = path.join(distDocsDir, entry.name);
  fs.cpSync(src, dst, { recursive: true });
}

const routeSlugs = collectNestedRoutes(distDocsDir);

// 2. Replace dist/docs/* on the main site with lightweight redirects to docs.dewdrop.sh
fs.rmSync(docsSrcDir, { recursive: true, force: true });
fs.mkdirSync(docsSrcDir, { recursive: true });
fs.writeFileSync(path.join(docsSrcDir, 'index.html'), redirectHtml(`${DOCS_ORIGIN}/`));
for (const slug of routeSlugs) {
  const slugDir = path.join(docsSrcDir, ...slug.split('/'));
  fs.mkdirSync(slugDir, { recursive: true });
  fs.writeFileSync(path.join(slugDir, 'index.html'), redirectHtml(`${DOCS_ORIGIN}/${slug}/`));
}

console.log(
  `[split-docs] built docs.dewdrop.sh bundle (${routeSlugs.length} chapter & stdlib routes) -> dist-docs/ and wrote redirects in dist/docs/`,
);
