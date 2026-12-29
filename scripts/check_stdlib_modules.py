"""Compile, link and run standard library consumers on Linux and WASI."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time

from self_host_matrix import source_files


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "stdlib"


LIBRARY_FILES = {
    "bytes": ("bytes", "buffers"),
    "checked_math": ("option", "numbers", "checked_math"),
    "codecs": ("url", "base64", "hex", "bytes"),
    "collections": ("types", "swar", "btree", "bitset", "arena", "lru", "disjoint_set", "fenwick", "trie", "fast_sort", "bloom"),
    "fs": ("files", "bytes"),
    "http": ("http", "bytes"),
    "k1_posix": ("libc_errno", "libc_malloc", "k1_posix"),
    "lean_stdlib": ("lean_core", "lean_nat", "lean_int", "lean_bitvec", "lean_list"),
    "net": ("net", "bytes"),
}


def library_sources(name):
    paths = tuple(ROOT / "stdlib" / f"{module}.dew" for module in LIBRARY_FILES.get(name, (name,)))
    if name == "hash":
        paths += (FIXTURES / "deps/hash_read.dew", FIXTURES / "deps/hash_write.dew")
    return paths


def run(argv, status=0, **kwargs):
    result = subprocess.run(argv, **kwargs)
    if result.returncode != status:
        raise RuntimeError(f"{argv} returned {result.returncode}, expected {status}")
    return result


@contextmanager
def http_server():
    responses = (
        (b"GET", b"", (b"HTTP/1.1 100 Continue\r\n\r\nHTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2\r",
                        b"\nhe\r\n3;example=yes\r\nllo\r\n0\r\nX-Trailer: value\r\n\r\n")),
        (b"POST", b"AB", (b"HTTP/1.1 201 Created\r\nContent-Length: 2\r\n\r\n", b"OK")),
        (b"HEAD", b"", (b"HTTP/1.1 200 OK\r\nContent-Length: 20\r\n\r\n",)),
        (b"GET", b"", (b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n!",)),
        (b"GET", b"", (b"HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\n?",)),
        (b"GET", b"", (b"HTTP/1.1 200 OK\r\nContent-Length: 1\r\ncontent-length: 2\r\n\r\n",)),
        (b"GET", b"", (b"HTTP/1.0 202 Accepted\r\nCONTENT-LENGTH: 02\r\ncontent-length:\t2 \t\r\n\r\nYZ",)),
        (b"GET", b"", (b"HTTP/1.1 200 OK\r\nTransfer-Encoding: ChUnKeD\r\n\r\n1\r\nx\r\n0\r\ninvalid trailer\r\n\r\n",)),
        (b"GET", b"", (b"HTTP/1.1 204 No Content\r\nContent-Length: 10\r\n\r\n",)),
        (b"GET", b"", (b"HTTP/1.1 205 Reset Content\r\nContent-Length: 10\r\n\r\n",)),
        (b"GET", b"", (b"HTTP/1.1 200\r\nContent-Length: 0\r\n\r\n",)),
    )
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(30)
        errors = []

        def serve():
            try:
                for method, expected_body, chunks in responses * 2:
                    peer, _ = listener.accept()
                    with peer, peer.makefile("rb") as incoming:
                        peer.settimeout(5)
                        if incoming.readline(8192) != method + b" /resource?q=%20 HTTP/1.1\r\n":
                            raise RuntimeError("HTTP request line differed")
                        headers = {}
                        while (line := incoming.readline(8192)) != b"\r\n":
                            name, value = line.split(b":", 1)
                            headers[name.lower()] = value.strip()
                        if headers[b"host"] != f"localhost:{listener.getsockname()[1]}".encode():
                            raise RuntimeError("HTTP Host header differed")
                        if incoming.read(int(headers[b"content-length"])) != expected_body:
                            raise RuntimeError("HTTP request body differed")
                        for chunk in chunks:
                            peer.sendall(chunk)
                            time.sleep(0.01)
            except (OSError, ValueError, KeyError, RuntimeError) as error:
                errors.append(error)

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        yield listener.getsockname()[1]
        thread.join(timeout=6)
        if thread.is_alive() or errors:
            raise RuntimeError(f"HTTP fixture server failed: {errors}")


def default_wasi_sockets_adapter():
    env_path = os.environ.get("DEW_WASI_SOCKETS_ADAPTER")
    if env_path:
        return Path(env_path)
    candidates = [
        ROOT / "build" / "wasi_snapshot_preview1.command.wasm",
        Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "dewdrop" / "wasi_snapshot_preview1.command.wasm",
        Path.home() / ".cache" / "dewdrop" / "wasi_snapshot_preview1.command.wasm",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--wasmtime", default=os.environ.get("WASMTIME", "wasmtime"))
    parser.add_argument("--wasi-sockets-adapter", type=Path, default=default_wasi_sockets_adapter())
    parser.add_argument("modules", nargs="*")
    parser.add_argument("--check-wasi-compiler", action="store_true")
    parser.add_argument("--wasi-compiler", type=Path,
                        help="reuse a prebuilt WASI compiler command module with --check-wasi-compiler")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix="dewdrop-stdlib-") as directory:
        work = Path(directory)
        names = args.modules or sorted(path.stem for path in FIXTURES.glob("*.dew"))
        network_fixtures = {"net", "http"}
        if network_fixtures.intersection(names) and args.wasi_sockets_adapter is None:
            parser.error("net and http require --wasi-sockets-adapter with the WASI Preview 1 command adapter")
        def check_module(name):
            mod_work = work / name
            mod_work.mkdir()
            networking = name in network_fixtures
            link_flags = ("--wasi-sockets-adapter", args.wasi_sockets_adapter.resolve()) if networking else ()
            wasm_flags = ("-S", "inherit-network=y", "-S", "allow-ip-name-lookup=y") if networking else ()
            status = 0 if networking else 42
            messages = []
            with http_server() if name == "http" else nullcontext() as port:
                source = FIXTURES / f"{name}.dew"
                if port is not None:
                    path = mod_work / source.name
                    path.write_text(source.read_text().replace("HTTP_TEST_PORT", str(port)))
                    source = path
                native = mod_work / name
                obj = native.with_suffix(".o")
                wasm_obj = native.with_suffix(".wasm")
                command = mod_work / f"{name}-wasi.wasm"
                for target, output in (("x86_64", obj), ("wasm32-wasi", wasm_obj)):
                    with output.open("wb") as artifact:
                        run((compiler, f"--target={target}", source, *library_sources(name)), stdout=artifact)
                from native_link import dewlink_command
                run(dewlink_command("linux-x86_64", obj, native, "--compiler", compiler))
                run((sys.executable, ROOT / "scripts/link_wasm.py", wasm_obj, command, "--runtime-dew", compiler, *link_flags))
                run((native,), status=status, cwd=mod_work, timeout=15)
                run((args.wasmtime, "run", "-W", "multi-memory=y", "-O", "memory-reservation=67108864", "-O", "memory-guard-size=0", "--dir=.", *wasm_flags, command), status=status, cwd=mod_work, timeout=15)
                messages.append(f"{name}: passed on Linux x86-64 and WASI")
                if name == "option":
                    opt_test_sources = (
                        FIXTURES / "tests/option_test.dew",
                        *library_sources("option"),
                    )
                    opt_trap_sources = (
                        FIXTURES / "deps/option_traps.dew",
                        *library_sources("option"),
                    )

                    def run_opt_unit_suite(target_flags, expected_summary):
                        res = subprocess.run(
                            (compiler, "test", *target_flags, *opt_test_sources),
                            cwd=ROOT,
                            capture_output=True,
                            timeout=30,
                        )
                        lines = res.stdout.decode("utf-8", errors="replace").splitlines()
                        if res.returncode != 0 or not lines or lines[-1] != expected_summary:
                            raise RuntimeError(
                                f"option unit suite failed for {target_flags or ('native',)}: "
                                f"rc={res.returncode} stdout={lines!r} stderr={res.stderr!r}"
                            )

                    def run_opt_trap_suite(target_flags):
                        res = subprocess.run(
                            (compiler, "test", *target_flags, *opt_trap_sources),
                            cwd=ROOT,
                            capture_output=True,
                            timeout=30,
                        )
                        lines = res.stdout.decode("utf-8", errors="replace").splitlines()
                        if res.returncode != 1 or not lines or lines[-1] != "0 passed, 2 failed":
                            raise RuntimeError(
                                f"option trap suite failed for {target_flags or ('native',)}: "
                                f"rc={res.returncode} stdout={lines!r} stderr={res.stderr!r}"
                            )
                        if b"trap: assertion failed" not in res.stderr:
                            raise RuntimeError(f"option trap suite did not emit assertion trap: {res.stderr!r}")

                    with ThreadPoolExecutor(max_workers=2) as opt_pool:
                        opt_futures = [
                            opt_pool.submit(run_opt_unit_suite, (), "4 passed, 0 failed"),
                            opt_pool.submit(run_opt_unit_suite, ("--target=wasm32-wasi",), "3 passed, 0 failed"),
                            opt_pool.submit(run_opt_trap_suite, ()),
                            opt_pool.submit(run_opt_trap_suite, ("--target=wasm32-wasi",)),
                        ]
                        for fut in opt_futures:
                            fut.result()
                    messages.append("option: unit tests (native fn_ptr + WASI) and 2/2 unwrap(None) traps verified")
                if name == "collections":
                    trap_sources = (
                        FIXTURES / "deps/collections_traps.dew",
                        *library_sources("collections"),
                        ROOT / "stdlib/hash.dew",
                        ROOT / "stdlib/deque.dew",
                        ROOT / "stdlib/heap.dew",
                    )

                    def run_trap_suite(target_flags):
                        res = subprocess.run(
                            (compiler, "test", *target_flags, *trap_sources),
                            cwd=ROOT,
                            capture_output=True,
                            timeout=30,
                        )
                        lines = res.stdout.decode("utf-8", errors="replace").splitlines()
                        if res.returncode != 1 or not lines or lines[-1] != "0 passed, 19 failed":
                            raise RuntimeError(
                                f"collections trap suite failed for {target_flags or ('native',)}: "
                                f"rc={res.returncode} stdout={lines!r} stderr={res.stderr!r}"
                            )
                        if b"trap: array index out of bounds" not in res.stderr:
                            raise RuntimeError(f"collections trap suite did not emit bounds trap: {res.stderr!r}")

                    with ThreadPoolExecutor(max_workers=2) as trap_pool:
                        trap_futures = [trap_pool.submit(run_trap_suite, tf) for tf in ((), ("--target=wasm32-wasi",))]
                        for fut in trap_futures:
                            fut.result()
                    messages.append("collections: 19/19 collection bounds trap tests verified on Linux x86-64 and WASI")
            return messages

        workers = min(len(names), max(1, os.cpu_count() or 4))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [(name, pool.submit(check_module, name)) for name in names]
            for _, future in futures:
                for line in future.result():
                    print(line, flush=True)

        if args.check_wasi_compiler:
            if args.wasi_compiler is not None:
                linked = args.wasi_compiler.resolve(strict=True)
            else:
                artifact = work / "compiler.wasm"
                linked = work / "compiler-command.wasm"
                with artifact.open("wb") as output:
                    run((compiler, "--target=wasm32-wasi", *source_files(executable=True)), stdout=output)
                run((sys.executable, ROOT / "scripts/link_wasm.py", artifact, linked, "--compiler-host", "--runtime-dew", compiler))
            paths = (FIXTURES / "hash.dew", *library_sources("hash"))
            expected = run((compiler, "--target=wasm32-wasi", *paths), capture_output=True).stdout
            relative = tuple(path.relative_to(ROOT) for path in paths)
            actual = run((args.wasmtime, "run", "-W", "multi-memory=y", "--dir=.", linked, *relative),
                         cwd=ROOT, capture_output=True, timeout=15).stdout
            if actual != expected:
                raise RuntimeError("WASI-hosted compiler produced a different hash consumer")
            print("hash: native- and WASI-hosted compilers produced identical artifacts", flush=True)


if __name__ == "__main__":
    main()
