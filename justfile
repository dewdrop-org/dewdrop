GOOSE := env("GOOSE", "goose")
CC := env("CC", "gcc")
_default_python := if os() == "windows" { "python3" } else { "scripts/dew-python" }
PYTHON := env("PYTHON", _default_python)
_lean_bin := justfile_directory() + "/build/lean-toolchains/lean-4.36.0-linux/bin/lake"
LAKE := env("LAKE", if path_exists(_lean_bin) == "true" { _lean_bin } else { "lake" })
WASM_VALIDATE := env("WASM_VALIDATE", "wasm-validate")
WASM2WAT := env("WASM2WAT", "wasm2wat")
OBJDUMP := env("OBJDUMP", "llvm-objdump")
LLVM_MC := env("LLVM_MC", "llvm-mc")
LLVM_OBJCOPY := env("LLVM_OBJCOPY", "llvm-objcopy")
READELF := env("READELF", "readelf")
READOBJ := env("READOBJ", "llvm-readobj")
WASM_TOOLS := env("WASM_TOOLS", "wasm-tools")
cargo_path := env("HOME", ".") / ".cargo/bin/cargo"
default_cargo := if path_exists(cargo_path) == "true" { cargo_path } else { "cargo" }
CARGO := env("CARGO", default_cargo)
STRIP := env("STRIP", "strip")
WINE := env("WINE", "")
wine_arg := if WINE == "" { "" } else { "--wine " + quote(WINE) }
SELF_HOST_PLATFORM := env("SELF_HOST_PLATFORM", "linux-x86_64")
SELF_HOST_ARCH := replace_regex(SELF_HOST_PLATFORM, "^[^-]+-", "")
SELF_HOST_SUFFIX := if SELF_HOST_PLATFORM =~ "^windows-" { ".exe" } else { "" }
SELF_HOST_EXE := env("SELF_HOST_EXE", "build/dewdrop-dew" + SELF_HOST_SUFFIX)
SELF_REBUILD := "build/self-rebuild"
SELF_PARITY_COMPILER := env("SELF_PARITY_COMPILER", SELF_REBUILD / ("dewdrop-native" + SELF_HOST_SUFFIX))
SELF_PARITY_FIXTURES := env("SELF_PARITY_FIXTURES", SELF_REBUILD / "fixtures")
SELF_PARITY_PROBE := env("SELF_PARITY_PROBE", SELF_REBUILD / ("probe" + SELF_HOST_SUFFIX))
SELF_PARITY_PROBE_DIRECTORY := env("SELF_PARITY_PROBE_DIRECTORY", SELF_REBUILD)
SELF_PARITY_PROBE_SUFFIX := env("SELF_PARITY_PROBE_SUFFIX", SELF_HOST_SUFFIX)
SELF_PARITY_REPORT := env("SELF_PARITY_REPORT", SELF_REBUILD / "native-measurements.json")

