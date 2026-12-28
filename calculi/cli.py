import argparse

from . import ai, daemon, db, gui
from .reload import signal_daemons

def main():
    p = argparse.ArgumentParser(
        prog="calculi",
        description="type math symbols and greek letters anywhere via global hotkeys",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="create the database, seed symbols and shortcuts")
    sub.add_parser("list", help="show shortcuts (active profile unless --profile)")

    a = sub.add_parser("add", help="add a shortcut")
    a.add_argument("name", help="shortcut name, e.g. alpha")
    a.add_argument("symbol", help="the character to type, e.g. α")
    a.add_argument("hotkey", help="e.g. '<ctrl>+<alt>+<shift>+a'")

    r = sub.add_parser("remove", help="remove a shortcut by name")
    r.add_argument("name")

    for sp in ("list", "add", "remove"):
        sub.choices[sp].add_argument("--profile", help="profile to work on")

    sub.add_parser("run", help="start the hotkey daemon")
    sub.add_parser("reload", help="tell a running daemon to reload from the db")
    sub.add_parser("gui", help="open the shortcut manager window")

    sub.add_parser("profiles", help="list profiles, * marks the active one")

    pa = sub.add_parser("profile-add", help="create a profile")
    pa.add_argument("name")

    pr = sub.add_parser("profile-remove", help="delete a profile and its shortcuts")
    pr.add_argument("name")

    ps = sub.add_parser("profile-switch", help="switch the active profile")
    ps.add_argument("name")

    i = sub.add_parser("import-csv", help="import shortcuts into a profile from a csv")
    i.add_argument("path")
    i.add_argument("--profile", help="profile to import into")
    i.add_argument("--replace", action="store_true",
                   help="wipe the profile's existing shortcuts first")

    e = sub.add_parser("export-csv", help="export a profile's shortcuts to a csv")
    e.add_argument("path")
    e.add_argument("--profile", help="profile to export")

    aip = sub.add_parser("ai-profile", help="create a profile from an ai description")
    aip.add_argument("description", help="what the profile should contain, e.g. 'greek letters for physics'")
    aip.add_argument("--profile", help="profile to create/add into (default: ai-<slug>)")
    aip.add_argument("--replace", action="store_true",
                     help="wipe the profile's existing shortcuts first")

    args = p.parse_args()

    if args.cmd == "init":
        db.init_db()
        print(f"db '{db.DB_NAME}' ready, seeded {len(db.SEED)} shortcuts in '{db.DEFAULT_PROFILE}'")
    elif args.cmd == "list":
        for name, hotkey, symbol in db.list_shortcuts(args.profile):
            print(f"{name:12s} {hotkey:30s} {symbol}")
    elif args.cmd == "add":
        db.add_shortcut(args.name, args.symbol, args.hotkey, args.profile)
        print(f"added {args.name}: {args.hotkey} -> {args.symbol}")
    elif args.cmd == "remove":
        n = db.remove_shortcut(args.name, args.profile)
        print("removed" if n else f"no shortcut named '{args.name}'")
    elif args.cmd == "profiles":
        active = db.get_active_profile()
        for name in db.list_profiles():
            print(("* " if name == active else "  ") + name)
    elif args.cmd == "profile-add":
        db.add_profile(args.name)
        print(f"added profile '{args.name}'")
    elif args.cmd == "profile-remove":
        try:
            n = db.remove_profile(args.name)
            print("removed" if n else f"no profile named '{args.name}'")
        except ValueError as e:
            print(e)
    elif args.cmd == "profile-switch":
        try:
            db.set_active_profile(args.name)
            signal_daemons()
            print(f"active profile -> {args.name}")
        except ValueError as e:
            print(e)
    elif args.cmd == "run":
        daemon.run()
    elif args.cmd == "import-csv":
        n = db.import_csv(args.path, args.profile, replace=args.replace)
        print(f"imported {n} shortcuts into '{args.profile or db.get_active_profile()}'")
    elif args.cmd == "export-csv":
        n = db.export_csv(args.path, args.profile)
        print(f"exported {n} shortcuts to {args.path}")
    elif args.cmd == "ai-profile":
        import re

        profile = args.profile or re.sub(r"[^a-z0-9]+", "-", args.description.lower()).strip("-") or "ai"
        try:
            db.add_profile(profile)
        except Exception:
            pass  # already exists
        shortcuts, skipped = ai.generate_profile(args.description)
        added = 0
        failed = 0
        if args.replace:
            db.clear_shortcuts(profile)
        for s in shortcuts:
            try:
                db.add_shortcut(s["name"], s["symbol"], s["hotkey"], profile)
                added += 1
            except Exception:
                try:
                    db.update_shortcut(s["name"], s["symbol"], s["hotkey"], profile)
                    added += 1
                except Exception:
                    failed += 1
        signal_daemons()
        parts = [f"ai profile '{profile}': added {added} shortcut(s)"]
        if skipped:
            parts.append(f"skipped {len(skipped)} invalid")
        if failed:
            parts.append(f"failed {failed}")
        print(" | ".join(parts))
    elif args.cmd == "reload":
        n = signal_daemons()
        print(f"sent reload to {n} daemon(s)" if n else "no daemon running")
    elif args.cmd == "gui":
        gui.run()


if __name__ == "__main__":
    main()
