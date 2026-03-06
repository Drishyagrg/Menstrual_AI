"""
evaluation.py — Upgraded Model Evaluation Module.

Upgrades applied:
  1. evaluate_model now uses walk-forward validation (not in-sample)
     In-sample evaluation always looks better than real performance.
     Walk-forward = train on first i cycles, predict i+1 → honest score.
  2. evaluate_all_models returns tier info alongside metrics
  3. get_model_comparison_table() added for clean supervisor/report output
"""

import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error
from apps.ml_engine.regression import (
    build_feature_matrix,
    train_ridge_model,
    train_random_forest,
    train_svr,
    predict_next_length,
    predict_next_length_svr,
    TIER_RF_JOINS,
    TIER_FULL,
)
from apps.ml_engine.ewma import apply_ewma


def evaluate_model(model, cycle_lengths, scaler=None):
    """
    UPGRADED: Walk-forward (out-of-sample) evaluation.

    Previous version used in-sample predictions (model.predict(X_train))
    which always underestimates real error. Walk-forward is honest.

    For each position i (starting from 3):
      - Train on cycle_lengths[:i]
      - Predict cycle_lengths[i]
      - Compare to actual
    """
    if model is None or len(cycle_lengths) < 4:
        return None, None

    n = len(cycle_lengths)
    y_true, y_pred = [], []

    for i in range(3, n):
        history = cycle_lengths[:i]
        # Retrain on history slice
        try:
            from sklearn.linear_model import Ridge
            from sklearn.ensemble import RandomForestRegressor
            from sklearn.svm import SVR
            from sklearn.preprocessing import StandardScaler

            X, y = build_feature_matrix(history)
            if X is None or len(X) < 2:
                continue

            model_type = type(model).__name__

            if model_type == "Ridge":
                m = Ridge(alpha=1.0)
                m.fit(X, y)
                pred = predict_next_length(m, history)

            elif model_type == "RandomForestRegressor":
                if len(history) < TIER_RF_JOINS:
                    continue
                m = RandomForestRegressor(n_estimators=100, max_depth=5, random_state=42)
                m.fit(X, y)
                pred = predict_next_length(m, history)

            elif model_type == "SVR":
                if len(history) < TIER_FULL:
                    continue
                sc = StandardScaler()
                X_scaled = sc.fit_transform(X)
                m = SVR(kernel="rbf", C=10.0, epsilon=0.5)
                m.fit(X_scaled, y)
                pred = predict_next_length_svr(m, sc, history)

            else:
                continue

            if pred is not None:
                y_true.append(cycle_lengths[i])
                y_pred.append(pred)

        except Exception:
            continue

    if len(y_true) == 0:
        return None, None

    mae  = round(float(mean_absolute_error(y_true, y_pred)), 2)
    rmse = round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 2)
    return mae, rmse


def evaluate_ewma_walkforward(cycle_lengths, alpha=0.4):
    """Walk-forward evaluation for EWMA."""
    if len(cycle_lengths) < 3:
        return None, None
    y_true, y_pred = [], []
    for i in range(2, len(cycle_lengths)):
        pred = apply_ewma(cycle_lengths[:i], alpha=alpha)
        y_true.append(cycle_lengths[i])
        y_pred.append(pred)
    if not y_true:
        return None, None
    mae  = round(float(mean_absolute_error(y_true, y_pred)), 2)
    rmse = round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 2)
    return mae, rmse


def evaluate_all_models(model_results, cycle_lengths):
    """
    Evaluate all ensemble models using walk-forward validation.
    Returns: dict of {model_name: {mae, rmse, samples}}
    """
    comparison = {}

    for name, info in model_results.items():
        if name == "_ensemble":
            continue
        model  = info.get("model")
        scaler = info.get("scaler")

        if name == "ewma":
            mae, rmse = evaluate_ewma_walkforward(cycle_lengths)
            samples   = max(0, len(cycle_lengths) - 2)
        else:
            mae, rmse = evaluate_model(model, cycle_lengths, scaler=scaler)
            samples   = max(0, len(cycle_lengths) - 3)

        comparison[name] = {"mae": mae, "rmse": rmse, "samples": samples}

    return comparison


