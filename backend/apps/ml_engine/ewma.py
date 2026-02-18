def apply_ewma(cycle_lengths, alpha=0.4):
    """
    Exponentially Weighted Moving Average — Section 4.5.
    Equation (4.7): St = α * Ĉt + (1 - α) * S(t-1)

    α controls responsiveness to recent cycles.
    Higher α = more weight on recent cycles.
    Lower α = smoother, more stable output.

    Returns the final smoothed cycle length estimate.
    """
    if len(cycle_lengths) == 0:
        return None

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

    series = [float(cycle_lengths[0])]
    for length in cycle_lengths[1:]:
        s = alpha * float(length) + (1 - alpha) * series[-1]
        series.append(round(s, 2))
    return series