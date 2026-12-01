"""Exercise Dew test declarations and the test runner."""

from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "build" / "dewdrop-dew"
BOOTSTRAP = ROOT / "build" / "dewdrop"
RUNNER = ROOT / "scripts" / "test_dew.py"

APP = b"""pub fn main() -> U32 { 42 }
pub fn run(mode: U32) -> U32 { mode + 1 }
fn twice(value: U32) -> U32 { value * 2 }
"""


def check(work):
    app = work / "app.dew"
    app.write_bytes(APP)
    first = work / "app with tests.dew"
    first.write_bytes(APP + br'''
test "twice \x22n\x22" {
    let items: Array<U32> = [twice(21)]
    assert(items[0] == 42)
}
test "traps" { assert(false) }
#feature(extra == "yes")
test "feature guard" { assert(twice(5) == 10) }
#feature(extra == "no")
test "inactive" { missing_function() }
''')
    second = work / "more.dew"
    second.write_text('test "twice \\"n\\"" { assert(twice(3) == 6); return; }\n'
                      'test "unicode: é" { assert(main() == 42 && run(1) == 2) }\n', encoding="utf-8")
    bad = work / "bad.dew"
    bad.write_text('test "bad body" { missing_function() }\n', encoding="ascii")
    malformed = work / "malformed.dew"
    malformed.write_bytes(br'test "bad \q" {}')

    for target in ("x86_64", "wasm32-wasi"):
        flag = f"-Dtarget={target}"
        regular = subprocess.check_output((COMPILER, flag, app))
        assert subprocess.check_output((COMPILER, flag, first, second, bad)) == regular
        command = (sys.executable, RUNNER, flag, "-Dextra=yes")
        result = subprocess.run((*command, first, second), capture_output=True)
        assert result.returncode == 1, result
        assert result.stdout.decode().splitlines() == [
            'test \'twice "n"\' ... ok',
            "test 'traps' ... FAILED",
            "test 'feature guard' ... ok",
            'test \'twice "n"\' ... ok',
            "test 'unicode: é' ... ok",
            "4 passed, 1 failed",
        ], result
        assert b"assertion failed" in result.stderr, result

        result = subprocess.run((*command, app, second), capture_output=True)
        assert (result.returncode, result.stdout.decode().splitlines()[-1]) == (0, "2 passed, 0 failed"), result
        result = subprocess.run((COMPILER, "--test", flag, first, bad), capture_output=True)
        assert result.returncode == 1 and not result.stdout and b"bad.dew" in result.stderr, result

    obj = work / "bootstrap.o"
    subprocess.run((BOOTSTRAP, first, obj), check=True, capture_output=True)
    for command in ((COMPILER, malformed), (BOOTSTRAP, malformed, obj)):
        result = subprocess.run(command, capture_output=True)
        assert result.returncode == 1, result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="check-dew-tests-") as directory:
        check(Path(directory))
    print("Dew test declarations and runner passed on native and WASI")
