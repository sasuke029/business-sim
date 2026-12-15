"""Admin endpoints: see and manage users, their limits and the audit log.
Admins never see or set anyone's password; they can send a reset link."""
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, aliased

from . import mail
from .auth import (RESET_MINUTES, Message, Problem, Usage, _new_email_token, admin_user, audit, delete_user_data,
                   usage, utcnow)
from .db import get_session
from .models import AuditEvent, Business, Simulation, User, UserSession
from .schemas import Page

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


class AdminUserOut(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    is_admin: bool
    is_active: bool
    email_verified: bool
    two_factor_enabled: bool
    created_at: datetime
    last_login_at: datetime | None
    businesses: int
    simulations: int
    daily_simulations: int | None        # None: the default
    daily_impressions: int | None


class AdminUserDetail(AdminUserOut):
    usage: dict[str, Usage]
    sessions: int
    business_list: list[dict]


class AdminUserIn(BaseModel):
    """Only the fields sent are changed. A limit of null goes back to the default."""
    name: str | None = Field(None, max_length=100)
    is_active: bool | None = None
    is_admin: bool | None = None
    email_verified: bool | None = None
    daily_simulations: int | None = Field(None, ge=0, le=10000)
    daily_impressions: int | None = Field(None, ge=0, le=1000)


class AuditOut(BaseModel):
    id: int
    at: datetime
    event: str
    email: str
    user_id: uuid.UUID | None
    actor_email: str | None
    ip: str
    detail: dict | None


def _counts(db: Session, ids: list[uuid.UUID]) -> tuple[dict, dict]:
    if not ids:
        return {}, {}
    biz = dict(db.execute(select(Business.owner_id, func.count()).where(Business.owner_id.in_(ids))
                          .group_by(Business.owner_id)).all())
    sims = dict(db.execute(select(Simulation.created_by, func.count()).where(Simulation.created_by.in_(ids))
                           .group_by(Simulation.created_by)).all())
    return biz, sims


def _out(u: User, biz: dict, sims: dict) -> dict:
    return dict(id=u.id, email=u.email, name=u.name, is_admin=u.is_admin, is_active=u.is_active,
                email_verified=u.email_verified_at is not None, two_factor_enabled=u.totp_enabled,
                created_at=u.created_at, last_login_at=u.last_login_at, businesses=biz.get(u.id, 0),
                simulations=sims.get(u.id, 0), daily_simulations=u.daily_simulations,
                daily_impressions=u.daily_impressions)


def _user(db: Session, user_id: uuid.UUID) -> User:
    u = db.get(User, user_id)
    if u is None:
        raise Problem(404, "There is no user with that id.", "not_found")
    return u


def _detail(db: Session, u: User) -> AdminUserDetail:
    biz, sims = _counts(db, [u.id])
    sessions = db.scalar(select(func.count()).select_from(UserSession)
                         .where(UserSession.user_id == u.id, UserSession.two_factor_passed))
    blist = [{"id": str(b.id), "name": b.name, "created_at": b.created_at.isoformat()}
             for b in db.scalars(select(Business).where(Business.owner_id == u.id).order_by(Business.created_at.desc()))]
    return AdminUserDetail(**_out(u, biz, sims), usage=usage(db, u), sessions=sessions, business_list=blist)


def _other_active_admins(db: Session, u: User) -> int:
    return db.scalar(select(func.count()).select_from(User).where(User.is_admin, User.is_active, User.id != u.id))


@router.get("/users", response_model=Page[AdminUserOut], summary="Users, newest first, with search and filters")
def list_users(q: str = Query("", max_length=100),
               show: str = Query("all", pattern="^(all|active|inactive|unverified|admins)$"),
               limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
               admin: User = Depends(admin_user), db: Session = Depends(get_session)):
    query = select(User)
    if q.strip():
        # % and _ in the search are letters to find, not wildcards
        typed = q.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{typed}%"
        query = query.where(or_(func.lower(User.email).like(like, escape="\\"),
                                func.lower(User.name).like(like, escape="\\")))
    query = query.where({"all": True, "active": User.is_active, "inactive": ~User.is_active,
                         "unverified": User.email_verified_at.is_(None), "admins": User.is_admin}[show])
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(User.created_at.desc()).limit(limit).offset(offset)).all()
    biz, sims = _counts(db, [u.id for u in rows])
    return Page(total=total, limit=limit, offset=offset, items=[AdminUserOut(**_out(u, biz, sims)) for u in rows])


@router.get("/users/{user_id}", response_model=AdminUserDetail)
def get_user(user_id: uuid.UUID, admin: User = Depends(admin_user), db: Session = Depends(get_session)):
    return _detail(db, _user(db, user_id))


