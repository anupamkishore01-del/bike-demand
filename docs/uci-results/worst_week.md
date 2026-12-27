## Weekly errors (rentals per hour)

| week starting | scored hours | model MAE | last-week MAE | model bias |
|---|---|---|---|---|
| 2012-10-09 | 168 | 35.8 | 69.9 | -5.9 |
| 2012-10-16 | 168 | 36.3 | 51.6 | -2.8 **<- worst** |
| 2012-10-23 | 145 | 28.7 | 52.0 | +1.9 |
| 2012-10-30 | 132 | 24.1 | 98.9 | +11.6 |
| 2012-11-06 | 154 | 32.4 | 67.7 | -3.6 |
| 2012-11-13 | 167 | 20.6 | 54.8 | +4.9 |
| 2012-11-20 | 168 | 26.4 | 100.0 | +3.8 |
| 2012-11-27 | 167 | 24.9 | 101.7 | -5.6 |
| 2012-12-04 | 167 | 21.9 | 47.0 | +0.5 |
| 2012-12-11 | 168 | 23.4 | 33.3 | +2.0 |
| 2012-12-18 | 167 | 20.9 | 80.5 | +9.2 |
| 2012-12-25 | 166 | 19.8 | 91.8 | +3.7 |

## Worst week: starting Tuesday 2012-10-16

- model MAE 36.3 against last-week MAE 51.6; mean signed model error -2.8 (positive = over-forecast)
- mean demand 297.0 against 289.0 in the week the baseline copies (+3%)
- holiday days: 0 this week, 0 the week before

| day | model MAE | last-week MAE | mean actual | mean last-week value |
|---|---|---|---|---|
| Tue 10-16 | 41.1 | 52.8 | 313.9 | 266.3 |
| Wed 10-17 | 22.8 | 27.8 | 310.9 | 320.5 |
| Thu 10-18 | 26.3 | 42.4 | 312.9 | 315.4 |
| Fri 10-19 | 51.4 | 87.7 | 226.0 | 303.4 |
| Sat 10-20 | 49.0 | 56.0 | 337.1 | 296.2 |
| Sun 10-21 | 23.9 | 32.0 | 284.3 | 276.6 |
| Mon 10-22 | 39.5 | 62.6 | 294.1 | 244.8 |
