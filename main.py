
import ctypes
import sys
import tkinter as tk
from tkinter import messagebox
import webbrowser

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
from cloudwave.checker import get_update

try:
    latest = get_update()
    wants_update = False

    if latest:
        root = tk.Tk()
        root.withdraw()
        wants_update = messagebox.askyesno(
            "Cloudwave",
            f"Version {latest} is available. Update now?"
        )
        root.destroy()

    if wants_update:
        webbrowser.open("https://github.com/forrealgg/Cloudwave/releases/latest")
    else:
        run()

finally:
    ctypes.windll.kernel32.ReleaseMutex(mutex)
    ctypes.windll.kernel32.CloseHandle(mutex)
