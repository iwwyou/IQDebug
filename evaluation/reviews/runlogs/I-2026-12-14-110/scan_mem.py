import ctypes, ctypes.wintypes


class _PMC(ctypes.Structure):
    _fields_ = [("cb", ctypes.wintypes.DWORD), ("PageFaultCount", ctypes.wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t)] + [("x%d" % i, ctypes.c_size_t) for i in range(6)]


def mem():
    """이 프로세스의 (작업 집합, 최대 작업 집합) MB — K32GetProcessMemoryInfo(인자 타입을 정해야 64 비트 핸들이 맞다)."""
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
    f = k32.K32GetProcessMemoryInfo
    f.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(_PMC), ctypes.wintypes.DWORD]
    f.restype = ctypes.wintypes.BOOL
    m = _PMC(); m.cb = ctypes.sizeof(m)
    f(k32.GetCurrentProcess(), ctypes.byref(m), m.cb)
    return m.WorkingSetSize >> 20, m.PeakWorkingSetSize >> 20
