import os

USERS_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "users.json")


def _load() -> dict:


def _save(data: dict) -> None:


def set_zodiac(user_id: int, sign: str) -> None:
    data = _load()
    data[str(user_id)] = {"zodiac": sign}
    _save(data)


def get_zodiac(user_id: int) -> str | None:
    data = _load()
    entry = data.get(str(user_id))
    return entry["zodiac"] if entry else None
