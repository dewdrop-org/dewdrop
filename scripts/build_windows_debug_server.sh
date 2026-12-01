#!/usr/bin/env bash
# Build the pinned LLDB server with the Windows process-control fixes.
set -euo pipefail

if [[ $# != 2 || $(uname -sm) != 'Linux x86_64' ]]; then
    echo "Usage on x86-64 Linux: bash $0 {x86_64|aarch64} OUTPUT_DIRECTORY" >&2
    exit 2
fi

case "$1" in
    x86_64) processor=AMD64; llvm_target=X86 ;;
    aarch64) processor=ARM64; llvm_target=AArch64 ;;
    *) echo "Unsupported Windows architecture: $1" >&2; exit 2 ;;
esac

triple="$1-w64-mingw32"
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
mkdir -p "$2"
output=$(cd "$2" && pwd)
work=$(mktemp -d "$output/build.XXXXXXXX")
source="$work/source"
toolchain="$work/mingw"
jobs=${DEW_LLDB_BUILD_JOBS:-$(nproc)}
mkdir "$source" "$toolchain"

download() {
    local url=$1 checksum=$2 archive=$3
    curl --fail --location --retry 3 --output "$archive" "$url"
    printf '%s  %s\n' "$checksum" "$archive" | sha256sum --check
}

llvm_source=llvm-project-23.1.3.src.tar.xz
mingw_source=llvm-mingw-20261117-ucrt-ubuntu-22.04-x86_64.tar.xz
download "https://github.com/llvm/llvm-project/releases/download/llvmorg-23.1.3/$llvm_source" \
    c44186a7762ed28954be72e5ff6df9808e0779d4f1bf014ecc4e7e211d31ee34 "$work/$llvm_source"
download "https://github.com/mstorsjo/llvm-mingw/releases/download/20261117/$mingw_source" \
    e7a15a49a2ea95e9f3d8a9d0cfabe5052a4b10fb4777cc54de5a8c27b64bb701 "$work/$mingw_source"
mingw_w64=https://raw.githubusercontent.com/mingw-w64/mingw-w64/41eb042358a52011b35350392130dcdc94a8ead8
download "$mingw_w64/COPYING.MinGW-w64/COPYING.MinGW-w64.txt" \
    f38e6194bd3bfa1b654f118e5acefe0aead437bbe669eee43957ccc65a7127f1 "$work/MinGW-w64-LICENSE.txt"
download "$mingw_w64/COPYING.MinGW-w64-runtime/COPYING.MinGW-w64-runtime.txt" \
    1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f "$work/MinGW-w64-runtime-LICENSE.txt"
tar -xf "$work/$llvm_source" -C "$source" --strip-components=1
tar -xf "$work/$mingw_source" -C "$toolchain" --strip-components=1
patch -d "$source" -p1 < "$root/debugger/llvm/windows-detach.patch"

common=(
    -DCMAKE_BUILD_TYPE=MinSizeRel '-DLLVM_ENABLE_PROJECTS=clang;lldb'
    -DLLVM_INCLUDE_TESTS=OFF -DCLANG_INCLUDE_TESTS=OFF -DLLDB_INCLUDE_TESTS=OFF
    -DLLVM_ENABLE_LIBXML2=OFF -DLLVM_ENABLE_ZLIB=OFF -DLLVM_ENABLE_ZSTD=OFF
    -DLLVM_PARALLEL_LINK_JOBS=1
    -DLLDB_ENABLE_PYTHON=OFF -DLLDB_ENABLE_LUA=OFF -DLLDB_ENABLE_LIBEDIT=OFF
    -DLLDB_ENABLE_CURSES=OFF -DLLDB_ENABLE_LZMA=OFF -DLLDB_ENABLE_LIBXML2=OFF
)

cmake -S "$source/llvm" -B "$work/native" -G Ninja "${common[@]}" \
    -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ -DLLVM_TARGETS_TO_BUILD=X86
cmake --build "$work/native" --parallel "$jobs" --target llvm-min-tblgen llvm-tblgen clang-tblgen lldb-tblgen

cat > "$work/windows.cmake" <<EOF
set(CMAKE_SYSTEM_NAME Windows)
set(CMAKE_SYSTEM_PROCESSOR $processor)
set(CMAKE_C_COMPILER "$toolchain/bin/$triple-clang")
set(CMAKE_CXX_COMPILER "$toolchain/bin/$triple-clang++")
set(CMAKE_RC_COMPILER "$toolchain/bin/$triple-windres")
set(CMAKE_FIND_ROOT_PATH "$toolchain/$triple")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
set(CMAKE_EXE_LINKER_FLAGS_INIT "-static")
EOF

cmake -S "$source/llvm" -B "$work/windows" -G Ninja "${common[@]}" \
    -DCMAKE_TOOLCHAIN_FILE="$work/windows.cmake" -DLLVM_TARGETS_TO_BUILD="$llvm_target" \
    -DLLVM_NATIVE_TOOL_DIR="$work/native/bin" -DLLVM_ENABLE_DIA_SDK=OFF \
    -DLLDB_VERSION_SUFFIX=-dew-windows-control.3 \
    -DLLVM_FORCE_VC_REVISION=0d261d1ca552c95a8f007e061c787ac7132fbcbc \
    -DLLVM_FORCE_VC_REPOSITORY=https://github.com/llvm/llvm-project
cmake --build "$work/windows" --parallel "$jobs" --target lldb-server

cp "$work/windows/bin/lldb-server.exe" "$output/lldb-server.exe"
cp "$source/llvm/LICENSE.TXT" "$output/LLVM-LICENSE.txt"
cp "$work/MinGW-w64-LICENSE.txt" "$work/MinGW-w64-runtime-LICENSE.txt" "$output"
