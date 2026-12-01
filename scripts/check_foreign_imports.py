"""Run foreign declaration blocks through both compilers and linkers."""

if not __debug__:
    raise SystemExit("check_foreign_imports.py requires assertions; do not run Python with -O")

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import wasmtime

from check_wasm_runtime import FacetExit, run_wasi
from link_wasm import HEADER, check_command


ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "services-é/v1"
PACKAGE = "@fixture/services"


def run(*argv, status=0, **kwargs):
    result = subprocess.run(argv, **kwargs)
    if result.returncode != status:
        raise RuntimeError(f"{argv} returned {result.returncode}, expected {status}")
    return result


def check(args, work):
    fixture = ROOT / "fixtures/foreign-block.dew"
    wat = work / "provider.wat"
    provider = work / "provider.wasm"
    wat.write_text("""(module
      (global $delta (mut i32) (i32.const 0))
      (func (export "observe") (param i32) (global.set $delta (local.get 0)))
      (func (export "math.increment") (param i32) (result i32)
        (i32.add (local.get 0) (global.get $delta))))""")
    run("wat2wasm", wat, "-o", provider)
    c = work / "provider.c"
    obj = work / "provider.o"
    archive = work / "provider.a"
    c.write_text("""#include <stdint.h>
static uint32_t delta;
void observe(uint32_t value) { delta = value; }
uint32_t increment(uint32_t value) __asm__("math.increment");
uint32_t increment(uint32_t value) { return value + delta; }
""")
    run(args.clang, "--target=x86_64-linux-gnu", "-c", c, "-o", obj)
    run(args.ar, "rcs", archive, obj)
    package = work / "vendor" / "services"
    library = package / "lib"
    library.mkdir(parents=True)
    (package / "dew.json").write_text(json.dumps({"name": PACKAGE, "version": "1.0.0"}))
    locked_wat = work / "locked-provider.wat"
    locked_wat.write_text(wat.read_text().replace(
        "(module", '(module (import "@fixture/helper" "identity" (func $identity (param i32) (result i32)))',
    ).replace("(i32.add (local.get 0)", "(i32.add (call $identity (local.get 0))"))
    run("wat2wasm", locked_wat, "-o", library / "wasm32.wasm")
    shutil.copyfile(archive, library / "linux-x86_64.a")
    helper = work / "vendor" / "helper"
    (helper / "lib").mkdir(parents=True)
    (helper / "dew.json").write_text(json.dumps({"name": "@fixture/helper", "version": "1.0.0"}))
    (helper / "lib" / "wasm32.wasm").write_bytes(wasmtime.wat2wasm(
        '(module (func (export "identity") (param i32) (result i32) (local.get 0)))',
    ))
    lockfile = work / "dew.lock"
    lockfile.write_text(json.dumps({"lockfileVersion": 1, "packages": [
        {"name": PACKAGE, "version": "1.0.0", "path": "vendor/services/dew.json",
         "source": "file:vendor/services"},
        {"name": "@fixture/helper", "version": "1.0.0", "path": "vendor/helper",
         "source": "file:vendor/helper"},
    ]}))
    package_fixture = work / "package.dew"
    package_fixture.write_text(fixture.read_text().replace(NAMESPACE, PACKAGE))
    child = work / "src"
    child.mkdir()
    link_wasm = (sys.executable, ROOT / "scripts/link_wasm.py")
    link_native = (sys.executable, ROOT / "scripts/link_native.py", "linux-x86_64")
    config = wasmtime.Config()
    config.wasm_multi_memory = True
    engine = wasmtime.Engine(config)

    try:
        check_command(HEADER, {})
    except ValueError as error:
        assert "host I/O memory" in str(error)
    else:
        raise AssertionError("a command without an exported memory was accepted")

    invalid = work / "invalid-input"
    invalid.write_bytes(b"invalid")
    stale_wasm = work / "stale.wasm"
    stale_wasm.write_bytes(b"stale")
    run(*link_wasm, invalid, stale_wasm, status=1, capture_output=True)
    assert not stale_wasm.exists()
    stale_native = work / "stale-native"
    stale_native.write_bytes(b"stale")
    run(*link_native, invalid, stale_native, status=1, capture_output=True)
    assert not stale_native.exists()

    for compiler, self_hosted in ((args.bootstrap, False), (args.compiler, True)):
        def compile_source(source, target, output, status=0, declarations=(), flags=()):
            if self_hosted:
                with output.open("wb") as artifact:
                    run(compiler, f"-Dtarget={target}", *flags, source, *declarations, stdout=artifact, status=status)
            else:
                run(compiler, f"-Dtarget={target}", *flags, source, output, status=status)

        raw = work / "app.wasm"
        native = work / "app.o"
        command = work / "command.wasm"
        compile_source(fixture, "wasm32-unknown", raw)
        compile_source(fixture, "x86_64", native)
        if not self_hosted:
            wasm_alias = work / "wasm-provider-alias.wasm"
            shutil.copyfile(provider, wasm_alias)
            wasm_before = wasm_alias.read_bytes()
            run(*link_wasm, raw, wasm_alias, "--link-module", NAMESPACE, wasm_alias,
                status=1, capture_output=True)
            assert wasm_alias.read_bytes() == wasm_before
            native_alias = work / "native-provider-alias.a"
            shutil.copyfile(archive, native_alias)
            native_before = native_alias.read_bytes()
            run(*link_native, native, native_alias, "--link-object", native_alias,
                status=1, capture_output=True)
            assert native_alias.read_bytes() == native_before
        unknown = run(*link_native, native, work / "app", "--lockfile", lockfile,
                      "--link-object", archive, status=1, capture_output=True)
        assert b"no matching package in dew.lock" in unknown.stderr
        run(*link_wasm, raw, command, "--link-module", NAMESPACE, provider)
        assert run_wasi(engine, wasmtime.Module.from_file(engine, command), work) == (42, b"", b"")

        run(*link_wasm, raw, command)
        embedded = wasmtime.Module.from_file(engine, command)
        observed = {item.name: item.type for item in embedded.imports if item.module == NAMESPACE}
        assert set(observed) == {"observe", "math.increment"}
        assert len(observed["observe"].params) == 1 and not observed["observe"].results

        compile_source(package_fixture, "wasm32-unknown", raw)
        compile_source(package_fixture, "x86_64", native)
        run(*link_native, native, work / "app", cwd=child)
        run(work / "app", status=42)
        run(*link_wasm, raw, command, "--lockfile", lockfile)
        assert run_wasi(engine, wasmtime.Module.from_file(engine, command), work) == (42, b"", b"")

        missing = work / "missing.dew"
        missing.write_text(package_fixture.read_text().replace('"observe"', '"missing-symbol"'))
        compile_source(missing, "wasm32-unknown", raw)
        compile_source(missing, "x86_64", native)
        unresolved = run(*link_native, native, work / "app", "--lockfile", lockfile, status=1, capture_output=True)
        assert b"does not define required symbols: missing-symbol" in unresolved.stderr
        unresolved = run(*link_wasm, raw, command, "--lockfile", lockfile, status=1, capture_output=True)
        assert PACKAGE.encode() + b".missing-symbol" in unresolved.stderr

        bindings = {
            "wasi": 'extern "std:wasi" {\n    fn host_probe() -> U32 = "sched_yield"\n'
                    '    fn exit_app(status: U32) -> Unit = "proc_exit"\n}\n',
            "facet": 'extern "std:facet" {\n    fn host_probe() -> U32 = "abi_version"\n'
                     '    fn exit_app(status: U32) -> Unit = "proc_exit"\n}\n',
        }
        guarded_bindings = "".join(f'#feature(os == "{host}")\n{block}' for host, block in bindings.items())
        for alias, namespace in (("std:wasi", "wasi_snapshot_preview1"), ("std:facet", "facet")):
            source = work / f"{namespace}.dew"
            wasi = namespace == "wasi_snapshot_preview1"
            target = "wasm32-wasi" if wasi else "wasm32-unknown"
            host = "wasi" if wasi else "facet"
            flags = () if wasi else ("-Dos=facet",)
            declaration_file = ROOT / "stdlib" / f"{host}.dew"
            check = "sched_yield" if wasi else "abi_version"
            expected = 0 if wasi else 1
            main = f'pub fn main() -> U32 {{ assert({check}() == {expected}); proc_exit(42); 1 }}\n'
            if self_hosted:
                source.write_text(main)
                compile_source(source, target, raw, declarations=(declaration_file,), flags=flags)
            else:
                source.write_text(declaration_file.read_text() + "\n" + main)
                compile_source(source, target, raw, flags=flags)
            app = wasmtime.Module.from_file(engine, raw)
            assert {item.name for item in app.imports if item.module == namespace} == {check, "proc_exit"}

            main = f'pub fn main() -> U32 {{ assert(host_probe() == {expected}); exit_app(42); 1 }}\n'
            source.write_text(guarded_bindings + main)
            compile_source(source, target, raw, flags=flags)
            app = wasmtime.Module.from_file(engine, raw)
            assert {(item.module, item.name) for item in app.imports if item.module != "rt"} == {
                (namespace, check), (namespace, "proc_exit"),
            }
            source.write_text(bindings[host] + main)
            compile_source(source, "x86_64", native)
            unresolved = run(*link_native, native, work / "app", status=1, capture_output=True)
            assert f"unresolved native extern namespace {alias!r}".encode() in unresolved.stderr
            run(*link_wasm, raw, command)
            linked = wasmtime.Module.from_file(engine, command)
            assert {item.module for item in linked.imports} == {namespace}
            if wasi:
                assert run_wasi(engine, linked, work) == (42, b"", b"")
            else:
                store = wasmtime.Store(engine)
                imports = []

                def finish(code):
                    raise FacetExit(code)

                def abi_version():
                    return 1

                def unused(*_):
                    raise AssertionError("unexpected Facet host call")

                implementations = {"proc_exit": finish, "abi_version": abi_version}
                for item in linked.imports:
                    imports.append(wasmtime.Func(store, item.type, implementations.get(item.name, unused)))
                instance = wasmtime.Instance(store, linked, imports)
                try:
                    instance.exports(store)["_start"](store)
                except FacetExit as exit_call:
                    assert exit_call.status == 42
                else:
                    raise AssertionError("Facet command did not call proc_exit")

        if self_hosted:
            dependency = work / "installed.dew"
            dependency.write_text(f'extern "{NAMESPACE}" {{ fn add(value: U32) -> U32 = "math.increment" }}\n')
            consumer = work / "consumer.dew"
            consumer.write_text('pub fn main() -> U32 { add(42) }\n')
            compile_source(consumer, "wasm32-unknown", raw, declarations=(dependency,))
            run(*link_wasm, raw, command, "--link-module", NAMESPACE, provider)
            assert run_wasi(engine, wasmtime.Module.from_file(engine, command), work) == (42, b"", b"")

        source = work / "quoted-keyword.dew"
        source.write_text('extern "import" { fn from_host() -> U32 = "import" }\n'
                          'extern "std:wasi-extra" { fn other() -> U32 = "other" }\n'
                          'extern fn yield_host() -> U32 = "std:\\x77asi"."sched_yield";\n'
                          'pub fn main() -> U32 { from_host() + other() + yield_host() }\n')
        compile_source(source, "wasm32-unknown", raw)
        imports = wasmtime.Module.from_file(engine, raw).imports
        assert {(item.module, item.name) for item in imports if item.module != "rt"} == {
            ("import", "import"), ("std:wasi-extra", "other"), ("wasi_snapshot_preview1", "sched_yield"),
        }

        invalid = work / "invalid.dew"
        for declaration in ('extern "" { fn f() -> U32 = "f" }',
                            'extern "host" { fn f() -> U32 = "\\x00" }',
                            'extern "host" { fn f() -> U32 = f }',
                            'extern "host" { fn f() -> U32 = "f"',
                            'extern "host" { fn f(x: Ref<Array<U8>>) -> U32 = "ds_f" }',
                            'import "file.dew"\npub fn main() -> U32 { 42 }',
                            'import { f } from "file.dew"\npub fn main() -> U32 { 42 }',
                            'pub fn import() -> U32 { 42 }',
                            'pub fn main() -> U32 { let import = 42; import }'):
            invalid.write_text(declaration)
            compile_source(invalid, "wasm32-unknown", work / "invalid.wasm", status=1)

        command_invalid = work / "command-invalid.dew"
        for source_text, diagnostic in (
            ('pub fn _start()->U32 { 7 } pub fn main()->U32 { 42 }',
             b"export name '_start' is reserved"),
            ('pub fn run()->U32 { 1 } pub fn main()->U32 { 42 }',
             b"run has an incompatible command entry signature"),
            ('pub fn main()->F64 { 42.0f64 }',
             b"main has an incompatible command entry signature"),
        ):
            command_invalid.write_text(source_text)
            compile_source(command_invalid, "wasm32-wasi", raw)
            rejected = run(*link_wasm, raw, command, status=1, capture_output=True)
            assert diagnostic in rejected.stderr, rejected.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", type=Path, default=ROOT / "build/dewdrop")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--ar", default="llvm-ar")
    with tempfile.TemporaryDirectory(prefix="dewdrop-foreign-") as work:
        check(parser.parse_args(), Path(work))
    print("Foreign blocks passed with both compilers, locked providers, custom Wasm, WASI and Facet")


if __name__ == "__main__":
    main()
