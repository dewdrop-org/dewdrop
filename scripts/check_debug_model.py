"""Exercise P1 source preparation, retained metadata, and release byte identity."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from build_self_host import ROOT, source_files, write_debug_source_package
from dwarf_elf import DebugElf, DebugRecords, object_debug_model


TARGETS = ("x86_64", "aarch64", "wasm32-wasi")
DEFAULT_PROFILE = (
    "--opt=release", "--debug-info", "none", "--debug-runtime=off",
    "--debug-prefix-map", "old=new", "--debug-prefix-map=old/dir=other",
)
UNAVAILABLE = b"dewdrop: requested debug profile is unavailable\n"


def make_package(work):
    first = work / "source-one.dew"
    second = work / "source-é.dew"
    # CRLF straddles the Dew driver's first window. The file also has a
    # nested initializer that reads a shadowed name, and a loop phi.
    padding = "//" + "a" * 32765 + "\n"
    first.write_bytes((padding + """export fn run_test(input: U32) -> U32 {
    var outer = input
    while outer < 6u32 {
        if outer > 1u32 {
            let outer = outer + 1u32 // résumé 🐇
            add(outer);
        }
        outer = outer + 1u32
    }
    ordinary(outer)
}
pub fn main() -> U32 { run_test(3) }
""").replace("\n", "\r\n").encode())
    second.write_bytes("""fn ident<t>(value: t) -> t { value }
