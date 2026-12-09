"""Run the self-built Dew compiler as a WASI command and verify its output."""

if not __debug__:
    raise SystemExit("check_self_host_wasm.py requires assertions; do not run Python with -O")

import argparse
from collections import Counter
import hashlib
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import wasmtime

from check_bootstrap import check_feature_flags, check_target_flags
from build_self_host import combined_source, source_files
from check_self_host_native import (
    CASES, NATIVE_TARGETS, PACKAGE_CASE, REBUILD_CASES, REJECTED, ROOT, SELF_SOURCE, check_source_files, fixture_profile,
)
from link_native import object_sections
from package_source_fixture import prepare_package
from self_host_matrix import native_host_arch, native_host_os

sys.path.insert(0, str(ROOT / "runtime"))
from wasm_host import Host


MATCH = """enum Event { Empty; At(U32); }
fn unpack(event:Event)->U32 { match event { Empty => 0; Event::At(n) => n } }
pub fn two(a:Bool,n:U32)->U32 { if a { unpack(Event::At(n)) } else { unpack(Event::Empty) } }
pub fn dispatch(x:U32)->U32 {
    var value = x;
    let score = match x {
        1, 2 => { value = 3; 2u32 };
        3 => { value = value / 2; 4u32 };
        _ => 1u32;
    };
    value + score
}
pub fn while_return(x:U32)->U32 {
    var i = x;
    while true { if i == 4 { return i; } i = i+1; }
    0
}
"""


def run_wasi(engine, module, source, artifact, diagnostic, arguments=(), preopen=None):
    wasi = wasmtime.WasiConfig()
    sources = (source,) if isinstance(source, Path) else source
    preopen = preopen or sources[0].parent
    wasi.argv = ["dewdrop", *(path.relative_to(preopen).as_posix() for path in sources), *arguments]
    wasi.preopen_dir(str(preopen), "/", fs_mutable=False)
    wasi.stdout_file = str(artifact)
    wasi.stderr_file = str(diagnostic)
    store = wasmtime.Store(engine)
    store.set_wasi(wasi)
    linker = wasmtime.Linker(engine)
    linker.define_wasi()
    exports = linker.instantiate(store, module).exports(store)
    try:
        exports["_start"](store)
        status = 0
    except wasmtime.ExitTrap as exit_call:
        status = exit_call.code
    return status, exports["memory"].data_len(store)


def native_output(compiler, source, artifact, arguments=("-Dtarget=wasm32-wasi",)):
    with source.open("rb") as given, artifact.open("wb") as made:
        subprocess.run((compiler, *arguments), stdin=given, stdout=made, check=True)


def check_match(artifact):
    host = Host(artifact)
    exports = host.instance.exports(host.store)
    for x in range(8):
        assert exports["two"](host.store, 0, x) == 0
        assert exports["two"](host.store, 1, x) == x
        assert exports["dispatch"](host.store, x) == (5 if 1 <= x <= 3 else x + 1)
        assert host.top == 0
    for x in range(5):
        assert exports["while_return"](host.store, x) == 4
        assert host.top == 0


