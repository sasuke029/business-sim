"""Accounts: sign-up, confirmation, log-in, lockout, CSRF, password reset and change,
two-factor, ownership, daily limits and the admin tools."""
import io
import uuid

import pyotp
import pytest
import yaml
from sqlalchemy import select

from conftest import PASSWORD, Browser, emails_to, link_token

PIZZA = yaml.safe_load(open("config/businesses/takeaway_pizza.yaml", encoding="utf-8"))
FAST = {"runs": 1, "weeks": 1, "price_response": False, "start_date": "2027-03-01"}
NEW_PASSWORD = "harbour violet tram scaffold"


def db():
    from src.api.db import session_factory
    return session_factory()()


def user_row(email):
    from src.api.models import User
    with db() as s:
        return s.scalar(select(User).where(User.email == email))


def totp_code(email, secret):
    """A code the server will accept now (clears the 'already used' marker, as time passing would)."""
    from src.api.models import User
    with db() as s:
        u = s.scalar(select(User).where(User.email == email))
        u.totp_last_step = None
        s.commit()
    return pyotp.TOTP(secret).now()


# ---------------------------------------------------------------------------- sign-up
def test_signup_checks_every_field(app):
    c = Browser(app)
    bad = [({"email": "not-an-email", "name": "A", "password": PASSWORD}, "valid email"),
           ({"email": "a@example.com", "name": "  ", "password": PASSWORD}, "your name"),
           ({"email": "a@example.com", "name": "A", "password": "short"}, "at least 12"),
           ({"email": "a@example.com", "name": "A", "password": "password1234"}, "too easy to guess"),
           ({"email": "kangaroo@example.com", "name": "A", "password": "kangaroo-blue-9183"}, "email address"),
           ({"email": "a@example.com", "name": "Matilda Jones", "password": "matilda-orange-lamp"}, "your name")]
    for body, words in bad:
        r = c.post("/api/v1/auth/signup", json=body)
        assert r.status_code == 422, (body, r.text)
        assert words in " ".join(r.json()["problems"]), (words, r.json())
    assert user_row("a@example.com") is None


def test_signup_never_reveals_existing_accounts(app, make_user):
    make_user("taken@example.com", "First Owner")
    before = len(emails_to("taken@example.com"))
    c = Browser(app)
    r = c.post("/api/v1/auth/signup", json={"email": "Taken@Example.com", "name": "Someone Else", "password": PASSWORD})
    assert r.status_code == 202 and "We've sent an email" in r.json()["detail"]
    fresh = Browser(app).post("/api/v1/auth/signup",
                              json={"email": "brand-new@example.com", "name": "New", "password": PASSWORD})
    assert fresh.json()["detail"].replace("brand-new@example.com", "X") == r.json()["detail"].replace("taken@example.com", "X")
    mails = emails_to("taken@example.com")[before:]
    assert len(mails) == 1 and "already have" in mails[0]["Subject"]
    assert user_row("taken@example.com").name == "First Owner"             # the account was not changed


def test_passwords_and_tokens_are_stored_hashed(app, make_user):
    make_user("hashes@example.com", login=False, verify=False)
    u = user_row("hashes@example.com")
    assert u.password_hash.startswith("$argon2id$") and PASSWORD not in u.password_hash
    token = link_token("hashes@example.com", "/verify-email")
    from src.api.models import EmailToken
    with db() as s:
        stored = s.scalars(select(EmailToken.token_hash)).all()
    assert token not in stored and len(stored[0]) == 64


def test_confirming_email(app, make_user):
    c = make_user("confirm@example.com", verify=False, login=False)
    token = link_token("confirm@example.com", "/verify-email")
    assert c.post("/api/v1/auth/verify-email", json={"token": "nope"}).json()["code"] == "invalid_token"
    assert c.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    assert c.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 400     # works once
    assert user_row("confirm@example.com").email_verified_at is not None


def test_unconfirmed_users_can_log_in_but_not_create(app, make_user):
    c = make_user("unconfirmed@example.com", verify=False)
    me = c.get("/api/v1/auth/me").json()
    assert me["email_verified"] is False
    r = c.post("/api/v1/businesses", json=PIZZA)
    assert r.status_code == 403 and r.json()["code"] == "email_not_verified"
    n = len(emails_to("unconfirmed@example.com"))
    assert c.post("/api/v1/auth/resend-verification", json={"email": "unconfirmed@example.com"}).status_code == 202
    assert len(emails_to("unconfirmed@example.com")) == n + 1
    c.post("/api/v1/auth/verify-email", json={"token": link_token("unconfirmed@example.com", "/verify-email")})
    assert c.post("/api/v1/businesses", json=PIZZA).status_code == 201


