#!/usr/bin/env sh
# Dewdrop cross-platform installer for macOS and Linux.
#
# Usage:
#   curl -fsSL https://dewdrop.sh/install.sh | sh
#
# Options (pass after `sh -s --` or via environment variables):
#   -v, --version TAG       Install a specific release tag (default: latest) [DEW_VERSION]
#   -d, --dir PATH          Install directory (default: ~/.dewdrop)          [DEW_INSTALL_DIR]
#       --archive PATH      Install from a local dewdrop-*.tar.gz or .zip    [DEW_ARCHIVE]
#       --from-source       Clone and build from source with mise + just     [DEW_FROM_SOURCE=1]
#       --no-modify-path    Do not edit shell profile files                  [DEW_NO_MODIFY_PATH=1]
#       --no-skills         Skip personal agent skill registration          [DEW_NO_SKILLS=1]
#       --skip-verify       Skip SHA-256 checksum verification               [DEW_SKIP_VERIFY=1]
#   -h, --help              Show this help text

set -eu

DEW_REPO="${DEW_REPO:-dewdrop-org/dewdrop}"
DEW_VERSION="${DEW_VERSION:-latest}"
DEW_INSTALL_DIR="${DEW_INSTALL_DIR:-$HOME/.dewdrop}"
DEW_ARCHIVE="${DEW_ARCHIVE:-}"
DEW_FROM_SOURCE="${DEW_FROM_SOURCE:-0}"
DEW_NO_MODIFY_PATH="${DEW_NO_MODIFY_PATH:-0}"
DEW_NO_SKILLS="${DEW_NO_SKILLS:-0}"
DEW_SKIP_VERIFY="${DEW_SKIP_VERIFY:-0}"
DEW_MANIFEST_NAME=".dewdrop-manifest"
NL='
'
CR="$(printf '\r')"

# --- Styling (auto-disabled when not a TTY or NO_COLOR is set) ---
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
    C_RESET="$(printf '\033[0m')"
    C_BOLD="$(printf '\033[1m')"
    C_DIM="$(printf '\033[2m')"
    C_CYAN="$(printf '\033[36m')"
    C_BLUE="$(printf '\033[34m')"
    C_GREEN="$(printf '\033[32m')"
    C_YELLOW="$(printf '\033[33m')"
    C_RED="$(printf '\033[31m')"
else
    C_RESET="" C_BOLD="" C_DIM="" C_CYAN="" C_BLUE="" C_GREEN="" C_YELLOW="" C_RED=""
fi

print_banner() {
    printf '\n'
    printf '  %s    /\\     %s%sDewdrop%s %s— Self-Hosted AOT Compiler for Dew%s\n' \
        "$C_CYAN" "$C_RESET" "$C_BOLD" "$C_RESET" "$C_DIM" "$C_RESET"
    printf '  %s   /  \\    %s%sDirect-to-SSA • Zero GC • Native & WebAssembly%s\n' \
        "$C_CYAN" "$C_RESET" "$C_DIM" "$C_RESET"
    printf '  %s  (    )   %s%shttps://github.com/%s%s\n' \
        "$C_BLUE" "$C_RESET" "$C_DIM" "$DEW_REPO" "$C_RESET"
    printf '  %s   `--'\''    %s\n\n' "$C_BLUE" "$C_RESET"
}

step()  { printf '%s==>%s %s%s%s\n' "$C_CYAN" "$C_RESET" "$C_BOLD" "$1" "$C_RESET"; }
info()  { printf '    %s%s%s\n' "$C_DIM" "$1" "$C_RESET"; }
ok()    { printf '  %s[ok]%s %s\n' "$C_GREEN" "$C_RESET" "$1"; }
warn()  { printf '  %s[!]%s %s\n' "$C_YELLOW" "$C_RESET" "$1" >&2; }
fail()  { printf '  %s[error]%s %s\n' "$C_RED" "$C_RESET" "$1" >&2; exit 1; }

usage() {
    cat <<'EOF'
Dewdrop installer for macOS and Linux

Usage:
  curl -fsSL https://dewdrop.sh/install.sh | sh
  curl -fsSL https://dewdrop.sh/install.sh | sh -s -- [OPTIONS]

Options:
  -v, --version TAG       Install a specific release tag (default: latest)
  -d, --dir PATH          Install directory (default: ~/.dewdrop)
      --archive PATH      Install from a local dewdrop-*.tar.gz or .zip archive
      --from-source       Clone and build Dewdrop from source (requires git, just, python3, clang/lld)
      --no-modify-path    Skip updating shell profile PATH configuration
      --no-skills         Skip installing the skill for Codex, Antigravity and Claude Code
      --skip-verify       Skip SHA-256 checksum verification of downloaded archives
  -h, --help              Show this help message

Environment variables:
  DEW_INSTALL_DIR         Override default install directory (~/.dewdrop)
  DEW_VERSION             Override release tag (default: latest)
  DEW_ARCHIVE             Path to a local release archive (.tar.gz or .zip)
  DEW_FROM_SOURCE=1       Build from source instead of downloading a release archive
  DEW_NO_MODIFY_PATH=1    Skip shell PATH modification
  DEW_NO_SKILLS=1         Skip personal agent skill registration
  DEW_SKIP_VERIFY=1       Skip SHA-256 checksum verification of downloaded archives
  DEW_REPO                Override GitHub repository (default: dewdrop-org/dewdrop)
  NO_COLOR=1              Disable ANSI color output
EOF
}

parse_args() {
    while [ "$#" -gt 0 ]; do
        case "$1" in
            -v|--version)
                [ "$#" -ge 2 ] || fail "Missing value for $1"
                DEW_VERSION="$2"
                shift 2
                ;;
            -d|--dir)
                [ "$#" -ge 2 ] || fail "Missing value for $1"
                DEW_INSTALL_DIR="$2"
                shift 2
                ;;
            --archive)
                [ "$#" -ge 2 ] || fail "Missing value for $1"
                DEW_ARCHIVE="$2"
                shift 2
                ;;
            --from-source)
                DEW_FROM_SOURCE=1
                shift
                ;;
            --no-modify-path)
                DEW_NO_MODIFY_PATH=1
                shift
                ;;
            --no-skills)
                DEW_NO_SKILLS=1
                shift
                ;;
            --skip-verify)
                DEW_SKIP_VERIFY=1
                shift
                ;;
            -h|--help)
                usage
                exit 0
                ;;
            *)
                fail "Unknown option: $1 (pass --help for usage)"
                ;;
        esac
    done
}

