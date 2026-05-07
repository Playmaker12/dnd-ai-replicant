# core/parser/session_exporter.py

import re
from pathlib import Path
from datetime import datetime


def _clean_dice_lines(text: str) -> str:
    """
    Removes dice roll output lines from exported text.
    These are artifacts of the GUI display, not natural dialogue.
    """
    lines = text.splitlines()
    clean = []
    for line in lines:
        # Skip dice roll lines
        if line.strip().startswith("🎲"):
            continue
        if re.match(r"^\s*Rolled:", line):
            continue
        if re.match(r"^\s*Total:", line):
            continue
        if re.match(r"^\s*⭐", line):
            continue
        if re.match(r"^\s*💀", line):
            continue
        clean.append(line)
    return "\n".join(clean)


def export_chat_log(chat_content: str, output_dir: str = "data/logs") -> str:
    """
    Saves the raw chat box content to a timestamped .txt file
    in the session logs folder, compatible with log_parser format.
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"exported_session_{timestamp}.txt"
    full_path = out_path / filename

    # Strip dice lines before processing
    chat_content = _clean_dice_lines(chat_content)

    lines = chat_content.splitlines()
    clean_lines = []
    current_speaker = None
    buffer = []

    for line in lines:
        line = line.strip()

        # Skip system messages and empty lines
        if line.startswith("[system]") or not line:
            if current_speaker and buffer:
                clean_lines.append(
                    f"{current_speaker}: {' '.join(buffer)}")
                current_speaker = None
                buffer = []
            continue

        # Detect speaker header lines (e.g. "DM:" or "Aria:")
        if line.endswith(":") and len(line.split()) == 1:
            if current_speaker and buffer:
                clean_lines.append(
                    f"{current_speaker}: {' '.join(buffer)}")
                buffer = []
            current_speaker = line.rstrip(":")
            continue

        # Accumulate dialogue lines
        if current_speaker:
            buffer.append(line)

    # Flush final buffer
    if current_speaker and buffer:
        clean_lines.append(f"{current_speaker}: {' '.join(buffer)}")

    output_text = "\n".join(clean_lines)

    with open(full_path, "w", encoding="utf-8") as f:
        f.write(output_text)

    print(f"[exporter] Session exported to: {full_path}")
    return str(full_path)