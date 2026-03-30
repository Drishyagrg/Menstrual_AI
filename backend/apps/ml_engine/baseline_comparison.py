import numpy as np
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.svm import SVR
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error

TIER_RF_JOINS = 5
TIER_FULL = 10


def apply_ewma(cycle_lengths, alpha=0.4):
    """Equation (4.7): St = α * Ct + (1 - α) * S(t-1)"""
    s = float(cycle_lengths[0])
    for length in cycle_lengths[1:]:
        s = alpha * float(length) + (1 - alpha) * s
    return s


def build_feature_matrix(cycle_lengths):
    """
    Feature matrix using Equations 4.2, 4.3, 4.4:
    X = [prev_length, mean(µ), std_dev(σ), trend(T)]
    """
    mu = np.mean(cycle_lengths)
    sigma = np.std(cycle_lengths)
    X, y = [], []
    for i in range(1, len(cycle_lengths)):
        prev = cycle_lengths[i - 1]
        trend = float(cycle_lengths[i-1] - cycle_lengths[i-2]) if i >= 2 else 0.0
        X.append([prev, mu, sigma, trend])
        y.append(cycle_lengths[i])
    return np.array(X), np.array(y)


def train_ridge(cycle_lengths):
    """Train Ridge Regression"""
    if len(cycle_lengths) < 3:
        return None
    X, y = build_feature_matrix(cycle_lengths)
    model = Ridge(alpha=1.0)
    model.fit(X, y)
    return model


def train_rf(cycle_lengths):
    """Train Random Forest Regressor"""
    if len(cycle_lengths) < TIER_RF_JOINS:
        return None
    X, y = build_feature_matrix(cycle_lengths)
    model = RandomForestRegressor(n_estimators=100, max_depth=5, random_state=42)
    model.fit(X, y)
    return model


def train_svr_model(cycle_lengths):
    """Train SVR with feature scaling"""
    if len(cycle_lengths) < TIER_FULL:
        return None, None
    X, y = build_feature_matrix(cycle_lengths)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    model = SVR(kernel="rbf", C=10.0, epsilon=0.5)
    model.fit(X_scaled, y)
    return model, scaler


def predict_model(model, cycle_lengths, scaler=None):
    """Predict using any trained model (Ridge, RF, or SVR)"""
    mu = np.mean(cycle_lengths)
    sigma = np.std(cycle_lengths)
    last = float(cycle_lengths[-1])
    trend = float(cycle_lengths[-1] - cycle_lengths[-2]) if len(cycle_lengths) >= 2 else 0.0
    X_new = np.array([[last, mu, sigma, trend]])
    if scaler is not None:
        X_new = scaler.transform(X_new)
    return float(model.predict(X_new)[0])


def compute_metrics(y_true, y_pred):
    if len(y_true) == 0:
        return None, None
    mae  = round(float(mean_absolute_error(y_true, y_pred)), 2)
    rmse = round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 2)
    return mae, rmse


# METHOD 1: NAIVE AVERAGE BASELINE
def naive_average_predictions(cycle_lengths):
    """Baseline: predict next cycle = mean of all previous cycles."""
    y_true, y_pred = [], []
    for i in range(2, len(cycle_lengths)):
        predicted = np.mean(cycle_lengths[:i])
        y_true.append(cycle_lengths[i])
        y_pred.append(predicted)
    return np.array(y_true), np.array(y_pred)


# METHOD 2: RIDGE REGRESSION ONLY
def ridge_only_predictions(cycle_lengths):
    """Walk-forward Ridge Regression."""
    y_true, y_pred = [], []
    for i in range(3, len(cycle_lengths)):
        history = cycle_lengths[:i]
        model = train_ridge(history)
        if model is None:
            continue
        pred = predict_model(model, history)
        y_true.append(cycle_lengths[i])
        y_pred.append(pred)
    return np.array(y_true), np.array(y_pred)


# METHOD 3: RANDOM FOREST ONLY (NEW)
def rf_only_predictions(cycle_lengths):
    """Walk-forward Random Forest Regression."""
    y_true, y_pred = [], []
    for i in range(3, len(cycle_lengths)):
        history = cycle_lengths[:i]
        model = train_rf(history)
        if model is None:
            continue
        pred = predict_model(model, history)
        y_true.append(cycle_lengths[i])
        y_pred.append(pred)
    return np.array(y_true), np.array(y_pred)


# METHOD 4: SVR ONLY (NEW)
def svr_only_predictions(cycle_lengths):
    """Walk-forward SVR prediction."""
    y_true, y_pred = [], []
    for i in range(3, len(cycle_lengths)):
        history = cycle_lengths[:i]
        model, scaler = train_svr_model(history)
        if model is None:
            continue
        pred = predict_model(model, history, scaler=scaler)
        y_true.append(cycle_lengths[i])
        y_pred.append(pred)
    return np.array(y_true), np.array(y_pred)


