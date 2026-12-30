/// <reference lib="webworker" />
import { compileInBrowser, loadBrowserCompiler, type CompileResult } from './wasm-compiler';

export interface CompilerWorkerRequest {
  id: number;
  args: string[];
  files: Record<string, string>;
  wasmUrl?: string;
}

export type CompilerWorkerResponse =
  | { id: number; ok: true; result: CompileResult }
  | { id: number; ok: false; error: string };

self.addEventListener('message', async (event: MessageEvent<CompilerWorkerRequest>) => {
  const { id, args, files, wasmUrl } = event.data;
  try {
    const wasmModule = await loadBrowserCompiler(wasmUrl);
    const result = await compileInBrowser({ args, files, wasmModule });
    const reply: CompilerWorkerResponse = { id, ok: true, result };
    if (result.artifact.byteLength > 0) {
      self.postMessage(reply, [result.artifact.buffer]);
    } else {
      self.postMessage(reply);
    }
  } catch (err) {
    const reply: CompilerWorkerResponse = {
      id,
      ok: false,
      error: err instanceof Error ? err.message : String(err),
    };
    self.postMessage(reply);
  }
});
