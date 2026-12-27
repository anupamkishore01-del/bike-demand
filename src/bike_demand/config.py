"""Project-wide constants. Everything a reader might want to tune lives here."""

from dataclasses import dataclass

SEED = 42

# Clock-hour offsets joined by timestamp: 1 hour, 1 day, 1 week before the target hour.
LAGS_HOURS = (1, 24, 168)
# Rolling means over the hours that closed before the target hour.
ROLLING_WINDOWS = (24, 168)

# PERSONAL CHANGE POINT: the two commute windows used for the peak vs off-peak split.
# Inclusive (first_hour, last_hour) clock hours, applied on working days only.
# Morning 07:00-09:59 and evening 16:00-18:59 cover the two visible commuting humps
# in hourly bike-share demand.
COMMUTE_WINDOWS = ((7, 9), (16, 18))

# Small candidate set for expanding-window selection. Internal random validation is
# switched off in modeling.make_model, so only these settings differ.
MODEL_CONFIGS = {
    "shallow": {"max_depth": 3, "learning_rate": 0.1, "max_iter": 200},
    "balanced": {"max_leaf_nodes": 15, "learning_rate": 0.05, "max_iter": 400},
    "deep": {
        "max_leaf_nodes": 63,
        "learning_rate": 0.03,
        "max_iter": 600,
        "min_samples_leaf": 40,
        "l2_regularization": 1.0,
    },
}


@dataclass(frozen=True)
class SplitSettings:
    test_weeks: int = 12  # last full weeks reserved for the final test
    n_folds: int = 3  # expanding windows before the test cutoff
    val_weeks: int = 4  # length of each validation window
    min_train_weeks: int = 4  # smallest training history allowed in the first fold
