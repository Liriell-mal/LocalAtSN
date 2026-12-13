"""Optional read-only Windows memory measurements, without psutil."""
import ctypes
import os


def memory():
    if os.name != "nt":
        return {}
    from ctypes import wintypes
    class Status(ctypes.Structure):
        _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [(n, ctypes.c_ulonglong) for n in
            ("total", "available", "page_total", "page_available", "virtual_total", "virtual_available", "extended")]
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in
            ("peak_working_set", "working_set", "peak_paged_pool", "paged_pool", "peak_nonpaged_pool", "nonpaged_pool", "pagefile", "peak_pagefile")]
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    status, counters = Status(), Counters()
    status.length, counters.cb = ctypes.sizeof(status), ctypes.sizeof(counters)
    if not kernel.GlobalMemoryStatusEx(ctypes.byref(status)) or not kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        return {}
    return {"system_ram_used_bytes": status.total - status.available,
        "system_ram_available_bytes": status.available,
        "process_working_set_bytes": counters.working_set,
        "process_peak_working_set_bytes": counters.peak_working_set}
