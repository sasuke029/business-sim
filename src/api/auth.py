"""Accounts: sign-up, email verification, log-in (with optional two-factor), sessions,
password reset and change, and the dependencies other endpoints use to know who is asking.

Sessions: a random token in an HttpOnly cookie (scripts in the page cannot read it);
the database stores only its SHA-256. Every request that changes something must
carry an X-CSRF-Token header matching the readable bizsim_csrf cookie, and that
token is signed for the current session, so another website cannot make a
logged-in browser act on its behalf.
"""
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone

from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from . import mail, ratelimit, security
from .db import get_session
from .models import AuditEvent, Business, EmailToken, ImpressionRun, Simulation, User, UserSession
from .settings import get_settings

log = logging.getLogger("bizsim.auth")

SESSION_COOKIE = "bizsim_session"
CSRF_COOKIE = "bizsim_csrf"
CSRF_HEADER = "X-CSRF-Token"
PENDING_MINUTES = 5            # time to type the two-factor code after the password
VERIFY_HOURS = 24
RESET_MINUTES = 60
TWO_FACTOR_MAX_TRIES = 10      # codes per account in the window below, across log-ins
TWO_FACTOR_WINDOW_MINUTES = 15
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


class Problem(Exception):
    """An error the web app can act on: `code` says what kind, `detail` says it in words."""

    def __init__(self, status: int, detail: str, code: str, problems: list[str] | None = None,
                 headers: dict | None = None):
        super().__init__(detail)
        self.status, self.detail, self.code = status, detail, code
        self.problems, self.headers = problems or [], headers or {}

    def response(self) -> JSONResponse:
        body = {"detail": self.detail, "code": self.code}
        if self.problems:
            body["problems"] = self.problems
        return JSONResponse(status_code=self.status, content=body, headers=self.headers)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(dt: datetime | None) -> datetime | None:
    """SQLite returns times without a time zone; they are UTC."""
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def client_ip(request: Request) -> str:
    return (request.client.host if request.client else "")[:64]


def audit(db: Session, event: str, request: Request | None = None, user: User | None = None,
          actor: User | None = None, email: str = "", **detail) -> None:
    db.add(AuditEvent(event=event, user_id=user.id if user else None, actor_id=actor.id if actor else None,
                      email=(email or (user.email if user else ""))[:254],
                      ip=client_ip(request) if request else "", detail=detail or None))


def limit(key: str, max_hits: int, window_seconds: int, message: str) -> None:
    count, retry = ratelimit.hit(key, window_seconds)
    if count > max_hits:
        minutes = max(1, round(retry / 60))
        raise Problem(429, f"{message} Try again in {minutes} minute{'s' if minutes != 1 else ''}.", "rate_limited",
                      headers={"Retry-After": str(retry)})


