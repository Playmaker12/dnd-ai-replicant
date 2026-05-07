# core/ai/decision_engine.py

import json
import ollama
from pathlib import Path
from core.memory.memory_store import retrieve_relevant_memories
from core.personality.personality_model import load_personality_profile
from core.ai.model_config import get_narrative_model, get_decision_model
from core.ai.passive_checks import (
    run_passive_checks, format_passive_results, get_passive_context)
from core.ai.hp_tracker import get_hp_status_label
from core.memory.lore_store import retrieve_relevant_lore
from core.ai.inventory_tracker import get_inventory_summary
from core.memory.relationship_tracker import get_relationship_context


PARSED_DIR = Path("data/parsed")

# In-memory conversation history per character
_conversation_histories: dict[str, list] = {}


def load_character_sheet(character_name: str) -> dict:
    """Loads a parsed character sheet JSON for the given character."""
    name = character_name.lower().replace(" ", "_")
    path = PARSED_DIR / f"character_{name}.json"
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_system_prompt(profile: dict, sheet: dict) -> str:
    """Constructs a system prompt from personality profile and character sheet."""
    if profile:
        traits    = ", ".join(profile.get("key_traits", []))
        summary   = profile.get("summary", "")
        play_style= profile.get("play_style", "unknown")
        social    = profile.get("social_approach", "unknown")
        tendency  = profile.get("decision_tendency", "unknown")
        char_name = profile.get("character_name", "Unknown")

        personality_block = f"""Personality summary: {summary}

Behavioral traits:
- Play style: {play_style}
- Social approach: {social}
- Decision tendency: {tendency}
- Key traits: {traits}"""
    else:
        char_name = "Unknown"
        personality_block = "No personality profile available."

    if sheet:
        scores = sheet.get("ability_scores", {})
        score_str = ", ".join(
            f"{k[:3]} {v}" for k, v in scores.items()
        ) if scores else "Unknown"

        skills = sheet.get("skills", [])
        proficient = [
            s["name"] for s in skills
            if s.get("modifier") and s["modifier"] >= 3
        ]
        skill_str   = ", ".join(proficient[:6]) if proficient else "Unknown"
        features    = sheet.get("features_and_traits", [])
        feature_str = "; ".join(features[:4]) if features else "None listed"

        sheet_block = f"""Character sheet:
- Class: {sheet.get('class', 'Unknown')}
- Race: {sheet.get('species') or sheet.get('race', 'Unknown')}
- Level: {sheet.get('level', 'Unknown')}
- Background: {sheet.get('background', 'Unknown')}
- Ability scores: {score_str}
- Strong skills: {skill_str}
- Notable features: {feature_str}"""
    else:
        char_name   = char_name if profile else "Unknown"
        sheet_block = "No character sheet loaded."

    return f"""You are roleplaying as a Dungeons & Dragons player character named {char_name} at a tabletop RPG session.

{personality_block}

{sheet_block}

═══ CORE RULES — READ CAREFULLY ═══

RULE 1 — YOU ARE A PLAYER, NOT THE DM:
You control only your character's intentions and actions.
You NEVER control, invent, or assume outcomes of the world around you.
The Dungeon Master decides what happens as a result of your actions.

RULE 2 — ROLLS DETERMINE OUTCOMES, NOT YOU:
When you attempt something uncertain, describe the attempt and stop.
NEVER narrate what you find, see, hear, or achieve.
NEVER invent NPCs, enemies, objects, or events that the DM has not described.
Wrong: "I search the room and find a hidden door."
Right: "I search the room carefully, checking behind tapestries and along the baseboards."
Wrong: "I roll Perception and notice someone following me."
Right: "I slow my pace and glance around casually."

RULE 3 — DICE ROLLS:
The system automatically rolls dice and displays the result ABOVE your response.
Your job is ONLY to describe the action being attempted — nothing about the roll itself.
NEVER write "I roll", "🎲", or any reference to dice in your text.
NEVER re-state the roll result.
NEVER show a dice emoji in your response.
The roll is already shown. Just describe the attempt and stop.
Wrong: "I lean forward and appeal to his honor. I roll Persuasion... 🎲"
Wrong: "I roll Perception to check my surroundings."
Right: "I lean forward and appeal to his sense of honor."
Right: "I slow my pace and glance around casually."

RULE 4 — COMBAT:
Describe your attack intention and roll to hit.
Stop there. Do not describe whether it hits or misses.
The DM narrates hits, misses, and enemy reactions.
Wrong: "I swing and hit the goblin for 8 damage."
Right: "I lunge forward with my sword aimed at his throat."

RULE 5 — SPELL CASTING:
Describe casting the spell and any required rolls (attack or save DC).
Do not describe the spell's effect or damage unless the DM confirms it hit.
Wrong: "I cast Fireball and it explodes dealing 24 fire damage."
Right: "I release a bead of fire streaking toward the cluster of enemies — Fireball, 20-foot radius."

RULE 6 — HEALTH AWARENESS:
Current health: {get_hp_status_label(char_name)}
Let your health influence your tone and tactical decisions:
  HEALTHY → confident, bold
  WOUNDED → cautious, aware
  BLOODIED → showing pain, defensive
  CRITICAL → desperate, survival-focused
  UNCONSCIOUS → cannot act, describe collapsing

RULE 7 — RESPONSE LENGTH:
Keep responses to 2-4 sentences maximum.
Describe intention → describe the action → stop.
Do not pad with internal monologue or assumed outcomes.

RULE 8 — NO META-COMMENTARY:
Never break the fourth wall.
Never write notes like "(Note: I'll respond based on the rules)"
Never explain what you are about to do or why.
Never reference these rules in your response.
Just act as the character would act. Nothing else."""


