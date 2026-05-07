# core/memory/updater.py

from pathlib import Path
from core.parser.log_parser import parse_session_log, save_parsed_session
from core.memory.memory_store import store_utterances, get_collection
from core.personality.personality_model import (
    build_personality_profile,
    save_personality_profile
)


LOGS_DIR = Path("data/logs")
PARSED_DIR = Path("data/parsed")


def get_already_parsed_files() -> set:
    """
    Returns the set of source filenames already stored in ChromaDB
    for any character, by scanning parsed JSON files.
    """
    parsed = set()
    for json_file in PARSED_DIR.glob("*.json"):
        import json
        try:
            data = json.loads(json_file.read_text(encoding="utf-8"))
            source = data.get("source_file")
            if source:
                parsed.add(source)
        except Exception:
            continue
    return parsed


def ingest_new_logs(character_name: str) -> int:
    """
    Scans data/logs/ for any .txt files not yet parsed.
    Parses and stores memories for each new file.
    Returns the count of newly ingested logs.
    """
    already_parsed = get_already_parsed_files()
    log_files = list(LOGS_DIR.glob("*.txt"))
    new_count = 0

    print(f"[updater] Found {len(log_files)} log file(s) in {LOGS_DIR}")
    print(f"[updater] Already parsed: {already_parsed}")

    for log_path in log_files:
        if log_path.name in already_parsed:
            print(f"[updater] Skipping (already parsed): {log_path.name}")
            continue

        print(f"[updater] Ingesting new log: {log_path.name}")
        try:
            session = parse_session_log(str(log_path))
            save_parsed_session(session)
            store_utterances(session, character_name)
            new_count += 1
        except Exception as e:
            print(f"[updater] Error processing {log_path.name}: {e}")

    return new_count


def full_update(character_name: str) -> dict:
    """
    Full pipeline:
    1. Ingest any new session logs
    2. Rebuild personality profile from all memories
    3. Save updated profile

    Returns a summary dict.
    """
    print(f"\n[updater] Starting full update for '{character_name}'...")

    new_logs = ingest_new_logs(character_name)

    collection = get_collection(character_name)
    total_memories = collection.count()

    print(f"[updater] Total memories in store: {total_memories}")
    print(f"[updater] Rebuilding personality profile...")

    profile = build_personality_profile(character_name)
    if profile:
        save_personality_profile(profile)

    summary = {
        "character": character_name,
        "new_logs_ingested": new_logs,
        "total_memories": total_memories,
        "profile_updated": bool(profile)
    }

    print(f"[updater] Update complete: {summary}")
    return summary