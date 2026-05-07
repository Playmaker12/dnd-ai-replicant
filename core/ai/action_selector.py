# core/ai/action_selector.py

import json
import ollama
from pathlib import Path
from core.ai.combat_tracker import get_weapons, roll_attack, format_attack_result
from core.ai.spell_tracker import (
    get_character_spell_state, use_spell_slot,
    get_spell_info, SPELL_DB
)
from core.ai.inventory_tracker import load_inventory
from core.ai.hp_tracker import get_hp
from core.personality.personality_model import load_personality_profile
from core.ai.model_config import get_decision_model


def _load_sheet(character_name: str) -> dict:
    name = character_name.lower().replace(" ", "_")
    path = Path(f"data/parsed/character_{name}.json")
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _build_action_context(character_name: str) -> dict:
    """
    Builds a full context snapshot of what actions are available
    to the character right now.
    """
    sheet   = _load_sheet(character_name)
    profile = load_personality_profile(character_name)
    hp      = get_hp(character_name)
    weapons = get_weapons(character_name)
    inv     = load_inventory(character_name)

    class_name  = (sheet.get("class") or "fighter").lower()
    level       = sheet.get("level", 1) or 1
    spell_state = get_character_spell_state(
        character_name, class_name, level)

    # Available spell slots
    available_slots = {
        sl: data["max"] - data["used"]
        for sl, data in spell_state.get("slots", {}).items()
        if data["max"] - data["used"] > 0
    }

    # Known spells with available slots
    known_spells = []
    for spell_name in spell_state.get("known_spells", []):
        info = get_spell_info(spell_name)
        if info:
            sl = str(info["level"])
            if info["level"] == 0 or sl in available_slots:
                known_spells.append({
                    "name":          spell_name,
                    "level":         info["level"],
                    "school":        info["school"],
                    "damage":        info.get("damage"),
                    "concentration": info.get("concentration"),
                    "description":   info.get("description", "")
                })

    # Usable items
    usable_items = [
        i for i in inv.get("items", [])
        if any(kw in i["name"].lower()
               for kw in ["potion", "scroll", "wand", "rod",
                          "elixir", "bomb", "oil"])
        and i["qty"] > 0
    ]

    hp_pct = (hp["current"] / hp["maximum"]
              if hp and hp["maximum"] > 0 else 1.0)

    return {
        "character_name":  character_name,
        "class":           class_name,
        "level":           level,
        "personality":     profile,
        "hp_percent":      hp_pct,
        "hp_current":      hp["current"] if hp else None,
        "hp_max":          hp["maximum"] if hp else None,
        "weapons":         [{"name": w["name"],
                             "attack_bonus": w["attack_bonus"],
                             "damage": f"{w['damage_dice']}+{w['damage_mod']}",
                             "type": w["damage_type"]}
                            for w in weapons],
        "known_spells":    known_spells,
        "available_slots": available_slots,
        "usable_items":    [i["name"] for i in usable_items],
        "concentration":   spell_state.get("concentration"),
    }

def _is_combat_situation(dm_prompt: str) -> bool:
    """
    Returns True only if the prompt clearly indicates active combat.
    Used to prevent aggressive characters from attacking in social situations.
    """
    prompt_lower = dm_prompt.lower()

    combat_keywords = [
        "attacks you", "attack you", "charges at you", "charges toward",
        "swings at", "fires at", "shoots at", "lunges at", "strikes at",
        "rushes at", "ambush", "initiative", "roll for initiative",
        "roll initiative", "combat begins", "battle starts",
        "enemies surround", "fight breaks out", "draw your weapon",
        "defend yourself", "enemy appears", "monster", "goblin attacks",
        "bandit attacks", "assassin", "they attack"
    ]

    non_combat_keywords = [
        "tavern", "merchant", "shop", "inn", "village", "city",
        "town", "market", "guild", "library", "temple", "castle",
        "explains", "tells you", "says", "asks", "offers", "greets",
        "enter", "arrive", "approach", "search", "investigate",
        "explore", "look around", "examine", "inspect", "find",
        "discover", "notice", "sense", "hear", "smell", "shady",
        "characters", "patrons", "crowd", "people", "npc"
    ]

    has_combat    = any(kw in prompt_lower for kw in combat_keywords)
    has_non_combat = any(kw in prompt_lower for kw in non_combat_keywords)

    # Only combat if explicit combat keyword AND no non-combat context
    return has_combat and not has_non_combat