# ---------------------------------------------------------------------------- log-in
def test_login_failures_look_the_same_and_lock(app, make_user):
    make_user("locky@example.com", login=False)
    c = Browser(app)
    wrong = c.post("/api/v1/auth/login", json={"email": "locky@example.com", "password": "wrong password here"})
    nobody = c.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong password here"})
    assert wrong.status_code == nobody.status_code == 401 and wrong.json() == nobody.json()
    for _ in range(4):
        c.post("/api/v1/auth/login", json={"email": "locky@example.com", "password": "wrong password here"})
    for _ in range(4):
        c.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong password here"})
    locked = c.post("/api/v1/auth/login", json={"email": "locky@example.com", "password": PASSWORD})
    assert locked.status_code == 429 and locked.json()["code"] == "locked" and "Retry-After" in locked.headers
    ghost = c.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": PASSWORD})
    assert ghost.status_code == 429 and ghost.json()["code"] == "locked"      # unknown emails lock the same way
    from src.api import ratelimit
    ratelimit.clear("login:fail:locky@example.com")
    assert c.post("/api/v1/auth/login", json={"email": "locky@example.com", "password": PASSWORD}).status_code == 200


def test_cookies_are_locked_down(app, make_user):
    make_user("cookies@example.com", login=False)
    c = Browser(app)
    r = c.post("/api/v1/auth/login", json={"email": "cookies@example.com", "password": PASSWORD})
    set_cookie = r.headers.get_list("set-cookie")
    session = next(h for h in set_cookie if h.startswith("bizsim_session="))
    csrf = next(h for h in set_cookie if h.startswith("bizsim_csrf="))
    assert "HttpOnly" in session and "SameSite=lax" in session and "Path=/" in session
    assert "HttpOnly" not in csrf and "SameSite=strict" in csrf


def test_new_session_on_every_login(app, make_user):
    c = make_user("fixation@example.com")
    first = c.cookies.get("bizsim_session")
    c.post("/api/v1/auth/login", json={"email": "fixation@example.com", "password": PASSWORD})
    assert c.cookies.get("bizsim_session") != first
    stale = Browser(app)
    stale.cookies.set("bizsim_session", first)
    assert stale.get("/api/v1/auth/me").status_code == 401                # the old one no longer works


def test_csrf_header_is_required(app, api):
    from fastapi.testclient import TestClient
    raw = TestClient(app)
    raw.cookies = api.cookies
    r = raw.post("/api/v1/businesses", json=PIZZA)
    assert r.status_code == 403 and r.json()["code"] == "csrf"
    r = raw.post("/api/v1/businesses", json=PIZZA, headers={"X-CSRF-Token": "made.up"})
    assert r.status_code == 403
    other = Browser(app)
    other.get("/api/v1/auth/csrf")                                         # a token for a different session
    r = raw.post("/api/v1/businesses", json=PIZZA, headers={"X-CSRF-Token": other.cookies["bizsim_csrf"]})
    assert r.status_code == 403
    assert raw.get("/api/v1/businesses").status_code == 200                # reading needs no token


def test_everything_needs_a_login(app):
    c = Browser(app)
    for path in ("/api/v1/options", "/api/v1/businesses", f"/api/v1/simulations/{uuid.uuid4()}", "/api/v1/agents/1",
                 "/api/v1/admin/users"):
        r = c.get(path)
        assert r.status_code == 401 and r.json()["code"] == "not_logged_in", path
    assert c.get("/health").status_code == 200


def test_logout_ends_the_session(app, make_user):
    c = make_user("logout@example.com")
    token = c.cookies.get("bizsim_session")
    assert c.post("/api/v1/auth/logout").status_code == 200
    again = Browser(app)
    again.cookies.set("bizsim_session", token)
    assert again.get("/api/v1/auth/me").status_code == 401


