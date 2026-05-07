# core/personality/personality_model.py

import json
import re
import ollama
from pathlib import Path
from core.memory.memory_store import retrieve_relevant_memories, get_collection
from core.ai.model_config import get_narrative_model

PROFILES_DIR = Path("models/personality_profiles")


def get_all_memories(character_name: str) -> list[str]:
    """Fetches every stored utterance for a character from ChromaDB."""
    collection = get_collection(character_name)
    count = collection.count()
    if count == 0:
        return []

    results = collection.get(include=["documents"])
    return results["documents"]


def _parse_json_response(raw: str) -> dict:
    """
    Robustly extracts a JSON object from a raw LLM response.
    Handles code fences, leading text, and whitespace.
    """
    # Remove markdown code fences
    cleaned = re.sub(r"```(?:json)?", "", raw).strip()

    # Try direct parse first
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Find first complete {...} block
    match = re.search(r'\{.*\}', cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    return None


def build_personality_profile(character_name: str) -> dict:
    """
    Uses Ollama to analyze all stored utterances and produce
    a structured personality profile for the character.
    """
    utterances = get_all_memories(character_name)

    if not utterances:
        print(f"[personality] No memories found for '{character_name}'.")
        return {}

    utterance_block = "\n".join(f"- {u}" for u in utterances)

    prompt = f"""You are analyzing the behavior of a Dungeons & Dragons player character named {character_name}.

Below are things this character has said and done during sessions:

{utterance_block}

Based only on this evidence, write a structured personality profile in JSON format with these exact keys:
- "character_name": string
- "play_style": one of ["aggressive", "diplomatic", "cautious", "chaotic", "strategic"]
- "social_approach": one of ["charming", "intimidating", "deceptive", "honest", "withdrawn"]
- "decision_tendency": one of ["impulsive", "calculated", "reactive", "collaborative"]
- "key_traits": list of 3 to 5 short trait strings
- "summary": 2 sentence description of how this character behaves

Respond ONLY with valid JSON. No explanation, no markdown, no code fences."""

    print(f"[personality] Analyzing {len(utterances)} utterances for '{character_name}'...")

    response = ollama.chat(
        model=get_narrative_model(),
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response["message"]["content"].strip()
    print(f"[personality] Raw response preview: {raw[:80]}")

    profile = _parse_json_response(raw)

    if profile is None:
        print("[personality] Warning: could not parse JSON. Saving raw response.")
        profile = {"character_name": character_name, "raw_response": raw}
    else:
        print("[personality] JSON parsed successfully.")
        profile["character_name"] = character_name

    return profile


def save_personality_profile(profile: dict) -> str:
    """Saves the personality profile to disk as JSON."""
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    name = profile.get("character_name", "unknown").lower().replace(" ", "_")
    path = PROFILES_DIR / f"{name}_profile.json"

    with open(path, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)

    print(f"[personality] Profile saved to: {path}")
    return str(path)


def load_personality_profile(character_name: str) -> dict:
    """Loads a saved personality profile from disk."""
    name = character_name.lower().replace(" ", "_")
    path = PROFILES_DIR / f"{name}_profile.json"

    if not path.exists():
        pass  # silently return empty dict if no profile exists
        return {}

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)