detect_platform() {
    os_raw="$(uname -s 2>/dev/null || printf 'unknown')"
    arch_raw="$(uname -m 2>/dev/null || printf 'unknown')"

    case "$os_raw" in
        Linux*)  PLATFORM_OS="linux" ;;
        Darwin*) PLATFORM_OS="macos" ;;
        MINGW*|MSYS*|CYGWIN*)
            fail "Detected Windows shell ($os_raw). Use PowerShell instead:
    irm https://dewdrop.sh/install.ps1 | iex"
            ;;
        *) fail "Unsupported operating system: $os_raw" ;;
    esac

    # Prefer native arm64 on Apple Silicon even when invoked under Rosetta 2.
    if [ "$PLATFORM_OS" = "macos" ] && [ "$arch_raw" = "x86_64" ]; then
        if [ "$(sysctl -n sysctl.proc_translated 2>/dev/null || printf '0')" = "1" ]; then
            arch_raw="arm64"
        fi
    fi

    case "$arch_raw" in
        x86_64|amd64)   PLATFORM_ARCH="x86_64" ;;
        aarch64|arm64)  PLATFORM_ARCH="aarch64" ;;
        riscv64)        PLATFORM_ARCH="riscv64" ;;
        *) fail "Unsupported CPU architecture: $arch_raw" ;;
    esac

    PLATFORM="${PLATFORM_OS}-${PLATFORM_ARCH}"
}

download_file() {
    url="$1"
    dest="$2"
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL --retry 3 --connect-timeout 15 -o "$dest" "$url"
    elif command -v wget >/dev/null 2>&1; then
        wget -q -O "$dest" "$url"
    else
        fail "Neither curl nor wget is installed. Please install curl and retry."
    fi
}

fetch_text() {
    url="$1"
    token="${GITHUB_TOKEN:-${GH_TOKEN:-}}"
    if command -v curl >/dev/null 2>&1; then
        case "$url" in
            https://api.github.com/*)
                if [ -n "$token" ]; then
                    curl -fsSL --retry 3 --connect-timeout 15 \
                        -H "Accept: application/vnd.github+json" \
                        -H "Authorization: Bearer ${token}" "$url"
                    return
                fi
                ;;
        esac
        curl -fsSL --retry 3 --connect-timeout 15 -H "Accept: application/vnd.github+json" "$url"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO- "$url"
    else
        fail "Neither curl nor wget is installed. Please install curl and retry."
    fi
}

extract_archive() {
    archive_path="$1"
    dest_dir="$2"
    mkdir -p "$dest_dir"
    case "$archive_path" in
        *.tar.gz|*.tgz)
            if command -v tar >/dev/null 2>&1; then
                tar -xzf "$archive_path" -C "$dest_dir"
            elif command -v python3 >/dev/null 2>&1; then
                python3 - "$archive_path" "$dest_dir" <<'PY'
import os
import pathlib
import sys
import tarfile

archive_path, dest_dir = sys.argv[1], sys.argv[2]
dest_real = os.path.realpath(dest_dir)
with tarfile.open(archive_path, "r:gz") as tf:
    if hasattr(tarfile, "data_filter"):
        tf.extractall(dest_dir, filter="data")
    else:
        members = tf.getmembers()
        for m in members:
            name = m.name
            if not name or os.path.isabs(name) or name.startswith("\\"):
                raise SystemExit(f"Unsafe tar member path: {name!r}")
            parts = pathlib.PurePosixPath(name.replace("\\", "/")).parts
            if ".." in parts:
                raise SystemExit(f"Unsafe tar member traversal: {name!r}")
            if not (m.isfile() or m.isdir()):
                raise SystemExit(f"Unsafe non-file tar member: {name!r}")
            target = os.path.realpath(os.path.join(dest_real, name))
            if os.path.commonpath([dest_real, target]) != dest_real:
                raise SystemExit(f"Tar member escapes destination: {name!r}")
        tf.extractall(dest_dir, members=members)
PY
            else
                fail "Could not extract .tar.gz archive: install tar or python3 and retry."
            fi
            ;;
        *)
            if command -v python3 >/dev/null 2>&1; then
                python3 - "$archive_path" "$dest_dir" <<'PY'
import os
import pathlib
import sys
import zipfile

archive_path, dest_dir = sys.argv[1], sys.argv[2]
dest_real = os.path.realpath(dest_dir)
with zipfile.ZipFile(archive_path) as zf:
    members = zf.infolist()
    for info in members:
        name = info.filename
        if not name or os.path.isabs(name) or name.startswith(("/", "\\")) or (len(name) >= 2 and name[1] == ":"):
            raise SystemExit(f"Unsafe zip member path: {name!r}")
        norm_name = name.replace("\\", "/")
        parts = pathlib.PurePosixPath(norm_name).parts
        if ".." in parts:
            raise SystemExit(f"Unsafe zip member traversal: {name!r}")
        if ((info.external_attr >> 16) & 0o170000) == 0o120000:
            raise SystemExit(f"Unsafe symlink zip member: {name!r}")
        target = os.path.realpath(os.path.join(dest_real, norm_name))
        if os.path.commonpath([dest_real, target]) != dest_real:
            raise SystemExit(f"Zip member escapes destination: {name!r}")
    zf.extractall(dest_dir, members=members)