def select_action(character_name: str, dm_prompt: str) -> dict:
    """
    Uses Ollama to decide what action the character should take.
    Returns a structured action dict.

    Action types:
      - attack:   use a weapon
      - spell:    cast a spell
      - item:     use an item
      - skill:    make a skill check
      - roleplay: no mechanical action needed
    """
    ctx = _build_action_context(character_name)

    personality = ctx["personality"]
    play_style  = personality.get("play_style", "unknown") if personality else "unknown"
    tendency    = personality.get("decision_tendency", "unknown") if personality else "unknown"
    traits      = ", ".join(personality.get("key_traits", [])) if personality else ""

    hp_pct  = ctx["hp_percent"]
    hp_desc = ("critical" if hp_pct <= 0.25
               else "bloodied" if hp_pct <= 0.5
               else "wounded"  if hp_pct <= 0.75
               else "healthy")

    weapons_str = json.dumps(ctx["weapons"], indent=2) if ctx["weapons"] else "none"
    spells_str  = json.dumps(ctx["known_spells"], indent=2) if ctx["known_spells"] else "none"
    items_str   = ", ".join(ctx["usable_items"]) if ctx["usable_items"] else "none"
    slots_str   = json.dumps(ctx["available_slots"]) if ctx["available_slots"] else "none"

    # Pre-filter: if clearly not combat, force non-attack action
    if not _is_combat_situation(dm_prompt):
        # Determine best non-combat action
        prompt_lower = dm_prompt.lower()

        # Social situations
        social_words = ["merchant", "guard", "npc", "explains", "tells",
                        "says", "asks", "refuses", "offers", "greets",
                        "claims", "insists", "denies", "promises"]
        if any(w in prompt_lower for w in social_words):
            social = ctx["personality"].get("social_approach", "") if ctx["personality"] else ""
            ability = "CHA" if social in ["charming", "intimidating", "deceptive"] else "CHA"
            skill   = ("Intimidation" if social == "intimidating"
                       else "Deception" if social == "deceptive"
                       else "Persuasion")
            action  = {"action_type": "skill", "skill_name": skill, "ability": ability}
            print(f"[agent] Pre-filter: social situation → {action}")
            return action

        # Search/investigate situations
        search_words = ["search", "investigate", "examine", "inspect",
                        "look for", "find clues", "warehouse", "room",
                        "explore", "check"]
        if any(w in prompt_lower for w in search_words):
            action = {"action_type": "skill",
                      "skill_name": "Investigation", "ability": "INT"}
            print(f"[agent] Pre-filter: search situation → {action}")
            return action

        # Entry/awareness situations
        entry_words = ["enter", "arrive", "step into", "walk into",
                       "approach", "tavern", "shady", "characters",
                       "crowd", "dark", "dimly"]
        if any(w in prompt_lower for w in entry_words):
            action = {"action_type": "skill",
                      "skill_name": "Perception", "ability": "WIS"}
            print(f"[agent] Pre-filter: entry situation → {action}")
            return action

    prompt = f"""You are deciding what action a D&D character should take.

Character: {character_name}
Class: {ctx['class']} level {ctx['level']}
Personality: {play_style}, {tendency}, traits: {traits}
Health: {hp_desc} ({ctx['hp_current']}/{ctx['hp_max']} HP)
Concentration: {ctx['concentration'] or 'none'}

Available weapons:
{weapons_str}

Known spells:
{spells_str}

Available spell slots: {slots_str}
Usable items: {items_str}

The Dungeon Master says: "{dm_prompt}"

CRITICAL DECISION RULES:
- Only choose "attack" if there is a clear enemy or active combat happening
- If the situation involves talking, exploring, searching, or social interaction — choose "skill" or "roleplay"
- If an ally is injured and you have a potion — choose "item"
- If the prompt mentions stealing, sneaking, or hiding — choose "skill" with Stealth
- If the prompt involves persuading, deceiving, or intimidating — choose "skill"
- If the prompt involves searching or investigating — choose "skill" with Investigation
- If the prompt involves noticing something, being aware, or sensing — choose "skill" with Perception
- If a low-HP character has a healing potion — strongly consider "item"
- When in doubt, choose "roleplay"

Respond ONLY with a JSON object. No explanation. No markdown. Example formats:

Attack: {{"action_type": "attack", "weapon": "Longsword"}}
Spell:  {{"action_type": "spell", "spell_name": "fireball", "slot_level": 3}}
Item:   {{"action_type": "item", "item_name": "Health Potion", "target": "Aria"}}
Skill:  {{"action_type": "skill", "skill_name": "Stealth", "ability": "DEX"}}
RP:     {{"action_type": "roleplay"}}

For items used on another character, include "target" with their name.
If no target is specified, assume the character uses it on themselves."""

    response = ollama.chat(
        model=get_decision_model(),
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response["message"]["content"].strip()

    # Parse JSON
    import re
    try:
        cleaned = re.sub(r"```(?:json)?", "", raw).strip()
        action  = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            try:
                action = json.loads(match.group())
            except Exception:
                action = {"action_type": "roleplay"}
        else:
            action = {"action_type": "roleplay"}

    # Normalize unknown action types
    # Normalize action type to lowercase and validate
    known_types = {"attack", "spell", "item", "skill", "roleplay"}
    raw_type = action.get("action_type", "roleplay")
    normalized = raw_type.lower().strip()

    if normalized not in known_types:
        print(f"[agent] Unknown action type '{raw_type}' — treating as roleplay")
        normalized = "roleplay"

    action["action_type"] = normalized
    print(f"[agent] {character_name} selected action: {action}")
    return action

def execute_action(character_name: str, action: dict) -> str:
    """
    Executes the selected action and returns a formatted
    result string to prepend to the AI's narrative response.
    """
    action_type = action.get("action_type", "roleplay")

    if action_type == "attack":
        weapon_name = action.get("weapon", "")
        weapons     = get_weapons(character_name)
        weapon      = next(
            (w for w in weapons
             if w["name"].lower() == weapon_name.lower()),
            weapons[0] if weapons else None
        )
        if not weapon:
            return ""
        result    = roll_attack(weapon)
        formatted = format_attack_result(result, character_name)
        return formatted

    elif action_type == "spell":
        spell_name = action.get("spell_name", "")
        slot_level = action.get("slot_level", 1)
        info       = get_spell_info(spell_name)

        if slot_level > 0:
            success = use_spell_slot(character_name, slot_level)
            if not success:
                return f"[No level {slot_level} slot available — casting cancelled]"

        result_lines = [
            f"✨ {character_name} casts {spell_name.title()}!"
        ]

        if info and info.get("damage"):
            import random
            import re as _re
            match = _re.match(r"(\d+)d(\d+)(?:\+(\d+))?", info["damage"])
            if match:
                count = int(match.group(1))
                die   = int(match.group(2))
                bonus = int(match.group(3)) if match.group(3) else 0
                rolls = [random.randint(1, die) for _ in range(count)]
                total = sum(rolls) + bonus
                r_str = " + ".join(str(r) for r in rolls)
                b_str = f" + {bonus}" if bonus else ""
                result_lines.append(
                    f"   Damage: [{r_str}]{b_str} = {total} "
                    f"{info.get('type', '')}"
                )

        if info and info.get("concentration"):
            from core.ai.spell_tracker import set_concentration
            set_concentration(character_name, spell_name)
            result_lines.append("   🔮 Concentration active")

        return "\n".join(result_lines)

    elif action_type == "item":
        item_name = action.get("item_name", "")
        target    = action.get("target", character_name)

        if "potion" in item_name.lower():
            import random
            # Remove potion from inventory
            from core.ai.inventory_tracker import remove_item
            remove_item(character_name, item_name, 1)

            # Roll 2d4+2 for healing potion
            rolls = [random.randint(1, 4), random.randint(1, 4)]
            total = sum(rolls) + 2

            # Apply healing to target
            from core.ai.hp_tracker import apply_healing, get_hp
            apply_healing(target, total)

            target_hp = get_hp(target)
            hp_str    = (f"{target_hp['current']}/{target_hp['maximum']}"
                         if target_hp else "unknown")

            target_str = f" on {target}" if target != character_name else ""
            return (f"🧪 {character_name} uses {item_name}{target_str}!\n"
                    f"   Healed: {total} HP "
                    f"([{rolls[0]}+{rolls[1]}]+2)\n"
                    f"   {target}'s HP: {hp_str}")

        # Non-potion item
        from core.ai.inventory_tracker import remove_item
        remove_item(character_name, item_name, 1)
        return f"🎒 {character_name} uses {item_name}."

    elif action_type == "skill":
        skill_name = action.get("skill_name", "Perception")
        ability    = action.get("ability", "WIS")
        sheet      = _load_sheet(character_name)
        scores     = sheet.get("ability_scores", {})

        ability_map = {
            "STR": "Strength",    "DEX": "Dexterity",
            "CON": "Constitution","INT": "Intelligence",
            "WIS": "Wisdom",      "CHA": "Charisma"
        }
        full_ability = ability_map.get(ability.upper(), "Wisdom")
        score        = scores.get(full_ability, 10)
        mod          = (score - 10) // 2
        prof         = sheet.get("proficiency_bonus", 2) or 2

        # Check if proficient in this skill
        is_proficient = any(
            s.get("name", "").lower() == skill_name.lower()
            for s in sheet.get("skills", [])
            if isinstance(s, dict) and s.get("modifier", 0) >= mod + prof
        )
        total_mod = mod + (prof if is_proficient else 0)

        import random
        roll  = random.randint(1, 20)
        total = roll + total_mod
        mod_str = f"+{total_mod}" if total_mod >= 0 else str(total_mod)

        nat = ""
        if roll == 20:
            nat = "  ⭐ NATURAL 20!"
        elif roll == 1:
            nat = "  💀 NATURAL 1!"

        return (f"🎲 {character_name} — {skill_name} check\n"
                f"   Rolled: [{roll}] {mod_str} = {total}{nat}")

    # Roleplay or unknown — no mechanical action
    return ""