def normalise_email(email: str) -> str:
    try:
        return validate_email(email.strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        raise Problem(422, "Some details need fixing.", "invalid", ["Enter a valid email address, like name@example.com."])


def login_email(email: str) -> str:
    """The email the way sign-up stored it. Anything that isn't a valid address can't match an
    account, so it is only lower-cased (it still counts towards the lock-out for that text)."""
    try:
        return normalise_email(email)
    except Problem:
        return email.strip().lower()[:254]


def clean_name(name: str) -> str:
    name = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", "", name or "")).strip()
    if not name:
        raise Problem(422, "Some details need fixing.", "invalid", ["Enter your name."])
    if len(name) > 100:
        raise Problem(422, "Some details need fixing.", "invalid", ["Use at most 100 characters for your name."])
    return name


# ---------------------------------------------------------------------------- cookies and sessions
def _cookie(response: Response, name: str, value: str, http_only: bool, max_age: int | None) -> None:
    response.set_cookie(name, value, max_age=max_age, httponly=http_only, secure=get_settings().cookie_secure,
                        samesite="lax" if http_only else "strict", path="/")


def set_csrf(response: Response, session_key: str) -> str:
    token = security.csrf_token(session_key)
    _cookie(response, CSRF_COOKIE, token, http_only=False, max_age=None)
    return token


def start_session(db: Session, request: Request, response: Response, user: User, two_factor_passed: bool) -> None:
    """A new session with a new token: never reuse the one the browser came with (session fixation)."""
    old = request.cookies.get(SESSION_COOKIE)
    if old:
        db.execute(delete(UserSession).where(UserSession.id == security.token_hash(old)))
    s = get_settings()
    token = security.new_token()
    lifetime = timedelta(days=s.session_max_days) if two_factor_passed else timedelta(minutes=PENDING_MINUTES)
    db.add(UserSession(id=security.token_hash(token), user_id=user.id, two_factor_passed=two_factor_passed,
                       expires_at=utcnow() + lifetime, ip=client_ip(request),
                       user_agent=(request.headers.get("user-agent") or "")[:300]))
    _cookie(response, SESSION_COOKIE, token, http_only=True,
            max_age=int(lifetime.total_seconds()) if two_factor_passed else None)
    set_csrf(response, security.token_hash(token))


def end_session(db: Session, request: Request, response: Response) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        db.execute(delete(UserSession).where(UserSession.id == security.token_hash(token)))
    response.delete_cookie(SESSION_COOKIE, path="/")
    set_csrf(response, "")


def load_session(request: Request, db: Session) -> UserSession | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    sess = db.get(UserSession, security.token_hash(token))
    if sess is None:
        return None
    now = utcnow()
    idle = timedelta(days=get_settings().session_idle_days)
    if aware(sess.expires_at) <= now or (sess.two_factor_passed and aware(sess.last_seen_at) + idle <= now):
        db.delete(sess)
        db.commit()
        return None
    if not sess.user.is_active:
        return None
    if now - aware(sess.last_seen_at) > timedelta(minutes=5):        # not on every request
        sess.last_seen_at = now
        db.commit()
    return sess


# ---------------------------------------------------------------------------- dependencies
def optional_user(request: Request, db: Session = Depends(get_session)) -> User | None:
    sess = load_session(request, db)
    return sess.user if sess and sess.two_factor_passed else None


def current_user(request: Request, db: Session = Depends(get_session)) -> User:
    user = optional_user(request, db)
    if user is None:
        raise Problem(401, "Log in to continue.", "not_logged_in")
    return user


def active_user(user: User = Depends(current_user)) -> User:
    """Logged in, and an admin has two-factor turned on."""
    if user.is_admin and not user.totp_enabled:
        raise Problem(403, "Admins must turn on two-factor sign-in before doing anything else.", "two_factor_required")
    return user


def verified_user(user: User = Depends(active_user)) -> User:
    if user.email_verified_at is None:
        raise Problem(403, "Confirm your email address first. Check your inbox for the link, or send a new one.",
                      "email_not_verified")
    return user


def admin_user(user: User = Depends(active_user)) -> User:
    if not user.is_admin:
        raise Problem(403, "Only admins can do this.", "admins_only")
    return user


def csrf_check(request: Request) -> None:
    """Every request that changes something needs the CSRF header (checked for all of /api)."""
    if request.method not in UNSAFE:
        return
    session_cookie = request.cookies.get(SESSION_COOKIE)
    key = security.token_hash(session_cookie) if session_cookie else ""
    header = request.headers.get(CSRF_HEADER)
    if not header or header != request.cookies.get(CSRF_COOKIE) or not security.csrf_valid(header, key):
        raise Problem(403, "Your session token is missing or out of date. Reload the page and try again.", "csrf")


# ---------------------------------------------------------------------------- limits
def usage(db: Session, user: User) -> dict:
    """How many simulations and first-impressions runs the user started in the last 24 hours."""
    since = utcnow() - timedelta(hours=24)
    s = get_settings()
    out = {}
    for kind, model, own, default in (("simulations", Simulation, user.daily_simulations, s.daily_simulations),
                                      ("impressions", ImpressionRun, user.daily_impressions, s.daily_impressions)):
        rows = db.scalars(select(model.created_at).where(model.created_by == user.id, model.created_at >= since)
                          .order_by(model.created_at)).all()
        lim = None if user.is_admin else (own if own is not None else default)
        resets = (aware(rows[0]) + timedelta(hours=24)).isoformat() if rows else None
        out[kind] = {"used": len(rows), "limit": lim, "resets_at": resets}
    return out


def check_limit(db: Session, user: User, kind: str) -> None:
    u = usage(db, user)[kind]
    if u["limit"] is not None and u["used"] >= u["limit"]:
        what = "simulations" if kind == "simulations" else "first-impressions runs"
        when = datetime.fromisoformat(u["resets_at"]) if u["resets_at"] else utcnow()
        minutes = max(1, int((when - utcnow()).total_seconds() // 60))
        wait = f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"
        raise Problem(429, f"You've used all {u['limit']} {what} for the last 24 hours. The next one is free in {wait}. "
                           "Ask the admin if you need more.", "limit_reached")


# ---------------------------------------------------------------------------- schemas
class SignupIn(BaseModel):
    email: str = Field(max_length=254)
    name: str = Field(max_length=200)
    password: str = Field(max_length=256)


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class CodeIn(BaseModel):
    code: str = Field(max_length=20, description="A 6-digit code from the authenticator app, or a recovery code")


class EmailIn(BaseModel):
    email: str = Field(max_length=254)


class TokenIn(BaseModel):
    token: str = Field(max_length=100)


class ResetIn(BaseModel):
    token: str = Field(max_length=100)
    password: str = Field(max_length=256)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)


class PasswordIn(BaseModel):
    password: str = Field(max_length=256)


class DisableTwoFactorIn(BaseModel):
    password: str = Field(max_length=256)
    code: str = Field(max_length=20)


class NameIn(BaseModel):
    name: str = Field(max_length=200)


class Usage(BaseModel):
    used: int
    limit: int | None
    resets_at: str | None


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    is_admin: bool
    email_verified: bool
    two_factor_enabled: bool
    two_factor_required: bool          # an admin who has not turned it on yet
    recovery_codes_left: int
    created_at: datetime
    usage: dict[str, Usage]


class LoginOut(BaseModel):
    two_factor_required: bool
    user: MeOut | None = None


class Message(BaseModel):
    detail: str


class TwoFactorSetupOut(BaseModel):
    secret: str
    otpauth_uri: str
    qr_svg_data_uri: str


class RecoveryCodesOut(BaseModel):
    recovery_codes: list[str]


def me_out(db: Session, user: User) -> MeOut:
    return MeOut(id=user.id, email=user.email, name=user.name, is_admin=user.is_admin,
                 email_verified=user.email_verified_at is not None, two_factor_enabled=user.totp_enabled,
                 two_factor_required=user.is_admin and not user.totp_enabled,
                 recovery_codes_left=len(user.recovery_codes or []), created_at=user.created_at,
                 usage=usage(db, user))


def _new_email_token(db: Session, user: User, purpose: str, lifetime: timedelta) -> str:
    db.execute(update(EmailToken).where(EmailToken.user_id == user.id, EmailToken.purpose == purpose,
                                        EmailToken.used_at.is_(None)).values(used_at=utcnow()))
    token = security.new_token()
    db.add(EmailToken(user_id=user.id, purpose=purpose, token_hash=security.token_hash(token),
                      expires_at=utcnow() + lifetime))
    return token


def _use_email_token(db: Session, token: str, purpose: str) -> User:
    row = db.scalar(select(EmailToken).where(EmailToken.token_hash == security.token_hash(token or ""),
                                             EmailToken.purpose == purpose))
    if row is None or row.used_at is not None or aware(row.expires_at) <= utcnow():
        what = "confirmation" if purpose == "verify_email" else "reset"
        raise Problem(400, f"This {what} link is invalid or has expired. Ask for a new one.", "invalid_token")
    row.used_at = utcnow()
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise Problem(400, "This link is invalid or has expired. Ask for a new one.", "invalid_token")
    return user


# ---------------------------------------------------------------------------- endpoints
router = APIRouter(prefix="/api/v1/auth", tags=["accounts"])
GENERIC_LOGIN_FAIL = "That email and password don't match an account."


@router.get("/csrf", response_model=Message, summary="Set the CSRF cookie (the web app calls this first)")
def get_csrf(request: Request, response: Response):
    cookie = request.cookies.get(SESSION_COOKIE)
    set_csrf(response, security.token_hash(cookie) if cookie else "")
    return Message(detail="ok")


@router.post("/signup", status_code=202, response_model=Message, summary="Create an account (sends a confirmation email)")
def signup(body: SignupIn, request: Request, db: Session = Depends(get_session)):
    limit(f"signup:ip:{client_ip(request)}", 10, 3600, "Too many sign-ups from this network.")
    email = normalise_email(body.email)
    name = clean_name(body.name)
    problems = security.password_problems(body.password, email, name)
    if problems:
        raise Problem(422, "Choose a stronger password.", "weak_password", problems)
    done = Message(detail=f"We've sent an email to {email}. Open the link in it to confirm your address, then log in.")
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        security.hash_password(body.password)            # same work as a new account, so timing reveals nothing
        count, _ = ratelimit.hit(f"mail:{email}", 3600)
        if count <= 3:
            if existing.email_verified_at is None and existing.is_active:
                mail.verify_email(email, existing.name, _new_email_token(db, existing, "verify_email",
                                                                          timedelta(hours=VERIFY_HOURS)))
            else:
                mail.already_registered(email, existing.name)
        audit(db, "signup_existing_email", request, user=existing)
        db.commit()
        return done
    user = User(email=email, name=name, password_hash=security.hash_password(body.password))
    db.add(user)
    db.flush()
    token = _new_email_token(db, user, "verify_email", timedelta(hours=VERIFY_HOURS))
    audit(db, "signup", request, user=user)
    db.commit()
    ratelimit.hit(f"mail:{email}", 3600)
    mail.verify_email(email, name, token)
    return done


@router.post("/verify-email", response_model=Message, summary="Confirm an email address with the link's token")
def verify_email(body: TokenIn, request: Request, db: Session = Depends(get_session)):
    limit(f"verify:ip:{client_ip(request)}", 30, 3600, "Too many attempts.")
    user = _use_email_token(db, body.token, "verify_email")
    if user.email_verified_at is None:
        user.email_verified_at = utcnow()
        audit(db, "email_verified", request, user=user)
    db.commit()
    return Message(detail="Your email address is confirmed.")


@router.post("/resend-verification", status_code=202, response_model=Message, summary="Send the confirmation email again")
def resend_verification(body: EmailIn, request: Request, db: Session = Depends(get_session)):
    limit(f"resend:ip:{client_ip(request)}", 10, 3600, "Too many emails requested from this network.")
    email = normalise_email(body.email)
    count, _ = ratelimit.hit(f"mail:{email}", 3600)
    user = db.scalar(select(User).where(User.email == email))
    if count <= 3 and user is not None and user.is_active and user.email_verified_at is None:
        mail.verify_email(email, user.name, _new_email_token(db, user, "verify_email", timedelta(hours=VERIFY_HOURS)))
        db.commit()
    return Message(detail=f"If {email} has an account that still needs confirming, we've sent a new link.")


@router.post("/login", response_model=LoginOut, summary="Log in with email and password")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_session)):
    s = get_settings()
    ip = client_ip(request)
    limit(f"login:ip:{ip}", 50, 900, "Too many log-in attempts from this network.")
    email = login_email(body.email)
    fails, retry = ratelimit.peek(f"login:fail:{email}")      # same for every email, real or not
    if fails >= s.login_max_failures:
        minutes = max(1, round(retry / 60))
        raise Problem(429, f"Too many wrong passwords for this email. Try again in {minutes} minute"
                           f"{'s' if minutes != 1 else ''}, or reset your password.", "locked",
                      headers={"Retry-After": str(retry)})
    user = db.scalar(select(User).where(User.email == email))
    if not security.verify_password(user.password_hash if user else None, body.password):
        count, _ = ratelimit.hit(f"login:fail:{email}", s.lockout_minutes * 60)
        audit(db, "login_failed", request, user=user, email=email)
        if user is not None and count == s.login_max_failures:
            audit(db, "login_locked", request, user=user)
        db.commit()
        raise Problem(401, GENERIC_LOGIN_FAIL, "bad_credentials")
    if not user.is_active:
        audit(db, "login_inactive", request, user=user)
        db.commit()
        raise Problem(403, "This account has been turned off. Contact the administrator.", "inactive")
    ratelimit.clear(f"login:fail:{email}")
    if security.needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(body.password)
    start_session(db, request, response, user, two_factor_passed=not user.totp_enabled)
    if user.totp_enabled:
        audit(db, "login_password_ok", request, user=user)
        db.commit()
        return LoginOut(two_factor_required=True)
    user.last_login_at = utcnow()
    audit(db, "login", request, user=user)
    db.commit()
    return LoginOut(two_factor_required=False, user=me_out(db, user))


