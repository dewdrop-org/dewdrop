#!/usr/bin/env bash
# Build the pinned LLVM clients on a matching macOS host.
set -euo pipefail

if [[ $# != 2 || $(uname -s) != Darwin ]]; then
    echo "Usage on macOS: bash $0 {x86_64|aarch64} BUILD_DIRECTORY" >&2
    exit 2
fi

case "$1" in
    x86_64) target=X86 ;;
    aarch64) target=AArch64 ;;
    *) echo "Unsupported macOS architecture: $1" >&2; exit 2 ;;
esac

command -v swig || brew install swig
build=$2
mkdir -p "$(dirname "$build")"
scratch=$(mktemp -d "$(dirname "$build")/dew-llvm.XXXXXXXX")
archive="$scratch/llvm-project-23.1.3.src.tar.xz"
source="$scratch/source"
curl --fail --location --retry 3 --output "$archive" \
    https://github.com/llvm/llvm-project/releases/download/llvmorg-23.1.3/llvm-project-23.1.3.src.tar.xz
printf '%s  %s\n' c44186a7762ed28954be72e5ff6df9808e0779d4f1bf014ecc4e7e211d31ee34 "$archive" | shasum -a 256 -c -
mkdir "$source"
tar -xf "$archive" -C "$source" --strip-components=1
cmake -S "$source/llvm" -B "$build" -G Ninja \
    -DCMAKE_BUILD_TYPE=MinSizeRel -DCMAKE_OSX_SYSROOT="$(xcrun --sdk macosx --show-sdk-path)" \
    -DLLVM_ENABLE_PROJECTS='clang;lldb' -DLLVM_TARGETS_TO_BUILD="$target" \
    -DLLVM_BUILD_LLVM_DYLIB=ON -DLLVM_LINK_LLVM_DYLIB=ON -DLLVM_PARALLEL_LINK_JOBS=1 \
    -DLLVM_INCLUDE_TESTS=OFF -DCLANG_INCLUDE_TESTS=OFF -DLLDB_INCLUDE_TESTS=OFF \
    -DCLANG_ENABLE_STATIC_ANALYZER=OFF -DCLANG_ENABLE_OBJC_REWRITER=OFF \
    -DLLDB_ENABLE_PYTHON=ON -DLLDB_USE_SYSTEM_DEBUGSERVER=ON \
    -DPython3_EXECUTABLE="$(command -v python)"
cmake --build "$build" --parallel "$(sysctl -n hw.ncpu)" --target \
    lldb lldb-dap darwin-debug dsymutil llvm-dwarfdump llvm-nm
