"""Verify Phase 8 optimized debug data, symbol/source identity, and self-host compiler debugging."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from check_debug_probe import DapClient, TIMEOUT, expect
from dwarf_elf import DebugElf, materialize_dwarf
from link_native import ROOT


SOURCES = ROOT / "fixtures" / "debug" / "native"
OPTIMIZED = SOURCES / "optimized.dew"
SCALAR = ROOT / "fixtures" / "debug" / "p0" / "scalar.dew"
SELF_MODULE = ROOT / "self_host" / "module.dew"


def run_cmd(*command, cwd=ROOT, capture=True):
    return subprocess.run(command, cwd=cwd, check=True, capture_output=capture, text=True)


def section_map(data):
    elf = DebugElf(data)
    return {name: bytes(elf.contents(idx)) for name, idx in elf.by_name.items()
            if name not in (".dew.debug", ".shstrtab", "")}


def compile_release_object(compiler, kind, arch, mode, sources, tmp):
    out = tmp / f"{kind}-{arch}-{mode}.o"
    if kind == "bootstrap":
        cmd = (compiler, f"-Dtarget={arch}", "-Dos=linux", "--opt=release",
               f"--debug-info={mode}", sources[0], out)
        subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True)
        return out.read_bytes()
    cmd = (compiler, f"-Dtarget={arch}", "-Dos=linux", "--opt=release",
           f"--debug-info={mode}", *sources)
    res = subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True)
    return res.stdout


def check_view_loop_identity(compiler, work):
    source = work / "checked-view-loop.dew"
    # At this body size, adding debug rows crosses the hoist's raw tape limit.
    extra_reads = 170
    length, rounds = 4096, 512
    checksum = ((extra_reads + 1) * length * (length + 1) // 2
                + length * extra_reads * (extra_reads + 1) // 2) * rounds
    checksum &= 0xffffffff
    reads = "".join(f"        sum = sum + {index + 1}u32 + view[i];\n" for index in range(extra_reads))
    source.write_text(f"""fn scan(view: Ref<Array<U32>>) -> U32 {{
    var i = 0u32;
    var sum = 0u32;
    while i < view.length {{
        sum = sum + view[i];
{reads}        i = i + 1;
    }}
    sum
}}

fn repeat_scans(length: U32, rounds: U32) -> U32 {{
    let data: Array<U32> = [];
    var i = 0u32;
    while i < length {{
        data.push(i + 1);
        i = i + 1;
    }}
    let view = &data;
    var pass = 0u32;
    var checksum = 0u32;
    while pass < rounds {{
        checksum = checksum + scan(view);
        pass = pass + 1;
    }}
    checksum
}}

