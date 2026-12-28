import os

import pymysql


def _load_dotenv():
    # no dotenv dep, just KEY=VALUE lines
    path = os.path.join(os.path.dirname(__file__), "..", ".env")
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))
    except FileNotFoundError:
        pass


_load_dotenv()

DB_NAME = os.environ.get("CALCULI_DB_NAME", "calculi")


def _conn(with_db=True):
    kwargs = {}
    if with_db:
        kwargs["database"] = DB_NAME
    host = os.environ.get("CALCULI_DB_HOST")
    if host:
        kwargs["host"] = host
        kwargs["port"] = int(os.environ.get("CALCULI_DB_PORT", "3306"))
    else:
        # socket by default, debian root@localhost doesn't take tcp without a password
        kwargs["unix_socket"] = os.environ.get("CALCULI_DB_SOCKET", "/run/mysqld/mysqld.sock")
    return pymysql.connect(
        user=os.environ.get("CALCULI_DB_USER", "root"),
        password=os.environ.get("CALCULI_DB_PASSWORD", ""),
        autocommit=True,
        **kwargs,
    )


SCHEMA = [
    """CREATE TABLE IF NOT EXISTS profiles (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(64) NOT NULL UNIQUE
    )""",
    """CREATE TABLE IF NOT EXISTS shortcuts (
        id INT AUTO_INCREMENT PRIMARY KEY,
        profile_id INT NOT NULL,
        name VARCHAR(64) NOT NULL,
        hotkey VARCHAR(128) NOT NULL,
        symbol VARCHAR(16) NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_profile_name (profile_id, name),
        UNIQUE KEY uq_profile_hotkey (profile_id, hotkey),
        CONSTRAINT fk_shortcuts_profile FOREIGN KEY (profile_id)
            REFERENCES profiles(id) ON DELETE CASCADE
    )""",
    """CREATE TABLE IF NOT EXISTS symbols (
        symbol VARCHAR(8) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        FULLTEXT KEY ft_name (name)
    )""",
    """CREATE TABLE IF NOT EXISTS settings (
        `key` VARCHAR(64) PRIMARY KEY,
        value VARCHAR(255) NOT NULL
    )""",
]

DEFAULT_PROFILE = "math"

# a few to start with, three-modifier combos to dodge desktop shortcuts
SEED = [
    (DEFAULT_PROFILE, "alpha", "α", "<ctrl>+<alt>+<shift>+a"),
    (DEFAULT_PROFILE, "beta", "β", "<ctrl>+<alt>+<shift>+b"),
    (DEFAULT_PROFILE, "pi", "π", "<ctrl>+<alt>+<shift>+p"),
    (DEFAULT_PROFILE, "sum", "∑", "<ctrl>+<alt>+<shift>+s"),
    (DEFAULT_PROFILE, "integral", "∫", "<ctrl>+<alt>+<shift>+i"),
    (DEFAULT_PROFILE, "sqrt", "√", "<ctrl>+<alt>+<shift>+r"),
]


def _migrate(cur):
    """bring a database made by an older version up to the current schema"""
    # the default collation treats 'a', 'A' and 'á' as the same key
    cur.execute(
        "ALTER TABLE symbols MODIFY symbol VARCHAR(8)"
        " CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL"
    )
    # mysql 8 ignores an inline REFERENCES, so old tables have no foreign key
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.table_constraints"
        " WHERE table_schema = %s AND table_name = 'shortcuts'"
        " AND constraint_type = 'FOREIGN KEY'",
        (DB_NAME,),
    )
    if cur.fetchone()[0] == 0:
        n = cur.execute("DELETE FROM shortcuts WHERE profile_id NOT IN (SELECT id FROM profiles)")
        if n:
            print(f"removed {n} shortcuts left behind by deleted profiles")
        cur.execute(
            "ALTER TABLE shortcuts ADD CONSTRAINT fk_shortcuts_profile"
            " FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE"
        )


def init_db():
    from .symbols import all_symbols

    with _conn(with_db=False) as c, c.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
        cur.execute(f"USE {DB_NAME}")
        for stmt in SCHEMA:
            cur.execute(stmt)
        _migrate(cur)

        rows = all_symbols()
        cur.execute("SELECT COUNT(*) FROM symbols")
        if cur.fetchone()[0] < len(rows):
            n = cur.executemany(
                "INSERT IGNORE INTO symbols (symbol, name) VALUES (%s, %s)", rows
            )
            print(f"seeded {n} symbols")

        cur.execute("INSERT IGNORE INTO profiles (name) VALUES (%s)", (DEFAULT_PROFILE,))
        cur.execute(
            "INSERT IGNORE INTO settings (`key`, value) VALUES ('active_profile', %s)",
            (DEFAULT_PROFILE,),
        )
        cur.execute("INSERT IGNORE INTO settings (`key`, value) VALUES ('always_on', '0')")
        cur.execute("INSERT IGNORE INTO settings (`key`, value) VALUES ('instant_type', '0')")
        cur.execute("SELECT id FROM profiles WHERE name = %s", (DEFAULT_PROFILE,))
        pid = cur.fetchone()[0]
        cur.executemany(
            "INSERT IGNORE INTO shortcuts (profile_id, name, symbol, hotkey)"
            " VALUES (%s, %s, %s, %s)",
            [(pid, n, s, h) for _, n, s, h in SEED],
        )