def check_fixtures(compiler, fixtures, runner, directory):
    artifact = directory / "fixture.wasm"
    diagnostic = directory / "stderr"
    for name in CASES:
        expect_output(runner(fixtures / f"{name}.dew", artifact, diagnostic), artifact, diagnostic,
                      fixtures / f"{name}.wasm")
    for name, expected in (("deep-forward", 42), ("deep-types", 0)):
        source = fixtures / f"{name}.dew"
        for compiler_name, compile_module in (
                ("native", lambda: native_output(compiler, source, artifact)),
                ("WASI", lambda: runner(source, artifact, diagnostic))):
            result = compile_module()
            if result is not None and (result[0] != 0 or diagnostic.stat().st_size):
                raise RuntimeError(f"{name}: {compiler_name} compiler failed: {diagnostic.read_text()}")
            host = Host(artifact)
            actual = host.instance.exports(host.store)["main"](host.store)
            if actual != expected:
                raise RuntimeError(f"{name}: {compiler_name} compiler produced main() == {actual}, expected {expected}")
    for name, (text, marker) in REJECTED.items():
        status, _ = runner(fixtures / f"{name}.dew", artifact, diagnostic)
        if marker:
            prefix = text[:text.index(marker)]
            line = prefix.count("\n") + 1
            col = len(prefix.rsplit("\n", 1)[-1]) + 1
            expected = r"--> [^\n]*" + re.escape(f"{name}.dew:{line}:{col}\n")
        else:
            expected = r"--> [^\n]*" + re.escape(f"{name}.dew:") + r"\d+:\d+\n"
        output_text = diagnostic.read_text()
        if status != 1 or artifact.stat().st_size or not re.search(expected, output_text) or "^\n" not in output_text:
            raise RuntimeError(f"{name}: expected a source diagnostic, status {status}, {output_text}")

    match_source = directory / "match.dew"
    match_reference = directory / "match-reference.wasm"
    match_source.write_bytes(MATCH.encode())
    native_output(compiler, match_source, match_reference)
    expect_output(runner(match_source, artifact, diagnostic), artifact, diagnostic, match_reference)
    check_match(artifact)
    free_dot = Host(fixtures / "free-function-dot-call.wasm")
    if free_dot.instance.exports(free_dot.store)["main"](free_dot.store) != 42:
        raise RuntimeError("bootstrap free-function dot call failed")
    expect_output(runner(fixtures / "free-function-dot-call.dew", artifact, diagnostic), artifact, diagnostic,
                  fixtures / "free-function-dot-call.wasm")
    dot_bootstrap = Host(fixtures / "dot-calls.bootstrap.wasm")
    if dot_bootstrap.instance.exports(dot_bootstrap.store)["main"](dot_bootstrap.store) != 42:
        raise RuntimeError("bootstrap dot-calls fixture failed")
    inherent = Host(fixtures / "inherent-method.wasm")
    if inherent.instance.exports(inherent.store)["main"](inherent.store) != 42:
        raise RuntimeError("bootstrap instance call failed")
    print(f"{len(CASES)} Goose reference modules, {len(REJECTED)} invalid inputs and match execution passed")


def check_execution_fixtures(compiler, fixtures, runner, directory):
    artifact = directory / "fixture-output"
    diagnostic = directory / "fixture-stderr"
    for name in REBUILD_CASES:
        source = fixtures / f"{name}.dew"
        for target in ("wasm32-wasi", *NATIVE_TARGETS):
            suffix = "wasm" if target == "wasm32-wasi" else f"{target}.o"
            reference = fixtures / f"{name}.{suffix}"
            arguments = (fixture_profile(name, target),)
            if target != "wasm32-wasi":
                arguments = (*arguments, f"-Dos={native_host_os()}")
            native_output(compiler, source, reference, arguments)
            expect_output(runner(source, artifact, diagnostic, arguments), artifact, diagnostic, reference)
        wasm = fixtures / f"{name}.wasm"
        if name == "simd-fp16":
            payload = wasm.read_bytes()
            for op in (288, 289, 290, 317, 318, 319, 320):
                marker = bytes((253, (op & 127) | 128, op >> 7))
                if marker not in payload:
                    raise RuntimeError(f"missing Wasm FP16 proposal instruction {op:#x}")
        else:
            host = Host(wasm)
            if host.instance.exports(host.store)["main"](host.store) != 42:
                raise RuntimeError(f"{name}: Wasmtime execution fixture failed")
        if name == "prelude":
            bootstrap = Host(fixtures / "prelude.bootstrap.wasm")
            for engine in (bootstrap, host):
                exports = engine.instance.exports(engine.store)
                if any(exports[entry](engine.store) != 42 for entry in ("option", "result")):
                    raise RuntimeError("compiler prelude did not expose both enums")
        if name in ("simd-loops", "return-facts"):
            wat = subprocess.check_output(("wasm-dis", "--enable-multimemory", wasm), text=True)
            export = "unrolled" if name == "simd-loops" else "mu_observer"
            symbol = re.search(rf'\(export "{export}" \(func ([^\s)]+)\)\)', wat).group(1)
            body = re.search(rf'^ \(func {re.escape(symbol)}\s.*?^ \)$', wat, re.M | re.S).group()
            if name == "simd-loops" and ("(loop " in body or "(v128.load " not in wat):
                raise RuntimeError("Dew did not unroll the counted loop or vectorize the byte reduction")
            if name == "simd-loops":
                cycle = re.search(r'\(export "discarded_cycle" \(func ([^\s)]+)\)\)', wat).group(1)
                cycle_body = re.search(rf'^ \(func {re.escape(cycle)}\s.*?^ \)$', wat, re.M | re.S).group()
                if "(i32.const 777)" in cycle_body or "(i32.const 888)" in cycle_body:
                    raise RuntimeError("Dew retained an unused cycle of loop values")
                try:
                    host.instance.exports(host.store)["null_iteration"](host.store)
                except wasmtime.Trap as error:
                    if "null reference" not in str(error):
                        raise
                else:
                    raise RuntimeError("hoisting a loop bound lost its entry null check")
            if name == "return-facts" and ("(i64.const 4294967338)" not in body or not re.search(r'\(call \$\d+\b', body)):
                raise RuntimeError("Dew did not substitute the recursive return fact while retaining the call")
    print("Execution fixtures reproduced on Wasm, x86-64 and AArch64. Baseline Wasm fixtures passed under Wasmtime.")


