from __future__ import annotations

import logging
import time
import urllib.request

logger = logging.getLogger(__name__)


def wait_for_url(url: str, timeout: float = 30.0) -> bool:
    """Wait until a local HTTP endpoint responds."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as response:
                if response.status < 500:
                    return True
        except Exception:  # noqa: BLE001
            time.sleep(0.2)
    return False


def run_window(url: str, debug: bool = False) -> None:
    """Open the pywebview desktop window. Must run on the main thread."""
    import webview

    logger.info("Opening Kivora window at %s", url)
    webview.create_window(
        "Kivora",
        url,
        width=1280,
        height=860,
        min_size=(960, 640),
        background_color="#FAFAF7",
    )
    webview.start(debug=debug)
