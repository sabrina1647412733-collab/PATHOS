"""Deterministic fixed-origin holdout evaluation (Ridge, Seasonal-Fourier Ridge, GBDT, Persistence)
and closed-population SEIR."""
import numpy as np
from scipy.integrate import solve_ivp
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

VERSION = 'pathos-research-1.1'


def _fourier(t: int, period: float = 52.1775) -> list[float]:
    w1 = 2.0 * np.pi * t / period
    w2 = 4.0 * np.pi * t / period
    return [float(np.sin(w1)), float(np.cos(w1)), float(np.sin(w2)), float(np.cos(w2))]


def evaluate(values, train_count, alpha=1.0, lags=4):
    values = np.asarray(values, dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError('Missing, nonfinite or negative revised counts are unsupported; no values imputed')
    if train_count < 30 or len(values) - train_count < 4 or len(values) - train_count > 26:
        raise ValueError('Need >=30 training weeks and 4..26 test weeks')
    train = values[:train_count]
    n_test = len(values) - train_count
    actual = values[train_count:]
    baseline = np.full(n_test, train[-1])

    # 1. Classic Autoregressive Ridge
    X_ar = np.array([train[i - lags:i][::-1] for i in range(lags, len(train))])
    y = train[lags:]
    ridge_model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
    ridge_model.fit(X_ar, y)
    hist_ridge = list(train)
    pred_ridge = []
    for _ in range(n_test):
        p = max(0.0, float(ridge_model.predict([hist_ridge[-lags:][::-1]])[0]))
        if not np.isfinite(p):
            raise ValueError('Model produced nonfinite prediction')
        pred_ridge.append(p)
        hist_ridge.append(p)

    # 2. Seasonal Fourier-Harmonic Ridge (lags + 52-week Fourier harmonics)
    X_sea = np.array([[*train[i - lags:i][::-1], *_fourier(i)] for i in range(lags, len(train))])
    sea_model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
    sea_model.fit(X_sea, y)
    hist_sea = list(train)
    pred_sea = []
    for step in range(n_test):
        t_idx = train_count + step
        p = max(0.0, float(sea_model.predict([[*hist_sea[-lags:][::-1], *_fourier(t_idx)]])[0]))
        if not np.isfinite(p):
            raise ValueError('Seasonal model produced nonfinite prediction')
        pred_sea.append(p)
        hist_sea.append(p)

    # 3. Gradient Boosted Decision Trees (nonlinear lag + seasonal features)
    gbdt_model = GradientBoostingRegressor(
        n_estimators=80, max_depth=3, learning_rate=0.08, subsample=0.85, random_state=20261108
    )
    gbdt_model.fit(X_sea, y)
    hist_gbdt = list(train)
    pred_gbdt = []
    for step in range(n_test):
        t_idx = train_count + step
        p = max(0.0, float(gbdt_model.predict([[*hist_gbdt[-lags:][::-1], *_fourier(t_idx)]])[0]))
        if not np.isfinite(p):
            raise ValueError('GBDT model produced nonfinite prediction')
        pred_gbdt.append(p)
        hist_gbdt.append(p)

    def bootstrap(pred, resamples=2000):
        pred = np.asarray(pred, dtype=float)
        rng = np.random.default_rng(20261108)
        n = len(actual)
        mae = []
        rmse = []
        for _ in range(resamples):
            index = rng.integers(0, n, n)
            error = actual[index] - pred[index]
            mae.append(float(np.mean(np.abs(error))))
            rmse.append(float(np.sqrt(np.mean(error * error))))
        return {
            'mae_ci95': [float(np.quantile(mae, .025)), float(np.quantile(mae, .975))],
            'rmse_ci95': [float(np.quantile(rmse, .025)), float(np.quantile(rmse, .975))],
            'seed': 20261108,
            'resamples': resamples,
        }

    def scores(pred):
        return {
            'mae': float(np.mean(np.abs(actual - pred))),
            'rmse': float(np.sqrt(np.mean((actual - pred) ** 2))),
            **bootstrap(pred),
        }

    def paired(pred, label='Ridge'):
        pred = np.asarray(pred, dtype=float)
        difference = np.abs(actual - pred) - np.abs(actual - baseline)
        rng = np.random.default_rng(20261108)
        samples = []
        for _ in range(2000):
            index = rng.integers(0, len(difference), len(difference))
            samples.append(float(np.mean(difference[index])))
        return {
            'mae_difference': float(np.mean(difference)),
            'mae_difference_ci95': [float(np.quantile(samples, .025)), float(np.quantile(samples, .975))],
            'seed': 20261108,
            'resamples': 2000,
            'interpretation': f'negative values favour {label} over persistence baseline',
        }

    paired_ridge = paired(pred_ridge, 'Ridge')
    paired_sea = paired(pred_sea, 'Seasonal-Ridge')
    paired_gbdt = paired(pred_gbdt, 'GBDT')

    return {
        'ridge': pred_ridge,
        'seasonal_ridge': pred_sea,
        'gbdt': pred_gbdt,
        'baseline': baseline.tolist(),
        'actual': actual.tolist(),
        'metrics': {
            'ridge': scores(pred_ridge),
            'seasonal_ridge': scores(pred_sea),
            'gbdt': scores(pred_gbdt),
            'baseline': scores(baseline),
        },
        'paired_comparison': paired_ridge,
        'paired_comparisons': {
            'ridge': paired_ridge,
            'seasonal_ridge': paired_sea,
            'gbdt': paired_gbdt,
        },
        'evaluation': 'fixed-origin recursive holdout; no test observations used as lag features; no parameter tuning',
        'lags': lags,
        'n_test': len(actual),
    }


def simulate(population, exposed, infected, recovered, beta, latent_days, infectious_days, days):
    if exposed + infected + recovered > population:
        raise ValueError('Initial compartments exceed population')
    initial = np.array([population - exposed - infected - recovered, exposed, infected, recovered], dtype=float) / population
    sigma, gamma = 1 / latent_days, 1 / infectious_days

    def ode(t, v):
        s, e, i, r = v
        incidence = beta * s * i
        return [-incidence, incidence - sigma * e, sigma * e - gamma * i, gamma * i]

    solution = solve_ivp(ode, (0, days), initial, t_eval=np.arange(days + 1), rtol=1e-8, atol=1e-10, max_step=1)
    if not solution.success or not np.isfinite(solution.y).all() or solution.y.min() < -1e-7:
        raise ValueError('Numerical solver failed')
    numbers = np.maximum(solution.y, 0)
    numbers = numbers / numbers.sum(axis=0) * population
    rows = [{'day': int(t), 'S': float(s), 'E': float(e), 'I': float(i), 'R': float(r)} for t, (s, e, i, r) in zip(solution.t, numbers.T)]
    peak = int(np.argmax(numbers[2]))
    return {
        'kind': 'simulation',
        'unit': 'persons',
        'time_unit': 'days',
        'rows': rows,
        'peak_infected': float(numbers[2, peak]),
        'peak_day': peak,
        'r0_assumed': beta / gamma,
        'assumptions': [
            'closed homogeneous population',
            'constant parameters',
            'no births, deaths, vaccination or reinfection',
            'not fitted to epidemiological observations',
        ],
        'solver': 'scipy.solve_ivp RK45; rtol=1e-8, atol=1e-10, max_step=1',
    }