PY
            elif command -v unzip >/dev/null 2>&1; then
                if ! unzip -Z1 "$archive_path" >/dev/null 2>&1; then
                    fail "unzip does not support zipinfo (-Z1) required to validate .zip archive members; install python3, Info-ZIP unzip, or bsdtar and retry."
                fi
                unzip -Z -l "$archive_path" | awk 'NR>2 && NF>=9 && $1 ~ /^l/ { exit 1 }' \
                    || fail "Unsafe symlink member in .zip archive."
                unzip -Z1 "$archive_path" | while IFS= read -r member; do
                    case "$member" in
                        ""|/*|\\*|?:*|..|../*|*/..|*/../*|*\\..|*..\\*)
                            fail "Unsafe member path in .zip archive: $member"
                            ;;
                    esac
                done
                unzip -q -o "$archive_path" -d "$dest_dir"
            elif command -v bsdtar >/dev/null 2>&1; then
                bsdtar -tvf "$archive_path" | awk '$1 ~ /^l/ { exit 1 }' \
                    || fail "Unsafe symlink member in .zip archive."
                bsdtar -tf "$archive_path" | while IFS= read -r member; do
                    case "$member" in
                        ""|/*|\\*|?:*|..|../*|*/..|*/../*|*\\..|*..\\*)
                            fail "Unsafe member path in .zip archive: $member"
                            ;;
                    esac
                done
                bsdtar -xf "$archive_path" -C "$dest_dir"
            else
                fail "Could not extract .zip archive: install python3 or unzip and retry."
            fi
            ;;
    esac
}

verify_sha256() {
    file_path="$1"
    expected="$2"
    expected_norm="$(printf '%s' "$expected" | tr '[:upper:]' '[:lower:]')"
    if ! printf '%s\n' "$expected_norm" | grep -qE '^[0-9a-f]{64}$'; then
        fail "Invalid SHA-256 checksum for $(basename "$file_path"): $expected"
    fi
    if command -v sha256sum >/dev/null 2>&1; then
        actual="$(sha256sum "$file_path" | awk '{print $1}')"
    elif command -v shasum >/dev/null 2>&1; then
        actual="$(shasum -a 256 "$file_path" | awk '{print $1}')"
    elif command -v openssl >/dev/null 2>&1; then
        actual="$(openssl dgst -sha256 "$file_path" | awk '{print $NF}')"
    else
        fail "Cannot verify SHA-256 checksum: neither sha256sum, shasum, nor openssl was found (pass --skip-verify or set DEW_SKIP_VERIFY=1 to override)."
    fi
    actual_norm="$(printf '%s' "$actual" | tr '[:upper:]' '[:lower:]')"
    if [ "$actual_norm" != "$expected_norm" ]; then
        fail "Checksum mismatch for $(basename "$file_path"): expected $expected_norm, got $actual_norm"
    fi
    ok "SHA-256 checksum verified"
}

resolve_release_asset() {
    if [ "$DEW_VERSION" = "latest" ]; then
        api_url="https://api.github.com/repos/${DEW_REPO}/releases/latest"
    else
        api_url="https://api.github.com/repos/${DEW_REPO}/releases/tags/${DEW_VERSION}"
    fi

    release_json="$(fetch_text "$api_url" 2>/dev/null || true)"
    if [ -z "$release_json" ]; then
        return 1
    fi

    # Extract matching browser_download_url without requiring jq (prefer .tar.gz on Unix).
    ASSET_URL=""
    ASSET_NAME=""
    for candidate in "dewdrop-${PLATFORM}.tar.gz" "dewdrop-${PLATFORM}.zip"; do
        cand_re="$(printf '%s' "$candidate" | sed 's/\./\\./g')"
        found="$(printf '%s\n' "$release_json" \
            | grep -oE "https://github\\.com/[^/]+/[^/]+/releases/download/[^\"]+/${cand_re}\"" \
            | head -n 1 || true)"
        found="${found%\"}"
        if [ -n "$found" ]; then
            ASSET_URL="$found"
            ASSET_NAME="$candidate"
            break
        fi
    done

    if [ -z "$ASSET_URL" ] && [ "$PLATFORM" = "linux-x86_64" ]; then
        found="$(printf '%s\n' "$release_json" \
            | grep -oE "https://github\\.com/[^/]+/[^/]+/releases/download/[^\"]+/dewdrop-linux-x86_64-stripped\\.zip\"" \
            | head -n 1 || true)"
        ASSET_URL="${found%\"}"
        [ -n "$ASSET_URL" ] && ASSET_NAME="dewdrop-linux-x86_64-stripped.zip"
    fi

    [ -n "$ASSET_URL" ] || return 1
    CHECKSUM_URL="$(printf '%s\n' "$release_json" \
        | grep -oF "${ASSET_URL}.sha256\"" \
        | head -n 1 || true)"
    CHECKSUM_URL="${CHECKSUM_URL%\"}"
    SHA256SUMS_URL="$(printf '%s\n' "$release_json" \
        | grep -oE "https://github\\.com/[^/]+/[^/]+/releases/download/[^\"]+/SHA256SUMS\\.txt\"" \
        | head -n 1 || true)"
    SHA256SUMS_URL="${SHA256SUMS_URL%\"}"
    return 0
}

install_from_source() {
    command -v git >/dev/null 2>&1 || fail "git is required for --from-source."
    command -v just >/dev/null 2>&1 || fail "just is required for --from-source (https://github.com/casey/just)."
    command -v python3 >/dev/null 2>&1 || fail "python3 is required for --from-source."

    repo_dir="$TMP_DIR/repo"
    step "Cloning ${DEW_REPO} from GitHub"
    git clone --depth 1 "https://github.com/${DEW_REPO}.git" "$repo_dir"

    if command -v mise >/dev/null 2>&1; then
        step "Installing pinned toolchain via mise"
        (cd "$repo_dir" && mise trust && mise install)
    fi

    step "Building self-hosted Dewdrop compiler (${PLATFORM})"
    (cd "$repo_dir" && SELF_HOST_PLATFORM="$PLATFORM" just self-host)

    step "Packaging clean Dewdrop installation"
    archive_out="$TMP_DIR/dewdrop-${PLATFORM}.tar.gz"
    case "$PLATFORM" in
        linux-riscv64)
            (cd "$repo_dir" && SELF_HOST_PLATFORM="$PLATFORM" just dew dewlink dewfmt dewtest dewbench dewdis dewpkg)
            (cd "$repo_dir" && python3 scripts/package_release.py build/dewdrop-dew "$archive_out" --native-cli build/dew --root-dir "dewdrop-${PLATFORM}")
            ;;
        linux-*)
            (cd "$repo_dir" && SELF_HOST_PLATFORM="$PLATFORM" just tools)
            (cd "$repo_dir" && python3 scripts/package_release.py build/dewdrop-dew "$archive_out" --native-cli build/dew --root-dir "dewdrop-${PLATFORM}")
            ;;
        *)
            (cd "$repo_dir" && SELF_HOST_PLATFORM="$PLATFORM" just dewlink dew dewtest dewbench dewdis)
            (cd "$repo_dir" && build/dew build --no-auto-stdlib --target="${PLATFORM_ARCH}" --os="${PLATFORM_OS}" -o build/dewfmt @tooling/fmt/sources_portable.txt)
            (cd "$repo_dir" && python3 scripts/package_release.py build/dewdrop-dew "$archive_out" --native-cli build/dew --allow-missing-dewpkg --root-dir "dewdrop-${PLATFORM}")
            ;;
    esac
    DEW_ARCHIVE="$archive_out"
}

dir_is_empty() {
    die_dir="$1"
    for die_entry in "$die_dir"/* "$die_dir"/.[!.]* "$die_dir"/..?*; do
        if [ -e "$die_entry" ] || [ -L "$die_entry" ]; then
            return 1
        fi
    done
    return 0
}

normalize_install_dir() {
    [ -n "$DEW_INSTALL_DIR" ] || fail "Install directory must not be empty."
    case "$DEW_INSTALL_DIR" in
        /*) ;;
        *)
            nid_cwd="$(pwd)"
            if [ "$nid_cwd" = "/" ]; then
                DEW_INSTALL_DIR="/$DEW_INSTALL_DIR"
            else
                DEW_INSTALL_DIR="${nid_cwd}/${DEW_INSTALL_DIR}"
            fi
            ;;
    esac
    while :; do
        case "$DEW_INSTALL_DIR" in
            *//*)
                DEW_INSTALL_DIR="${DEW_INSTALL_DIR%%//*}/${DEW_INSTALL_DIR#*//}"
                continue
                ;;
            */./*)
                DEW_INSTALL_DIR="${DEW_INSTALL_DIR%%/./*}/${DEW_INSTALL_DIR#*/./}"
                continue
                ;;
        esac
        while [ "$DEW_INSTALL_DIR" != "/" ] && [ "${DEW_INSTALL_DIR%/}" != "$DEW_INSTALL_DIR" ]; do
            DEW_INSTALL_DIR="${DEW_INSTALL_DIR%/}"
        done
        case "$DEW_INSTALL_DIR" in
            */.)
                DEW_INSTALL_DIR="${DEW_INSTALL_DIR%/.}"
                [ -n "$DEW_INSTALL_DIR" ] || DEW_INSTALL_DIR="/"
                ;;
            */..)
                if [ -d "$DEW_INSTALL_DIR" ]; then
                    DEW_INSTALL_DIR="$(cd -- "$DEW_INSTALL_DIR" && pwd)"
                else
                    fail "Install directory path must not end with '..': ${DEW_INSTALL_DIR}"
                fi
                ;;
            *)
                break
                ;;
        esac
    done
    [ "$DEW_INSTALL_DIR" != "/" ] || fail "Refusing to install directly into '/'."
    if [ -d "$DEW_INSTALL_DIR" ]; then
        nid_real="$(cd -P -- "$DEW_INSTALL_DIR" 2>/dev/null && pwd -P || true)"
        [ "$nid_real" != "/" ] || fail "Refusing to install directly into '/'."
    fi
}

