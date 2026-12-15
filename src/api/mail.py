"""Emails: verification, password reset and security notices.

Emails are sent by the worker (the API only queues them), so a slow mail server
never slows a request, and response times do not reveal whether an email
address has an account.

BIZSIM_MAIL_BACKEND: smtp (real sending; Mailpit in docker compose), console (write
to the log) or memory (kept in OUTBOX, for tests).
"""
import html
import logging
import smtplib
import ssl
from email.message import EmailMessage

from . import queue
from .settings import get_settings

log = logging.getLogger("bizsim.mail")
OUTBOX: list[EmailMessage] = []


def send_now(to: str, subject: str, text: str, link: tuple[str, str] | None = None) -> None:
    """Build and send one email. `link` is (button text, url), shown as a button in the HTML version."""
    s = get_settings()
    msg = EmailMessage()
    msg["From"] = s.mail_from
    msg["To"] = to
    msg["Subject"] = subject
    body = text if not link else f"{text}\n\n{link[0]}: {link[1]}\n"
    msg.set_content(body + "\n-- \nbusiness-sim\n")
    paragraphs = "".join(f'<p style="margin:0 0 14px">{html.escape(p)}</p>' for p in text.split("\n\n"))
    button = ""
    if link:
        button = (f'<p style="margin:22px 0"><a href="{html.escape(link[1])}" style="background:#24564c;color:#fff;'
                  f'padding:11px 18px;border-radius:6px;text-decoration:none;font-weight:600">{html.escape(link[0])}</a></p>'
                  f'<p style="margin:0 0 14px;color:#5a6b68;font-size:13px">Or paste this into your browser: '
                  f'{html.escape(link[1])}</p>')
    msg.add_alternative(
        f'<div style="font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#1c2b2a;max-width:520px">'
        f"{paragraphs}{button}<p style=\"color:#5a6b68;font-size:13px\">business-sim</p></div>", subtype="html")

    if s.mail_backend == "memory":
        OUTBOX.append(msg)
        return
    if s.mail_backend == "console":
        log.info("email to %s: %s\n%s", to, subject, body)
        return
    if s.smtp_ssl:
        server = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=20, context=ssl.create_default_context())
    else:
        server = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20)
    with server:
        if s.smtp_starttls:
            server.starttls(context=ssl.create_default_context())
        if s.smtp_user:
            server.login(s.smtp_user, s.smtp_password or "")
        server.send_message(msg)


def send(to: str, subject: str, text: str, link: tuple[str, str] | None = None) -> None:
    """Queue an email for the worker."""
    queue.enqueue(send_now, to, subject, text, link)


def url(path: str) -> str:
    return get_settings().app_url.rstrip("/") + path


# ---------------------------------------------------------------------------- the emails
def verify_email(to: str, name: str, token: str) -> None:
    send(to, "Confirm your email for business-sim",
         f"Hi {name},\n\nConfirm this is your email address to start testing businesses. "
         "The link works once and expires in 24 hours.\n\nIf you didn't sign up, you can ignore this email.",
         ("Confirm my email", url(f"/verify-email?token={token}")))


def already_registered(to: str, name: str) -> None:
    send(to, "You already have a business-sim account",
         f"Hi {name},\n\nSomeone, probably you, tried to sign up with this email address, but it already has an "
         "account. You can log in, or reset your password if you've forgotten it.\n\n"
         "If this wasn't you, you don't need to do anything.",
         ("Reset my password", url("/forgot-password")))


def reset_password(to: str, name: str, token: str) -> None:
    send(to, "Reset your business-sim password",
         f"Hi {name},\n\nUse this link to choose a new password. It works once and expires in 1 hour. "
         "Resetting your password logs you out on every device.\n\n"
         "If you didn't ask for this, ignore this email; your password stays the same.",
         ("Choose a new password", url(f"/reset-password?token={token}")))


def security_notice(to: str, name: str, what: str) -> None:
    send(to, f"business-sim: {what}",
         f"Hi {name},\n\nThis is to let you know: {what} on your business-sim account.\n\n"
         "If this was you, there's nothing to do. If it wasn't, reset your password now and tell the administrator.",
         ("Reset my password", url("/forgot-password")))
