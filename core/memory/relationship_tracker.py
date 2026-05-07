# core/memory/relationship_tracker.py

import json
from pathlib import Path
from datetime import datetime

RELATIONSHIPS_FILE = Path("models/relationships.json")


def _load_relationships() -> dict:
    if not RELATIONSHIPS_FILE.exists():
        return {}
    try:
        return json.loads(RELATIONSHIPS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_relationships(data: dict):
    RELATIONSHIPS_FILE.parent.mkdir(parents=True, exist_ok=True)
    RELATIONSHIPS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def get_character_relationships(character_name: str) -> list[dict]:
    data = _load_relationships()
    return data.get(character_name.lower(), [])


def add_relationship(
    character_name: str,
    npc_name: str,
    disposition: str,
    notes: str = "",
    first_met: str = ""
) -> dict:
    data = _load_relationships()
    key  = character_name.lower()

    if key not in data:
        data[key] = []

    for rel in data[key]:
        if rel["npc_name"].lower() == npc_name.lower():
            rel["disposition"] = disposition
            rel["notes"]       = notes or rel.get("notes", "")
            rel["updated_at"]  = datetime.now().isoformat()
            _save_relationships(data)
            print(f"[relationships] Updated {character_name} → {npc_name}: {disposition}")
            return rel

    rel = {
        "npc_name":    npc_name,
        "disposition": disposition,
        "notes":       notes,
        "first_met":   first_met or datetime.now().strftime("%Y-%m-%d"),
        "created_at":  datetime.now().isoformat(),
        "updated_at":  datetime.now().isoformat()
    }
    data[key].append(rel)
    _save_relationships(data)
    print(f"[relationships] Added {character_name} → {npc_name}: {disposition}")
    return rel


def remove_relationship(character_name: str, npc_name: str):
    data = _load_relationships()
    key  = character_name.lower()
    if key not in data:
        return
    data[key] = [
        r for r in data[key]
        if r["npc_name"].lower() != npc_name.lower()
    ]
    _save_relationships(data)


def detect_npc_mentions(character_name: str, dm_prompt: str) -> list[dict]:
    relationships = get_character_relationships(character_name)
    prompt_lower  = dm_prompt.lower()
    mentioned     = []

    for rel in relationships:
        npc_lower  = rel["npc_name"].lower()
        first_name = npc_lower.split()[0]
        if npc_lower in prompt_lower or first_name in prompt_lower:
            mentioned.append(rel)

    return mentioned


def get_relationship_context(character_name: str, dm_prompt: str) -> str:
    mentioned = detect_npc_mentions(character_name, dm_prompt)
    if not mentioned:
        return ""

    lines = [f"{character_name}'s relationships with mentioned NPCs:"]
    for rel in mentioned:
        disposition_desc = {
            "trusted_ally":      "fully trusted ally",
            "friendly":          "friendly acquaintance",
            "neutral":           "neutral — no strong feelings",
            "suspicious":        "suspicious of them",
            "distrustful":       "distrusts them",
            "hostile":           "openly hostile",
            "feared":            "fears them",
            "indebted_to":       "owes them a debt",
            "owes_favor":        "they owe a favor to this character",
            "romantic_interest": "has romantic feelings for them",
            "mentor":            "sees them as a mentor",
            "rival":             "considers them a rival",
        }.get(rel["disposition"], rel["disposition"])

        line = f"  - {rel['npc_name']}: {disposition_desc}"
        if rel.get("notes"):
            line += f" ({rel['notes']})"
        lines.append(line)

    lines.append(
        "Let these relationships naturally influence tone and decisions.")
    return "\n".join(lines)


def get_all_npcs(character_name: str) -> list[str]:
    return [r["npc_name"]
            for r in get_character_relationships(character_name)]