validate_rel_path() {
    vrp_path="$1"
    vrp_src="$2"
    [ -n "$vrp_path" ] || fail "Invalid empty path in ${vrp_src}."
    case "$vrp_path" in
        *"$NL"*|*"$CR"*)
            fail "Unsafe newline or carriage return in ${vrp_src} path."
            ;;
        \#*|/*|*/|*//*|*\\*|.|..|./*|*/.|*/./*|../*|*/..|*/../*)
            fail "Unsafe relative path in ${vrp_src}: ${vrp_path}"
            ;;
        .[Dd][Ee][Ww][Dd][Rr][Oo][Pp]-[Mm][Aa][Nn][Ii][Ff][Ee][Ss][Tt])
            fail "Reserved manifest path in ${vrp_src}: ${vrp_path}"
            ;;
    esac
}

check_manifest_entry_valid() {
    cme_dir="$1"
    cme_path="$cme_dir/$DEW_MANIFEST_NAME"
    if [ -e "$cme_path" ] || [ -L "$cme_path" ]; then
        if [ ! -f "$cme_path" ] || [ -L "$cme_path" ]; then
            fail "Invalid '${DEW_MANIFEST_NAME}' entry in '${cme_dir}' (must be a regular file, not a symlink or directory)."
        fi
    fi
}

check_install_destination() {
    cid_dir="$1"
    if [ -L "$cid_dir" ] && [ ! -d "$cid_dir" ]; then
        fail "Install destination '${cid_dir}' is a symlink that does not point to a directory."
    fi
    if [ -e "$cid_dir" ] && [ ! -d "$cid_dir" ]; then
        fail "Install destination exists and is not a directory: '${cid_dir}'."
    fi
    if [ -d "$cid_dir" ]; then
        cid_real="$(cd -P -- "$cid_dir" 2>/dev/null && pwd -P || true)"
        [ "$cid_real" != "/" ] || fail "Refusing to install directly into '/'."
        if [ ! -r "$cid_dir" ] || [ ! -w "$cid_dir" ] || [ ! -x "$cid_dir" ]; then
            fail "Install destination '${cid_dir}' is not readable and writable."
        fi
        check_manifest_entry_valid "$cid_dir"
        if ! dir_is_empty "$cid_dir"; then
            cid_has_manifest=0
            cid_has_legacy=0
            if [ -f "$cid_dir/$DEW_MANIFEST_NAME" ] && [ ! -L "$cid_dir/$DEW_MANIFEST_NAME" ]; then
                cid_has_manifest=1
            fi
            if [ -f "$cid_dir/dewdrop" ] && [ ! -L "$cid_dir/dewdrop" ] && [ -x "$cid_dir/dewdrop" ]; then
                cid_has_legacy=1
            fi
            if [ "$cid_has_manifest" = 0 ] && [ "$cid_has_legacy" = 0 ]; then
                fail "Refusing to install into non-empty unmanaged directory '${cid_dir}' (no existing Dewdrop installation found). Choose an empty or dedicated directory."
            fi
        fi
    fi
}

is_case_alias_of_obsolete() {
    [ -s "$obsolete_list" ] || return 1
    ica_rel="$1"
    ica_rel_lower="$(printf '%s' "$ica_rel" | LC_ALL=C tr '[:upper:]' '[:lower:]')"
    while IFS= read -r ica_obs; do
        ica_obs_lower="$(printf '%s' "$ica_obs" | LC_ALL=C tr '[:upper:]' '[:lower:]')"
        if [ "$ica_obs_lower" = "$ica_rel_lower" ] \
            && [ -f "$DEW_INSTALL_DIR/$ica_obs" ] && [ ! -L "$DEW_INSTALL_DIR/$ica_obs" ] \
            && [ "$DEW_INSTALL_DIR/$ica_rel" -ef "$DEW_INSTALL_DIR/$ica_obs" ] 2>/dev/null; then
            return 0
        fi
    done < "$obsolete_list"
    return 1
}

check_ancestors_safe() {
    cas_rel="$1"
    cas_allow_obsolete="$2"
    case "$cas_rel" in
        */*) cas_rem="${cas_rel%/*}" ;;
        *) return 0 ;;
    esac
    cas_acc=""
    while [ -n "$cas_rem" ]; do
        case "$cas_rem" in
            */*)
                cas_part="${cas_rem%%/*}"
                cas_rem="${cas_rem#*/}"
                ;;
            *)
                cas_part="$cas_rem"
                cas_rem=""
                ;;
        esac
        if [ -n "$cas_acc" ]; then
            cas_acc="${cas_acc}/${cas_part}"
        else
            cas_acc="$cas_part"
        fi
        if [ -L "$DEW_INSTALL_DIR/$cas_acc" ]; then
            fail "Refusing to traverse symlinked directory '${DEW_INSTALL_DIR}/${cas_acc}'."
        fi
        if [ -e "$DEW_INSTALL_DIR/$cas_acc" ] && [ ! -d "$DEW_INSTALL_DIR/$cas_acc" ]; then
            if [ "$cas_allow_obsolete" = 1 ] && [ -f "$DEW_INSTALL_DIR/$cas_acc" ] && [ -s "$obsolete_list" ] \
                && grep -Fx -- "$cas_acc" "$obsolete_list" >/dev/null 2>&1; then
                break
            fi
            fail "Refusing to overwrite non-directory '${DEW_INSTALL_DIR}/${cas_acc}'."
        fi
    done
}

