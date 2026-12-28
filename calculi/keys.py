import glob

from evdev import InputDevice, ecodes, list_devices

# evdev key name -> the char we use in hotkey strings
KEY_CHARS = {}
for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    KEY_CHARS[f"KEY_{c}"] = c.lower()
for i in range(10):
    KEY_CHARS[f"KEY_{i if i else '0'}"] = str(i)
for i in range(1, 13):
    KEY_CHARS[f"KEY_F{i}"] = f"<f{i}>"
KEY_CHARS.update({
    "KEY_MINUS": "-", "KEY_EQUAL": "=", "KEY_COMMA": ",", "KEY_DOT": ".",
    "KEY_SLASH": "/", "KEY_SPACE": "<space>", "KEY_TAB": "<tab>",
    "KEY_ENTER": "<enter>", "KEY_BACKSPACE": "<backspace>",
    "KEY_SEMICOLON": ";", "KEY_APOSTROPHE": "'", "KEY_LEFTBRACE": "[",
    "KEY_RIGHTBRACE": "]", "KEY_BACKSLASH": "\\", "KEY_GRAVE": "`",
})

# and back again, so punctuation hotkeys resolve ('/' -> KEY_SLASH)
CHAR_KEYS = {ch: name for name, ch in KEY_CHARS.items()}

MODIFIERS = {"<ctrl>", "<alt>", "<shift>", "<cmd>"}
MOD_KEYS = {
    ecodes.KEY_LEFTCTRL: "<ctrl>", ecodes.KEY_RIGHTCTRL: "<ctrl>",
    ecodes.KEY_LEFTALT: "<alt>", ecodes.KEY_RIGHTALT: "<alt>",
    ecodes.KEY_LEFTSHIFT: "<shift>", ecodes.KEY_RIGHTSHIFT: "<shift>",
    ecodes.KEY_LEFTMETA: "<cmd>", ecodes.KEY_RIGHTMETA: "<cmd>",
}


def parse_hotkey(s):
    """'<ctrl>+<alt>+a' -> ({'<ctrl>', '<alt>'}, 'a')

    key can be anything: a letter/digit char, or an evdev key name with or
    without brackets ('f8', '<f8>', 'kpplus', 'KEY_KPMINUS', ...)
    """
    parts = [p.strip() for p in s.lower().split("+") if p.strip()]
    mods = {p for p in parts if p in MODIFIERS}
    keys = [p for p in parts if p not in MODIFIERS]
    if len(keys) != 1:
        raise ValueError(f"hotkey '{s}' needs exactly one non-modifier key")
    key = keys[0]
    if not (len(key) == 1 or key.startswith("<")):
        key = f"<{key}>"
    return frozenset(mods), key


def key_code(key):
    """key string from parse_hotkey -> evdev code, or None"""
    name = CHAR_KEYS.get(key)
    if name is None:
        name = key.strip("<>").upper()
        if not name.startswith("KEY_"):
            name = "KEY_" + name
    return getattr(ecodes, name, None)


def find_keyboards():
    paths = list_devices() or glob.glob("/dev/input/event*")
    devs = []
    for path in paths:
        try:
            dev = InputDevice(path)
            # skip ydotoold's virtual device or we'd read our own injected keys
            if "ydotool" in dev.name.lower():
                dev.close()
                continue
            caps = dev.capabilities()
            # real keyboards report a block of letter keys, not just power buttons
            if ecodes.EV_KEY in caps and ecodes.KEY_A in caps[ecodes.EV_KEY]:
                devs.append(dev)
        except (PermissionError, OSError) as e:
            print(f"can't open {path}: {e}")
    return devs


def capture_hotkey(on_change=None, timeout=10):
    """block until a non-modifier keypress, return the hotkey string for it

    on_change(str) gets called as modifiers go down, so a gui can show
    'ctrl+alt+...' live. returns None on timeout or if no keyboards are readable.
    grabs the devices so the pressed keys don't also reach focused apps
    (the daemon's always-on grab would swallow them otherwise).
    """
    import selectors
    import time

    devs = find_keyboards()
    if not devs:
        return None
    sel = selectors.DefaultSelector()
    for dev in devs:
        try:
            dev.grab()
        except OSError:
            pass  # already grabbed by the daemon, fine, keys were heading nowhere anyway
        sel.register(dev, selectors.EVENT_READ)
        while dev.read_one():  # drain anything already queued
            pass

    mods_down = set()
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            for key, _ in sel.select(timeout=0.2):
                for ev in key.fileobj.read():
                    if ev.type != ecodes.EV_KEY:
                        continue
                    mod = MOD_KEYS.get(ev.code)
                    if mod:
                        if ev.value == 1:
                            mods_down.add(mod)
                        elif ev.value == 0:
                            mods_down.discard(mod)
                        if on_change and mods_down:
                            on_change("+".join(sorted(mods_down)) + "+...")
                        continue
                    if ev.value != 1:
                        continue
                    name = ecodes.KEY[ev.code]
                    if not isinstance(name, str):
                        continue
                    ch = KEY_CHARS.get(name)
                    if ch is None and name.startswith("KEY_"):
                        ch = f"<{name[4:].lower()}>"
                    if ch is None:
                        continue
                    parts = sorted(mods_down) + [ch]
                    return "+".join(parts)
        return None
    finally:
        for dev in devs:
            try:
                dev.ungrab()
            except OSError:
                pass
            dev.close()