def _check_second_factor(db: Session, user: User, code: str) -> str | None:
    """'totp' or 'recovery' if the code is right, else None."""
    secret = security.decrypt_secret(user.totp_secret) if user.totp_secret else None
    if secret:
        step = security.check_totp(secret, code, user.totp_last_step)
        if step is not None:
            user.totp_last_step = step
            return "totp"
    rc = security.normalise_recovery_code(code)
    if rc and security.token_hash(rc) in (user.recovery_codes or []):
        user.recovery_codes = [h for h in user.recovery_codes if h != security.token_hash(rc)]
        return "recovery"
    return None


@router.post("/login/two-factor", response_model=LoginOut, summary="Finish logging in with a two-factor code")
def login_two_factor(body: CodeIn, request: Request, response: Response, db: Session = Depends(get_session)):
    sess = load_session(request, db)
    if sess is None or sess.two_factor_passed:
        raise Problem(401, "Your log-in took too long. Enter your email and password again.", "login_expired")
    count, _ = ratelimit.hit(f"2fa:{sess.id}", PENDING_MINUTES * 60)
    user = sess.user
    if count > 5:
        db.delete(sess)
        audit(db, "two_factor_too_many", request, user=user)
        db.commit()
        raise Problem(429, "Too many wrong codes. Enter your email and password again.", "login_expired")
    # Logging in again gives a new half-finished session, so also count codes per account:
    # someone who knows the password can't keep starting over to guess more codes.
    tries, retry = ratelimit.hit(f"2fa:user:{user.id}", TWO_FACTOR_WINDOW_MINUTES * 60)
    if tries > TWO_FACTOR_MAX_TRIES:
        db.delete(sess)
        audit(db, "two_factor_locked", request, user=user)
        db.commit()
        minutes = max(1, round(retry / 60))
        raise Problem(429, f"Too many codes tried for this account. Try again in {minutes} minute"
                           f"{'s' if minutes != 1 else ''}, or use a recovery code then.", "two_factor_locked",
                      headers={"Retry-After": str(retry)})
    how = _check_second_factor(db, user, body.code)
    if how is None:
        audit(db, "two_factor_failed", request, user=user)
        db.commit()
        raise Problem(401, "That code isn't right. Check the time on your phone, or use a recovery code.", "bad_code")
    ratelimit.clear(f"2fa:user:{user.id}")
    start_session(db, request, response, user, two_factor_passed=True)
    user.last_login_at = utcnow()
    audit(db, "login", request, user=user, second_factor=how)
    db.commit()
    if how == "recovery":
        mail.security_notice(user.email, user.name, "a recovery code was used to log in")
    return LoginOut(two_factor_required=False, user=me_out(db, user))


