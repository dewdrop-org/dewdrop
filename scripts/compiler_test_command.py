"""Launch the test command from a native compiler process."""

from pathlib import Path
from shutil import which
import sys


compiler = Path(which(sys.argv[1]) or sys.argv[1]).resolve()
for directory in compiler.parents:
    scripts = directory / "scripts"
    if (scripts / "test_dew.py").is_file():
        sys.path.insert(0, str(scripts))
        from test_dew import main

        sys.exit(main(["--compiler", str(compiler), *sys.argv[3:]], prog="dew test"))
sys.exit(f"dew test: could not find the test runner beside {compiler}")