def expect_output(result, artifact, diagnostic, expected):
    status, memory = result
    if status or diagnostic.stat().st_size or artifact.read_bytes() != expected.read_bytes():
        raise RuntimeError(f"{expected.stem}: output diverged, status {status}, {diagnostic.read_text()}")
    return memory


def check_package(compiler, fixtures, runner, directory):
    preopen = fixtures / PACKAGE_CASE
    sources = prepare_package(preopen)
    artifact = directory / "package-output"
    diagnostic = directory / "package-stderr"

    def compile_files(paths, target):
        flags = (f"-Dtarget={target}",) if target == "wasm32-wasi" else (f"-Dtarget={target}", f"-Dos={native_host_os()}")
        status, _ = runner(paths, artifact, diagnostic, flags, preopen)
        return status, artifact.read_bytes(), diagnostic.read_bytes()

    for target in ("wasm32-wasi", *NATIVE_TARGETS):
        suffix = "wasm" if target == "wasm32-wasi" else f"{target}.o"
        reference = fixtures / f"{PACKAGE_CASE}.{suffix}"
        flags = (f"-Dtarget={target}",) if target == "wasm32-wasi" else (f"-Dtarget={target}", f"-Dos={native_host_os()}")
        with reference.open("wb") as output:
            subprocess.run((compiler, *flags, *sources), stdout=output, check=True)
        status, data, message = compile_files(sources, target)
        if status or message or not data or data != reference.read_bytes():
            raise RuntimeError(f"package sources {target}: status {status}, {message!r}")
    host = Host(fixtures / f"{PACKAGE_CASE}.wasm")
    exports = host.instance.exports(host.store)
    if (exports["main"](host.store) != 42 or exports["twice"](host.store, 21) != 42 or
            "unused" in exports or "plus" in exports):
        raise RuntimeError("package sources produced an incorrect program or ABI exports")


def check_tape_cache(compiler, runner, directory, engine):
    source = directory / "tape-cache.dew"
    source.write_bytes((ROOT / "fixtures" / source.name).read_bytes())
    reference = directory / "tape-cache-reference.wasm"
    artifact = directory / "tape-cache.wasm"
    command = directory / "tape-cache-command.wasm"
    diagnostic = directory / "tape-cache.stderr"
    native_output(compiler, source, reference)
    expect_output(runner(source, artifact, diagnostic), artifact, diagnostic, reference)
    subprocess.run((sys.executable, ROOT / "scripts/link_wasm.py", "--compiler-host",
                    "--runtime-dew", compiler, artifact, command), check=True)
    module = wasmtime.Module.from_file(engine, command)
    probe = directory / "tape-cache-input"
    for mode in range(14):
        probe.write_bytes(bytes([mode]))
        status, _ = run_wasi(engine, module, probe, artifact, diagnostic)
        if mode == 0:
            assert status == 42 and not diagnostic.read_bytes()
        else:
            reason = b"array index out of bounds" if mode == 5 else b"invalid compiler copy range"
            assert status == 70 and reason in diagnostic.read_bytes(), (mode, status, diagnostic.read_bytes())


def check_native_branch_fusion(compiler, directory):
    source = directory / "branch.dew"
    artifact = directory / "branch.o"
    for ty, condition in (("I64", 0x8D), ("U64", 0x83)):  # jge, jae
        source.write_text(
            'freestanding;\nextern "dew.platform" { fn edge(x:U64)->U64 = "edge"; }\n'
            f'export fn early_check(a:{ty}, b:{ty})->U64 {{ if a < b {{ return edge(7); }}; 9 }}\n'
        )
        native_output(compiler, source, artifact, ("-Dtarget=x86_64", "-Dos=linux"))
        _, text = object_sections(artifact.read_bytes(), 62)[".text"]
        # A 64-bit register compare must feed the branch that skips the call.
        # The allocator may keep the right operand in an extended register, and
        # forward branches may encode as either rel32 (0f 8x) or short rel8 (7x).
        fused = rb"[\x48-\x4f][\x39\x3b][\xc0-\xff](?:\x0f" + bytes((condition,)) + rb"|" + bytes((condition - 0x10,)) + rb")"
        assert re.search(fused, text), f"unfused {ty} guard"


