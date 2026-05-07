# core/ai/hp_tracker.py

import json
from pathlib import Path

HP_FILE = Path("models/hp_tracker.json")


def _load_hp_data() -> dict:
    if not HP_FILE.exists():
        return {}
    try:
        return json.loads(HP_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_hp_data(data: dict):
    HP_FILE.parent.mkdir(parents=True, exist_ok=True)
    HP_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def set_hp(character_name: str, current: int, maximum: int):
    """Sets current and max HP for a character."""
    data = _load_hp_data()
    data[character_name] = {"current": current, "maximum": maximum}
    _save_hp_data(data)
    print(f"[hp] {character_name}: {current}/{maximum} HP")


def get_hp(character_name: str) -> dict | None:
    """Returns {current, maximum} or None if not set."""
    data = _load_hp_data()
    return data.get(character_name)


def apply_damage(character_name: str, amount: int) -> dict:
    """Subtracts HP. Clamps to 0."""
    data = _load_hp_data()
    entry = data.get(character_name, {"current": 20, "maximum": 20})
    entry["current"] = max(0, entry["current"] - amount)
    data[character_name] = entry
    _save_hp_data(data)
    print(f"[hp] {character_name} took {amount} damage: "
          f"{entry['current']}/{entry['maximum']}")
    return entry


def apply_healing(character_name: str, amount: int) -> dict:
    """Adds HP. Clamps to maximum."""
    data = _load_hp_data()
    entry = data.get(character_name, {"current": 20, "maximum": 20})
    entry["current"] = min(entry["maximum"], entry["current"] + amount)
    data[character_name] = entry
    _save_hp_data(data)
    print(f"[hp] {character_name} healed {amount}: "
          f"{entry['current']}/{entry['maximum']}")
    return entry


def get_hp_status_label(character_name: str) -> str:
    """
    Returns a descriptive health status used in AI prompts.
    """
    hp = get_hp(character_name)
    if not hp:
        return "HP unknown"

    current = hp["current"]
    maximum = hp["maximum"]
    pct = current / maximum if maximum > 0 else 0

    if current == 0:
        condition = "UNCONSCIOUS (0 HP) — fight for survival"
    elif pct <= 0.25:
        condition = f"CRITICAL ({current}/{maximum} HP) — desperate, near death"
    elif pct <= 0.50:
        condition = f"BLOODIED ({current}/{maximum} HP) — hurt, cautious"
    elif pct <= 0.75:
        condition = f"WOUNDED ({current}/{maximum} HP) — slightly injured"
    else:
        condition = f"HEALTHY ({current}/{maximum} HP)"

    return condition