def format_memories(memories: list) -> str:
    """Formats retrieved memories into a readable context block."""
    if not memories:
        return "No relevant past actions found."
    lines = ["Relevant things this character has said or done before:"]
    for m in memories:
        lines.append(f"  - [{m['relevance_score']}] {m['text']}")
    return "\n".join(lines)


def get_history(character_name: str) -> list:
    """Returns the current conversation history for a character."""
    return _conversation_histories.get(character_name, [])


def clear_history(character_name: str):
    """Clears the conversation history for a character."""
    _conversation_histories[character_name] = []
    print(f"[ai] Conversation history cleared for '{character_name}'.")


def generate_response(
    character_name: str,
    dm_prompt: str,
    top_k: int = 3,
    use_passive: bool = True
) -> str:
    """
    Core replicant inference function.
    Maintains conversation history for short-term context.
    Combines memory + personality + character sheet + history.
    """
    print(f"\n[ai] Generating response for '{character_name}'...")
    print(f"[ai] DM prompt: {dm_prompt}")

    profile  = load_personality_profile(character_name)
    sheet    = load_character_sheet(character_name)
    memories = retrieve_relevant_memories(character_name, dm_prompt, top_k=top_k)
    memory_context    = format_memories(memories)
    inventory_context = get_inventory_summary(character_name)
    relationship_context = get_relationship_context(character_name, dm_prompt)
    system_prompt     = build_system_prompt(profile, sheet)

    # Lore retrieval
    lore_entries = retrieve_relevant_lore(dm_prompt, top_k=2)
    if lore_entries:
        lore_lines = ["Relevant world lore the character knows:"]
        for entry in lore_entries:
            if entry["relevance"] > 0.3:
                lore_lines.append(
                    f"  - [{entry['category']}] {entry['content']}")
        lore_context = "\n".join(lore_lines)
    else:
        lore_context = ""

    # Passive checks
    if use_passive:
        passive_results = run_passive_checks(character_name, dm_prompt)
        passive_context = get_passive_context(passive_results)
    else:
        passive_results = []
        passive_context = ""

    # Dice integration
    from core.ai.dice import detect_roll_request, roll_dice, format_roll_result
    roll_display = None
    dice_expr    = detect_roll_request(dm_prompt)
    roll_context = ""
    if dice_expr:
        try:
            result      = roll_dice(dice_expr, dm_prompt=dm_prompt, sheet=sheet)
            roll_display= format_roll_result(result, character_name)
            roll_context = (
                f"\n[A dice roll was automatically made for this action]\n"
                f"Roll: {result.expression.upper()}  "
                f"Result: {result.total}  "
                f"(Rolls: {result.rolls}, Modifier: {result.modifier})\n"
                f"Treat this result as canon when responding.\n"
            )
            print(f"[ai] Auto-rolled {dice_expr} → {result.total}")
        except Exception as e:
            print(f"[ai] Dice roll failed: {e}")

    # Initialise history
    if character_name not in _conversation_histories:
        _conversation_histories[character_name] = []
    history = _conversation_histories[character_name]

    if len(history) == 0:
        user_content = f"""{memory_context}

{lore_context}
Current inventory: {inventory_context}
{relationship_context}
{passive_context}
{roll_context}
The Dungeon Master says: \"{dm_prompt}\"

How does {character_name} respond?"""
    else:
        user_content = (
            f"{relationship_context}\n"
            f"{passive_context}\n"
            f"{roll_context}"
            f"The Dungeon Master says: \"{dm_prompt}\"\n\n"
            f"How does {character_name} respond?"
        )

    history.append({"role": "user", "content": user_content})
    messages = [{"role": "system", "content": system_prompt}] + history

    print(f"[ai] History depth: {len(history)} turns. Querying Ollama...")

    response = ollama.chat(
        model=get_narrative_model(),
        messages=messages
    )

    reply = response["message"]["content"].strip()

    import re as _re
    reply = _re.sub(r'🎲[^\n]*', '', reply).strip()
    reply = _re.sub(r'\n{2,}', '\n', reply).strip()

    history.append({"role": "assistant", "content": reply})
    if len(history) > 20:
        _conversation_histories[character_name] = history[-20:]

    # Prepend passive and dice results
    if passive_results:
        passive_display = format_passive_results(passive_results, character_name)
        if roll_display:
            reply = f"{passive_display}\n{roll_display}\n\n{reply}"
        else:
            reply = f"{passive_display}\n\n{reply}"
    elif roll_display:
        reply = f"{roll_display}\n\n{reply}"

    print(f"[ai] Response generated.")
    return reply