def check_tape_dce(compiler, runner, directory):
    source = directory / "tape-dce.dew"
    source.write_bytes((ROOT / "fixtures" / source.name).read_bytes())
    reference = directory / "tape-dce-reference.wasm"
    artifact = directory / "tape-dce.wasm"
    diagnostic = directory / "tape-dce.stderr"
    native_output(compiler, source, reference)
    expect_output(runner(source, artifact, diagnostic), artifact, diagnostic, reference)

    class Probe(Host):
        # Instantiation also fails if the unreachable host import survives.
        def __init__(self):
            self.events = []
            self.writes = 0
            super().__init__(artifact)

        def host_trace_value(self, caller, value):
            self.events.append(value)
            return value

        def rt_view_set(self, *args):
            self.writes += 1
            return super().rt_view_set(*args)

    def invoke(host, name, arg):
        return host.instance.exports(host.store)[name](host.store, arg)

    host = Probe()
    assert invoke(host, "folded", 42) == 31 and host.events == [42, 11, 31]
    assert invoke(host, "bounded", 0) == 17 and host.writes == 1
    assert invoke(host, "bounded", 1) == 3 and host.writes == 1
    for index, expected in ((0, 25), (1, 26)):
        host = Probe()
        assert invoke(host, "observable", index) == expected and host.events == [7, 7, 17]
    host = Probe()
    try:
        invoke(host, "observable", 2)
    except wasmtime.Trap as error:
        assert "bounds" in str(error) and host.events == [7], (error, host.events)
    else:
        raise AssertionError("expected the first array write to trap")


def check_projection_dce(compiler, runner, directory):
    baseline = """struct Page { number: U32 }
enum Item { Pair(Page, U64); Single(Bool, Page, U64); Empty; }
fn selected(item: Item) -> U32 {
    match item { Pair(_, _), Single(_, _, _) => 6; Empty => 0 }
}
pub fn probe(flag: Bool) -> U32 {
    let item = if flag { Item::Pair(Page::{ number: 1 }, 2u64) } else { Item::Empty };
    selected(item)
}
"""
    bound = baseline.replace("Pair(_, _), Single(_, _, _) => 6", """
        Pair(page, bits), Single(_, page, bits) => {
            let dead_page = page.number;
            let dead_bits = bits + 1u64;
            6
        }""")

    class MemoryProbe(Host):
        def __init__(self, artifact):
            self.operations = Counter()
            super().__init__(artifact)

        def rt_object(self, *args):
            self.operations["object"] += 1
            return super().rt_object(*args)

        def rt_get(self, *args):
            self.operations["get"] += 1
            return super().rt_get(*args)

        def rt_region(self, *args):
            self.operations["region"] += 1
            return super().rt_region(*args)

    effects = []
    for name, text in (("wildcard", baseline), ("unused", bound)):
        source = directory / f"projection-{name}.dew"
        reference = directory / f"projection-{name}.wasm"
        artifact = directory / "projection.actual"
        diagnostic = directory / "projection.stderr"
        source.write_text(text, encoding="utf-8")
        native_output(compiler, source, reference)
        expect_output(runner(source, artifact, diagnostic), artifact, diagnostic, reference)
        host = MemoryProbe(artifact)
        probe = host.instance.exports(host.store)["probe"]
        if probe(host.store, 1) != 6 or probe(host.store, 0) != 0 or host.top != 0 or host.recursion != 0:
            raise RuntimeError("incorrect result or leaked frame after projection DCE")
        effects.append(host.operations)
    if effects[0] != effects[1]:
        raise RuntimeError(f"unused pattern bindings retained memory operations: {effects}")


