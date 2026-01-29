from datetime import timedelta
import statistics

def get_cycle_lengths(cycles):
    lengths= []
    for i in range(1, len(cycles)):
        delta = (cycles[i].start_date - cycles[i-1].start_date).days
        lengths.append(delta)
    return lengths

def mean_cycle_length(cycles):
    if len(cycles) <2:
        return None
    lengths = get_cycle_lengths(cycles)
    return round(sum(lengths) / len(lengths))

def cycle_variability(cycles):
    if len(cycles) < 4:
        return None
    lengths = get_cycle_lengths(cycles)
    return round(statistics.stdev(lengths),2)

def variability_type(value):
    if value is None:
        return "Insufficient data"
    if value <=2:
        return "Regular"
    if value <=5:
        return "Moderately Irregular"
    return "Irregular"

def predict_next_start_date(cycles):
    mean = mean_cycle_length(cycles)
    if mean is None:
        return None
    last_cycle = cycles[-1]
    return last_cycle.start_date + timedelta(days=mean)
    
