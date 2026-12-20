"""Display bundled notices offline. No user paths, network, registration or license checks."""
from pathlib import Path

from core import Problem


PRODUCT = "RUNE — Reach Users, No Exceptions"
VERSION = "0.2.0-dev.20261226"
SPDX = "GPL-3.0-only"
ROOT = Path(__file__).resolve().parent.parent


def terms():
    """Return the full notices only on request. A missing copy never blocks normal use."""
    parts = []
    for name in ("NOTICE", "LICENSE"):
        path = ROOT / name
        try:
            if path.is_symlink() or not path.is_file():
                raise Problem("notice_unavailable")
            with path.open("rb") as stream:
                data = stream.read(65537)
            if not data.strip() or len(data) > 65536:
                raise Problem("notice_unavailable")
            parts.append(data.decode("utf-8"))
        except (OSError, UnicodeError):
            raise Problem("notice_unavailable") from None
    return "\n".join(parts)
