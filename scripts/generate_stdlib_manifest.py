#!/usr/bin/env python3
"""Generate or verify stdlib/manifest.json from stdlib/*.dew.

This manifest is the single source of truth shared by:
  - Python CLI (`dew`, `scripts/cli_common.py`, `scripts/stdlib_resolve.py`, ...)
  - Self-hosted Dew CLI (`tooling/cli/stdlib_resolve.dew`, `dew`, `dewtest`, `dewbench`)
  - VS Code Language Server (`editors/vscode/server/lsp.mjs`)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
STDLIB_DIR = ROOT / "stdlib"
MANIFEST_PATH = STDLIB_DIR / "manifest.json"

# Target-specific raw ABI modules whose top-level names conflict with
# portable stdlib modules (`args_get`).
CONFLICTING_ABI_MODULES = frozenset({"wasi", "facet", "k1_posix"})

# Modules that must NEVER be auto-included into flat root scope:
# - wasi, facet: raw target ABI modules
# - addr, ptr, slice, atomic, alloc_foundation: low-level unsafe/opaque systems modules
#   whose opaque boundaries and native-only atomics require explicit opt-in.
# All remain valid when listed explicitly in dew.json `"stdlib"` or passed on the CLI.
NON_AUTO_MODULES = frozenset({
    "wasi",
    "facet",
    "addr",
    "ptr",
    "slice",
    "atomic",
    "alloc_foundation",
    "libc_errno",
    "libc_malloc",
    "libc_string",
    "libc_ctype",
    "libc_stdlib",
    "libc_math",
    "libc_time",
    "libc_posix",
    "libc_printf",
    "libc_stdio",
    "libc_scanf",
    "k1_posix",
    "zig_rt",
})

# Internal extern "rt" helpers in stdlib that are implementation details, not public API.
INTERNAL_EXTERN_EXPORTS = frozenset({
    "request",
    "json_scan",
    "json_compact",
    "reserve_bytes",
    "reserve_qwords_raw",
    "buffer_append_zeros",
    "buffer_append_zero_words",
    "buffer_append_zero_qwords_raw",
})

# Compiler builtins that may still have compatibility definitions in stdlib
# but must never cause stdlib auto-import when called.
BUILTIN_EXPORTS = frozenset({
    "u64_mul_hi",
    "u64_add_carry",
    "u32_add_carry",
    "ct_select",
    "speculation_barrier",
})

_TOKEN_RE = re.compile(r"[0-9][0-9A-Za-z_]*(?:\.[0-9][0-9A-Za-z_]*)?|[A-Za-z_][A-Za-z0-9_]*|::|->|\S")
_DECL_MODIFIERS = frozenset({"pub", "local", "opaque", "recursive", "unsafe", "extern", "spec"})
_DECL_KINDS = frozenset({"fn", "struct", "enum", "type", "const", "static", "lemma", "theorem"})
_BINDING_PREV = frozenset({"let", "var", "fn", "struct", "enum", "type", "const", "static", "lemma", "theorem"})


def _is_ident(tok: str) -> bool:
    return bool(tok) and (tok[0].isalpha() or tok[0] == "_")


def _parse_decl_name(tokens: list[str], kind_idx: int) -> tuple[str | None, int]:
    n = len(tokens)
    kind = tokens[kind_idx]
    if kind_idx + 1 >= n or not _is_ident(tokens[kind_idx + 1]):
        return None, 1
    if kind == "static" and tokens[kind_idx + 1] == "mut":
        if kind_idx + 2 < n and _is_ident(tokens[kind_idx + 2]):
            return tokens[kind_idx + 2], 3
        return None, 2
    if kind in ("fn", "lemma", "theorem") and kind_idx + 3 < n and tokens[kind_idx + 2] == "::" and _is_ident(tokens[kind_idx + 3]):
        return f"{tokens[kind_idx + 1]}::{tokens[kind_idx + 3]}", 4
    return tokens[kind_idx + 1], 2


def _is_internal_extern(name: str) -> bool:
    return name.startswith("rt_") or "_rt_" in name or name in INTERNAL_EXTERN_EXPORTS


def strip_comments_and_literals(text: str) -> str:
    """Strip // comments, /* ... */ block comments, and string/char/w\"...\" literals."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        # Line comment
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            out.append(" ")
            continue
        # Block comment (non-nested C-style /* ... */ matching Dew lexer)
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i < n:
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    i += 2
                    break
                i += 1
            out.append(" ")
            continue
        # Template string literal f"..." — strip literal text, preserve {expr} tokens
        if c == "f" and i + 1 < n and text[i + 1] == '"':
            i += 2
            out.append(" 0 ")
            bdepth = 0
            while i < n:
                fc = text[i]
                if bdepth == 0:
                    if fc == '"':
                        i += 1
                        break
                    if fc in ("\n", "\r"):
                        break
                    if fc == "\\" and i + 1 < n:
                        i += 2
                    elif fc == "{":
                        if i + 1 < n and text[i + 1] == "{":
                            i += 2
                        else:
                            bdepth = 1
                            i += 1
                            out.append(" ")
                    elif fc == "}" and i + 1 < n and text[i + 1] == "}":
                        i += 2
                    else:
                        i += 1
                else:
                    if fc == "{":
                        bdepth += 1
                        out.append(fc)
                        i += 1
                    elif fc == "}":
                        bdepth -= 1
                        if bdepth > 0:
                            out.append(fc)
                        else:
                            out.append(" ")
                        i += 1
                    elif fc in ('"', "'"):
                        q = fc
                        i += 1
                        while i < n and text[i] != q:
                            i += 2 if (text[i] == "\\" and i + 1 < n) else 1
                        if i < n:
                            i += 1
                        out.append(" 0 ")
                    else:
                        out.append(fc)
                        i += 1
            continue
        # Prefixed string literal w"..." (UTF-16LE) or b"..." (bytes)
        if c in ("w", "b") and i + 1 < n and text[i + 1] == '"':
            i += 2
            while i < n and text[i] != '"':
                i += 2 if (text[i] == "\\" and i + 1 < n) else 1
            if i < n:
                i += 1
            out.append(" 0 ")
            continue
        # String or char literal
        if c == '"' or c == "'":
            quote = c
            i += 1
            while i < n and text[i] != quote:
                i += 2 if (text[i] == "\\" and i + 1 < n) else 1
            if i < n:
                i += 1
            out.append(" 0 ")
            continue
        out.append(c)
        i += 1
    return "".join(out)


