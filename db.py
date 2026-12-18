import sqlite3
from datetime import date


def connect(path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS habits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            name TEXT NOT NULL,
            weekdays TEXT NOT NULL,
            remind_time TEXT,
            created TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS checkins (
            habit_id INTEGER NOT NULL,
            day TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('done', 'minimum', 'missed')),
            PRIMARY KEY (habit_id, day),
            FOREIGN KEY (habit_id) REFERENCES habits(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS reminders_sent (
            habit_id INTEGER NOT NULL,
            day TEXT NOT NULL,
            PRIMARY KEY (habit_id, day),
            FOREIGN KEY (habit_id) REFERENCES habits(id) ON DELETE CASCADE
        );
        """
    )
    connection.commit()
    return connection


def add_habit(connection, user_id, name, weekdays, remind_time, created=None):
    created = created or date.today().isoformat()
    cursor = connection.execute(
        "INSERT INTO habits (user_id, name, weekdays, remind_time, created) "
        "VALUES (?, ?, ?, ?, ?)",
        (str(user_id), name, weekdays, remind_time, created),
    )
    connection.commit()
    return cursor.lastrowid


def list_habits(connection, user_id):
    rows = connection.execute(
        "SELECT * FROM habits WHERE user_id = ? ORDER BY id", (str(user_id),)
    ).fetchall()
    return [dict(row) for row in rows]


def get_habit(connection, habit_id, user_id):
    row = connection.execute(
        "SELECT * FROM habits WHERE id = ? AND user_id = ?",
        (habit_id, str(user_id)),
    ).fetchone()
    return dict(row) if row else None


def delete_habit(connection, habit_id, user_id):
    cursor = connection.execute(
        "DELETE FROM habits WHERE id = ? AND user_id = ?",
        (habit_id, str(user_id)),
    )
    connection.commit()
    return cursor.rowcount == 1


def update_reminder(connection, habit_id, user_id, remind_time):
    cursor = connection.execute(
        "UPDATE habits SET remind_time = ? WHERE id = ? AND user_id = ?",
        (remind_time, habit_id, str(user_id)),
    )
    connection.commit()
    return cursor.rowcount == 1


def set_status(connection, habit_id, day, status):
    if status not in {"done", "minimum", "missed"}:
        raise ValueError("Неизвестный статус")
    connection.execute(
        "INSERT INTO checkins (habit_id, day, status) VALUES (?, ?, ?) "
        "ON CONFLICT(habit_id, day) DO UPDATE SET status = excluded.status",
        (habit_id, day, status),
    )
    connection.commit()


def get_statuses(connection, habit_id):
    rows = connection.execute(
        "SELECT day, status FROM checkins WHERE habit_id = ?", (habit_id,)
    ).fetchall()
    return {row["day"]: row["status"] for row in rows}


def get_reminder_habits(connection):
    rows = connection.execute(
        "SELECT * FROM habits WHERE remind_time IS NOT NULL"
    ).fetchall()
    return [dict(row) for row in rows]


def reminder_was_sent(connection, habit_id, day):
    row = connection.execute(
        "SELECT 1 FROM reminders_sent WHERE habit_id = ? AND day = ?",
        (habit_id, day),
    ).fetchone()
    return row is not None


def save_reminder_sent(connection, habit_id, day):
    connection.execute(
        "INSERT OR IGNORE INTO reminders_sent (habit_id, day) VALUES (?, ?)",
        (habit_id, day),
    )
    connection.commit()