backup_managed_file() {
    bmf_rel="$1"
    bmf_src="$DEW_INSTALL_DIR/$bmf_rel"
    bmf_dst="$backup_dir/$bmf_rel"
    mkdir -p -- "$(dirname -- "$bmf_dst")"
    printf '%s\n' "$bmf_rel" >> "$backed_up_list"
    mv -- "$bmf_src" "$bmf_dst"
}

ensure_install_parent_dirs() {
    eip_rel="$1"
    case "$eip_rel" in
        */*) eip_rem="${eip_rel%/*}" ;;
        *) return 0 ;;
    esac
    eip_acc=""
    while [ -n "$eip_rem" ]; do
        case "$eip_rem" in
            */*)
                eip_part="${eip_rem%%/*}"
                eip_rem="${eip_rem#*/}"
                ;;
            *)
                eip_part="$eip_rem"
                eip_rem=""
                ;;
        esac
        if [ -n "$eip_acc" ]; then
            eip_acc="${eip_acc}/${eip_part}"
        else
            eip_acc="$eip_part"
        fi
        if [ ! -d "$DEW_INSTALL_DIR/$eip_acc" ]; then
            printf '%s\n' "$eip_acc" >> "$created_dirs_list"
            mkdir -- "$DEW_INSTALL_DIR/$eip_acc"
        fi
    done
}

