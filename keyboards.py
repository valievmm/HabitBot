from vkbottle import Keyboard, Text


def make_keyboard(labels, per_row=2, one_time=False):
    keyboard = Keyboard(one_time=one_time)
    for index, label in enumerate(labels):
        if index and index % per_row == 0:
            keyboard.row()
        keyboard.add(Text(label))
    return keyboard.get_json()


def main_keyboard():
    return make_keyboard(
        ["Сегодня", "Мои привычки", "Добавить", "Статистика", "Погода"],
        per_row=2,
    )


def cancel_keyboard():
    return make_keyboard(["Отмена"], per_row=1, one_time=True)
