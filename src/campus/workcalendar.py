"""Бекітілген жұмыс күнтізбесі бойынша жұмыс уақытын есептеу (CS-16).

Кесте: дүйсенбі–жұма 09:00–13:00 және 14:00–18:00 (түскі үзіліс есепке кірмейді),
Asia/Almaty уақыт белдеуі (UTC+5, Астана уақыты). Мерекелер мен ауыстырулар —
WorkCalendarDay кестесінде (Django Admin арқылы өзгертіледі).
"""
from datetime import datetime, time, timedelta

from django.utils import timezone

from .models import CalendarDayKind, WorkCalendarDay

WORK_INTERVALS = ((time(9), time(13)), (time(14), time(18)))
MAX_DAYS = 3660  # шексіз циклден сақтану (10 жыл)


def calendar_exceptions(since):
    """{күн: түрі} — since күнінен бастап барлық ерекше күндер."""
    return dict(WorkCalendarDay.objects.filter(date__gte=since).values_list("date", "kind"))


def is_working_day(day, exceptions):
    kind = exceptions.get(day)
    if kind == CalendarDayKind.DAY_OFF:
        return False
    if kind == CalendarDayKind.WORKDAY:
        return True
    return day.weekday() < 5


def _intervals(day, tz):
    for start, end in WORK_INTERVALS:
        yield datetime.combine(day, start, tzinfo=tz), datetime.combine(day, end, tzinfo=tz)


def add_working_time(start, duration, exceptions=None):
    """start сәтінен кейін duration жұмыс уақыты толатын сәт (жоба белдеуінде, aware)."""
    tz = timezone.get_default_timezone()
    local = timezone.localtime(start, tz)
    if exceptions is None:
        exceptions = calendar_exceptions(local.date())
    remaining = duration
    day = local.date()
    for _ in range(MAX_DAYS):
        if is_working_day(day, exceptions):
            for begin, end in _intervals(day, tz):
                begin = max(begin, local)
                if begin >= end:
                    continue
                available = end - begin
                if remaining <= available:
                    return begin + remaining
                remaining -= available
        day += timedelta(days=1)
    raise ValueError("Working calendar has no working time")


def working_time_between(start, end, exceptions=None):
    """start пен end арасындағы жұмыс уақыты (timedelta)."""
    tz = timezone.get_default_timezone()
    start, end = timezone.localtime(start, tz), timezone.localtime(end, tz)
    if end <= start:
        return timedelta(0)
    if exceptions is None:
        exceptions = calendar_exceptions(start.date())
    total = timedelta(0)
    day = start.date()
    while day <= end.date():
        if is_working_day(day, exceptions):
            for begin, finish in _intervals(day, tz):
                begin, finish = max(begin, start), min(finish, end)
                if finish > begin:
                    total += finish - begin
        day += timedelta(days=1)
    return total
