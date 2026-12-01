"""Read the kernel's executable UUID without attaching to a macOS process."""

import ctypes
from uuid import UUID


def running_macho_identity(pid):
    try:
        lookup = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True).proc_pidinfo
    except AttributeError as error:
        raise OSError("macOS process identity lookup is unavailable") from error
    lookup.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int)
    lookup.restype = ctypes.c_int
    # XNU's proc_uniqidentifierinfo starts with the executable UUID.
    buffer = ctypes.create_string_buffer(56)
    size = lookup(pid, 17, 0, buffer, ctypes.sizeof(buffer))  # PROC_PIDUNIQIDENTIFIERINFO
    identity = buffer.raw[:16]
    if size != ctypes.sizeof(buffer) or not any(identity):
        raise ValueError("macOS did not return the running executable's UUID")
    return str(UUID(bytes=identity)).upper()
