import statistics
from datetime import timedelta


def get_cycle_lengths(cycles):
    """Equation (4.1): Ci = StartDate(i+1) - StartDate(i)"""
    lengths = []
    for i in range(1, len(cycles)):
        delta = (cycles[i].start_date - cycles[i - 1].start_date).days
        if 10 < delta < 200:   # sanity filter
            lengths.append(delta)
    return lengths


def mean_cycle_length(cycles):
    """Equation (4.2): µ = (1/n) * Σ Ci"""
    if len(cycles) < 2:
        return None
    lengths = get_cycle_lengths(cycles)
    if not lengths:
        return None
    return round(sum(lengths) / len(lengths), 2)


def cycle_variability(cycles):
    """
    Equation (4.3): σ = sqrt((1/n) * Σ(Ci - µ)²)
    Returns standard deviation of cycle lengths.
    Requires at least 3 cycles for meaningful variability.
    """
    if len(cycles) < 3:
        return None
    lengths = get_cycle_lengths(cycles)
    if len(lengths) < 2:
        return None
    return round(statistics.stdev(lengths), 2)


def recent_trend(cycles):
    """
    Equation (4.4): T = Cn - Cn-1
    Captures short-term directional change in cycle length.
    """
    lengths = get_cycle_lengths(cycles)
    if len(lengths) < 2:
        return None
    return round(lengths[-1] - lengths[-2], 2)


def variability_type(value, threshold=5):
    """
    Cycle Variability Classification — Section 4.8.
    Regular: σ < τ
    Irregular: σ ≥ τ   (where τ = threshold, default 5 days)
    """
    if value is None:
        return "Insufficient data"
    if value <= 2:
        return "Regular"
    if value <= threshold:
        return "Moderately Irregular"
    return "Irregular"


def predict_next_start_date(cycles):
    """
    Equation (4.9): Dnext = Dlast + Cfinal
    Basic mean-based prediction used by reminder + chatbot.
    """
    mean = mean_cycle_length(cycles)
    if mean is None:
        return None
    last_cycle = cycles[-1]
    return last_cycle.start_date + timedelta(days=int(mean))


def confidence_interval(final_length, std_dev):
    """
    Equation (4.10): CI = Cfinal ± 1.96 * σ
    95% confidence interval for predicted cycle length.
    """
    if std_dev is None:
        return None, None
    lower = round(final_length - 1.96 * std_dev, 2)
    upper = round(final_length + 1.96 * std_dev, 2)
    return lower, upper