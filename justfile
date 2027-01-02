CC := env("CC", "gcc")
_default_python := if os() == "windows" { "python" } else { "scripts/dew-python" }
PYTHON := env("PYTHON", _default_python)
WASM_VALIDATE := env("WASM_VALIDATE", "wasm-validate")
WASM2WAT := env("WASM2WAT", "wasm2wat")
OBJDUMP := env("OBJDUMP", "llvm-objdump")
LLVM_MC := env("LLVM_MC", "llvm-mc")
LLVM_OBJCOPY := env("LLVM_OBJCOPY", "llvm-objcopy")
READELF := env("READELF", "readelf")
READOBJ := env("READOBJ", "llvm-readobj")
WASM_TOOLS := env("WASM_TOOLS", "wasm-tools")
STRIP := env("STRIP", "strip")
STRIP_FLAGS := "-s --strip-section-headers --remove-section=.eh_frame --remove-section=.eh_frame_hdr --remove-section=.comment"
WINE := env("WINE", "")
wine_arg := if WINE == "" { "" } else { "--wine " + quote(WINE) }
DEW_SEED_COMPILER := env("DEW_SEED_COMPILER", "")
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

# Fetch the latest published Dewdrop release into build/seed as a local seed compiler.
fetch-seed *args:
    sh scripts/install.sh --dir "{{ justfile_directory() }}/build/seed" --no-modify-path --no-skills {{ args }}

alias build := self-host
alias all := self-host

# Exercise production symbol, keyword and local binding lookup.
check-name-resolution: dewlink
    {{ quote(PYTHON) }} scripts/check_name_resolution.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_binding_growth.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ if os() + "/" + arch() == "linux/x86_64" { quote(PYTHON) + " scripts/check_short_name_key.py --compiler " + quote(SELF_HOST_EXE) } else { "echo 'Skipping the linked x86-64 short-name probe on this host'" } }}

# Execute the Windows AArch64 frame layout inside a Linux QEMU calling harness.
check-arm-saved-frame: dewlink
    {{ quote(PYTHON) }} scripts/check_arm_saved_frame.py --compiler {{ quote(SELF_HOST_EXE) }}

# Exercise call analysis, expression line breaks, and tape-cache interop without external provers.
check-call-compiler: dew
    {{ quote(PYTHON) }} scripts/check_call_signature.py --compiler {{ quote(SELF_HOST_EXE) }} --wasmtime {{ quote(env("WASMTIME", "wasmtime")) }}
    {{ quote(PYTHON) }} scripts/check_fnptr_signature.py --compiler {{ quote(SELF_HOST_EXE) }} --wasmtime {{ quote(env("WASMTIME", "wasmtime")) }}
    {{ quote(PYTHON) }} scripts/check_indirect_recursion.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_indirect_arguments.py --compiler {{ quote(SELF_HOST_EXE) }} --force-snapshot
    {{ quote(PYTHON) }} scripts/check_guard_purity.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_expression_line_breaks.py --compiler {{ quote(SELF_HOST_EXE) }}
    if [ "$(uname -s)" = Linux ] && { [ "$(uname -m)" = x86_64 ] || command -v qemu-x86_64 >/dev/null || command -v qemu-x86_64-static >/dev/null; }; then \
        {{ quote(PYTHON) }} scripts/check_tape_cache_interop.py --compiler {{ quote(SELF_HOST_EXE) }} --objcopy {{ quote(LLVM_OBJCOPY) }}; \
    fi

# Build and execute a fresh freestanding runtime foundation with no Zig commands.
check-foundation *args: dewlink
    {{ quote(PYTHON) }} scripts/check_foundation.py --dew-compiler {{ quote(SELF_HOST_EXE) }} {{ args }}

# Run ordinary checked fixtures against the Dew serial runtime.
check-checked-runtime *args: dewlink
    {{ quote(PYTHON) }} scripts/check_checked_runtime.py --dew {{ quote(SELF_HOST_EXE) }} {{ args }}

# Verify Linux x86-64 compiler-host hot paths and checked scratch storage.
check-runtime-hot-paths: self-host
    if [ "$(uname -s)" = Linux ] && { [ "$(uname -m)" = x86_64 ] || command -v qemu-x86_64 >/dev/null || command -v qemu-x86_64-static >/dev/null; }; then \
        {{ quote(PYTHON) }} scripts/check_runtime_hot_paths.py --compiler {{ quote(SELF_HOST_EXE) }} --objcopy {{ quote(LLVM_OBJCOPY) }}; \
    fi

# Regenerate stdlib/manifest.json from stdlib/*.dew.
update-stdlib-manifest:
    {{ quote(PYTHON) }} scripts/generate_stdlib_manifest.py

# Verify stdlib/manifest.json matches stdlib/*.dew (fails loudly with regeneration command if stale).
check-stdlib-manifest:
    {{ quote(PYTHON) }} scripts/generate_stdlib_manifest.py --check