@router.post("/logout", response_model=Message, summary="Log out of this browser")
def logout(request: Request, response: Response, db: Session = Depends(get_session)):
    sess = load_session(request, db)
    end_session(db, request, response)
    if sess:
        audit(db, "logout", request, user=sess.user)
    db.commit()
    return Message(detail="You're logged out.")


@router.post("/logout-everywhere", response_model=Message, summary="Log out of every browser and device")
def logout_everywhere(request: Request, response: Response, user: User = Depends(current_user),
                      db: Session = Depends(get_session)):
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    end_session(db, request, response)
    audit(db, "logout_everywhere", request, user=user)
    db.commit()
    return Message(detail="You're logged out everywhere.")


@router.get("/me", response_model=MeOut, summary="Who is logged in")
def me(user: User = Depends(current_user), db: Session = Depends(get_session)):
    return me_out(db, user)


@router.patch("/me", response_model=MeOut, summary="Change your name")
def update_me(body: NameIn, user: User = Depends(current_user), db: Session = Depends(get_session)):
    user.name = clean_name(body.name)
    db.commit()
    return me_out(db, user)


@router.post("/forgot-password", status_code=202, response_model=Message, summary="Email a password reset link")
def forgot_password(body: EmailIn, request: Request, db: Session = Depends(get_session)):
    limit(f"forgot:ip:{client_ip(request)}", 10, 3600, "Too many emails requested from this network.")
    email = normalise_email(body.email)
    count, _ = ratelimit.hit(f"mail:{email}", 3600)
    user = db.scalar(select(User).where(User.email == email))
    if count <= 3 and user is not None and user.is_active:
        mail.reset_password(email, user.name, _new_email_token(db, user, "reset_password", timedelta(minutes=RESET_MINUTES)))
        audit(db, "password_reset_requested", request, user=user)
        db.commit()
    return Message(detail=f"If {email} has an account, we've sent a link to reset the password. It expires in 1 hour.")


