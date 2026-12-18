import json
from pathlib import Path


def load_config(path="config.json"):
    config_path = Path(path)
    if not config_path.exists():
        raise SystemExit(
            "Не найден config.json. Скопируйте config.example.json "
            "в config.json и укажите токен сообщества."
        )

    with config_path.open(encoding="utf-8") as file:
        config = json.load(file)

    if not config.get("token") or config["token"].startswith("ВСТАВЬ"):
        raise SystemExit("В config.json необходимо указать токен сообщества.")

    config.setdefault("db_file", "habit_bot.db")
    return config