def get_model_comparison_table(cycle_lengths):
    """
    Generate a full model comparison table for report/supervisor output.
    Runs walk-forward evaluation on all methods including naive baseline.

    Returns: list of dicts with name, mae, rmse, samples, is_our_system
    """
    from apps.ml_engine.regression import (
        train_ridge_model,
        train_random_forest,
        train_svr,
    )

    n = len(cycle_lengths)
    rows = []

    # 1. Naive Average baseline
    y_true, y_pred = [], []
    for i in range(2, n):
        y_true.append(cycle_lengths[i])
        y_pred.append(float(np.mean(cycle_lengths[:i])))
    if y_true:
        mae  = round(float(mean_absolute_error(y_true, y_pred)), 2)
        rmse = round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 2)
        rows.append({"name": "Naive Average (Baseline)", "mae": mae, "rmse": rmse,
                     "samples": len(y_true), "is_our_system": False})

    # 2. EWMA only
    mae, rmse = evaluate_ewma_walkforward(cycle_lengths)
    rows.append({"name": "EWMA Only", "mae": mae, "rmse": rmse,
                 "samples": max(0, n - 2), "is_our_system": False})

    # 3. Ridge only
    ridge_model = train_ridge_model(cycle_lengths)
    mae, rmse   = evaluate_model(ridge_model, cycle_lengths)
    rows.append({"name": "Ridge Regression Only", "mae": mae, "rmse": rmse,
                 "samples": max(0, n - 3), "is_our_system": False})

    # 4. Random Forest only
    if n >= TIER_RF_JOINS:
        rf_model  = train_random_forest(cycle_lengths)
        mae, rmse = evaluate_model(rf_model, cycle_lengths)
        rows.append({"name": "Random Forest Only", "mae": mae, "rmse": rmse,
                     "samples": max(0, n - 3), "is_our_system": False})

    # 5. SVR only
    if n >= TIER_FULL:
        svr_model, svr_scaler = train_svr(cycle_lengths)
        mae, rmse = evaluate_model(svr_model, cycle_lengths, scaler=svr_scaler)
        rows.append({"name": "SVR Only", "mae": mae, "rmse": rmse,
                     "samples": max(0, n - 3), "is_our_system": False})

    # 6. Our system — full ensemble walk-forward
    from apps.ml_engine.baseline_comparison import ensemble_predictions, compute_metrics
    y_true_ens, y_pred_ens = ensemble_predictions(cycle_lengths)
    mae, rmse = compute_metrics(y_true_ens, y_pred_ens)
    rows.append({"name": "Ensemble (Ridge+RF+SVR+EWMA) ← OUR SYSTEM",
                 "mae": mae, "rmse": rmse,
                 "samples": len(y_true_ens), "is_our_system": True})

    return rows


def print_comparison_table(cycle_lengths, label="Model Comparison"):
    """Pretty-print comparison table to console (for Django shell demo)."""
    rows = get_model_comparison_table(cycle_lengths)
    print(f"\n{'=' * 68}")
    print(f"  {label}  (n={len(cycle_lengths)} cycles)")
    print(f"{'=' * 68}")
    print(f"  {'Method':<42} {'MAE':>5} {'RMSE':>6} {'Samples':>7}")
    print(f"  {'-' * 63}")
    for r in rows:
        flag = " ★" if r["is_our_system"] else ""
        mae  = str(r["mae"])  if r["mae"]  is not None else "N/A"
        rmse = str(r["rmse"]) if r["rmse"] is not None else "N/A"
        print(f"  {r['name']:<42} {mae:>5} {rmse:>6} {str(r['samples']):>7}{flag}")
    print(f"{'=' * 68}")
    print("  ★ = Our System   |   Lower MAE/RMSE = better\n")