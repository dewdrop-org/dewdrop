/**
 * The playground's Web Worker: compile the files, run the result, report back.
 * `build.mjs` bundles this into `dist/js/engine.js`, so URLs are relative to `js/`.
 *
 * In:  { type: 'load', module? } | { type: 'run', files, args, wat }
 * Out: { type: 'ready', module } | { type: 'built', ms } | { type: 'done', … }
 */

import { compileInBrowser } from './wasm-compiler';
import { runCompiledWasm } from './dew-runner';
import { preparePolyglotBuild, remapCompilerDiagnostics } from './polyglot-runtime';

declare function importScripts(url: string): void;

// 16 MB, or 4 MB zipped. Zipped ahead of time, so it does not depend on the host.
// Some hosts unzip .gz on the way, hence the look at the first bytes.
const unzip = (bytes: ArrayBuffer): ArrayBuffer | Promise<ArrayBuffer> => {
  const [a, b] = new Uint8Array(bytes, 0, 2);
  if (a !== 0x1f || b !== 0x8b) return bytes;
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
};

let compiler: Promise<WebAssembly.Module> | undefined;

const load = () => {
  compiler ??= fetch('../wasm/dewdrop.wasm.gz')
    .then((r) => {
      if (!r.ok) throw new Error(`The compiler did not download (HTTP ${r.status}).`);
      return r.arrayBuffer();
    })
    .then(unzip)
    .then((bytes) => WebAssembly.compile(bytes))
    .then((module) => {
      postMessage({ type: 'ready', module });
      return module;
    })
    .catch((error) => {
      compiler = undefined; // so the next edit tries the download again
      throw error;
    });
  return compiler;
};

let wabt: Promise<any> | undefined;

const toText = async (bytes: Uint8Array): Promise<string> => {
  if (!wabt) {
    importScripts('wabt.js');
    wabt = (self as any).WabtModule();
  }
  const module = (await wabt).readWasm(bytes, {
    readDebugNames: true, multi_memory: true, simd: true, bulk_memory: true, multi_value: true,
    sign_extension: true, mutable_globals: true, sat_float_to_int: true, reference_types: true,
    tail_call: true, threads: true, extended_const: true,
  });
  try {
    module.applyNames();
    return module.toText({ foldExprs: false, inlineExport: true });
  } finally {
    module.destroy();
  }
};

onmessage = async ({ data }: MessageEvent) => {
  try {
    if (data.type === 'load') {
      if (data.module) compiler = Promise.resolve(data.module);
      await load();
      return;
    }

    const wasmModule = await load();
    const args: string[] = data.args;
    const build = await preparePolyglotBuild({ workspaceFiles: data.files, proveMode: args.some((arg) => arg.startsWith('--prove')) });
    if (build.preprocessDiagnostics.length) {
      postMessage({ type: 'done', code: 1, problems: build.preprocessDiagnostics, text: '' });
      return;
    }

    const out = await compileInBrowser({ args: ['--target=wasm32-unknown', ...args, ...build.sources], files: build.files, wasmModule });
    const problems = remapCompilerDiagnostics(out.diagnostics, build.cLineMaps);
    if (out.exitCode) {
      postMessage({ type: 'done', code: out.exitCode, problems, text: out.stderr, built: out.elapsedMs });
      return;
    }

    // The listing comes before `built`, which starts the clock on the program itself.
    const wat = data.wat ? await toText(out.artifact) : undefined;
    postMessage({ type: 'built', ms: out.elapsedMs });
    const run = await runCompiledWasm(out.artifact);
    postMessage({ type: 'done', ran: true, code: run.exitCode, problems, text: run.stdoutText + run.stderrText, trap: run.trapMessage, built: out.elapsedMs, wat });
  } catch (error: any) {
    postMessage({ type: 'done', code: 1, problems: [], text: String(error?.message ?? error), broken: true });
  }
};
