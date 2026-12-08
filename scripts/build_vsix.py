#!/usr/bin/env python3
"""Build a deterministic, self-contained Dewdrop VS Code extension (.vsix)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys
import tempfile
from xml.sax.saxutils import escape
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXT_DIR = ROOT / "editors" / "vscode"
DEFAULT_WASM_DIR = ROOT / "build" / "language-service"
DEFAULT_OUTPUT = ROOT / "build" / "dewdrop-vscode.vsix"

WASM_ARTIFACTS = (
    "dew-language.mjs",
    "dew-language.wasm",
    "dew-language.d.ts",
    "dewbug.mjs",
    "dewbug.wasm",
    "dewbug.d.ts",
    "dewdrop.wasm",
)

EXT_STATIC_FILES = (
    "README.md",
    "extension.js",
    "language-client.js",
    "language-configuration.json",
    "scripts/stage-wasm.mjs",
)

EXT_GLOB_DIRS = (
    "syntaxes",
    "snippets",
    "server",
)

CONTENT_TYPES_XML = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension=".json" ContentType="application/json"/>
  <Default Extension=".js" ContentType="application/javascript"/>
  <Default Extension=".mjs" ContentType="application/javascript"/>
  <Default Extension=".ts" ContentType="text/plain"/>
  <Default Extension=".wasm" ContentType="application/wasm"/>
  <Default Extension=".md" ContentType="text/markdown"/>
  <Default Extension=".png" ContentType="image/png"/>
  <Default Extension=".txt" ContentType="text/plain"/>
  <Default Extension=".vsixmanifest" ContentType="text/xml"/>
  <Override PartName="/extension/LICENSE" ContentType="text/plain"/>
</Types>
"""


def normalize_version(raw: str) -> str:
    ver = raw.strip()
    if ver.startswith("v") and len(ver) > 1 and ver[1].isdigit():
        ver = ver[1:]
    # VSIX Identity Version must be numeric major.minor.patch (no pre-release suffix)
    core = ver.split("-", 1)[0].split("+", 1)[0]
    parts = core.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"VSIX version must start with numeric X.Y.Z, got {raw!r}")
    return core


def build_vsix_manifest(pkg: dict) -> str:
    publisher = escape(pkg["publisher"])
    name = escape(pkg["name"])
    version = escape(pkg["version"])
    display_name = escape(pkg.get("displayName", name))
    description = escape(pkg.get("description", ""))
    vscode_engine = escape(pkg.get("engines", {}).get("vscode", "^1.90.0"))
    categories = ",".join(pkg.get("categories", []))
    icon = pkg.get("icon", "")
    repo_url = pkg.get("repository", {})
    if isinstance(repo_url, dict):
        repo_url = repo_url.get("url", "")
    repo_url = escape(str(repo_url))

    icon_tag = f"    <Icon>extension/{escape(icon)}</Icon>\n" if icon else ""
    icon_asset = (
        f'    <Asset Type="Microsoft.VisualStudio.Services.Icons.Default" Path="extension/{escape(icon)}" Addressable="true" />\n'
        if icon
        else ""
    )

    props = [
        f'      <Property Id="Microsoft.VisualStudio.Code.Engine" Value="{vscode_engine}" />',
        '      <Property Id="Microsoft.VisualStudio.Code.ExtensionDependencies" Value="" />',
        '      <Property Id="Microsoft.VisualStudio.Code.ExtensionPack" Value="" />',
        '      <Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value="ui,workspace" />',
        '      <Property Id="Microsoft.VisualStudio.Code.LocalizedLanguages" Value="" />',
    ]
    if repo_url:
        props.append(f'      <Property Id="Microsoft.VisualStudio.Services.Links.Source" Value="{repo_url}" />')
        props.append(f'      <Property Id="Microsoft.VisualStudio.Services.Links.Getstarted" Value="{repo_url}" />')
        props.append(f'      <Property Id="Microsoft.VisualStudio.Services.Links.Repository" Value="{repo_url}" />')

    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" '
        'xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">\n'
        '  <Metadata>\n'
        f'    <Identity Language="en-US" Id="{name}" Version="{version}" Publisher="{publisher}" />\n'
        f'    <DisplayName>{display_name}</DisplayName>\n'
        f'    <Description xml:space="preserve">{description}</Description>\n'
        f'    <Categories>{escape(categories)}</Categories>\n'
        + icon_tag
        + '    <Properties>\n'
        + "\n".join(props)
        + "\n"
        '    </Properties>\n'
        '  </Metadata>\n'
        '  <Installation>\n'
        '    <InstallationTarget Id="Microsoft.VisualStudio.Code" />\n'
        '  </Installation>\n'
        '  <Dependencies />\n'
        '  <Assets>\n'
        '    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true" />\n'
        '    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true" />\n'
        '    <Asset Type="Microsoft.VisualStudio.Services.Content.License" Path="extension/LICENSE" Addressable="true" />\n'
        + icon_asset
        + '  </Assets>\n'
        '</PackageManifest>\n'
    )


