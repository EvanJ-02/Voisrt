import sys

def _get_process_age_seconds():
    try:
        import ctypes
        import time
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        GetCurrentProcess = kernel32.GetCurrentProcess
        GetCurrentProcess.restype = wintypes.HANDLE

        GetProcessTimes = kernel32.GetProcessTimes
        GetProcessTimes.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(wintypes.FILETIME),
            ctypes.POINTER(wintypes.FILETIME),
            ctypes.POINTER(wintypes.FILETIME),
            ctypes.POINTER(wintypes.FILETIME),
        ]
        GetProcessTimes.restype = wintypes.BOOL

        creation = wintypes.FILETIME()
        exit_time = wintypes.FILETIME()
        kernel_time = wintypes.FILETIME()
        user_time = wintypes.FILETIME()
        ok = GetProcessTimes(
            GetCurrentProcess(),
            ctypes.byref(creation),
            ctypes.byref(exit_time),
            ctypes.byref(kernel_time),
            ctypes.byref(user_time),
        )
        if not ok:
            return None

        creation_100ns = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
        creation_unix_s = creation_100ns / 10_000_000 - 11_644_473_600
        return max(0.0, time.time() - creation_unix_s)
    except Exception:
        return None


_age = _get_process_age_seconds()
if _age is None:
    print("[boot] runtime hook ready (process_age=unknown)", flush=True)
else:
    print(f"[boot] runtime hook ready (process_age={_age:.3f}s)", flush=True)

sys.modules.setdefault("torch.testing", None)
sys.modules.setdefault("torch.testing._internal", None)
