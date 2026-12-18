import logging

from vkbottle.bot import Bot

import db
from config import load_config
from handlers import HabitHandlers
from reminders import reminder_loop


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    config = load_config()
    connection = db.connect(config["db_file"])

    bot = Bot(token=config["token"])
    HabitHandlers(connection).register(bot)
    bot.loop_wrapper.add_task(reminder_loop(bot, connection))

    logging.info("Бот запущен. Для остановки нажмите Ctrl+C.")
    bot.run()


if __name__ == "__main__":
    main()