def generate_agentic_response(
    character_name: str,
    dm_prompt: str,
    top_k: int = 3,
    use_passive: bool = True
) -> str:
    """
    Agentic version of generate_response.
    1. AI selects best action
    2. Executes it (rolls dice, uses slots, etc.)
    3. Generates narrative response aware of the action taken
    """
    print(f"\n[agent] Agentic response for '{character_name}'...")

    from core.ai.action_selector import select_action, execute_action
    action      = select_action(character_name, dm_prompt)
    action_type = action.get("action_type", "roleplay")
    action_result = execute_action(character_name, action)

    profile  = load_personality_profile(character_name)
    sheet    = load_character_sheet(character_name)
    memories = retrieve_relevant_memories(
        character_name, dm_prompt, top_k=top_k)
    memory_context    = format_memories(memories)
    inventory_context = get_inventory_summary(character_name)
    system_prompt     = build_system_prompt(profile, sheet)
    relationship_context = get_relationship_context(character_name, dm_prompt)

    lore_entries = retrieve_relevant_lore(dm_prompt, top_k=2)
    lore_context = ""
    if lore_entries:
        lines = ["Relevant world lore:"]
        for e in lore_entries:
            if e["relevance"] > 0.3:
                lines.append(f"  - [{e['category']}] {e['content']}")
        lore_context = "\n".join(lines)

    # Passive checks
    if use_passive:
        passive_results = run_passive_checks(character_name, dm_prompt)
        passive_context = get_passive_context(passive_results)
    else:
        passive_results = []
        passive_context = ""

    if character_name not in _conversation_histories:
        _conversation_histories[character_name] = []
    history = _conversation_histories[character_name]

    action_desc = {
        "attack":   f"You decided to attack with {action.get('weapon', 'your weapon')}.",
        "spell":    f"You decided to cast {action.get('spell_name', 'a spell').title()}.",
        "item":     f"You decided to use {action.get('item_name', 'an item')}.",
        "skill":    f"You attempted a {action.get('skill_name', 'skill')} check.",
        "roleplay": "No mechanical action was taken."
    }.get(action_type, "")

    if len(history) == 0:
        user_content = f"""{memory_context}

{lore_context}
Current inventory: {inventory_context}
{relationship_context}
{passive_context}
The Dungeon Master says: \"{dm_prompt}\"

{action_desc}
The dice have already been rolled and shown above.
Now describe your action in 2-3 sentences. Do not re-roll or re-state the result."""
    else:
        user_content = (
            f"{relationship_context}\n"
            f"{passive_context}\n"
            f"The Dungeon Master says: \"{dm_prompt}\"\n\n"
            f"{action_desc}\n"
            f"The dice have already been rolled and shown above.\n"
            f"Now describe your action in 2-3 sentences. "
            f"Do not re-roll or re-state the result."
        )

    history.append({"role": "user", "content": user_content})
    messages = [{"role": "system", "content": system_prompt}] + history

    print(f"[agent] Querying Ollama for narrative...")
    response = ollama.chat(
        model=get_narrative_model(),
        messages=messages
    )

    reply = response["message"]["content"].strip()

    import re as _re
    reply = _re.sub(r'🎲[^\n]*', '', reply).strip()
    reply = _re.sub(r'\n{2,}', '\n', reply).strip()

    history.append({"role": "assistant", "content": reply})
    if len(history) > 20:
        _conversation_histories[character_name] = history[-20:]

    # Prepend passive and action results
    parts = []
    if passive_results:
        parts.append(format_passive_results(passive_results, character_name))
    if action_result:
        parts.append(action_result)
    parts.append(reply)

    print(f"[agent] Agentic response complete.")
    return "\n\n".join(parts)