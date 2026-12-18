import asyncio
import logging
import random
from datetime import datetime

import db
from keyboards import main_keyboard
from logic import is_planned, reminder_is_due


async def reminder_loop(bot, connection):
    """Раз в минуту проверяет, каким пользователям пора отправить напоминание."""
    while True:
        now = datetime.now().astimezone()
        today = now.date().isoformat()

        for habit in db.get_reminder_habits(connection):
            statuses = db.get_statuses(connection, habit["id"])
            sent = db.reminder_was_sent(connection, habit["id"], today)
            planned = is_planned(habit, now.date())
            if not reminder_is_due(
                habit["remind_time"], now, planned,
                today in statuses, sent,
            ):
                continue

            try:
                await bot.api.messages.send(
                    peer_id=int(habit["user_id"]),
                    random_id=random.randint(1, 2_000_000_000),
                    message=(
                        f"⏰ Напоминание о привычке «{habit['name']}».\n"
                        "Отметь результат в разделе «Сегодня»."
                    ),
                    keyboard=main_keyboard(),
                )
                db.save_reminder_sent(connection, habit["id"], today)
            except Exception:
                logging.exception("Не удалось отправить напоминание: %s", habit["id"])

        await asyncio.sleep(60)