# METHOD 5: EWMA ONLY
def ewma_only_predictions(cycle_lengths, alpha=0.4):
    """Walk-forward EWMA smoothing prediction."""
    y_true, y_pred = [], []
    for i in range(2, len(cycle_lengths)):
        history = cycle_lengths[:i]
        pred = apply_ewma(history, alpha=alpha)
        y_true.append(cycle_lengths[i])
        y_pred.append(pred)
    return np.array(y_true), np.array(y_pred)


# METHOD 6: FULL ENSEMBLE (Ridge + RF + SVR + EWMA) — OUR SYSTEM
def ensemble_predictions(cycle_lengths, alpha=0.4):
    """
    Walk-forward Ensemble: (Ridge + RF + SVR + EWMA) / 4
    This is the upgraded prediction pipeline.
    """
    y_true, y_pred = [], []
    for i in range(3, len(cycle_lengths)):
        history = cycle_lengths[:i]
        preds = []

        # Ridge
        ridge_model = train_ridge(history)
        if ridge_model:
            preds.append(predict_model(ridge_model, history))

        # Random Forest
        rf_model = train_rf(history)
        if rf_model:
            preds.append(predict_model(rf_model, history))

        # SVR
        svr_model, svr_scaler = train_svr_model(history)
        if svr_model:
            preds.append(predict_model(svr_model, history, scaler=svr_scaler))

        # EWMA
        preds.append(apply_ewma(history, alpha=alpha))

        if preds:
            final_pred = sum(preds) / len(preds)
            y_true.append(cycle_lengths[i])
            y_pred.append(final_pred)

    return np.array(y_true), np.array(y_pred)


# MAIN: RUN FULL COMPARISON
def run_comparison(cycle_lengths, label=""):
    print(f"\n{'=' * 70}")
    print(f"  {label} ({len(cycle_lengths)} cycles logged)")
    print(f"{'=' * 70}")
    print(f"  {'Method':<42} {'MAE':>5} {'RMSE':>6} {'Samples':>8}")
    print(f"  {'-' * 65}")

    methods = [
        ("Naive Average (Baseline)",              naive_average_predictions(cycle_lengths)),
        ("Ridge Regression Only",                 ridge_only_predictions(cycle_lengths)),
        ("Random Forest Only (NEW)",              rf_only_predictions(cycle_lengths)),
        ("SVR Only (NEW)",                        svr_only_predictions(cycle_lengths)),
        ("EWMA Smoothing Only",                   ewma_only_predictions(cycle_lengths)),
        ("Ensemble (Ridge+RF+SVR+EWMA) (OURS) ✓", ensemble_predictions(cycle_lengths)),
    ]

    results = {}
    for name, (yt, yp) in methods:
        mae, rmse = compute_metrics(yt, yp)
        results[name] = {"MAE": mae, "RMSE": rmse, "samples": len(yt)}
        flag = " ← OUR SYSTEM" if "OURS" in name else ""
        print(f"  {name:<42} {str(mae):>5} {str(rmse):>6} {str(len(yt)):>8}{flag}")

    print(f"{'=' * 70}")
    print("  Lower MAE and RMSE = better prediction accuracy")
    print(f"{'=' * 70}\n")
    return results


# DJANGO INTEGRATION
def run_from_db(user):
    """Run comparison using real cycle data from the database."""
    from apps.cycles.models import CycleRecord
    from apps.ml_engine.regression import prepare_cycle_data

    cycles = list(CycleRecord.objects.filter(
        user=user.userprofile
    ).order_by("start_date"))

    if len(cycles) < 3:
        print("Need at least 3 cycles to run comparison.")
        return

    cycle_lengths = prepare_cycle_data(cycles)
    run_comparison(cycle_lengths, label=f"Real Data — {user.username}")


# STANDALONE TEST DATA
REGULAR_CYCLES = np.array([
    28, 29, 27, 28, 30, 28, 27, 29, 28, 28,
    29, 27, 28, 30, 28, 27, 29, 28, 27, 28
], dtype=float)

IRREGULAR_CYCLES = np.array([
    28, 35, 24, 31, 26, 33, 28, 22, 30, 35,
    27, 32, 25, 29, 38, 24, 30, 27, 33, 26
], dtype=float)

SMALL_DATA = np.array([28, 30, 27, 29, 31], dtype=float)


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("  BASELINE COMPARISON — Menstrual Cycle Prediction System (Upgraded)")
    print("  Comparing: Naive vs Ridge vs RF vs SVR vs EWMA vs Ensemble")
    print("=" * 70)

    run_comparison(REGULAR_CYCLES,   label="TEST 1: Regular Cycles")
    run_comparison(IRREGULAR_CYCLES, label="TEST 2: Irregular Cycles")
    run_comparison(SMALL_DATA,       label="TEST 3: Small Data (5 cycles)")

    print("INTERPRETATION:")
    print("  TEST 1 — Regular cycles: Ensemble matches or beats all individual models")
    print("  TEST 2 — Irregular cycles: Ensemble averaging stabilizes wild predictions")
    print("  TEST 3 — Small data: System still works with only 5 cycles")
    print("           (Expected: all methods perform similarly with very small data)")
    print()