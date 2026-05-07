# core/ai/model_config.py

import json
from pathlib import Path

CONFIG_FILE = Path("models/model_config.json")

DEFAULTS = {
    "narrative_model":  "llama3",
    "decision_model":   "llama3.2:3b",
    "embedding_model":  "nomic-embed-text",
    "narrative_temp":   0.8,
    "decision_temp":    0.3,
}


def load_config() -> dict:
    if not CONFIG_FILE.exists():
        save_config(DEFAULTS.copy())
        return DEFAULTS.copy()
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        return DEFAULTS.copy()


def save_config(config: dict):
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(config, indent=2), encoding="utf-8")


def get_narrative_model() -> str:
    return load_config().get("narrative_model", DEFAULTS["narrative_model"])


def get_decision_model() -> str:
    return load_config().get("decision_model", DEFAULTS["decision_model"])


def get_embedding_model() -> str:
    return load_config().get("embedding_model", DEFAULTS["embedding_model"])


def set_model(role: str, model_name: str):
    """role: 'narrative', 'decision', or 'embedding'"""
    config = load_config()
    config[f"{role}_model"] = model_name
    save_config(config)
    print(f"[model_config] {role} model set to: {model_name}")


def get_available_models() -> list[str]:
    """Returns list of locally available Ollama models."""
    try:
        import ollama
        response = ollama.list()
        models_data = (response.get("models", [])
                       if isinstance(response, dict)
                       else response.models)
        return [
            m.get("name", "") if isinstance(m, dict) else m.model
            for m in models_data
        ]
    except Exception:
        return []