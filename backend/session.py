"""
QTNF Tool — Section 07: Trading session detector (UTC hour-based).

ASIAN          : 00:00–07:59 → allowed, size −30%, min Corr Score > 75
LONDON         : 08:00–12:59 → full signals
NY_LONDON_CROSS: 13:00–13:59 → NO new entries
NEW_YORK       : 14:00–21:59 → full signals (best)
OFF_HOURS      : 22:00–23:59 → NO new entries
"""

from datetime import datetime, timezone

from constants import SESSION_BOUNDARIES, SESSIONS_BLOCKED
from qtnf_types import Session


def get_current_session(now: datetime | None = None) -> Session:
    if now is None:
        now = datetime.now(timezone.utc)
    h = now.hour
    for name, (start, end) in SESSION_BOUNDARIES.items():
        if start <= h < end:
            return Session(name)
    return Session.OffHours


def is_session_blocked(session: Session) -> bool:
    """True if no new entries allowed (NY/London cross or off-hours)."""
    return session.value in SESSIONS_BLOCKED


def session_size_multiplier(session: Session) -> float:
    """Section 15 Step 5 — Asian session reduces size by 30%."""
    if session == Session.Asian:
        return 0.70
    return 1.00
