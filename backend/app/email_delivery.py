"""Transactional email delivery through the Resend HTTP API.

No credentials are stored in source control. Configure RESEND_API_KEY,
FLEXY_EMAIL_FROM, and FLEXY_PUBLIC_APP_URL in the deployment secret manager.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from html import escape


class EmailDeliveryError(RuntimeError):
    """Raised when transactional email cannot be delivered safely."""


def _public_app_url() -> str:
    value = os.getenv("FLEXY_PUBLIC_APP_URL", "").strip().rstrip("/")
    if not value:
        raise EmailDeliveryError("FLEXY_PUBLIC_APP_URL is not configured.")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise EmailDeliveryError("FLEXY_PUBLIC_APP_URL must be an HTTPS origin or URL.")
    return value


def send_verification_email(recipient: str, token: str) -> None:
    """Send a single-use verification link; never log or expose the token."""
    # CI can opt into a private local outbox to exercise registration and
    # verification without production credentials or external email.
    outbox = os.getenv("FLEXY_TEST_EMAIL_OUTBOX", "").strip()
    if os.getenv("FLEXY_TEST_MODE", "").strip() == "1" and outbox:
        path = Path(outbox).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8") as stream:
            stream.write(json.dumps({"recipient": recipient, "token": token}) + "\\n")
        return

    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("FLEXY_EMAIL_FROM", "").strip()
    if not api_key:
        raise EmailDeliveryError("Transactional email is not configured.")
    if not sender or "@" not in sender:
        raise EmailDeliveryError("FLEXY_EMAIL_FROM is not configured with a valid sender.")
    if not recipient or "@" not in recipient:
        raise EmailDeliveryError("A valid recipient email address is required.")
    if not token or len(token) > 512:
        raise EmailDeliveryError("A valid verification token is required.")

    verify_url = f"{_public_app_url()}/?{urlencode({'verify': token})}"
    safe_url = escape(verify_url, quote=True)
    payload = {
        "from": sender,
        "to": [recipient],
        "subject": "Verify your JODIVK account",
        "html": (
            "<p>Confirm your email address to finish creating your JODIVK account.</p>"
            f'<p><a href="{safe_url}">Verify email address</a></p>'
            "<p>This link expires after 24 hours and can only be used once.</p>"
            "<p>If you did not request this account, you can ignore this email.</p>"
        ),
        "text": (
            "Confirm your email address to finish creating your JODIVK account.\n\n"
            f"Verify email address: {verify_url}\n\n"
            "This link expires after 24 hours and can only be used once. "
            "If you did not request this account, you can ignore this email."
        ),
    }
    request = Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "JODIVK-transactional-email/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            if not 200 <= response.status < 300:
                raise EmailDeliveryError("Email provider rejected the verification message.")
    except HTTPError as exc:
        # Do not include provider response bodies: they may contain addresses or
        # operational details that should stay out of application-facing errors.
        raise EmailDeliveryError(
            f"Email provider returned HTTP {exc.code}."
        ) from None
    except (URLError, TimeoutError, OSError):
        raise EmailDeliveryError("Email provider could not be reached.") from None
