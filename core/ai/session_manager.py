# core/ai/session_manager.py

import json
from pathlib import Path
from core.ai.decision_engine import generate_response, clear_history
from core.personality.personality_model import load_personality_profile
from core.ai.decision_engine import load_character_sheet

PARTY_FILE = Path("models/party.json")


def load_party() -> list[str]:
    """Loads the saved party list from disk."""
    if not PARTY_FILE.exists():
        return []
    try:
        return json.loads(PARTY_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_party(party: list[str]):
    """Saves the party list to disk."""
    PARTY_FILE.parent.mkdir(parents=True, exist_ok=True)
    PARTY_FILE.write_text(
        json.dumps(party, indent=2), encoding="utf-8")


def add_character(name: str) -> list[str]:
    """Adds a character to the party if not already present."""
    party = load_party()
    if name not in party:
        party.append(name)
        save_party(party)
        print(f"[session] Added '{name}' to party.")
    return party


def remove_character(name: str) -> list[str]:
    """Removes a character from the party."""
    party = load_party()
    if name in party:
        party.remove(name)
        save_party(party)
        print(f"[session] Removed '{name}' from party.")
    return party


def get_party_status() -> list[dict]:
    """
    Returns a status dict for each party member showing
    whether they have a profile and character sheet loaded.
    """
    party = load_party()
    status = []
    for name in party:
        profile = load_personality_profile(name)
        sheet = load_character_sheet(name)
        status.append({
            "name": name,
            "has_profile": bool(profile and "play_style" in profile),
            "has_sheet": bool(sheet),
            "play_style": profile.get("play_style", "—") if profile else "—",
            "class": sheet.get("class", "—") if sheet else "—",
        })
    return status


def generate_party_responses(dm_prompt: str) -> list[dict]:
    """
    Sends one DM prompt to ALL party members and collects
    each character's response.
    Returns a list of {name, response} dicts.
    """
    party = load_party()
    if not party:
        return []

    responses = []
    for name in party:
        print(f"\n[session] Generating response for party member: {name}")
        try:
            reply = generate_response(name, dm_prompt)
            responses.append({"name": name, "response": reply})
        except Exception as e:
            responses.append({"name": name, "response": f"[Error: {e}]"})

    return responses


def clear_all_histories():
    """Clears conversation history for every party member."""
    party = load_party()
    for name in party:
        clear_history(name)
    print(f"[session] Cleared histories for {len(party)} characters.")