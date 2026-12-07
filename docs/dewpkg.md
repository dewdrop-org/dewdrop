# Installing and publishing Dew packages

`dewpkg` is the package installer for the self-hosted Linux toolchain. Linux
release archives include it beside `dew`; `dew install` forwards to the same
binary. In a checkout, `just dewpkg` builds `build/dewpkg`; `just install`
installs it. Building requires the OpenSSL development files; the binary uses
the system OpenSSL libraries and CA trust store for HTTPS. There is no Node,
Bun, Go or Python package-manager runtime. The native filesystem and process
bindings it needs are currently implemented on Linux.

## Use a dependency

Put the dependency you want to keep in your project's `dew.json`:

```json
{
  "name": "@example/app",
  "version": "1.0.0",
  "dependencies": {"@example/math": "^1.2.0"}
}
```

```sh
dewpkg install
dew test
dew build -o app
```

For local development or air-gapped installation, supply the capsules instead:

```sh
dewpkg install --offline ./math.pack/package.dpa
```

Additional `@scope/name`, `@scope/name@REQUEST`, or `.dpa` arguments are
roots for that installation. The installer does not edit `dew.json`. Supply
transitive capsules together in any order, or let the installer read the
registry. Use `--manifest` to target a different project. With no explicit
manifest it searches up from the current directory.

The installer checks the capsule SHA-256 trailer, canonical source integrity,
package identity, and dependency requests. Registry downloads are bound to the
release descriptor and the SHA-256 of the entire blob. Sources go into
`.dew/packages/<capsule-sha256>/`; `dew.lock` is replaced only after the graph
validates. Subsequent installs prefer matching locked packages. Keep `dew.lock`
in version control; the store is local to each workspace. For a package that
was never published, keep the original capsule for installing on another machine.
Concurrent installers cannot write the same project. If a process is killed,
check that it has stopped before removing its `.dew/installing` directory.

Project source discovery in `dew build`, `check`, `run`, `test` and `bench`
includes installed production `.dew` files and omits dependency `_test.dew`
files. `dewpkg sources` prints the verified dependency paths (`--null` emits
NUL-separated paths). Passing explicit source lists to the compiler or CLI
continues to mean exactly those inputs. Packages must contain source compatible
with the current Dew language; installation does not translate legacy syntax.
Existing `dew.lock` entries for native and Wasm foreign providers remain usable.

## Make and publish a package

From a library containing `dew.json` and source files:

```sh
dewpkg pack --output math.pack
dewpkg publish --dry-run --output preview.pack
```

Both commands use a new output directory and write `package.dpa` and
`INPUTS.json`. Source selection uses recursive `src/**/*.dew` if `src/`
exists, or immediate `*.dew` files otherwise. The packer compiles a private
snapshot of production sources using the self-hosted compiler's `wasm32-js`
target; it includes test sources in source integrity and in the capsule.
`DEWPKG_COMPILER` overrides the compiler executable. The interface fingerprint
for newly packed packages is the SHA-256 of the compiler's `dew.js.abi` section.

```sh
dewpkg login
dewpkg whoami
dewpkg publish
dewpkg logout
```

`--registry ORIGIN` or `DEW_REGISTRY_URL` selects the server (default:
`https://drops.dewdrop.sh`). HTTPS is required except on loopback. Installation
uses the registry's public `/api/v1/packages/.../versions` and
`/api/v1/blobs/sha256/...` endpoints; publication uses its authenticated
`/api/cli/packages` endpoint. Device credentials use the legacy
`${DEW_CONFIG_HOME:-${XDG_CONFIG_HOME:-$HOME/.config}/dew}/credentials.json`
format, keyed by origin.

The wire formats are compatible with the legacy branch's `DEWPKG1` source
capsules and version-1 materialized locks. Version requests accept exact
SemVer, `*`, `^`, and `~` under Dew's bounded-U32 and prerelease rules. A
`git+source#ref` requirement can be satisfied by a verified materialized
lock entry or a capsule with that source identity; the installer does not
run Git or package-provided install scripts.
