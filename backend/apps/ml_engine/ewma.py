import logging
import numpy as np

logger = logging.getLogger(__name__)


def apply_ewma(cycle_lengths, alpha=0.4):
    """
    Exponentially Weighted Moving Average — Section 4.5.
    Equation (4.7): St = α * Ĉt + (1 - α) * S(t-1)

    α controls responsiveness to recent cycles.
    Higher α = more weight on recent cycles.
    Lower α = smoother, more stable output.

    Production notes:
    - α is clamped to (0, 1) to prevent invalid smoothing.
    - Returns None for empty input.

    Returns the final smoothed cycle length estimate.
    """
    if len(cycle_lengths) == 0:
        return None

    # Validate alpha
    if not (0.0 < alpha < 1.0):
        logger.warning(f"Invalid EWMA alpha={alpha}, clamping to [0.01, 0.99]")
        alpha = float(np.clip(alpha, 0.01, 0.99))

    s = float(cycle_lengths[0])   # Initialize with first cycle
    for length in cycle_lengths[1:]:
        s = alpha * float(length) + (1 - alpha) * s
    return round(s, 2)


def ewma_series(cycle_lengths, alpha=0.4):
    """
    Returns the full EWMA smoothed series (for visualization).
    Useful for plotting the smoothed curve on the frontend.
    """
    if not cycle_lengths:
        return []

    if not (0.0 < alpha < 1.0):
        alpha = float(np.clip(alpha, 0.01, 0.99))

    series = [float(cycle_lengths[0])]
    for length in cycle_lengths[1:]:
        s = alpha * float(length) + (1 - alpha) * series[-1]
        series.append(round(s, 2))
    return series