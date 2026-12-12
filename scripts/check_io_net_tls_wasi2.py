"""End-to-end verification for Zig-style streams, sync FS, TCP/UDP sockets, WASI 0.2, and host TLS."""

from contextlib import contextmanager
from http.client import parse_headers
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import threading

from native_link import check_freestanding


ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "build" / "dewdrop-dew"


def run(argv, status=0, **kwargs):
    result = subprocess.run(argv, **kwargs)
    if result.returncode != status:
        raise RuntimeError(f"{argv} returned {result.returncode}, expected {status}")
    return result


@contextmanager
def tls_server(work: Path):
    cert = work / "test_ca.pem"
    key = work / "test_key.pem"
    run((
        "openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
        "-keyout", key, "-out", cert, "-days", "1", "-nodes",
        "-subj", "/CN=127.0.0.1",
        "-addext", "subjectAltName=IP:127.0.0.1,DNS:localhost",
    ), capture_output=True)

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=str(cert), keyfile=str(key))
    ctx.set_alpn_protocols(["http/1.1"])

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw_listener:
        raw_listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        raw_listener.bind(("127.0.0.1", 0))
        raw_listener.listen(8)
        raw_listener.settimeout(0.25)
        port = raw_listener.getsockname()[1]
        errors = []
        stop = threading.Event()

        def serve():
            while not stop.is_set():
                try:
                    peer, _ = raw_listener.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                with peer:
                    peer.settimeout(5)
                    try:
                        with ctx.wrap_socket(peer, server_side=True) as tls_peer:
                            with tls_peer.makefile("rb") as request:
                                data = request.readline(8192)
                                headers = parse_headers(request)
                                payload = request.read(int(headers.get("Content-Length", "0")))
                            if data == b"HEAD /hello HTTP/1.1\r\n":
                                resp = b"HTTP/1.1 200 OK\r\nContent-Length: 12345\r\n\r\n"
                            elif data.endswith(b" /echo?test=1 HTTP/1.1\r\n"):
                                if (headers.get("Authorization") != "Bearer fixture"
                                        or headers.get("Content-Type") != "application/octet-stream"
                                        or headers.get("Host") != f"localhost:{port}"):
                                    resp = b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\n\r\n"
                                else:
                                    body = data.split(b" ", 1)[0] + payload
                                    resp = f"HTTP/1.1 201 Created\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body
                            elif b"GET /chunked" in data:
                                resp = (
                                    b"HTTP/1.1 200 OK\r\n"
                                    b"Transfer-Encoding: chunked\r\n"
                                    b"Connection: close\r\n\r\n"
                                    b"6;ext=1\r\nhello-\r\n"
                                    b"8\r\nchunked!\r\n"
                                    b"0\r\nX-Trailer: ok\r\n\r\n"
                                )
                            elif b"GET /truncated" in data:
                                resp = (
                                    b"HTTP/1.1 200 OK\r\n"
                                    b"Content-Length: 20\r\n"
                                    b"Connection: close\r\n\r\n"
                                    b"short"
                                )
                            elif b"GET /bad-status" in data:
                                resp = b"HTTP/xxx 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
                            elif b"GET /conflicting-framing" in data:
                                resp = (
                                    b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n"
                                    b"Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n"
                                    b"1\r\nx\r\n0\r\n\r\n"
                                )
                            elif b"GET /invalid-transfer-coding" in data:
                                resp = (
                                    b"HTTP/1.1 200 OK\r\nTransfer-Encoding: xchunked\r\n"
                                    b"Connection: close\r\n\r\n1\r\nx\r\n0\r\n\r\n"
                                )
                            elif b"GET /interim" in data:
                                resp = (
                                    b"HTTP/1.1 103 Early Hints\r\nLink: </style.css>; rel=preload\r\n\r\n"
                                    b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\nConnection: close\r\n\r\nfinal"
                                )
                            elif b"GET /redir-query" in data:
                                resp = (
                                    b"HTTP/1.1 302 Found\r\n"
                                    + f"Location: https://localhost:{port}?q=1#frag\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".encode()
                                )
                            elif data == b"GET /?q=1 HTTP/1.1\r\n":
                                body = b"query-ok"
                                resp = (
                                    b"HTTP/1.1 200 OK\r\n"
                                    + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode()
                                    + body
                                )
                            elif b"GET /hello" in data:
                                body = b"hello-over-tls"
                                resp = (
                                    b"HTTP/1.1 200 OK\r\n"
                                    + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode()
                                    + body
                                )
                            else:
                                body = b"ok-stream"
                                resp = (
                                    b"HTTP/1.1 200 OK\r\n"
                                    + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode()
                                    + body
                                )
                            tls_peer.sendall(resp)
                    except ssl.SSLError:
                        # Expected when the client rejects the untrusted self-signed cert.
                        pass
                    except OSError as exc:
                        errors.append(exc)

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        try:
            yield port
        finally:
            stop.set()
            thread.join(timeout=5)
            if errors:
                raise RuntimeError(f"TLS server errors: {errors}")


