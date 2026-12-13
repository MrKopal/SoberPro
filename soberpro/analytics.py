"""Local calendar boundaries, including daylight saving changes."""

from datetime import date, datetime, time, timedelta


def duration(seconds):
    hours, rem = divmod(int(seconds), 3600)
    minutes, seconds = divmod(rem, 60)
    if hours:
        return f"{hours} godz. {minutes:02} min"
    return f"{minutes} min {seconds:02} s" if minutes else f"{seconds} s"


def calendar_bins(mode, today=None):
    today = today or date.today()
    if mode == 2:
        index = today.year * 12 + today.month - 1
        days = [date(i // 12, i % 12 + 1, 1) for i in range(index - 11, index + 2)]
    else:
        step = 7 if mode else 1
        start = today - timedelta(days=today.weekday()) if mode else today
        days = [start + timedelta(days=step * i) for i in range(-7 if mode else -6, 2)]
    labels = [day.strftime("%m/%y" if mode == 2 else "%d.%m") for day in days[:-1]]
    return labels, [int(datetime.combine(day, time()).timestamp()) for day in days]
