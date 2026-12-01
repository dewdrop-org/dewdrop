"""Check stock LLDB detach against a C control with two blocking host calls."""

import argparse
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
import tempfile
from threading import Thread

from check_debug_probe import TIMEOUT, expect, run
from check_dew_debugger import wait_marker
from link_checked_desktop import macos_sdk, sign_macos_debug_target


SOURCE = """
#include <errno.h>
#include <unistd.h>

static int wait_for_input(void) {
    char input;
    ssize_t count;
    if (write(1, "R", 1) != 1) return 0;
    do { count = read(0, &input, 1); } while (count < 0 && errno == EINTR);
    return count == 1 && input == 'x';
}

__attribute__((noinline)) int source_stop(void) {
    return wait_for_input() ? 42 : 2;
}

int main(void) {
    return wait_for_input() ? source_stop() : 1;
}
"""


def release(target):
    target.stdin.write(b"x")
    target.stdin.flush()


def detach(lldb, program, packets, breakpoint):
    child = (program,)
    if sys.platform == "linux":
        grant = ("import ctypes,os,sys; ctypes.CDLL(None).prctl(0x59616d61, ctypes.c_ulong(-1),0,0,0); "
                 "os.execv(sys.argv[1],[sys.argv[1]])")
        child = (sys.executable, "-c", grant, program)
    with subprocess.Popen(child, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as target:
        try:
            wait_marker(target)
            commands = [f'log enable -f "{packets}" gdb-remote packets', f"process attach --pid {target.pid}"]
            if breakpoint:
                commands.extend(("breakpoint set --name source_stop", "continue"))
            commands.append("process detach")
            flags = [part for command in commands for part in ("-o", command)]
            with subprocess.Popen((lldb, "--batch", "--no-lldbinit", program, *flags),
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as engine:
                lines = []
                resumed = Queue(maxsize=1)

                def read_output():
                    for line in engine.stdout:
                        lines.append(line)
                        if line.strip() == "(lldb) continue":
                            resumed.put(True)

                reader = Thread(target=read_output, daemon=True)
                reader.start()
                try:
                    if breakpoint:
                        resumed.get(timeout=TIMEOUT)
                        release(target)
                    expect(engine.wait(timeout=TIMEOUT), 0)
                    reader.join(TIMEOUT)
                    output = "".join(lines)
                    if breakpoint and "stop reason = breakpoint" not in output:
                        raise AssertionError(output)
                    if not breakpoint:
                        release(target)
                    wait_marker(target)
                    expect(target.poll(), None)
                    release(target)
                    expect(target.wait(timeout=TIMEOUT), 42)
                except (AssertionError, Empty, OSError, TimeoutError, subprocess.TimeoutExpired):
                    print("".join(lines), end="", flush=True)
                    if packets.is_file():
                        print("\n".join(packets.read_text(errors="replace").splitlines()[-80:]))
                    if target.poll() is None:
                        subprocess.run(("ps", "-p", str(target.pid), "-o", "state=,command="), timeout=5)
                    raise
                finally:
                    if engine.poll() is None:
                        engine.kill()
        finally:
            if target.poll() is None:
                target.kill()
    print(f"Stock LLDB detached at {'the breakpoint' if breakpoint else 'attach entry'} and the target exited with 42")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--clang", default="clang")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dew-detach-control-") as temporary:
        work = Path(temporary).resolve()
        source = work / "control.c"
        source.write_text(SOURCE, encoding="ascii")
        program = work / "control"
        sdk = ("-isysroot", macos_sdk(None)) if sys.platform == "darwin" else ()
        run(args.clang, *sdk, "-g", "-O0", source, "-o", program)
        if sys.platform == "darwin":
            sign_macos_debug_target(program, work)
        detach(args.lldb, program, work / "entry.log", breakpoint=False)
        detach(args.lldb, program, work / "breakpoint.log", breakpoint=True)


if __name__ == "__main__":
    main()
