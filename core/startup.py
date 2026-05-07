# core/startup.py

import sys
from pathlib import Path


REQUIRED_DIRS = [
    "data/pdfs",
    "data/logs",
    "data/parsed",
    "data/lore",
    "models/chroma_db",
    "models/personality_profiles",
]


def ensure_directories():
    """Creates all required directories if they don't exist."""
    for d in REQUIRED_DIRS:
        Path(d).mkdir(parents=True, exist_ok=True)


def check_ollama() -> bool:
    """Verifies Ollama is reachable."""
    try:
        import ollama
        models = ollama.list()
        return True
    except Exception:
        return False


def check_required_models() -> dict:
    """
    Checks that required Ollama models are available.
    Returns {model_name: bool}
    """
    required = ["llama3", "nomic-embed-text"]
    status = {}
    try:
        import ollama
        response = ollama.list()
        # Handle both dict and object style responses
        models_data = response.get("models", []) if isinstance(response, dict) else response.models
        available = []
        for m in models_data:
            name = m.get("name", "") if isinstance(m, dict) else m.model
            available.append(name.lower())

        for model in required:
            # Match if any available model starts with the required name
            status[model] = any(
                a.startswith(model.lower()) for a in available
            )
    except Exception as e:
        print(f"[startup] Model check error: {e}")
        for model in required:
            status[model] = False
    return status


def run_startup_checks() -> list[str]:
    """
    Runs all startup checks.
    Returns a list of warning strings (empty = all good).
    """
    warnings = []

    ensure_directories()

    if not check_ollama():
        warnings.append(
            "⚠️  Ollama is not running. Start it with: ollama serve")

    model_status = check_required_models()
    for model, available in model_status.items():
        if not available:
            warnings.append(
                f"⚠️  Model '{model}' not found. Run: ollama pull {model}")

    return warnings