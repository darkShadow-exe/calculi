import os
import selectors
import shutil
import signal
import subprocess
import time

from evdev import ecodes

from .keys import KEY_CHARS, MOD_KEYS, find_keyboards, key_code, parse_hotkey

ALWAYS_ON_MODS = {"<ctrl>", "<alt>", "<shift>"}
RESERVED = ("always-on-toggle", "next-profile")

_reload = False


def _ensure_ydotool_socket():
    """set YDOTOOL_SOCKET env var so ydotool can reach ydotoold"""
    if os.environ.get("YDOTOOL_SOCKET"):
        return
    candidates = [
        "/run/user/1000/.ydotool_socket",
        os.path.expanduser("~/.ydotool_socket"),
    ]
    for path in candidates:
        if os.path.exists(path):
            os.environ["YDOTOOL_SOCKET"] = path
            return


def _on_sighup(sig, frame):
    global _reload
    _reload = True


def _clipboard_set(text):
    """set the system clipboard, x11 or wayland"""
    if shutil.which("xsel"):
        return subprocess.run(["xsel", "--clipboard", "--input"],
                              input=text.encode(), capture_output=True)
    if shutil.which("wl-copy"):
        return subprocess.run(["wl-copy", "--", text], capture_output=True)
    return None


def _clipboard_get():
    if shutil.which("xsel"):
        return subprocess.run(["xsel", "--clipboard", "--output"], capture_output=True).stdout
    if shutil.which("wl-paste"):
        return subprocess.run(["wl-paste", "-n"], capture_output=True).stdout
    return b""


def type_symbol(symbol, mods_down=None, instant=False):
    # wait until the user lets go of the hotkey's modifiers, otherwise the
    # synthetic ctrl+v arrives as ctrl+alt+shift+v and apps don't paste
    if not instant and mods_down is not None:
        deadline = time.monotonic() + 1.5
        while mods_down and time.monotonic() < deadline:
            time.sleep(0.02)
    # instant mode skips the modifier-release wait and uses shorter pauses
    pre_paste = 0.02 if instant else 0.08
    settle = 0.02 if instant else 0.05
    post_paste = 0.02 if instant else 0.05
    time.sleep(pre_paste)
    if shutil.which("ydotool"):
        _ensure_ydotool_socket()
        # clipboard + synthetic ctrl+v: works in any app that takes paste,
        # including libreoffice which ignores the ctrl+shift+u input method.
        prev = _clipboard_get()
        cp = _clipboard_set(symbol)
        if cp is None:
            print("no clipboard tool (install xsel or wl-clipboard)")
            return
        if cp.returncode != 0:
            print(f"clipboard set failed: {cp.stderr.decode(errors='replace').strip()}")
            return
        time.sleep(settle)  # let the clipboard settle
        subprocess.run(["ydotool", "key", "29:1", "47:1", "47:0", "29:0"])  # ctrl+v
        time.sleep(post_paste)
        if prev:
            _clipboard_set(prev.decode(errors="replace"))
    else:
        cp = _clipboard_set(symbol)
        if cp is not None and cp.returncode == 0:
            print(f"(no ydotool, copied {symbol} to clipboard instead)")
        else:
            print("install ydotool (typing) or xsel/wl-clipboard (clipboard)")


def load_state():
    """shortcut map for the active profile + always-on flag, straight from the db"""
    from . import db

    profile = db.get_active_profile()
    mapping = {}
    for name, hotkey, symbol in db.list_shortcuts(profile):
        try:
            mods, key = parse_hotkey(hotkey)
        except ValueError as e:
            print(f"skipping '{name}': {e}")
            continue
        if key_code(key) is None:
            print(f"skipping '{name}': unknown key in '{hotkey}'")
            continue
        mapping[(mods, key)] = (symbol, name)
    always_on = db.get_setting("always_on") == "1"
    instant_type = db.get_setting("instant_type") == "1"
    return mapping, always_on, profile, instant_type