@router.post("/reset-password", response_model=Message, summary="Choose a new password with the link's token")
def reset_password(body: ResetIn, request: Request, db: Session = Depends(get_session)):
    limit(f"reset:ip:{client_ip(request)}", 30, 3600, "Too many attempts.")
    row = db.scalar(select(EmailToken).where(EmailToken.token_hash == security.token_hash(body.token or ""),
                                             EmailToken.purpose == "reset_password"))
    if row is None or row.used_at is not None or aware(row.expires_at) <= utcnow():
        raise Problem(400, "This reset link is invalid or has expired. Ask for a new one.", "invalid_token")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise Problem(400, "This reset link is invalid or has expired. Ask for a new one.", "invalid_token")
    problems = security.password_problems(body.password, user.email, user.name)
    if problems:                          # the link stays usable so they can try another password
        raise Problem(422, "Choose a stronger password.", "weak_password", problems)
    _use_email_token(db, body.token, "reset_password")
    user.password_hash = security.hash_password(body.password)
    user.password_changed_at = utcnow()
    if user.email_verified_at is None:       # they proved they can read this inbox
        user.email_verified_at = utcnow()
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    ratelimit.clear(f"login:fail:{user.email}")
    audit(db, "password_reset", request, user=user)
    db.commit()
    mail.security_notice(user.email, user.name, "your password was reset")
    return Message(detail="Your password is changed. Log in with the new one.")


