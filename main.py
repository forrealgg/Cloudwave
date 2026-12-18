import ctypes
import sys

# Prevent multiple Cloudwave instances
MUTEX_NAME = "Global\\Cloudwave_SingleInstance"
ERROR_ALREADY_EXISTS = 183

mutex = ctypes.windll.kernel32.CreateMutexW(
    None,
    True,
    MUTEX_NAME
)

if ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
    ctypes.windll.kernel32.CloseHandle(mutex)
    sys.exit(0)

from cloudwave.app import run

try:
    run()

finally:
    ctypes.windll.kernel32.ReleaseMutex(mutex)
    ctypes.windll.kernel32.CloseHandle(mutex)