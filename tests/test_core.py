from datetime import date, datetime, timezone

import db
from logic import (
    count_streak,
    format_weekdays,
    parse_time,
    parse_weekdays,
    reminder_is_due,
    summarize_period,
)


def test_parse_weekdays_accepts_any_case_and_separators():
    assert parse_weekdays("пн ср пт") == {0, 2, 4}
    assert parse_weekdays("ПН,СР,ПТ") == {0, 2, 4}
    assert parse_weekdays("Понедельник; Среда пятницу") == {0, 2, 4}
    assert parse_weekdays("каждый день") == set(range(7))
    assert parse_weekdays("пн неизвестно") is None


def test_format_weekdays():
    assert format_weekdays("0,2,4") == "Пн, Ср, Пт"
    assert format_weekdays("0,1,2,3,4,5,6") == "каждый день"


def test_parse_time():
    assert parse_time("8:05") == "08:05"
    assert parse_time(" 18.30 ") == "18:30"
    assert parse_time("25:00") is None
    assert parse_time("утром") is None


def test_database_add_list_and_status(tmp_path):
    connection = db.connect(tmp_path / "test.db")
    habit_id = db.add_habit(connection, 123, "Чтение", "0,2,4", "08:30", "2026-12-01")

    habits = db.list_habits(connection, 123)
    assert len(habits) == 1
    assert habits[0]["id"] == habit_id
    assert db.list_habits(connection, 999) == []

    db.set_status(connection, habit_id, "2026-12-02", "done")
    db.set_status(connection, habit_id, "2026-12-02", "minimum")
    assert db.get_statuses(connection, habit_id) == {"2026-12-02": "minimum"}
    connection.close()


def test_delete_habit_removes_history(tmp_path):
    connection = db.connect(tmp_path / "test.db")
    habit_id = db.add_habit(connection, 123, "Чтение", "0,2,4", None, "2026-12-01")
    db.set_status(connection, habit_id, "2026-12-02", "done")

    assert db.delete_habit(connection, habit_id, 999) is False
    assert db.delete_habit(connection, habit_id, 123) is True
    assert db.get_statuses(connection, habit_id) == {}
    connection.close()


def test_streak_ignores_unplanned_days_and_allows_one_skip():
    statuses = {
        "2026-12-14": "done",      # понедельник
        "2026-12-17": "missed",    # четверг
        "2026-12-19": "minimum",   # суббота
    }
    assert count_streak(statuses, date(2026, 12, 19), "0,3,5") == 2


def test_streak_breaks_after_two_skips():
    statuses = {
        "2026-12-14": "done",
        "2026-12-17": "missed",
        "2026-12-19": "missed",
    }
    assert count_streak(statuses, date(2026, 12, 19), "0,3,5") == 0


def test_period_summary_counts_only_planned_days():
    statuses = {
        "2026-12-14": "done",
        "2026-12-16": "minimum",
        "2026-12-18": "missed",
    }
    result = summarize_period(
        statuses, date(2026, 12, 1), date(2026, 12, 18), {0, 2, 4}, 7
    )
    assert result["planned"] == 3
    assert result["closed"] == 2
    assert result["missed"] == 1
    assert result["percent"] == 67


def test_reminder_only_on_planned_day_and_only_once():
    now = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)
    assert reminder_is_due("08:30", now, True, False, False) is True
    assert reminder_is_due("08:30", now, False, False, False) is False
    assert reminder_is_due("08:30", now, True, True, False) is False
    assert reminder_is_due("09:30", now, True, False, False) is False


def test_weather_api_formats_city_result(monkeypatch):
    import api_service

    responses = [
        {"results": [{"name": "Казань", "country": "Россия", "latitude": 55.8,
                      "longitude": 49.1}]},
        {"current": {"temperature_2m": -2, "apparent_temperature": -5,
                      "relative_humidity_2m": 80, "wind_speed_10m": 12,
                      "weather_code": 3}},
    ]
    monkeypatch.setattr(api_service, "get_json", lambda *_: responses.pop(0))
    result = api_service.get_weather("Казань")
    assert "Казань" in result
    assert "-2 °C" in result
    assert "пасмурно" in result