def main():
    # 1. Zig-style streams + sync FS on Linux x86-64, WASI Preview 1, and pure WASI 0.2
    io_fs = (
        str(ROOT / "fixtures/stdlib/tests/io_fs_test.dew"),
        str(ROOT / "stdlib/types.dew"),
        str(ROOT / "stdlib/bytes.dew"),
        str(ROOT / "stdlib/io.dew"),
        str(ROOT / "stdlib/fs.dew"),
    )
    for flags in ((), ("-Dtarget=wasm32-wasi",), ("-Dtarget=wasm32-wasip2",)):
        run((sys.executable, str(ROOT / "dew"), "test", *flags, *io_fs), cwd=ROOT)
    print("io + fs tests passed on Linux x86-64, WASI Preview 1, and WASI 0.2", flush=True)

    # 2. IPv4/IPv6 TCP + UDP sockets on Linux x86-64 and pure WASI 0.2
    sockets_suite = (
        str(ROOT / "fixtures/stdlib/tests/sockets_test.dew"),
        str(ROOT / "stdlib/types.dew"),
        str(ROOT / "stdlib/bytes.dew"),
        str(ROOT / "stdlib/io.dew"),
        str(ROOT / "stdlib/sockets.dew"),
    )
    for flags in ((), ("-Dtarget=wasm32-wasip2",)):
        run((sys.executable, str(ROOT / "dew"), "test", *flags, *sockets_suite), cwd=ROOT)
    print("IPv4/IPv6 TCP + UDP socket tests passed on Linux x86-64 and WASI 0.2", flush=True)

    # 3. Verify non-TLS Linux binary stays 100% static and zero-libc
    with tempfile.TemporaryDirectory(prefix="dewdrop-tls-") as directory:
        work = Path(directory)
        probe_src = work / "static_probe.dew"
        probe_src.write_text("pub fn main() -> I32 { 42 }\n")
        probe_obj = work / "static_probe.o"
        probe_bin = work / "static_probe"
        with probe_obj.open("wb") as out:
            run((str(COMPILER), "-Dtarget=x86_64", str(probe_src)), stdout=out)
        run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64", str(probe_obj), str(probe_bin)))
        elf_headers = run(("readelf", "-lW", str(probe_bin)), capture_output=True).stdout
        symbols = run(("readelf", "-sW", str(probe_bin)), capture_output=True).stdout
        check_freestanding(elf_headers, symbols)
        run((str(probe_bin),), status=42)
        print("non-TLS Linux binary verified 100% static and zero-libc", flush=True)

        # 4. Linux statx must expose data modification time, not attribute change time.
        mtime_input = work / "mtime-input"
        mtime_input.touch()
        os.utime(mtime_input, ns=(946684800123456789, 946684800123456789))
        expected_mtime = mtime_input.stat().st_mtime_ns
        mtime_src = work / "mtime_probe.dew"
        mtime_src.write_text(
            "pub fn main() -> U32 {\n"
            "    match fs_stat(\"mtime-input\") {\n"
            f"        Ok(st) => if st.mtime_ns == {expected_mtime}u64 {{ 42u32 }} else {{ 1u32 }}\n"
            "        Err(_) => 2u32\n"
            "    }\n"
            "}\n"
        )
        mtime_obj = work / "mtime-probe.o"
        mtime_bin = work / "mtime-probe"
        with mtime_obj.open("wb") as out:
            run((
                str(COMPILER), "-Dtarget=x86_64", str(mtime_src),
                str(ROOT / "stdlib/types.dew"),
                str(ROOT / "stdlib/bytes.dew"),
                str(ROOT / "stdlib/io.dew"),
                str(ROOT / "stdlib/fs.dew"),
            ), stdout=out)
        run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64",
             str(mtime_obj), str(mtime_bin)), cwd=ROOT)
        run((str(mtime_bin),), status=42, cwd=work)
        print("Linux statx modification-time mapping passed", flush=True)

        # 4b. Audit #23: fs_remove_all must unlink directory symlinks and dangling symlinks without following targets.
        sym_target = work / "sym-target-dir"
        sym_target.mkdir()
        sentinel = sym_target / "keep.txt"
        sentinel.write_text("intact")
        dir_link = work / "dir-link"
        dir_link.symlink_to(sym_target)
        dangling_link = work / "dangling-link"
        dangling_link.symlink_to(work / "nonexistent-target")
        sym_src = work / "symlink_remove_probe.dew"
        sym_src.write_text(
            "pub fn main() -> U32 {\n"
            "    if !(fs_remove_all(\"dir-link\") is Result::Ok(_)) { return 1u32; }\n"
            "    if !(fs_remove_all(\"dangling-link\") is Result::Ok(_)) { return 2u32; }\n"
            "    42u32\n"
            "}\n"
        )
        sym_obj = work / "symlink-remove.o"
        sym_bin = work / "symlink-remove"
        with sym_obj.open("wb") as out:
            run((
                str(COMPILER), "-Dtarget=x86_64", str(sym_src),
                str(ROOT / "stdlib/types.dew"),
                str(ROOT / "stdlib/bytes.dew"),
                str(ROOT / "stdlib/io.dew"),
                str(ROOT / "stdlib/fs.dew"),
            ), stdout=out)
        run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64",
             str(sym_obj), str(sym_bin)), cwd=ROOT)
        run((str(sym_bin),), status=42, cwd=work)
        if dir_link.is_symlink() or dir_link.exists():
            raise AssertionError("fs_remove_all left dir-link behind")
        if dangling_link.is_symlink() or dangling_link.exists():
            raise AssertionError("fs_remove_all left dangling-link behind")
        if not sentinel.is_file() or sentinel.read_text() != "intact":
            raise AssertionError("fs_remove_all followed dir-link and damaged target directory")
        print("fs_remove_all directory-symlink and dangling-symlink safety check passed", flush=True)

        # 5. Real end-to-end host TLS 1.3 + X.509 CA verification + ALPN + streaming HTTPS
        with tls_server(work) as port:
            tls_src = work / "tls_https.dew"
            tls_src.write_text(
                (ROOT / "fixtures/stdlib/tests/tls_https.dew").read_text().replace("TLS_TEST_PORT", str(port))
            )
            tls_obj = work / "tls_https.o"
            tls_bin = work / "tls_https"
            with tls_obj.open("wb") as out:
                run((
                    str(COMPILER), "-Dtarget=x86_64", str(tls_src),
                    str(ROOT / "stdlib/types.dew"),
                    str(ROOT / "stdlib/bytes.dew"),
                    str(ROOT / "stdlib/io.dew"),
                    str(ROOT / "stdlib/fs.dew"),
                    str(ROOT / "stdlib/tls.dew"),
                ), stdout=out)
            run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64", str(tls_obj), str(tls_bin)))
            run((str(tls_bin),), status=42, cwd=work, timeout=15)
            print("Linux host OpenSSL TLS 1.3 (cert verify reject + custom CA + ALPN + streaming HTTPS) passed!", flush=True)


if __name__ == "__main__":
    main()
