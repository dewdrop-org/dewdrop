"""Read the main PE image's build identity and base without debugger control."""

import ctypes
from ctypes import wintypes

from native_image import mapped_pe_identity


class ModuleInfo(ctypes.Structure):
    _fields_ = [("base", ctypes.c_void_p), ("size", wintypes.DWORD), ("entry", ctypes.c_void_p)]


def running_pe_image(pid):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    open_process = kernel.OpenProcess
    open_process.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    open_process.restype = wintypes.HANDLE
    close_handle = kernel.CloseHandle
    close_handle.argtypes = (wintypes.HANDLE,)
    close_handle.restype = wintypes.BOOL
    modules = kernel.K32EnumProcessModules
    modules.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE), wintypes.DWORD,
                        ctypes.POINTER(wintypes.DWORD))
    modules.restype = wintypes.BOOL
    module_info = kernel.K32GetModuleInformation
    module_info.argtypes = (wintypes.HANDLE, wintypes.HMODULE, ctypes.POINTER(ModuleInfo), wintypes.DWORD)
    module_info.restype = wintypes.BOOL
    read_memory = kernel.ReadProcessMemory
    read_memory.argtypes = (wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                            ctypes.POINTER(ctypes.c_size_t))
    read_memory.restype = wintypes.BOOL

    process = open_process(0x0400 | 0x0010, False, pid)  # PROCESS_QUERY_INFORMATION | PROCESS_VM_READ
    if not process:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        module, needed = wintypes.HMODULE(), wintypes.DWORD()
        if not modules(process, ctypes.byref(module), ctypes.sizeof(module), ctypes.byref(needed)):
            raise ctypes.WinError(ctypes.get_last_error())
        # PSAPI lists the main executable first.
        if not module or needed.value < ctypes.sizeof(module):
            raise ValueError("running Windows process has no main module")
        image = ModuleInfo()
        if not module_info(process, module, ctypes.byref(image), ctypes.sizeof(image)):
            raise ctypes.WinError(ctypes.get_last_error())

        def read(rva, size):
            if not image.base or not 0 <= rva <= image.size or not 0 <= size <= image.size - rva:
                raise ValueError("running PE debug information is outside its image")
            data, received = ctypes.create_string_buffer(size), ctypes.c_size_t()
            if not read_memory(process, image.base + rva, data, size, ctypes.byref(received)):
                raise ctypes.WinError(ctypes.get_last_error())
            if received.value != size:
                raise ValueError("truncated running PE debug information")
            return data.raw

        return mapped_pe_identity(read), image.base
    finally:
        close_handle(process)
