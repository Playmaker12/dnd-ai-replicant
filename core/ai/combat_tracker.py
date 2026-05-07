# core/ai/combat_tracker.py

import json
import random
import re
from pathlib import Path
from core.ai.dice import roll_dice, RollResult
from core.ai.hp_tracker import get_hp, apply_damage


def get_ability_modifier(score: int) -> int:
    return (score - 10) // 2


def get_weapons(character_name: str) -> list[dict]:
    """
    Loads weapons from the character sheet and enriches them
    with computed attack bonus and damage modifier.
    """
    name = character_name.lower().replace(" ", "_")
    path = Path(f"data/parsed/character_{name}.json")
    if not path.exists():
        return []

    sheet = json.loads(path.read_text(encoding="utf-8"))
    scores = sheet.get("ability_scores", {})
    prof_bonus = sheet.get("proficiency_bonus", 2) or 2

    str_mod = get_ability_modifier(scores.get("Strength", 10))
    dex_mod = get_ability_modifier(scores.get("Dexterity", 10))

    # Known weapon database for enrichment
    WEAPON_DB = {
        "longsword":     {"damage": "1d8",  "type": "Slashing", "finesse": False},
        "shortsword":    {"damage": "1d6",  "type": "Piercing", "finesse": True},
        "dagger":        {"damage": "1d4",  "type": "Piercing", "finesse": True},
        "handaxe":       {"damage": "1d6",  "type": "Slashing", "finesse": False},
        "greataxe":      {"damage": "1d12", "type": "Slashing", "finesse": False},
        "greatsword":    {"damage": "2d6",  "type": "Slashing", "finesse": False},
        "rapier":        {"damage": "1d8",  "type": "Piercing", "finesse": True},
        "mace":          {"damage": "1d6",  "type": "Bludgeoning", "finesse": False},
        "quarterstaff":  {"damage": "1d6",  "type": "Bludgeoning", "finesse": False},
        "hand crossbow": {"damage": "1d6",  "type": "Piercing", "finesse": False},
        "crossbow":      {"damage": "1d8",  "type": "Piercing", "finesse": False},
        "unarmed strike":{"damage": "1d4",  "type": "Bludgeoning","finesse": False},
    }

    weapons = []

    # Start with attacks parsed from PDF
    for attack in sheet.get("attacks", []):
        name_lower = attack["name"].lower()
        db_entry = WEAPON_DB.get(name_lower, {})

        finesse = db_entry.get("finesse", False)
        if finesse:
            atk_mod = max(str_mod, dex_mod) + prof_bonus
            dmg_mod = max(str_mod, dex_mod)
        else:
            atk_mod = str_mod + prof_bonus
            dmg_mod = str_mod

        damage_dice = db_entry.get("damage", "1d6")
        damage_type = db_entry.get("type", "Unknown")

        weapons.append({
            "name": attack["name"],
            "attack_bonus": f"+{atk_mod}" if atk_mod >= 0 else str(atk_mod),
            "damage_dice": damage_dice,
            "damage_mod": dmg_mod,
            "damage_type": damage_type,
            "source": "sheet"
        })

    # Add equipment weapons not in attacks list
    for item in sheet.get("equipment", []):
        item_lower = item.lower()
        if item_lower in WEAPON_DB:
            already = any(
                w["name"].lower() == item_lower for w in weapons)
            if not already:
                db_entry = WEAPON_DB[item_lower]
                finesse = db_entry.get("finesse", False)
                if finesse:
                    atk_mod = max(str_mod, dex_mod) + prof_bonus
                    dmg_mod = max(str_mod, dex_mod)
                else:
                    atk_mod = str_mod + prof_bonus
                    dmg_mod = str_mod

                weapons.append({
                    "name": item.title(),
                    "attack_bonus": f"+{atk_mod}" if atk_mod >= 0 else str(atk_mod),
                    "damage_dice": db_entry["damage"],
                    "damage_mod": dmg_mod,
                    "damage_type": db_entry["type"],
                    "source": "equipment"
                })

    return weapons


def roll_attack(weapon: dict) -> dict:
    """
    Rolls a full attack with a weapon.
    Returns dict with attack roll, damage roll, and narrative.
    """
    # Attack roll (d20 + attack bonus)
    d20 = random.randint(1, 20)
    atk_bonus = int(weapon["attack_bonus"].replace("+", ""))
    attack_total = d20 + atk_bonus

    nat20 = d20 == 20
    nat1  = d20 == 1

    # Damage roll
    dice_expr = weapon["damage_dice"]
    dmg_mod   = weapon["damage_mod"]

    match = re.match(r"(\d+)d(\d+)", dice_expr)
    if match:
        count = int(match.group(1))
        die   = int(match.group(2))
        # Critical hit doubles dice
        if nat20:
            rolls = [random.randint(1, die) for _ in range(count * 2)]
        else:
            rolls = [random.randint(1, die) for _ in range(count)]
        dmg_total = max(1, sum(rolls) + dmg_mod)
    else:
        rolls = [1]
        dmg_total = 1

    return {
        "weapon":       weapon["name"],
        "d20":          d20,
        "attack_bonus": weapon["attack_bonus"],
        "attack_total": attack_total,
        "nat20":        nat20,
        "nat1":         nat1,
        "damage_rolls": rolls,
        "damage_mod":   dmg_mod,
        "damage_total": dmg_total,
        "damage_type":  weapon["damage_type"],
        "damage_dice":  weapon["damage_dice"],
    }


def format_attack_result(result: dict, character_name: str) -> str:
    """Formats an attack roll result for display in chat."""
    rolls_str = " + ".join(str(r) for r in result["damage_rolls"])
    mod_str = (f" + {result['damage_mod']}"
               if result["damage_mod"] > 0
               else f" - {abs(result['damage_mod'])}"
               if result["damage_mod"] < 0 else "")

    status = ""
    if result["nat20"]:
        status = "  ⭐ CRITICAL HIT! (damage dice doubled)"
    elif result["nat1"]:
        status = "  💀 CRITICAL MISS!"

    hit_line = (
        f"⚔️  {character_name} attacks with {result['weapon']}!\n"
        f"   Attack: d20({result['d20']}) {result['attack_bonus']} "
        f"= {result['attack_total']}{status}\n"
    )

    if result["nat1"]:
        return hit_line

    dmg_line = (
        f"   Damage: [{rolls_str}]{mod_str} "
        f"= {result['damage_total']} {result['damage_type']}"
    )

    return hit_line + dmg_line