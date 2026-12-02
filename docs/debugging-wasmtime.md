# Wasmtime core WASI debugger qualification

The qualified host is Linux x86-64 with Wasmtime 39.0.0 at revision
`56b81c98a2b4bfea4e7b1d6ac8f2e4196dc83fc1` and LLDB 23.1.3. The build uses
Binaryen 133 and WABT 1.0.42. [Setup and commands](dew-debugger.md#core-wasi-on-linux-x86-64)

The linker marks each retained Dew source location before merge. It checks
the function identity and decoded instruction boundaries afterward, then
builds DWARF against offsets relative to the final Code section payload.
Dew-built provider modules have their own marker and source identities.
The command carries the final runtime, application, root, and provider
memory identities without publishing them as application exports.

The service uses stopped-process reads through LLDB. Memory handles identify
an instance and final memory index and expire at resume. Each read reacquires
the memory definition and current extent. The pinned Wasmtime VMContext
layout supplies these definitions. The debug checked-failure hook saves the
code in private guest memory before normal diagnostic output and exit.
[Wasmtime VMContext offsets](https://github.com/bytecodealliance/wasmtime/blob/v39.0.0/crates/environ/src/vmoffsets.rs)

Dew serial-task events keep the ordinary Wasm call stack. The adapter records
monotonic IDs on spawn, follows the real child frame, and retains up to 128
joined records. Completion retains the result and clears selectable frames
for that task. The checked owner context stays live across the nested call,
so the suspended parent's checked values can be read independently of the
current child source frame. Debug boundary writes occur during ordinary
execution before the debugger reads those values.

Debug launches disable Wasmtime's compiled-code cache. In a cold-cache probe,
the JIT image retained a native breakpoint byte and a later standalone run
trapped. Prewarming the cache outside LLDB did not reproduce the defect. This
is a Wasmtime runtime issue. The host also uses one Tokio worker and disables
parallel compilation. With the defaults, Linux LLDB's remote server sometimes
failed to resume an exited host thread. Twelve controlled runs with both
settings passed the memory reads and exit check. This is debugger-service
resume behavior. [Wasmtime native debugging](https://github.com/bytecodealliance/wasmtime/blob/v39.0.0/docs/examples-debugging-native-debugger.md)

| Tests | Evidence command |
| --- | --- |
| Both compilers and both debug profiles, final DWARF, original paths, stock LLDB source steps, scalar and caller values | `python3 -u scripts/check_wasm_debug.py --wasmtime "$(mise which wasmtime)"` |
| Dew DAP launch, stopped reads, stale handles, independent memories at the same offset, growth, WASI host call, linked Dew provider, callback, checked and hardware failures, typed root and array values, bounded serial-task history | Same command |
| VS Code 1.148.0 build, source stop, step, watch, and exit in a clean profile | `python3 -u scripts/check_vscode_debugger.py --code "$code" --wasmtime "$(mise which wasmtime)" --timeout 180 --event-timeout 45` |
| Release output fixtures and self-host source model | `python3 scripts/check_debug_model.py --baseline-build build/debug-p0/release-baseline/build` |
| Release WASI and Facet runtime, cross-emitter parity, native and Wasm reproducible self-host builds | `just check-wasm-runtime check-output-parity check-self-host-native-rebuild` |

The stock debugger exposes native JIT instruction steps. The Dew adapter
offers Dew source steps. This qualification covers local core WASI launches.
