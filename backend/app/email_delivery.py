from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class EmailDeliveryError(RuntimeError):
    """Raised when a configured transactional email provider rejects delivery."""


def send_transactional_email(*, to: str, subject: str, text: str, html: str | None = None) -> None:
    """Send through Resend. Missing production configuration fails closed.

    Tests should replace this function with a deterministic in-memory sender;
    no verification or reset token is ever printed to application logs.
    """
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("FLEXY_EMAIL_FROM", "").strip()
    if not api_key or not sender:
        raise EmailDeliveryError("Transactional email is not configured.")

    payload: dict[str, object] = {"from": sender, "to": [to], "subject": subject, "text": text}
    if html:
        payload["html"] = html
    request = Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "JODIVK-Transactional-Mail/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            if response.status < 200 or response.status >= 300:
                raise EmailDeliveryError(f"Email provider returned HTTP {response.status}.")
    except HTTPError as exc:
        raise EmailDeliveryError(f"Email provider rejected the request (HTTP {exc.code}).") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise EmailDeliveryError("Email provider could not be reached.") from exc
