"""Choose a loop-aligned Linux executable from paired training runs."""

import filecmp
import hashlib
import os
from contextlib import ExitStack
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time


def select_alignment(baseline, candidate, arguments):
    if filecmp.cmp(baseline, candidate, shallow=False):
        print("loop alignment: identical executables, using baseline", file=sys.stderr)
        return baseline

    checksum = None
    ratios = []
    for pair in range(11):
        # Pair zero warms both variants. Alternate order to balance drift.
        order = (baseline, candidate) if pair % 2 == 0 else (candidate, baseline)
        elapsed = {}
        for program in order:
            with tempfile.TemporaryFile() as output:
                start = time.perf_counter_ns()
                result = subprocess.run([program, *arguments], stdin=subprocess.DEVNULL, stdout=output)
                elapsed[program] = time.perf_counter_ns() - start
                if result.returncode:
                    raise ValueError(f"loop alignment training exited with status {result.returncode} ({program.name})")
                output.seek(0)
                digest = hashlib.file_digest(output, "sha256").digest()
                if checksum is None:
                    checksum = digest
                elif digest != checksum:
                    raise ValueError("loop alignment training requires identical stdout on every run")
        if pair:
            ratios.append(elapsed[candidate] / elapsed[baseline])

    gain = 1 - statistics.median(ratios)
    wins = sum(ratio < 1 for ratio in ratios)
    selected = candidate if gain >= 0.02 and wins >= 8 else baseline
    print(f"loop alignment: {gain:+.2%} median time saved, {wins}/10 wins, using {'aligned' if selected == candidate else 'baseline'}", file=sys.stderr)
    return selected


def build_tuned_executable(raw_obj, compiler, sources, link_object, output, arguments, env):
    variant = raw_obj.with_name("aligned.o")
    with variant.open("wb") as stream:
        subprocess.run([*compiler, "-Dalign_loops=auto", *sources], stdout=stream, env=env, check=True)
    same = filecmp.cmp(raw_obj, variant, shallow=False)

    output.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as cleanup:
        # Keep $ORIGIN the same during training and after atomic publication.
        executables = []
        for obj in ([raw_obj] if same else [raw_obj, variant]):
            fd, name = tempfile.mkstemp(prefix=".dew-tune-", dir=output.parent)
            os.close(fd)
            executable = Path(name).resolve()
            cleanup.callback(executable.unlink, missing_ok=True)
            link_object(obj, executable).check_returncode()
            executables.append(executable)
        selected = executables[0]
        if same:
            print("loop alignment: identical objects, using baseline", file=sys.stderr)
        else:
            selected = select_alignment(executables[0], executables[1], arguments)
        os.replace(selected, output)
    return 0
