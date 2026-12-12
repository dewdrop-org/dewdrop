"""Resolve foreign providers from the legacy Dew lockfile layout."""

import json
from pathlib import Path
import re


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"duplicate JSON field {key!r}")
        fields[key] = value
    return fields


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def find_package_lock(explicit):
    if explicit is not None:
        return explicit.absolute()
    cwd = Path.cwd()
    for root in (cwd, *cwd.parents):
        lock = root / "dew.lock"
        if lock.is_file():
            return lock
        if (root / "dew.json").is_file():
            break
    return None


def package_lock(explicit):
    lock = find_package_lock(explicit)
    if lock is None:
        return {}
    data = read_json(lock)
    if (not isinstance(data, dict) or type(data.get("lockfileVersion")) is not int
            or data["lockfileVersion"] != 1 or not isinstance(data.get("packages"), list)):
        raise ValueError(f"{lock}: expected a version 1 Dew lockfile")
    packages = {}
    for entry in data["packages"]:
        if not isinstance(entry, dict):
            raise ValueError(f"{lock}: expected a locked package record")
        name, version, location = (entry.get(key) for key in ("name", "version", "path"))
        if not isinstance(name, str) or not re.fullmatch(r"@[a-z0-9._-]+/[a-z0-9._-]+", name):
            raise ValueError(f"{lock}: invalid package name {name!r}")
        if name in packages:
            raise ValueError(f"{lock}: duplicate package {name}")
        if not isinstance(version, str) or not version or not isinstance(location, str):
            raise ValueError(f"{lock}: package {name} needs a version and relative path")
        parts = location.split("/")
        if (any(part in ("", ".", "..") for part in parts)
                or any(c in location for c in "\\:\x00")):
            raise ValueError(f"{lock}: invalid path for package {name}: {location!r}")
        root = lock.parent
        root_resolved = root.resolve()
        package = root / location
        directory = (package.parent if package.name == "dew.json" else package).resolve()
        if not directory.is_relative_to(root_resolved) or not package.resolve().is_relative_to(root_resolved):
            raise ValueError(f"{lock}: package {name} escapes the project")
        packages[name] = (version, directory)
    return packages


def _package_manifest(packages, name):
    version, directory = packages[name]
    manifest = directory / "dew.json"
    if not manifest.resolve().is_relative_to(directory):
        raise ValueError(f"manifest for {name} escapes {directory}")
    identity = read_json(manifest)
    if not isinstance(identity, dict) or identity.get("name") != name or identity.get("version") != version:
        raise ValueError(f"{manifest}: expected locked package {name} at version {version}")
    return directory, manifest, identity


def _parse_native_section(manifest, section, context):
    if not isinstance(section, dict):
        raise ValueError(f"{manifest}: {context} must be a JSON object")
    libc = section.get("libc")
    if libc is not None and type(libc) is not bool:
        raise ValueError(f"{manifest}: {context}.libc must be a boolean")
    raw_libs = section.get("libs")
    libs = []
    if raw_libs is not None:
        if not isinstance(raw_libs, list) or any(not isinstance(item, str) or not item or "\x00" in item for item in raw_libs):
            raise ValueError(f"{manifest}: {context}.libs must be a list of non-empty strings")
        libs = list(raw_libs)
    return libc, libs


def package_native_metadata(packages, name, target):
    _, manifest, identity = _package_manifest(packages, name)
    native = identity.get("native")
    if native is None:
        return False, ()
    base_libc, base_libs = _parse_native_section(manifest, native, "native")
    libc = bool(base_libc)
    libs = list(base_libs)
    platforms = native.get("platforms")
    if platforms is not None:
        if not isinstance(platforms, dict):
            raise ValueError(f"{manifest}: native.platforms must be a JSON object")
        if target in platforms:
            plat_libc, plat_libs = _parse_native_section(manifest, platforms[target], f"native.platforms[{target!r}]")
            if plat_libc is not None:
                libc = plat_libc
            libs.extend(plat_libs)
    deduped = []
    for lib in libs:
        if lib not in deduped:
            deduped.append(lib)
    return libc, tuple(deduped)


def package_artifact_candidates(directory, target):
    suffixes = ("wasm",) if target == "wasm32" else ("a", "o")
    return [directory / "lib" / f"{target}.{suffix}" for suffix in suffixes]


def package_artifact(packages, name, target):
    directory, _, _ = _package_manifest(packages, name)
    candidates = package_artifact_candidates(directory, target)
    for candidate in candidates:
        if candidate.is_file():
            resolved = candidate.resolve()
            if not resolved.is_relative_to(directory):
                raise ValueError(f"provider artifact for {name} escapes {directory}")
            return resolved
    raise ValueError(f"package {name} has no provider for {target}; expected {' or '.join(map(str, candidates))}")


def _nearest_manifest_root(directory):
    directory = directory.resolve()
    for candidate in (directory, *directory.parents):
        if (candidate / "dew.json").is_file():
            return candidate
    return None


def compiler_source_args(project_dir, sources, module_sources=()):
    """Build compiler source arguments, isolating files from other dew.json packages with --module."""
    project_dir = Path(project_dir).resolve()
    project_root = _nearest_manifest_root(project_dir) or project_dir
    local_files = []
    external_groups = {}
    for source in sources:
        source_path = Path(source)
        resolved = (project_dir / source_path).resolve() if not source_path.is_absolute() else source_path.resolve()
        owner_root = _nearest_manifest_root(resolved.parent)
        if owner_root is not None and owner_root != project_root:
            external_groups.setdefault(owner_root.as_posix(), []).append(str(source))
        else:
            local_files.append(str(source))
    for module_name, path in module_sources:
        if not module_name:
            raise ValueError("--module name must be non-empty")
        external_groups.setdefault(module_name, []).append(str(path))
    result = list(local_files)
    for module_name, paths in external_groups.items():
        result.extend(("--module", module_name, *paths))
    return result
