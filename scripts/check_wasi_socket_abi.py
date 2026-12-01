"""Check Dew's WASI socket ownership and canonical ABI failure paths."""

import argparse
from collections import deque
from pathlib import Path
import struct
import tempfile

import wasmtime

from check_foundation import compile_unit
from checked_runtime import CHECKED, FOUNDATION, ROOT


class SocketHost:
    def __init__(self):
        self.events = []
        self.reads = deque()
        self.resolutions = deque()
        self.connect_fails = True
        self.connect_pending = True
        self.write_fails = False

    def bind(self, linker, module):
        handlers = {
            "create-tcp-socket": self.create,
            "instance-network": self.network,
            "start_connect_ipv4": self.start_connect,
            "[method]tcp-socket.finish-connect": self.finish_connect,
            "[method]tcp-socket.subscribe": self.subscribe_socket,
            "[method]input-stream.blocking-read": self.read,
            "[method]output-stream.blocking-write-and-flush": self.write,
            "resolve-addresses": self.resolve,
            "[method]resolve-address-stream.resolve-next-address": self.resolve_next,
            "[method]resolve-address-stream.subscribe": self.subscribe_resolver,
            "[method]pollable.block": self.record("block"),
            "[resource-drop]pollable": self.record("drop poll"),
            "[resource-drop]output-stream": self.record("drop output"),
            "[resource-drop]input-stream": self.record("drop input"),
            "[resource-drop]network": self.record("drop network"),
            "[resource-drop]tcp-socket": self.record("drop socket"),
            "[resource-drop]error": self.record("drop error"),
            "[resource-drop]resolve-address-stream": self.record("drop resolver"),
        }
        for binding in module.imports:
            linker.define_func(binding.module, binding.name, binding.type,
                               handlers.get(binding.name, self.unexpected(binding.name)),
                               access_caller=True)

    @staticmethod
    def unexpected(name):
        def fail(_, *args):
            raise AssertionError(f"unexpected host call {name}{args}")
        return fail

    def record(self, name):
        def event(_, handle):
            self.events.append((name, handle))
        return event

    @staticmethod
    def result(caller, out, *words):
        caller["memory"].write(caller, struct.pack(f"<{len(words)}I", *words), out)

    def create(self, caller, family, out):
        assert family == 0
        self.events.append("create")
        self.result(caller, out, 0, 0)  # A resource ID of zero is valid.

    def network(self, _):
        self.events.append("network")
        return 5

    def start_connect(self, caller, socket, network, port, ip, out):
        assert (socket, network, port, ip) == (0, 5, 41300, 2130706433)
        self.events.append("connect")
        self.result(caller, out, int(self.connect_fails))

    def finish_connect(self, caller, socket, out):
        assert socket == 0
        self.events.append("finish connect")
        if self.connect_pending:
            self.connect_pending = False
            self.result(caller, out, 1, 8)  # would-block
        else:
            self.result(caller, out, 0, 11, 12)

    @staticmethod
    def subscribe_socket(_, handle):
        assert handle == 0
        return 17

    def read(self, caller, stream, count, out):
        assert (stream, count) == (11, 8)
        mode = self.reads.popleft()
        if mode == "empty":
            self.result(caller, out, 0, 0, 0)
        elif mode in ("data", "wrong pointer"):
            address = caller["cabi_realloc"](caller, 0, 0, 1, 2)
            caller["memory"].write(caller, b"OK", address)
            self.result(caller, out, 0, address + int(mode == "wrong pointer"), 2)
        elif mode == "closed":
            self.result(caller, out, 1, 1)
        else:
            assert mode == "error"
            self.result(caller, out, 1, 0, 29)

    def write(self, caller, stream, address, count, out):
        assert (stream, count) == (12, 4096)
        assert caller["memory"].read(caller, address, address + 2) == b"OK"
        if self.write_fails:
            self.result(caller, out, 1, 0, 30)
        else:
            self.result(caller, out, 0)

    def resolve(self, caller, network, name, count, out):
        assert network == 5
        assert caller["memory"].read(caller, name, name + count) == b"abcdefghijklmnop\xc3\xa9.net"
        self.result(caller, out, 0, 19)

    def resolve_next(self, caller, handle, out):
        assert handle == 19
        result = self.resolutions.popleft()
        caller["memory"].write(caller, result, out)

    @staticmethod
    def subscribe_resolver(_, handle):
        assert handle == 19
        return 23