def parse_stdlib_module(path: Path) -> tuple[list[str], list[str], list[str], set[str]]:
    """Return (exports, all_decls, local_decls, all_idents) for a stdlib .dew file."""
    clean = strip_comments_and_literals(path.read_text(encoding="utf-8"))
    tokens = _TOKEN_RE.findall(clean)
    depth = 0
    in_extern = False
    extern_depth = -1
    exports: set[str] = set()
    decls: set[str] = set()
    local_decls: set[str] = set()
    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if tok == "{":
            depth += 1
            i += 1
            continue
        if tok == "}":
            if in_extern and depth == extern_depth:
                in_extern = False
                extern_depth = -1
            depth = max(0, depth - 1)
            i += 1
            continue
        if depth == 0 or (in_extern and depth == extern_depth):
            if tok == "extern" and depth == 0:
                k = i + 1
                while k < n and tokens[k] not in ("{", "fn", "static", ";"):
                    k += 1
                if k < n and tokens[k] == "{":
                    in_extern = True
                    extern_depth = depth + 1
                    depth += 1
                    i = k + 1
                    continue
                if k < n and tokens[k] in ("fn", "static"):
                    name, step = _parse_decl_name(tokens, k)
                    if name is not None:
                        decls.add(name)
                        if not _is_internal_extern(name):
                            exports.add(name)
                        i = k + step
                        continue
            if tok in _DECL_MODIFIERS:
                is_pub = tok == "pub"
                is_local = tok == "local"
                is_spec = tok == "spec"
                j = i + 1
                while j < n and tokens[j] in _DECL_MODIFIERS:
                    if tokens[j] == "pub":
                        is_pub = True
                    elif tokens[j] == "local":
                        is_local = True
                    elif tokens[j] == "spec":
                        is_spec = True
                    j += 1
                if j < n and tokens[j] in _DECL_KINDS:
                    kind = tokens[j]
                    name, step = _parse_decl_name(tokens, j)
                    if name is not None:
                        if is_local:
                            local_decls.add(name)
                        else:
                            decls.add(name)
                            if (is_pub or is_spec or kind in ("type", "struct", "enum", "lemma", "theorem")) and name not in BUILTIN_EXPORTS:
                                exports.add(name)
                        i = j + step
                        continue
            elif tok in _DECL_KINDS:
                name, step = _parse_decl_name(tokens, i)
                if name is not None:
                    decls.add(name)
                    if in_extern:
                        if not _is_internal_extern(name):
                            exports.add(name)
                    elif tok in ("type", "struct", "enum", "lemma", "theorem"):
                        exports.add(name)
                    i += step
                    continue
        i += 1
    # Collect referenced identifiers, filtering .field, param:, ::Variant, #decorator(...), and let/var bindings
    idents: set[str] = set()
    idx = 0
    while idx < n:
        tok = tokens[idx]
        if tok == "#" and idx + 1 < n and _is_ident(tokens[idx + 1]):
            idx += 2
            if idx < n and tokens[idx] == "(":
                pdepth = 1
                idx += 1
                while idx < n and pdepth > 0:
                    if tokens[idx] == "(":
                        pdepth += 1
                    elif tokens[idx] == ")":
                        pdepth -= 1
                    idx += 1
            continue
        if _is_ident(tok):
            prev = tokens[idx - 1] if idx > 0 else ""
            nxt = tokens[idx + 1] if idx + 1 < n else ""
            if prev not in (".", "#", "::") and prev not in _BINDING_PREV and nxt != ":":
                idents.add(tok)
                if nxt == "::" and idx + 2 < n and _is_ident(tokens[idx + 2]):
                    idents.add(f"{tok}::{tokens[idx + 2]}")
        idx += 1
    return sorted(exports), sorted(decls), sorted(local_decls), idents