# Build the Goose bootstrap compiler when a source or build input changes.
build:
    #!/usr/bin/env bash
    set -euo pipefail
    output=build/dewdrop
    stamp=build/dewdrop.goose-toolchain
    stamp_tmp=build/dewdrop.goose-toolchain.tmp
    goose_path=$(command -v {{ quote(GOOSE) }})
    goose_version=$({{ quote(GOOSE) }} --version)
    toolchain="$goose_path|$goose_version"
    if [[ -x "$output" && -f "$stamp" && "$(command cat "$stamp")" == "$toolchain" ]]; then
        outdated=false
        for source in justfile .mise.toml compiler compiler/*.{goose,c,build}; do
            if [[ "$source" -nt "$output" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
    mkdir -p build
    temporary=build/dewdrop.tmp
    {{ quote(GOOSE) }} build compiler/dewdrop.goose -O2 -o "$temporary"
    mv "$temporary" "$output"
    printf '%s\n' "$toolchain" > "$stamp_tmp"
    mv "$stamp_tmp" "$stamp"

alias all := build

# Build the Lean proofs and audit their axiom dependencies.
check-proofs:
    cd proofs && {{ quote(LAKE) }} build
    cd proofs && {{ quote(LAKE) }} env lean CheckAxioms.lean
    cd proofs && {{ quote(LAKE) }} env lean CheckKeywords.lean

# Replay the compiled declarations in a separate kernel process for each module.
check-proof-kernel: check-proofs
    #!/usr/bin/env bash
    set -euo pipefail
    cd proofs
    for source in Dewdrop/*.lean; do
        module="${source#Dewdrop/}"
        {{ quote(LAKE) }} env leanchecker -v "Dewdrop.${module%.lean}"
    done

# Exercise production symbol, keyword and local binding lookup.
check-name-resolution: self-host
    {{ quote(PYTHON) }} scripts/check_name_resolution.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_binding_growth.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ if os() + "/" + arch() == "linux/x86_64" { quote(PYTHON) + " scripts/check_short_name_key.py --compiler " + quote(SELF_HOST_EXE) } else { "echo 'Skipping the linked x86-64 short-name probe on this host'" } }}

# Execute the Windows AArch64 frame layout inside a Linux QEMU calling harness.
check-arm-saved-frame: self-host
    {{ quote(PYTHON) }} scripts/check_arm_saved_frame.py --compiler {{ quote(SELF_HOST_EXE) }}

# Exercise record optimizer traces, initializer effects and generic-table growth on Linux.
check-record-compiler: self-host check-proofs
    {{ quote(PYTHON) }} scripts/check_lean_record_passes.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_record_init.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_name_resolution.py --compiler {{ quote(SELF_HOST_EXE) }} --lean

# Exercise call analysis and the linked recursion runtime on Linux.
check-call-compiler: self-host check-proofs
    {{ quote(PYTHON) }} scripts/check_call_signature.py --compiler {{ quote(SELF_HOST_EXE) }} --wasmtime {{ quote(env("WASMTIME", "wasmtime")) }}
    {{ quote(PYTHON) }} scripts/check_fnptr_signature.py --compiler {{ quote(SELF_HOST_EXE) }} --lake {{ quote(LAKE) }} --wasmtime {{ quote(env("WASMTIME", "wasmtime")) }}
    {{ quote(PYTHON) }} scripts/check_indirect_recursion.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_indirect_arguments.py --compiler {{ quote(SELF_HOST_EXE) }} --force-snapshot
    {{ quote(PYTHON) }} scripts/check_guard_purity.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_call_graph.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_return_facts.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_recursion_runtime.py --compiler {{ quote(SELF_HOST_EXE) }} --bootstrap build/dewdrop

# Check production token spans and fresh scalar artifacts against their source bytes.
check-lexer-compiler: self-host check-proofs
    {{ quote(PYTHON) }} scripts/check_lean_lexer.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_lexer_scalar.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_expression_line_breaks.py --compiler {{ quote(SELF_HOST_EXE) }}
    if [ "$(uname -s)" = Linux ] && command -v clang >/dev/null && { command -v lld >/dev/null || command -v ld.lld >/dev/null; } && { command -v qemu-aarch64 >/dev/null || command -v qemu-aarch64-static >/dev/null; } && { command -v qemu-riscv64 >/dev/null || command -v qemu-riscv64-static >/dev/null; }; then \
        {{ quote(PYTHON) }} scripts/check_lean_expression_line_result.py --compiler {{ quote(SELF_HOST_EXE) }} --wasmtime {{ quote(env("WASMTIME", "wasmtime")) }} --run-native; \
    else \
        {{ quote(PYTHON) }} scripts/check_lean_expression_line_result.py --compiler {{ quote(SELF_HOST_EXE) }} --wasmtime {{ quote(env("WASMTIME", "wasmtime")) }}; \
    fi

# Replay packed cache records and pre-encoding row relocation on a Linux compiler host.
check-tape-compiler: self-host check-proofs
    {{ quote(PYTHON) }} scripts/check_tape_dispatch.py
    {{ quote(PYTHON) }} scripts/check_lean_tape_compaction.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_tape_cache.py --compiler {{ quote(SELF_HOST_EXE) }}
    if [ "$(uname -s)" = Linux ] && { [ "$(uname -m)" = x86_64 ] || command -v qemu-x86_64 >/dev/null || command -v qemu-x86_64-static >/dev/null; }; then \
        {{ quote(PYTHON) }} scripts/check_tape_cache_interop.py --compiler {{ quote(SELF_HOST_EXE) }} --objcopy {{ quote(LLVM_OBJCOPY) }}; \
    fi

# Check fresh SSA dumps, Wasm modules and native objects against their sources.
check-proof-artifacts: self-host check-proofs
    {{ quote(PYTHON) }} scripts/check_lean_direct_calls.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_call_arguments.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_aggregate_return.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_enum.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_records.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_record_ssa.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_tape.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_numeric.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_control.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_cfg.py fixtures/proofs/control-branch.dew --compiler {{ quote(SELF_HOST_EXE) }} --signature 'branch_compare(U32,U32)->U32'
    {{ quote(PYTHON) }} scripts/check_lean_dead_results.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_if_conversion.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_wasm.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_loop.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_call.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_x86.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_x86_leaf.py fixtures/proofs/x86-leaf-generic.dew --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_aarch64.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_aarch64_leaf.py fixtures/proofs/x86-leaf-generic.dew --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_rv64.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_rv64_leaf.py fixtures/proofs/x86-leaf-generic.dew --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_native_call.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_indirect_native.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_lean_checked_numeric.py --compiler {{ quote(SELF_HOST_EXE) }} --wasmtime {{ quote(env("WASMTIME", "wasmtime")) }}
    if [ "$(uname -s)" = Linux ] && { [ "$(uname -m)" = x86_64 ] || command -v qemu-x86_64 >/dev/null || command -v qemu-x86_64-static >/dev/null; }; then \
        {{ quote(PYTHON) }} scripts/check_lean_checked_arrays.py --compiler {{ quote(SELF_HOST_EXE) }}; \
    fi

# Build and execute a fresh freestanding runtime foundation with no Zig commands.
check-foundation *args:
    {{ quote(PYTHON) }} scripts/check_foundation.py --goose {{ quote(GOOSE) }} {{ args }}

# Run ordinary checked fixtures against the Dew serial runtime in development.
check-checked-runtime *args: build
    {{ quote(PYTHON) }} scripts/check_checked_runtime.py --bootstrap build/dewdrop {{ args }}

check *args:
    {{ quote(PYTHON) }} scripts/check.py --goose {{ quote(GOOSE) }} --cc {{ quote(CC) }} \
        --wasm-validate {{ quote(WASM_VALIDATE) }} --wasm2wat {{ quote(WASM2WAT) }} \
        --objdump {{ quote(OBJDUMP) }} --readelf {{ quote(READELF) }} \
        --llvm-mc {{ quote(LLVM_MC) }} --llvm-objcopy {{ quote(LLVM_OBJCOPY) }} {{ args }}
    {{ quote(PYTHON) }} scripts/check_stdlib.py --compiler build/dewdrop \
        --wasm-validate {{ quote(WASM_VALIDATE) }}

check-stdlib: build
    {{ quote(PYTHON) }} scripts/check_stdlib.py --compiler build/dewdrop \
        --wasm-validate {{ quote(WASM_VALIDATE) }}

check-stdlib-self-host: self-host
    {{ quote(PYTHON) }} scripts/check_stdlib.py --compiler build/dewdrop --self-host {{ quote(SELF_HOST_EXE) }} \
        --wasm-validate {{ quote(WASM_VALIDATE) }}

check-output-parity: build
    {{ quote(PYTHON) }} scripts/check_bootstrap_output_parity.py --compiler build/dewdrop --goose {{ quote(GOOSE) }}

check-encoders:
    {{ quote(PYTHON) }} scripts/check_encoders.py --goose {{ quote(GOOSE) }} \
        --llvm-mc {{ quote(LLVM_MC) }} --llvm-objcopy {{ quote(LLVM_OBJCOPY) }} \
        --wasm-tools {{ quote(WASM_TOOLS) }} --wasm-validate {{ quote(WASM_VALIDATE) }} --cargo {{ quote(CARGO) }}

check-cross: self-host
    {{ quote(PYTHON) }} scripts/check_cross.py --self-host {{ quote(SELF_HOST_EXE) }} --objdump {{ quote(OBJDUMP) }} --readelf {{ quote(READELF) }}

check-wasm-runtime: build
    {{ quote(PYTHON) }} scripts/check_wasm_runtime.py

check-desktop: build
    {{ quote(PYTHON) }} scripts/check_desktop_runtime.py --objdump {{ quote(OBJDUMP) }} \
        --readobj {{ quote(READOBJ) }} {{ wine_arg }}

check-bootstrap: build
    {{ quote(PYTHON) }} scripts/check_bootstrap.py --goose {{ quote(GOOSE) }}

self-host: build
    #!/usr/bin/env bash
    set -euo pipefail
    output={{ quote(SELF_HOST_EXE) }}
    platform={{ quote(SELF_HOST_PLATFORM) }}
    mode=bootstrap
    if [[ "$platform" == linux-x86_64 && "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]]; then
        mode=fixed-point
    fi
    stamp="$output.self-host-stamp"
    stamp_tmp="$stamp.tmp"
    spec="$platform|$output|$mode"
    if [[ -x "$output" && -f "$stamp" && "$(command cat "$stamp")" == "$spec" ]]; then
        outdated=false
        for source in justfile build/dewdrop \
            scripts/build_self_host.py scripts/link_native.py scripts/native_link.py \
            tooling/cli/link_native.dew \
            scripts/checked_runtime.py scripts/link_checked_desktop.py \
            scripts/debug_runtime_layout.py scripts/dwarf_elf.py scripts/dwarf_macho.py \
            scripts/codeview.py scripts/windows_unwind.py scripts/package_link.py \
            scripts/compiler_test_command.py scripts/self_host_matrix.py; do
            if [[ -e "$source" && "$source" -nt "$output" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]] && [[ -n "$(find self_host runtime -newer "$output" -print -quit)" ]]; then
            outdated=true
        fi
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
    if [[ "$mode" == fixed-point ]]; then
        directory=$(dirname -- "$output")
        mkdir -p -- "$directory"
        stages=$(mktemp -d "$directory/.self-host.XXXXXX")
        trap 'rm -rf -- "$stages"' EXIT
        {{ quote(PYTHON) }} scripts/build_self_host.py "$platform" "$stages/bootstrap"
        linker=$({{ quote(just_executable()) }} --quiet _fresh-compiler-host-dewlink)
        if [[ -n "$linker" ]]; then
            mapfile -t sh_sources < <(sed 's|^|self_host/|' self_host/sources.txt)
            "$stages/bootstrap" -Dtarget=x86_64 -Dos=linux "${sh_sources[@]}" > "$stages/stage2.o"
            "$linker" --compiler-host --target x86_64 --os linux --compiler "$stages/bootstrap" "$stages/stage2.o" -o "$stages/stage2"
            "$stages/stage2" -Dtarget=x86_64 -Dos=linux "${sh_sources[@]}" > "$stages/stage3.o"
            "$linker" --compiler-host --target x86_64 --os linux --compiler "$stages/stage2" "$stages/stage3.o" -o "$stages/stage3"
        else
            {{ quote(PYTHON) }} scripts/build_self_host.py "$platform" "$stages/stage2" --dew-compiler "$stages/bootstrap"
            {{ quote(PYTHON) }} scripts/build_self_host.py "$platform" "$stages/stage3" --dew-compiler "$stages/stage2"
        fi
        cmp -- "$stages/stage2" "$stages/stage3"
        mv -- "$stages/stage3" "$output"
    else
        {{ quote(PYTHON) }} scripts/build_self_host.py "$platform" "$output"
    fi
    printf '%s\n' "$spec" > "$stamp_tmp"
    mv "$stamp_tmp" "$stamp"

# The compiler-host wrap list is compiled into dewlink. This selection
# can run before self-host exists, since dewlink itself depends on it.
_fresh-compiler-host-dewlink:
    #!/usr/bin/env bash
    set -euo pipefail
    linker=build/dewlink
    manifest=tooling/cli/sources_link.txt
    if [[ ! -x "$linker" || ! -s "$manifest" || "$manifest" -nt "$linker" ]]; then exit 0; fi
    while IFS= read -r source || [[ -n "$source" ]]; do
        if [[ "$source" =~ ^[[:space:]]*(#|$) ]]; then continue; fi
        if [[ ! -f "$source" || "$source" -nt "$linker" ]]; then exit 0; fi
    done < "$manifest"
    printf '%s\n' "$linker"

# Build the standalone zero-libc native Dew linker (`build/dewlink`).
dewlink: self-host
    #!/usr/bin/env bash
    set -euo pipefail
    output=build/dewlink
    if [[ -x "$output" ]]; then
        outdated=false
        for f in build/dewdrop-dew tooling/cli/sources_link.txt tooling/cli/*.dew \
            stdlib/binbuf.dew stdlib/json.dew stdlib/args.dew stdlib/env.dew stdlib/path.dew stdlib/process.dew \
            runtime/checked/stdlib_proc_linux.dew runtime/checked/stdlib_proc_linux.S; do
            if [[ -e "$f" && "$f" -nt "$output" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
    mapfile -t srcs < <(grep -v '^[[:space:]]*#' tooling/cli/sources_link.txt | grep -v '^[[:space:]]*$')
    tmp_obj=$(mktemp build/.dewlink.XXXXXX.o)
    trap 'rm -f -- "$tmp_obj" "$output.tmp"' EXIT
    {{ quote(SELF_HOST_EXE) }} -Dtarget={{ quote(SELF_HOST_ARCH) }} -Dos=linux "${srcs[@]}" > "$tmp_obj"
    if [[ -x "$output" ]]; then
        "$output" "$tmp_obj" -o "$output.tmp" --target {{ quote(SELF_HOST_ARCH) }} --os linux --compiler {{ quote(SELF_HOST_EXE) }} --strip
    else
        {{ quote(PYTHON) }} scripts/link_native.py {{ quote(SELF_HOST_PLATFORM) }} "$tmp_obj" "$output.tmp" --runtime-dew {{ quote(SELF_HOST_EXE) }}
        {{ quote(STRIP) }} -s --strip-section-headers --remove-section=.eh_frame --remove-section=.eh_frame_hdr --remove-section=.comment "$output.tmp" || true
    fi
    mv "$output.tmp" "$output"

# Build the tiny zero-libc native Dew CLI (`build/dew`).
dew: dewlink
    #!/usr/bin/env bash
    set -euo pipefail
    output=build/dew
    if [[ -x "$output" ]]; then
        outdated=false
        for f in build/dewdrop-dew build/dewlink tooling/cli/sources.txt \
            tooling/cli/cli_util.dew tooling/cli/cli_parse.dew tooling/cli/source_args.dew tooling/cli/package_link.dew stdlib/json.dew \
            tooling/cli/tune_align.dew tooling/cli/cmd_build_run.dew tooling/cli/main.dew \
            stdlib/args.dew stdlib/env.dew stdlib/path.dew stdlib/process.dew \
            runtime/checked/stdlib_proc_linux.dew runtime/checked/stdlib_proc_linux.S; do
            if [[ -e "$f" && "$f" -nt "$output" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
    mapfile -t srcs < <(grep -v '^[[:space:]]*#' tooling/cli/sources.txt | grep -v '^[[:space:]]*$')
    tmp_obj=$(mktemp build/.dew.XXXXXX.o)
    trap 'rm -f -- "$tmp_obj" "$output.tmp"' EXIT
    {{ quote(SELF_HOST_EXE) }} -Dtarget={{ quote(SELF_HOST_ARCH) }} -Dos=linux "${srcs[@]}" > "$tmp_obj"
    build/dewlink "$tmp_obj" -o "$output.tmp" --target {{ quote(SELF_HOST_ARCH) }} --os linux --compiler {{ quote(SELF_HOST_EXE) }} --strip
    mv "$output.tmp" "$output"

# Build the standalone zero-libc native Dew test runner (`build/dewtest`).
dewtest: dewlink
    #!/usr/bin/env bash
    set -euo pipefail
    output=build/dewtest
    if [[ -x "$output" ]]; then
        outdated=false
        for f in build/dewdrop-dew build/dewlink tooling/cli/sources_test.txt \
            tooling/cli/cli_util.dew tooling/cli/cli_parse.dew tooling/cli/elf_wasm.dew \
            tooling/cli/source_args.dew tooling/cli/main_test.dew \
            stdlib/args.dew stdlib/env.dew stdlib/path.dew stdlib/process.dew \
            runtime/checked/stdlib_proc_linux.dew runtime/checked/stdlib_proc_linux.S; do
            if [[ -e "$f" && "$f" -nt "$output" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
    mapfile -t srcs < <(grep -v '^[[:space:]]*#' tooling/cli/sources_test.txt | grep -v '^[[:space:]]*$')
    tmp_obj=$(mktemp build/.dewtest.XXXXXX.o)
    trap 'rm -f -- "$tmp_obj" "$output.tmp"' EXIT
    {{ quote(SELF_HOST_EXE) }} -Dtarget={{ quote(SELF_HOST_ARCH) }} -Dos=linux "${srcs[@]}" > "$tmp_obj"
    build/dewlink "$tmp_obj" -o "$output.tmp" --target {{ quote(SELF_HOST_ARCH) }} --os linux --compiler {{ quote(SELF_HOST_EXE) }} --strip
    mv "$output.tmp" "$output"

# Build the standalone zero-libc native Dew benchmark runner (`build/dewbench`).
dewbench: dewlink
    #!/usr/bin/env bash
    set -euo pipefail
    output=build/dewbench
    if [[ -x "$output" ]]; then
        outdated=false
        for f in build/dewdrop-dew build/dewlink tooling/cli/sources_bench.txt \
            tooling/cli/cli_util.dew tooling/cli/cli_parse.dew tooling/cli/elf_wasm.dew \
            tooling/cli/source_args.dew tooling/cli/bench_stats.dew tooling/cli/main_bench.dew \
            stdlib/json.dew stdlib/args.dew stdlib/env.dew stdlib/path.dew stdlib/process.dew \
            runtime/checked/stdlib_proc_linux.dew runtime/checked/stdlib_proc_linux.S; do
            if [[ -e "$f" && "$f" -nt "$output" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
    mapfile -t srcs < <(grep -v '^[[:space:]]*#' tooling/cli/sources_bench.txt | grep -v '^[[:space:]]*$')
    tmp_obj=$(mktemp build/.dewbench.XXXXXX.o)
    trap 'rm -f -- "$tmp_obj" "$output.tmp"' EXIT
    {{ quote(SELF_HOST_EXE) }} -Dtarget={{ quote(SELF_HOST_ARCH) }} -Dos=linux "${srcs[@]}" > "$tmp_obj"
    build/dewlink "$tmp_obj" -o "$output.tmp" --target {{ quote(SELF_HOST_ARCH) }} --os linux --compiler {{ quote(SELF_HOST_EXE) }} --strip
    mv "$output.tmp" "$output"

# Build the standalone Dew package installer with the Linux host TLS provider.
dewpkg: dewlink
    #!/usr/bin/env bash
    set -euo pipefail
    mapfile -t sources < tooling/dewpkg/sources.txt
    tmp=$(mktemp -d build/.dewpkg.XXXXXX)
    trap 'rm -rf "$tmp"' EXIT
    {{ quote(SELF_HOST_EXE) }} -Dtarget={{ quote(SELF_HOST_ARCH) }} -Dos=linux "${sources[@]}" > "$tmp/pkg.o"
    build/dewlink "$tmp/pkg.o" -o "$tmp/dewpkg" --target {{ quote(SELF_HOST_ARCH) }} --os linux --allow-extern libc --host-tls --compiler {{ quote(SELF_HOST_EXE) }} --strip
    mv "$tmp/dewpkg" build/dewpkg

tools: dew dewlink dewfmt dewbug dewtest dewbench dewdis dewpkg

check-dewpkg: dewpkg dewtest
    build/dewtest --allow-extern libc --host-tls @tooling/dewpkg/sources.txt tooling/dewpkg/tests.dew

# Run all native Dew CLI & tool unit tests and CLI consistency checks.
check-cli: tools
    build/dewtest --allow-extern libc --host-tls @tooling/dewpkg/sources.txt tooling/dewpkg/tests.dew
    {{ quote(PYTHON) }} scripts/check_run_cache.py
    build/dewtest fixtures/checked/stdlib_binbuf_test.dew stdlib/bytes.dew stdlib/binbuf.dew
    build/dewtest fixtures/checked/stdlib_flags_test.dew stdlib/bytes.dew stdlib/args.dew stdlib/flags.dew
    build/dewtest -Dtarget=wasm32-wasi fixtures/checked/stdlib_flags_test.dew stdlib/bytes.dew stdlib/args.dew stdlib/flags.dew
    build/dewtest fixtures/checked/stdlib_proc_test.dew stdlib/types.dew stdlib/bytes.dew stdlib/io.dew stdlib/fs.dew stdlib/args.dew stdlib/env.dew stdlib/path.dew stdlib/process.dew
    build/dewtest tooling/cli/tests_bench.dew tooling/cli/bench_stats.dew @scripts/dew/std_deps.rsp
    build/dewtest tooling/cli/tests_package.dew tooling/cli/source_args.dew tooling/cli/package_link.dew tooling/cli/tune_align.dew @scripts/dew/std_deps.rsp stdlib/json.dew
    build/dewtest tooling/cli/tests_elf_wasm.dew tooling/cli/elf_wasm.dew tooling/cli/link_wasm.dew tooling/cli/link_wasm_js.dew @scripts/dew/std_deps.rsp stdlib/json.dew
    build/dewtest tooling/cli/tests_elf_linker.dew tooling/cli/dwarf_crypto.dew tooling/cli/elf_wasm.dew tooling/cli/elf_linker.dew stdlib/binbuf.dew @scripts/dew/std_deps.rsp
    build/dewtest tooling/cli/tests_dwarf_elf.dew tooling/cli/dwarf_crypto.dew tooling/cli/dwarf_elf.dew tooling/cli/dwarf_obj.dew tooling/cli/elf_wasm.dew tooling/cli/elf_linker.dew stdlib/binbuf.dew @scripts/dew/std_deps.rsp
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_cli_consistency.dew
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_dew_tests.dew

# Run top-level Dew tests from the supplied package sources.
[positional-arguments]
test *args: dewtest
    build/dewtest --compiler {{ quote(SELF_HOST_EXE) }} "$@"

# Produce the compact Linux x86-64 release while retaining the unstripped
# self-hosted compiler for debugging and core-dump symbolization.
release-linux: self-host
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ {{ quote(SELF_HOST_PLATFORM) }} != linux-x86_64 ]]; then
        echo "release-linux requires SELF_HOST_PLATFORM=linux-x86_64" >&2
        exit 2
    fi
    input={{ quote(SELF_HOST_EXE) }}
    output=build/dewdrop-dew-stripped
    temporary=$(mktemp build/dewdrop-dew-stripped.XXXXXX)
    expected=$(mktemp build/dewdrop-release-expected.XXXXXX)
    actual=$(mktemp build/dewdrop-release-actual.XXXXXX)
    trap 'rm -f -- "$temporary" "$expected" "$actual"' EXIT
    cp --preserve=mode -- "$input" "$temporary"
    {{ quote(STRIP) }} -s --strip-section-headers \
        --remove-section=.eh_frame --remove-section=.eh_frame_hdr --remove-section=.comment "$temporary"
    mapfile -t sources < <(sed 's|^|self_host/|' self_host/sources.txt)
    "$input" -Dtarget=wasm32-wasi "${sources[@]}" > "$expected"
    "$temporary" -Dtarget=wasm32-wasi "${sources[@]}" > "$actual"
    cmp "$expected" "$actual"
    mv "$temporary" "$output"
    printf 'built %s: %s -> %s bytes\n' "$output" "$(wc -c < "$input")" "$(wc -c < "$output")"

check-self-host-native: self-host
    {{ quote(PYTHON) }} scripts/check_self_host_native.py --oracle build/dewdrop --compiler {{ quote(SELF_HOST_EXE) }} \
        --report build/self-host-measurements.json

check-clobber: dew
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_register_clobbers.dew -- {{ quote(SELF_HOST_PLATFORM) }} {{ quote(SELF_HOST_EXE) }}

check-loop-alignment: dew
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_loop_alignment.dew -- {{ quote(SELF_HOST_EXE) }}

check-spills: dew
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_register_spills.dew -- {{ quote(SELF_HOST_EXE) }}

check-diagnostics: dew
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_diagnostics.dew -- --compiler {{ quote(SELF_HOST_EXE) }}

check-scoped-tasks: self-host
    {{ quote(PYTHON) }} scripts/check_scoped_tasks.py --compiler {{ quote(SELF_HOST_EXE) }} {{ wine_arg }}

check-self-host-rebuild: self-host
    {{ quote(PYTHON) }} scripts/check_self_host_native.py --oracle build/dewdrop --fixtures {{ quote(SELF_REBUILD / "fixtures") }}
    {{ quote(PYTHON) }} scripts/check_self_host_wasm.py --compiler {{ quote(SELF_HOST_EXE) }} \
        --fixtures {{ quote(SELF_REBUILD / "fixtures") }} --output {{ quote(SELF_REBUILD) }}

check-self-host-native-rebuild: check-self-host-rebuild _link-self-host-rebuild check-self-host-parity _check-self-host-fp

_link-self-host-rebuild:
    #!/usr/bin/env bash
    set -euo pipefail
    platform={{ quote(SELF_HOST_PLATFORM) }}
    arch={{ quote(SELF_HOST_ARCH) }}
    suffix={{ quote(SELF_HOST_SUFFIX) }}
    rebuild={{ quote(SELF_REBUILD) }}
    if [[ "$(uname -s)" == Linux && ( ! -x build/dewlink || ! -x build/dew ) ]]; then
        {{ quote(just_executable()) }} dew
    fi
    linker=""
    if [[ "$platform" == linux-* ]]; then
        linker=$({{ quote(just_executable()) }} --quiet _fresh-compiler-host-dewlink)
    fi
    if [[ -n "$linker" ]]; then
        "$linker" --compiler-host --target "$arch" --os linux --compiler {{ quote(SELF_HOST_EXE) }} \
            "$rebuild/fixtures/complete-compiler.$arch.o" -o "$rebuild/dewdrop-native$suffix"
    else
        {{ quote(PYTHON) }} scripts/link_native.py "$platform" "$rebuild/fixtures/complete-compiler.$arch.o" \
            "$rebuild/dewdrop-native$suffix" --compiler-host --runtime-dew {{ quote(SELF_HOST_EXE) }}
    fi
    {{ quote(SELF_HOST_EXE) }} -Dtarget="$arch" < fixtures/self-host-native.dew > "$rebuild/probe.o"
    {{ quote(PYTHON) }} scripts/link_native.py "$platform" "$rebuild/probe.o" "$rebuild/probe$suffix"
    if [[ -x build/dew ]]; then
        probes=$(build/dew run @scripts/dew/std_deps.rsp scripts/dew/self_host_matrix.dew -- execution-probes)
    else
        probes=$({{ quote(PYTHON) }} scripts/self_host_matrix.py execution-probes)
    fi
    for fixture in $probes; do
        {{ quote(PYTHON) }} scripts/link_native.py "$platform" "$rebuild/fixtures/$fixture.$arch.o" \
            "$rebuild/$fixture$suffix"
    done

check-self-host-parity:
    {{ quote(PYTHON) }} scripts/check_self_host_parity.py --compiler {{ quote(SELF_PARITY_COMPILER) }} \
        --fixtures {{ quote(SELF_PARITY_FIXTURES) }} --probe {{ quote(SELF_PARITY_PROBE) }} \
        --execution-probe-directory {{ quote(SELF_PARITY_PROBE_DIRECTORY) }} \
        --execution-probe-suffix {{ quote(SELF_PARITY_PROBE_SUFFIX) }} --report {{ quote(SELF_PARITY_REPORT) }}

_check-self-host-fp:
    if [ {{ quote(SELF_HOST_PLATFORM) }} = linux-x86_64 ]; then \
        {{ quote(PYTHON) }} scripts/check_native_fp_effects.py --oracle build/dewdrop \
            --compiler {{ quote(SELF_REBUILD / "dewdrop-native") }} --cc {{ quote(CC) }}; \
    fi

check-stdlib-modules *modules: self-host
    {{ quote(PYTHON) }} scripts/check_stdlib_modules.py --compiler {{ quote(SELF_HOST_EXE) }} {{ modules }}

check-io-net-tls-wasi2: self-host
    {{ quote(PYTHON) }} scripts/check_io_net_tls_wasi2.py

check-foreign-imports: self-host
    {{ quote(PYTHON) }} scripts/check_foreign_imports.py --compiler {{ quote(SELF_HOST_EXE) }}

check-native-ffi *args: self-host
    {{ quote(PYTHON) }} scripts/check_native_ffi.py --compiler {{ quote(SELF_HOST_EXE) }} {{ args }}

dewbug: dew dewlink
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/build_dewbug.dew -- --compiler {{ quote(SELF_HOST_EXE) }} --output build/dewbug

check-dewbug: self-host
    {{ quote(PYTHON) }} scripts/check_dewbug.py --compiler {{ quote(SELF_HOST_EXE) }}

check-wasm-js: self-host
    {{ quote(PYTHON) }} scripts/check_wasm_js.py

check-wide-params: self-host language-service
    {{ quote(PYTHON) }} scripts/check_wide_params.py

check-bench: self-host language-service dewfmt dewbench
    {{ quote(PYTHON) }} scripts/check_bench.py

language-service: dew
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/build_language_service.dew

# Stage dew-language.wasm and dewdrop.wasm into editors/vscode/server/ for VSIX shipping.
vscode-bundle: language-service
    node editors/vscode/scripts/stage-wasm.mjs

# Build and verify a deterministic self-contained VS Code extension (.vsix).
vsix: language-service
    {{ quote(PYTHON) }} scripts/build_vsix.py --output build/dewdrop-vscode.vsix --sha256

check-vsix: vsix

# Stage and verify the zero-dependency @dewlang/cli npm package in build/npm-cli.
npm-cli: language-service
    {{ quote(PYTHON) }} scripts/build_npm_cli.py --npm-pack

check-npm-cli: language-service
    {{ quote(PYTHON) }} scripts/build_npm_cli.py --npm-pack

dewfmt: dew
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/build_fmt.dew

dewdis: self-host
    {{ quote(PYTHON) }} scripts/build_dis.py --compiler {{ quote(SELF_HOST_EXE) }} --target linux-{{ quote(SELF_HOST_ARCH) }} --native-only

alias fmt-bin := dewfmt

check-fmt: dewfmt language-service
    node editors/vscode/test/fmt.test.mjs

check-language-service: language-service dewfmt
    node editors/vscode/test/grammar.test.js --all
    node editors/vscode/test/lsp.test.mjs
    node editors/vscode/test/fmt.test.mjs

# Verify opaque ADT enforcement and thin single-value newtype enums.
check-opaque-newtypes: self-host
    {{ quote(PYTHON) }} scripts/check_opaque_newtypes.py --compiler {{ quote(SELF_HOST_EXE) }} --bootstrap build/dewdrop

# Verify native memory primitives, layouts, atomics, kernel profile, and allocators.
check-native-memory: self-host
    {{ quote(PYTHON) }} scripts/check_native_memory.py --compiler {{ quote(SELF_HOST_EXE) }}

# Verify the self-hosted IR tape disassembler, --guards, and dew dump ir CLI.
check-ir-dump *args: self-host
    {{ quote(PYTHON) }} scripts/check_ir_dump.py --compiler {{ quote(SELF_HOST_EXE) }} {{ args }}

# Run the CI-critical local pre-PR verification gates in one command.
# Note: invoke variadic `*args` recipes (check, check-foundation, check-checked-runtime,
# check-stdlib-modules, check-native-ffi, check-ir-dump) in separate `just` calls.
pre-pr: self-host
    {{ quote(just_executable()) }} check
    {{ quote(just_executable()) }} check-bootstrap
    {{ quote(just_executable()) }} check-foundation --dew-compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(just_executable()) }} check-checked-runtime --require-emulators --dew {{ quote(SELF_HOST_EXE) }}
    {{ quote(just_executable()) }} check-self-host-native-rebuild
    {{ quote(just_executable()) }} check-clobber
    {{ quote(just_executable()) }} check-dewbug
    {{ quote(just_executable()) }} check-language-service
    {{ quote(just_executable()) }} check-cross
    {{ quote(just_executable()) }} check-cli

# Build and install the self-hosted compiler and standalone CLI tools into ~/.dewdrop and ~/.local/bin.
install: self-host tools
    #!/usr/bin/env bash
    set -euo pipefail
    install_dir="${DEW_INSTALL_DIR:-$HOME/.dewdrop}"
    bin_dir="${DEW_BIN_DIR:-$HOME/.local/bin}"
    mkdir -p "$install_dir/build" "$bin_dir"
    cp -f {{ quote(SELF_HOST_EXE) }} "$install_dir/dewdrop"
    cp -f {{ quote(SELF_HOST_EXE) }} "$install_dir/build/dewdrop-dew"
    for tool in dew dewlink dewfmt dewbug dewtest dewbench dewdis dewpkg; do
        cp -f "build/$tool" "$install_dir/$tool"
        chmod +x "$install_dir/$tool"
    done
    chmod +x "$install_dir/dewdrop" "$install_dir/build/dewdrop-dew"
    for dir in runtime stdlib scripts; do
        rm -rf "$install_dir/$dir"
        cp -a "$dir" "$install_dir/$dir"
    done
    if [[ -f LICENSE ]]; then cp -f LICENSE "$install_dir/LICENSE"; fi
    git rev-parse HEAD > "$install_dir/REVISION" 2>/dev/null || true
    for bin in dew dewdrop dewlink dewfmt dewbug dewtest dewbench dewdis dewpkg; do
        ln -sfn "$install_dir/$bin" "$bin_dir/$bin"
    done
    printf 'installed dewdrop (%s) into %s and symlinked into %s\n' "$(git rev-parse --short HEAD 2>/dev/null || echo local)" "$install_dir" "$bin_dir"
