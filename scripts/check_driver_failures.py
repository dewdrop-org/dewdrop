"""Check production compiler-host I/O failure, retry, and ownership contracts."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import wasmtime


class CommandExit(Exception):
    def __init__(self, status):
        self.status = status


SOURCE = b"pub fn main() -> U32 { 42 }\n"


def verify_native(compiler):
    with tempfile.TemporaryDirectory(prefix="dewdrop-driver-") as directory:
        path = Path(directory) / "compile.dew"
        path.write_bytes(SOURCE)
        with open("/dev/full", "wb") as output:
            run = subprocess.run((compiler, path), stdout=output, capture_output=False,
                                 stderr=subprocess.PIPE, timeout=30)
        if (run.returncode, run.stderr) != (2, b"dewdrop: could not write the artifact\n"):
            raise AssertionError((run.returncode, run.stderr))
        run = subprocess.run((compiler,), input=SOURCE, capture_output=True, timeout=30)
        if (run.returncode, run.stdout, run.stderr) != (
            2, b"", b"dewdrop: expected a seekable input smaller than 4 GiB on stdin\n",
        ):
            raise AssertionError((run.returncode, run.stdout, run.stderr))


def verify_wasi(engine, module, mode):
    store = wasmtime.Store(engine)
    linker = wasmtime.Linker(engine)
    output = {1: bytearray(), 2: bytearray()}
    reads = []
    closed = []
    process_args = b"dewdrop\0probe.dew\0"

    def number(caller, position, value, width=4):
        caller["memory"].write(caller, value.to_bytes(width, "little"), position)

    def read_number(caller, position):
        return struct.unpack("<I", caller["memory"].read(caller, position, position + 4))[0]

    def args_sizes(caller, count, size):
        number(caller, count, 2)
        number(caller, size, len(process_args))
        return 0

    def args_get(caller, table, text):
        number(caller, table, text)
        number(caller, table + 4, text + 8)
        caller["memory"].write(caller, process_args, text)
        return 0

    def prestat(caller, fd, result):
        if fd == 3:
            number(caller, result, 0, 1)
            number(caller, result + 4, 1, 4)
            return 0
        return 8

    def path_open(caller, directory, lookup, path, count, flags, rights, inherit, fd_flags, result):
        assert (directory, lookup, flags, rights, inherit, fd_flags) == (3, 1, 0, 2097158, 0, 0)
        assert caller["memory"].read(caller, path, path + count) == b"probe.dew"
        number(caller, result, 4)
        return 0

    def stat(caller, fd, result):
        assert fd == 4
        caller["memory"].write(caller, b"\0" * 64, result)
        number(caller, result + 16, 4, 1)
        number(caller, result + 32, len(SOURCE), 8)
        return 0

    def pread(caller, fd, vector, count, offset, received):
        assert fd == 4 and count == 1
        reads.append(offset)
        if len(reads) == 1:
            return 27
        size = read_number(caller, vector + 4)
        part = b"" if mode == "short-read" else SOURCE[offset:offset + min(size, 3)]
        caller["memory"].write(caller, part, read_number(caller, vector))
        number(caller, received, len(part))
        return 0

    def close(_caller, fd):
        closed.append(fd)
        return 0

    def write(caller, fd, vector, count, sent):
        assert count == 1
        if mode == "output-failure" and fd == 1:
            return 28
        start = read_number(caller, vector)
        size = min(read_number(caller, vector + 4), 7)
        output[fd].extend(caller["memory"].read(caller, start, start + size))
        number(caller, sent, size)
        return 0

    def finish(_caller, status):
        raise CommandExit(status)

    handlers = {"args_sizes_get": args_sizes, "args_get": args_get, "fd_prestat_get": prestat,
                "path_open": path_open, "fd_filestat_get": stat, "fd_pread": pread, "fd_close": close,
                "fd_write": write, "proc_exit": finish}
    for binding in module.imports:
        if binding.module != "wasi_snapshot_preview1" or binding.name not in handlers:
            raise AssertionError(f"unexpected compiler import {binding.module}.{binding.name}")
        linker.define_func(binding.module, binding.name, binding.type, handlers[binding.name], access_caller=True)
    instance = linker.instantiate(store, module).exports(store)
    try:
        instance["_start"](store)
    except CommandExit as stop:
        status = stop.status
    else:
        raise AssertionError("WASI compiler did not exit")
    assert reads[:2] == [0, 0]
    if mode == "short-read":
        assert (status, output[1], output[2], closed) == (
            2, b"", b"dewdrop: could not read the input window\n", [],
        )
    elif mode == "output-failure":
        assert (status, output[1], output[2], closed) == (
            2, b"", b"dewdrop: could not write the artifact\n", [4],
        )
    else:
        assert status == 0 and output[1].startswith(b"\0asm") and not output[2] and closed == [4]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--wasi", type=Path, required=True)
    args = parser.parse_args()
    if args.native:
        if not os.path.exists("/dev/full"):
            parser.error("native output check requires /dev/full")
        verify_native(args.native.resolve())
    config = wasmtime.Config()
    config.wasm_multi_memory = True
    engine = wasmtime.Engine(config)
    module = wasmtime.Module.from_file(engine, args.wasi)
    for mode in ("success", "output-failure", "short-read"):
        verify_wasi(engine, module, mode)
    print("Compiler host verified for interrupted reads, partial transfers, short reads and output failure")


if __name__ == "__main__":
    main()
