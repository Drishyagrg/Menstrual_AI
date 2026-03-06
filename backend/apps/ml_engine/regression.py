"""
regression.py — Upgraded ML Engine for Menstrual Cycle Prediction.

Upgrades applied:
  1. Tiered small-data strategy
       n=1–2  → EWMA only (no ML)
       n=3–4  → Ridge + EWMA (RF/SVR skip — too few training samples)
       n=5–9  → Ridge + RF + EWMA
       n=10+  → Full ensemble: Ridge + RF + SVR + EWMA
  2. EWMA weight now computed from its own MAE — no longer hardcoded 1.0
     (prevents EWMA unfairly dominating when ML models perform better)
  3. build_feature_matrix already correct (no data leakage — uses history[:i])
  4. Model agreement confidence now includes per-model predictions in result
  5. Spread confidence thresholds tightened (1.0 / 2.0 instead of 1.5 / 3.0)
  6. next_start_date helper added here so views/services don't recompute it
  7. All existing production guards preserved (clamping, validation, cache, logging)
"""

import hashlib
import logging
import numpy as np
from datetime import date, timedelta
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.svm import SVR
from sklearn.preprocessing import StandardScaler
from apps.ml_engine.ewma import apply_ewma

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════
# CONSTANTS
# ══════════════════════════════════════════════════════
MIN_CYCLE_DAYS = 15
MAX_CYCLE_DAYS = 60
DEFAULT_CYCLE  = 28

# ── Tiered model activation thresholds (small-data strategy) ──
TIER_EWMA_ONLY   = 2   # n ≤ 2  → EWMA only
TIER_RIDGE_EWMA  = 4   # n 3–4  → Ridge + EWMA
TIER_RF_JOINS    = 5   # n 5–9  → Ridge + RF + EWMA
TIER_FULL        = 10  # n ≥ 10 → Ridge + RF + SVR + EWMA


# ══════════════════════════════════════════════════════
# MODEL CACHE
# ══════════════════════════════════════════════════════
_model_cache = {}

def _cycle_hash(cycle_lengths):
    return hashlib.md5(cycle_lengths.tobytes()).hexdigest()

def _get_cached_models(cycle_lengths):
    return _model_cache.get(_cycle_hash(cycle_lengths))

def _set_cached_models(cycle_lengths, result):
    if len(_model_cache) > 100:
        oldest_key = next(iter(_model_cache))
        del _model_cache[oldest_key]
    _model_cache[_cycle_hash(cycle_lengths)] = result

def clear_model_cache():
    """Call this whenever a user logs a new cycle."""
    _model_cache.clear()


# ══════════════════════════════════════════════════════
# INPUT VALIDATION
# ══════════════════════════════════════════════════════

def validate_cycle_lengths(cycle_lengths):
    """Filter out biologically implausible cycle lengths."""
    valid = []
    for length in cycle_lengths:
        if MIN_CYCLE_DAYS <= length <= MAX_CYCLE_DAYS:
            valid.append(length)
        else:
            logger.warning(f"Discarded implausible cycle length: {length} days")
    return np.array(valid, dtype=float)

def clamp_prediction(value):
    """Clamp prediction to plausible range [15, 60]."""
    if value is None:
        return None
    return round(float(np.clip(value, MIN_CYCLE_DAYS, MAX_CYCLE_DAYS)), 2)

def prepare_cycle_data(cycle_records):
    """
    Convert CycleRecord queryset → validated numpy array of cycle lengths.
    Equation (4.1): Ci = StartDate(i+1) - StartDate(i)
    """
    dates = sorted([c.start_date for c in cycle_records])
    cycle_lengths = [(dates[i] - dates[i - 1]).days for i in range(1, len(dates))]
    return validate_cycle_lengths(np.array(cycle_lengths, dtype=float))


# ══════════════════════════════════════════════════════
# FEATURE ENGINEERING
# ══════════════════════════════════════════════════════