def check(compiler, fixtures, output):
    output.mkdir(parents=True, exist_ok=True)
    source = fixtures / f"{SELF_SOURCE}.dew"
    raw = fixtures / f"{SELF_SOURCE}.wasm"
    linked = output / "dewdrop.wasi.wasm"
    rebuilt = output / "rebuilt.wasm"
    source.write_bytes(combined_source(executable=True).encode())
    start = perf_counter()
    native_output(compiler, source, raw)
    native_ms = (perf_counter() - start) * 1000
    subprocess.run((sys.executable, ROOT / "scripts" / "link_wasm.py", "--compiler-host", "--runtime-dew", compiler,
                    raw, linked), check=True)
    config = wasmtime.Config()
    config.wasm_multi_memory = True
    engine = wasmtime.Engine(config)
    module = wasmtime.Module.from_file(engine, linked)

    def run(source_path, artifact, diagnostic, arguments=(), preopen=None):
        return run_wasi(engine, module, source_path, artifact, diagnostic, arguments, preopen)

    with TemporaryDirectory(prefix="dewdrop-rebuild-") as temporary:
        directory = Path(temporary)
        diagnostic = directory / "stderr"
        start = perf_counter()
        memory = expect_output(run(source, rebuilt, diagnostic), rebuilt, diagnostic, raw)
        wasi_ms = (perf_counter() - start) * 1000
        digest = hashlib.sha256(raw.read_bytes()).hexdigest()
        print(f"Dew reproduced {raw.stat().st_size:,} bytes (SHA-256 {digest})")
        print(f"Full source compiled in {native_ms:.1f} ms natively and {wasi_ms:.1f} ms under Wasmtime "
              f"with {memory // 1024:,} KiB in runtime linear memory")
        compiler_sources = tuple(source_files(executable=True))
        preopen = ROOT / "self_host"
        expect_output(run(compiler_sources, rebuilt, diagnostic, preopen=preopen), rebuilt, diagnostic, raw)
        (fixtures / "host-os.txt").write_text(native_host_os() + "\n", encoding="utf-8")
        for target in NATIVE_TARGETS:
            arguments = (f"-Dtarget={target}", f"-Dos={native_host_os()}")
            native = fixtures / f"{SELF_SOURCE}.{target}.o"
            object_output = directory / f"{target}.o"
            native_output(compiler, source, native, arguments)
            start = perf_counter()
            result = run_wasi(engine, module, source, object_output, diagnostic, arguments)
            memory = expect_output(result, object_output, diagnostic, native)
            elapsed = (perf_counter() - start) * 1000
            print(f"Dew reproduced the {native.stat().st_size:,}-byte {target} object under Wasmtime "
                  f"in {elapsed:.1f} ms with {memory // 1024:,} KiB in runtime linear memory")
            expect_output(run(compiler_sources, object_output, diagnostic, arguments, preopen), object_output, diagnostic, native)
        check_fixtures(compiler, fixtures, run, directory)
        check_execution_fixtures(compiler, fixtures, run, directory)
        artifact = directory / "source-output"
        project = directory / "sources"

        def compile_files(sources, target):
            status, _ = run(sources, artifact, diagnostic, (f"-Dtarget={target}",), project)
            return status, artifact.read_bytes(), diagnostic.read_bytes()

        check_source_files(project, compile_files, ("wasm32-wasi", *NATIVE_TARGETS))
        outside = directory / "outside.dew"
        outside.write_text("pub fn main()->U32 { 42 }\n", encoding="utf-8")
        status, data, message = compile_files((project / ".." / outside.name,), "wasm32-wasi")
        if status != 2 or data or b"could not open seekable source" not in message:
            raise RuntimeError(f"WASI preopen escape produced status {status} and {message!r}")
        check_package(compiler, fixtures, run, directory)
        check_projection_dce(compiler, run, directory)
        check_native_branch_fusion(compiler, directory)
        check_tape_dce(compiler, run, directory)
        check_tape_cache(compiler, run, directory, engine)

        def compile_native_features(source, artifact, flags):
            with artifact.open("wb") as output:
                return subprocess.run((compiler, *flags, source), stdout=output, stderr=subprocess.PIPE).returncode

        def compile_wasi_features(source, artifact, flags):
            return run(source, artifact, diagnostic, flags)[0]

        check_feature_flags(directory, lambda source, artifact, flags:
                            compile_native_features(source, artifact, ("-Dtarget=wasm32-wasi", *flags)))
        check_feature_flags(directory, compile_wasi_features)
        check_target_flags(directory, compile_native_features, native_host_arch(), native_host_os())
        check_target_flags(directory, compile_wasi_features, "wasm32-wasi", "unknown")
        print("Feature, target, and OS flags passed on native and WASI compiler hosts.")
    print("Separate source files reproduced the flattened compiler on Wasm, x86-64 and AArch64.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    check(args.compiler.resolve(), args.fixtures.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
