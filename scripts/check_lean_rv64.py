#!/usr/bin/env python3
"""Check the source and ABI returns of freshly emitted RV64 leaf functions."""

from check_lean_native_text import check_fixture


if __name__ == "__main__":
    check_fixture(
        target="riscv64",
        fixture="fixtures/proofs/rv64-immediates.dew",
        mutation=(b"value + 2047u64", b"value + 2046u64"),
        instruction_mutation=(0x7FF28513, 0x7FE28513),  # addi a0,t0,2047 -> 2046
    )