check profile_caps_flags="": dew dewtest dewfmt check-stdlib-manifest
    #!/usr/bin/env bash
    set -euo pipefail
    tmp_logs=$(mktemp -d build/.check.XXXXXX)
    trap 'rm -rf -- "$tmp_logs"' EXIT
    py={{ quote(PYTHON) }}
    comp={{ quote(SELF_HOST_EXE) }}
    wasm_val={{ quote(WASM_VALIDATE) }}
    run_wave() {
        local pids=() names=()
        while [[ $# -gt 0 ]]; do
            local name="$1"; shift
            local cmd=()
            while [[ $# -gt 0 && "$1" != "--" ]]; do
                cmd+=("$1"); shift
            done
            if [[ $# -gt 0 && "$1" == "--" ]]; then shift; fi
            "${cmd[@]}" >"$tmp_logs/$name.log" 2>&1 &
            pids+=($!)
            names+=("$name")
        done
        local failed=0
        for i in "${!pids[@]}"; do
            local rc=0
            wait "${pids[$i]}" || rc=$?
            cat "$tmp_logs/${names[$i]}.log"
            if [[ "$rc" -ne 0 ]]; then
                echo "check FAILED in ${names[$i]} (rc=$rc)" >&2
                failed=1
            fi
        done
        return "$failed"
    }
    run_wave \
        stdlib "$py" scripts/check_stdlib.py --compiler "$comp" --wasm-validate "$wasm_val" -- \
        feature_flags "$py" scripts/check_feature_flags.py --compiler "$comp" -- \
        opaque_newtypes "$py" scripts/check_opaque_newtypes.py --compiler "$comp" -- \
        type_namespaced "$py" scripts/check_type_namespaced_functions.py --compiler "$comp"
    run_wave \
        local_vis "$py" scripts/check_local_visibility.py --compiler "$comp" -- \
        unary_ref "$py" scripts/check_unary_ref_types.py --compiler "$comp" -- \
        str_view "$py" scripts/check_str_view.py --compiler "$comp" -- \
        byte_char "$py" scripts/check_byte_char_literals.py --compiler "$comp"
    run_wave \
        struct_borrows "$py" scripts/check_struct_borrows.py --compiler "$comp" -- \
        profile_caps "$py" scripts/check_profile_caps.py --compiler "$comp" {{ profile_caps_flags }} -- \
        impl_decorators "$py" scripts/check_impl_decorators.py --compiler "$comp" --dewtest build/dewtest -- \
        template_strings "$py" scripts/check_template_strings.py --compiler "$comp" --dew build/dew --dewtest build/dewtest --dewfmt build/dewfmt

check-stdlib: self-host dewlink check-stdlib-manifest
    {{ quote(PYTHON) }} scripts/check_stdlib.py --compiler {{ quote(SELF_HOST_EXE) }} \
        --wasm-validate {{ quote(WASM_VALIDATE) }}

check-encoders: self-host dewlink
    {{ quote(PYTHON) }} scripts/check_encoders.py \
        --compiler {{ quote(SELF_HOST_EXE) }} \
        --llvm-mc {{ quote(LLVM_MC) }} --llvm-objcopy {{ quote(LLVM_OBJCOPY) }}

check-cross: dewlink
    {{ quote(PYTHON) }} scripts/check_cross.py --compiler {{ quote(SELF_HOST_EXE) }} --objdump {{ quote(OBJDUMP) }} --readelf {{ quote(READELF) }}

check-c *args: dew dewlink dewtest
    {{ quote(PYTHON) }} scripts/check_c.py --dew "build/dew{{ SELF_HOST_SUFFIX }}"
    {{ quote(PYTHON) }} scripts/check_wave4_libc.py {{ args }}
    "build/dew{{ SELF_HOST_SUFFIX }}" test tooling/common/c_pp.dew tooling/cli/tests_c_pp.dew

check-scalar-bitmanip-wide-ops: dewlink
    {{ quote(PYTHON) }} scripts/check_scalar_bitmanip_wide_ops.py --compiler {{ quote(SELF_HOST_EXE) }} --objdump {{ quote(OBJDUMP) }}

check-wasm-runtime: self-host
    {{ quote(PYTHON) }} scripts/check_wasm_runtime.py --compiler {{ quote(SELF_HOST_EXE) }}

check-desktop: dewlink
    {{ quote(PYTHON) }} scripts/check_desktop_runtime.py --compiler {{ quote(SELF_HOST_EXE) }} \
        --runtime-dew {{ quote(SELF_HOST_EXE) }} --objdump {{ quote(OBJDUMP) }} \
        --readobj {{ quote(READOBJ) }} {{ wine_arg }}

self-host:
    #!/usr/bin/env bash
    set -euo pipefail
    output={{ quote(SELF_HOST_EXE) }}
    platform={{ quote(SELF_HOST_PLATFORM) }}
    suffix={{ quote(SELF_HOST_SUFFIX) }}
    mode=seed
    if [[ "$platform" == linux-x86_64 && "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]]; then
        mode=fixed-point
    fi
    stamp="$output.self-host-stamp"
    stamp_tmp="$stamp.tmp"
    spec="$platform|$output|$mode"
    if [[ -x "$output" && -f "$stamp" && "$(command cat "$stamp")" == "$spec" ]]; then
        outdated=false
        for source in justfile \
            scripts/native_link.py \
            tooling/cli/checked_runtime.dew tooling/cli/link_native.dew \
            tooling/cli/link_desktop.dew tooling/cli/link_desktop_debug.dew \
            tooling/cli/dwarf_elf.dew tooling/cli/dwarf_obj.dew \
            scripts/checked_runtime.py \
            scripts/debug_runtime_layout.py scripts/dwarf_elf.py \
            scripts/codeview.py scripts/package_link.py \
            scripts/self_host_matrix.py; do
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
    seed={{ quote(DEW_SEED_COMPILER) }}
    if [[ -z "$seed" ]]; then
        if [[ -x "$output" ]]; then
            seed="$output"
        elif [[ -x "build/seed/dewdrop$suffix" ]]; then
            seed="build/seed/dewdrop$suffix"
        elif command -v dewdrop >/dev/null 2>&1; then
            seed="$(command -v dewdrop)"
        elif [[ -x "$HOME/.dewdrop/dewdrop$suffix" ]]; then
            seed="$HOME/.dewdrop/dewdrop$suffix"
        else
            sh scripts/install.sh --dir "$PWD/build/seed" --no-modify-path --no-skills
            seed="$PWD/build/seed/dewdrop$suffix"
        fi
    fi
    if [[ ! -x "$seed" ]]; then
        echo "seed compiler is not executable: $seed" >&2
        exit 1
    fi
    directory=$(dirname -- "$output")
    mkdir -p -- "$directory"
    stages=$(mktemp -d "$directory/.self-host.XXXXXX")
    trap 'rm -rf -- "$stages"' EXIT
    cp --preserve=mode -- "$seed" "$stages/seed$suffix"
    sh_sources=()
    while IFS= read -r src || [[ -n "$src" ]]; do
        src="${src%$'\r'}"
        [[ -z "$src" || "$src" == \#* ]] && continue
        sh_sources+=("self_host/$src")
    done < self_host/sources.txt
    if [[ "$mode" == fixed-point ]]; then
        linker=$({{ quote(just_executable()) }} --quiet _fresh-compiler-host-dewlink)
        if [[ -n "$linker" ]]; then
            "$stages/seed$suffix" --target x86_64 --os linux "${sh_sources[@]}" > "$stages/stage1.o"
            DEW_ROOT="$PWD" "$linker" --compiler-host --target x86_64 --os linux --compiler "$stages/seed$suffix" "$stages/stage1.o" -o "$stages/stage1"
            "$stages/stage1" --target x86_64 --os linux "${sh_sources[@]}" > "$stages/stage2.o"
            DEW_ROOT="$PWD" "$linker" --compiler-host --target x86_64 --os linux --compiler "$stages/stage1" "$stages/stage2.o" -o "$stages/stage2"
            "$stages/stage2" --target x86_64 --os linux "${sh_sources[@]}" > "$stages/stage3.o"
            DEW_ROOT="$PWD" "$linker" --compiler-host --target x86_64 --os linux --compiler "$stages/stage2" "$stages/stage3.o" -o "$stages/stage3"
        else
            "$stages/seed$suffix" --target x86_64 --os linux "${sh_sources[@]}" > "$stages/stage1.o"
            {{ quote(PYTHON) }} scripts/native_link.py --bootstrap-linux x86_64 "$stages/stage1.o" "$stages/stage1" --compiler "$stages/seed$suffix" --compiler-host
            link_srcs=()
            while IFS= read -r src || [[ -n "$src" ]]; do
                src="${src%$'\r'}"
                [[ -z "$src" || "$src" == \#* ]] && continue
                link_srcs+=("$src")
            done < tooling/cli/sources_link.txt
            "$stages/stage1" --target x86_64 --os linux "${link_srcs[@]}" > "$stages/dewlink.o"
            {{ quote(PYTHON) }} scripts/native_link.py --bootstrap-linux x86_64 "$stages/dewlink.o" "$stages/dewlink" --compiler "$stages/stage1"
            "$stages/stage1" --target x86_64 --os linux "${sh_sources[@]}" > "$stages/stage2.o"
            DEW_ROOT="$PWD" "$stages/dewlink" --compiler-host --target x86_64 --os linux --compiler "$stages/stage1" "$stages/stage2.o" -o "$stages/stage2"
            "$stages/stage2" --target x86_64 --os linux "${sh_sources[@]}" > "$stages/stage3.o"
            DEW_ROOT="$PWD" "$stages/dewlink" --compiler-host --target x86_64 --os linux --compiler "$stages/stage2" "$stages/stage3.o" -o "$stages/stage3"
        fi
        cmp -- "$stages/stage2" "$stages/stage3"
        mv -- "$stages/stage3" "$output"
    else
        host_suffix=""
        case "$(uname -s)" in
            MINGW*|MSYS*|CYGWIN*) host_suffix=".exe" ;;
        esac
        fresh_linker=$({{ quote(just_executable()) }} --quiet _fresh-compiler-host-dewlink)
        if [[ -x "build/dew$host_suffix" && -n "$fresh_linker" ]]; then
            "build/dew$host_suffix" self-host "$platform" "$output" --compiler "$stages/seed$suffix"
        else
            os_name="${platform%%-*}"
            arch="${platform#*-}"
            "$stages/seed$suffix" --target "$arch" --os "$os_name" "${sh_sources[@]}" > "$stages/out.o"
            if [[ "$os_name" == linux && -z "$fresh_linker" && -z "${DEWLINK:-}" ]]; then
                {{ quote(PYTHON) }} scripts/native_link.py --bootstrap-linux "$arch" "$stages/out.o" "$output" --compiler "$stages/seed$suffix" --compiler-host
            else
                linker="${DEWLINK:-$fresh_linker}"
                if [[ -z "$linker" ]]; then
                    if [[ -x "build/dewlink$host_suffix" ]]; then
                        linker="build/dewlink$host_suffix"
                    elif [[ -x "build/seed/dewlink$host_suffix" ]]; then
                        linker="build/seed/dewlink$host_suffix"
                    elif command -v "dewlink$host_suffix" >/dev/null 2>&1; then
                        linker="$(command -v "dewlink$host_suffix")"
                    else
                        echo "dewlink binary not found; build dewlink or set DEWLINK" >&2
                        exit 1
                    fi
                fi
                DEW_ROOT="$PWD" "$linker" --compiler-host --target "$arch" --os "$os_name" --compiler "$stages/seed$suffix" "$stages/out.o" -o "$output"
            fi
        fi
    fi
    printf '%s\n' "$spec" > "$stamp_tmp"
    mv "$stamp_tmp" "$stamp"

# The compiler-host wrap list is compiled into dewlink. This selection
# can run before self-host exists, since dewlink itself depends on it.
_fresh-compiler-host-dewlink:
    #!/usr/bin/env bash
    set -euo pipefail
    host_suffix=""
    case "$(uname -s)" in
        MINGW*|MSYS*|CYGWIN*) host_suffix=".exe" ;;
    esac
    linker="build/dewlink${host_suffix}"
    manifest=tooling/cli/sources_link.txt
    if [[ ! -x "$linker" || ! -s "$manifest" || "$manifest" -nt "$linker" ]]; then exit 0; fi
    while IFS= read -r source || [[ -n "$source" ]]; do
        source="${source%$'\r'}"
        if [[ "$source" =~ ^[[:space:]]*(#|$) ]]; then continue; fi
        if [[ ! -f "$source" || "$source" -nt "$linker" ]]; then exit 0; fi
    done < "$manifest"
    printf '%s\n' "$linker"

# Build a standalone native CLI tool from its sources manifest.
_build-cli-tool name manifest bootstrap_link="false":
    #!/usr/bin/env bash
    set -euo pipefail
    platform={{ quote(SELF_HOST_PLATFORM) }}
    os_name="${platform%%-*}"
    arch={{ quote(SELF_HOST_ARCH) }}
    exe_suffix={{ quote(SELF_HOST_SUFFIX) }}
    host_suffix=""
    case "$(uname -s)" in
        MINGW*|MSYS*|CYGWIN*) host_suffix=".exe" ;;
    esac
    output="build/{{ name }}${exe_suffix}"
    dewlink_bin="build/dewlink${host_suffix}"
    srcs=()
    while IFS= read -r src || [[ -n "$src" ]]; do
        src="${src%$'\r'}"
        [[ "$src" =~ ^[[:space:]]*(#|$) ]] && continue
        srcs+=("$src")
    done < {{ quote(manifest) }}
    if [[ -x "$output" ]]; then
        outdated=false
        deps=({{ quote(SELF_HOST_EXE) }} justfile {{ quote(manifest) }} "${srcs[@]}")
        if [[ {{ quote(bootstrap_link) }} != true ]]; then
            deps+=("$dewlink_bin")
        fi
        for f in "${deps[@]}"; do
            if [[ -e "$f" && "$f" -nt "$output" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]] && [[ -n "$(find runtime -newer "$output" -print -quit)" ]]; then
            outdated=true
        fi
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
    tmp_obj=$(mktemp "build/.{{ name }}.XXXXXX.o")
    output_tmp="build/.{{ name }}.tmp${exe_suffix}"
    output_boot="build/.{{ name }}.boot${exe_suffix}"
    trap 'rm -f -- "$tmp_obj" "$output_tmp" "$output_boot"' EXIT
    {{ quote(SELF_HOST_EXE) }} --target="$arch" --os="$os_name" "${srcs[@]}" > "$tmp_obj"
    if [[ -x "$dewlink_bin" ]]; then
        if [[ "$os_name" == linux ]]; then
            "$dewlink_bin" "$tmp_obj" -o "$output_tmp" --target "$arch" --os "$os_name" --compiler {{ quote(SELF_HOST_EXE) }} --strip
        else
            "$dewlink_bin" "$tmp_obj" -o "$output_tmp" --target "$arch" --os "$os_name" --compiler {{ quote(SELF_HOST_EXE) }}
        fi
    elif [[ {{ quote(bootstrap_link) }} == true ]]; then
        if [[ "$os_name" == linux ]]; then
            {{ quote(PYTHON) }} scripts/native_link.py --bootstrap-linux "$arch" "$tmp_obj" "$output_boot" --compiler {{ quote(SELF_HOST_EXE) }}
            DEW_ROOT="$PWD" "$output_boot" "$tmp_obj" -o "$output_tmp" --target "$arch" --os linux --compiler {{ quote(SELF_HOST_EXE) }} --strip
        else
            boot_linker="${DEWLINK:-}"
            if [[ -z "$boot_linker" ]]; then
                if [[ -x "build/seed/dewlink${host_suffix}" ]]; then
                    boot_linker="build/seed/dewlink${host_suffix}"
                elif [[ -x "$HOME/.dewdrop/dewlink${host_suffix}" ]]; then
                    boot_linker="$HOME/.dewdrop/dewlink${host_suffix}"
                elif [[ -n "${LOCALAPPDATA:-}" && -x "$LOCALAPPDATA/Dewdrop/dewlink${host_suffix}" ]]; then
                    boot_linker="$LOCALAPPDATA/Dewdrop/dewlink${host_suffix}"
                elif command -v "dewlink${host_suffix}" >/dev/null 2>&1; then
                    boot_linker="$(command -v "dewlink${host_suffix}")"
                else
                    echo "missing $dewlink_bin (and no seed/installed dewlink found to bootstrap for $platform)" >&2
                    exit 1
                fi
            fi
            DEW_ROOT="$PWD" "$boot_linker" "$tmp_obj" -o "$output_tmp" --target "$arch" --os "$os_name" --compiler {{ quote(SELF_HOST_EXE) }}
        fi
    else
        echo "missing $dewlink_bin" >&2
        exit 1
    fi
    mv "$output_tmp" "$output"

# Build the standalone zero-libc native Dew linker (`build/dewlink`).
dewlink: self-host
    @{{ quote(just_executable()) }} _build-cli-tool dewlink tooling/cli/sources_link.txt true

# Build the tiny zero-libc native Dew CLI (`build/dew`).
dew: dewlink
    @{{ quote(just_executable()) }} _build-cli-tool dew tooling/cli/sources.txt

# Build the standalone zero-libc native Dew test runner (`build/dewtest`).
dewtest: dewlink
    @{{ quote(just_executable()) }} _build-cli-tool dewtest tooling/cli/sources_test.txt

# Build the standalone zero-libc native Dew benchmark runner (`build/dewbench`).
dewbench: dewlink
    @{{ quote(just_executable()) }} _build-cli-tool dewbench tooling/cli/sources_bench.txt

# Build the standalone zero-libc native Dew differential fuzzer generator (`build/dewfuzz`).
dewfuzz: dewlink
    @{{ quote(just_executable()) }} _build-cli-tool dewfuzz tooling/fuzz/sources.txt

# Build the standalone zero-libc native direct SSA-tape fuzzer generator (`build/dewtapefuzz`).
dewtapefuzz: dewlink
    @{{ quote(just_executable()) }} _build-cli-tool dewtapefuzz tooling/fuzz/sources_tape.txt

# Build the standalone Dew package installer with the Linux host TLS provider.
dewpkg: dewlink
    #!/usr/bin/env bash
    set -euo pipefail
    output=build/dewpkg
    manifest=tooling/dewpkg/sources.txt
    mapfile -t sources < <(grep -v '^[[:space:]]*#' "$manifest" | grep -v '^[[:space:]]*$')
    if [[ -x "$output" ]]; then
        outdated=false
        for f in {{ quote(SELF_HOST_EXE) }} build/dewlink justfile "$manifest" "${sources[@]}"; do
            if [[ -e "$f" && "$f" -nt "$output" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]] && [[ -n "$(find runtime -newer "$output" -print -quit)" ]]; then
            outdated=true
        fi
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
    tmp=$(mktemp -d build/.dewpkg.XXXXXX)
    trap 'rm -rf "$tmp"' EXIT
    {{ quote(SELF_HOST_EXE) }} --target={{ quote(SELF_HOST_ARCH) }} --os=linux "${sources[@]}" > "$tmp/pkg.o"
    build/dewlink "$tmp/pkg.o" -o "$tmp/dewpkg" --target {{ quote(SELF_HOST_ARCH) }} --os linux --allow-extern libc --host-tls --compiler {{ quote(SELF_HOST_EXE) }} --strip
    mv "$tmp/dewpkg" "$output"

tools: dew dewlink dewfmt dewbug dewtest dewbench dewdis dewpkg

check-dewpkg: dewpkg dewtest
    build/dewtest --allow-extern libc --host-tls @tooling/dewpkg/sources.txt tooling/dewpkg/tests.dew

# Run all native Dew CLI & tool unit tests and CLI consistency checks.
check-cli: tools check-stdlib-manifest
    #!/usr/bin/env bash
    set -euo pipefail
    tmp_logs=$(mktemp -d build/.check-cli.XXXXXX)
    trap 'rm -rf -- "$tmp_logs"' EXIT
    py={{ quote(PYTHON) }}
    comp={{ quote(SELF_HOST_EXE) }}
    pids=()
    names=()
    launch() {
        local name="$1"; shift
        ( set -euo pipefail; "$@" ) >"$tmp_logs/$name.log" 2>&1 &
        pids+=($!)
        names+=("$name")
    }
    launch unit_a bash -euo pipefail -c '
        build/dewtest --allow-extern libc --host-tls @tooling/dewpkg/sources.txt tooling/dewpkg/tests.dew
        build/dewtest fixtures/checked/stdlib_binbuf_test.dew stdlib/bytes.dew stdlib/binbuf.dew
        build/dewtest fixtures/checked/stdlib_flags_test.dew stdlib/bytes.dew stdlib/args.dew stdlib/flags.dew
        build/dewtest --target=wasm32-wasi fixtures/checked/stdlib_flags_test.dew stdlib/bytes.dew stdlib/args.dew stdlib/flags.dew
        build/dewtest fixtures/checked/stdlib_proc_test.dew stdlib/types.dew stdlib/bytes.dew stdlib/io.dew stdlib/fs.dew stdlib/args.dew stdlib/env.dew stdlib/path.dew stdlib/process.dew
        build/dewtest tooling/cli/tests_bench.dew tooling/cli/bench_stats.dew @scripts/dew/std_deps.rsp
    '
    launch unit_b bash -euo pipefail -c '
        build/dewtest tooling/cli/tests_package.dew tooling/cli/source_args.dew tooling/cli/package_link.dew tooling/cli/tune_align.dew @scripts/dew/std_deps.rsp stdlib/json.dew
        build/dewtest tooling/cli/tests_elf_wasm.dew tooling/common/byte_pack.dew tooling/cli/elf_wasm.dew tooling/cli/checked_runtime.dew tooling/cli/wasm_debug.dew tooling/cli/link_wasm.dew tooling/cli/link_wasm_js.dew @scripts/dew/std_deps.rsp stdlib/json.dew
        build/dewtest tooling/cli/tests_elf_linker.dew tooling/common/byte_pack.dew tooling/cli/dwarf_crypto.dew tooling/cli/elf_wasm.dew tooling/cli/elf_linker.dew stdlib/binbuf.dew @scripts/dew/std_deps.rsp
        build/dewtest tooling/cli/tests_dwarf_elf.dew tooling/common/byte_pack.dew tooling/cli/dwarf_crypto.dew tooling/cli/dwarf_elf.dew tooling/cli/dwarf_obj.dew tooling/cli/elf_wasm.dew tooling/cli/elf_linker.dew stdlib/binbuf.dew @scripts/dew/std_deps.rsp
        build/dewtest tooling/cli/tests_c_pp.dew tooling/common/c_pp.dew @scripts/dew/std_deps.rsp
    '
    launch cli_consistency build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_cli_consistency.dew
    launch cli_misc bash -euo pipefail -c '
        "$1" scripts/check_run_cache.py
        build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_dew_tests.dew
        "$1" scripts/check_stdlib_auto_resolve.py
        "$1" scripts/check_dewdis.py --compiler "$2"
    ' _ "$py" "$comp"
    failed=0
    for i in "${!pids[@]}"; do
        rc=0
        wait "${pids[$i]}" || rc=$?
        cat "$tmp_logs/${names[$i]}.log"
        if [[ "$rc" -ne 0 ]]; then
            echo "check-cli FAILED in ${names[$i]} (rc=$rc)" >&2
            failed=1
        fi
    done
    if [[ "$failed" -ne 0 ]]; then exit 1; fi
    # Run freshness check last because it temporarily bumps source mtimes.
    "$py" scripts/check_artifact_freshness.py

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
    {{ quote(STRIP) }} {{ STRIP_FLAGS }} "$temporary"
    mapfile -t sources < <(grep -v '^[[:space:]]*#' self_host/sources.txt | grep -v '^[[:space:]]*$' | sed 's/\r$//; s|^|self_host/|')
    "$input" --target=wasm32-wasi "${sources[@]}" > "$expected"
    "$temporary" --target=wasm32-wasi "${sources[@]}" > "$actual"
    cmp "$expected" "$actual"
    mv "$temporary" "$output"
    printf 'built %s: %s -> %s bytes\n' "$output" "$(wc -c < "$input")" "$(wc -c < "$output")"

check-self-host-native: dewtest
    build/dewtest self-host-native --prepare-with {{ quote(SELF_HOST_EXE) }} --compiler {{ quote(SELF_HOST_EXE) }} \
        --report build/self-host-measurements.json

check-clobber: dew
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_register_clobbers.dew -- {{ quote(SELF_HOST_PLATFORM) }} {{ quote(SELF_HOST_EXE) }}

check-loop-alignment: dew
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_loop_alignment.dew -- {{ quote(SELF_HOST_EXE) }}

check-nested-loop-spills: self-host
    {{ quote(PYTHON) }} scripts/check_nested_loop_spills.py --compiler {{ quote(SELF_HOST_EXE) }}

check-compile-budget *args: self-host
    {{ quote(PYTHON) }} scripts/check_compile_budget.py --compiler {{ quote(SELF_HOST_EXE) }} {{ args }}

check-x86-backward-coverage: self-host
    {{ quote(PYTHON) }} scripts/check_x86_backward_coverage.py --compiler {{ quote(SELF_HOST_EXE) }}

check-spills: dew
    {{ quote(PYTHON) }} scripts/check_nested_loop_spills.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_x86_rematerialization.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_x86_backward_coverage.py --compiler {{ quote(SELF_HOST_EXE) }}
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_register_spills.dew -- {{ quote(SELF_HOST_EXE) }}

check-diagnostics: dew
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/check_diagnostics.dew -- --compiler {{ quote(SELF_HOST_EXE) }}

check-scoped-tasks: dewlink
    {{ quote(PYTHON) }} scripts/check_scoped_tasks.py --compiler {{ quote(SELF_HOST_EXE) }} {{ wine_arg }}

check-self-host-rebuild: self-host dewlink dewtest
    build/dewtest self-host-native --prepare-with {{ quote(SELF_HOST_EXE) }} --fixtures {{ quote(SELF_REBUILD / "fixtures") }}
    build/dewtest self-host-wasm --compiler {{ quote(SELF_HOST_EXE) }} \
        --fixtures {{ quote(SELF_REBUILD / "fixtures") }} --output {{ quote(SELF_REBUILD) }}

check-self-host-native-rebuild: check-self-host-rebuild _link-self-host-rebuild check-self-host-parity _check-self-host-fp

_link-self-host-rebuild: dewlink dewtest
    #!/usr/bin/env bash
    set -euo pipefail
    platform={{ quote(SELF_HOST_PLATFORM) }}
    os_name="${platform%%-*}"
    arch={{ quote(SELF_HOST_ARCH) }}
    suffix={{ quote(SELF_HOST_SUFFIX) }}
    rebuild={{ quote(SELF_REBUILD) }}
    if [[ "$(uname -s)" == Linux ]]; then
        {{ quote(just_executable()) }} dew
    fi
    build/dewlink --compiler-host --target "$arch" --os "$os_name" --compiler {{ quote(SELF_HOST_EXE) }} \
        "$rebuild/fixtures/complete-compiler.$arch.o" -o "$rebuild/dewdrop-native$suffix"
    {{ quote(SELF_HOST_EXE) }} --target="$arch" < fixtures/self-host-native.dew > "$rebuild/probe.o"
    build/dewlink --target "$arch" --os "$os_name" --compiler {{ quote(SELF_HOST_EXE) }} \
        "$rebuild/probe.o" -o "$rebuild/probe$suffix"
    probes=$(build/dewtest self-host-matrix execution-probes)
    for fixture in $probes; do
        build/dewlink --target "$arch" --os "$os_name" --compiler {{ quote(SELF_HOST_EXE) }} \
            "$rebuild/fixtures/$fixture.$arch.o" -o "$rebuild/$fixture$suffix"
    done

check-self-host-parity: dewtest
    build/dewtest self-host-native --compiler {{ quote(SELF_PARITY_COMPILER) }} \
        --fixtures {{ quote(SELF_PARITY_FIXTURES) }} --rebuild --rebuild-native-all \
        --samples {{ quote(env("DEW_SELF_HOST_SAMPLES", "1")) }} \
        --probe {{ quote(SELF_PARITY_PROBE) }} \
        --execution-probe-directory {{ quote(SELF_PARITY_PROBE_DIRECTORY) }} \
        --execution-probe-suffix {{ quote(SELF_PARITY_PROBE_SUFFIX) }} --report {{ quote(SELF_PARITY_REPORT) }}

_check-self-host-fp:
    if [ {{ quote(SELF_HOST_PLATFORM) }} = linux-x86_64 ]; then \
        {{ quote(PYTHON) }} scripts/check_native_fp_effects.py \
            --compiler {{ quote(SELF_REBUILD / "dewdrop-native") }} --cc {{ quote(CC) }}; \
    fi

check-stdlib-modules *modules: dewlink check-stdlib-manifest
    {{ quote(PYTHON) }} scripts/check_stdlib_modules.py --compiler {{ quote(SELF_HOST_EXE) }} {{ modules }}

check-io-net-tls-wasi2: dew dewtest check-stdlib-manifest
    {{ quote(PYTHON) }} scripts/check_io_net_tls_wasi2.py

check-foreign-imports: dewlink
    {{ quote(PYTHON) }} scripts/check_foreign_imports.py --compiler {{ quote(SELF_HOST_EXE) }}

check-native-ffi *args: dewlink
    {{ quote(PYTHON) }} scripts/check_native_ffi.py --compiler {{ quote(SELF_HOST_EXE) }} {{ args }}

dewbug: dew dewlink
    #!/usr/bin/env bash
    set -euo pipefail
    output=build/dewbug
    manifest=dewbug/sources.txt
    mapfile -t srcs < <(grep -v '^[[:space:]]*#' "$manifest" | grep -v '^[[:space:]]*$')
    if [[ -x "$output" ]]; then
        outdated=false
        for f in {{ quote(SELF_HOST_EXE) }} build/dewlink justfile scripts/dew/build_dewbug.dew "$manifest" "${srcs[@]}"; do
            if [[ -e "$f" && "$f" -nt "$output" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]] && [[ -n "$(find dewbug/native runtime -newer "$output" -print -quit)" ]]; then
            outdated=true
        fi
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/build_dewbug.dew -- --compiler {{ quote(SELF_HOST_EXE) }} --output "$output"

check-dewbug: self-host dewbug
    {{ quote(PYTHON) }} scripts/check_dewbug.py --compiler {{ quote(SELF_HOST_EXE) }}

check-wasm-js: dew
    {{ quote(PYTHON) }} scripts/check_wasm_js.py

check-wide-params: dew language-service
    {{ quote(PYTHON) }} scripts/check_wide_params.py

check-const-exprs: dew
    {{ quote(PYTHON) }} scripts/check_const_exprs.py

check-bench: dew language-service dewfmt dewbench
    {{ quote(PYTHON) }} scripts/check_bench.py

language-service: dew
    #!/usr/bin/env bash
    set -euo pipefail
    outputs=(
        build/language-service/dew-language.mjs
        build/language-service/dew-language.wasm
        build/language-service/dew-language.d.ts
        build/language-service/dewbug.mjs
        build/language-service/dewbug.wasm
        build/language-service/dewbug.d.ts
        build/language-service/dewdis.mjs
        build/language-service/dewdis.wasm
        build/language-service/dewdis.d.ts
        build/language-service/dewdrop.wasm
    )
    oldest=""
    all_exist=true
    for out in "${outputs[@]}"; do
        if [[ ! -f "$out" ]]; then
            all_exist=false
            break
        fi
        if [[ -z "$oldest" || "$oldest" -nt "$out" ]]; then
            oldest="$out"
        fi
    done
    if [[ "$all_exist" == true ]]; then
        outdated=false
        mapfile -t ls_srcs < <(grep -v '^[[:space:]]*#' tooling/analysis/sources.txt | grep -v '^[[:space:]]*$' | sed 's|^|tooling/analysis/|')
        mapfile -t dbg_srcs < <(grep -v '^[[:space:]]*#' dewbug/sources_wasm.txt | grep -v '^[[:space:]]*$')
        mapfile -t dis_srcs < <(grep -v '^[[:space:]]*#' tooling/dis/sources_wasm.txt | grep -v '^[[:space:]]*$')
        for f in {{ quote(SELF_HOST_EXE) }} build/dew build/dewlink justfile \
            scripts/dew/build_language_service.dew scripts/link_wasm_js.py scripts/link_wasm.py \
            tooling/analysis/sources.txt dewbug/sources_wasm.txt tooling/dis/sources_wasm.txt \
            "${ls_srcs[@]}" "${dbg_srcs[@]}" "${dis_srcs[@]}"; do
            if [[ -e "$f" && "$f" -nt "$oldest" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]] && [[ -n "$(find self_host runtime -newer "$oldest" -print -quit)" ]]; then
            outdated=true
        fi
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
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
    #!/usr/bin/env bash
    set -euo pipefail
    output=build/dewfmt
    if [[ -x "$output" ]]; then
        outdated=false
        for f in {{ quote(SELF_HOST_EXE) }} justfile scripts/dew/build_fmt.dew \
            runtime/foundation/unit.dew runtime/foundation/native_memory.dew \
            tooling/common/syntax_lex.dew tooling/fmt/format_core.dew tooling/fmt/dew_fmt.dew \
            runtime/linux/{{ SELF_HOST_ARCH }}.S runtime/foundation/linux_syscalls.S \
            runtime/checked/stdlib_io_linux.S; do
            if [[ -e "$f" && "$f" -nt "$output" ]]; then
                outdated=true
                break
            fi
        done
        if [[ "$outdated" == false ]]; then exit 0; fi
    fi
    build/dew run @scripts/dew/std_deps.rsp scripts/dew/build_fmt.dew

dewdis: dewlink
    @{{ quote(just_executable()) }} _build-cli-tool dewdis tooling/dis/sources.txt

alias fmt-bin := dewfmt

check-fmt: dewfmt language-service
    node editors/vscode/test/fmt.test.mjs

check-language-service: language-service dewfmt check-stdlib-manifest
    node editors/vscode/test/extension.test.js
    node editors/vscode/test/grammar.test.js --all
    node editors/vscode/test/lsp.test.mjs
    node editors/vscode/test/fmt.test.mjs

# Verify opaque ADT enforcement and thin single-value newtype enums.
check-opaque-newtypes: dew dewtest
    {{ quote(PYTHON) }} scripts/check_opaque_newtypes.py --compiler {{ quote(SELF_HOST_EXE) }}

# Verify type-namespaced functions, value/ref receiver aliasing, and stdlib methods.
check-type-namespaced-functions: dewlink check-stdlib-manifest
    {{ quote(PYTHON) }} scripts/check_type_namespaced_functions.py --compiler {{ quote(SELF_HOST_EXE) }}

# Verify unary `&T` reference type syntax across native, Wasm, cross-targets, and diagnostics.
check-unary-ref-types: dewlink
    {{ quote(PYTHON) }} scripts/check_unary_ref_types.py --compiler {{ quote(SELF_HOST_EXE) }}

check-str-view: dewlink
    {{ quote(PYTHON) }} scripts/check_str_view.py --compiler {{ quote(SELF_HOST_EXE) }}

# Verify `b'x'` byte character literals across native, Wasm, cross-targets, and diagnostics.
check-byte-char-literals: dewlink
    {{ quote(PYTHON) }} scripts/check_byte_char_literals.py --compiler {{ quote(SELF_HOST_EXE) }}

# Verify checked `&Struct` / `Ref<Struct>` and `&Newtype` borrows across all 4 targets.
check-struct-borrows: dewlink
    {{ quote(PYTHON) }} scripts/check_struct_borrows.py --compiler {{ quote(SELF_HOST_EXE) }}

# Verify file-private (`local`) visibility across multi-file packages.
check-local-visibility: dewlink
    {{ quote(PYTHON) }} scripts/check_local_visibility.py --compiler {{ quote(SELF_HOST_EXE) }}

# Verify #impl(eq|ord|hash|default) decorators, type-variable constraints, and generic Array::sort.
check-impl-decorators: dewtest
    {{ quote(PYTHON) }} scripts/check_impl_decorators.py --compiler {{ quote(SELF_HOST_EXE) }} --dewtest build/dewtest

# Verify profile-configurable 256 caps (specializations, scratch slots, recursion depth).
check-profile-caps *args: dew dewlink
    {{ quote(PYTHON) }} scripts/check_profile_caps.py --compiler {{ quote(SELF_HOST_EXE) }} {{ args }}

# Verify recursive function optimizations (TCO, shrink-wrapping, 1-level self-inlining, probe promotion).
check-recursive-opts: dew dewlink
    {{ quote(PYTHON) }} scripts/check_recursive_opts.py --compiler {{ quote(SELF_HOST_EXE) }}

# Verify native memory primitives, layouts, atomics, kernel profile, and allocators.
check-native-memory: self-host dewlink dew
    {{ quote(PYTHON) }} scripts/check_native_memory.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_wave1_prereqs.py --compiler {{ quote(SELF_HOST_EXE) }}

# Verify the opt-in SSA IR verifier (--verify-ir), fault-injection checks, and capacity guards.
check-verify-ir *args: dewlink
    {{ quote(PYTHON) }} scripts/check_verify_ir.py --compiler {{ quote(SELF_HOST_EXE) }} {{ args }}

# Verify mid-end VEC_PLAN IR, TargetProfile vector capability/cost gating, and cross-target parity.
check-vec-loop-plan: dewlink
    {{ quote(PYTHON) }} scripts/check_vec_loop_plan.py --compiler {{ quote(SELF_HOST_EXE) }}

# Verify numbered self_host/ layer directionality and cross-backend isolation via dewtest.
check-layers: dewtest
    build/dewtest check-layers --self-test

# Verify cross-backend isolation boundaries in self_host/.
check-backend-isolation:
    {{ quote(PYTHON) }} scripts/check_backend_isolation.py

# Verify IR schema single-source-of-truth and raw-numeric comparison ratchet in self_host/.
check-ir-schema:
    {{ quote(PYTHON) }} scripts/check_ir_schema.py

# Verify per-pass differential translation validation (`--validate-passes`) across 4 targets, C99 mem2reg, and fault-injection.
check-pass-tv: dew
    {{ quote(PYTHON) }} scripts/check_pass_tv.py --compiler {{ quote(SELF_HOST_EXE) }} --dew build/dew

# Run a deterministic prover differential fuzz smoke (`dewfuzz --prove-mode` + `--inject-false`).
check-prove-fuzz *args: dewfuzz
    {{ quote(PYTHON) }} scripts/fuzz_prove.py --compiler {{ quote(SELF_HOST_EXE) }} --generator build/dewfuzz {{ args }}

# Run a fast deterministic 15-seed differential fuzz smoke across x86_64, aarch64, riscv64, and wasm32-wasi.
check-fuzz *args: dewfuzz
    {{ quote(PYTHON) }} scripts/fuzz_diff.py --compiler {{ quote(SELF_HOST_EXE) }} --generator build/dewfuzz {{ args }}

# Run a 50-seed differential fuzz smoke (or pass `--seeds N` / `--minutes M` for Tier 1 CI).
fuzz-smoke *args: dewfuzz
    {{ quote(PYTHON) }} scripts/fuzz_diff.py --compiler {{ quote(SELF_HOST_EXE) }} --generator build/dewfuzz --default-seeds 50 {{ args }}

# Run a fast deterministic 20-seed direct SSA-tape differential fuzz smoke across x86_64, aarch64, riscv64, and wasm32-wasi.
check-tape-fuzz *args: dewtapefuzz
    {{ quote(PYTHON) }} scripts/tape_fuzz_diff.py --compiler {{ quote(SELF_HOST_EXE) }} --generator build/dewtapefuzz {{ args }}

# Run a 50-seed direct SSA-tape differential fuzz smoke across all 4 targets.
tape-fuzz-smoke *args: dewtapefuzz
    {{ quote(PYTHON) }} scripts/tape_fuzz_diff.py --compiler {{ quote(SELF_HOST_EXE) }} --generator build/dewtapefuzz --default-seeds 50 {{ args }}

# Verify formal verification (`--prove`) end-to-end: adversarial TCB forged-proof-tape tests,
# optimizer fact bridge (guard/bounds/conditional enum payload elision), parity, flag-off byte-identity,
# prover soundness regressions, and full 99-file self_host/ `--prove` verification.
check-formal-verify: dew
    {{ quote(PYTHON) }} scripts/check_formal_verification.py --compiler {{ quote(SELF_HOST_EXE) }} --dew build/dew

# Verify the native Lean 4 frontend, bundled stdlib/lean modules, checkpoints, fail-closed negatives, and Lean <-> Dew interop.
check-lean: dew
    {{ quote(PYTHON) }} scripts/check_lean.py --compiler {{ quote(SELF_HOST_EXE) }} --dew build/dew

# Fast Tier 0 Lean 4 frontend, 24-proof corpus & interop smoke check (< 5s).
check-lean-smoke: dew
    {{ quote(PYTHON) }} scripts/check_lean.py --compiler {{ quote(SELF_HOST_EXE) }} --dew build/dew --smoke

# Run the 24-proof complex Lean 4 corpus smoke suite.
check-lean-corpus: dew
    {{ quote(PYTHON) }} scripts/check_lean.py --compiler {{ quote(SELF_HOST_EXE) }} --dew build/dew --corpus

# Run the opt-in upstream Lean 4 differential and adversarial soundness harness.
check-lean-diff *args: dew
    {{ quote(PYTHON) }} scripts/check_lean_diff.py --compiler {{ quote(SELF_HOST_EXE) }} --dew build/dew {{ args }}

# Verify the zero-AST direct-to-SSA state-machine K1 frontend (`fixtures/k1/`).
check-k1: dew
    {{ quote(PYTHON) }} scripts/check_k1.py --compiler {{ quote(SELF_HOST_EXE) }} --dew build/dew

# Verify the zero-AST direct-to-SSA state-machine Zig frontend (`fixtures/zig/`) across 4 targets.
check-zig: self-host dewlink
    {{ quote(PYTHON) }} scripts/check_zig.py --compiler {{ quote(SELF_HOST_EXE) }} --dewlink build/dewlink

# Verify the zero-AST direct-to-SSA Rust frontend, SSA-tape borrow checker, and 6-language `#repr(rust)` interop across 4 targets.
check-rust: self-host dewlink dew
    {{ quote(PYTHON) }} scripts/check_rust.py --compiler {{ quote(SELF_HOST_EXE) }} --dewlink build/dewlink --dew build/dew

# Verify DewIR capability flags, legalization pass, and 4-target parity (x86_64, wasm32, aarch64, riscv64).
check-dewir-parity: self-host dewlink
    {{ quote(PYTHON) }} scripts/check_dewir_parity.py --compiler {{ quote(SELF_HOST_EXE) }} --dewlink build/dewlink

# Formally verify all 99 self_host/ compiler modules with `--prove-strict` across x86_64 and wasm32.
check-self-host-prove: self-host
    {{ quote(PYTHON) }} scripts/check_formal_verification.py --compiler {{ quote(SELF_HOST_EXE) }} --dew build/dew --self-host-only

# Formally verify all 90 CLI tool `.dew` files (34 manifests/targets) with `--prove-only --prove-strict`.
check-cli-prove: self-host
    {{ quote(PYTHON) }} scripts/check_formal_verification.py --compiler {{ quote(SELF_HOST_EXE) }} --dew build/dew --cli-tools-only

# Run the cross-language formal verification benchmark suite (`benchmarks/formal/`) and update RESULTS.md.
bench-formal *args: self-host dew
    {{ quote(PYTHON) }} benchmarks/formal/run_formal_benchmarks.py --include-self-host --report {{ args }}

# Run the large-scale Lean 4 corpus benchmarks (FLT, lean-openssl, lean-bench) on slean 1.29.0 vs Lean 4 + dew lean diagnostics.
bench-slean-corpus *args: self-host dew
    {{ quote(PYTHON) }} benchmarks/formal/slean_corpus/run_slean_corpus.py {{ args }}

# Compile all positive fixtures/proofs/*.dew with --verify-ir --verify-clobber across all native ISAs
# and wasm32-unknown, plus run fast indirect-recursion and guard-purity proof checks.
check-proofs-fast: dewlink
    #!/usr/bin/env bash
    set -euo pipefail
    {{ quote(PYTHON) }} scripts/check_indirect_recursion.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} scripts/check_guard_purity.py --compiler {{ quote(SELF_HOST_EXE) }}
    {{ quote(PYTHON) }} - {{ quote(SELF_HOST_EXE) }} <<'PY'
    from concurrent.futures import ThreadPoolExecutor
    import glob, os, subprocess, sys
    compiler = sys.argv[1]
    negative_cycle = {
        "fixtures/proofs/indirect-guarded-cycle.dew",
        "fixtures/proofs/indirect-known-cycle.dew",
        "fixtures/proofs/indirect-late-cycle.dew",
        "fixtures/proofs/indirect-merged-cycle.dew",
    }
    fixtures = sorted(glob.glob("fixtures/proofs/*.dew"))
    missing_neg = sorted(negative_cycle - set(fixtures))
    if missing_neg:
        raise SystemExit(f"missing expected negative_cycle proof fixtures: {missing_neg}")

    def check_fixture(src):
        if src in negative_cycle:
            for target in ("x86_64", "aarch64", "riscv64"):
                flags = [f"--target={target}", "--os=linux", "--verify-ir", "--verify-clobber"]
                res = subprocess.run([compiler, *flags, src], capture_output=True)
                if res.returncode == 0 or res.stdout or b"recursive fn" not in res.stderr:
                    raise SystemExit(
                        f"negative cycle fixture {src} did not fail with recursion diagnostic under {' '.join(flags)} "
                        f"(rc={res.returncode}, stdout={len(res.stdout)}B):\n"
                        + res.stderr.decode("utf-8", "replace")
                    )
            return ("neg", 0)
        for target in ("x86_64", "aarch64", "riscv64"):
            flags = [f"--target={target}", "--os=linux", "--verify-ir", "--verify-clobber"]
            res = subprocess.run([compiler, *flags, src], capture_output=True)
            if res.returncode != 0:
                raise SystemExit(
                    f"proof fixture {src} failed under {' '.join(flags)} (rc={res.returncode}):\n"
                    + res.stderr.decode("utf-8", "replace")
                )
        wres = subprocess.run([compiler, "--target=wasm32-unknown", "--verify-ir", src], capture_output=True)
        if wres.returncode == 0:
            return ("pos", 1)
        if b"function pointer operations require a native target" not in wres.stderr:
            raise SystemExit(
                f"proof fixture {src} failed unexpectedly under wasm32-unknown (rc={wres.returncode}):\n"
                + wres.stderr.decode("utf-8", "replace")
            )
        return ("pos", 0)

    checked = 0
    neg_checked = 0
    wasm_ok = 0
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        for kind, wasm_hit in pool.map(check_fixture, fixtures):
            if kind == "neg":
                neg_checked += 1
            else:
                checked += 1
                wasm_ok += wasm_hit
    print(f"check-proofs-fast: {checked} positive + {neg_checked} negative-cycle proof fixtures verified (x86_64/aarch64/riscv64 + {wasm_ok} wasm32-unknown)")
    PY

# Tier 0 — Fast PR Gate (< 60s): compile budget, SSA verifier, debug-info .text byte-identity,
# clobber, numbered layers, IR schema, x86 backward coverage, fast self-host parity, checked runtime,
# and proof fixtures. Pass `mode="full"` for full 6-config self_host --verify-ir + PR #95 fault injection.
check-tier0 checked_runtime_flags="" mode="fast": self-host dewlink dew dewtest
    #!/usr/bin/env bash
    set -euo pipefail
    t_start=$(date +%s)
    mode={{ quote(mode) }}
    # 1. Run compile-budget isolated first (dd_copy == 0, w=0 == default parity, RSS & latency)
    #    so concurrent CPU load never perturbs latency measurements.
    if [[ "$mode" == full ]]; then
        {{ quote(just_executable()) }} check-compile-budget
    else
        {{ quote(just_executable()) }} check-compile-budget --samples 1
    fi
    # 2. Run --verify-ir in parallel with the remaining fast Tier 0 invariant checks.
    tmp_logs=$(mktemp -d build/.tier0.XXXXXX)
    trap 'rm -rf -- "$tmp_logs"' EXIT
    (
        if [[ "$mode" == full ]]; then
            {{ quote(just_executable()) }} check-verify-ir
        else
            {{ quote(just_executable()) }} check-verify-ir --fast
        fi
    ) >"$tmp_logs/verify-ir.log" 2>&1 &
    pid_verify=$!
    (
        set -euo pipefail
        {{ quote(just_executable()) }} check-self-host-native
        {{ quote(just_executable()) }} check-layers
        {{ quote(just_executable()) }} check-backend-isolation
        {{ quote(just_executable()) }} check-ir-schema
        {{ quote(just_executable()) }} check-x86-backward-coverage
        {{ quote(just_executable()) }} check-clobber
        {{ quote(just_executable()) }} check-checked-runtime {{ checked_runtime_flags }}
        {{ quote(just_executable()) }} check-proofs-fast
        {{ quote(just_executable()) }} check-formal-verify
        {{ quote(just_executable()) }} check-lean-smoke
    ) >"$tmp_logs/fast.log" 2>&1 &
    pid_fast=$!
    rc_fast=0
    wait "$pid_fast" || rc_fast=$?
    cat "$tmp_logs/fast.log"
    rc_verify=0
    wait "$pid_verify" || rc_verify=$?
    cat "$tmp_logs/verify-ir.log"
    if [[ "$rc_fast" -ne 0 || "$rc_verify" -ne 0 ]]; then
        echo "check-tier0 FAILED (fast=$rc_fast, verify-ir=$rc_verify)" >&2
        exit 1
    fi
    t_end=$(date +%s)
    printf 'check-tier0 PASSED in %ds\n' "$((t_end - t_start))"

# CI Tier 0 — Fast PR Gate (< 60s) paired with parallel `checks-formal` and `checks-stdlib-runtime` jobs.
ci-tier0: self-host dewlink dew dewtest
    #!/usr/bin/env bash
    set -euo pipefail
    t_start=$(date +%s)
    {{ quote(just_executable()) }} check-compile-budget --samples 1
    tmp_logs=$(mktemp -d build/.ci-tier0.XXXXXX)
    trap 'rm -rf -- "$tmp_logs"' EXIT
    (
        {{ quote(just_executable()) }} check-verify-ir --fast
    ) >"$tmp_logs/verify-ir.log" 2>&1 &
    pid_verify=$!
    (
        set -euo pipefail
        {{ quote(just_executable()) }} check-self-host-native
        {{ quote(just_executable()) }} check-layers
        {{ quote(just_executable()) }} check-backend-isolation
        {{ quote(just_executable()) }} check-ir-schema
        {{ quote(just_executable()) }} check-x86-backward-coverage
        {{ quote(just_executable()) }} check-clobber
        {{ quote(just_executable()) }} check-proofs-fast
        {{ quote(just_executable()) }} check-lean-smoke
    ) >"$tmp_logs/fast.log" 2>&1 &
    pid_fast=$!
    rc_fast=0
    wait "$pid_fast" || rc_fast=$?
    cat "$tmp_logs/fast.log"
    rc_verify=0
    wait "$pid_verify" || rc_verify=$?
    cat "$tmp_logs/verify-ir.log"
    if [[ "$rc_fast" -ne 0 || "$rc_verify" -ne 0 ]]; then
        echo "ci-tier0 FAILED (fast=$rc_fast, verify-ir=$rc_verify)" >&2
        exit 1
    fi
    t_end=$(date +%s)
    printf 'ci-tier0 PASSED in %ds\n' "$((t_end - t_start))"

# CI helper: install Ubuntu runner dependencies and verify/extract cached tool archives.
# Profiles: bootstrap | formal | build | core | release-core | full | foundation
ci-setup-ubuntu profile="core":
    #!/usr/bin/env bash
    set -euo pipefail
    profile={{ quote(profile) }}
    runner_temp="${RUNNER_TEMP:-$PWD/build}"
    downloads="$runner_temp/ci-downloads"
    if [[ "$profile" == foundation ]]; then
        downloads="$runner_temp/foundation-downloads"
    fi
    mkdir -p "$downloads"

    # Remove flaky Microsoft apt source on GitHub Ubuntu runners (prevents 403 Forbidden).
    sudo rm -f /etc/apt/sources.list.d/microsoft-prod.list
    sudo apt-get update
    case "$profile" in
        bootstrap)
            sudo apt-get install -y --no-install-recommends clang lld llvm strace libssl-dev
            ;;
        formal)
            sudo apt-get install -y --no-install-recommends clang lld llvm
            ;;
        build)
            python3 -c "import wasmtime" 2>/dev/null || python3 -m pip install -q -r requirements-check.txt
            sudo apt-get install -y --no-install-recommends clang lld llvm strace libssl-dev time
            ;;
        core|release-core)
            python3 -c "import wasmtime" 2>/dev/null || python3 -m pip install -q -r requirements-check.txt
            sudo apt-get install -y --no-install-recommends clang lld llvm libssl-dev time
            ;;
        full)
            python3 -c "import wasmtime" 2>/dev/null || python3 -m pip install -q -r requirements-check.txt
            sudo apt-get install -y --no-install-recommends clang lld llvm libssl-dev time
            ;;
        foundation)
            sudo apt-get install -y --no-install-recommends clang lld llvm wabt python3-venv
            python3 -m venv "$runner_temp/foundation-env"
            "$runner_temp/foundation-env/bin/python" -m pip install -q -r requirements-check.txt
            ;;
        *)
            echo "ci-setup-ubuntu: unknown profile '$profile'" >&2
            exit 2
            ;;
    esac
    if [[ "$profile" != foundation && -n "${GITHUB_ENV:-}" ]]; then
        echo "PYTHON=$(command -v python3)" >> "$GITHUB_ENV"
    fi

    # Pinned Binaryen 134.a (profiles that invoke wasm-merge or wasm-opt)
    if [[ "$profile" != bootstrap && "$profile" != formal ]]; then
        archive=binaryen-version_134.a-x86_64-linux.tar.gz
        if [[ ! -f "$downloads/$archive" ]]; then
            curl --fail --location --retry 3 --output "$downloads/$archive" \
                "https://github.com/WebAssembly/binaryen/releases/download/version_134.a/$archive"
        fi
        printf '%s  %s\n' '1d36402f83ccef82f7d53ed5cc4a1f55b73b4e9e141e469397cdcdc33d46f6dd' "$downloads/$archive" | sha256sum --check
        tar -xf "$downloads/$archive" -C "$runner_temp"
        if [[ -n "${GITHUB_PATH:-}" ]]; then
            echo "$runner_temp/binaryen-version_134.a/bin" >> "$GITHUB_PATH"
        fi
    fi

    # Pinned QEMU 10.2.1 + WASI adapter v51.0.1 (full and foundation profiles)
    if [[ "$profile" == full || "$profile" == foundation ]]; then
        qemu_package=qemu-user_10.2.1+ds-1ubuntu3_amd64.deb
        if [[ ! -f "$downloads/$qemu_package" ]]; then
            curl --fail --location --retry 3 --output "$downloads/$qemu_package" \
                "https://archive.ubuntu.com/ubuntu/pool/universe/q/qemu/$qemu_package"
        fi
        printf '%s  %s\n' 'e6bdaac070232a44b8657cad84ac0853d84b7167b55af82370af040291f55bd8' "$downloads/$qemu_package" | sha256sum --check
        dpkg-deb --extract "$downloads/$qemu_package" "$runner_temp/qemu-user"
        if [[ -n "${GITHUB_PATH:-}" ]]; then
            echo "$runner_temp/qemu-user/usr/bin" >> "$GITHUB_PATH"
        fi
        wasi_adapter="$downloads/wasi-adapter.wasm"
        if [[ "$profile" == foundation ]]; then
            wasi_adapter="$downloads/wasi-adapter-v51.0.1.wasm"
        fi
        if [[ ! -f "$wasi_adapter" ]]; then
            curl --fail --location --retry 3 --output "$wasi_adapter" \
                "https://github.com/bytecodealliance/wasmtime/releases/download/v51.0.1/wasi_snapshot_preview1.command.wasm"
        fi
        printf '%s  %s\n' '44be20650d407ff6c42c07b14bb20d0c25e97208a44badd0e00a7e87ff6575f5' "$wasi_adapter" | sha256sum --check
        cp "$wasi_adapter" "$runner_temp/wasi-adapter.wasm"
        if [[ -n "${GITHUB_ENV:-}" ]]; then
            echo "DEW_WASI_SOCKETS_ADAPTER=$runner_temp/wasi-adapter.wasm" >> "$GITHUB_ENV"
        fi
    fi

    if [[ "$profile" == release-core ]]; then
        mkdir -p "$runner_temp/tm-deps"
        npm --prefix "$runner_temp/tm-deps" install --no-save --no-audit --no-fund vscode-textmate vscode-oniguruma
        if [[ -n "${GITHUB_ENV:-}" ]]; then
            echo "NODE_PATH=$runner_temp/tm-deps/node_modules" >> "$GITHUB_ENV"
        fi
    fi

    # Restore executable bits and unified fresh timestamps on all downloaded self-host binaries.
    existing_bins=()
    for bin in build/dewdrop-dew build/dewlink build/dew build/dewtest build/dewfmt build/dewbench build/dewdis build/dewpkg build/dewbug build/dewfuzz build/dewtapefuzz; do
        if [[ -f "$bin" ]]; then
            chmod +x "$bin"
            existing_bins+=("$bin")
        fi
    done
    if [[ "${#existing_bins[@]}" -gt 0 ]]; then
        touch "${existing_bins[@]}"
    fi

# CI helper: bootstrap fixed-point self-hosted compiler from latest seed without Zig/Goose.
ci-bootstrap-self-host:
    #!/usr/bin/env bash
    set -euo pipefail
    if command -v zig >/dev/null 2>&1; then echo "zig must not be installed" >&2; exit 1; fi
    if command -v goose >/dev/null 2>&1; then echo "goose must not be installed" >&2; exit 1; fi
    test ! -e build/dewdrop-dew && test ! -e build/cache
    test -z "$(git ls-files '*.zig' ':!benchmarks/zig/**' ':!fixtures/zig/**' ':!fixtures/rust/**')"
    sh scripts/install.sh --dir "$PWD/build/seed" --no-modify-path --no-skills
    exec_log="${RUNNER_TEMP:-$PWD/build}/dew-exec.log"
    strace -f -e trace=execve -o "$exec_log" env DEW_SEED_COMPILER="$PWD/build/seed/dewdrop" {{ quote(just_executable()) }} self-host
    if grep -E 'execve\("[^"]*/zig(\.exe)?"' "$exec_log"; then exit 1; fi
    if git grep -n -E 'zi[g] (build-obj|build-exe|cc|ar)|--zi[g]|zi[g]@' -- scripts runtime justfile .mise.toml .github; then exit 1; fi
    {{ quote(just_executable()) }} dewlink
    {{ quote(just_executable()) }} dew
    {{ quote(just_executable()) }} dewtest
    {{ quote(just_executable()) }} dewfmt

# CI helper: verify stripped release + self-rebuild parity and stage multi-platform artifacts.
# Modes: pr | master | release
ci-stage-artifacts mode="pr":
    #!/usr/bin/env bash
    set -euo pipefail
    mode={{ quote(mode) }}
    {{ quote(just_executable()) }} release-linux
    if [[ "$mode" == pr ]]; then
        build/dewtest self-host-native --prepare-with build/dewdrop-dew --fixtures build/self-rebuild/fixtures
        {{ quote(PYTHON) }} scripts/ci.py prepare-pr-fixtures \
            --compiler build/dewdrop-dew \
            --fixtures build/self-rebuild/fixtures \
            --targets x86_64 aarch64
        mkdir -p artifacts/linux-x86_64
        cp build/dewdrop-dew-stripped artifacts/linux-x86_64/dewdrop-stripped
        cp -R build/self-rebuild/fixtures artifacts/fixtures
        {{ quote(PYTHON) }} scripts/check_driver_failures.py --native build/dewdrop-dew
        build/dew stage-artifacts \
            --compiler build/dewdrop-dew \
            --fixtures artifacts/fixtures \
            --artifacts artifacts \
            --platform linux-x86_64 \
            --platform macos-aarch64 \
            --platform windows-x86_64
        cp LICENSE artifacts/LICENSE
    elif [[ "$mode" == master ]]; then
        {{ quote(just_executable()) }} check-self-host-rebuild
        {{ quote(just_executable()) }} _link-self-host-rebuild
        {{ quote(just_executable()) }} _check-self-host-fp
        mkdir -p artifacts/linux-x86_64 artifacts/wasi
        cp build/dewdrop-dew-stripped artifacts/linux-x86_64/dewdrop-stripped
        cp -R build/self-rebuild/fixtures artifacts/fixtures
        cp build/self-rebuild/dewdrop.wasi.wasm artifacts/wasi/dewdrop.wasi.wasm
        {{ quote(PYTHON) }} scripts/check_driver_failures.py --native build/dewdrop-dew --wasi artifacts/wasi/dewdrop.wasi.wasm
        build/dew stage-artifacts \
            --compiler build/dewdrop-dew \
            --fixtures artifacts/fixtures \
            --artifacts artifacts \
            --platform linux-x86_64 \
            --platform linux-aarch64 \
            --platform macos-aarch64 \
            --platform macos-x86_64 \
            --platform windows-x86_64
        cp LICENSE artifacts/LICENSE
    elif [[ "$mode" == release ]]; then
        {{ quote(just_executable()) }} check-self-host-native-rebuild
        mkdir -p artifacts/linux-x86_64 artifacts/wasi artifacts/formatter
        cp build/dewdrop-dew-stripped artifacts/linux-x86_64/dewdrop-stripped
        cp -R build/self-rebuild/fixtures artifacts/fixtures
        cp build/self-rebuild/dewdrop.wasi.wasm artifacts/wasi/dewdrop.wasi.wasm
        {{ quote(PYTHON) }} scripts/check_driver_failures.py --native build/dewdrop-dew --wasi artifacts/wasi/dewdrop.wasi.wasm
        build/dew run @scripts/dew/std_deps.rsp scripts/dew/build_language_service.dew -- -o artifacts/formatter/dew-language.mjs
        build/dew stage-artifacts \
            --compiler build/dewdrop-dew \
            --fixtures artifacts/fixtures \
            --artifacts artifacts
        build/dew run @scripts/dew/std_deps.rsp scripts/dew/build_dewbug.dew -- --platform macos-aarch64 --emit-macos-objects --compiler build/dewdrop-dew --output artifacts/macos-aarch64/dewbug.objects
        build/dew run @scripts/dew/std_deps.rsp scripts/dew/build_dewbug.dew -- --platform macos-x86_64 --emit-macos-objects --compiler build/dewdrop-dew --output artifacts/macos-x86_64/dewbug.objects
        build/dew run @scripts/dew/std_deps.rsp scripts/dew/build_dewbug.dew -- --platform windows-x86_64 --compiler build/dewdrop-dew --output artifacts/windows-x86_64/dewbug.exe
    else
        echo "ci-stage-artifacts: unknown mode '$mode'" >&2
        exit 2
    fi

# CI Tier 1: Core compiler, CLI, and test checks (paired with ci-tier0 in PR CI).
ci-core include_packaging="false":
    #!/usr/bin/env bash
    set -euo pipefail
    {{ quote(just_executable()) }} check --require-tools
    {{ quote(just_executable()) }} check-cli
    tmp_logs=$(mktemp -d build/.ci-core.XXXXXX)
    trap 'rm -rf -- "$tmp_logs"' EXIT
    ( {{ quote(PYTHON) }} scripts/check_dew_tests.py ) >"$tmp_logs/dew-tests.log" 2>&1 &
    pid_dt=$!
    ( {{ quote(just_executable()) }} check-lean ) >"$tmp_logs/lean.log" 2>&1 &
    pid_lean=$!
    ( {{ quote(just_executable()) }} check-rust ) >"$tmp_logs/rust.log" 2>&1 &
    pid_rust=$!
    failed=0
    for pair in "dew-tests:$pid_dt" "lean:$pid_lean" "rust:$pid_rust"; do
        name="${pair%%:*}"
        pid="${pair##*:}"
        rc=0
        wait "$pid" || rc=$?
        cat "$tmp_logs/$name.log"
        if [[ "$rc" -ne 0 ]]; then
            echo "ci-core FAILED in $name (rc=$rc)" >&2
            failed=1
        fi
    done
    if [[ "$failed" -ne 0 ]]; then exit 1; fi
    {{ quote(just_executable()) }} check-c
    if [[ {{ quote(include_packaging) }} == true ]]; then
        {{ quote(just_executable()) }} check-npm-cli
        {{ quote(just_executable()) }} check-vsix
    fi

# CI Release Gate 1: Core, CLI, language service, npm CLI, and VSIX checks.
ci-release-core:
    {{ quote(just_executable()) }} check --require-tools
    {{ quote(just_executable()) }} check-cli
    {{ quote(PYTHON) }} scripts/check_dew_tests.py
    {{ quote(just_executable()) }} check-c
    {{ quote(just_executable()) }} check-lean
    {{ quote(just_executable()) }} check-rust
    {{ quote(just_executable()) }} check-language-service
    {{ quote(just_executable()) }} check-npm-cli
    {{ quote(just_executable()) }} check-vsix

# CI Tier 1: Stdlib, runtime, tasks, and I/O checks.
ci-stdlib-runtime:
    #!/usr/bin/env bash
    set -euo pipefail
    tmp_logs=$(mktemp -d build/.ci-stdlib.XXXXXX)
    trap 'rm -rf -- "$tmp_logs"' EXIT
    (
        {{ quote(just_executable()) }} check-stdlib-modules
    ) >"$tmp_logs/stdlib.log" 2>&1 &
    pid_std=$!
    (
        set -euo pipefail
        {{ quote(PYTHON) }} scripts/check_wave4_libc.py --require-all
        {{ quote(just_executable()) }} check-scoped-tasks
        {{ quote(just_executable()) }} check-checked-runtime --require-emulators
        {{ quote(just_executable()) }} check-runtime-hot-paths
        {{ quote(PYTHON) }} scripts/check_wasi_socket_abi.py --dew {{ quote(SELF_HOST_EXE) }}
        {{ quote(just_executable()) }} check-io-net-tls-wasi2
    ) >"$tmp_logs/runtime.log" 2>&1 &
    pid_rt=$!
    rc_std=0; wait "$pid_std" || rc_std=$?
    cat "$tmp_logs/stdlib.log"
    rc_rt=0; wait "$pid_rt" || rc_rt=$?
    cat "$tmp_logs/runtime.log"
    if [[ "$rc_std" -ne 0 || "$rc_rt" -ne 0 ]]; then
        echo "ci-stdlib-runtime FAILED (stdlib=$rc_std, runtime=$rc_rt)" >&2
        exit 1
    fi

# CI Release Gate 1: Stdlib, checked runtime, foundation, tasks, and I/O checks.
ci-release-stdlib-runtime:
    {{ quote(just_executable()) }} check-stdlib-modules --check-wasi-compiler
    {{ quote(PYTHON) }} scripts/check_wave4_libc.py --require-all
    {{ quote(just_executable()) }} check-scoped-tasks
    {{ quote(just_executable()) }} check-checked-runtime --require-emulators
    {{ quote(just_executable()) }} check-runtime-hot-paths
    {{ quote(PYTHON) }} scripts/check_foundation.py --dew-compiler {{ quote(SELF_HOST_EXE) }} --require-emulators \
        --output build/foundation-ci --wasmtime "${WASMTIME:-$(command -v wasmtime || mise which wasmtime)}" \
        --wasm-tools "${WASM_TOOLS:-$(command -v wasm-tools || mise which wasm-tools)}" \
        --wasi-adapter "${DEW_WASI_SOCKETS_ADAPTER:-${RUNNER_TEMP:-build}/wasi-adapter.wasm}" \
        --wasm-merge "$(command -v wasm-merge)"
    {{ quote(PYTHON) }} scripts/check_wasi_socket_abi.py --dew {{ quote(SELF_HOST_EXE) }}
    {{ quote(just_executable()) }} check-io-net-tls-wasi2

# CI Tier 1 / Release Gate 1: Encoders, cross-target, Wasm, desktop, FFI, and dewbug checks.
ci-targets-tooling mode="pr":
    #!/usr/bin/env bash
    set -euo pipefail
    tmp_logs=$(mktemp -d build/.ci-targets.XXXXXX)
    trap 'rm -rf -- "$tmp_logs"' EXIT
    {{ quote(just_executable()) }} dewbug
    wasmtime_bin="${WASMTIME:-$(command -v wasmtime || mise which wasmtime 2>/dev/null || echo wasmtime)}"
    (
        {{ quote(PYTHON) }} scripts/check_dewbug.py --compiler {{ quote(SELF_HOST_EXE) }} --wasmtime "$wasmtime_bin"
    ) >"$tmp_logs/dewbug.log" 2>&1 &
    pid_dbg=$!
    (
        set -euo pipefail
        {{ quote(just_executable()) }} check-encoders
        {{ quote(just_executable()) }} check-cross
        {{ quote(just_executable()) }} check-wasm-runtime
        if [[ {{ quote(mode) }} == release ]]; then
            {{ quote(just_executable()) }} check-wasm-js
        fi
        {{ quote(just_executable()) }} check-desktop
        {{ quote(just_executable()) }} check-foreign-imports
        {{ quote(just_executable()) }} check-native-ffi
    ) >"$tmp_logs/targets.log" 2>&1 &
    pid_tgt=$!
    rc_tgt=0; wait "$pid_tgt" || rc_tgt=$?
    cat "$tmp_logs/targets.log"
    rc_dbg=0; wait "$pid_dbg" || rc_dbg=$?
    cat "$tmp_logs/dewbug.log"
    if [[ "$rc_tgt" -ne 0 || "$rc_dbg" -ne 0 ]]; then
        echo "ci-targets-tooling FAILED (targets=$rc_tgt, dewbug=$rc_dbg)" >&2
        exit 1
    fi

# CI Nightly / Release: Full 4-ISA QEMU/Wasmtime verification matrix.
ci-nightly-matrix:
    {{ quote(just_executable()) }} check-tier0 --require-emulators full
    {{ quote(just_executable()) }} check-self-host-rebuild
    {{ quote(just_executable()) }} check-encoders
    {{ quote(just_executable()) }} check-cross
    {{ quote(just_executable()) }} check-vec-loop-plan
    {{ quote(just_executable()) }} check-scalar-bitmanip-wide-ops
    {{ quote(just_executable()) }} check-recursive-opts
    {{ quote(just_executable()) }} check-spills
    {{ quote(just_executable()) }} check-native-memory
    {{ quote(just_executable()) }} check-wasm-runtime
    {{ quote(just_executable()) }} check-wasm-js
    {{ quote(just_executable()) }} check-bench
    {{ quote(just_executable()) }} check-wide-params
    {{ quote(just_executable()) }} check-const-exprs
    {{ quote(just_executable()) }} check-arm-saved-frame
    {{ quote(just_executable()) }} check-name-resolution
    {{ quote(just_executable()) }} check-pass-tv
    {{ quote(PYTHON) }} scripts/check_wave4_libc.py --require-all
    {{ quote(just_executable()) }} check-prove-fuzz --seeds 12 --false-seeds 6

# CI Nightly / Release: Extended 4-target differential fuzz smoke (dewfuzz + dewtapefuzz).
ci-nightly-fuzz minutes="10": dewfuzz dewtapefuzz
    #!/usr/bin/env bash
    set -euo pipefail
    total={{ quote(minutes) }}
    if [[ ! "$total" =~ ^[0-9]+$ || "$total" -lt 1 ]]; then
        echo "ci-nightly-fuzz: minutes must be a positive integer, got '$total'" >&2
        exit 2
    fi
    half=$(( (total + 1) / 2 ))
    {{ quote(just_executable()) }} check-fuzz --minutes "$half" --jobs 4 --require-all-targets
    {{ quote(just_executable()) }} check-tape-fuzz --minutes "$half" --jobs 4 --require-all-targets
    {{ quote(just_executable()) }} check-prove-fuzz --seeds 60 --false-seeds 24 --jobs 4

# Run the 10-language algorithmic benchmark suite (including Kujo when installed).
bench-algo *args: self-host dewlink dew
    {{ quote(PYTHON) }} benchmarks/run_benchmarks.py {{ args }}

# Run the native CLI tools benchmark suite (dw*, b*, ultra*, kujo-* vs system rivals).
bench-cli *args: dew dewlink
    {{ quote(PYTHON) }} benchmarks/cli/run_cli_benchmarks.py --build-external {{ args }}

# Run the ELF64 static linker benchmark suite (dewlink vs mold vs ld.lld vs ld.bfd).
bench-linker *args: self-host dewlink
    {{ quote(PYTHON) }} benchmarks/linker/run_linker_benchmarks.py {{ args }}

# Run Kujo's own 8-workload benchmark suite (Dewdrop vs Kujo v1.12-pre vs Kujo v1.11.0 vs Clang C).
bench-kujo-workloads *args: self-host dewlink dew
    {{ quote(PYTHON) }} benchmarks/kujo_workloads/run_kujo_workloads.py {{ args }}

# Run Pace's own 12-program benchmark suite (Dewdrop vs Pace v0.5.0 vs Clang C vs GCC C).
bench-pace-workloads *args: self-host dewlink dew
    {{ quote(PYTHON) }} benchmarks/pace_workloads/run_pace_workloads.py {{ args }}

# Run all local benchmark suites (algorithmic + native CLI + linker) and regenerate reports.
bench-all *args: self-host dewlink dew
    {{ quote(PYTHON) }} benchmarks/collect_all.py --all-suites {{ args }}

# CI Nightly / Release: Full benchmark suite + compile-time & peak RSS regression tracking.
ci-nightly-benchmarks: self-host dewlink dew dewtest
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p build
    {{ quote(just_executable()) }} check-compile-budget --samples 5 | tee build/nightly-compile-budget.txt
    {{ quote(just_executable()) }} check-self-host-native
    {{ quote(PYTHON) }} benchmarks/run_benchmarks.py --lang dew --lang c --target x86_64
    {{ quote(PYTHON) }} benchmarks/cli/run_cli_benchmarks.py --verify-only
    {{ quote(PYTHON) }} benchmarks/linker/run_linker_benchmarks.py --runs 5 --warmup 1 --no-report

# Run the CI-critical local pre-PR verification gates in one command.
# Note: invoke variadic `*args` recipes (check, check-foundation, check-checked-runtime,
# check-stdlib-modules, check-native-ffi, check-ir-dump) in separate `just` calls.
pre-pr: self-host check-stdlib-manifest check-layers check-backend-isolation check-ir-schema
    {{ quote(just_executable()) }} check-compile-budget
    {{ quote(just_executable()) }} check
    {{ quote(just_executable()) }} check-diagnostics
    {{ quote(just_executable()) }} check-verify-ir
    {{ quote(just_executable()) }} check-vec-loop-plan
    {{ quote(just_executable()) }} check-foundation
    {{ quote(just_executable()) }} check-checked-runtime --require-emulators
    {{ quote(just_executable()) }} check-self-host-native-rebuild
    {{ quote(just_executable()) }} check-clobber
    {{ quote(just_executable()) }} check-nested-loop-spills
    {{ quote(just_executable()) }} check-x86-backward-coverage
    {{ quote(just_executable()) }} check-dewbug
    {{ quote(just_executable()) }} check-language-service
    {{ quote(just_executable()) }} check-cross
    {{ quote(just_executable()) }} check-rust
    {{ quote(just_executable()) }} check-cli

# Build and install the self-hosted compiler and standalone CLI tools into ~/.dewdrop and ~/.local/bin.
install: self-host tools
    #!/usr/bin/env bash
    set -euo pipefail
    install_dir="${DEW_INSTALL_DIR:-$HOME/.dewdrop}"
    bin_dir="${DEW_BIN_DIR:-$HOME/.local/bin}"
    mkdir -p "$install_dir" "$bin_dir"
    rm -rf "$install_dir/build" "$install_dir/scripts"
    tmp_dewdrop="$install_dir/.dewdrop.tmp.$$"
    cp -f {{ quote(SELF_HOST_EXE) }} "$tmp_dewdrop"
    chmod +x "$tmp_dewdrop"
    mv -f "$tmp_dewdrop" "$install_dir/dewdrop"
    for tool in dew dewlink dewfmt dewbug dewtest dewbench dewdis dewpkg; do
        tmp_tool="$install_dir/.${tool}.tmp.$$"
        cp -f "build/$tool" "$tmp_tool"
        chmod +x "$tmp_tool"
        mv -f "$tmp_tool" "$install_dir/$tool"
    done
    for dir in runtime stdlib; do
        rm -rf "$install_dir/$dir"
        cp -a "$dir" "$install_dir/$dir"
    done
    while IFS= read -r file; do
        mkdir -p "$install_dir/${file%/*}"
        cp -f "$file" "$install_dir/$file"
    done < skills/manifest.txt
    if [[ -f LICENSE ]]; then cp -f LICENSE "$install_dir/LICENSE"; fi
    git rev-parse HEAD > "$install_dir/REVISION" 2>/dev/null || true
    for bin in dew dewdrop dewlink dewfmt dewbug dewtest dewbench dewdis dewpkg; do
        ln -sfn "$install_dir/$bin" "$bin_dir/$bin"
    done
    printf 'installed dewdrop (%s) into %s and symlinked into %s\n' "$(git rev-parse --short HEAD 2>/dev/null || echo local)" "$install_dir" "$bin_dir"