fn ordinary(x: U32) -> U32 { ident::<U32>(x) }
fn add(x: U32) -> U32 { x + 1u32 }
""".replace("\n", "\r\n").encode())
    combined = work / "inputs.dew"
    mapping = work / "inputs.map"
    write_debug_source_package((first, second), combined, mapping)
    return (first, second), combined, mapping


def invoke(*command, cwd=ROOT):
    return subprocess.run(command, cwd=cwd, capture_output=True, timeout=30)


def success(result):
    if result.returncode != 0:
        raise AssertionError(f"{result.args} exited {result.returncode}: {result.stderr or result.stdout}")


def artifact(compiler, bootstrap, sources, output, flags, *, cwd=ROOT):
    if bootstrap:
        success(invoke(compiler, *flags, *sources, output, cwd=cwd))
        return output.read_bytes()
    result = invoke(compiler, *flags, *sources, cwd=cwd)
    success(result)
    return result.stdout


def check_options(compiler, bootstrap, source, work):
    output = work / "must-not-exist.o"
    command = (compiler, source, output) if bootstrap else (compiler, source)
    cases = (
        (("--debug-info=incorrect",), b"invalid debug-profile option value"),
        (("--debug-info=none", "-g"), b"duplicate compiler option"),
        (("-Dtarget=wasm32-wasi", "--debug-runtime=inspect"), UNAVAILABLE),
        (("--debug-prefix-map=without-equals",), b"expected --debug-prefix-map OLD=NEW"),
        (("--opt",), b"missing debug-profile option value"),
    )
    for arguments, diagnostic in cases:
        result = invoke(*command, *arguments)
        if result.returncode != 2 or result.stdout or diagnostic not in result.stderr or output.exists():
            raise AssertionError(f"incorrect rejection for {result.args}: {result}")


def check_debug_optimization(compiler, bootstrap, sources, work):
    object_path = work / "debug-optimization.o"
    executable = work / "debug-optimization"
    for source, expected in zip(sources, (22, 42, 42), strict=True):
        object_path.write_bytes(artifact(
            compiler, bootstrap, source, object_path, ("-Dtarget=x86_64", "-Dos=linux", "--opt=debug"),
        ))
        from native_link import dewlink_command
        success(invoke(*dewlink_command("linux-x86_64", object_path, executable)))
        result = invoke(executable)
        if result.returncode != expected or result.stderr or result.stdout:
            raise AssertionError(f"{compiler}: {source} debug optimization had unexpected behavior: {result}")


def check_windows_source_prefix(compiler, bootstrap, work):
    # The POSIX host treats the Windows spelling as a single filename.
    name = r"C:\dew\src\unit.dew"
    source = work / name
    if source.parent != work:
        raise ValueError("the Windows-spelling source fixture requires a POSIX host")
    source.write_text("pub fn main() -> U32 { 42 }\n", encoding="ascii")
    flags = (
        "-Dtarget=x86_64", "-Dos=windows", "--opt=debug", "-g",
        "--debug-prefix-map=C:/dew=/project", r"--debug-prefix-map=C:\dew/src=/sources",
        "--debug-prefix-map=C:/dew/src/uni=/incorrect",
    )
    elf = DebugElf(artifact(compiler, bootstrap, (source.name,), work / "windows-source.o", flags, cwd=work))
    sources = DebugRecords(elf.contents(elf.by_name[".dew.debug"])).sources()
    if [file.path for file in sources if not file.path.startswith("<prelude")] != ["/sources/unit.dew"]:
        raise AssertionError(f"{compiler}: incorrect mapped Windows source paths: {sources}")


def check_self_sources(bootstrap, dew, work):
    from wasm_debug import source_model

    sources = tuple(source_files(executable=True))
    combined, mapping = work / "self-host.dew", work / "self-host.map"
    write_debug_source_package(sources, combined, mapping)
    success(invoke(bootstrap, "--check", "-g", "--opt=debug", "--debug-source-map", mapping, combined))
    result = invoke(dew, "-Dtarget=wasm32-wasi", "-g", "--opt=release", *sources)
    if (result.returncode, result.stdout, result.stderr) != (2, b"", UNAVAILABLE):
        raise AssertionError(f"unexpected optimized Wasm debug model ({result.returncode}): {result.stderr!r}")
    result = invoke(dew, "-Dtarget=wasm32-wasi", "-g", "--opt=debug", *sources)
    if result.returncode or result.stderr:
        raise AssertionError(f"self-hosted compiler Wasm debug compilation ({result.returncode}): {result.stderr!r}")
    files, routines, _ = source_model(result.stdout)
    if {Path(file.path) for file in files if not file.path.startswith("<prelude")} != set(sources) or not routines:
        raise AssertionError("self-hosted compiler emitted a partial Wasm debug source model")


def check(bootstrap, dew, baseline, work):
    files, combined, mapping = make_package(work)
    solo = [(ROOT / "fixtures" / path,) for path in (
        "debug/p0/scalar.dew", "growable-arrays.dew", "simd-loops.dew",
    )]
    output = work / "app.o"
    for compiler, is_bootstrap, baseline_name in (
        (bootstrap, True, "dewdrop"), (dew, False, "dewdrop-dew"),
    ):
        cases = [*solo, (combined,) if is_bootstrap else files]
        for sources in cases:
            for target in TARGETS:
                target_flag = (f"-Dtarget={target}",)
                default = artifact(compiler, is_bootstrap, sources, output, target_flag)
                explicit = artifact(compiler, is_bootstrap, sources, output, (*target_flag, *DEFAULT_PROFILE))
                reference = (artifact(baseline / baseline_name, is_bootstrap, sources, output, target_flag)
                             if baseline else default)
                if not default == explicit == reference:
                    raise AssertionError(f"{compiler}: release bytes changed for {sources}, {target}")
        print(f"{compiler.name}: 12 release fixture/target byte comparisons passed")

        for sources in cases:
            flags = ("-g", "--debug-prefix-map", f"{work}=/sources")
            if is_bootstrap:
                if sources == (combined,):
                    flags += ("--debug-source-map", mapping)
                success(invoke(compiler, "--check", "--opt=debug", *flags, *sources))
            else:
                result = invoke(compiler, *flags, *sources)
                success(result)
                elf = DebugElf(result.stdout)
                if ".dew.debug" not in elf.by_name or not DebugRecords(elf.contents(elf.by_name[".dew.debug"])).sources():
                    raise AssertionError(f"debug model verification failed for {sources}")
        check_options(compiler, is_bootstrap, solo[0][0], work)
        check_windows_source_prefix(compiler, is_bootstrap, work)
        check_debug_optimization(compiler, is_bootstrap, solo, work)
        print(f"{compiler.name}: 3 Linux x86-64 debug-optimization executions passed")

    malformed = work / "truncated.map"
    malformed.write_bytes(mapping.read_bytes()[:-1])
    result = invoke(bootstrap, "--check", "-g", "--debug-source-map", malformed, combined)
    if result.returncode != 2 or result.stdout or b"invalid debug source map" not in result.stderr:
        raise AssertionError(f"truncated debug source map was accepted: {result}")
    check_self_sources(bootstrap, dew, work)
    # Regression: RV64 prologue CFI rules must align with the 4-instruction RV64 prologue (PCs 4, 8, 12, 16)
    rv_src = work / "rv_cfi.dew"
    rv_src.write_text("pub fn add(a: U32, b: U32) -> U32 { a + b }\n", encoding="utf-8")
    rv_res = invoke(dew, "-Dtarget=riscv64", "--debug-info=full", rv_src)
    success(rv_res)
    rv_elf = DebugElf(rv_res.stdout)
    _, rv_funcs, _ = object_debug_model(rv_elf, DebugRecords(rv_elf.contents(rv_elf.by_name[".dew.debug"])))
    rv_rules = [(r.pc, r.operation, r.reg, r.value) for r in rv_funcs[0].unwind[:4]] if rv_funcs else []
    assert rv_rules == [
        (4, 12, 2, 16),
        (8, 128, 1, 8),
        (12, 128, 8, 16),
        (16, 12, 8, 16),
    ], f"unexpected RV64 prologue CFI rules: {rv_rules}"
    print("Source model, Windows source-prefix map, retained tape, option diagnostics, RV64 CFI, and truncated-map checks passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", type=Path, default=ROOT / "build" / "dewdrop")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--baseline-build", type=Path, help="build directory for the plan's pinned revision")
    args = parser.parse_args()
    baseline = args.baseline_build.resolve() if args.baseline_build else None
    with tempfile.TemporaryDirectory(prefix="dewdrop-debug-model-") as directory:
        check(args.bootstrap.resolve(), args.compiler.resolve(), baseline, Path(directory))


if __name__ == "__main__":
    main()
