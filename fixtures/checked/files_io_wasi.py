"""Execute files_io_failures.dew against a controlled WASI Preview 1 host."""

import struct
import sys

import wasmtime


def check(path):
    config = wasmtime.Config()
    config.wasm_multi_memory = True
    engine = wasmtime.Engine(config)
    store = wasmtime.Store(engine)
    linker = wasmtime.Linker(engine)
    module = wasmtime.Module.from_file(engine, path)
    contents = {b"read-error": bytearray(b"ab"), b"invalid-count": bytearray()}
    descriptors = {}
    opened = []
    closed = []
    epochs = iter((999999999, 1000000000, (1 << 64) - 1, None))
    monotonic = iter((1000000010, None))

    class ExitStatus(Exception):
        pass

    def exit_command(_caller, status):
        raise ExitStatus(status)

    def put_count(caller, address, count):
        caller["memory"].write(caller, struct.pack("<I", count), address)

    def prestat(caller, fd, address):
        if fd != 4:
            return 8  # EBADF
        caller["memory"].write(caller, bytes(8), address)
        return 0

    def open_file(caller, fd, lookup, address, count, flags, rights, inheriting, fd_flags, result):
        assert (fd, lookup, inheriting, fd_flags) == (4, 1, 0, 0)
        writing = flags == 9
        assert (flags, rights) == ((9, 64) if writing else (0, 2))
        name = bytes(caller["memory"].read(caller, address, address + count))
        if writing:
            contents[name] = bytearray()
        assert name in contents
        new_fd = 8 + len(opened)
        descriptors[new_fd] = (name, writing, 0)
        opened.append(new_fd)
        put_count(caller, result, new_fd)
        return 0

    def close_file(_caller, fd):
        name, _, _ = descriptors.pop(fd)
        closed.append(fd)
        return 29 if name == b"close-error" else 0  # EIO

    def clock(caller, clock_id, precision, result):
        assert clock_id in (0, 1) and precision == 1
        stamp = next(epochs if clock_id == 0 else monotonic)
        if stamp is None:
            return 29
        caller["memory"].write(caller, struct.pack("<Q", stamp), result)
        return 0

    def transfer(caller, fd, vector, vector_count, result, writing):
        name, expected_writing, calls = descriptors[fd]
        assert vector_count == 1 and writing == expected_writing
        descriptors[fd] = (name, writing, calls + 1)
        if calls == 0:
            return 27  # EINTR
        memory = caller["memory"]
        address, count = struct.unpack("<II", memory.read(caller, vector, vector + 8))
        if writing:
            used = 0 if name == b"stalled" else min(2, count)
            contents[name].extend(memory.read(caller, address, address + used))
        else:
            if name == b"read-error" and calls > 1:
                return 29  # EIO after earlier progress
            if name == b"invalid-count":
                put_count(caller, result, count + 1)
                return 0
            start = (calls - 1) * 2
            data = contents[name][start:start + min(2, count)]
            used = len(data)
            memory.write(caller, data, address)
        put_count(caller, result, used)
        return 0

    handlers = {
        "proc_exit": exit_command,
        "fd_prestat_get": prestat,
        "path_open": open_file,
        "fd_close": close_file,
        "fd_read": lambda *args: transfer(*args, False),
        "fd_write": lambda *args: transfer(*args, True),
        "clock_time_get": clock,
    }
    assert {item.name for item in module.imports} == handlers.keys()
    installed = set()
    for item in module.imports:
        assert item.module == "wasi_snapshot_preview1"
        if item.name in installed:
            continue
        linker.define_func(item.module, item.name, item.type, handlers[item.name], access_caller=True)
        installed.add(item.name)
    command = linker.instantiate(store, module).exports(store)["_start"]
    try:
        command(store)
    except ExitStatus as status:
        assert status.args == (42,)
    else:
        raise AssertionError("expected proc_exit")
    assert len(opened) == 6 and opened == closed and not descriptors
    assert contents[b"partial"] == b"ABCDE"
    assert contents[b"close-error"] == b"ABCDE"
    assert contents[b"stalled"] == b""


if __name__ == "__main__":
    check(sys.argv[1])
