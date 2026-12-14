"""Stdlib manifest and automatic symbol-based resolution for the Dew Python CLI.

Reads canonical lexical/namespace rules from `tooling/common/stdlib_resolver_rules.json`
(falling back to the verified embedded mirror when run outside a full checkout) and
mirrors the canonical Dew scanner `tooling/common/stdlib_scan.dew`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]

# Embedded mirror of `tooling/common/stdlib_resolver_rules.json` for stripped release
# archives where `tooling/common/` is not shipped alongside `scripts/`.
# Verified identical to the JSON file by `scripts/check_stdlib_auto_resolve.py`.
EMBEDDED_RESOLVER_RULES: dict = {
    "schema": "dew-stdlib-resolver-rules-v1",
    "keywords": [
        "as", "bench", "break", "const", "continue", "else", "enum", "export",
        "extern", "false", "fn", "for", "freestanding", "guard", "if", "in",
        "join", "let", "match", "mut", "null", "opaque", "panic", "pub",
        "recursive", "return", "spawn", "static", "struct", "test", "true",
        "type", "unsafe", "var", "while",
    ],
    "prelude": [
        "Array", "Bool", "Err", "F16", "F16x8", "F32", "F32x4", "F64", "F64x2",
        "F64x4", "I8", "I8x16", "I16", "I16x8", "I32", "I32x4", "I32x8", "I64",
        "I64x2", "ISize", "None", "Ok", "Option", "Ref", "Result", "Some",
        "String", "StrView", "U8", "U8x16", "U8x32", "U16", "U16x8", "U32", "U32x4",
        "U32x8", "U64", "U64x2", "U64x4", "USize", "Unit", "V128",
    ],
    "decl_modifiers": ["pub", "opaque", "recursive", "unsafe", "extern", "export"],
    "decl_kinds": ["fn", "struct", "enum", "type", "const", "static"],
    "local_intros": ["let", "var", "for"],
    "binding_prev": ["let", "var", "mut", "fn", "struct", "enum", "type", "const", "static"],
    "builtin_ns_names": [
        "",
        "U8", "I8", "U16", "I16", "U32", "I32", "U64", "I64",
        "USize", "ISize", "F32", "F64", "Bool", "Unit", "String",
        "V128", "I8x16", "U8x16", "I16x8", "U16x8", "I32x4", "U32x4",
        "I64x2", "U64x2", "F16x8", "F32x4", "F64x2", "U8x32", "I32x8",
        "U32x8", "U64x4", "F64x4", "StrView",
    ],
    "canon_builtin_types": {
        "u8": "U8", "i8": "I8", "u16": "U16", "i16": "I16",
        "u32": "U32", "i32": "I32", "u64": "U64", "i64": "I64",
        "usize": "USize", "Usize": "USize", "isize": "ISize", "Isize": "ISize",
        "f32": "F32", "f64": "F64", "bool": "Bool", "string": "String",
        "v128": "V128", "i8x16": "I8x16", "u8x16": "U8x16", "i16x8": "I16x8",
        "u16x8": "U16x8", "i32x4": "I32x4", "u32x4": "U32x4", "i64x2": "I64x2",
        "u64x2": "U64x2", "f16x8": "F16x8", "f32x4": "F32x4", "f64x2": "F64x2",
        "u8x32": "U8x32", "i32x8": "I32x8", "u32x8": "U32x8", "u64x4": "U64x4",
        "f64x4": "F64x4",
    },
}


def load_resolver_rules() -> dict:
    rules_path = ROOT / "tooling" / "common" / "stdlib_resolver_rules.json"
    if rules_path.is_file():
        try:
            data = json.loads(rules_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("schema") == "dew-stdlib-resolver-rules-v1":
                return data
        except (OSError, ValueError):
            pass
    return EMBEDDED_RESOLVER_RULES


_RULES = load_resolver_rules()
_KEYWORDS = frozenset(_RULES["keywords"])
_PRELUDE = frozenset(_RULES["prelude"])
_DECL_MODIFIERS = frozenset(_RULES["decl_modifiers"])
_DECL_KINDS = frozenset(_RULES["decl_kinds"])
_LOCAL_INTROS = frozenset(_RULES["local_intros"])
_BINDING_PREV = frozenset(_RULES["binding_prev"])
_CANON_BUILTIN_TYPES: dict[str, str] = dict(_RULES["canon_builtin_types"])

_MOD_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_TOKEN_RE = re.compile(r"[0-9][0-9A-Za-z_]*(?:\.[0-9][0-9A-Za-z_]*)?|[A-Za-z_][A-Za-z0-9_]*|::|>>|->|\S")


def _is_valid_mod_name(name: str) -> bool:
    return isinstance(name, str) and bool(_MOD_NAME_RE.fullmatch(name))


def _is_valid_stdlib_dir(path: Path) -> bool:
    return path.is_dir() and (path / "manifest.json").is_file()


def find_stdlib_dir(root: Path | None = None) -> Path | None:
    """Locate the Dew stdlib directory across repo checkouts and installed toolchains."""
    candidates: list[Path] = []
    env_stdlib = os.environ.get("DEW_STDLIB_DIR")
    if env_stdlib:
        candidates.append(Path(env_stdlib))
    env_root = os.environ.get("DEW_ROOT")
    if env_root:
        candidates.append(Path(env_root) / "stdlib")
    candidates.append((root or ROOT) / "stdlib")
    env_install = os.environ.get("DEW_INSTALL_DIR")
    if env_install:
        candidates.append(Path(env_install) / "stdlib")
    try:
        candidates.append(Path.home() / ".dewdrop" / "stdlib")
    except RuntimeError:
        pass
    for cand in candidates:
        if _is_valid_stdlib_dir(cand):
            return cand.resolve()
    return None


def _validate_str_list(manifest_path: Path, mod_name: str, field: str, value) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{manifest_path}: module {mod_name!r} field {field!r} must be a list of strings")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str) or "\x00" in item:
            raise ValueError(f"{manifest_path}: module {mod_name!r} field {field!r} contains invalid entry {item!r}")
        out.append(item)
    return out


def load_stdlib_manifest(stdlib_dir: Path) -> dict:
    manifest_path = stdlib_dir / "manifest.json"
    if not manifest_path.is_file():
        raise ValueError(f"stdlib manifest not found: {manifest_path}")
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"{manifest_path}: {error}") from error
    if not isinstance(data, dict) or data.get("schema") != "dew-stdlib-v1" or not isinstance(data.get("modules"), dict):
        raise ValueError(f"{manifest_path}: expected dew-stdlib-v1 manifest")
    modules = data["modules"]
    for mod_name, info in modules.items():
        if not _is_valid_mod_name(mod_name):
            raise ValueError(f"{manifest_path}: invalid module name {mod_name!r}")
        if not isinstance(info, dict):
            raise ValueError(f"{manifest_path}: module {mod_name!r} entry must be an object")
        auto = info.get("auto", False)
        if not isinstance(auto, bool):
            raise ValueError(f"{manifest_path}: module {mod_name!r} field 'auto' must be a boolean")
        deps = _validate_str_list(manifest_path, mod_name, "deps", info.get("deps"))
        for dep in deps:
            if not _is_valid_mod_name(dep) or dep not in modules:
                raise ValueError(f"{manifest_path}: module {mod_name!r} has invalid dependency {dep!r}")
        _validate_str_list(manifest_path, mod_name, "exports", info.get("exports"))
        _validate_str_list(manifest_path, mod_name, "private_decls", info.get("private_decls"))
    return data


def _strip_comments_and_literals(text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            out.append(" ")
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i < n:
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    i += 2
                    break
                i += 1
            out.append(" ")
            continue
        if c in ("w", "b") and i + 1 < n and text[i + 1] == '"':
            i += 2
            while i < n and text[i] != '"':
                i += 2 if (text[i] == "\\" and i + 1 < n) else 1
            if i < n:
                i += 1
            out.append(" 0 ")
            continue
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


def _canon_ns_type(tok: str) -> str:
    return _CANON_BUILTIN_TYPES.get(tok, tok)


def _is_ident(tok: str) -> bool:
    return bool(tok) and (tok[0].isalpha() or tok[0] == "_")


def _is_prelude_or_builtin(tok: str) -> bool:
    return tok in _PRELUDE or tok in _CANON_BUILTIN_TYPES


def _skip_generic_angles(tokens: list[str], lt_idx: int) -> int:
    depth = 1
    k = lt_idx + 1
    n = len(tokens)
    while k < n and depth > 0:
        t = tokens[k]
        if t == "<":
            depth += 1
        elif t == ">":
            depth -= 1
        elif t == ">>":
            depth = depth - 2 if depth >= 2 else 0
        elif t in ("{", "}", ";"):
            return n
        k += 1
    return k if depth == 0 else n


def _emit_decl_at(tokens: list[str], kind_idx: int, decls: set[str]) -> int:
    n = len(tokens)
    kind = tokens[kind_idx]
    if kind_idx + 1 >= n or not _is_ident(tokens[kind_idx + 1]):
        return kind_idx + 1
    if kind == "static" and tokens[kind_idx + 1] == "mut" and kind_idx + 2 < n and _is_ident(tokens[kind_idx + 2]):
        decls.add(tokens[kind_idx + 2])
        return kind_idx + 3
    if kind == "fn" and kind_idx + 3 < n and tokens[kind_idx + 2] == "::" and _is_ident(tokens[kind_idx + 3]):
        decls.add(f"{_canon_ns_type(tokens[kind_idx + 1])}::{tokens[kind_idx + 3]}")
        return kind_idx + 4
    decls.add(tokens[kind_idx + 1])
    return kind_idx + 2


def scan_dew_source(text: str) -> tuple[set[str], set[str], bool]:
    """Lexically scan a Dew source file for top-level declarations, referenced identifiers, and freestanding."""
    clean = _strip_comments_and_literals(text)
    tokens = _TOKEN_RE.findall(clean)
    n = len(tokens)
    decls: set[str] = set()
    refs: set[str] = set()
    is_freestanding = False

    # Pass 1: collect top-level declarations and detect `freestanding;`
    depth = 0
    in_extern = False
    extern_depth = -1
    i = 0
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
            if depth == 0 and tok == "freestanding" and i + 1 < n and tokens[i + 1] == ";":
                is_freestanding = True
                i += 2
                continue
            if depth == 0 and tok == "extern":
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
                    i = _emit_decl_at(tokens, k, decls)
                    continue
            if tok in _DECL_MODIFIERS:
                j = i + 1
                while j < n and tokens[j] in _DECL_MODIFIERS:
                    j += 1
                if j < n and tokens[j] in _DECL_KINDS:
                    i = _emit_decl_at(tokens, j, decls)
                    continue
            elif tok in _DECL_KINDS:
                i = _emit_decl_at(tokens, i, decls)
                continue
        i += 1

    # Pass 2: collect referenced identifiers and types, ignoring function-local variable bindings
    # and #decorator(...) arguments.
    depth = 0
    fn_locals: set[str] = set()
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
        if tok == "{":
            depth += 1
            idx += 1
            continue
        if tok == "}":
            depth = max(0, depth - 1)
            if depth == 0:
                fn_locals.clear()
            idx += 1
            continue
        if not _is_ident(tok):
            idx += 1
            continue
        if depth == 0 and tok in ("fn", "test", "bench"):
            fn_locals.clear()
        prev = tokens[idx - 1] if idx > 0 else ""
        prev2 = tokens[idx - 2] if idx > 1 else ""
        nxt = tokens[idx + 1] if idx + 1 < n else ""
        prev_is_local = prev in _LOCAL_INTROS or (prev == "mut" and prev2 == "let")
        if prev_is_local or (depth == 0 and nxt == ":"):
            if tok not in _KEYWORDS and not _is_prelude_or_builtin(tok):
                fn_locals.add(tok)
            idx += 1
            continue
        if prev in (".", "#", "::") or prev in _BINDING_PREV:
            idx += 1
            continue
        if nxt == "::" and idx + 2 < n:
            if _is_ident(tokens[idx + 2]):
                refs.add(f"{_canon_ns_type(tok)}::{tokens[idx + 2]}")
            elif tokens[idx + 2] == "<":
                after_gt = _skip_generic_angles(tokens, idx + 2)
                if after_gt + 1 < n and tokens[after_gt] == "::" and _is_ident(tokens[after_gt + 1]):
                    refs.add(f"{_canon_ns_type(tok)}::{tokens[after_gt + 1]}")
        if tok in _KEYWORDS or _is_prelude_or_builtin(tok):
            idx += 1
            continue
        if nxt == ":":
            idx += 1
            continue
        if tok in fn_locals and nxt != "(":
            idx += 1
            continue
        refs.add(tok)
        idx += 1

    return decls, refs, is_freestanding


def _nearest_dew_json(start_dir: Path) -> Path | None:
    cur = start_dir.resolve()
    for candidate in (cur, *cur.parents):
        manifest = candidate / "dew.json"
        if manifest.is_file():
            return manifest
    return None


def _sym_collides(sym: str, occupied_decls: set[str], user_decls: set[str]) -> bool:
    if sym in occupied_decls:
        return True
    sep = sym.find("::")
    return sep > 0 and sym[:sep] in user_decls


def _is_explicit_stdlib_path(path: Path, project_dir: Path, stdlib_dir: Path | None, modules: dict) -> str | None:
    resolved = (project_dir / path).resolve() if not path.is_absolute() else path.resolve()
    if resolved.suffix != ".dew":
        return None
    stem = resolved.stem
    if stem not in modules:
        return None
    if stdlib_dir is not None and resolved.parent == stdlib_dir:
        return stem
    if _is_valid_stdlib_dir(resolved.parent):
        return stem
    return None


def _read_manifest_stdlib(manifest_path: Path) -> list[str]:
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"{manifest_path}: {error}") from error
    if not isinstance(data, dict):
        return []
    raw = data.get("stdlib")
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(f'{manifest_path}: "stdlib" must be an array of stdlib module names')
    result: list[str] = []
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f'{manifest_path}: "stdlib" entries must be non-empty strings')
        stem = item.strip()
        if stem.endswith(".dew"):
            stem = stem[:-4]
        if not _is_valid_mod_name(stem):
            raise ValueError(f'{manifest_path}: invalid stdlib module name "{item}"')
        result.append(stem)
    return result


def resolve_stdlib_sources(
    project_dir: Path,
    sources: list[Path],
    *,
    auto_stdlib: bool = True,
    discovered: bool = False,
    stdlib_dir: Path | None = None,
) -> list[Path]:
    """Append required stdlib/*.dew paths from dew.json `"stdlib"` and symbol auto-resolution."""
    if not sources:
        return list(sources)

    proj_abs = project_dir.resolve()
    std_dir = stdlib_dir.resolve() if stdlib_dir is not None else find_stdlib_dir()

    # Locate applicable dew.json manifest (skipping explicit stdlib files from any valid stdlib dir)
    dew_json: Path | None = None
    if discovered:
        cand = proj_abs / "dew.json"
        if cand.is_file():
            dew_json = cand
    else:
        for src in sources:
            resolved = (proj_abs / src).resolve() if not src.is_absolute() else src.resolve()
            if (std_dir is not None and resolved.parent == std_dir) or _is_valid_stdlib_dir(resolved.parent):
                continue
            dew_json = _nearest_dew_json(resolved.parent)
            break

    manifest_mods = _read_manifest_stdlib(dew_json) if dew_json is not None else []
    if not manifest_mods and not auto_stdlib:
        return list(sources)

    if std_dir is None or not (std_dir / "manifest.json").is_file():
        if manifest_mods:
            raise ValueError(
                f'{dew_json}: cannot resolve "stdlib" modules because the Dew stdlib manifest was not found '
                '(set DEW_STDLIB_DIR)'
            )
        return list(sources)

    manifest = load_stdlib_manifest(std_dir)
    modules: dict[str, dict] = manifest["modules"]

    # Identify explicitly passed stdlib files for deduplication
    cli_stdlib_mods: set[str] = set()
    user_files: list[Path] = []
    for src in sources:
        stem = _is_explicit_stdlib_path(src, proj_abs, std_dir, modules)
        if stem is not None:
            cli_stdlib_mods.add(stem)
        else:
            user_files.append(src)

    ordered_to_add: list[str] = []
    selected: set[str] = set(cli_stdlib_mods)

    # 1. Explicit dew.json `"stdlib"` entries (with transitive dependency expansion & existence checks)
    for mod in manifest_mods:
        if mod not in modules or not (std_dir / f"{mod}.dew").is_file():
            raise ValueError(f'{dew_json}: unknown stdlib module "{mod}"')
        for dep in (*modules[mod]["deps"], mod):
            if dep not in selected:
                dep_file = std_dir / f"{dep}.dew"
                if not dep_file.is_file():
                    raise ValueError(f'{dew_json}: missing stdlib dependency "{dep}" for module "{mod}"')
                selected.add(dep)
                ordered_to_add.append(dep)

    # 2. Automatic symbol-based stdlib resolution
    if auto_stdlib and user_files:
        occupied_decls: set[str] = set()
        # Seed occupied_decls with all declarations from already-selected stdlib modules
        # (e.g. explicit stdlib/wasi.dew declares `args_get`, blocking auto-inclusion of stdlib/args.dew).
        for m in selected:
            info = modules[m]
            occupied_decls.update(info.get("exports", ()))
            occupied_decls.update(info.get("private_decls", ()))

        pure_user_decls: set[str] = set()
        user_refs: set[str] = set()
        any_freestanding = False
        for src in user_files:
            full = (proj_abs / src).resolve() if not src.is_absolute() else src.resolve()
            if not full.is_file():
                continue
            try:
                text = full.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            d, r, fs = scan_dew_source(text)
            pure_user_decls.update(d)
            occupied_decls.update(d)
            user_refs.update(r)
            if fs:
                any_freestanding = True

        if not any_freestanding:
            # Also expand missing transitive deps of explicitly passed CLI stdlib modules
            for cli_mod in sorted(cli_stdlib_mods):
                missing_deps = [d for d in modules[cli_mod]["deps"] if d not in selected]
                if not missing_deps:
                    continue
                blocked = False
                for m in missing_deps:
                    if not (std_dir / f"{m}.dew").is_file():
                        blocked = True
                        break
                    info = modules[m]
                    for sym in (*info.get("exports", ()), *info.get("private_decls", ())):
                        if _sym_collides(sym, occupied_decls, pure_user_decls):
                            blocked = True
                            break
                    if blocked:
                        break
                if not blocked:
                    for m in missing_deps:
                        selected.add(m)
                        ordered_to_add.append(m)
                        info = modules[m]
                        occupied_decls.update(info.get("exports", ()))
                        occupied_decls.update(info.get("private_decls", ()))

        if not any_freestanding and user_refs:
            export_to_mod: dict[str, str] = {}
            for mod_name, info in modules.items():
                if not info.get("auto", False):
                    continue
                for sym in info.get("exports", ()):
                    export_to_mod[sym] = mod_name

            candidates = sorted({
                export_to_mod[ref]
                for ref in user_refs
                if ref not in occupied_decls and ref in export_to_mod
            })

            for cand in candidates:
                closure = (*modules[cand]["deps"], cand)
                missing = [m for m in closure if m not in selected]
                if not missing:
                    continue
                # Safety rule: never auto-include if any module in closure collides with user or selected decls
                blocked = False
                for m in missing:
                    if not (std_dir / f"{m}.dew").is_file():
                        blocked = True
                        break
                    info = modules[m]
                    for sym in (*info.get("exports", ()), *info.get("private_decls", ())):
                        if _sym_collides(sym, occupied_decls, pure_user_decls):
                            blocked = True
                            break
                    if blocked:
                        break
                if blocked:
                    continue
                for m in missing:
                    selected.add(m)
                    ordered_to_add.append(m)
                    info = modules[m]
                    occupied_decls.update(info.get("exports", ()))
                    occupied_decls.update(info.get("private_decls", ()))

    if not ordered_to_add:
        return list(sources)
    return [*sources, *(std_dir / f"{m}.dew" for m in ordered_to_add)]