def compute_features(cycle_lengths):
    """
    Compute statistical features from cycle history.
    Eq (4.2): µ = mean, Eq (4.3): σ = std_dev, Eq (4.4): T = trend
    """
    if len(cycle_lengths) < 2:
        return None
    mu    = np.mean(cycle_lengths)
    sigma = np.std(cycle_lengths)
    trend = float(cycle_lengths[-1] - cycle_lengths[-2])
    return {
        "mean":    round(float(mu), 2),
        "std_dev": round(float(sigma), 2),
        "trend":   round(trend, 2),
    }

def build_feature_matrix(cycle_lengths):
    """
    Build [prev, mean, std_dev, trend] feature matrix.
    Uses only history[:i] at each step — no data leakage.
    """
    if len(cycle_lengths) < 2:
        return None, None
    X, y = [], []
    for i in range(1, len(cycle_lengths)):
        history = cycle_lengths[:i]
        prev    = cycle_lengths[i - 1]
        mu      = float(np.mean(history))
        sigma   = float(np.std(history))
        trend   = float(cycle_lengths[i-1] - cycle_lengths[i-2]) if i >= 2 else 0.0
        X.append([prev, mu, sigma, trend])
        y.append(cycle_lengths[i])
    return np.array(X), np.array(y)

def _make_prediction_row(cycle_lengths):
    """Build a single-row feature vector for the next prediction."""
    features = compute_features(cycle_lengths)
    if features is None:
        return None
    last  = float(cycle_lengths[-1])
    trend = float(cycle_lengths[-1] - cycle_lengths[-2]) if len(cycle_lengths) >= 2 else 0.0
    return np.array([[last, features["mean"], features["std_dev"], trend]])


# ══════════════════════════════════════════════════════
# MODEL TRAINING
# ══════════════════════════════════════════════════════

def train_ridge_model(cycle_lengths):
    """Ridge Regression — Section 4.4.1. λ=1.0 regularization."""
    if len(cycle_lengths) < 3:
        return None
    X, y = build_feature_matrix(cycle_lengths)
    if X is None or len(X) < 2:
        return None
    model = Ridge(alpha=1.0)
    model.fit(X, y)
    return model

def train_random_forest(cycle_lengths):
    """
    Random Forest — Section 4.4.2.
    Only activated when n ≥ TIER_RF_JOINS (5 cycles).
    With fewer cycles, 2 training samples and 100 trees = overfitting.
    """
    if len(cycle_lengths) < TIER_RF_JOINS:
        return None
    X, y = build_feature_matrix(cycle_lengths)
    if X is None or len(X) < 2:
        return None
    model = RandomForestRegressor(n_estimators=100, max_depth=5, random_state=42)
    model.fit(X, y)
    return model

def train_svr(cycle_lengths):
    """
    SVR — Section 4.4.3.
    Only activated when n ≥ TIER_FULL (10 cycles).
    SVR with StandardScaler on 2–3 samples produces unreliable scaling statistics.
    Returns: (model, scaler) or (None, None)
    """
    if len(cycle_lengths) < TIER_FULL:
        return None, None
    X, y = build_feature_matrix(cycle_lengths)
    if X is None or len(X) < 2:
        return None, None
    scaler  = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    model   = SVR(kernel="rbf", C=10.0, epsilon=0.5)
    model.fit(X_scaled, y)
    return model, scaler


# ══════════════════════════════════════════════════════
# PREDICTION HELPERS
# ══════════════════════════════════════════════════════

def predict_next_length(model, cycle_lengths):
    """Predict next cycle length using Ridge or RF model."""
    if model is None or len(cycle_lengths) < 2:
        return None
    X_new = _make_prediction_row(cycle_lengths)
    if X_new is None:
        return None
    return clamp_prediction(model.predict(X_new)[0])

def predict_next_length_svr(model, scaler, cycle_lengths):
    """Predict next cycle length using SVR model (requires scaler)."""
    if model is None or scaler is None or len(cycle_lengths) < 2:
        return None
    X_new = _make_prediction_row(cycle_lengths)
    if X_new is None:
        return None
    return clamp_prediction(model.predict(scaler.transform(X_new))[0])


# ══════════════════════════════════════════════════════
# WEIGHT COMPUTATION
# ══════════════════════════════════════════════════════

