#!/usr/bin/env python3
"""Check the source and ABI returns of freshly emitted AArch64 leaf functions."""

from check_lean_native_text import check_fixture


if __name__ == "__main__":
    check_fixture(
        target="aarch64",
        fixture="fixtures/proofs/aarch64-immediates.dew",
        mutation=(b"value + 4095u64", b"value + 4094u64"),
    )
