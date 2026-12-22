# Security Policy

## Supported Versions

During the `0.x` series, security fixes are applied to `master` and included in the latest `v0.x` release.

| Version | Supported |
| --- | --- |
| `0.5.x` (latest `0.x`) | Yes |
| `< 0.5.0` | No |

## Scope

Security reports are welcome for any component in this repository, including:

- **Compiler (`self_host/`, `runtime/driver/`)**: memory-safety or soundness bugs where safe checked Dew code bypasses bounds, handle, arena, or type invariants without trapping, C99 frontend/preprocessor issues (`self_host/10_frontend/c_*.dew`, `tooling/common/c_pp.dew`), or `--prove` / `--prove-strict` trusted `K_CORE` kernel soundness bugs (`self_host/20_midend/proof_check.dew`, `self_host/20_midend/proof_opt_bridge.dew`).
- **Checked runtime & pure-Dew libc (`runtime/checked/`, `stdlib/libc_*.dew`)**: out-of-bounds memory access, use-after-free/stale-handle bypasses, integer overflow in allocation/length accounting, or freestanding `ds_*` header validation issues.
- **Package manager (`tooling/dewpkg/`)**: TLS/certificate validation, lockfile/checksum verification, archive extraction path traversal, or command injection.
- **Tooling & editor integration (`tooling/`, `dewbug/`, `editors/vscode/`, `packages/cli/`)**: unsafe file writes, path traversal, or malicious-workspace code execution.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Instead, report vulnerabilities privately through **GitHub Security Advisories**:

- https://github.com/jtenner/dewdrop/security/advisories/new

Please include:

1. A clear description of the issue and its security impact.
2. Minimal reproduction steps (a small `.dew` snippet, command line, target, and expected vs. observed behavior).
3. The Dewdrop version (`dew --version`) and host platform.

We aim to acknowledge new reports within 3 business days and coordinate a fix and disclosure timeline with you before publishing an advisory.
