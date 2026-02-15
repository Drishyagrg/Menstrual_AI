def apply_ewma(cycle_lengths, alpha=0.4):
    """
    Apply Exponential Weighted Moving Average.
    """
    if len(cycle_lengths) == 0:
        return None

    s= cycle_lengths[0]

    for length in cycle_lengths[1:]:
        s = alpha * length + (1 - alpha) * s

    return s