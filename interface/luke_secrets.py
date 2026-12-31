"""Keys the user pasted into Luke (2026-12-18): API keys for the providers and the Hugging Face token.

Kept in the operating system's credential store through the `keyring` package (Windows Credential Manager, macOS
Keychain, the Secret Service on Linux), service name "LUKE". When no usable store is there (keyring missing, or only
its "fail"/"null"/plaintext backends), a file beside this one, `luke_secrets.json`, readable by this user only
(luke_platform.restrict before anything is written into it). Git never sees it (interface/*.json is ignored).

Nothing here prints, logs or returns a secret except get(), which only the code that hands the key to its provider
calls. The page only ever learns is_set(). LUKE_NO_KEYRING=1 forces the file (the tests use it).
"""
import json
import os
import re
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVICE = "LUKE"
FILE = HERE / "luke_secrets.json"
NAMES = ("anthropic_api_key", "openai_api_key", "gemini_api_key", "openrouter_api_key", "compat_api_key", "hf_token",
         "oauth_google_secret")                  # a Google desktop client's secret, if the user pasted one (luke_oauth, 1.3.1)
_LOCK = threading.Lock()
_KR = {"mod": None, "tried": False}


def _keyring():
    """The keyring module when a real credential store backs it, else None."""
    if os.environ.get("LUKE_NO_KEYRING") == "1":
        return None
    if not _KR["tried"]:
        _KR["tried"] = True
        try:
            import keyring
            kr = keyring.get_keyring()
            name = (type(kr).__module__ + "." + type(kr).__name__).lower()
            prio = getattr(kr, "priority", 1)
            if prio is not None and float(prio) > 0 and not any(w in name for w in ("fail", "null", "plaintext")):
                _KR["mod"] = keyring
        except Exception:  # noqa: BLE001  (no keyring, or a store that will not open)
            _KR["mod"] = None
    return _KR["mod"]


def where():
    """'keyring' or 'file': where a key put now would be kept."""
    return "keyring" if _keyring() else "file"


def _read_file():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_file(d):
    if not d:
        try:
            FILE.unlink()
        except OSError:
            pass
        return
    import luke_platform                         # empty file, made private, only then the keys go in (2026-12-19)
    if not luke_platform.write_private(FILE, json.dumps(d)):
        raise OSError("could not make the secrets file private to this user")


def _check_name(name):
    if name not in NAMES and not (isinstance(name, str) and re.fullmatch(r"conn_[0-9a-f]{12}", name)):   # connections (1.2.2)
        raise KeyError("unknown secret")


def get(name):
    """The secret, or "". Only for handing to its provider: never print, log or return it to a page."""
    _check_name(name)
    kr = _keyring()
    if kr:
        try:
            v = kr.get_password(SERVICE, name)
            if v:
                return v
        except Exception:  # noqa: BLE001
            pass
    with _LOCK:
        v = _read_file().get(name)
    return v if isinstance(v, str) else ""


def is_set(name):
    return bool(get(name))


def put(name, value):
    """Keep `value` under `name`. -> 'keyring' | 'file'. Raises OSError when it cannot be kept anywhere."""
    _check_name(name)
    if not isinstance(value, str) or not value:
        raise ValueError("empty")
    kr = _keyring()
    if kr:
        try:
            kr.set_password(SERVICE, name, value)
            with _LOCK:                              # a copy kept in the file before the store was there goes
                d = _read_file()
                if name in d:
                    d.pop(name)
                    _write_file(d)
            return "keyring"
        except Exception:  # noqa: BLE001  (a locked keychain, no Secret Service running…): the file instead
            pass
    with _LOCK:
        d = _read_file()
        d[name] = value
        _write_file(d)
    return "file"


def forget(name):
    """Remove it from both places. -> True when something was removed."""
    _check_name(name)
    gone = False
    kr = _keyring()
    if kr:
        try:
            if kr.get_password(SERVICE, name):
                kr.delete_password(SERVICE, name)
                gone = True
        except Exception:  # noqa: BLE001
            pass
    with _LOCK:
        d = _read_file()
        if name in d:
            d.pop(name)
            _write_file(d)
            gone = True
    return gone


def mask_in(text):
    """`text` with every stored secret replaced by [hidden]: for error lines that may echo a request."""
    text = str(text or "")
    for n in NAMES:
        try:
            v = get(n)
        except Exception:  # noqa: BLE001
            v = ""
        if v and len(v) >= 8:
            text = text.replace(v, "[hidden]")
    return text
