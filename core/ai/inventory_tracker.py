# core/ai/inventory_tracker.py

import json
from pathlib import Path


def _get_sheet_path(character_name: str) -> Path:
    name = character_name.lower().replace(" ", "_")
    return Path(f"data/parsed/character_{name}.json")


def load_inventory(character_name: str) -> dict:
    """
    Loads the full inventory state for a character.
    Returns:
    {
        "items": [{"name": str, "qty": int, "weight": float, "notes": str}],
        "currency": {"cp": int, "sp": int, "ep": int, "gp": int, "pp": int},
        "attunement": []
    }
    """
    path = _get_sheet_path(character_name)
    if not path.exists():
        return _empty_inventory()

    sheet = json.loads(path.read_text(encoding="utf-8"))

    # Build items from equipment if inventory not yet initialized
    if "inventory" not in sheet:
        items = []
        for item in sheet.get("equipment", []):
            items.append({
                "name": item,
                "qty": 1,
                "weight": _estimate_weight(item),
                "notes": ""
            })
        sheet["inventory"] = {
            "items": items,
            "currency": {"cp": 0, "sp": 0, "ep": 0, "gp": 0, "pp": 0},
            "attunement": []
        }
        _save_sheet(character_name, sheet)

    return sheet["inventory"]


def _empty_inventory() -> dict:
    return {
        "items": [],
        "currency": {"cp": 0, "sp": 0, "ep": 0, "gp": 0, "pp": 0},
        "attunement": []
    }


def _estimate_weight(item_name: str) -> float:
    """Rough weight estimates for common items in lbs."""
    weights = {
        "longsword": 3.0, "shortsword": 2.0, "dagger": 1.0,
        "handaxe": 2.0, "greataxe": 7.0, "greatsword": 6.0,
        "rapier": 2.0, "mace": 4.0, "quarterstaff": 4.0,
        "crossbow": 5.0, "hand crossbow": 3.0,
        "shield": 6.0, "chain mail": 55.0, "leather armor": 10.0,
        "scale mail": 45.0, "plate": 65.0, "studded leather": 13.0,
        "backpack": 5.0, "rope": 10.0, "torch": 1.0,
        "rations": 2.0, "waterskin": 5.0, "bedroll": 7.0,
    }
    return weights.get(item_name.lower(), 0.5)


def _save_sheet(character_name: str, sheet: dict):
    path = _get_sheet_path(character_name)
    path.write_text(json.dumps(sheet, indent=2), encoding="utf-8")


def save_inventory(character_name: str, inventory: dict):
    """Saves inventory back into the character sheet JSON."""
    path = _get_sheet_path(character_name)
    if not path.exists():
        return
    sheet = json.loads(path.read_text(encoding="utf-8"))
    sheet["inventory"] = inventory
    _save_sheet(character_name, sheet)
    print(f"[inventory] Saved inventory for '{character_name}'.")


def add_item(character_name: str, name: str, qty: int = 1,
             weight: float = 0.0, notes: str = "") -> dict:
    """Adds an item to the inventory."""
    inv = load_inventory(character_name)

    # Check if item already exists
    for item in inv["items"]:
        if item["name"].lower() == name.lower():
            item["qty"] += qty
            save_inventory(character_name, inv)
            return inv

    inv["items"].append({
        "name": name,
        "qty": qty,
        "weight": weight or _estimate_weight(name),
        "notes": notes
    })
    save_inventory(character_name, inv)
    return inv


def remove_item(character_name: str, item_name: str, qty: int = 1) -> dict:
    """Removes qty of an item. Removes entry if qty reaches 0."""
    inv = load_inventory(character_name)
    for item in inv["items"]:
        if item["name"].lower() == item_name.lower():
            item["qty"] -= qty
            if item["qty"] <= 0:
                inv["items"].remove(item)
            break
    save_inventory(character_name, inv)
    return inv


def update_currency(character_name: str, cp: int = 0, sp: int = 0,
                    ep: int = 0, gp: int = 0, pp: int = 0) -> dict:
    """Adds or subtracts currency. Use negative values to spend."""
    inv = load_inventory(character_name)
    currency = inv["currency"]
    currency["cp"] = max(0, currency["cp"] + cp)
    currency["sp"] = max(0, currency["sp"] + sp)
    currency["ep"] = max(0, currency["ep"] + ep)
    currency["gp"] = max(0, currency["gp"] + gp)
    currency["pp"] = max(0, currency["pp"] + pp)
    save_inventory(character_name, inv)
    return inv


def get_total_weight(inventory: dict) -> float:
    """Returns total carried weight in lbs."""
    return sum(
        item["qty"] * item["weight"]
        for item in inventory["items"]
    )


def get_carry_capacity(character_name: str) -> float:
    """Returns carry capacity based on STR score (STR x 15)."""
    path = _get_sheet_path(character_name)
    if not path.exists():
        return 150.0
    sheet = json.loads(path.read_text(encoding="utf-8"))
    str_score = sheet.get("ability_scores", {}).get("Strength", 10)
    return float(str_score * 15)


def get_inventory_summary(character_name: str) -> str:
    """Returns a short text summary for AI context injection."""
    inv = load_inventory(character_name)
    if not inv["items"]:
        return "Carrying nothing."

    item_list = ", ".join(
        f"{i['name']} x{i['qty']}" if i['qty'] > 1 else i['name']
        for i in inv["items"]
    )
    currency = inv["currency"]
    gold_str = ", ".join(
        f"{v}{k}" for k, v in currency.items() if v > 0
    ) or "no gold"

    return f"Carrying: {item_list}. Currency: {gold_str}."