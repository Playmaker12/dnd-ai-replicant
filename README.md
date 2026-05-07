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

```
dnd_ai_replicant/
├── main.py                          # Entry point
├── requirements.txt
├── dnd_replicant.spec               # PyInstaller build spec
├── README.md
│
├── data/
│   ├── logs/                        # Session log .txt files
│   ├── parsed/                      # Parsed JSON outputs
│   ├── lore/                        # World lore entries
│   └── pdfs/                        # D&D Beyond character sheet PDFs
│
├── core/
│   ├── startup.py                   # Startup checks
│   ├── parser/
│   │   ├── log_parser.py            # Session log → JSON
│   │   ├── pdf_parser.py            # D&D Beyond PDF → JSON
│   │   └── session_exporter.py      # Chat log → .txt
│   ├── memory/
│   │   ├── memory_store.py          # ChromaDB RAG memory
│   │   ├── lore_store.py            # World lore vector store
│   │   ├── relationship_tracker.py  # NPC relationship memory
│   │   └── updater.py               # Continuous learning pipeline
│   ├── personality/
│   │   └── personality_model.py     # LLM personality profiling
│   └── ai/
│       ├── decision_engine.py       # Core inference engine
│       ├── action_selector.py       # Agentic action selection
│       ├── combat_tracker.py        # Weapons + attack rolls
│       ├── dice.py                  # Dice rolling + modifiers
│       ├── hp_tracker.py            # HP tracking
│       ├── inventory_tracker.py     # Items + currency
│       ├── model_config.py          # Multi-model configuration
│       ├── passive_checks.py        # Passive perception/insight
│       ├── session_manager.py       # Multi-character party
│       └── spell_tracker.py         # Spell slots + known spells
│
├── gui/
│   ├── app.py                       # Main GUI application
│   ├── combat_tab.py                # Combat tracker tab
│   ├── inventory_tab.py             # Inventory & currency tab
│   ├── relationship_tab.py          # NPC relationships tab
│   ├── spell_tab.py                 # Spell tracker tab
│   └── splash.py                    # Startup handler
│
├── models/
│   ├── chroma_db/                   # Vector store (auto-generated)
│   ├── personality_profiles/        # Saved character profiles
│   ├── hp_tracker.json              # HP state
│   ├── spell_slots.json             # Spell slot state
│   ├── relationships.json           # NPC relationships
│   ├── party.json                   # Party member list
│   ├── model_config.json            # Model settings
│   └── subclass_config.json         # Character subclasses
│
├── tools/                           # Developer utilities
│   ├── clean_memories.py
│   ├── check_db.py
│   └── debug_pdf_blocks.py
│
└── hooks/
    └── hook-runtime.py              # PyInstaller runtime hook
```
---

## Adding a New Character

1. Create session logs with their name as the speaker
2. Set the active character name in the top-right field
3. Load their logs, build personality, load sheet
4. Add them to the party panel

---

## License

MIT