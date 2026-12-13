# Bare-Metal Boot Shims

Canonical minimal boot and trap-entry assembly shims for Dewdrop `-Dos=none -Dprofile=kernel` builds linked with `dewlink --os none`.

## RV64 OpenSBI Boot Shim (`boot/rv64_sbi_entry.S`)

`boot/rv64_sbi_entry.S` provides the canonical S-mode entry and trap vector for RISC-V 64-bit OpenSBI payloads linked at `0x80200000` (matching both QEMU `virt` and StarFive VisionFive 2):

- **`.text.boot` entry (`_start`):** Placed at exact address `0x80200000` by `dewlink --os none --text-base 0x80200000`.
  - Masks S-mode interrupts (`csrci sstatus, 2`, `csrw sie, zero`) and zeroes `tp` (`mv tp, zero`) before binding a per-hart context.
  - Preserves OpenSBI entry arguments (`a0 = hartid`, `a1 = dtb_addr`).
  - Zeroes `[__bss_start, __bss_end)` using 8-byte stores when aligned (with a byte-loop fallback).
  - Initializes a 16-byte-aligned stack from `dewlink`'s synthesized `__stack_top`.
  - Installs direct-mode (`MODE = 0`, 4-byte aligned) `_rv64_trap_entry` into `stvec`.
  - Calls `kmain(hartid: U64, dtb_addr: U64)` and parks safely in `_rv64_halt` (`wfi` loop) if `kmain` returns.
- **Direct-mode trap vector (`_rv64_trap_entry`):** Saves all 16 caller-saved GPRs (`ra`, `t0`–`t6`, `a0`–`a7`) plus `sstatus` into a 144-byte (16-byte-aligned) stack frame, calls `k_trap_handler(scause, sepc, stval) -> U64`, writes the returned resume address into `sepc`, restores `sstatus` and all caller-saved GPRs, and executes `sret`.
- **Weak default trap handler (`k_trap_handler`):** Overridable by exporting `export fn k_trap_handler(scause: U64, sepc: U64, stval: U64) -> U64` in Dew; defaults to SBI SRST shutdown (`EID = 0x53525354`, `reset_type = 0`, `reset_reason = 1`) with legacy `EID = 0x08` and `_rv64_halt` fallback.
- **SBI ecall helper (`sbi_ecall`):** `sbi_ecall(arg0: U64, arg1: U64, arg2: U64, fid: U64, eid: U64) -> I64` invokes `ecall` with `a6 = fid`, `a7 = eid` and returns `sbiret.error` in `a0`.

## Building the Sv39 / OpenSBI "Hello Kernel" Fixture

```sh
# 1. Build the compiler and dewlink
just self-host && just dewlink

# 2. Compile the freestanding RV64 kernel + per-hart scratch runtime (-Dper_hart=tp)
build/dewdrop-dew -Dtarget=riscv64 -Dos=none -Dprofile=kernel -Dper_hart=tp \
    fixtures/kernel/rv64_sbi_hello.dew \
    runtime/foundation/per_hart_scratch.dew \
    > build/rv64_sbi_hello.o

# 3. Assemble the canonical RV64 OpenSBI boot shim
clang --target=riscv64-linux-gnu -march=rv64imafd_zicsr_zifencei -mabi=lp64d \
    -c boot/rv64_sbi_entry.S -o build/rv64_sbi_entry.o

# 4. Link a bare-metal ELF64 image at OpenSBI payload address 0x80200000
build/dewlink build/rv64_sbi_entry.o build/rv64_sbi_hello.o \
    -o build/rv64_sbi_hello.elf \
    --target riscv64 --os none --text-base 0x80200000

# 5. Emit a flat TFTP-bootable binary image (first word == _start at 0x80200000)
llvm-objcopy -O binary build/rv64_sbi_hello.elf build/rv64_sbi_hello.bin
```

## Booting Under QEMU `virt` (OpenSBI)

```sh
timeout 20s qemu-system-riscv64 \
    -machine virt \
    -nographic \
    -bios default \
    -kernel build/rv64_sbi_hello.elf
```

The kernel prints its banner, per-hart scratch check, S-mode CSR and Sv39 identity-mapped 1 GiB gigapage status, and `stvec` trap-vector self-test over OpenSBI console (DBCN `EID=0x4442434E` with legacy `EID=0x01` fallback), then exits QEMU cleanly with status `0` via SBI SRST (`EID=0x53525354`, `FID=0`).

## Booting on StarFive VisionFive 2 (U-Boot TFTP)

On StarFive VisionFive 2 (JH7110, DRAM starting at `0x40000000`), U-Boot runs in S-mode above OpenSBI (`0x40000000`) and relocates near the top of 32-bit DRAM, leaving `0x80200000` in free DRAM above OpenSBI, `$kernel_addr_r` (`0x40200000`), and `$fdt_addr_r` (`0x46000000`), and below relocated U-Boot. Serve `build/rv64_sbi_hello.bin` from a TFTP server on your LAN and run at the U-Boot prompt:

```sh
setenv ipaddr 192.168.1.50
setenv serverip 192.168.1.10
tftpboot 0x80200000 rv64_sbi_hello.bin
go 0x80200000
```

> **Note:** When launched via U-Boot `go 0x80200000`, `a0`/`a1` carry U-Boot's `argc`/`argv` rather than OpenSBI's `(hartid, dtb_addr)` pair, so `rv64_sbi_hello.dew` logs `a0`/`a1` without dereferencing `dtb_addr`. Because VisionFive 2 OpenSBI builds may not implement SBI v2.0 DBCN, `rv64_sbi_hello.dew` automatically falls back from DBCN `write_byte` (`EID=0x4442434E`, `FID=2`) to legacy SBI console putchar (`EID=0x01`).
