"""
QTNF Tool — Derivatives scoring (funding, OI, L/S ratio, liquidation spike).

NOTE: Core logic to be filled in from spec.
"""

from collections import deque

from qtnf_types import DerivativesData


def compute_derivatives_score(
    derivs: DerivativesData,
    liq_buffer: deque,
    has_futures_data: bool,
) -> tuple[float, list[str]]:
    """
    Returns (score [0..100], flags).
    For coins with no futures data, score = 50.0 + flag NO_FUTURES_DATA.
    """
    # TODO: fill in from spec — placeholder
    if not has_futures_data:
        return (50.0, ["NO_FUTURES_DATA"])
    return (50.0, [])
