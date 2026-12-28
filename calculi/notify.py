import os
import subprocess
import threading


def toast(text, color="#5fd7ff"):
    """fire-and-forget ghost notification"""
    subprocess.Popen(
        ["python3", "-c", (
            "import sys; sys.path.insert(0, %r);"
            "import tkinter as tk;"
            "from calculi.overlay import toast;"
            "toast(%r, %r);"
            "tk.mainloop()"
        ) % (os.path.dirname(os.path.dirname(os.path.abspath(__file__))), text, color)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