prune_empty_ancestors() {
    pea_rel="$1"
    while :; do
        case "$pea_rel" in
            */*) pea_rel="${pea_rel%/*}" ;;
            *) break ;;
        esac
        [ -n "$pea_rel" ] || break
        rmdir -- "$DEW_INSTALL_DIR/$pea_rel" 2>/dev/null || break
    done
}

install_archive() {
    archive_path="$1"
    normalize_install_dir
    check_install_destination "$DEW_INSTALL_DIR"

    mkdir -p -- "$(dirname -- "$DEW_INSTALL_DIR")"
    lock_dir="${DEW_INSTALL_DIR}.install-lock"
    mkdir -m 700 -- "$lock_dir" || fail "Cannot start upgrade; check ${lock_dir} for an unfinished installation."
    transaction="$lock_dir"
    check_install_destination "$DEW_INSTALL_DIR"

    raw_stage="$transaction/extract"
    stage_dir="$transaction/stage"
    backup_dir="$transaction/backup"
    new_manifest="$transaction/new-manifest"
    old_manifest="$transaction/old-manifest"
    obsolete_list="$transaction/obsolete-files"
    unmanaged_candidates="$transaction/unmanaged-candidates"
    case_alias_list="$transaction/case-alias-files"
    backed_up_list="$transaction/backed-up-files"
    installed_list="$transaction/installed-files"
    created_dirs_list="$transaction/created-dirs"
    mkdir -m 700 -- "$backup_dir"
    : > "$old_manifest"
    : > "$obsolete_list"
    : > "$unmanaged_candidates"
    : > "$case_alias_list"
    : > "$backed_up_list"
    : > "$installed_list"
    : > "$created_dirs_list"

    step "Extracting Dewdrop into ${DEW_INSTALL_DIR}"
    extract_archive "$archive_path" "$raw_stage"

    if [ -f "$raw_stage/dewdrop" ] && [ ! -L "$raw_stage/dewdrop" ]; then
        mv -- "$raw_stage" "$stage_dir"
    else
        nested=""
        for candidate in "$raw_stage"/*; do
            if [ -d "$candidate" ] && [ ! -L "$candidate" ] && [ -f "$candidate/dewdrop" ] && [ ! -L "$candidate/dewdrop" ]; then
                nested="$candidate"
                break
            fi
        done
        if [ -n "$nested" ]; then
            mv -- "$nested" "$stage_dir"
            rm -rf -- "$raw_stage"
        else
            mv -- "$raw_stage" "$stage_dir"
        fi
    fi

    [ -f "$stage_dir/dewdrop" ] && [ ! -L "$stage_dir/dewdrop" ] \
        || fail "Archive is missing the 'dewdrop' compiler binary."
    chmod 755 "$stage_dir/dewdrop"
    for tool in dew dewlink dewfmt dewbug dewtest dewbench dewdis dewpkg; do
        if [ -f "$stage_dir/$tool" ] && [ ! -L "$stage_dir/$tool" ]; then
            chmod 755 "$stage_dir/$tool"
        fi
    done

    bad_entry="$(cd -- "$stage_dir" && find . ! -type f ! -type d -print | head -n 1)"
    if [ -n "$bad_entry" ]; then
        fail "Archive contains unsupported non-file entry: ${bad_entry#./}"
    fi
    nl_entry="$(cd -- "$stage_dir" && find . -name "*${NL}*" -print | head -n 1)"
    if [ -n "$nl_entry" ]; then
        fail "Archive contains a filename with an embedded newline."
    fi
    cr_entry="$(cd -- "$stage_dir" && find . -name "*${CR}*" -print | head -n 1)"
    if [ -n "$cr_entry" ]; then
        fail "Archive contains a filename with a carriage return."
    fi
    (cd -- "$stage_dir" && find . -type f -print) > "$transaction/stage-find"
    : > "$transaction/new-manifest.unsorted"
    while IFS= read -r raw_path; do
        rel="${raw_path#./}"
        validate_rel_path "$rel" "archive"
        [ -f "$stage_dir/$rel" ] && [ ! -L "$stage_dir/$rel" ] \
            || fail "Archive entry is not a regular file: ${rel}"
        printf '%s\n' "$rel" >> "$transaction/new-manifest.unsorted"
    done < "$transaction/stage-find"
    LC_ALL=C sort -u -- "$transaction/new-manifest.unsorted" > "$new_manifest"
    [ -s "$new_manifest" ] || fail "Archive contains no installable files."

    archive_has_dew=0
    if grep -Fx -- "dew" "$new_manifest" >/dev/null 2>&1; then
        archive_has_dew=1
    fi
    archive_has_skill=0
    if grep -Fx -- "skills/dewdrop-language/SKILL.md" "$new_manifest" >/dev/null 2>&1; then
        archive_has_skill=1
    fi

    verify_installation "$stage_dir" "$archive_has_dew"

    if [ -d "$DEW_INSTALL_DIR" ]; then
        check_manifest_entry_valid "$DEW_INSTALL_DIR"
    fi
    has_old_manifest=0
    if [ -f "$DEW_INSTALL_DIR/$DEW_MANIFEST_NAME" ] && [ ! -L "$DEW_INSTALL_DIR/$DEW_MANIFEST_NAME" ]; then
        has_old_manifest=1
        : > "$transaction/old-manifest.unsorted"
        manifest_line_no=0
        while IFS= read -r raw_line || [ -n "$raw_line" ]; do
            manifest_line_no=$((manifest_line_no + 1))
            raw_line="${raw_line%$CR}"
            if [ "$manifest_line_no" = 1 ]; then
                if [ "$raw_line" != "# dewdrop-install-manifest v1" ]; then
                    fail "Unsupported or corrupt existing manifest header: ${raw_line}"
                fi
                continue
            fi
            case "$raw_line" in
                ""|\#*) continue ;;
            esac
            validate_rel_path "$raw_line" "existing manifest"
            printf '%s\n' "$raw_line" >> "$transaction/old-manifest.unsorted"
        done < "$DEW_INSTALL_DIR/$DEW_MANIFEST_NAME"
        if [ "$manifest_line_no" = 0 ]; then
            fail "Unsupported or corrupt existing manifest header: <empty>"
        fi
        LC_ALL=C sort -u -- "$transaction/old-manifest.unsorted" > "$old_manifest"
    fi

    if [ -s "$old_manifest" ]; then
        awk 'NR == FNR { keep[$0] = 1; next } !($0 in keep)' "$new_manifest" "$old_manifest" > "$obsolete_list"
    fi
    if [ "$has_old_manifest" = 1 ]; then
        if [ -s "$old_manifest" ]; then
            awk 'NR == FNR { managed[$0] = 1; next } !($0 in managed)' "$old_manifest" "$new_manifest" > "$unmanaged_candidates"
        else
            cp -- "$new_manifest" "$unmanaged_candidates"
        fi
    else
        awk '$0 != "dewdrop"' "$new_manifest" > "$unmanaged_candidates"
    fi

    if [ -d "$DEW_INSTALL_DIR" ]; then
        while IFS= read -r rel; do
            check_ancestors_safe "$rel" 1
            if [ -L "$DEW_INSTALL_DIR/$rel" ]; then
                fail "Refusing to overwrite symlink '${DEW_INSTALL_DIR}/${rel}'."
            fi
            if [ -d "$DEW_INSTALL_DIR/$rel" ]; then
                fail "Refusing to overwrite directory '${DEW_INSTALL_DIR}/${rel}' with a file."
            fi
        done < "$new_manifest"
        if [ "$has_old_manifest" = 1 ]; then
            while IFS= read -r rel; do
                if [ -e "$DEW_INSTALL_DIR/$rel" ] || [ -L "$DEW_INSTALL_DIR/$rel" ]; then
                    if is_case_alias_of_obsolete "$rel"; then
                        printf '%s\n' "$rel" >> "$case_alias_list"
                        continue
                    fi
                    fail "Refusing to overwrite unmanaged existing file '${DEW_INSTALL_DIR}/${rel}'."
                fi
            done < "$unmanaged_candidates"
        else
            while IFS= read -r rel; do
                if [ -e "$DEW_INSTALL_DIR/$rel" ] || [ -L "$DEW_INSTALL_DIR/$rel" ]; then
                    fail "Refusing to overwrite unmanaged existing file '${DEW_INSTALL_DIR}/${rel}' during legacy pre-manifest upgrade (no '${DEW_MANIFEST_NAME}' to establish ownership). Move or remove colliding files or install into a fresh directory."
                fi
            done < "$unmanaged_candidates"
        fi
        while IFS= read -r rel; do
            check_ancestors_safe "$rel" 0
        done < "$obsolete_list"
    fi

    if [ ! -d "$DEW_INSTALL_DIR" ]; then
        mkdir -- "$DEW_INSTALL_DIR"
        created_install_dir=1
    fi
    swapping=1

    if [ "$has_old_manifest" = 1 ]; then
        backup_managed_file "$DEW_MANIFEST_NAME"
    fi

    while IFS= read -r rel; do
        if [ -f "$DEW_INSTALL_DIR/$rel" ] && [ ! -L "$DEW_INSTALL_DIR/$rel" ]; then
            backup_managed_file "$rel"
        fi
    done < "$obsolete_list"

    while IFS= read -r rel; do
        if [ -e "$DEW_INSTALL_DIR/$rel" ] || [ -L "$DEW_INSTALL_DIR/$rel" ]; then
            fail "Refusing to overwrite unmanaged hard link '${DEW_INSTALL_DIR}/${rel}'."
        fi
    done < "$case_alias_list"

    while IFS= read -r rel; do
        ensure_install_parent_dirs "$rel"
        if [ -e "$DEW_INSTALL_DIR/$rel" ] || [ -L "$DEW_INSTALL_DIR/$rel" ]; then
            backup_managed_file "$rel"
        fi
        printf '%s\n' "$rel" >> "$installed_list"
        mv -- "$stage_dir/$rel" "$DEW_INSTALL_DIR/$rel"
    done < "$new_manifest"

    if [ -e "$DEW_INSTALL_DIR/$DEW_MANIFEST_NAME" ] || [ -L "$DEW_INSTALL_DIR/$DEW_MANIFEST_NAME" ]; then
        fail "Unexpected existing '${DEW_MANIFEST_NAME}' in '${DEW_INSTALL_DIR}' before manifest commit."
    fi
    manifest_staged="$transaction/manifest-staged"
    {
        printf '# dewdrop-install-manifest v1\n'
        cat -- "$new_manifest"
    } > "$manifest_staged"
    chmod 644 "$manifest_staged"
    printf '%s\n' "$DEW_MANIFEST_NAME" >> "$installed_list"
    mv -- "$manifest_staged" "$DEW_INSTALL_DIR/$DEW_MANIFEST_NAME"

    verify_installation "$DEW_INSTALL_DIR" "$archive_has_dew"
    committed=1

    while IFS= read -r rel; do
        prune_empty_ancestors "$rel"
    done < "$obsolete_list"

    ok "Installed Dewdrop to ${DEW_INSTALL_DIR}"
}

cleanup() {
    set +e
    trap '' INT TERM
    if [ -n "${TMP_DIR:-}" ]; then
        rm -rf -- "$TMP_DIR"
    fi
    [ -n "${transaction:-}" ] || return 0
    rollback_ok=1
    if [ "${committed:-0}" = 0 ] && [ "${swapping:-0}" = 1 ]; then
        if [ -f "${installed_list:-}" ]; then
            if raw_installed="$(cat -- "$installed_list" && printf x)"; then
                raw_installed="${raw_installed%x}"
                while :; do
                    case "$raw_installed" in
                        *"$NL"*)
                            rel="${raw_installed%%"$NL"*}"
                            raw_installed="${raw_installed#*"$NL"}"
                            ;;
                        *)
                            break
                            ;;
                    esac
                    [ -n "$rel" ] || continue
                    if [ -e "$DEW_INSTALL_DIR/$rel" ] || [ -L "$DEW_INSTALL_DIR/$rel" ]; then
                        rm -f -- "$DEW_INSTALL_DIR/$rel" || rollback_ok=0
                    fi
                done
            else
                rollback_ok=0
            fi
        fi
        if [ -f "${created_dirs_list:-}" ] && [ -s "$created_dirs_list" ]; then
            if rev_dirs="$(awk '{ lines[NR] = $0 } END { for (i = NR; i >= 1; i--) print lines[i] }' "$created_dirs_list")"; then
                while [ -n "$rev_dirs" ]; do
                    case "$rev_dirs" in
                        *"$NL"*)
                            rel_dir="${rev_dirs%%"$NL"*}"
                            rev_dirs="${rev_dirs#*"$NL"}"
                            ;;
                        *)
                            rel_dir="$rev_dirs"
                            rev_dirs=""
                            ;;
                    esac
                    [ -n "$rel_dir" ] || continue
                    if [ -d "$DEW_INSTALL_DIR/$rel_dir" ] && [ ! -L "$DEW_INSTALL_DIR/$rel_dir" ]; then
                        rmdir -- "$DEW_INSTALL_DIR/$rel_dir" 2>/dev/null || true
                    fi
                done
            else
                rollback_ok=0
            fi
        fi
        if [ -f "${backed_up_list:-}" ]; then
            if raw_backed="$(cat -- "$backed_up_list" && printf x)"; then
                raw_backed="${raw_backed%x}"
                while :; do
                    case "$raw_backed" in
                        *"$NL"*)
                            rel="${raw_backed%%"$NL"*}"
                            raw_backed="${raw_backed#*"$NL"}"
                            ;;
                        *)
                            break
                            ;;
                    esac
                    [ -n "$rel" ] || continue
                    if [ -e "$backup_dir/$rel" ] || [ -L "$backup_dir/$rel" ]; then
                        if [ -e "$DEW_INSTALL_DIR/$rel" ] || [ -L "$DEW_INSTALL_DIR/$rel" ]; then
                            warn "Rollback cannot restore '${DEW_INSTALL_DIR}/${rel}': destination still exists."
                            rollback_ok=0
                        else
                            mkdir -p -- "$(dirname -- "$DEW_INSTALL_DIR/$rel")" || rollback_ok=0
                            if [ ! -e "$DEW_INSTALL_DIR/$rel" ] && [ ! -L "$DEW_INSTALL_DIR/$rel" ]; then
                                mv -- "$backup_dir/$rel" "$DEW_INSTALL_DIR/$rel" || rollback_ok=0
                            else
                                rollback_ok=0
                            fi
                        fi
                    fi
                done
            else
                rollback_ok=0
            fi
        fi
        if [ "${created_install_dir:-0}" = 1 ] && [ -d "$DEW_INSTALL_DIR" ] && [ ! -L "$DEW_INSTALL_DIR" ]; then
            rmdir -- "$DEW_INSTALL_DIR" 2>/dev/null || true
        fi
    fi
    if [ "$rollback_ok" = 1 ]; then
        rm -rf -- "$transaction"
    else
        warn "Rollback encountered an error; backup files preserved in ${transaction}"
    fi
}

verify_installation() {
    vi_dir="$1"
    vi_check_dew="${2:-0}"
    step "Verifying compiler installation"
    smoke_src="$TMP_DIR/smoke.dew"
    smoke_out="$TMP_DIR/smoke.wasm"
    printf 'pub fn main() -> U32 { 42 }\n' > "$smoke_src"

    "$vi_dir/dewdrop" --target=wasm32-wasi "$smoke_src" > "$smoke_out" \
        || fail "Smoke compilation with dewdrop failed."
    [ -s "$smoke_out" ] || fail "Smoke compilation produced an empty output."
    ok "dewdrop compiled smoke test cleanly"

    if [ "$vi_check_dew" = 1 ]; then
        [ -x "$vi_dir/dew" ] || fail "Installed 'dew' CLI binary is missing or not executable."
        shebang="$(head -c 2 "$vi_dir/dew" 2>/dev/null || true)"
        if [ "$shebang" = "#!" ]; then
            fail "Installed 'dew' is a script instead of a compiled Dew binary."
        fi
        "$vi_dir/dew" --help >/dev/null 2>&1 || fail "dew CLI check failed."
        ok "dew CLI is ready"
    fi
}

shell_quote_sq() {
    printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"
}

fish_quote_sq() {
    printf "'%s'" "$(printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e "s/'/\\\\'/g")"
}

configure_path() {
    case ":${PATH}:" in
        *":${DEW_INSTALL_DIR}:"*)
            ok "${DEW_INSTALL_DIR} is already on PATH"
            return 0
            ;;
    esac

    posix_quoted_dir="$(shell_quote_sq "$DEW_INSTALL_DIR")"
    if [ "$DEW_NO_MODIFY_PATH" = "1" ]; then
        info "Skipped PATH update (--no-modify-path). Add this to your shell profile:"
        info "  export PATH=${posix_quoted_dir}:\"\$PATH\""
        return 0
    fi

    shell_name="$(basename "${SHELL:-sh}")"
    case "$shell_name" in
        zsh)
            rc_file="$HOME/.zshrc"
            path_line="export PATH=${posix_quoted_dir}:\"\$PATH\""
            ;;
        bash)
            if [ "$PLATFORM_OS" = "macos" ] && [ -f "$HOME/.bash_profile" ]; then
                rc_file="$HOME/.bash_profile"
            else
                rc_file="$HOME/.bashrc"
            fi
            path_line="export PATH=${posix_quoted_dir}:\"\$PATH\""
            ;;
        fish)
            rc_file="${XDG_CONFIG_HOME:-$HOME/.config}/fish/config.fish"
            path_line="fish_add_path $(fish_quote_sq "$DEW_INSTALL_DIR")"
            ;;
        *)
            rc_file="$HOME/.profile"
            path_line="export PATH=${posix_quoted_dir}:\"\$PATH\""
            ;;
    esac

    mkdir -p "$(dirname "$rc_file")"
    dir_re="$(printf '%s' "$DEW_INSTALL_DIR" | sed 's/[][\\.^$*+?(){}|]/\\&/g')"
    if [ -f "$rc_file" ] && {
        grep -Fx -- "$path_line" "$rc_file" >/dev/null 2>&1 \
            || grep -v '^[[:space:]]*#' "$rc_file" | grep -qE "(^|[=[:space:]:\"'])${dir_re}([\":'[:space:]]|$)"
    }; then
        ok "PATH entry already present in ${rc_file}"
    else
        {
            printf '\n# Dewdrop\n'
            printf '%s\n' "$path_line"
        } >> "$rc_file"
        ok "Added ${DEW_INSTALL_DIR} to PATH in ${rc_file}"
    fi
    SHELL_RC_HINT="$rc_file"
}

link_language_skill() {
    destination="$1/dewdrop-language"
    if [ -e "$destination" ] || [ -L "$destination" ]; then
        info "Keeping existing skill at $destination"
    elif mkdir -p "$1" && ln -s "$skill_source" "$destination"; then
        ok "Linked Dew language skill at $destination"
    else
        warn "Could not link $skill_source at $destination"
    fi
}

install_agent_skills() {
    [ "$DEW_NO_SKILLS" != 1 ] || return 0
    [ "${archive_has_skill:-0}" = 1 ] || return 0
    # Older archives have no skill. Use an absolute target even for a relative --dir.
    [ -f "$DEW_INSTALL_DIR/skills/dewdrop-language/SKILL.md" ] || return 0
    skill_source="$(CDPATH= cd "$DEW_INSTALL_DIR/skills/dewdrop-language" && pwd -P)"
    codex_home="${CODEX_HOME:-$HOME/.codex}"
    claude_home="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
    if [ -d "$codex_home" ] || command -v codex >/dev/null 2>&1; then
        link_language_skill "$HOME/.agents/skills"
        # Older clients and custom Codex homes use their own skill catalog.
        if [ -d "$codex_home" ]; then
            link_language_skill "$codex_home/skills"
        fi
    fi
    if [ -d "$HOME/.gemini/config" ] || [ -d "$HOME/.gemini/antigravity" ] ||
       [ -d "$HOME/.gemini/antigravity-cli" ] || command -v agy >/dev/null 2>&1 ||
       command -v antigravity >/dev/null 2>&1; then
        link_language_skill "$HOME/.gemini/config/skills"
        if [ -d "$HOME/.gemini/antigravity" ]; then
            link_language_skill "$HOME/.gemini/antigravity/skills"
        fi
    fi
    if [ -d "$claude_home" ] || command -v claude >/dev/null 2>&1; then
        link_language_skill "$claude_home/skills"
    fi
}

check_optional_tools() {
    missing=""
    command -v clang >/dev/null 2>&1 || missing="${missing} clang"
    command -v wasmtime >/dev/null 2>&1 || missing="${missing} wasmtime"
    if [ -n "$missing" ]; then
        info "Optional tools for linking/testing not yet on PATH:${missing}"
    fi
}

main() {
    parse_args "$@"
    print_banner
    detect_platform

    TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/dewdrop-install.XXXXXX")"
    transaction=""
    swapping=0
    committed=0
    created_install_dir=0
    trap cleanup EXIT
    trap 'exit 1' INT TERM

    normalize_install_dir
    check_install_destination "$DEW_INSTALL_DIR"

    step "Detected platform: ${PLATFORM}"

    if [ -n "$DEW_ARCHIVE" ]; then
        [ -f "$DEW_ARCHIVE" ] || fail "Archive not found: ${DEW_ARCHIVE}"
        info "Using local archive: ${DEW_ARCHIVE}"
    elif [ "$DEW_FROM_SOURCE" = "1" ]; then
        install_from_source
    else
        step "Looking up Dewdrop release (${DEW_VERSION}) for ${PLATFORM}"
        ASSET_URL=""
        ASSET_NAME=""
        CHECKSUM_URL=""
        SHA256SUMS_URL=""
        if resolve_release_asset; then
            archive_file="$TMP_DIR/${ASSET_NAME}"
            info "Downloading ${ASSET_URL}"
            download_file "$ASSET_URL" "$archive_file"
            if [ "$DEW_SKIP_VERIFY" = "1" ]; then
                warn "Skipping SHA-256 verification because --skip-verify / DEW_SKIP_VERIFY=1 was requested."
            else
                expected_hash=""
                if [ -n "$CHECKSUM_URL" ]; then
                    checksum_text=""
                    if checksum_text="$(fetch_text "$CHECKSUM_URL" 2>/dev/null)"; then
                        expected_hash="$(printf '%s\n' "$checksum_text" | awk '{ sub(/\r$/, ""); print $1; exit }')"
                    fi
                fi
                if [ -z "$expected_hash" ] && [ -n "$SHA256SUMS_URL" ]; then
                    sums_text=""
                    if sums_text="$(fetch_text "$SHA256SUMS_URL" 2>/dev/null)"; then
                        expected_hash="$(printf '%s\n' "$sums_text" | awk -v name="$ASSET_NAME" '{ sub(/\r$/, ""); if ($2 == name || $2 == ("*" name)) { print $1; exit } }')"
                    fi
                fi
                if [ -z "$expected_hash" ]; then
                    fail "No valid SHA-256 checksum found for ${ASSET_NAME}; aborting download (pass --skip-verify or set DEW_SKIP_VERIFY=1 to override)."
                fi
                verify_sha256 "$archive_file" "$expected_hash"
            fi
            DEW_ARCHIVE="$archive_file"
        else
            warn "No prebuilt GitHub release asset found for ${PLATFORM} (${DEW_VERSION})."
            info "Build and install straight from source with:"
            info "  curl -fsSL https://dewdrop.sh/install.sh | sh -s -- --from-source"
            info "Or install from a local release archive:"
            info "  sh scripts/install.sh --archive path/to/dewdrop-${PLATFORM}.tar.gz"
            exit 1
        fi
    fi

    SHELL_RC_HINT=""
    install_archive "$DEW_ARCHIVE"
    install_agent_skills
    configure_path
    check_optional_tools

    printf '\n'
    printf '  %s%sDewdrop is installed!%s\n' "$C_GREEN" "$C_BOLD" "$C_RESET"
    if [ -n "$SHELL_RC_HINT" ]; then
        printf '  %sReload your shell:%s  source %s\n' "$C_DIM" "$C_RESET" "$SHELL_RC_HINT"
    fi
    printf '  %sTry it out:%s         dew --help\n' "$C_DIM" "$C_RESET"
    printf '  %sRun tests:%s          dew test\n\n' "$C_DIM" "$C_RESET"
}

main "$@"
