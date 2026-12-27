## Weekly errors (rentals per hour)

| week starting | scored hours | model MAE | last-week MAE | model bias |
|---|---|---|---|---|
| 2012-05-21 | 162 | 7.6 | 8.9 | -1.0 |
| 2012-05-28 | 165 | 11.6 | 16.9 | +0.8 |
| 2012-06-04 | 162 | 13.9 | 17.4 | -3.3 |
| 2012-06-11 | 163 | 24.8 | 31.0 | +15.2 **<- worst** |
| 2012-06-18 | 168 | 21.4 | 33.0 | -16.2 |
| 2012-06-25 | 165 | 9.2 | 8.8 | -3.2 |
| 2012-07-02 | 163 | 13.7 | 17.6 | -1.2 |
| 2012-07-09 | 163 | 16.3 | 18.3 | -3.9 |
| 2012-07-16 | 165 | 10.5 | 8.5 | -5.0 |
| 2012-07-23 | 162 | 11.0 | 8.1 | -2.7 |
| 2012-07-30 | 162 | 10.4 | 8.7 | -5.0 |
| 2012-08-06 | 168 | 11.5 | 8.8 | -4.5 |

## Worst week: starting Monday 2012-06-11

- model MAE 24.8 against last-week MAE 31.0; mean signed model error +15.2 (positive = over-forecast)
- mean demand 46.3 against 72.3 in the week the baseline copies (-36%)
- holiday days: 0 this week, 0 the week before

| day | model MAE | last-week MAE | mean actual | mean last-week value |
|---|---|---|---|---|
| Mon 06-11 | 9.7 | 9.2 | 79.7 | 83.6 |
| Tue 06-12 | 52.2 | 64.2 | 15.2 | 79.5 |
| Wed 06-13 | 39.6 | 52.9 | 14.3 | 67.1 |
| Thu 06-14 | 38.5 | 65.1 | 17.7 | 82.8 |
| Fri 06-15 | 14.7 | 6.7 | 83.8 | 82.7 |
| Sat 06-16 | 9.5 | 7.2 | 55.7 | 54.0 |
| Sun 06-17 | 8.8 | 10.4 | 57.5 | 55.1 |
