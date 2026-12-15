import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from app.database import ROOT

KEY_FILE = ROOT / ".jwt-key"


def signing_key() -> str:
    key = os.environ.get("JWT_SECRET") or KEY_FILE.read_text(encoding="ascii").strip()
    if len(key.encode()) < 32:
        raise ValueError("Ключ JWT должен содержать минимум 32 байта.")
    return key


def initialize_key() -> None:
    if not os.environ.get("JWT_SECRET") and not KEY_FILE.exists():
        try:
            fd = os.open(KEY_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w", encoding="ascii") as file:
                file.write(secrets.token_hex(32))
    signing_key()


def derive(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=2, maxmem=64*1024*1024)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}.{derive(password, salt).hex()}"


def matches(password: str, stored: str) -> bool:
    salt, hashed = stored.split(".")
    return hmac.compare_digest(derive(password, bytes.fromhex(salt)), bytes.fromhex(hashed))


def issue_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=2)},
                      signing_key(), algorithm="HS256")