# ---------------------------------------------------------------------------- passwords
def test_reset_password(app, make_user):
    phone = make_user("reset@example.com")
    c = Browser(app)
    for email in ("reset@example.com", "missing@example.com"):
        r = c.post("/api/v1/auth/forgot-password", json={"email": email})
        assert r.status_code == 202 and "If" in r.json()["detail"]
    assert emails_to("missing@example.com") == []
    token = link_token("reset@example.com", "/reset-password")
    weak = c.post("/api/v1/auth/reset-password", json={"token": token, "password": "123456789012"})
    assert weak.status_code == 422                                          # the link still works after this
    assert c.post("/api/v1/auth/reset-password", json={"token": token, "password": NEW_PASSWORD}).status_code == 200
    assert c.post("/api/v1/auth/reset-password", json={"token": token, "password": NEW_PASSWORD}).status_code == 400
    assert phone.get("/api/v1/auth/me").status_code == 401                 # logged out everywhere
    assert c.post("/api/v1/auth/login", json={"email": "reset@example.com", "password": PASSWORD}).status_code == 401
    assert c.post("/api/v1/auth/login", json={"email": "reset@example.com", "password": NEW_PASSWORD}).status_code == 200
    assert "password was reset" in emails_to("reset@example.com")[-1]["Subject"]


def test_change_password_keeps_this_device(app, make_user):
    laptop = make_user("change@example.com")
    phone = Browser(app)
    phone.post("/api/v1/auth/login", json={"email": "change@example.com", "password": PASSWORD})
    r = laptop.post("/api/v1/auth/change-password", json={"current_password": "not it at all", "new_password": NEW_PASSWORD})
    assert r.status_code == 422 and "current password" in r.json()["problems"][0]
    r = laptop.post("/api/v1/auth/change-password", json={"current_password": PASSWORD, "new_password": NEW_PASSWORD})
    assert r.status_code == 200
    assert laptop.get("/api/v1/auth/me").status_code == 200 and phone.get("/api/v1/auth/me").status_code == 401


# ---------------------------------------------------------------------------- two-factor
def test_two_factor(app, make_user):
    email = "twofa@example.com"
    c = make_user(email)
    setup = c.post("/api/v1/auth/two-factor/setup").json()
    assert setup["otpauth_uri"].startswith("otpauth://totp/business-sim") and setup["qr_svg_data_uri"].startswith("data:image/svg+xml")
    assert c.post("/api/v1/auth/two-factor/enable", json={"code": "000000"}).status_code == 422
    codes = c.post("/api/v1/auth/two-factor/enable", json={"code": totp_code(email, setup["secret"])}).json()["recovery_codes"]
    assert len(codes) == 10 and user_row(email).totp_secret != setup["secret"]      # stored encrypted

    c.post("/api/v1/auth/logout")
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.json() == {"two_factor_required": True, "user": None}
    assert c.get("/api/v1/auth/me").status_code == 401                      # half logged in is not logged in
    assert c.post("/api/v1/auth/login/two-factor", json={"code": "123456"}).json()["code"] == "bad_code"
    code = totp_code(email, setup["secret"])
    assert c.post("/api/v1/auth/login/two-factor", json={"code": code}).json()["user"]["email"] == email

    c.post("/api/v1/auth/logout")                                           # the same code can't be used twice
    c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert c.post("/api/v1/auth/login/two-factor", json={"code": code}).status_code == 401
    assert c.post("/api/v1/auth/login/two-factor", json={"code": codes[0].upper()}).status_code == 200  # recovery code
    assert user_row(email).recovery_codes.__len__() == 9

    c.post("/api/v1/auth/logout")                                           # each recovery code works once
    c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert c.post("/api/v1/auth/login/two-factor", json={"code": codes[0]}).status_code == 401
    assert c.post("/api/v1/auth/login/two-factor", json={"code": codes[1]}).status_code == 200

    r = c.post("/api/v1/auth/two-factor/disable", json={"password": PASSWORD, "code": totp_code(email, setup["secret"])})
    assert r.status_code == 200 and user_row(email).totp_enabled is False


def test_two_factor_attempts_are_limited(app, make_user):
    email = "guess@example.com"
    c = make_user(email)
    setup = c.post("/api/v1/auth/two-factor/setup").json()
    c.post("/api/v1/auth/two-factor/enable", json={"code": totp_code(email, setup["secret"])})
    c.post("/api/v1/auth/logout")
    c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    for _ in range(5):
        c.post("/api/v1/auth/login/two-factor", json={"code": "111111"})
    r = c.post("/api/v1/auth/login/two-factor", json={"code": totp_code(email, setup["secret"])})
    assert r.status_code == 429 and r.json()["code"] == "login_expired"


