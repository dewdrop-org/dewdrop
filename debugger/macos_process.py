"""Read macOS process identity and repair an interrupted detach."""

import ctypes
from dataclasses import dataclass
import errno
import os
import signal
import struct
from uuid import UUID


PROC_FLAG_TRACED = 2
PROC_FLAG_INEXIT = 4
RUNNABLE = 2  # XNU SRUN
SLEEPING = 3  # XNU SSLEEP
STOPPED = 4  # XNU SSTOP


def process_info(pid, flavor, size):
    try:
        lookup = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True).proc_pidinfo
    except AttributeError as error:
        raise OSError("macOS process identity lookup is unavailable") from error
    lookup.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int)
    lookup.restype = ctypes.c_int
    buffer = ctypes.create_string_buffer(size)
    ctypes.set_errno(0)
    result = lookup(pid, flavor, 0, buffer, size)
    if not result and ctypes.get_errno() == errno.ESRCH:
        raise ProcessLookupError(errno.ESRCH, "macOS process has exited")
    if result != size:
        raise ValueError("macOS returned incomplete process information")
    return buffer.raw


def running_macho_identity(pid):
    # XNU's proc_uniqidentifierinfo starts with the executable UUID.
    identity = process_info(pid, 17, 56)[:16]  # PROC_PIDUNIQIDENTIFIERINFO
    if not any(identity):
        raise ValueError("macOS did not return the running executable's UUID")
    return str(UUID(bytes=identity)).upper()


@dataclass(frozen=True)
class ProcessState:
    identity: tuple[str, int, int]
    flags: int
    status: int
    stop_signal: int

    @property
    def untraced(self):
        return self.flags & (PROC_FLAG_TRACED | PROC_FLAG_INEXIT) == 0


def process_state(pid):
    # PROC_PIDT_BSDINFOWITHUNIQID returns proc_bsdinfo and proc_uniqidentifierinfo
    # together. The latter starts at byte 136 on both supported architectures.
    data = process_info(pid, 18, 192)
    flags, status, stop_signal, reported_pid = struct.unpack_from("<4I", data)
    uuid, unique_id, _, version = struct.unpack_from("<16sQQi", data, 136)
    if reported_pid != pid or not any(uuid) or not unique_id:
        raise ValueError("macOS returned an invalid process identity")
    identity = (str(UUID(bytes=uuid)).upper(), unique_id, version)
    return ProcessState(identity, flags, status, stop_signal)


def detach_resume_identity(pid, build):
    process = process_state(pid)
    if process.untraced and process.status in (RUNNABLE, SLEEPING) and process.identity[0] == build:
        return process.identity
    return None


def resume_detached_process(pid, identity):
    try:
        process = process_state(pid)
        if (process.identity == identity and process.untraced and
                process.status == STOPPED and process.stop_signal == signal.SIGSTOP):
            os.kill(pid, signal.SIGCONT)
    except ProcessLookupError:
        pass
