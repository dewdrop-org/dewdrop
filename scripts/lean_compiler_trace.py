"""Build an isolated self-hosted compiler with a word trace on standard error."""

from pathlib import Path
import subprocess
import sys

from self_host_matrix import source_files
from native_link import FORMATS, dewlink_command


ROOT = Path(__file__).resolve().parents[1]

# Use the normal Linux runtime's raw write wrapper. This helper only writes
# the temporary compiler's diagnostic stream, which keeps the artifact sink
# and its position counters untouched.
WRITER = """
extern unsigned long dd_os_write(unsigned int fd, const void *base, unsigned long count);

unsigned int TRACE_WORD_SYMBOL(unsigned int word) {
    return dd_os_write(2, &word, sizeof(word)) != sizeof(word);
}
"""


def build_word_trace_compiler(work, compiler, arch, clang, replacement, symbol):
    platform = f"linux-{arch}"
    helper = work / "writer.c"
    helper_object = work / "writer.o"
    helper.write_text(WRITER.replace("TRACE_WORD_SYMBOL", symbol), encoding="ascii")
    subprocess.run(
        [clang, "-target", FORMATS[platform][1], "-ffreestanding", "-fno-stack-protector",
         "-c", helper, "-o", helper_object],
        cwd=ROOT, check=True, timeout=120,
    )

    repl_list = replacement if isinstance(replacement, (list, tuple)) else [replacement]
    repl_map = {p.name: p for p in repl_list}
    sources = [repl_map.get(path.name, path) for path in source_files(executable=True)]
    artifact = work / "traced-compiler.o"
    with artifact.open("wb") as output:
        subprocess.run(
            [compiler, f"--target={arch}", "--os=linux", *sources],
            cwd=ROOT, stdout=output, check=True, timeout=120,
        )
    executable = work / "traced-compiler"
    subprocess.run(
        dewlink_command(platform, artifact, executable,
                        "--compiler-host", "--compiler", compiler, "--link-object", helper_object, "--clang", clang),
        cwd=ROOT, check=True, timeout=120,
    )
    return executable