@router.patch("/users/{user_id}", response_model=AdminUserDetail, summary="Change a user")
def update_user(user_id: uuid.UUID, body: AdminUserIn, request: Request, admin: User = Depends(admin_user),
                db: Session = Depends(get_session)):
    u = _user(db, user_id)
    sent = body.model_dump(exclude_unset=True)
    if u.id == admin.id and (sent.get("is_active") is False or sent.get("is_admin") is False):
        raise Problem(409, "You can't turn off or remove admin from your own account. Ask another admin.", "self")
    if u.is_admin and (sent.get("is_active") is False or sent.get("is_admin") is False) and not _other_active_admins(db, u):
        raise Problem(409, "This is the only active admin. Make someone else an admin first.", "last_admin")
    changes = {}
    for field, value in sent.items():
        if field == "email_verified":
            old = u.email_verified_at is not None
            if value != old:
                u.email_verified_at = utcnow() if value else None
                changes[field] = value
        elif field == "name":
            if value and value.strip() and value.strip() != u.name:
                u.name, changes[field] = value.strip(), value.strip()
        elif getattr(u, field) != value:
            setattr(u, field, value)
            changes[field] = value
    if changes.get("is_active") is False:
        db.execute(delete(UserSession).where(UserSession.user_id == u.id))
    if changes:
        audit(db, "admin_updated_user", request, user=u, actor=admin, changes=changes)
    db.commit()
    return _detail(db, u)


@router.post("/users/{user_id}/log-out", response_model=Message, summary="Log a user out everywhere")
def revoke_sessions(user_id: uuid.UUID, request: Request, admin: User = Depends(admin_user),
                    db: Session = Depends(get_session)):
    u = _user(db, user_id)
    n = db.execute(delete(UserSession).where(UserSession.user_id == u.id)).rowcount
    audit(db, "admin_logged_out_user", request, user=u, actor=admin, sessions=n)
    db.commit()
    return Message(detail=f"{u.name} is logged out everywhere.")


@router.post("/users/{user_id}/reset-two-factor", response_model=Message,
             summary="Turn off a user's two-factor (for a lost phone); admins must set it up again")
def reset_two_factor(user_id: uuid.UUID, request: Request, admin: User = Depends(admin_user),
                     db: Session = Depends(get_session)):
    u = _user(db, user_id)
    if u.id == admin.id:
        raise Problem(409, "Change your own two-factor from your account page.", "self")
    u.totp_enabled, u.totp_secret, u.recovery_codes, u.totp_last_step = False, None, None, None
    db.execute(delete(UserSession).where(UserSession.user_id == u.id))
    audit(db, "admin_reset_two_factor", request, user=u, actor=admin)
    db.commit()
    mail.security_notice(u.email, u.name, "an admin turned off two-factor sign-in")
    return Message(detail=f"Two-factor sign-in is off for {u.name}. They've been logged out.")


@router.post("/users/{user_id}/send-password-reset", response_model=Message, summary="Email the user a reset link")
def send_reset(user_id: uuid.UUID, request: Request, admin: User = Depends(admin_user),
               db: Session = Depends(get_session)):
    u = _user(db, user_id)
    if not u.is_active:
        raise Problem(409, "Turn the account on first.", "inactive")
    mail.reset_password(u.email, u.name, _new_email_token(db, u, "reset_password", timedelta(minutes=RESET_MINUTES)))
    audit(db, "admin_sent_password_reset", request, user=u, actor=admin)
    db.commit()
    return Message(detail=f"A reset link is on its way to {u.email}.")


@router.delete("/users/{user_id}", response_model=Message, summary="Delete a user and their businesses")
def delete_user(user_id: uuid.UUID, request: Request, admin: User = Depends(admin_user),
                db: Session = Depends(get_session)):
    u = _user(db, user_id)
    if u.id == admin.id:
        raise Problem(409, "Delete your own account from your account page.", "self")
    if u.is_admin and not _other_active_admins(db, u):
        raise Problem(409, "This is the only active admin.", "last_admin")
    email = u.email
    delete_user_data(db, u)
    audit(db, "admin_deleted_user", request, actor=admin, email=email)
    db.commit()
    return Message(detail=f"{email} and their businesses are deleted.")


@router.get("/audit", response_model=Page[AuditOut], summary="The audit log, newest first")
def audit_log(user_id: uuid.UUID | None = None, event: str | None = Query(None, max_length=40),
              limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
              admin: User = Depends(admin_user), db: Session = Depends(get_session)):
    actor = aliased(User)
    q = select(AuditEvent, actor.email).outerjoin(actor, actor.id == AuditEvent.actor_id)
    if user_id:
        q = q.where(AuditEvent.user_id == user_id)
    if event:
        q = q.where(AuditEvent.event == event)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.execute(q.order_by(AuditEvent.id.desc()).limit(limit).offset(offset)).all()
    return Page(total=total, limit=limit, offset=offset,
                items=[AuditOut(id=e.id, at=e.at, event=e.event, email=e.email, user_id=e.user_id, actor_email=a,
                                ip=e.ip, detail=e.detail) for e, a in rows])
