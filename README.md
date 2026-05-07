# D&D AI Player Replicant

A local AI-powered desktop application that replicates D&D player behavior
using session logs, personality modeling, and retrieval-augmented generation.
All inference runs locally via Ollama — no external APIs.

---

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com/download) installed and running
- Models: `llama3`, `nomic-embed-text`

---

## Setup

```bash
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

Pull required Ollama models:
```bash
ollama pull llama3
ollama pull nomic-embed-text
```

---

## Running

```bash
python main.py
```

---

## Workflow

1. **Load Session Log** — import a `.txt` session log formatted as:
DM: You enter the tavern.
Aria: I scan the room for threats.

2. **Build Personality** — analyzes memories and creates a personality profile

3. **Load Character Sheet** — import a D&D Beyond PDF (optional)

4. **Send DM prompts** — type prompts and receive in-character AI responses

5. **Update Replicant** — ingest new session logs and rebuild the profile

6. **Export Session** — save the chat log as a new session log for re-ingestion

---

## Features

- RAG memory system (ChromaDB + Ollama embeddings)
- Personality profiling (play style, social approach, decision tendency)
- Character sheet integration (ability scores, skills, features)
- Automatic dice rolling with ability modifiers
- HP tracker with health-aware AI responses
- World lore manager with vector search injection
- Multi-character party system
- Conversation history (short-term context)
- Continuous learning via new session log ingestion

---

## Project Structure

dnd_replicant/
├── main.py                  # Entry point
├── requirements.txt
├── data/
│   ├── logs/                # Session log .txt files
│   ├── parsed/              # Parsed JSON outputs
│   └── lore/                # World lore entries
├── core/
│   ├── parser/
│   │   ├── log_parser.py    # Session log → JSON
│   │   ├── pdf_parser.py    # D&D Beyond PDF → JSON
│   │   └── session_exporter.py
│   ├── memory/
│   │   ├── memory_store.py  # ChromaDB RAG memory
│   │   ├── lore_store.py    # World lore vector store
│   │   └── updater.py       # Continuous learning pipeline
│   ├── personality/
│   │   └── personality_model.py
│   └── ai/
│       ├── decision_engine.py
│       ├── dice.py
│       ├── hp_tracker.py
│       └── session_manager.py
├── gui/
│   ├── app.py               # Main GUI
│   └── splash.py
└── models/
├── chroma_db/           # Vector store (auto-generated)
└── personality_profiles/

---

## Adding a New Character

1. Create session logs with their name as the speaker
2. Set the active character name in the top-right field
3. Load their logs, build personality, load sheet
4. Add them to the party panel

---

## License

MIT