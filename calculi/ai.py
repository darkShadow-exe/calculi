import json
import os
import re
import socket
import urllib.error
import urllib.request

# api key lives in ai.env at the project root (like .env for the db)
AI_ENV = os.path.join(os.path.dirname(__file__), "..", "ai.env")


def _load_ai_env():
    # no dotenv dep, just KEY=VALUE lines
    try:
        with open(AI_ENV) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))
    except FileNotFoundError:
        pass


_load_ai_env()

API_BASE = "https://ai.hackclub.com/proxy/v1"
DEFAULT_MODEL = "qwen/qwen3-32b"

# hotkey format: <ctrl>+<alt>+<shift>+a or ctrl+alt+shift+a or just a
_HOTKEY_RE = re.compile(r"^(<?\w+>?(\+\<?\w+>?)*|[a-z0-9<>+\-]+)$")


def get_api_key():
    return os.environ.get("HACKCLUB_API_KEY")


def _is_valid_hotkey(hotkey: str) -> bool:
    """basic sanity check: non-empty, contains at least one key char"""
    if not hotkey or len(hotkey) < 2:
        return False
    # must have at least one letter/digit/f-key token
    tokens = re.findall(r"<?(\w+)>?", hotkey)
    return any(t.isalpha() or t.isdigit() or t.startswith("f") for t in tokens)


def generate_profile(description, model=DEFAULT_MODEL):
    """Ask an LLM to design a shortcut profile from a free-form description.

    Returns a list of dicts: [{"name", "symbol", "hotkey"}, ...]
    Raises RuntimeError on auth, network, or parsing failures.
    """
    api_key = get_api_key()
    if not api_key:
        raise RuntimeError(
            "no HACKCLUB_API_KEY set — add it to ai.env "
            "(e.g. HACKCLUB_API_KEY=sk-...)"
        )

    system = (
        "You are an assistant that creates shortcut profiles for 'calculi', "
        "a global hotkey tool that types math symbols and unicode characters anywhere. "
        "Given a user's description of a profile, output a JSON array of shortcuts. "
        "Each shortcut is an object with keys: "
        "name (short lowercase id, e.g. 'alpha'), "
        "symbol (the single unicode character to type), and "
        "hotkey (e.g. '<ctrl>+<alt>+<shift>+a'). "
        "Use three-modifier combos (<ctrl>+<alt>+<shift>) to avoid clashing with "
        "desktop shortcuts. Pick sensible, mnemonic hotkeys. "
        "Return ONLY the raw JSON array, no markdown fences, no explanation."
    )

    payload = {
        "model": model,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": description},
        ],
    }

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{API_BASE}/chat/completions",
        data=data,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
    except socket.timeout:
        raise RuntimeError("hackclub ai api request timed out (30s)") from None
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"hackclub ai api error {e.code}: {detail}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"hackclub ai api connection error: {e}") from e

    try:
        result = json.loads(body)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"invalid json from ai api: {e}") from e

    try:
        content = result["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as e:
        raise RuntimeError(f"unexpected ai api response format: {e}") from e

    # strip accidental markdown fences if the model added them
    if content.startswith("```"):
        content = re.sub(r"^```\w*\s*|\s*```$", "", content)

    if not content:
        raise RuntimeError("ai returned empty response")

    try:
        shortcuts = json.loads(content)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"ai returned invalid json: {e}") from e

    if not isinstance(shortcuts, list):
        raise RuntimeError("ai response was not a json array")

    # validate / normalize each entry
    cleaned = []
    skipped = []
    for entry in shortcuts:
        if not isinstance(entry, dict):
            skipped.append(entry)
            continue
        name = str(entry.get("name", "")).strip()
        symbol = str(entry.get("symbol", "")).strip()
        hotkey = str(entry.get("hotkey", "")).strip()
        if not (name and symbol and hotkey):
            skipped.append(entry)
            continue
        if not _is_valid_hotkey(hotkey):
            skipped.append(entry)
            continue
        cleaned.append({"name": name, "symbol": symbol, "hotkey": hotkey})

    return cleaned, skipped
