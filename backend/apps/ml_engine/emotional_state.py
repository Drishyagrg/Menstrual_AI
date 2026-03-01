"""
Emotional State Classification — Logistic Regression.
New ML feature that classifies emotional state based on daily logs.

Inputs:  mood_score, energy_level, symptom_intensity, cycle_day
Outputs: stable | irritable | anxious

Uses a pre-defined rule-based fallback when no trained model is available.
When a trained model is loaded, it uses Logistic Regression for classification.
"""
import os
import numpy as np
import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

# Path to saved model (will be created by training notebook)
MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saved_models")
MODEL_PATH = os.path.join(MODEL_DIR, "emotional_state_model.pkl")
SCALER_PATH = os.path.join(MODEL_DIR, "emotional_state_scaler.pkl")

# Emotional state labels
STATES = ["stable", "irritable", "anxious"]

# Mood string → numeric score mapping
MOOD_SCORES = {
    "happy": 5,
    "neutral": 3,
    "low": 2,
    "sad": 1,
    "irritable": 1,
}


def _load_model():
    """Load trained model and scaler if available."""
    if os.path.exists(MODEL_PATH) and os.path.exists(SCALER_PATH):
        model = joblib.load(MODEL_PATH)
        scaler = joblib.load(SCALER_PATH)
        return model, scaler
    return None, None


def _rule_based_fallback(mood_score, energy, intensity, cycle_day):
    """
    Rule-based classification when no trained model is available.
    Uses simple thresholds derived from domain knowledge.
    """
    # Anxious: high intensity + low energy + near period (cycle day > 24)
    if intensity >= 6 and energy <= 3:
        return "anxious"
    if mood_score <= 1 and cycle_day >= 24:
        return "anxious"

    # Irritable: low mood or irritable mood + moderate symptoms
    if mood_score <= 2 and intensity >= 4:
        return "irritable"
    if mood_score <= 1:
        return "irritable"

    # Stable: everything else
    return "stable"


def classify_emotional_state(daily_log, cycles=None):
    """
    Classify emotional state from a DailyLog instance.
    Uses trained Logistic Regression model if available,
    otherwise falls back to rule-based classification.

    Args:
        daily_log: DailyLog model instance
        cycles: list of CycleRecord objects (for computing cycle_day)

    Returns: "stable", "irritable", or "anxious"
    """
    # Extract features from daily log
    mood_str = daily_log.mood or "neutral"
    mood_score = MOOD_SCORES.get(mood_str, 3)
    energy = daily_log.energy or 5
    intensity = daily_log.intensity or 0

    # Compute cycle day (days since last period start)
    cycle_day = 14  # default to mid-cycle
    if cycles:
        sorted_cycles = sorted(cycles, key=lambda c: c.start_date)
        if sorted_cycles:
            last_start = sorted_cycles[-1].start_date
            cycle_day = (daily_log.log_date - last_start).days
            cycle_day = max(1, min(cycle_day, 45))  # clamp

    features = np.array([[mood_score, energy, intensity, cycle_day]], dtype=float)

    # Try trained model first
    model, scaler = _load_model()
    if model is not None and scaler is not None:
        features_scaled = scaler.transform(features)
        prediction = model.predict(features_scaled)
        return STATES[int(prediction[0])]

    # Fallback to rules
    return _rule_based_fallback(mood_score, energy, intensity, cycle_day)


def classify_with_confidence(daily_log, cycles=None):
    """
    Classify emotional state and return confidence probabilities.
    Returns: (state, confidence_dict)
    """
    mood_str = daily_log.mood or "neutral"
    mood_score = MOOD_SCORES.get(mood_str, 3)
    energy = daily_log.energy or 5
    intensity = daily_log.intensity or 0

    cycle_day = 14
    if cycles:
        sorted_cycles = sorted(cycles, key=lambda c: c.start_date)
        if sorted_cycles:
            last_start = sorted_cycles[-1].start_date
            cycle_day = (daily_log.log_date - last_start).days
            cycle_day = max(1, min(cycle_day, 45))

    features = np.array([[mood_score, energy, intensity, cycle_day]], dtype=float)

    model, scaler = _load_model()
    if model is not None and scaler is not None:
        features_scaled = scaler.transform(features)
        prediction = model.predict(features_scaled)
        probas = model.predict_proba(features_scaled)[0]
        state = STATES[int(prediction[0])]
        confidence = {STATES[i]: round(float(probas[i]), 3) for i in range(len(STATES))}
        return state, confidence

    # Fallback — no probabilities available
    state = _rule_based_fallback(mood_score, energy, intensity, cycle_day)
    return state, {s: (1.0 if s == state else 0.0) for s in STATES}


def train_emotional_model(X, y):
    """
    Train Logistic Regression model for emotional state classification.
    X: numpy array of shape (n_samples, 4) — [mood_score, energy, intensity, cycle_day]
    y: numpy array of shape (n_samples,) — labels (0=stable, 1=irritable, 2=anxious)

    Saves trained model and scaler to disk.
    Returns: trained model, scaler, accuracy
    """
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, classification_report

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    X_train, X_test, y_train, y_test = train_test_split(
        X_scaled, y, test_size=0.2, random_state=42, stratify=y
    )

    model = LogisticRegression(
        multi_class="multinomial",
        solver="lbfgs",
        max_iter=1000,
        random_state=42,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    report = classification_report(y_test, y_pred, target_names=STATES)

    # Save model
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)

    return model, scaler, accuracy, report
