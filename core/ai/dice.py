# core/ai/dice.py

import re
import random
from dataclasses import dataclass


@dataclass
class RollResult:
    expression: str
    rolls: list[int]
    modifier: int
    modifier_source: str
    total: int
    die_type: int


# Maps skill names to their governing ability score
SKILL_ABILITY_MAP = {
    "acrobatics":      "Dexterity",
    "animal handling": "Wisdom",
    "arcana":          "Intelligence",
    "athletics":       "Strength",
    "deception":       "Charisma",
    "history":         "Intelligence",
    "insight":         "Wisdom",
    "intimidation":    "Charisma",
    "investigation":   "Intelligence",
    "medicine":        "Wisdom",
    "nature":          "Intelligence",
    "perception":      "Wisdom",
    "performance":     "Charisma",
    "persuasion":      "Charisma",
    "religion":        "Intelligence",
    "sleight of hand": "Dexterity",
    "stealth":         "Dexterity",
    "survival":        "Wisdom",
}

# Maps saving throw names to ability scores
SAVE_ABILITY_MAP = {
    "strength":     "Strength",
    "dexterity":    "Dexterity",
    "constitution": "Constitution",
    "intelligence": "Intelligence",
    "wisdom":       "Wisdom",
    "charisma":     "Charisma",
}


def ability_modifier(score: int) -> int:
    """Standard D&D ability modifier formula."""
    return (score - 10) // 2


def get_modifier_for_prompt(
    dm_prompt: str,
    sheet: dict
) -> tuple[int, str]:
    """
    Inspects the DM prompt and character sheet to determine
    the correct ability modifier to apply.

    Returns (modifier_value, source_label).
    """
    if not sheet:
        return 0, "no sheet"

    scores = sheet.get("ability_scores", {})
    prompt_lower = dm_prompt.lower()

    # Check for skill name in prompt
    for skill, ability in SKILL_ABILITY_MAP.items():
        if skill in prompt_lower:
            score = scores.get(ability, 10)
            mod = ability_modifier(score)
            return mod, f"{ability[:3]} mod ({score})"

    # Check for saving throw
    for save, ability in SAVE_ABILITY_MAP.items():
        if f"{save} saving" in prompt_lower or f"{save} save" in prompt_lower:
            score = scores.get(ability, 10)
            mod = ability_modifier(score)
            return mod, f"{ability[:3]} save ({score})"

    # Check for generic ability check
    for ability in scores:
        if ability.lower() in prompt_lower:
            score = scores.get(ability, 10)
            mod = ability_modifier(score)
            return mod, f"{ability[:3]} check ({score})"

    # Attack roll — use STR or DEX (take higher)
    if "attack" in prompt_lower:
        str_score = scores.get("Strength", 10)
        dex_score = scores.get("Dexterity", 10)
        if dex_score >= str_score:
            mod = ability_modifier(dex_score)
            return mod, f"DEX mod ({dex_score})"
        else:
            mod = ability_modifier(str_score)
            return mod, f"STR mod ({str_score})"

    return 0, "no modifier"


def roll_dice(
    expression: str,
    dm_prompt: str = "",
    sheet: dict = None
) -> RollResult:
    """
    Parses and rolls a dice expression.
    Automatically applies ability modifier from sheet if relevant.
    """
    expression = expression.strip().lower().replace(" ", "")
    pattern = r"^(\d*)d(\d+)([+-]\d+)?$"
    match = re.match(pattern, expression)

    if not match:
        raise ValueError(f"Invalid dice expression: '{expression}'")

    count_str, die_str, mod_str = match.groups()
    count = int(count_str) if count_str else 1
    die = int(die_str)

    # Explicit modifier in expression takes priority
    if mod_str:
        modifier = int(mod_str)
        mod_source = "explicit"
    elif sheet and dm_prompt:
        modifier, mod_source = get_modifier_for_prompt(dm_prompt, sheet)
    else:
        modifier = 0
        mod_source = "none"

    if count < 1 or count > 20:
        raise ValueError(f"Dice count must be 1-20, got {count}")
    if die not in [2, 3, 4, 6, 8, 10, 12, 20, 100]:
        raise ValueError(f"Unsupported die type: d{die}")

    rolls = [random.randint(1, die) for _ in range(count)]
    total = max(1, sum(rolls) + modifier)

    return RollResult(
        expression=expression,
        rolls=rolls,
        modifier=modifier,
        modifier_source=mod_source,
        total=total,
        die_type=die
    )


def detect_roll_request(dm_prompt: str) -> str | None:
    """
    Detects if a DM prompt requests a dice roll.
    Returns dice expression string or None.
    """
    prompt_lower = dm_prompt.lower()

    explicit = re.search(r"\b(\d*d\d+(?:[+-]\d+)?)\b", prompt_lower)
    if explicit:
        return explicit.group(1)

    roll_triggers = [
        "roll", "make a", "make an", "check", "saving throw",
        "ability check", "skill check", "attack roll",
        "step out", "attack you", "charges at you", "lunges at",
        "swings at", "fires at", "shoots at", "rushes toward",
        "ambush", "initiative", "strikes at"
    ]
    
    for trigger in roll_triggers:
        if trigger in prompt_lower:
            return "1d20"

    return None


def format_roll_result(result: RollResult, character_name: str) -> str:
    """Formats a roll result for display in chat."""
    rolls_str = " + ".join(str(r) for r in result.rolls)

    if result.modifier > 0:
        mod_str = f" + {result.modifier} ({result.modifier_source})"
    elif result.modifier < 0:
        mod_str = f" - {abs(result.modifier)} ({result.modifier_source})"
    else:
        mod_str = ""

    nat = ""
    if result.die_type == 20 and len(result.rolls) == 1:
        if result.rolls[0] == 20:
            nat = "  ⭐ NATURAL 20!"
        elif result.rolls[0] == 1:
            nat = "  💀 NATURAL 1!"

    return (
        f"🎲 {character_name} rolls {result.expression.upper()}\n"
        f"   Rolled: [{rolls_str}]{mod_str}\n"
        f"   Total:  {result.total}{nat}"
    )