pub fn main() -> U32 {{ assert(repeat_scans({length}, {rounds}) == {checksum}); 0 }}
""", encoding="utf-8")
    for arch in ("x86_64", "aarch64", "riscv64"):
        base = section_map(compile_release_object(compiler, "dew", arch, "none", (source,), work))
        for mode in ("line", "full"):
            debug = section_map(compile_release_object(compiler, "dew", arch, mode, (source,), work))
            if debug != base:
                raise AssertionError(f"checked-view loop {arch} --debug-info={mode} changed release code")


def check_code_identity(bootstrap, dew_compiler, dwarfdump):
    fixtures = sorted({
        ROOT / "fixtures" / "simd-loops.dew",
        OPTIMIZED,
        ROOT / "fixtures" / "tape-dce.dew",
        *SOURCES.glob("*.dew"),
        *(ROOT / "fixtures" / "debug" / "p0").glob("*.dew"),
    })
    with tempfile.TemporaryDirectory(prefix="dew-p8-identity-") as directory:
        work = Path(directory)
        check_view_loop_identity(dew_compiler, work)
        counts = {}
        for kind, compiler, archs in (("bootstrap", bootstrap, ("x86_64", "aarch64", "riscv64")),
                                      ("dew", dew_compiler, ("x86_64", "aarch64", "riscv64"))):
            checked = 0
            for arch in archs:
                for src in fixtures:
                    try:
                        base = compile_release_object(compiler, kind, arch, "none", (src,), work)
                    except subprocess.CalledProcessError:
                        continue
                    base_sections = section_map(base)
                    for mode in ("line", "full"):
                        dbg = compile_release_object(compiler, kind, arch, mode, (src,), work)
                        dbg_sections = section_map(dbg)
                        diffs = sorted(k for k in set(base_sections) | set(dbg_sections)
                                       if base_sections.get(k) != dbg_sections.get(k))
                        if diffs:
                            raise AssertionError(f"{kind} {arch} {src} --debug-info={mode} differed in {diffs}")
                        if mode == "full" and src in (OPTIMIZED, SCALAR, ROOT / "fixtures" / "simd-loops.dew"):
                            mat = work / f"{kind}-{arch}-{src.stem}.mat.o"
                            mat.write_bytes(materialize_dwarf(dbg))
                            run_cmd(dwarfdump, "--verify", mat)
                    checked += 1
            counts[kind] = checked
            if checked == 0:
                raise AssertionError(f"no fixtures verified for {kind}")
        # Also verify full 35-file self_host compiler code identity on dewdrop-dew.
        self_sources = [ROOT / "self_host" / line.strip()
                        for line in (ROOT / "self_host" / "sources.txt").read_text(encoding="utf-8").splitlines()
                        if line.strip()]
        for arch in ("x86_64", "aarch64"):
            base = section_map(compile_release_object(dew_compiler, "dew", arch, "none", self_sources, work))
            for mode in ("line", "full"):
                dbg = compile_release_object(dew_compiler, "dew", arch, mode, self_sources, work)
                dbg_sections = section_map(dbg)
                diffs = sorted(k for k in set(base) | set(dbg_sections) if base.get(k) != dbg_sections.get(k))
                if diffs:
                    raise AssertionError(f"self_host dew {arch} --debug-info={mode} differed in {diffs}")
                if mode == "full":
                    mat = work / f"self-host-{arch}.mat.o"
                    mat.write_bytes(materialize_dwarf(dbg))
                    run_cmd(dwarfdump, "--verify", mat)
    print(f"P8 code identity passed (bootstrap={counts['bootstrap']}, dew={counts['dew']}, self_host=2 targets)")


def dap_process():
    return subprocess.Popen(
        (sys.executable, "-m", "debugger.adapter"),
        cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    )


def build_split(compiler, kind, source, output, *, opt="release"):
    run_cmd(
        sys.executable, ROOT / "scripts" / "build_debug.py",
        "--compiler", compiler, "--compiler-kind", kind,
        "--platform", "linux-x86_64", "--opt", opt, "--directory",
        "--source", source, "--output", output,
    )
    return output / output.name, output / f"{output.name}.debug"


def check_optimized_session(program, source):
    with dap_process() as proc:
        client = DapClient(proc)
        try:
            client.request("initialize", adapterID="dewdrop", linesStartAt1=True, columnsStartAt1=True)
            client.request("launch", program=str(program))
            client.event("initialized")
            bp = client.request("setBreakpoints", source={"path": str(source)},
                                breakpoints=[{"line": 13}, {"line": 14}])
            expect([item["verified"] for item in bp["breakpoints"]], [True, True])
            client.request("configurationDone")

            # Stop 1: line 13 inside nested inline chain leaf_step -> mid_step -> compute -> main.
            stop1 = client.event("stopped")
            thread = stop1["threadId"]
            frames1 = client.request("stackTrace", threadId=thread, levels=10)["stackFrames"]
            expect([frame["name"] for frame in frames1[:4]], ["leaf_step", "mid_step", "compute", "main"])
            expect(frames1[0]["source"].get("origin"), None)
            expect(frames1[1]["line"], 6)
            expect(frames1[2]["line"], 13)

            # Stop 2: line 14 inside compute verifying constant, removed, split DW_OP_piece, and live values.
            client.request("continue", threadId=thread)
            stop2 = client.event("stopped")
            frames2 = client.request("stackTrace", threadId=thread, levels=5)["stackFrames"]
            frame_id = frames2[0]["id"]
            expect(frames2[0]["name"], "compute")
            expect(frames2[0]["line"], 14)
            values = {}
            for scope in client.request("scopes", frameId=frame_id)["scopes"]:
                for var in client.request("variables", variablesReference=scope["variablesReference"])["variables"]:
                    values[var["name"]] = var["value"]
            expect(values.get("x"), "4")
            expect(values.get("folded"), "42")
            expect(values.get("combined"), "30064771076")
            expect(values.get("chained"), "27")
            if not values.get("dead_tmp", "").startswith("<unavailable:"):
                raise AssertionError(f"expected dead_tmp unavailable, got {values!r}")
            expect(client.request("evaluate", expression="folded + x", context="watch", frameId=frame_id)["result"], "46")
            expect(client.request("evaluate", expression="combined", context="watch", frameId=frame_id)["result"], "30064771076")
            try:
                client.request("evaluate", expression="dead_tmp", context="watch", frameId=frame_id)
                raise RuntimeError("expected evaluating dead_tmp to fail")
            except AssertionError:
                pass
            client.request("continue", threadId=thread)
            expect(client.event("exited")["exitCode"], 0)
            client.event("terminated")
            client.request("disconnect")
        finally:
            proc.stdin.close()
            expect(proc.wait(timeout=TIMEOUT), 0)


def check_symbols_and_fingerprints(bootstrap, dew_compiler):
    with tempfile.TemporaryDirectory(prefix="dew-p8-symbols-") as directory:
        work = Path(directory)
        src = work / "optimized.dew"
        shutil.copy2(OPTIMIZED, src)

        for kind, compiler in (("bootstrap", bootstrap), ("dew", dew_compiler)):
            prog, _ = build_split(compiler, kind, src, work / f"opt-{kind}")
            check_optimized_session(prog, src)
        print("P8 optimized values, DW_OP_piece splits, unavailable locals, and inline chains passed for both compilers")

        prog = work / "opt-dew" / "opt-dew"
        _, wrong_sym = build_split(dew_compiler, "dew", SCALAR, work / "other")

        # Explicit mismatched symbols must fail.
        with dap_process() as proc:
            client = DapClient(proc)
            try:
                client.request("initialize", adapterID="dewdrop", linesStartAt1=True, columnsStartAt1=True)
                try:
                    client.request("launch", program=str(prog), symbols=str(wrong_sym))
                    raise RuntimeError("adapter accepted mismatched explicit symbols")
                except AssertionError as err:
                    if "identity does not match" not in str(err):
                        raise
                client.request("disconnect")
            finally:
                proc.stdin.close()
                expect(proc.wait(timeout=TIMEOUT), 0)

        # Stripped binary with missing symbols must fail.
        stripped = work / "stripped_only"
        shutil.copy2(prog, stripped)
        with dap_process() as proc:
            client = DapClient(proc)
            try:
                client.request("initialize", adapterID="dewdrop", linesStartAt1=True, columnsStartAt1=True)
                try:
                    client.request("launch", program=str(stripped))
                    raise RuntimeError("adapter accepted stripped executable with missing symbols")
                except AssertionError as err:
                    if "no matching source symbols" not in str(err):
                        raise
                client.request("disconnect")
            finally:
                proc.stdin.close()
                expect(proc.wait(timeout=TIMEOUT), 0)

        # Stripped binary with mismatched auto-discovered companion must fail.
        shutil.copy2(wrong_sym, work / "stripped_only.debug")
        with dap_process() as proc:
            client = DapClient(proc)
            try:
                client.request("initialize", adapterID="dewdrop", linesStartAt1=True, columnsStartAt1=True)
                try:
                    client.request("launch", program=str(stripped))
                    raise RuntimeError("adapter accepted mismatched companion .debug")
                except AssertionError as err:
                    if "identity does not match" not in str(err):
                        raise
                client.request("disconnect")
            finally:
                proc.stdin.close()
                expect(proc.wait(timeout=TIMEOUT), 0)

        # Modified source content hash detection + explicit allowModifiedSources override.
        src.write_text(src.read_text(encoding="utf-8") + "\n// edited after build\n", encoding="utf-8")
        with dap_process() as proc:
            client = DapClient(proc)
            try:
                client.request("initialize", adapterID="dewdrop", linesStartAt1=True, columnsStartAt1=True)
                client.request("launch", program=str(prog))
                client.event("initialized")
                client.request("setBreakpoints", source={"path": str(src)}, breakpoints=[{"line": 14}])
                client.request("configurationDone")
                stop = client.event("stopped")
                frames = client.request("stackTrace", threadId=stop["threadId"], levels=2)["stackFrames"]
                sinfo = frames[0]["source"]
                expect(sinfo.get("origin"), "modified since build")
                expect(sinfo.get("presentationHint"), "deemphasize")
                if not sinfo.get("sourceReference", 0) > 0:
                    raise AssertionError(f"expected non-zero sourceReference for modified file: {sinfo!r}")
                try:
                    client.request("source", sourceReference=sinfo["sourceReference"])
                    raise RuntimeError("adapter served modified source text without override")
                except AssertionError as err:
                    if "modified since build" not in str(err):
                        raise
                client.request("disconnect")
            finally:
                proc.stdin.close()
                expect(proc.wait(timeout=TIMEOUT), 0)

        with dap_process() as proc:
            client = DapClient(proc)
            try:
                client.request("initialize", adapterID="dewdrop", linesStartAt1=True, columnsStartAt1=True)
                client.request("launch", program=str(prog), allowModifiedSources=True)
                client.event("initialized")
                client.request("setBreakpoints", source={"path": str(src)}, breakpoints=[{"line": 14}])
                client.request("configurationDone")
                stop = client.event("stopped")
                frames = client.request("stackTrace", threadId=stop["threadId"], levels=2)["stackFrames"]
                sinfo = frames[0]["source"]
                expect(sinfo.get("origin"), "modified since build (override)")
                expect(sinfo.get("sourceReference"), 0)
                client.request("disconnect")
            finally:
                proc.stdin.close()
                expect(proc.wait(timeout=TIMEOUT), 0)

    print("P8 symbol pairing and original source content fingerprint checks passed")


def check_self_host_debugging(bootstrap, dew_compiler, dwarfdump):
    with tempfile.TemporaryDirectory(prefix="dew-p8-self-host-") as directory:
        work = Path(directory)
        configs = (
            ("dew-debug", ("--dew-compiler", str(dew_compiler), "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect"), True),
            ("bootstrap-debug", ("--compiler", str(bootstrap), "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect"), True),
            ("dew-opt", ("--dew-compiler", str(dew_compiler), "--opt", "release", "--debug-info", "full"), False),
        )
        lines = SELF_MODULE.read_text(encoding="utf-8").splitlines()
        entry_line = lines.index("    let cells: Array<U32> = [0, 0];", next(
            i for i, line in enumerate(lines) if line.startswith("fn compile_module("))) + 1
        index_line = lines.index("    let indexed = index_symbols(module);", entry_line) + 1
        expected_root_end = SCALAR.stat().st_size
        for label, flags, inspect_arrays in configs:
            binary = work / f"dewdrop-{label}"
            run_cmd(sys.executable, ROOT / "scripts" / "build_self_host.py",
                    "linux-x86_64", str(binary), *flags)
            run_cmd(dwarfdump, "--verify", binary)

            with dap_process() as proc:
                client = DapClient(proc)
                try:
                    client.request("initialize", adapterID="dewdrop", linesStartAt1=True, columnsStartAt1=True)
                    client.request("launch", program=str(binary), cwd=str(ROOT),
                                   args=["-Dtarget=x86_64", "-Dos=linux", str(SCALAR)],
                                   debugRuntimeSource=True)
                    client.event("initialized")
                    loaded = client.request("loadedSources")["sources"]
                    loaded_paths = {item["path"] for item in loaded}
                    if str(SELF_MODULE) not in loaded_paths:
                        raise AssertionError(f"{label}: missing original self_host/module.dew in loadedSources")
                    if any(Path(path).name == "compiler.dew" for path in loaded_paths):
                        raise AssertionError(f"{label}: temporary compiler.dew leaked into debug sources")
                    bp_lines = [{"line": index_line}] if inspect_arrays else [{"line": entry_line}, {"line": index_line}]
                    bp = client.request("setBreakpoints", source={"path": str(SELF_MODULE)},
                                        breakpoints=bp_lines)
                    expect([item["verified"] for item in bp["breakpoints"]], [True] * len(bp_lines))
                    client.request("configurationDone")

                    if not inspect_arrays:
                        early = client.event("stopped")
                        early_frames = client.request("stackTrace", threadId=early["threadId"], levels=4)["stackFrames"]
                        expect(early_frames[0]["name"], "compile_module")
                        expect(early_frames[0]["line"], entry_line)
                        early_vals = {}
                        for scope in client.request("scopes", frameId=early_frames[0]["id"])["scopes"]:
                            for var in client.request("variables", variablesReference=scope["variablesReference"])["variables"]:
                                early_vals[var["name"]] = var["value"]
                        expect(early_vals.get("root_end"), str(expected_root_end))
                        expect(early_vals.get("target"), "1")
                        client.request("continue", threadId=early["threadId"])

                    stop = client.event("stopped")
                    thread = stop["threadId"]
                    frames = client.request("stackTrace", threadId=thread, levels=8)["stackFrames"]
                    expect(frames[0]["name"], "compile_module")
                    expect(Path(frames[0]["source"]["path"]).resolve(), SELF_MODULE)
                    expect(frames[0]["line"], index_line)
                    frame_names = [frame["name"] for frame in frames]
                    if "main" not in frame_names or "dd_main" not in frame_names:
                        raise AssertionError(f"{label}: expected main and dd_main in stack {frame_names}")

                    frame_id = frames[0]["id"]
                    values = {}
                    raw_vars = {}
                    for scope in client.request("scopes", frameId=frame_id)["scopes"]:
                        for var in client.request("variables", variablesReference=scope["variablesReference"])["variables"]:
                            values[var["name"]] = var["value"]
                            raw_vars[var["name"]] = var
                    expect(values.get("root_end"), str(expected_root_end))
                    expect(values.get("target"), "1")
                    expect(values.get("debug_profile"), "0")
                    if inspect_arrays:
                        expect(values.get("raw_unit"), "false")
                        if "elements" not in values.get("module", "") or raw_vars["module"].get("indexedVariables", 0) < 100:
                            raise AssertionError(f"{label}: expected checked array module, got {raw_vars.get('module')!r}")
                        expect(client.request("evaluate", expression="module[0]", context="watch", frameId=frame_id)["result"], "0")
                        # Step into index_symbols helper in self_host/module.dew, then step out.
                        client.request("stepIn", threadId=thread)
                        stepped = client.event("stopped")
                        stepped_frames = client.request("stackTrace", threadId=stepped["threadId"], levels=3)["stackFrames"]
                        expect(stepped_frames[0]["name"], "index_symbols")
                        expect(Path(stepped_frames[0]["source"]["path"]).resolve(), SELF_MODULE)
                        client.request("stepOut", threadId=stepped["threadId"])
                        returned = client.event("stopped")
                        returned_frames = client.request("stackTrace", threadId=returned["threadId"], levels=3)["stackFrames"]
                        expect(returned_frames[0]["name"], "compile_module")
                        mod_end = int(client.request("evaluate", expression="module[0]", context="watch",
                                                     frameId=returned_frames[0]["id"])["result"])
                        if mod_end < 100:
                            raise AssertionError(f"{label}: unexpected module[0]={mod_end} after index_symbols")

                    client.request("setBreakpoints", source={"path": str(SELF_MODULE)}, breakpoints=[])
                    client.request("continue", threadId=thread)
                    expect(client.event("exited")["exitCode"], 0)
                    client.event("terminated")
                    client.request("disconnect")
                finally:
                    proc.stdin.close()
                    expect(proc.wait(timeout=TIMEOUT), 0)
            print(f"P8 self-host compiler debugging passed for {label}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", type=Path, default=ROOT / "build" / "dewdrop")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--dwarfdump", default="llvm-dwarfdump")
    args = parser.parse_args()
    check_code_identity(args.bootstrap.resolve(), args.compiler.resolve(), args.dwarfdump)
    check_symbols_and_fingerprints(args.bootstrap.resolve(), args.compiler.resolve())
    check_self_host_debugging(args.bootstrap.resolve(), args.compiler.resolve(), args.dwarfdump)
    print("All P8 optimized debug, symbol/source identity, and self-host compiler debugging checks passed")


if __name__ == "__main__":
    main()
