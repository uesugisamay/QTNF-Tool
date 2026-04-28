"""
QTNF Tool — Composite score (weighted sum of module scores).

NOTE: Core logic to be filled in from spec.
"""

from qtnf_types import ScoreBreakdown


def compose_score(
    correlation: float,
    regime: float,
    derivatives: float,
    momentum: float,
    mtf_adjustment: float,
) -> ScoreBreakdown:
    """
    Returns ScoreBreakdown with composite computed via weighted formula.
    """
    # TODO: fill in from spec — placeholder weighting
    composite = (
        correlation * 0.20
        + regime * 0.20
        + derivatives * 0.20
        + momentum * 0.30
        + mtf_adjustment * 0.10
    )
    return ScoreBreakdown(
        correlation=correlation,
        regime=regime,
        derivatives=derivatives,
        momentum=momentum,
        mtf_adjustment=mtf_adjustment,
        composite=composite,
    )
