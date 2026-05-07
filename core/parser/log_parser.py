# core/parser/log_parser.py

import re
import json
from pathlib import Path
from datetime import datetime


def parse_session_log(filepath: str) -> dict:
    """
    Parses a D&D session log file into structured JSON.

    Expected log format:
        DM: You enter a dark tavern...
        Aria: I scan the room for threats.
        DM: Roll Perception.
        Aria: I rolled a 17.

    Returns a dict with session metadata and a list of utterances.
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Log file not found: {filepath}")

    raw_text = path.read_text(encoding="utf-8")
    lines = raw_text.splitlines()

    utterances = []
    current_speaker = None
    current_text = []

    for line in lines:
        line = line.strip()
        if not line:
            continue

        # Match lines like "DM: ..." or "Aria: ..."
        match = re.match(r"^([A-Za-z][A-Za-z0-9_ ]{0,30}):\s+(.+)$", line)
        if match:
            # Save previous speaker block
            if current_speaker and current_text:
                utterances.append({
                    "speaker": current_speaker,
                    "role": _infer_role(current_speaker),
                    "text": " ".join(current_text)
                })
            current_speaker = match.group(1).strip()
            current_text = [match.group(2).strip()]
        else:
            # Continuation of previous speaker's text
            if current_speaker:
                current_text.append(line)

    # Save final block
    if current_speaker and current_text:
        utterances.append({
            "speaker": current_speaker,
            "role": _infer_role(current_speaker),
            "text": " ".join(current_text)
        })

    session = {
        "source_file": path.name,
        "parsed_at": datetime.now().isoformat(),
        "total_utterances": len(utterances),
        "speakers": _get_speakers(utterances),
        "utterances": utterances
    }

    return session


def _infer_role(speaker: str) -> str:
    """Marks 'DM' as dungeon master, everything else as player."""
    if speaker.strip().upper() == "DM":
        return "dm"
    return "player"


def _get_speakers(utterances: list) -> list:
    """Returns a sorted unique list of all speakers."""
    return sorted(set(u["speaker"] for u in utterances))


def save_parsed_session(session: dict, output_dir: str = "data/parsed") -> str:
    """Saves the parsed session dict to a JSON file."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    filename = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    full_path = out_path / filename

    with open(full_path, "w", encoding="utf-8") as f:
        json.dump(session, f, indent=2)

    print(f"[log_parser] Saved parsed session to: {full_path}")
    return str(full_path)