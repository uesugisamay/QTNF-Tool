"""
QTNF Tool — Trading session detector (UTC hour-based).
"""

from datetime import datetime, timezone

from qtnf_types import Session


def get_current_session(now: datetime | None = None) -> Session:
    """
    UTC hour-based session detection.
    Asian:           00:00–07:00 UTC
    London:          07:00–12:00 UTC
    NY/London cross: 12:00–16:00 UTC
    New York:        16:00–21:00 UTC
    OffHours:        21:00–24:00 UTC
    """
    if now is None:
        now = datetime.now(timezone.utc)
    h = now.hour
    if 0 <= h < 7:
        return Session.Asian
    if 7 <= h < 12:
        return Session.London
    if 12 <= h < 16:
        return Session.NyLondonCross
    if 16 <= h < 21:
        return Session.NewYork
    return Session.OffHours
