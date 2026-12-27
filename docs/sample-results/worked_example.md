Target hour t = Monday 2012-07-02 23:00. Forecast issued once hour t-1 closed.

- target (hidden from every feature): 32.0
- lag_1 = count at 2012-07-02 22:00 -> 29
- lag_24 = count at 2012-07-01 23:00 -> 24
- lag_168 = count at 2012-06-25 23:00 -> 23
- roll_mean_24 = 87.0 (mean of 07-01 23:00 .. 07-02 22:00)
- roll_mean_168 = 77.8 (mean of 06-25 23:00 .. 07-02 22:00)
- calendar: hour=23, dayofweek=0 (0 = Monday), month=7, is_holiday=0, is_workingday=1
