"""Exercise the Linux resolver inside a private loopback network and mount namespace."""

import argparse
from pathlib import Path
import platform
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time


ROOT = Path(__file__).resolve().parents[1]
A_RECORD = bytes.fromhex("c00c 0001 0001 0000003c 0004")
CNAME_RECORD = bytes.fromhex("c00c 0005 0001 0000003c 0002 c00c")
RESPONSES = (
    (b"udp.example.test", 0x8180, A_RECORD + bytes(4), 1),
    (b"tcp.example.test", 0x8380, b"", 0),
    (b"cname.example.test", 0x8180, CNAME_RECORD + A_RECORD + bytes((203, 0, 113, 7)), 2),
    (b"wrongid.example.test", 0x8180, A_RECORD + bytes((203, 0, 113, 7)), 1),
    (b"short.example.test", 0x8180, b"\xc0", 1),
    (b"nxdomain.example.test", 0x8183, b"", 0),
)
ENTER_NAMESPACE = """
ip link set lo up
mount --bind "$1" /etc/hosts
mount --bind "$2" /etc/resolv.conf
exec "$3" "$4" --serve "$5"
"""


def read_exact(connection, count):
    result = bytearray()
    while len(result) < count:
        part = connection.recv(count - len(result))
        if not part:
            raise RuntimeError("DNS TCP client closed before sending its question")
        result.extend(part)
    return result


def question_name(query):
    if len(query) < 17 or struct.unpack_from("!HHHHH", query, 2) != (0x0100, 1, 0, 0, 0):
        raise RuntimeError(f"Unexpected DNS question header {query!r}")
    at = 12
    labels = []
    while at < len(query) and query[at] != 0:
        count = query[at]
        labels.append(query[at + 1:at + 1 + count])
        at += 1 + count
    if query[at:] != b"\0\0\x01\0\x01":
        raise RuntimeError(f"Unexpected DNS question fields {query!r}")
    return b".".join(labels)


def response(query, flags, answers, count, wrong_id=False):
    identifier = bytes((query[0] ^ 1, query[1])) if wrong_id else query[:2]
    return identifier + struct.pack("!HHHHH", flags, 1, count, 0, 0) + query[12:] + answers


def reply_tcp(tcp, query):
    connection, _ = tcp.accept()
    with connection:
        connection.settimeout(5)
        count, = struct.unpack("!H", read_exact(connection, 2))
        if read_exact(connection, count) != query:
            raise RuntimeError("DNS TCP question differed from the UDP question")
        result = response(query, 0x8180, A_RECORD + bytes((198, 51, 100, 18)), 1)
        frame = struct.pack("!H", len(result)) + result
        connection.sendall(frame[:1])
        time.sleep(0.01)
        connection.sendall(frame[1:6])
        time.sleep(0.01)
        connection.sendall(frame[6:])


def run_probe(executable):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp, socket.socket() as tcp:
        udp.settimeout(5)
        tcp.settimeout(5)
        udp.bind(("127.0.0.1", 53))
        tcp.bind(("127.0.0.1", 53))
        tcp.listen(1)
        errors = []

        def serve():
            try:
                for name, flags, answers, count in RESPONSES:
                    query, address = udp.recvfrom(512)
                    actual = question_name(query)
                    if actual != name:
                        raise RuntimeError(f"Expected DNS question {name!r}, got {actual!r}")
                    udp.sendto(response(query, flags, answers, count, name.startswith(b"wrongid.")), address)
                    if flags & 0x0200:
                        reply_tcp(tcp, query)
            except (OSError, RuntimeError) as error:
                errors.append(error)

        worker = threading.Thread(target=serve, daemon=True)
        worker.start()
        result = subprocess.run((executable,), capture_output=True, timeout=15)
        worker.join(timeout=6)
        if result.returncode != 0 or result.stdout or result.stderr:
            raise RuntimeError(f"DNS fixture failed: {result!r}")
        if errors or worker.is_alive():
            raise RuntimeError(f"DNS loopback server failed: {errors!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--runtime-bootstrap", type=Path)
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--lld", default="lld")
    parser.add_argument("--serve", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.serve:
        run_probe(args.serve)
        return
    arch = platform.machine()
    if sys.platform != "linux" or arch not in ("x86_64", "aarch64"):
        parser.error("this fixture needs a supported native Linux Dew compiler")
    with tempfile.TemporaryDirectory(prefix="dewdrop-dns-") as directory:
        work = Path(directory)
        hosts = work / "hosts"
        resolv = work / "resolv.conf"
        obj = work / "probe.o"
        executable = work / "probe"
        hosts.write_text("# Only the fixture alias is present\n192.0.2.5 testalias other # ignored\n", encoding="ascii")
        resolv.write_text("search test\nnameserver invalid\nnameserver 127.0.0.1\n", encoding="ascii")
        sources = (ROOT / "fixtures/checked/net_dns.dew", ROOT / "stdlib/net.dew", ROOT / "stdlib/bytes.dew")
        compiler = args.compiler.resolve()
        with obj.open("wb") as output:
            subprocess.run((compiler, f"-Dtarget={arch}", "-Dos=linux", *sources), stdout=output, check=True)
        runtime = (("--runtime-bootstrap", args.runtime_bootstrap.resolve()) if args.runtime_bootstrap
                   else ("--runtime-dew", compiler))
        subprocess.run((sys.executable, ROOT / "scripts/link_native.py", f"linux-{arch}", obj, executable,
                        "--clang", args.clang, "--lld", args.lld, *runtime), check=True)
        subprocess.run(("unshare", "--user", "--map-root-user", "--mount", "--net", "--propagation", "private",
                        "--", "sh", "-eu", "-c", ENTER_NAMESPACE, "dewdrop-dns", hosts, resolv, sys.executable,
                        Path(__file__).resolve(), executable), timeout=25, check=True)
    print("Linux hosts lookup, UDP DNS and TCP fallback passed in a loopback-only namespace")


if __name__ == "__main__":
    main()
