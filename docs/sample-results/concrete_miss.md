## Largest under-forecast

Target hour Tuesday 2012-06-19 17:00: forecast 97, actual 300, signed error -203 rentals per hour. Last week's value was 54.

Known when the forecast was issued (hour 16:00 had just closed):

- the six closed hours before the target: 11:00=35, 12:00=28, 13:00=23, 14:00=31, 15:00=64, 16:00=163
- lag_24 = 266, lag_168 = 54, roll_mean_24 = 80
- calendar: Tuesday, hour 17

Not known: the count at 17:00, and weather or events during that hour.

lag_24 = 266 was within 11% of the actual count, yet the forecast was 97. The model leaned on lower signals instead (lag_168 = 54, roll_mean_24 = 80).
