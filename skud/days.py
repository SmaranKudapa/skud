"""Which days the New York exchange is open, known years ahead. Only for ideas about days on which somebody must trade."""
import functools

import numpy as np
import pandas as pd


@functools.lru_cache(maxsize=4)
def closed(a, b):
    """Weekdays without trading from year a to year b. A day of mourning or a storm can't be known beforehand, so those count as open."""
    from pandas.tseries.holiday import AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr, USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday, sunday_to_monday

    class NYSE(AbstractHolidayCalendar):
        rules = [Holiday("New Year", month=1, day=1, observance=sunday_to_monday), USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
                 Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday), Holiday("July 4", month=7, day=4, observance=nearest_workday),
                 USLaborDay, USThanksgivingDay, Holiday("Christmas", month=12, day=25, observance=nearest_workday)]
    return NYSE().holidays(f"{a}-01-01", f"{b}-12-31").values.astype("M8[D]")


def left(days):
    """Trading days still to come in the month after each day. 0 on the last one. From the calendar alone, so it is known in advance."""
    d = days.values.astype("M8[D]")
    return np.busday_count(d + np.timedelta64(1, "D"), (d.astype("M8[M]") + np.timedelta64(1, "M")).astype("M8[D]"), holidays=closed(days.min().year, days.max().year + 1))


def openings(days, n):
    """Row numbers on which to decide, so that something bought at the next close is held over the last n trading days of the month."""
    k, month = left(days), days.year * 12 + days.month
    hit = np.flatnonzero(k == n + 1)
    return hit[np.r_[True, np.diff(month[hit]) != 0]] if len(hit) else hit