def test_two_factor_attempts_are_limited_per_account(app, make_user):
    """Logging in again must not give unlimited code guesses."""
    email = "guess-again@example.com"
    c = make_user(email)
    setup = c.post("/api/v1/auth/two-factor/setup").json()
    c.post("/api/v1/auth/two-factor/enable", json={"code": totp_code(email, setup["secret"])})
    c.post("/api/v1/auth/logout")
    codes = []
    for _ in range(3):
        c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
        for _ in range(4):
            codes.append(c.post("/api/v1/auth/login/two-factor", json={"code": "111111"}).json()["code"])
    assert codes[:10] == ["bad_code"] * 10 and codes[10] == "two_factor_locked"


def test_login_matches_the_email_the_way_signup_stored_it(app, make_user):
    c = make_user("Mixed.Case@Example.com", verify=False, login=False)
    assert c.post("/api/v1/auth/verify-email",
                  json={"token": link_token("mixed.case@example.com", "/verify-email")}).status_code == 200
    r = c.post("/api/v1/auth/login", json={"email": "  MIXED.case@example.COM ", "password": PASSWORD})
    assert r.status_code == 200 and r.json()["user"]["email"] == "mixed.case@example.com"


# ---------------------------------------------------------------------------- ownership and limits
def test_people_only_see_their_own_businesses(app, make_user):
    alice, bob = make_user("alice@example.com", "Alice"), make_user("bob@example.com", "Bob")
    biz = alice.post("/api/v1/businesses", json=PIZZA).json()["id"]
    sim = alice.post(f"/api/v1/businesses/{biz}/simulations", json=FAST).json()["id"]
    for path in (f"/api/v1/businesses/{biz}", f"/api/v1/businesses/{biz}/world", f"/api/v1/simulations/{sim}",
                 f"/api/v1/simulations/{sim}/report", f"/api/v1/simulations/{sim}/people"):
        assert alice.get(path).status_code == 200, path
        assert bob.get(path).status_code == 404, path                       # as if it didn't exist
    assert bob.post(f"/api/v1/businesses/{biz}/simulations", json=FAST).status_code == 404
    assert bob.get("/api/v1/businesses").json()["total"] == 0
    assert bob.get("/api/v1/businesses", params={"scope": "all"}).json()["total"] == 0   # only admins see all


def test_daily_limit(app, make_user, monkeypatch):
    c = make_user("limited@example.com")
    from src.api.models import User
    with db() as s:
        s.scalar(select(User).where(User.email == "limited@example.com")).daily_simulations = 2
        s.commit()
    biz = c.post("/api/v1/businesses", json=PIZZA).json()["id"]
    for _ in range(2):
        assert c.post(f"/api/v1/businesses/{biz}/simulations", json=FAST).status_code == 202
    r = c.post(f"/api/v1/businesses/{biz}/simulations", json=FAST)
    assert r.status_code == 429 and r.json()["code"] == "limit_reached" and "all 2 simulations" in r.json()["detail"]
    assert c.get("/api/v1/auth/me").json()["usage"]["simulations"]["used"] == 2


def test_delete_my_account(app, make_user):
    c = make_user("leaving@example.com")
    biz = c.post("/api/v1/businesses", json=PIZZA).json()["id"]
    assert c.request("DELETE", "/api/v1/auth/me", json={"password": "wrong one here!!"}).status_code == 422
    assert c.request("DELETE", "/api/v1/auth/me", json={"password": PASSWORD}).status_code == 200
    assert user_row("leaving@example.com") is None
    from src.api.models import Business
    with db() as s:
        assert s.get(Business, uuid.UUID(biz)) is None


# ---------------------------------------------------------------------------- admins
@pytest.fixture(scope="module")
def admin(app, monkeypatch_module):
    """The superuser, made with the command-line tool, then logged in with two-factor on."""
    from src.api import manage
    from src.api.models import Business
    with db() as s:                                    # a business from before accounts existed
        s.add(Business(name="Old Pizza", spec=PIZZA, spec_hash="x"))
        s.commit()
    monkeypatch_module.setattr("sys.stdin", io.StringIO(PASSWORD + "\n"))
    manage.main(["create-admin", "--email", "Boss@Example.com", "--name", "Bims Boss", "--password-stdin"])
    c = Browser(app)
    assert c.post("/api/v1/auth/login", json={"email": "boss@example.com", "password": PASSWORD}).status_code == 200
    me = c.get("/api/v1/auth/me").json()
    assert me["is_admin"] and me["two_factor_required"]
    r = c.get("/api/v1/admin/users")
    assert r.status_code == 403 and r.json()["code"] == "two_factor_required"   # nothing until two-factor is on
    setup = c.post("/api/v1/auth/two-factor/setup").json()
    c.post("/api/v1/auth/two-factor/enable", json={"code": totp_code("boss@example.com", setup["secret"])})
    c.secret = setup["secret"]
    return c


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def test_admin_owns_old_businesses_and_sees_everyone(admin, make_user):
    mine = admin.get("/api/v1/businesses").json()
    assert any(b["name"] == "Old Pizza" for b in mine["items"])
    everyone = admin.get("/api/v1/businesses", params={"scope": "all"}).json()
    assert everyone["total"] > mine["total"] and all(b["owner"] for b in everyone["items"])
    users = admin.get("/api/v1/admin/users", params={"q": "alice"}).json()
    assert users["total"] == 1 and users["items"][0]["businesses"] == 1
    assert admin.get("/api/v1/admin/users", params={"show": "admins"}).json()["items"][0]["email"] == "boss@example.com"


