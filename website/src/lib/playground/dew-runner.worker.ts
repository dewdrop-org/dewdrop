/// <reference lib="webworker" />
import { runCompiledWasm, type ExecutionResult } from './dew-runner';

export interface DewWorkerRequest {
  id: number;
  wasmBytes: Uint8Array;
}

export type DewWorkerResponse =
  | { id: number; ok: true; result: ExecutionResult }
  | { id: number; ok: false; error: string };

self.addEventListener('message', async (event: MessageEvent<DewWorkerRequest>) => {
  const { id, wasmBytes } = event.data;
  try {
    const result = await runCompiledWasm(wasmBytes);
    const reply: DewWorkerResponse = { id, ok: true, result };
    self.postMessage(reply);
  } catch (err) {
    const reply: DewWorkerResponse = {
      id,
      ok: false,
      error: err instanceof Error ? err.message : String(err),
    };
    self.postMessage(reply);
  }
});