def _compute_model_weight(model, cycle_lengths, scaler=None, n_cycles=None):
    """
    Compute inverse-MAE weight for a model.
    FIX: Only use MAE-based weighting when n >= 5.
    For small data (n < 5), MAE on 2 samples is noise — use equal weights.
    """
    if n_cycles is not None and n_cycles < 5:
        return 1.0  # Equal weights for small data
    try:
        from apps.ml_engine.evaluation import evaluate_model
        mae, _ = evaluate_model(model, cycle_lengths, scaler=scaler)
        if mae is None or mae == 0:
            return 1.0
        return max(0.1, 1.0 / mae)
    except Exception:
        return 1.0


# ══════════════════════════════════════════════════════
# EWMA WEIGHT (FIX — no longer hardcoded 1.0)
# ══════════════════════════════════════════════════════

def _compute_ewma_weight(cycle_lengths, alpha=0.4):
    """
    Compute inverse-MAE weight for EWMA (same scheme as ML models).
    Previously hardcoded to 1.0 — this gave EWMA unfair advantage
    when ML models had lower MAE. Now EWMA competes fairly.
    """
    n = len(cycle_lengths)
    if n < 3:
        return 1.0  # Only signal available — full weight
    if n < 5:
        return 1.0  # Small data: equal weights

    y_true, y_pred = [], []
    for i in range(2, n):
        history = cycle_lengths[:i]
        pred    = apply_ewma(history, alpha=alpha)
        y_true.append(cycle_lengths[i])
        y_pred.append(pred)

    if not y_true:
        return 1.0
    mae = float(np.mean(np.abs(np.array(y_true) - np.array(y_pred))))
    return max(0.1, 1.0 / mae) if mae > 0 else 1.0


# ══════════════════════════════════════════════════════
# ENSEMBLE PREDICT — MAIN FUNCTION
# ══════════════════════════════════════════════════════