@router.post("/change-password", response_model=Message, summary="Change your password")
def change_password(body: ChangePasswordIn, request: Request, response: Response, user: User = Depends(current_user),
                    db: Session = Depends(get_session)):
    limit(f"change-password:{user.id}", 5, 900, "Too many attempts.")
    if not security.verify_password(user.password_hash, body.current_password):
        audit(db, "password_change_failed", request, user=user)
        db.commit()
        raise Problem(422, "Some details need fixing.", "invalid", ["Your current password isn't right."])
    problems = security.password_problems(body.new_password, user.email, user.name)
    if problems:
        raise Problem(422, "Choose a stronger password.", "weak_password", problems)
    user.password_hash = security.hash_password(body.new_password)
    user.password_changed_at = utcnow()
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))     # every other device logs out
    start_session(db, request, response, user, two_factor_passed=True)       # this one stays logged in
    audit(db, "password_changed", request, user=user)
    db.commit()
    mail.security_notice(user.email, user.name, "your password was changed")
    return Message(detail="Your password is changed. Other devices have been logged out.")


@router.delete("/me", response_model=Message, summary="Delete your account and everything in it")
def delete_me(body: PasswordIn, request: Request, response: Response, user: User = Depends(current_user),
              db: Session = Depends(get_session)):
    limit(f"delete-account:{user.id}", 5, 900, "Too many attempts.")
    if not security.verify_password(user.password_hash, body.password):
        raise Problem(422, "Some details need fixing.", "invalid", ["Your password isn't right."])
    if user.is_admin and db.scalar(select(func.count()).select_from(User)
                                   .where(User.is_admin, User.is_active, User.id != user.id)) == 0:
        raise Problem(409, "You're the only admin. Make someone else an admin before deleting your account.", "last_admin")
    delete_user_data(db, user)
    audit(db, "account_deleted", request, email=user.email)
    end_session(db, request, response)
    db.commit()
    return Message(detail="Your account and everything in it are deleted.")


