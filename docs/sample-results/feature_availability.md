### Included features

| feature | definition | newest source hour | why it is available at forecast time |
|---|---|---|---|
| lag_1 | count at t - 1 h (joined by timestamp) | t - 1 h | closed before t |
| lag_24 | count at t - 24 h (joined by timestamp) | t - 24 h | closed before t |
| lag_168 | count at t - 168 h (joined by timestamp) | t - 168 h | closed before t |
| roll_mean_24 | mean of counts at t-24 h ... t-1 h (at least 12 observed) | t - 1 h | built from closed hours only |
| roll_mean_168 | mean of counts at t-168 h ... t-1 h (at least 84 observed) | t - 1 h | built from closed hours only |
| hour | from the timestamp or the day-level calendar flag | known in advance | calendar |
| dayofweek | from the timestamp or the day-level calendar flag | known in advance | calendar |
| month | from the timestamp or the day-level calendar flag | known in advance | calendar |
| is_holiday | from the timestamp or the day-level calendar flag | known in advance | calendar |
| is_workingday | from the timestamp or the day-level calendar flag | known in advance | calendar |

### Excluded on purpose

| excluded | reason |
|---|---|
| instant | row counter that encodes time order; never loaded |
| temp, atemp, hum, windspeed, weathersit | observed during hour t; no forecast is stored |
| casual, registered | components of the target cnt at hour t; never loaded |
| cnt at hour t | this is the target |
