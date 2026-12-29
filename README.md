<img src="screenshots/logo.svg" alt="Calculi logo" width="96">

# Calculi

Type mathematical symbols in any Linux app with a hotkey. Press Ctrl+Alt+Shift+I and ∫ appears in whatever window you're using.

**[Watch the video demo](https://go.krishk.xyz/csp-vid)**

![Symbols typed into a text editor, with a profile notification above it](screenshots/typing.png)

## Features

- **Works everywhere.** Hotkeys are read from the kernel, so they work in editors, browsers and chat apps, on X11 and Wayland.
- **Profiles.** Keep separate sets of shortcuts, such as one for calculus and one for physics, and switch with a hotkey.
- **Symbol search.** Find any of 5231 Unicode symbols by name.
- **Always-on mode.** Type symbols with single keys, no modifiers.
- **Window and command line.** Manage shortcuts from either one.
- **CSV and AI.** Import or export profiles as CSV, or describe a profile and let an AI model draft it.

![The Calculi window, searching for greek alpha](screenshots/search.png)

## Requirements

- Linux, Python 3 with Tkinter
- MySQL 8 or MariaDB
- [ydotool](https://github.com/ReimuNotMoe/ydotool) 1.0 or newer, with its `ydotoold` service running
- `xsel` on X11, or `wl-clipboard` on Wayland

## Setup

```sh
git clone https://github.com/darkShadow-exe/calculi.git
cd calculi
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
sudo usermod -aG input $USER    # lets Calculi read the keyboard; log out and back in
```

Put your database login in a file named `.env`:

```sh
CALCULI_DB_USER=root
CALCULI_DB_PASSWORD=your-password
```

It connects through `/run/mysqld/mysqld.sock` by default. Set `CALCULI_DB_SOCKET`, or `CALCULI_DB_HOST` and `CALCULI_DB_PORT`, to change that.

Then create the database and start Calculi:

```sh
.venv/bin/python -m calculi init    # creates the tables, the symbol catalogue and a starter profile
.venv/bin/python -m calculi run     # the hotkey daemon, leave it running
.venv/bin/python -m calculi gui     # the shortcut manager
```

Turn on **instant type** in the window for the fastest typing.

## Commands

| Command | What it does |
| --- | --- |
| `list` | Show the active profile's shortcuts |
| `add alpha α '<ctrl>+<alt>+<shift>+a'` | Add a shortcut |
| `remove alpha` | Remove a shortcut |
| `profiles` | List profiles |
| `profile-add`, `profile-remove`, `profile-switch` | Manage profiles by name |
| `import-csv file.csv`, `export-csv file.csv` | Load or save a profile |
| `ai-profile "symbols for set theory"` | Draft a profile with AI |
| `reload` | Tell the daemon to read the database again |

Most of them take `--profile` to work on a profile other than the active one. [symbols-for-applied-mathematics.csv](symbols-for-applied-mathematics.csv) is a ready-made profile to import.

A shortcut named `always-on-toggle` or `next-profile` is special: its hotkey turns always-on mode on or off, or switches to the next profile.

AI profiles need a Hack Club AI key in a file named `ai.env`, as `HACKCLUB_API_KEY=...`.

## How it works

```
window / commands  <-->  MySQL  <-->  daemon  <--  keyboard (/dev/input)
        |                               ^  |
        +---------- SIGHUP -------------+  +-->  clipboard + Ctrl+V  -->  active window
```

1. The daemon reads key events with `evdev` and tracks which modifiers are held.
2. Each key press is looked up in a dictionary keyed by `(modifiers, key)`.
3. On a match, it puts the symbol on the clipboard, sends Ctrl+V through `ydotool`, and restores the old clipboard.
4. When shortcuts change, the window or a command sends SIGHUP and the daemon reloads them.

## Tests

```sh
.venv/bin/python tests/test_daemon.py
```

This drives the real daemon loop with a scripted keyboard, in a temporary database. It needs MySQL and `xsel`, and types nothing into your windows.

## Limitations

- Linux only.
- Normal mode waits 1.5 seconds before pasting. Instant type doesn't.
- After adding or removing a shortcut, reload the daemon. The reload takes effect at the next key press.
- The clipboard is restored as text, so a copied image is lost.

## Team

Krish Kumar Ajay Kumar and Hamza Ali. Built as a Grade 12 Computer Science project.