def delete_user_data(db: Session, user: User) -> None:
    for b in db.scalars(select(Business).where(Business.owner_id == user.id)):
        db.delete(b)
    db.delete(user)


# ---------------------------------------------------------------------------- two-factor
@router.post("/two-factor/setup", response_model=TwoFactorSetupOut,
             summary="Start turning on two-factor: a secret and QR code for an authenticator app")
def two_factor_setup(request: Request, user: User = Depends(current_user), db: Session = Depends(get_session)):
    if user.totp_enabled:
        raise Problem(409, "Two-factor sign-in is already on.", "already_on")
    import segno
    secret = security.new_totp_secret()
    user.totp_secret = security.encrypt_secret(secret)
    user.totp_last_step = None
    db.commit()
    uri = security.totp_uri(secret, user.email)
    return TwoFactorSetupOut(secret=secret, otpauth_uri=uri,
                             qr_svg_data_uri=segno.make(uri, error="m").svg_data_uri(scale=5, border=2))


@router.post("/two-factor/enable", response_model=RecoveryCodesOut,
             summary="Finish turning on two-factor with a code from the app; returns recovery codes")
def two_factor_enable(body: CodeIn, request: Request, user: User = Depends(current_user),
                      db: Session = Depends(get_session)):
    limit(f"2fa-enable:{user.id}", 10, 900, "Too many attempts.")
    if user.totp_enabled:
        raise Problem(409, "Two-factor sign-in is already on.", "already_on")
    secret = security.decrypt_secret(user.totp_secret) if user.totp_secret else None
    if not secret:
        raise Problem(409, "Start the set-up again.", "setup_missing")
    step = security.check_totp(secret, body.code, None)
    if step is None:
        raise Problem(422, "That code isn't right.", "bad_code",
                      ["Type the 6-digit code your app shows now. If it keeps failing, check the time on your phone is set automatically."])
    codes = security.new_recovery_codes()
    user.totp_enabled, user.totp_last_step = True, step
    user.recovery_codes = [security.token_hash(c) for c in codes]
    audit(db, "two_factor_enabled", request, user=user)
    db.commit()
    mail.security_notice(user.email, user.name, "two-factor sign-in was turned on")
    return RecoveryCodesOut(recovery_codes=codes)


@router.post("/two-factor/disable", response_model=Message, summary="Turn off two-factor (not allowed for admins)")
def two_factor_disable(body: DisableTwoFactorIn, request: Request, user: User = Depends(current_user),
                       db: Session = Depends(get_session)):
    limit(f"2fa-disable:{user.id}", 5, 900, "Too many attempts.")
    if user.is_admin:
        raise Problem(403, "Admins must keep two-factor sign-in on.", "admins_need_two_factor")
    if not user.totp_enabled:
        raise Problem(409, "Two-factor sign-in is already off.", "already_off")
    if not security.verify_password(user.password_hash, body.password) or _check_second_factor(db, user, body.code) is None:
        db.commit()
        raise Problem(422, "Some details need fixing.", "invalid", ["Your password or code isn't right."])
    user.totp_enabled, user.totp_secret, user.recovery_codes, user.totp_last_step = False, None, None, None
    audit(db, "two_factor_disabled", request, user=user)
    db.commit()
    mail.security_notice(user.email, user.name, "two-factor sign-in was turned off")
    return Message(detail="Two-factor sign-in is off.")


@router.post("/two-factor/recovery-codes", response_model=RecoveryCodesOut,
             summary="Replace your recovery codes (the old ones stop working)")
def new_recovery_codes(body: PasswordIn, request: Request, user: User = Depends(current_user),
                       db: Session = Depends(get_session)):
    limit(f"recovery-codes:{user.id}", 5, 900, "Too many attempts.")
    if not user.totp_enabled:
        raise Problem(409, "Turn on two-factor sign-in first.", "already_off")
    if not security.verify_password(user.password_hash, body.password):
        raise Problem(422, "Some details need fixing.", "invalid", ["Your password isn't right."])
    codes = security.new_recovery_codes()
    user.recovery_codes = [security.token_hash(c) for c in codes]
    audit(db, "recovery_codes_replaced", request, user=user)
    db.commit()
    return RecoveryCodesOut(recovery_codes=codes)
