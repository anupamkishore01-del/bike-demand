"""Model construction, expanding-window selection and one-step-ahead forecasting."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from bike_demand.config import MODEL_CONFIGS, SEED
from bike_demand.features import FEATURE_COLUMNS
from bike_demand.splits import Split


def make_model(params: dict, seed: int = SEED) -> Pipeline:
    """Median imputation (fitted on training rows only) followed by a boosted tree."""
    return Pipeline(
        [
            # add_indicator keeps "this lag was missing" visible after imputation.
            ("impute", SimpleImputer(strategy="median", add_indicator=True)),
            (
                "tree",
                # early_stopping=False: no internal random validation split.
                HistGradientBoostingRegressor(early_stopping=False, random_state=seed, **params),
            ),
        ]
    )


def scoreable(features: pd.DataFrame) -> pd.Series:
    """Hours both forecasters can be scored on: observed target and a last-week value."""
    return features["target"].notna() & features["lag_168"].notna()


def fit_model(features, params, rows, columns=FEATURE_COLUMNS, seed=SEED) -> Pipeline:
    train = features.loc[rows & features["target"].notna()]
    model = make_model(params, seed)
    model.fit(train[columns], train["target"])
    return model


def predict(model: Pipeline, features: pd.DataFrame, columns=FEATURE_COLUMNS) -> np.ndarray:
    # Rental counts cannot be negative, so forecasts are floored at zero.
    return np.clip(model.predict(features[columns]), 0, None)


def select_config(
    features, split: Split, configs=MODEL_CONFIGS, columns=FEATURE_COLUMNS, seed=SEED
):
    """Pick the configuration with the lowest mean validation MAE over expanding windows."""
    index = features.index
    ok = scoreable(features)
    records = []
    for number, fold in enumerate(split.folds, start=1):
        train_rows = pd.Series(index < fold.train_end, index=index)
        val_rows = ok & (index >= fold.val_start) & (index < fold.val_end)
        for name, params in configs.items():
            model = fit_model(features, params, train_rows, columns, seed)
            val = features.loc[val_rows]
            errors = predict(model, val, columns) - val["target"].to_numpy()
            records.append(
                {
                    "fold": number,
                    "config": name,
                    "train_end": fold.train_end,
                    "val_start": fold.val_start,
                    "val_end": fold.val_end,
                    "n_train": int((train_rows & features["target"].notna()).sum()),
                    "n_val": len(val),
                    "mae": float(np.abs(errors).mean()),
                    "rmse": float(np.sqrt((errors**2).mean())),
                }
            )
    table = pd.DataFrame(records)
    best = table.groupby("config", sort=False)["mae"].mean().idxmin()
    return best, table
