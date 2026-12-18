import re
from datetime import date, datetime, timedelta

WEEKDAYS = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")
DAY_WORDS = {
    "пн": 0, "понедельник": 0, "понедельника": 0,
    "вт": 1, "вторник": 1, "вторника": 1,
    "ср": 2, "среда": 2, "среду": 2,
    "чт": 3, "четверг": 3, "четверга": 3,
    "пт": 4, "пятница": 4, "пятницу": 4,
    "сб": 5, "суббота": 5, "субботу": 5,
    "вс": 6, "воскресенье": 6,
}


def parse_weekdays(text):
    """Возвращает выбранные дни недели или None при неверном вводе."""
    value = text.lower().replace("ё", "е").strip()
    if value in {"каждый день", "ежедневно", "все дни", "каждый"}:
        return set(range(7))

    words = [word for word in re.split(r"[,;\s/]+", value) if word]
    if not words:
        return None

    result = set()
    for word in words:
        day = DAY_WORDS.get(word.strip(".!?"))
        if day is None:
            return None
        result.add(day)
    return result


def format_weekdays(days):
    selected = sorted(int(day) for day in days.split(",") if day != "")
    if selected == list(range(7)):
        return "каждый день"
    return ", ".join(WEEKDAYS[day] for day in selected)


def parse_time(text):
    value = text.strip().replace(".", ":")
    parts = value.split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        return None
    hours, minutes = map(int, parts)
    if 0 <= hours <= 23 and 0 <= minutes <= 59:
        return f"{hours:02d}:{minutes:02d}"
    return None


def is_planned(habit, day):
    selected = {int(value) for value in habit["weekdays"].split(",")}
    return day.weekday() in selected


def count_streak(statuses, today, weekdays):
    """Считает серию по выбранным дням; один пропуск подряд допустим."""
    selected = {int(value) for value in weekdays.split(",")}
    day = today
    if day.weekday() in selected and statuses.get(day.isoformat()) is None:
        day -= timedelta(days=1)

    streak = 0
    missed_in_row = 0
    checked = 0
    while checked < 370:
        if day.weekday() in selected:
            status = statuses.get(day.isoformat())
            if status in {"done", "minimum"}:
                streak += 1
                missed_in_row = 0
            elif status == "missed":
                missed_in_row += 1
                if missed_in_row > 1:
                    break
            else:
                break
        day -= timedelta(days=1)
        checked += 1
    return streak


def summarize_period(statuses, created, today, weekdays, days=7):
    start = max(created, today - timedelta(days=days - 1))
    result = {"done": 0, "minimum": 0, "missed": 0, "unmarked": 0, "planned": 0}
    current = start
    while current <= today:
        if current.weekday() in weekdays:
            result["planned"] += 1
            status = statuses.get(current.isoformat())
            if status in {"done", "minimum", "missed"}:
                result[status] += 1
            else:
                result["unmarked"] += 1
        current += timedelta(days=1)
    result["closed"] = result["done"] + result["minimum"]
    result["percent"] = round(result["closed"] * 100 / result["planned"]) if result["planned"] else 0
    return result


def reminder_is_due(remind_time, now, planned, already_marked, already_sent,
                    window_minutes=720):
    if not remind_time or not planned or already_marked or already_sent:
        return False
    hour, minute = map(int, remind_time.split(":"))
    due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    late = (now - due).total_seconds() / 60
    return 0 <= late < window_minutes


def local_now():
    return datetime.now().astimezone()


def local_date():
    return local_now().date()
