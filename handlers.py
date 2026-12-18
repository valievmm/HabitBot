import asyncio
from datetime import date, timedelta

from vkbottle.bot import Bot, Message

import db
from api_service import get_weather
from keyboards import cancel_keyboard, main_keyboard, make_keyboard
from logic import (
    count_streak, format_weekdays, local_date, parse_time,
    parse_weekdays, summarize_period,
)

STATUS_BUTTONS = {
    "✅ Выполнено": "done",
    "🟡 Минимум": "minimum",
    "❌ Пропуск": "missed",
}
STATUS_NAMES = {
    "done": "✅ Выполнено",
    "minimum": "🟡 Минимум",
    "missed": "❌ Пропуск",
}


class HabitHandlers:
    def __init__(self, connection):
        self.connection = connection
        self.states = {}

    def register(self, bot: Bot):
        @bot.on.message()
        async def message_handler(message: Message):
            await self.handle(bot, message)

    async def answer(self, message, text, keyboard=None):
        await message.answer(text, keyboard=keyboard or main_keyboard())

    async def show_main(self, message):
        self.states.pop(str(message.from_id), None)
        await self.answer(message, "Главное меню. Выбери действие:", main_keyboard())

    async def handle(self, bot, message):
        user_id = str(message.from_id)
        text = (message.text or "").strip()
        command = text.lower()

        if command in {"отмена", "главное меню", "меню", "/start", "начать"}:
            await self.show_main(message)
            return

        commands = {
            "сегодня": self.show_today,
            "вчера": self.show_yesterday,
            "мои привычки": self.show_habits,
            "добавить": self.start_add,
            "статистика": self.show_stats,
            "погода": self.start_weather,
        }
        if command in commands:
            self.states.pop(user_id, None)
            await commands[command](message)
            return

        state = self.states.get(user_id)
        if state:
            await self.handle_state(bot, message, state)
        else:
            await self.answer(
                message,
                "Используй кнопки меню, чтобы управлять привычками.",
                main_keyboard(),
            )

    async def show_today(self, message):
        await self.show_day(message, local_date())

    async def show_yesterday(self, message):
        await self.show_day(message, local_date() - timedelta(days=1))

    async def show_day(self, message, day):
        user_id = str(message.from_id)
        habits = [habit for habit in db.list_habits(self.connection, user_id)
                  if day.weekday() in {int(value) for value in habit["weekdays"].split(",")}]
        if not habits:
            extra = "На вчера" if day < local_date() else "На сегодня"
            await self.answer(message, f"{extra} привычек по расписанию нет.")
            return

        lines = [f"Привычки на {day.strftime('%d.%m.%Y')}:"]
        choices = []
        for number, habit in enumerate(habits, 1):
            status = db.get_statuses(self.connection, habit["id"]).get(day.isoformat())
            status_text = STATUS_NAMES.get(status, "не отмечено")
            lines.append(f"{number}. {habit['name']} — {status_text}")
            choices.append(f"{number}. {habit['name']}")

        choices.extend(["Вчера" if day == local_date() else "Сегодня", "Главное меню"])
        self.states[user_id] = {
            "mode": "select_day_habit",
            "habits": habits,
            "day": day.isoformat(),
        }
        await self.answer(message, "\n".join(lines) + "\n\nВыбери привычку для отметки:",
                          make_keyboard(choices))

    async def show_habits(self, message):
        user_id = str(message.from_id)
        habits = db.list_habits(self.connection, user_id)
        if not habits:
            await self.answer(message, "Пока нет привычек. Нажми «Добавить».")
            return

        labels = [f"{index}. {habit['name']}" for index, habit in enumerate(habits, 1)]
        lines = ["Твои привычки:"]
        for index, habit in enumerate(habits, 1):
            reminder = habit["remind_time"] or "без напоминания"
            days = format_weekdays(habit["weekdays"])
            lines.append(f"{index}. {habit['name']} — {days}; {reminder}")
        self.states[user_id] = {"mode": "select_habit", "habits": habits}
        await self.answer(message, "\n".join(lines) + "\n\nВыбери привычку:",
                          make_keyboard(labels + ["Главное меню"]))

    async def show_habit_card(self, message, habit):
        user_id = str(message.from_id)
        today = local_date()
        statuses = db.get_statuses(self.connection, habit["id"])
        weekdays = {int(value) for value in habit["weekdays"].split(",")}
        week = summarize_period(statuses, date.fromisoformat(habit["created"]),
                                today, weekdays, 7)
        month = summarize_period(statuses, date.fromisoformat(habit["created"]),
                                 today, weekdays, 30)
        streak = count_streak(statuses, today, habit["weekdays"])
        reminder = habit["remind_time"] or "выключено"
        text = (
            f"{habit['name']}\n"
            f"Расписание: {format_weekdays(habit['weekdays'])}\n"
            f"Напоминание: {reminder}\n"
            f"За 7 дней: {week['closed']}/{week['planned']} выполнено\n"
            f"За 30 дней: {month['closed']}/{month['planned']} выполнено\n"
            f"Текущая серия: {streak}"
        )
        self.states[user_id] = {"mode": "habit_card", "habit_id": habit["id"]}
        await self.answer(
            message, text,
            make_keyboard(["Изменить напоминание", "Удалить привычку", "К списку"], per_row=1),
        )

    async def show_stats(self, message):
        user_id = str(message.from_id)
        habits = db.list_habits(self.connection, user_id)
        if not habits:
            await self.answer(message, "Статистика появится после добавления привычек.")
            return

        today = local_date()
        lines = ["Статистика привычек:"]
        for habit in habits:
            statuses = db.get_statuses(self.connection, habit["id"])
            created = date.fromisoformat(habit["created"])
            days = {int(value) for value in habit["weekdays"].split(",")}
            week = summarize_period(statuses, created, today, days, 7)
            month = summarize_period(statuses, created, today, days, 30)
            streak = count_streak(statuses, today, habit["weekdays"])
            lines.append(
                f"\n{habit['name']}\n"
                f"7 дней: {week['closed']}/{week['planned']} "
                f"({week['percent']}%)\n"
                f"30 дней: {month['closed']}/{month['planned']} "
                f"({month['percent']}%)\nСерия: {streak}"
            )
        await self.answer(message, "\n".join(lines))

    async def start_add(self, message):
        user_id = str(message.from_id)
        self.states[user_id] = {"mode": "add_name"}
        await self.answer(message, "Напиши название привычки (до 40 символов):", cancel_keyboard())

    async def start_weather(self, message):
        user_id = str(message.from_id)
        self.states[user_id] = {"mode": "weather_city"}
        await self.answer(message, "Напиши название города:", cancel_keyboard())

    async def handle_state(self, bot, message, state):
        user_id = str(message.from_id)
        text = (message.text or "").strip()
        mode = state["mode"]

        if mode == "add_name":
            if not text or len(text) > 40:
                await self.answer(message, "Название должно содержать от 1 до 40 символов.",
                                  cancel_keyboard())
                return
            state.update(mode="add_days", name=text)
            await self.answer(
                message,
                "В какие дни выполнять привычку?\n"
                "Например: пн ср пт или Понедельник, Среда.\n"
                "Для ежедневного расписания напиши «каждый день».",
                cancel_keyboard(),
            )
            return

        if mode == "add_days":
            days = parse_weekdays(text)
            if not days:
                await self.answer(message, "Не распознал дни. Пример: пн ср пт.", cancel_keyboard())
                return
            state.update(mode="add_time", weekdays=",".join(map(str, sorted(days))))
            await self.answer(
                message,
                f"Расписание: {format_weekdays(state['weekdays'])}.\n"
                "Во сколько напоминать? Напиши, например, 08:30, или «без».",
                cancel_keyboard(),
            )
            return

        if mode == "add_time":
            remind_time = None if text.lower() in {"без", "без напоминания", "нет"} else parse_time(text)
            if remind_time is None and text.lower() not in {"без", "без напоминания", "нет"}:
                await self.answer(message, "Время должно быть в формате ЧЧ:ММ. Например, 08:30.",
                                  cancel_keyboard())
                return
            db.add_habit(
                self.connection, user_id, state["name"], state["weekdays"], remind_time
            )
            self.states.pop(user_id, None)
            reminder_text = remind_time or "выключено"
            await self.answer(
                message,
                f"Привычка «{state['name']}» добавлена.\n"
                f"Дни: {format_weekdays(state['weekdays'])}.\n"
                f"Напоминание: {reminder_text}.",
                main_keyboard(),
            )
            return

        if mode == "weather_city":
            result = await asyncio.to_thread(get_weather, text)
            self.states.pop(user_id, None)
            await self.answer(message, result, main_keyboard())
            return

        if mode == "select_day_habit":
            habit = self.find_choice(state["habits"], text)
            if not habit:
                await self.answer(message, "Выбери привычку кнопкой из списка или нажми «Отмена».",
                                  make_keyboard([f"{i}. {h['name']}" for i, h in
                                                 enumerate(state['habits'], 1)] + ["Отмена"]))
                return
            state.update(mode="mark_status", habit_id=habit["id"])
            status_text = db.get_statuses(self.connection, habit["id"]).get(state["day"])
            current = STATUS_NAMES.get(status_text, "ещё не отмечено")
            await self.answer(
                message,
                f"{habit['name']} — {state['day']}\nТекущий статус: {current}\nВыбери результат:",
                make_keyboard(list(STATUS_BUTTONS) + ["Назад"], per_row=2),
            )
            return

        if mode == "mark_status":
            if text == "Назад":
                await self.show_day(message, date.fromisoformat(state["day"]))
                return
            status = STATUS_BUTTONS.get(text)
            if not status:
                await self.answer(message, "Выбери один из трёх вариантов отметки.",
                                  make_keyboard(list(STATUS_BUTTONS) + ["Назад"]))
                return
            db.set_status(self.connection, state["habit_id"], state["day"], status)
            self.states.pop(user_id, None)
            await self.answer(message, f"Сохранено: {STATUS_NAMES[status]}.", main_keyboard())
            return

        if mode == "select_habit":
            habit = self.find_choice(state["habits"], text)
            if not habit:
                await self.answer(message, "Выбери привычку кнопкой из списка.",
                                  make_keyboard([f"{i}. {h['name']}" for i, h in
                                                 enumerate(state['habits'], 1)] + ["Отмена"]))
                return
            await self.show_habit_card(message, habit)
            return

        if mode == "habit_card":
            habit = db.get_habit(self.connection, state["habit_id"], user_id)
            if not habit:
                await self.show_habits(message)
                return
            if text == "К списку":
                await self.show_habits(message)
            elif text == "Изменить напоминание":
                state["mode"] = "edit_reminder"
                await self.answer(
                    message,
                    "Введи новое время (например, 08:30) или «без», чтобы отключить напоминание.",
                    cancel_keyboard(),
                )
            elif text == "Удалить привычку":
                state["mode"] = "confirm_delete"
                await self.answer(
                    message,
                    f"Удалить привычку «{habit['name']}» вместе с историей?",
                    make_keyboard(["Подтвердить удаление", "Отмена"], per_row=1),
                )
            else:
                await self.answer(message, "Выбери действие кнопкой.", main_keyboard())
            return

        if mode == "edit_reminder":
            remind_time = None if text.lower() in {"без", "без напоминания", "нет"} else parse_time(text)
            if remind_time is None and text.lower() not in {"без", "без напоминания", "нет"}:
                await self.answer(message, "Введи время в формате ЧЧ:ММ или «без».", cancel_keyboard())
                return
            db.update_reminder(self.connection, state["habit_id"], user_id, remind_time)
            habit = db.get_habit(self.connection, state["habit_id"], user_id)
            await self.show_habit_card(message, habit)
            return

        if mode == "confirm_delete":
            if text == "Подтвердить удаление":
                db.delete_habit(self.connection, state["habit_id"], user_id)
                self.states.pop(user_id, None)
                await self.answer(message, "Привычка удалена.", main_keyboard())
            else:
                await self.show_habits(message)
            return

    @staticmethod
    def find_choice(habits, text):
        for index, habit in enumerate(habits, 1):
            if text == f"{index}. {habit['name']}" or text == str(index):
                return habit
        return None