def ensemble_predict(cycle_lengths, use_cache=True):
    """
    Production Ensemble Prediction — Section 4.4.4 (Fully Upgraded).

    Tiered strategy based on data availability:
      n ≤ 2  → EWMA only
      n 3–4  → Ridge + EWMA
      n 5–9  → Ridge + RF + EWMA
      n ≥ 10 → Ridge + RF + SVR + EWMA

    All models weighted by inverse-MAE (including EWMA — no longer hardcoded).
    Equal weights used when n < 5 (too few samples for reliable MAE).

    Returns: (final_prediction, result_info_dict)
    """
    cycle_lengths = validate_cycle_lengths(cycle_lengths)
    n = len(cycle_lengths)

    if n < 1:
        return None, {}

    # EWMA-only tier (n ≤ 2)
    if n <= TIER_EWMA_ONLY:
        ewma_pred = clamp_prediction(apply_ewma(cycle_lengths, alpha=0.4))
        return ewma_pred, {
            "ewma": {"prediction": ewma_pred, "weight": 1.0},
            "_ensemble": {
                "final_prediction": ewma_pred,
                "spread": 0.0,
                "confidence": "low",
                "models_used": 1,
                "tier": f"ewma_only (n={n})",
            },
        }

    # Check cache (only for n ≥ 3)
    if use_cache:
        cached = _get_cached_models(cycle_lengths)
        if cached is not None:
            logger.info("Returning cached ensemble prediction")
            return cached

    results = {}

    # ── Ridge (n ≥ 3) ────────────────────────────────
    try:
        ridge_model = train_ridge_model(cycle_lengths)
        ridge_pred  = predict_next_length(ridge_model, cycle_lengths)
        if ridge_pred is not None:
            weight = _compute_model_weight(ridge_model, cycle_lengths, n_cycles=n)
            results["ridge"] = {"prediction": ridge_pred, "weight": weight, "model": ridge_model}
    except Exception as e:
        logger.error(f"Ridge failed: {e}")

    # ── Random Forest (n ≥ 5) ────────────────────────
    if n >= TIER_RF_JOINS:
        try:
            rf_model = train_random_forest(cycle_lengths)
            rf_pred  = predict_next_length(rf_model, cycle_lengths)
            if rf_pred is not None:
                weight = _compute_model_weight(rf_model, cycle_lengths, n_cycles=n)
                results["random_forest"] = {"prediction": rf_pred, "weight": weight, "model": rf_model}
        except Exception as e:
            logger.error(f"Random Forest failed: {e}")

    # ── SVR (n ≥ 10) ─────────────────────────────────
    if n >= TIER_FULL:
        try:
            svr_model, svr_scaler = train_svr(cycle_lengths)
            svr_pred = predict_next_length_svr(svr_model, svr_scaler, cycle_lengths)
            if svr_pred is not None:
                weight = _compute_model_weight(svr_model, cycle_lengths, scaler=svr_scaler, n_cycles=n)
                results["svr"] = {"prediction": svr_pred, "weight": weight, "model": svr_model, "scaler": svr_scaler}
        except Exception as e:
            logger.error(f"SVR failed: {e}")

    # ── EWMA (always included) ────────────────────────
    try:
        ewma_pred = clamp_prediction(apply_ewma(cycle_lengths, alpha=0.4))
        if ewma_pred is not None:
            ewma_weight = _compute_ewma_weight(cycle_lengths)  # FIX: no longer hardcoded 1.0
            results["ewma"] = {"prediction": ewma_pred, "weight": ewma_weight}
    except Exception as e:
        logger.error(f"EWMA failed: {e}")

    if not results:
        return None, {}

    # ── Weighted ensemble average ─────────────────────
    preds   = [v["prediction"] for v in results.values()]
    weights = [v["weight"]     for v in results.values()]
    total_weight = sum(weights)
    final = clamp_prediction(sum(p * w for p, w in zip(preds, weights)) / total_weight)

    # ── Confidence: model agreement ───────────────────
    spread = float(np.std(preds)) if len(preds) > 1 else 0.0
    # Tightened thresholds: < 1.0 = high, < 2.0 = medium, else low
    confidence = "high" if spread < 1.0 else ("medium" if spread < 2.0 else "low")

    # Determine which tier was used
    if n >= TIER_FULL:
        tier = f"full_ensemble (n={n})"
    elif n >= TIER_RF_JOINS:
        tier = f"ridge_rf_ewma (n={n})"
    elif n >= 3:
        tier = f"ridge_ewma (n={n})"
    else:
        tier = f"ewma_only (n={n})"

    # ── Build result dict ─────────────────────────────
    result_info = {}
    for name, info in results.items():
        result_info[name] = {"prediction": info["prediction"], "weight": round(info["weight"], 4)}
        if "model"  in info: result_info[name]["model"]  = info["model"]
        if "scaler" in info: result_info[name]["scaler"] = info["scaler"]

    result_info["_ensemble"] = {
        "final_prediction": final,
        "spread":           round(spread, 2),
        "confidence":       confidence,
        "models_used":      len(preds),
        "tier":             tier,
    }

    cache_value = (final, result_info)
    if use_cache:
        _set_cached_models(cycle_lengths, cache_value)

    return final, result_info


# ══════════════════════════════════════════════════════
# NEXT START DATE HELPER
# ══════════════════════════════════════════════════════

def predict_next_start_date_from_lengths(cycle_lengths, last_start_date):
    """
    Compute predicted next period start date.
    Combines ensemble cycle length prediction with last known start date.

    Args:
        cycle_lengths: validated numpy array of cycle lengths
        last_start_date: date object of last period start

    Returns: predicted date or None
    """
    final, _ = ensemble_predict(cycle_lengths)
    if final is None:
        return None
    return last_start_date + timedelta(days=round(final))


# ══════════════════════════════════════════════════════
# CONFIDENCE INTERVAL
# ══════════════════════════════════════════════════════

def compute_confidence_interval(cycle_lengths, z=1.96):
    """
    Compute 95% prediction interval for cycle length.
    Uses ±z * sigma (prediction interval for individual value,
    not standard error — correct for forecasting a single future cycle).

    Returns: (lower_bound, upper_bound) as integers, or (None, None)
    """
    if len(cycle_lengths) < 3:
        return None, None
    mean  = float(np.mean(cycle_lengths))
    sigma = float(np.std(cycle_lengths))
    lower = max(MIN_CYCLE_DAYS, round(mean - z * sigma))
    upper = min(MAX_CYCLE_DAYS, round(mean + z * sigma))
    return lower, upper