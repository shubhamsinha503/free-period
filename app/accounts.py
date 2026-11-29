"""Optional teacher accounts: email + password, opaque bearer tokens. Data stays private to the teacher."""
import hashlib
import hmac
import re
import secrets
import time
from datetime import timedelta

EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
ITER = 200_000
TOKEN_DAYS = 90
PREF_KEYS = {"lang": str, "theme": str, "rate": (int, float), "remind": str, "name": str}


def hash_pw(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITER)
    return f"pbkdf2${ITER}${salt.hex()}${h.hex()}"


def check_pw(pw: str, stored: str) -> bool:
    try:
        _, it, salt, h = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), int(it))
        return hmac.compare_digest(got.hex(), h)
    except ValueError:
        return False


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()  # only the hash is stored, so a leaked database can't log anyone in


def new_token() -> str:
    return secrets.token_urlsafe(32)


def owner(user_id: int) -> str:
    return f"user-{user_id:08d}"  # data tables key rows by this owner id, the same column anonymous browsers use


def clean_prefs(p: dict) -> dict:
    out = {}
    for k, t in PREF_KEYS.items():
        v = p.get(k)
        if isinstance(v, t) and not isinstance(v, bool):
            out[k] = v[:60] if isinstance(v, str) else max(0.5, min(1.5, float(v)))
    return out


# shortcut: in-memory throttle, resets on restart and isn't shared across workers; move to the DB if run multi-process
_fails: dict[str, list[float]] = {}


def throttled(email: str) -> bool:
    recent = [t for t in _fails.get(email, []) if time.time() - t < 900]
    _fails[email] = recent
    return len(recent) >= 5


def record_fail(email: str):
    _fails.setdefault(email, []).append(time.time())


def token_expired(created_iso: str, now) -> bool:
    from datetime import datetime
    return now - datetime.fromisoformat(created_iso) > timedelta(days=TOKEN_DAYS)