def list_profiles():
    with _conn() as c, c.cursor() as cur:
        cur.execute("SELECT name FROM profiles ORDER BY name")
        return [r[0] for r in cur.fetchall()]


def add_profile(name):
    with _conn() as c, c.cursor() as cur:
        cur.execute("INSERT INTO profiles (name) VALUES (%s)", (name,))


def remove_profile(name):
    if name == DEFAULT_PROFILE:
        raise ValueError(f"can't remove the default '{DEFAULT_PROFILE}' profile")
    with _conn() as c, c.cursor() as cur:
        cur.execute("DELETE FROM profiles WHERE name = %s", (name,))
        if get_setting("active_profile") == name:
            set_setting("active_profile", DEFAULT_PROFILE)
        return cur.rowcount


def get_active_profile():
    return get_setting("active_profile") or DEFAULT_PROFILE


def set_active_profile(name):
    with _conn() as c, c.cursor() as cur:
        cur.execute("SELECT id FROM profiles WHERE name = %s", (name,))
        if not cur.fetchone():
            raise ValueError(f"no profile named '{name}'")
    set_setting("active_profile", name)


# --- settings ---

def get_setting(key):
    with _conn() as c, c.cursor() as cur:
        cur.execute("SELECT value FROM settings WHERE `key` = %s", (key,))
        row = cur.fetchone()
        return row[0] if row else None


def set_setting(key, value):
    with _conn() as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO settings (`key`, value) VALUES (%s, %s)"
            " ON DUPLICATE KEY UPDATE value = VALUES(value)",
            (key, value),
        )


# --- shortcuts ---

def _profile_id(cur, profile):
    cur.execute("SELECT id FROM profiles WHERE name = %s", (profile,))
    row = cur.fetchone()
    if not row:
        raise ValueError(f"no profile named '{profile}'")
    return row[0]


def list_shortcuts(profile=None):
    with _conn() as c, c.cursor() as cur:
        pid = _profile_id(cur, profile or get_active_profile())
        cur.execute(
            "SELECT name, hotkey, symbol FROM shortcuts WHERE profile_id = %s ORDER BY name",
            (pid,),
        )
        return cur.fetchall()


def add_shortcut(name, symbol, hotkey, profile=None):
    with _conn() as c, c.cursor() as cur:
        pid = _profile_id(cur, profile or get_active_profile())
        cur.execute(
            "INSERT INTO shortcuts (profile_id, name, hotkey, symbol) VALUES (%s, %s, %s, %s)",
            (pid, name, hotkey, symbol),
        )


def remove_shortcut(name, profile=None):
    with _conn() as c, c.cursor() as cur:
        pid = _profile_id(cur, profile or get_active_profile())
        cur.execute(
            "DELETE FROM shortcuts WHERE profile_id = %s AND name = %s", (pid, name)
        )
        return cur.rowcount


def clear_shortcuts(profile=None):
    """remove every shortcut in a profile (used by ai-profile --replace)"""
    with _conn() as c, c.cursor() as cur:
        pid = _profile_id(cur, profile or get_active_profile())
        cur.execute("DELETE FROM shortcuts WHERE profile_id = %s", (pid,))
        return cur.rowcount


def update_shortcut(name, symbol, hotkey, profile=None):
    with _conn() as c, c.cursor() as cur:
        pid = _profile_id(cur, profile or get_active_profile())
        cur.execute(
            "UPDATE shortcuts SET symbol = %s, hotkey = %s"
            " WHERE profile_id = %s AND name = %s",
            (symbol, hotkey, pid, name),
        )
        return cur.rowcount


def export_csv(path, profile=None):
    import csv

    rows = list_shortcuts(profile)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "symbol", "hotkey"])
        for name, hotkey, symbol in rows:
            w.writerow([name, symbol, hotkey])
    return len(rows)


def import_csv(path, profile=None, replace=False):
    import csv

    with open(path, newline="") as f:
        rows = [
            (r["name"].strip(), r["symbol"].strip(), r["hotkey"].strip())
            for r in csv.DictReader(f)
            if r.get("name") and r.get("symbol") and r.get("hotkey")
        ]
    with _conn() as c, c.cursor() as cur:
        pid = _profile_id(cur, profile or get_active_profile())
        if replace:
            cur.execute("DELETE FROM shortcuts WHERE profile_id = %s", (pid,))
        cur.executemany(
            "INSERT INTO shortcuts (profile_id, name, hotkey, symbol) VALUES (%s, %s, %s, %s)"
            " ON DUPLICATE KEY UPDATE symbol = VALUES(symbol), hotkey = VALUES(hotkey)",
            [(pid, n, h, s) for n, s, h in rows],
        )
    return len(rows)


# --- symbols ---

def search_symbols(query, limit=60):
    # AND across words so "greek alpha" works, shortest names first
    words = [w for w in query.split() if w]
    if not words:
        return []
    where = " AND ".join(["UPPER(name) LIKE UPPER(%s)"] * len(words))
    with _conn() as c, c.cursor() as cur:
        cur.execute(
            f"SELECT symbol, name FROM symbols WHERE {where}"
            " ORDER BY LENGTH(name), name LIMIT %s",
            [f"%{w}%" for w in words] + [limit],
        )
        return cur.fetchall()
