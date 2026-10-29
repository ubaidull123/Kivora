"""Hosted sign-in hand-off.

The desktop app must not navigate its own window to the website: Google
refuses OAuth in embedded webviews, and any Clerk fallback would leave the
window on the marketing page. Instead the local server opens the system
browser, the browser returns to this machine through the callback, and the
app learns about the result by polling its config.
"""

from __future__ import annotations

import logging
import os
import webbrowser
from urllib.parse import quote

logger = logging.getLogger(__name__)

DEFAULT_AUTH_URL = "https://kivora.ubaidullahsaeed.me/auth"
AUTH_URL_ENV = "KIVORA_AUTH_URL"


def auth_url(override: str | None = None) -> str:
    value = override or os.environ.get(AUTH_URL_ENV) or DEFAULT_AUTH_URL
    return value.strip().rstrip("/")


def build_auth_url(callback: str, override: str | None = None) -> str:
    """The hosted sign-in page, told where to send the user afterwards.

    ``callback`` is the local app; ``redirect_url`` points back at the auth
    page itself so Clerk returns there even if it ignores the component's
    redirect props. That page then performs the loopback hand-off. ``mode``
    opens the sign-up form, which is what a first install needs; the page's
    own tabs still reach an existing account.
    """
    page = f"{auth_url(override)}?callback={quote(callback, safe='')}&mode=signup"
    return f"{page}&redirect_url={quote(page, safe='')}"


def open_in_browser(url: str) -> bool:
    """Open the system browser. False when no browser could be started."""
    try:
        return bool(webbrowser.open(url))
    except Exception:  # noqa: BLE001 - a missing browser must not crash setup
        logger.warning("Could not open the sign-in page in a browser", exc_info=True)
        return False
