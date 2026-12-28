"""Runs the real daemon loop with a scripted keyboard and checks what it does.

    .venv/bin/python tests/test_daemon.py

Uses its own database (calculi_test, dropped at the end), so your profiles are not touched.
Needs MySQL and xsel. Nothing is typed into any window: a stand-in for ydotool records
the clipboard at the moment of each paste. The clipboard is used briefly and restored.
"""
import collections, os, signal, stat, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["CALCULI_DB_NAME"] = "calculi_test"
TMP = os.environ.setdefault("CALCULI_TEST_TMP", tempfile.mkdtemp())
LOG = os.path.join(TMP, "pastes")
os.environ["PATH"] = TMP + os.pathsep + os.environ["PATH"]

from evdev import ecodes, events
from calculi import daemon, db, notify

notify.toast = lambda *a, **k: None
CTRL, ALT, SHIFT = ecodes.KEY_LEFTCTRL, ecodes.KEY_LEFTALT, ecodes.KEY_LEFTSHIFT


class Keyboard:
    """looks enough like evdev.InputDevice for daemon.run()"""
    name, path = "scripted keyboard", "test"

    def __init__(self):
        self.r, self.w = os.pipe()
        self.queue, self.grabs = collections.deque(), []

    def fileno(self): return self.r
    def read(self): return [self.queue.popleft() for _ in os.read(self.r, 4096)]
    def grab(self): self.grabs.append("grab")
    def ungrab(self): self.grabs.append("ungrab")

    def send(self, code, value):
        self.queue.append(events.InputEvent(0, 0, ecodes.EV_KEY, code, value))
        os.write(self.w, b"x")

    def press(self, key, mods=(CTRL, ALT, SHIFT)):
        """returns the symbol pasted and the seconds it took, or (None, None)"""
        before = len(pastes())
        for m in mods: self.send(m, 1)
        self.send(key, 1)
        start = time.monotonic()
        while len(pastes()) == before and time.monotonic() - start < 3: time.sleep(0.005)
        took = time.monotonic() - start
        self.send(key, 0)
        for m in mods: self.send(m, 0)
        time.sleep(0.3)
        new = pastes()[before:]
        return (new[0], took) if new else (None, None)


def pastes():
    return open(LOG).read().splitlines() if os.path.exists(LOG) else []

def clipboard(text=None):
    if text is None:
        return subprocess.run(["xsel", "-b", "-o"], capture_output=True, text=True).stdout
    subprocess.run(["xsel", "-b", "-i"], input=text, text=True)

def drive(script):
    """run the daemon, play script(keyboard) from another thread, then ctrl+c"""
    kb, out = Keyboard(), {}
    daemon.find_keyboards = lambda: [kb]
    def play():
        time.sleep(0.5)
        try: out["result"] = script(kb)
        finally:
            os.kill(os.getpid(), signal.SIGINT)
            time.sleep(0.1); kb.send(CTRL, 0)
    threading.Thread(target=play, daemon=True).start()
    daemon.run()
    return out.get("result"), kb

def check(name, ok, note=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {note}", file=sys.__stdout__, flush=True)
    return ok


def main():
    with open(os.path.join(TMP, "ydotool"), "w") as f:
        f.write(f"#!/bin/sh\nxsel -b -o >> {LOG}\necho >> {LOG}\n")
    os.chmod(f.name, 0o700 | stat.S_IXUSR)
    saved, ok = clipboard(), []
    sys.stdout = open(os.devnull, "w")          # hide the daemon's own messages
    try:
        db.init_db()
        db.add_profile("other")
        db.add_shortcut("divide", "÷", "<ctrl>+<alt>+<shift>+/")
        db.add_shortcut("next-profile", "→", "<ctrl>+<alt>+<shift>+n")

        for mode in ("0", "1"):
            db.set_setting("instant_type", mode)
            (sym, took), _ = drive(lambda k: k.press(ecodes.KEY_I))
            ok.append(check(f"hotkey pastes its symbol, instant={mode}", sym == "∫", f"{took or 0:.2f} s"))
        (sym, _), _ = drive(lambda k: k.press(ecodes.KEY_SLASH))
        ok.append(check("punctuation hotkey", sym == "÷"))

        clipboard("my notes")
        drive(lambda k: k.press(ecodes.KEY_A))
        ok.append(check("clipboard restored", clipboard() == "my notes"))

        def reload(k):
            db.update_shortcut("alpha", "ɑ", "<ctrl>+<alt>+<shift>+a")
            os.kill(os.getpid(), signal.SIGHUP)
            k.send(CTRL, 1); k.send(CTRL, 0); time.sleep(0.3)
            return k.press(ecodes.KEY_A)[0]
        ok.append(check("SIGHUP reloads shortcuts", drive(reload)[0] == "ɑ"))

        db.set_setting("always_on", "1")
        (sym, _), kb = drive(lambda k: k.press(ecodes.KEY_B, mods=()))
        ok.append(check("always-on: bare key, grab and release", sym == "β" and kb.grabs == ["grab", "ungrab"]))
        db.set_setting("always_on", "0")

        def switch(k):
            k.send(CTRL, 1); k.send(ALT, 1); k.send(SHIFT, 1); k.send(ecodes.KEY_N, 1); time.sleep(0.5)
        drive(switch)
        ok.append(check("next-profile hotkey", db.get_active_profile() == "other"))
    finally:
        with db._conn(with_db=False) as c, c.cursor() as cur:
            cur.execute("DROP DATABASE IF EXISTS calculi_test")
        clipboard(saved)
    return 0 if all(ok) and len(ok) == 7 else 1


if __name__ == "__main__":
    sys.exit(main())