def test_admin_can_turn_off_change_and_restore_users(admin, make_user, app):
    target = make_user("managed@example.com", "Managed Person")
    uid = target.get("/api/v1/auth/me").json()["id"]
    r = admin.patch(f"/api/v1/admin/users/{uid}", json={"daily_simulations": 50, "daily_impressions": 0})
    assert r.json()["daily_simulations"] == 50 and r.json()["usage"]["impressions"]["limit"] == 0
    assert admin.patch(f"/api/v1/admin/users/{uid}", json={"daily_simulations": -1}).status_code == 422
    admin.patch(f"/api/v1/admin/users/{uid}", json={"is_active": False})
    assert target.get("/api/v1/auth/me").status_code == 401                # logged out at once
    r = Browser(app).post("/api/v1/auth/login", json={"email": "managed@example.com", "password": PASSWORD})
    assert r.status_code == 403 and r.json()["code"] == "inactive"
    admin.patch(f"/api/v1/admin/users/{uid}", json={"is_active": True, "daily_simulations": None})
    assert admin.get(f"/api/v1/admin/users/{uid}").json()["daily_simulations"] is None
    assert admin.post(f"/api/v1/admin/users/{uid}/send-password-reset").status_code == 200
    assert link_token("managed@example.com", "/reset-password")
    log = admin.get("/api/v1/admin/audit", params={"user_id": uid}).json()
    events = [e["event"] for e in log["items"]]
    assert "admin_updated_user" in events and "login_inactive" in events and "signup" in events
    assert any(e["actor_email"] == "boss@example.com" for e in log["items"])


def test_admin_cannot_lock_themselves_out(admin):
    me = admin.get("/api/v1/auth/me").json()["id"]
    for change in ({"is_active": False}, {"is_admin": False}):
        r = admin.patch(f"/api/v1/admin/users/{me}", json=change)
        assert r.status_code == 409 and r.json()["code"] == "self"
    assert admin.post("/api/v1/auth/two-factor/disable", json={"password": PASSWORD, "code": "000000"}).json()["code"] == "admins_need_two_factor"
    assert admin.request("DELETE", "/api/v1/auth/me", json={"password": PASSWORD}).json()["code"] == "last_admin"


def test_non_admins_cannot_use_admin_endpoints(api):
    r = api.get("/api/v1/admin/users")
    assert r.status_code == 403 and r.json()["code"] == "admins_only"


def test_admin_search_treats_underscore_as_a_letter(admin, make_user):
    make_user("under_score@example.com", login=False)
    make_user("underxscore@example.com", login=False)
    found = admin.get("/api/v1/admin/users", params={"q": "under_score"}).json()["items"]
    assert [u["email"] for u in found] == ["under_score@example.com"]


def test_admin_resets_two_factor_and_deletes_users(admin, make_user):
    email = "lostphone@example.com"
    c = make_user(email)
    setup = c.post("/api/v1/auth/two-factor/setup").json()
    c.post("/api/v1/auth/two-factor/enable", json={"code": totp_code(email, setup["secret"])})
    uid = c.get("/api/v1/auth/me").json()["id"]
    assert admin.post(f"/api/v1/admin/users/{uid}/reset-two-factor").status_code == 200
    assert user_row(email).totp_enabled is False and c.get("/api/v1/auth/me").status_code == 401
    assert admin.request("DELETE", f"/api/v1/admin/users/{uid}").status_code == 200
    assert user_row(email) is None


def test_command_line_reset_two_factor(admin, capsys):
    from src.api import manage
    manage.main(["reset-two-factor", "--email", "boss@example.com"])
    assert "Two-factor sign-in is off" in capsys.readouterr().out
    assert admin.get("/api/v1/admin/users").json()["code"] == "not_logged_in"   # logged out; must set up again
