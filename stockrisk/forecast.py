"""Forecast how many units each product will sell before a new order could arrive.

The model does not predict units directly. It predicts how the coming days will compare with the
last four weeks, which lets one model serve slow and fast sellers alike.
"""

import numpy as np
import pandas as pd
import xgboost as xgb

REVIEW = 1  # stock is checked once a day


def naive(units: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """The spreadsheet method: average of the last four weeks, stretched over the horizon."""
    return units.rolling(28).mean() * horizon


def target(units: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Units sold over the next `horizon` days, not counting today."""
    return units.rolling(horizon).sum().shift(-horizon)


def features(units: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Everything known at the end of each day, one row per day and product."""
    month = units.rolling(28).sum()
    shop = units.sum(axis=1)
    per_product = {
        "recent_week": units.rolling(7).sum() * 4 / (month + 1),
        "two_months": units.rolling(56).sum() / 2 / (month + 1),
        "size": month * horizon / 28,
        "spread": units.rolling(28).std() / (units.rolling(28).mean() + 0.1),
        "selling_days": (units > 0).rolling(28).sum(),
        # How the same stretch went 52 weeks ago, compared with the four weeks before it.
        "year_ago": units.rolling(horizon).sum().shift(364 - horizon) / (month.shift(364) * horizon / 28 + 1),
    }
    whole_shop = {
        "shop_week": shop.rolling(7).sum() * 4 / shop.rolling(28).sum(),
        "shop_year_ago": shop.rolling(horizon).sum().shift(364 - horizon)
        / (shop.rolling(28).sum().shift(364) * horizon / 28),
    }
    frame = pd.DataFrame({name: f.stack(future_stack=True) for name, f in per_product.items()})
    day = frame.index.get_level_values(0)
    for name, series in whole_shop.items():
        frame[name] = series.reindex(day).to_numpy()
    frame["horizon"] = horizon
    frame["week"] = day.isocalendar().week.to_numpy().astype(int)
    christmas = pd.to_datetime(day.year.astype(str) + "-12-24")
    frame["weeks_to_christmas"] = (christmas - day).days // 7
    return frame


def train(units: pd.DataFrame, horizons: list[int], last_day: pd.Timestamp) -> xgb.XGBRegressor:
    """Fit on days whose whole answer was already known by `last_day`."""
    parts, ratios, weights = [], [], []
    for h in horizons:
        frame = features(units, h)
        base = naive(units, h).stack(future_stack=True)
        truth = target(units, h).stack(future_stack=True)
        day = frame.index.get_level_values(0)
        known = (day <= last_day - pd.Timedelta(days=h)) & (day >= units.index[90]) & (base.to_numpy() > 0)
        parts.append(frame[known])
        ratios.append((truth[known] / base[known]).clip(0, 8))
        weights.append(base[known])
    model = xgb.XGBRegressor(
        objective="reg:tweedie",
        tweedie_variance_power=1.3,
        n_estimators=300,
        max_depth=4,
        learning_rate=0.03,
        subsample=0.8,
        min_child_weight=50,
        random_state=0,
    )
    return model.fit(pd.concat(parts), pd.concat(ratios), sample_weight=np.sqrt(pd.concat(weights)))


def predict(model: xgb.XGBRegressor, units: pd.DataFrame, horizon: int) -> pd.DataFrame:
    frame = features(units, horizon)
    base = naive(units, horizon).stack(future_stack=True)
    return pd.Series(model.predict(frame) * base.to_numpy(), index=frame.index).unstack()
