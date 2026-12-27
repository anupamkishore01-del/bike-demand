# Next-hour forecasts on the UCI Bike Sharing dataset

The boosted tree achieved a mean absolute error of **26.23 rentals per hour**, compared with **70.47** for the same hour last week. Both forecasts were scored on 1,937 matching hours in the final 12 weeks of the UCI dataset.

The hourly data cover 2011 and 2012. The source includes 17,379 observations. The pipeline preserves 165 gaps on the hourly grid to prevent a missing row from shifting a lag. The test window runs from 9 October to 31 December 2012 inclusive. Each forecast uses only observations available at the start of the hour.

Three expanding validation windows selected the balanced configuration. Removing the one-hour lag increased MAE to 42.97. Omitting the weekly lag reduced it slightly to 25.64. The original validation choice is retained to avoid tuning on the holdout. During commute hours the model averaged an absolute error of 48.13 compared with 126.42 for the baseline.

Run `python -m bike_demand compare` from the repository root after installation. This run used Windows with Python 3.13.1, pandas 3.0.2, NumPy 2.4.4 and scikit-learn 1.10.0. The source digest, evaluation dates and counts are in [metrics.json](metrics.json). Compare [validation](selection.csv), [ablation](ablation.csv) and [weekday errors](day_of_week.csv).

Derived from [Bike Sharing](https://doi.org/10.24432/C5W894) by H. Fanaee-T (2013), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). These files contain evaluation summaries. The raw data are downloaded separately.
