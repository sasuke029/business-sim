"""Passwords, tokens, CSRF and two-factor codes.

Nothing here invents cryptography: passwords use Argon2id (argon2-cffi), random
values come from `secrets`, two-factor codes are standard TOTP (pyotp) and the
two-factor secrets are encrypted with Fernet (cryptography).
"""
import base64
import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime, timezone

import pyotp
import requests
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from .settings import get_settings

log = logging.getLogger("bizsim.security")

_hasher = PasswordHasher()                    # Argon2id with the library's current recommended parameters
_DUMMY_HASH = _hasher.hash("a password nobody has")


# ---------------------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Checks a password. With no hash (unknown email) it still does the same work, so the
    response time does not reveal whether an account exists."""
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def is_breached(password: str) -> bool:
    """True if the password is in Have I Been Pwned's list of breached passwords.
    Only the first 5 characters of its SHA-1 hash leave the server (k-anonymity), with padding
    on. If the service cannot be reached the check is skipped rather than blocking sign-up."""
    digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()      # noqa: S324 - required by the API
    prefix, suffix = digest[:5], digest[5:]
    try:
        r = requests.get(f"https://api.pwnedpasswords.com/range/{prefix}", timeout=3,
                         headers={"Add-Padding": "true", "User-Agent": "business-sim"})
        r.raise_for_status()
    except requests.RequestException as e:
        log.warning("breached-password check skipped: %s", e)
        return False
    for line in r.text.splitlines():
        found, _, count = line.partition(":")
        if found == suffix and int(count or 0) > 0:
            return True
    return False


def password_problems(password: str, email: str = "", name: str = "") -> list[str]:
    """What is wrong with a new password, in plain words. Empty when it is fine.
    Length and guessability matter; character-class rules ("must contain a symbol") do not."""
    s = get_settings()
    if len(password) < s.password_min_length:
        return [f"Use at least {s.password_min_length} characters. A few unrelated words work well."]
    if len(password) > 128:
        return ["Use at most 128 characters."]
    lower = password.lower()
    local = email.split("@")[0].lower()
    if len(local) >= 4 and local in lower:
        return ["Don't use your email address in your password."]
    if any(len(part) >= 4 and part in lower for part in name.lower().split()):
        return ["Don't use your name in your password."]
    from zxcvbn import zxcvbn
    result = zxcvbn(password[:100], user_inputs=[email, local, name, "business-sim", "bizsim", "business", "simulation"])
    if result["score"] < 3:
        warning = result["feedback"].get("warning") or "It would be easy to guess."
        return [f"This password is too easy to guess. {warning.rstrip('.')}. Try a longer phrase of unrelated words."]
    if s.check_breached_passwords and is_breached(password):
        return ["This password has appeared in a data breach, so attackers try it. Choose a different one."]
    return []


# ---------------------------------------------------------------------------- tokens
def new_token() -> str:
    """A random token for a cookie or an email link (256 bits)."""
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    """What the database stores instead of the token, so a database leak cannot be used to log in."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _key(purpose: str) -> bytes:
    secret = get_settings().secret_key
    if not secret:
        raise RuntimeError("BIZSIM_SECRET_KEY is not set")
    return hmac.new(secret.encode("utf-8"), purpose.encode("utf-8"), hashlib.sha256).digest()


def csrf_token(session_key: str) -> str:
    """A CSRF token tied to the current session (or to no session: '')."""
    raw = secrets.token_urlsafe(18)
    sig = hmac.new(_key("csrf"), f"{raw}.{session_key}".encode(), hashlib.sha256).hexdigest()[:32]
    return f"{raw}.{sig}"


def csrf_valid(token: str | None, session_key: str) -> bool:
    if not token or "." not in token:
        return False
    raw, sig = token.rsplit(".", 1)
    expected = hmac.new(_key("csrf"), f"{raw}.{session_key}".encode(), hashlib.sha256).hexdigest()[:32]
    return hmac.compare_digest(sig, expected)


# ---------------------------------------------------------------------------- two-factor (TOTP)
def _fernet() -> Fernet:
    return Fernet(base64.urlsafe_b64encode(_key("totp-secret")))


def new_totp_secret() -> str:
    return pyotp.random_base32()


def encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt_secret(stored: str) -> str | None:
    try:
        return _fernet().decrypt(stored.encode()).decode()
    except InvalidToken:
        return None


def totp_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name="business-sim")


def check_totp(secret: str, code: str, last_step: int | None) -> int | None:
    """The time step the code belongs to if it is right and has not been used before, else None.
    Accepts the code before and after the current one, for clocks that are a little off."""
    code = re.sub(r"\s", "", code or "")
    if not re.fullmatch(r"\d{6}", code):
        return None
    totp = pyotp.TOTP(secret)
    now_step = int(datetime.now(timezone.utc).timestamp()) // totp.interval
    for step in (now_step - 1, now_step, now_step + 1):
        if hmac.compare_digest(totp.generate_otp(step), code) and (last_step is None or step > last_step):
            return step
    return None


def new_recovery_codes(n: int = 10) -> list[str]:
    """Codes like 'k7m2-9xqd' for when the phone is lost. Each works once."""
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"          # no 0/o, 1/l/i
    return ["-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(2)) for _ in range(n)]


def normalise_recovery_code(code: str) -> str:
    c = re.sub(r"[^a-z0-9]", "", (code or "").lower())
    return f"{c[:4]}-{c[4:]}" if len(c) == 8 else ""
