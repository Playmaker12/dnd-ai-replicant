# core/ai/passive_checks.py

import random
import json
from pathlib import Path


# Keywords that trigger automatic passive checks
LOCATION_TRIGGERS = [
    "you enter", "you arrive", "you step into", "you walk into",
    "you approach", "you open the door", "you descend",
    "you climb", "you sneak", "you move through", "you pass through"
]

SOCIAL_TRIGGERS = [
    "tells you", "says to you", "explains that", "claims that",
    "insists that", "denies", "promises", "swears", "merchant",
    "guard says", "innkeeper", "npc"
]

SEARCH_TRIGGERS = [
    "you search", "you examine", "you investigate", "you look around",
    "you check", "you inspect", "you explore", "chest", "door",
    "room", "hidden", "secret", "trap"
]


def _load_sheet(character_name: str) -> dict:
    name = character_name.lower().replace(" ", "_")
    path = Path(f"data/parsed/character_{name}.json")
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _get_skill_modifier(sheet: dict, skill: str) -> tuple[int, str]:
    """Returns (modifier, source_label) for a skill."""
    skill_map = {
        "Perception":    "Wisdom",
        "Insight":       "Wisdom",
        "Investigation": "Intelligence",
        "Stealth":       "Dexterity",
        "Athletics":     "Strength",
        "Acrobatics":    "Dexterity",
    }

    # Check sheet skills list first
    for s in sheet.get("skills", []):
        skill_name = s.get("name", "") if isinstance(s, dict) else ""
        if skill_name.lower() == skill.lower():
            mod = s.get("modifier", 0) if isinstance(s, dict) else 0
            ability = s.get("ability", "?") if isinstance(s, dict) else "?"
            return mod, f"{skill} ({ability})"

    # Fallback to ability score
    ability = skill_map.get(skill, "Wisdom")
    score   = sheet.get("ability_scores", {}).get(ability, 10)
    mod     = (score - 10) // 2
    return mod, f"{ability[:3]} mod"


def should_trigger_passive(dm_prompt: str) -> dict:
    """
    Analyzes a DM prompt and returns which passive checks to trigger.
    Returns dict of {check_name: reason}
    """
    prompt_lower = dm_prompt.lower()
    checks = {}

    if any(t in prompt_lower for t in LOCATION_TRIGGERS):
        checks["Perception"] = "entering new area"

    if any(t in prompt_lower for t in SOCIAL_TRIGGERS):
        checks["Insight"] = "NPC interaction"

    if any(t in prompt_lower for t in SEARCH_TRIGGERS):
        checks["Investigation"] = "searching area"

    # Always check Perception when combat might start
    combat_words = ["ambush", "shadows", "hiding", "lurking",
                    "sneaking", "waiting", "surprised"]
    if any(w in prompt_lower for w in combat_words):
        checks["Perception"] = "potential threat"

    return checks


def run_passive_checks(character_name: str,
                       dm_prompt: str) -> list[dict]:
    """
    Runs appropriate passive checks for a DM prompt.
    Returns list of check results — only meaningful ones.

    A result is meaningful if:
    - Natural 20 (critical success)
    - Natural 1 (critical failure)
    - Total >= 15 (notices something significant)
    - Total <= 5 (fails badly)
    """
    sheet = _load_sheet(character_name)
    if not sheet:
        return []

    triggered = should_trigger_passive(dm_prompt)
    if not triggered:
        return []

    results = []
    for check_name, reason in triggered.items():
        mod, source = _get_skill_modifier(sheet, check_name)
        prof = sheet.get("proficiency_bonus", 2) or 2

        # Add proficiency if proficient in this skill
        is_proficient = any(
            s["name"].lower() == check_name.lower()
            and s.get("modifier", 0) >= mod + prof
            for s in sheet.get("skills", [])
        )
        total_mod = mod + (prof if is_proficient else 0)

        roll = random.randint(1, 20)
        total = roll + total_mod

        nat20 = roll == 20
        nat1  = roll == 1

        # Only surface meaningful results
        is_meaningful = nat20 or nat1 or total >= 15 or total <= 5

        if is_meaningful:
            mod_str = f"+{total_mod}" if total_mod >= 0 else str(total_mod)
            nat_str = ""
            if nat20:
                nat_str = " ⭐ NATURAL 20!"
            elif nat1:
                nat_str = " 💀 NATURAL 1!"

            results.append({
                "check":    check_name,
                "reason":   reason,
                "roll":     roll,
                "modifier": total_mod,
                "total":    total,
                "nat20":    nat20,
                "nat1":     nat1,
                "display":  (
                    f"👁️ Passive {check_name} ({reason}): "
                    f"[{roll}] {mod_str} = {total}{nat_str}"
                )
            })

    return results


def format_passive_results(results: list[dict],
                            character_name: str) -> str:
    """Formats passive check results for chat display."""
    if not results:
        return ""
    lines = [f"[Passive checks for {character_name}]"]
    for r in results:
        lines.append(f"  {r['display']}")
    return "\n".join(lines)


def get_passive_context(results: list[dict]) -> str:
    """
    Returns context string to inject into AI prompt.
    High rolls give vague awareness — NOT specific details.
    The DM controls what is actually discovered.
    """
    if not results:
        return ""

    lines = [
        "Passive check results — use these to inform your character's "
        "general awareness ONLY. Do NOT describe specific things you see, "
        "hear, or notice. Do NOT invent NPCs, details, or events:"
    ]
    for r in results:
        if r["nat20"] or r["total"] >= 18:
            awareness = "heightened awareness — something feels significant, but wait for the DM"
        elif r["total"] >= 15:
            awareness = "alert — you sense the environment carefully"
        elif r["nat1"] or r["total"] <= 5:
            awareness = "distracted — you fail to notice your surroundings"
        else:
            awareness = "normal awareness"

        lines.append(
            f"  - {r['check']} ({r['reason']}): "
            f"total {r['total']} — {awareness}"
        )
    return "\n".join(lines)