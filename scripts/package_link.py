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


def package_lock(explicit):
    if explicit is not None:
        lock = explicit.absolute()
    else:
        cwd = Path.cwd()
        for root in (cwd, *cwd.parents):
            lock = root / "dew.lock"
            if lock.is_file():
                break
            if (root / "dew.json").is_file():
                return {}
        else:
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
        package = root / location
        directory = (package.parent if package.name == "dew.json" else package).resolve()
        if not package.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"{lock}: package {name} escapes the project")
        packages[name] = (version, directory)
    return packages


def package_artifact(packages, name, target):
    version, directory = packages[name]
    manifest = directory / "dew.json"
    if not manifest.resolve().is_relative_to(directory):
        raise ValueError(f"manifest for {name} escapes {directory}")
    identity = read_json(manifest)
    if not isinstance(identity, dict) or identity.get("name") != name or identity.get("version") != version:
        raise ValueError(f"{manifest}: expected locked package {name} at version {version}")
    suffixes = ("wasm",) if target == "wasm32" else ("a", "o")
    candidates = [directory / "lib" / f"{target}.{suffix}" for suffix in suffixes]
    for candidate in candidates:
        if candidate.is_file():
            resolved = candidate.resolve()
            if not resolved.is_relative_to(directory):
                raise ValueError(f"provider artifact for {name} escapes {directory}")
            return resolved
    raise ValueError(f"package {name} has no provider for {target}; expected {' or '.join(map(str, candidates))}")