def ensure_wasm_artifacts(wasm_dir: Path, compiler: Path | None, validate: bool) -> None:
    missing = [name for name in WASM_ARTIFACTS if not (wasm_dir / name).is_file()]
    if not missing:
        return
    sys.path.insert(0, str(ROOT / "scripts"))
    from build_language_service import build

    build(wasm_dir / "dew-language.mjs", validate=validate, compiler=compiler)
    still_missing = [name for name in WASM_ARTIFACTS if not (wasm_dir / name).is_file()]
    if still_missing:
        raise RuntimeError(f"Missing Wasm artifacts in {wasm_dir}: {', '.join(still_missing)}")


def add_zip_bytes(zf: zipfile.ZipFile, name: str, data: bytes, mode: int = 0o644) -> None:
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | mode) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(info, data)


def build_vsix(
    output: Path,
    wasm_dir: Path,
    *,
    version: str | None = None,
    sha256: bool = False,
) -> Path:
    pkg = json.loads((EXT_DIR / "package.json").read_text(encoding="utf-8"))
    if version is not None:
        pkg["version"] = normalize_version(version)
    else:
        pkg["version"] = normalize_version(pkg["version"])

    entries: dict[str, tuple[bytes, int]] = {}
    entries["[Content_Types].xml"] = (CONTENT_TYPES_XML.encode("utf-8"), 0o644)
    entries["extension.vsixmanifest"] = (build_vsix_manifest(pkg).encode("utf-8"), 0o644)
    entries["extension/package.json"] = ((json.dumps(pkg, indent=2) + "\n").encode("utf-8"), 0o644)
    entries["extension/LICENSE"] = ((ROOT / "LICENSE").read_bytes(), 0o644)

    for rel in EXT_STATIC_FILES:
        src = EXT_DIR / rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing VS Code extension file: {src}")
        entries[f"extension/{rel}"] = (src.read_bytes(), 0o644)

    icon_rel = pkg.get("icon")
    if icon_rel:
        icon_src = EXT_DIR / icon_rel
        if not icon_src.is_file():
            raise FileNotFoundError(f"Missing VS Code extension icon: {icon_src}")
        entries[f"extension/{icon_rel}"] = (icon_src.read_bytes(), 0o644)

    for subdir in EXT_GLOB_DIRS:
        base = EXT_DIR / subdir
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(EXT_DIR).as_posix()
            # Always take the freshly staged Wasm artifacts from wasm_dir below
            if subdir == "server" and path.name in WASM_ARTIFACTS:
                continue
            entries[f"extension/{rel}"] = (path.read_bytes(), 0o644)

    for name in WASM_ARTIFACTS:
        src = wasm_dir / name
        if not src.is_file():
            raise FileNotFoundError(f"Missing Wasm artifact for VSIX: {src}")
        entries[f"extension/server/{name}"] = (src.read_bytes(), 0o644)

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dewdrop-vsix-", dir=output.parent) as tmp_str:
        pending = Path(tmp_str) / output.name
        with zipfile.ZipFile(pending, "w") as zf:
            for arcname in sorted(entries):
                data, mode = entries[arcname]
                add_zip_bytes(zf, arcname, data, mode)

        # Verify archive integrity and required VSIX members
        with zipfile.ZipFile(pending, "r") as zf:
            names = set(zf.namelist())
            required = {
                "[Content_Types].xml",
                "extension.vsixmanifest",
                "extension/package.json",
                "extension/LICENSE",
                "extension/README.md",
                "extension/extension.js",
                "extension/server/lsp.mjs",
                *(f"extension/server/{w}" for w in WASM_ARTIFACTS),
            }
            if icon_rel:
                required.add(f"extension/{icon_rel}")
            missing = sorted(required - names)
            if missing:
                raise RuntimeError(f"VSIX verification failed; missing entries: {', '.join(missing)}")
            bad = zf.testzip()
            if bad is not None:
                raise RuntimeError(f"Corrupt VSIX entry: {bad}")

        pending.replace(output)

    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    if sha256:
        output.with_name(f"{output.name}.sha256").write_text(f"{digest}  {output.name}\n", encoding="utf-8")
    print(f"Built and verified {output} ({output.stat().st_size} B, version {pkg['version']}, sha256 {digest[:16]}...)")
    return output


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT, help="Output .vsix path")
    parser.add_argument("--wasm-dir", type=Path, default=DEFAULT_WASM_DIR,
                        help="Directory containing dewdrop.wasm, dew-language.*, dewbug.*")
    parser.add_argument("--compiler", type=Path, help="Dew compiler binary if Wasm artifacts need to be built")
    parser.add_argument("--version", help="Override VSIX version (e.g. 0.1.0 or v0.1.0)")
    parser.add_argument("--sha256", action="store_true", help="Write <output>.sha256 sidecar")
    parser.add_argument("--no-validate", action="store_true", help="Skip wasm-validate when building")
    args = parser.parse_args(argv)

    wasm_dir = args.wasm_dir.resolve()
    compiler = args.compiler.resolve() if args.compiler else None
    ensure_wasm_artifacts(wasm_dir, compiler, validate=not args.no_validate)
    build_vsix(args.output.resolve(), wasm_dir, version=args.version, sha256=args.sha256)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
