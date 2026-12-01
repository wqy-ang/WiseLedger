"""Hash passwords and manage opaque, expiring sessions for the local server."""

from dataclasses import dataclass
from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

ADMIN_USERNAME = "GPWWY666"
SESSION_COOKIE_NAME = "wiseledger_session"
SESSION_COOKIE_PATH = "/"
SESSION_TTL_SECONDS = 8 * 60 * 60

_passwords = PasswordHasher(type=Type.ID)
_dummy_hash = _passwords.hash("Dummy value for absent accounts")


def hash_password(password: str) -> str:
    return _passwords.hash(password)


def verify_password(password: str, stored_hash: str | None) -> bool:
    try:
        verified = _passwords.verify(stored_hash or _dummy_hash, password)
    except (InvalidHashError, VerificationError):
        return False
    return stored_hash is not None and verified


@dataclass(frozen=True, slots=True)
class AuthSession:
    user_id: int
    expires_at: float


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[bytes, AuthSession] = {}
        self._lock = Lock()

    def create(self, user_id: int) -> str:
        token = token_urlsafe(32)
        token_hash = self._token_hash(token)
        with self._lock:
            now = monotonic()
            expired = [key for key, session in self._sessions.items() if session.expires_at <= now]
            for key in expired:
                del self._sessions[key]
            self._sessions[token_hash] = AuthSession(user_id, now + SESSION_TTL_SECONDS)
        return token

    def user_id(self, token: str) -> int | None:
        token_hash = self._token_hash(token)
        with self._lock:
            session = self._sessions.get(token_hash)
            if session is None:
                return None
            if session.expires_at <= monotonic():
                del self._sessions[token_hash]
                return None
            return session.user_id

    def revoke(self, token: str | None) -> None:
        if not token:
            return
        with self._lock:
            self._sessions.pop(self._token_hash(token), None)

    def revoke_user(self, user_id: int) -> None:
        with self._lock:
            self._sessions = {
                key: session for key, session in self._sessions.items() if session.user_id != user_id
            }

    @staticmethod
    def _token_hash(token: str) -> bytes:
        return sha256(token.encode("utf-8")).digest()


sessions = SessionStore()
