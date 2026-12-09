"""A rebuild at the same provider path must be visible to both dew run CLIs."""

import json
import os
from pathlib import Path
import subprocess
import tempfile

from self_host_matrix import native_host_arch


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "@fixture/value"


def check(cli, project, *, env=None):
    project.mkdir()
    (project / "app.dew").write_text(
        f'extern "{PACKAGE}" {{ fn value() -> U32 = "value" }}\npub fn main() -> U32 {{ value() }}\n'
    )
    package = project / "vendor"
    (package / "lib").mkdir(parents=True)
    identity = {"name": PACKAGE, "version": "1"}
    (package / "dew.json").write_text(json.dumps(identity))
    obj = package / "lib" / f"linux-{native_host_arch()}.o"

    def compile_provider(value):
        subprocess.run(["cc", "-x", "c", "-ffreestanding", "-c", "-", "-o", obj],
                       input=f"unsigned value(void) {{ return {value}; }}", text=True, check=True)

    def run(expected, *flags):
        result = subprocess.run([cli, "run", *flags, "app.dew"], cwd=project, capture_output=True, env=env)
        if result.returncode != expected:
            raise AssertionError(f"{cli} {flags}: expected {expected}, got {result.returncode}: {result.stderr!r}")

    for flags in (("--link-provider", PACKAGE, obj), ("--allow-extern", PACKAGE, "--link-object", obj)):
        compile_provider(17)
        run(17, *flags)
        compile_provider(23)
        run(23, *flags)

    for value in (17, 23):
        compile_provider(value)
        subprocess.run(["ar", "rcs", project / "libvalue.a", obj], check=True)
        run(value, "--allow-extern", PACKAGE, "-L", project, "-l", "value")

    lock = project / "dew.lock"
    lock.write_text(json.dumps({"lockfileVersion": 1, "packages": [dict(identity, path="vendor")]}))
    for flags in ((), ("--lockfile", lock)):
        compile_provider(17)
        run(17, *flags)
        compile_provider(23)
        run(23, *flags)
    other = project / "other"
    (other / "lib").mkdir(parents=True)
    (other / "dew.json").write_text(json.dumps(identity))
    obj = other / "lib" / obj.name
    compile_provider(31)
    lock.write_text(json.dumps({"lockfileVersion": 1, "packages": [dict(identity, path="other")]}))
    run(31)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="dew-run-cache-") as tmp:
        for label, cli in (("python", ROOT / "dew"), ("native", ROOT / "build/dew")):
            env = {**os.environ, "DEW_USE_PYTHON_CLI": "1"} if label == "python" else None
            check(cli, Path(tmp) / label, env=env)
    print("Python and native dew run rebuilt changed explicit and locked providers")
