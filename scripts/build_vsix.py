#!/usr/bin/env python3
"""Build a deterministic, self-contained Dewdrop VS Code extension (.vsix)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import stat
import subprocess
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
    "dewdrop.wasm",
)

EXT_STATIC_FILES = (
    "README.md",
    "extension.js",
    "language-client.js",
    "language-configuration.json",
)

EXT_GLOB_DIRS = (
    "syntaxes",
    "snippets",
    "server",
)

CONTENT_TYPE_BY_EXT: dict[str, str] = {
    ".dew": "text/plain",
    ".json": "application/json",
    ".js": "application/javascript",
    ".mjs": "application/javascript",
    ".mts": "text/plain",
    ".ts": "text/plain",
    ".wasm": "application/wasm",
    ".md": "text/markdown",
    ".png": "image/png",
    ".txt": "text/plain",
    ".vsixmanifest": "text/xml",
}


def build_content_types_xml(arcnames: list[str]) -> str:
    exts: set[str] = {".vsixmanifest"}
    overrides: list[str] = []
    for name in sorted(arcnames):
        if name == "[Content_Types].xml":
            continue
        suffix = Path(name).suffix.lower()
        if suffix:
            if suffix not in CONTENT_TYPE_BY_EXT:
                raise ValueError(f"Unmapped VSIX content-type extension {suffix!r} for {name}")
            exts.add(suffix)
        else:
            overrides.append(f'  <Override PartName="/{escape(name)}" ContentType="text/plain"/>')
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        *(f'  <Default Extension="{ext}" ContentType="{CONTENT_TYPE_BY_EXT[ext]}"/>' for ext in sorted(exts)),
        *overrides,
        "</Types>",
        "",
    ]
    return "\n".join(lines)


def build_vsix_tags(pkg: dict) -> str:
    tags: list[str] = []
    seen: set[str] = set()

    def add(tag: str) -> None:
        cleaned = tag.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            tags.append(cleaned)

    for kw in pkg.get("keywords", []):
        add(str(kw))
    contributes = pkg.get("contributes", {})
    if contributes.get("snippets"):
        add("snippet")
    if contributes.get("debuggers"):
        add("debuggers")
    for lang in contributes.get("languages", []):
        if lang.get("id"):
            add(str(lang["id"]))
        for alias in lang.get("aliases", []):
            add(str(alias))
        for ext in lang.get("extensions", []):
            ext_clean = str(ext).lstrip(".")
            if ext_clean:
                add(f"__ext_{ext_clean}")
    return ",".join(tags)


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
    tags = build_vsix_tags(pkg)
    icon = pkg.get("icon", "")
    repo_url = pkg.get("repository", {})
    if isinstance(repo_url, dict):
        repo_url = repo_url.get("url", "")
    repo_url = escape(str(repo_url))
    bugs_url = pkg.get("bugs", {})
    if isinstance(bugs_url, dict):
        bugs_url = bugs_url.get("url", "")
    bugs_url = escape(str(bugs_url))
    homepage_url = escape(str(pkg.get("homepage", "")))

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
        '      <Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value="workspace" />',
        '      <Property Id="Microsoft.VisualStudio.Code.LocalizedLanguages" Value="" />',
        '      <Property Id="Microsoft.VisualStudio.Code.EnabledApiProposals" Value="" />',
        '      <Property Id="Microsoft.VisualStudio.Code.ExecutesCode" Value="true" />',
    ]
    if repo_url:
        props.append(f'      <Property Id="Microsoft.VisualStudio.Services.Links.Source" Value="{repo_url}" />')
        props.append(f'      <Property Id="Microsoft.VisualStudio.Services.Links.Getstarted" Value="{repo_url}" />')
        if "github.com" in repo_url.lower():
            props.append(f'      <Property Id="Microsoft.VisualStudio.Services.Links.GitHub" Value="{repo_url}" />')
        else:
            props.append(f'      <Property Id="Microsoft.VisualStudio.Services.Links.Repository" Value="{repo_url}" />')
    if bugs_url:
        props.append(f'      <Property Id="Microsoft.VisualStudio.Services.Links.Support" Value="{bugs_url}" />')
    if homepage_url:
        props.append(f'      <Property Id="Microsoft.VisualStudio.Services.Links.Learn" Value="{homepage_url}" />')
    props.append('      <Property Id="Microsoft.VisualStudio.Services.GitHubFlavoredMarkdown" Value="true" />')
    props.append('      <Property Id="Microsoft.VisualStudio.Services.Content.Pricing" Value="Free" />')

    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" '
        'xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">\n'
        '  <Metadata>\n'
        f'    <Identity Language="en-US" Id="{name}" Version="{version}" Publisher="{publisher}" />\n'
        f'    <DisplayName>{display_name}</DisplayName>\n'
        f'    <Description xml:space="preserve">{description}</Description>\n'
        f'    <Tags>{escape(tags)}</Tags>\n'
        f'    <Categories>{escape(categories)}</Categories>\n'
        '    <GalleryFlags>Public</GalleryFlags>\n'
        '    <Properties>\n'
        + "\n".join(props)
        + "\n"
        '    </Properties>\n'
        '    <License>extension/LICENSE.txt</License>\n'
        + icon_tag
        + '  </Metadata>\n'
        '  <Installation>\n'
        '    <InstallationTarget Id="Microsoft.VisualStudio.Code" />\n'
        '  </Installation>\n'
        '  <Dependencies />\n'
        '  <Assets>\n'
        '    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true" />\n'
        '    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true" />\n'
        '    <Asset Type="Microsoft.VisualStudio.Services.Content.License" Path="extension/LICENSE.txt" Addressable="true" />\n'
        + icon_asset
        + '  </Assets>\n'
        '</PackageManifest>\n'
    )


def ensure_wasm_artifacts(wasm_dir: Path, compiler: Path | None, validate: bool) -> None:
    missing = [name for name in WASM_ARTIFACTS if not (wasm_dir / name).is_file()]
    if not missing:
        return
    del compiler
    dew_cli = ROOT / "build" / "dew"
    cmd = [
        str(dew_cli), "run",
        "@scripts/dew/std_deps.rsp", "scripts/dew/build_language_service.dew",
        "--", "-o", str(wasm_dir / "dew-language.mjs"),
    ]
    if not validate:
        cmd.append("--no-validate")
    subprocess.run(cmd, cwd=ROOT, check=True)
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
    entries["extension.vsixmanifest"] = (build_vsix_manifest(pkg).encode("utf-8"), 0o644)
    entries["extension/package.json"] = ((json.dumps(pkg, indent=2) + "\n").encode("utf-8"), 0o644)
    entries["extension/LICENSE.txt"] = ((ROOT / "LICENSE").read_bytes(), 0o644)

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

    stdlib_dir = ROOT / "stdlib"
    for path in sorted(stdlib_dir.glob("*.dew")):
        entries[f"extension/stdlib/{path.name}"] = (path.read_bytes(), 0o644)
    stdlib_manifest = stdlib_dir / "manifest.json"
    if not stdlib_manifest.is_file():
        raise FileNotFoundError(f"Missing stdlib manifest for VSIX: {stdlib_manifest}")
    entries["extension/stdlib/manifest.json"] = (stdlib_manifest.read_bytes(), 0o644)

    entries["[Content_Types].xml"] = (build_content_types_xml(list(entries)).encode("utf-8"), 0o644)

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dewdrop-vsix-", dir=output.parent) as tmp_str:
        pending = Path(tmp_str) / output.name
        with zipfile.ZipFile(pending, "w") as zf:
            for arcname in sorted(entries):
                data, mode = entries[arcname]
                add_zip_bytes(zf, arcname, data, mode)

        # Verify archive integrity, manifest visibility, and required VSIX members
        with zipfile.ZipFile(pending, "r") as zf:
            names = set(zf.namelist())
            required = {
                "[Content_Types].xml",
                "extension.vsixmanifest",
                "extension/package.json",
                "extension/LICENSE.txt",
                "extension/README.md",
                "extension/extension.js",
                "extension/server/lsp.mjs",
                "extension/server/dew-metadata.mjs",
                "extension/server/stdlib-resolve.mjs",
                "extension/stdlib/manifest.json",
                "extension/stdlib/io.dew",
                *(f"extension/server/{w}" for w in WASM_ARTIFACTS),
            }
            if icon_rel:
                required.add(f"extension/{icon_rel}")
            missing = sorted(required - names)
            if missing:
                raise RuntimeError(f"VSIX verification failed; missing entries: {', '.join(missing)}")
            manifest_xml = zf.read("extension.vsixmanifest").decode("utf-8")
            if "<GalleryFlags>Public</GalleryFlags>" not in manifest_xml:
                raise RuntimeError("VSIX verification failed: missing <GalleryFlags>Public</GalleryFlags>")
            content_types_xml = zf.read("[Content_Types].xml").decode("utf-8")
            for arcname in sorted(names):
                if arcname == "[Content_Types].xml":
                    continue
                suffix = Path(arcname).suffix.lower()
                if suffix and f'Extension="{suffix}"' not in content_types_xml:
                    raise RuntimeError(f"VSIX verification failed: {suffix} missing from [Content_Types].xml")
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
                        help="Directory containing dewdrop.wasm and dew-language.*")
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