def toggle_always_on():
    from . import db
    from .notify import toast

    new = "0" if db.get_setting("always_on") == "1" else "1"
    db.set_setting("always_on", new)
    label = "ALWAYS-ON ON" if new == "1" else "always-on off"
    print(label)
    toast(label, "#a6e3a1" if new == "1" else "#f38ba8")
    return new == "1"


def next_profile():
    from . import db
    from .notify import toast

    profiles = db.list_profiles()
    if not profiles:
        return db.DEFAULT_PROFILE
    cur = db.get_active_profile()
    nxt = profiles[(profiles.index(cur) + 1) % len(profiles)] if cur in profiles else profiles[0]
    db.set_active_profile(nxt)
    print(f"profile -> {nxt}")
    toast(f"profile: {nxt}")
    return nxt


def run():
    global _reload
    signal.signal(signal.SIGHUP, _on_sighup)

    try:
        mapping, always_on, profile, instant_type = load_state()
    except Exception as e:
        print(f"couldn't read shortcuts from the db: {e}")
        print("did you run 'python -m calculi init'?")
        return
    if not mapping:
        print("no shortcuts in the db, add some first (calculi add ...)")
        return

    print(f"profile: {profile}, always-on: {always_on}, instant-type: {instant_type}")
    for (mods, key), (symbol, name) in mapping.items():
        print(f"{'+'.join(sorted(mods))}+{key:15s} -> {symbol}  ({name})")

    devs = find_keyboards()
    if not devs:
        print("\nno readable keyboards. add yourself to the input group:")
        print("  sudo usermod -aG input $USER   # then log out and back in")
        return

    print(f"\nlistening on {len(devs)} keyboard(s), ctrl+c to quit")
    _ensure_ydotool_socket()
    sel = selectors.DefaultSelector()
    for dev in devs:
        sel.register(dev, selectors.EVENT_READ)

    grabbed = False

    def set_grab(on):
        # exclusive access in always-on so bare keys never reach the focused app
        nonlocal grabbed
        if on == grabbed:
            return
        for dev in devs:
            try:
                dev.grab() if on else dev.ungrab()
            except OSError as e:
                print(f"grab failed on {dev.path}: {e}")
        grabbed = on

    set_grab(always_on)
    if always_on:
        print("always-on: keyboards grabbed, bare keys are intercepted")

    mods_down = set()
    try:
        while True:
            for key, _ in sel.select():
                dev = key.fileobj
                for ev in dev.read():
                    if ev.type != ecodes.EV_KEY:
                        continue
                    mod = MOD_KEYS.get(ev.code)
                    if mod:
                        if ev.value in (1, 2):  # down or autorepeat
                            mods_down.add(mod)
                        elif ev.value == 0:
                            mods_down.discard(mod)
                        continue
                    if ev.value != 1:  # fresh presses only
                        continue
                    ch = KEY_CHARS.get(ecodes.KEY[ev.code])
                    if ch is None:
                        name = ecodes.KEY[ev.code]
                        ch = f"<{name[4:].lower()}>" if isinstance(name, str) and name.startswith("KEY_") else None
                    if ch is None:
                        continue
                    hit = mapping.get((frozenset(mods_down), ch))
                    if hit:
                        if hit[1] == "always-on-toggle":
                            always_on = toggle_always_on()
                            set_grab(always_on)
                        elif hit[1] == "next-profile":
                            next_profile()
                            mapping, always_on, profile, instant_type = load_state()
                            set_grab(always_on)
                        else:
                            print(f"-> {hit[0]}  ({hit[1]})")
                            type_symbol(hit[0], mods_down, instant=instant_type)
                    elif always_on and not mods_down:
                        # bare-key mode: same key with ctrl+alt+shift held types the symbol
                        hit = mapping.get((frozenset(ALWAYS_ON_MODS), ch))
                        if hit and hit[1] not in RESERVED:
                            type_symbol(hit[0], instant=instant_type)
            if _reload:
                _reload = False
                mapping, always_on, profile, instant_type = load_state()
                set_grab(always_on)
                print(f"reloaded {len(mapping)} shortcuts (profile={profile}, always_on={always_on}, instant_type={instant_type})")
    except KeyboardInterrupt:
        pass
    finally:
        set_grab(False)  # never leave the keyboard grabbed

