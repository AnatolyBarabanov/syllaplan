"""
Syllentra - profiles: sign-in and where each person's data is kept.

Two places to keep data, same interface:

  * LocalBackend    - files in profiles/ next to the app (running on your own computer).
                      profiles/accounts.json holds names, password hashes and sign-in tokens;
                      profiles/<id>.json holds that person's Syllentra state.
  * SupabaseBackend - one row per profile in a Supabase (Postgres) table, used when the app is
                      hosted (Streamlit Community Cloud's disk is wiped on every restart).
                      Chosen automatically when .streamlit/secrets.toml has a [supabase] section.

Passwords are never stored: only a salted PBKDF2-SHA256 hash. "Keep me signed in" stores a
random token in a browser cookie and only the token's SHA-256 hash on the server.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).parent
PROFILE_DIR = BASE / "profiles"
TABLE = "syllaplan_profiles"
COOKIE = "syllaplan_auth"
TOKEN_DAYS = 30
ITERATIONS = 200_000


# ---------------------------------------------------------------------------
# Passwords and tokens
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt, digest = stored.split("$")
    except (ValueError, AttributeError):
        return False
    if algo != "pbkdf2_sha256":
        return False
    test = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iters))
    return hmac.compare_digest(test.hex(), digest)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def profile_id(name: str) -> str:
    """'Anatoly B.' -> 'anatoly-b' (the name is matched without case or punctuation)."""
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")[:40]


def password_problem(password: str) -> str | None:
    if len(password) < 8:
        return "Use at least 8 characters."
    if password.isdigit() or password.isalpha():
        return "Mix letters with numbers or symbols."
    return None


# ---------------------------------------------------------------------------
# Backends
# ---------------------------------------------------------------------------

class LocalBackend:
    """Profiles as files on this computer."""
    where = "on this computer (profiles folder)"

    def __init__(self, folder: Path = PROFILE_DIR):
        self.folder = folder

    def _accounts_file(self) -> Path:
        return self.folder / "accounts.json"

    def _accounts(self) -> dict:
        f = self._accounts_file()
        if not f.exists():
            return {}
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def _write_accounts(self, accounts: dict) -> None:
        self.folder.mkdir(exist_ok=True)
        self._accounts_file().write_text(json.dumps(accounts, indent=1), encoding="utf-8")

    def count(self) -> int:
        return len(self._accounts())

    def get(self, pid: str) -> dict | None:
        acc = self._accounts().get(pid)
        return {**acc, "id": pid} if acc else None

    def put(self, account: dict) -> None:
        accounts = self._accounts()
        accounts[account["id"]] = {k: v for k, v in account.items() if k != "id"}
        self._write_accounts(accounts)

    def delete(self, pid: str) -> None:
        accounts = self._accounts()
        accounts.pop(pid, None)
        self._write_accounts(accounts)
        (self.folder / f"{pid}.json").unlink(missing_ok=True)

    def load_state(self, pid: str) -> dict | None:
        f = self.folder / f"{pid}.json"
        if not f.exists():
            return None
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None

    def save_state(self, pid: str, state: dict) -> None:
        self.folder.mkdir(exist_ok=True)
        (self.folder / f"{pid}.json").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")


class SupabaseBackend:
    """Profiles as rows of one Supabase table (see DEPLOY.md for the table).
    Uses the service key, which stays on the server: it is read from Streamlit secrets and never sent to browsers."""
    where = "online (Supabase)"

    def __init__(self, url: str, key: str):
        import requests                      # only needed when hosted
        self.http = requests.Session()
        self.base = url.rstrip("/") + f"/rest/v1/{TABLE}"
        self.http.headers.update({"apikey": key, "Content-Type": "application/json"})
        if key.startswith("eyJ"):            # legacy service_role key (a JWT); new sb_secret_ keys go in apikey only
            self.http.headers["Authorization"] = f"Bearer {key}"

    def _get(self, pid: str, columns: str) -> dict | None:
        r = self.http.get(self.base, params={"id": f"eq.{pid}", "select": columns}, timeout=15)
        r.raise_for_status()
        rows = r.json()
        return rows[0] if rows else None

    def count(self) -> int:
        r = self.http.get(self.base, params={"select": "id"}, headers={"Prefer": "count=exact", "Range": "0-0"}, timeout=15)
        r.raise_for_status()
        total = r.headers.get("Content-Range", "*/0").split("/")[-1]
        return int(total) if total.isdigit() else len(r.json())

    def get(self, pid: str) -> dict | None:
        row = self._get(pid, "id,name,pw_hash,tokens,created")
        if not row:
            return None
        return {"id": row["id"], "name": row["name"], "pw_hash": row["pw_hash"], "tokens": row.get("tokens") or {},
                "created": row.get("created")}

    def put(self, account: dict) -> None:
        body = {"id": account["id"], "name": account["name"], "pw_hash": account["pw_hash"],
                "tokens": account.get("tokens", {}), "created": account.get("created")}
        r = self.http.post(self.base, data=json.dumps(body),
                           headers={"Prefer": "resolution=merge-duplicates,return=minimal"}, timeout=15)
        r.raise_for_status()

    def delete(self, pid: str) -> None:
        self.http.delete(self.base, params={"id": f"eq.{pid}"}, timeout=15).raise_for_status()

    def load_state(self, pid: str) -> dict | None:
        row = self._get(pid, "state")
        return row.get("state") if row else None

    def save_state(self, pid: str, state: dict) -> None:
        r = self.http.patch(self.base, params={"id": f"eq.{pid}"},
                            data=json.dumps({"state": state, "updated_at": _now().isoformat()}),
                            headers={"Prefer": "return=minimal"}, timeout=20)
        r.raise_for_status()


def make_backend(secrets_obj) -> LocalBackend | SupabaseBackend:
    """Supabase when the secrets have [supabase] url + key, otherwise files on this computer."""
    try:
        sb = secrets_obj.get("supabase") if secrets_obj is not None else None
    except Exception:                        # no secrets file at all
        sb = None
    if sb and sb.get("url") and sb.get("key"):
        return SupabaseBackend(sb["url"], sb["key"])
    return LocalBackend()


# ---------------------------------------------------------------------------
# Account actions (same for both backends)
# ---------------------------------------------------------------------------

def create(backend, name: str, password: str) -> dict:
    """New profile. Raises ValueError with a message for the screen."""
    name = name.strip()
    pid = profile_id(name)
    if len(pid) < 2:
        raise ValueError("Use a name with at least 2 letters.")
    problem = password_problem(password)
    if problem:
        raise ValueError(problem)
    if backend.get(pid):
        raise ValueError("That name is taken. Sign in, or pick another name.")
    account = {"id": pid, "name": name, "pw_hash": hash_password(password), "tokens": {},
               "created": _now().isoformat(timespec="seconds")}
    backend.put(account)
    return account


def sign_in(backend, name: str, password: str) -> dict | None:
    account = backend.get(profile_id(name))
    if account and check_password(password, account["pw_hash"]):
        return account
    if not account:
        check_password(password, hash_password("timing"))   # same work whether or not the name exists
    return None


def change_password(backend, pid: str, old: str, new: str) -> None:
    account = backend.get(pid)
    if not account or not check_password(old, account["pw_hash"]):
        raise ValueError("The current password isn't right.")
    problem = password_problem(new)
    if problem:
        raise ValueError(problem)
    account["pw_hash"] = hash_password(new)
    account["tokens"] = {}                   # signs out every other device
    backend.put(account)


def new_token(backend, pid: str) -> str:
    """'Keep me signed in': a random token for the browser cookie; only its hash is kept."""
    account = backend.get(pid)
    token = secrets.token_urlsafe(32)
    now = _now()
    tokens = {h: exp for h, exp in (account.get("tokens") or {}).items() if exp > now.isoformat()}
    tokens[_token_hash(token)] = (now + timedelta(days=TOKEN_DAYS)).isoformat()
    account["tokens"] = dict(sorted(tokens.items(), key=lambda kv: kv[1])[-10:])   # at most 10 devices
    backend.put(account)
    return f"{pid}:{token}"


def from_cookie(backend, value: str | None) -> dict | None:
    if not value or ":" not in value:
        return None
    pid, token = value.split(":", 1)
    account = backend.get(pid)
    if not account:
        return None
    exp = (account.get("tokens") or {}).get(_token_hash(token))
    return account if exp and exp > _now().isoformat() else None


def forget_token(backend, value: str | None) -> None:
    if not value or ":" not in value:
        return
    pid, token = value.split(":", 1)
    account = backend.get(pid)
    if account and _token_hash(token) in (account.get("tokens") or {}):
        account["tokens"].pop(_token_hash(token))
        backend.put(account)


def sign_out_everywhere(backend, pid: str) -> None:
    account = backend.get(pid)
    if account:
        account["tokens"] = {}
        backend.put(account)