def build_manifest(stdlib_dir: Path = STDLIB_DIR) -> dict:
    files = sorted(stdlib_dir.glob("*.dew"))
    parsed: dict[str, tuple[list[str], list[str], list[str], set[str]]] = {}
    for path in files:
        parsed[path.stem] = parse_stdlib_module(path)

    sym_owner: dict[str, str] = {}
    for stem, (_, decls, _, _) in sorted(parsed.items()):
        if stem in CONFLICTING_ABI_MODULES:
            continue
        for decl in decls:
            if decl in sym_owner:
                raise RuntimeError(
                    f"duplicate stdlib top-level symbol {decl!r} in {sym_owner[decl]!r} and {stem!r}"
                )
            sym_owner[decl] = stem

    direct_deps: dict[str, list[str]] = {}
    for stem, (_, decls, local_decls, idents) in sorted(parsed.items()):
        own = set(decls) | set(local_decls)
        deps: set[str] = set()
        for ident in idents:
            if ident in own:
                continue
            owner = sym_owner.get(ident)
            if owner is not None and owner != stem and (stem.startswith("libc_") or stem == "k1_posix" or not owner.startswith("libc_")):
                deps.add(owner)
        direct_deps[stem] = sorted(deps)

    def transitive_deps(stem: str) -> list[str]:
        order: list[str] = []
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(mod: str) -> None:
            if mod in visited:
                return
            if mod in visiting:
                raise RuntimeError(f"cyclic stdlib dependency involving {mod!r}")
            visiting.add(mod)
            for dep in direct_deps[mod]:
                visit(dep)
            visiting.remove(mod)
            visited.add(mod)
            if mod != stem:
                order.append(mod)

        visit(stem)
        return order

    modules: dict[str, dict] = {}
    for stem in sorted(parsed):
        exports, decls, _, _ = parsed[stem]
        auto = stem not in NON_AUTO_MODULES
        exported = exports if auto else []
        exported_set = set(exported)
        private_decls = [d for d in decls if d not in exported_set]
        modules[stem] = {
            "auto": auto,
            "deps": transitive_deps(stem),
            "exports": exported,
            "private_decls": private_decls,
        }

    return {
        "schema": "dew-stdlib-v1",
        "modules": modules,
    }


def render_manifest(manifest: dict) -> str:
    return json.dumps(manifest, indent=2) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify stdlib/manifest.json is up to date")
    parser.add_argument("--stdlib-dir", type=Path, default=STDLIB_DIR, help="path to stdlib directory")
    parser.add_argument("--manifest", type=Path, default=None, help="path to manifest.json (default: <stdlib-dir>/manifest.json)")
    args = parser.parse_args(argv)

    stdlib_dir = args.stdlib_dir
    manifest_path = args.manifest if args.manifest is not None else (stdlib_dir / "manifest.json")

    manifest = build_manifest(stdlib_dir)
    rendered = render_manifest(manifest)

    if args.check:
        if not manifest_path.is_file():
            print(
                f"{manifest_path}: missing; regenerate with: "
                "python3 scripts/generate_stdlib_manifest.py (or `just update-stdlib-manifest`)",
                file=sys.stderr,
            )
            return 1
        existing = manifest_path.read_text(encoding="utf-8")
        if existing != rendered:
            print(
                f"{manifest_path}: out of date with stdlib/*.dew; regenerate with: "
                "python3 scripts/generate_stdlib_manifest.py (or `just update-stdlib-manifest`)",
                file=sys.stderr,
            )
            return 1
        print(f"Verified {manifest_path} ({len(manifest['modules'])} modules)")
        return 0

    manifest_path.write_text(rendered, encoding="utf-8")
    print(f"Wrote {manifest_path} ({len(manifest['modules'])} modules, {len(rendered)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