def check(raw):
    config = wasmtime.Config()
    config.wasm_multi_memory = True
    engine = wasmtime.Engine(config)
    module = wasmtime.Module.from_file(engine, raw)
    store = wasmtime.Store(engine)
    linker = wasmtime.Linker(engine)
    host = SocketHost()
    host.bind(linker, module)
    instance = linker.instantiate(store, module).exports(store)
    memory = instance["memory"]
    socket, buffer = 25000, 32768

    def call(name, *args):
        return instance[name](store, *args)

    assert call("probe_connect", socket) == 0
    assert host.events == ["create", "network", "connect", ("drop network", 5), ("drop socket", 0)]
    assert call("probe_close", socket) == 0
    host.events.clear()
    host.connect_fails = False
    assert call("probe_connect", socket) == 1
    assert host.events == ["create", "network", "connect", "finish connect", ("block", 17),
                           ("drop poll", 17), "finish connect", ("drop network", 5)]

    host.events.clear()
    host.reads.extend(("empty", "data", "wrong pointer", "closed", "error", "data"))
    assert call("probe_read", socket, buffer, 0) == 0
    for expected in (2, -1, 0, -1, 2):
        assert call("probe_read", socket, buffer, 8) == expected
    assert not host.reads
    assert host.events == [("drop error", 29)]
    assert memory.read(store, buffer, buffer + 2) == b"OK"
    assert memory.read(store, 24640, 24652) == b"\0" * 12
    try:
        call("cabi_realloc", 0, 0, 1, 1)
    except wasmtime.Trap:
        pass
    else:
        raise AssertionError("canonical realloc accepted an allocation outside a read loan")

    assert call("probe_write", socket, buffer, 4097) == 4096
    host.write_fails = True
    assert call("probe_write", socket, buffer, 4097) == -1
    assert call("probe_close", socket) == 1
    assert call("probe_close", socket) == 0
    assert host.events == [("drop error", 29), ("drop error", 30), ("drop output", 12),
                           ("drop input", 11), ("drop socket", 0)]

    host.events.clear()
    invalid = b"abcdefghijklmnop\xf4\x90\x80\x80.net"
    memory.write(store, invalid, buffer)
    assert call("probe_resolve", buffer, len(invalid)) == 0 and not host.events
    valid = b"abcdefghijklmnop\xc3\xa9.net"
    memory.write(store, valid, buffer)
    host.resolutions.extend((b"\x01\0\x08", b"\0\0\x01\0\x01", b"\0\0\x01\0\0\0\x7f\0\0\x01"))
    assert call("probe_resolve", buffer, len(valid)) == (1 << 32) | 2130706433
    assert host.events == ["network", ("block", 23), ("drop poll", 23),
                           ("drop resolver", 19), ("drop network", 5)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    compilers = parser.add_mutually_exclusive_group(required=True)
    compilers.add_argument("--bootstrap", type=Path)
    compilers.add_argument("--dew", type=Path)
    args = parser.parse_args()
    compiler = (args.bootstrap or args.dew).resolve()
    units = ("lifecycle", "numeric", "aggregates", "references", "packed_words", "roots",
             "bytes", "wasm", "net_wasi")
    sources = [FOUNDATION / "unit.dew", *(CHECKED / f"{name}.dew" for name in units),
               ROOT / "fixtures/checked/wasi-socket-abi.dew"]
    with tempfile.TemporaryDirectory(prefix="dewdrop-wasi-sockets-") as temporary:
        work = Path(temporary)
        for vectors in ("true", "false"):
            raw = work / f"abi-{vectors}.wasm"
            compile_unit(compiler, args.dew is not None,
                         ("-Dtarget=wasm32-wasi", f"-Dvectors_enabled={vectors}"), sources, raw)
            check(raw)
    print("WASI socket retries, allocation loans, EOF, and resource drops passed")


if __name__ == "__main__":
    main()
