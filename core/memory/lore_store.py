# core/memory/lore_store.py

import json
from pathlib import Path
from datetime import datetime
from core.memory.memory_store import embed_text, get_client

LORE_DIR = Path("data/lore")
LORE_COLLECTION = "world_lore"


def get_lore_collection():
    """Returns the shared world lore ChromaDB collection."""
    client = get_client()
    return client.get_or_create_collection(
        name=LORE_COLLECTION,
        metadata={"hnsw:space": "cosine"}
    )


def add_lore_entry(title: str, content: str, category: str = "general") -> str:
    """
    Adds a lore entry to the vector store.
    Categories: general, npc, location, faction, item, history
    """
    collection = get_lore_collection()

    uid = f"lore_{datetime.now().strftime('%Y%m%d_%H%M%S%f')}"
    embedding = embed_text(f"{title}: {content}")

    collection.add(
        ids=[uid],
        embeddings=[embedding],
        documents=[f"{title}: {content}"],
        metadatas=[{
            "title": title,
            "category": category,
            "created_at": datetime.now().isoformat()
        }]
    )

    # Also save to disk for browsing
    LORE_DIR.mkdir(parents=True, exist_ok=True)
    lore_file = LORE_DIR / "lore_entries.json"

    entries = []
    if lore_file.exists():
        try:
            entries = json.loads(lore_file.read_text(encoding="utf-8"))
        except Exception:
            entries = []

    entries.append({
        "id": uid,
        "title": title,
        "content": content,
        "category": category,
        "created_at": datetime.now().isoformat()
    })

    lore_file.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    print(f"[lore] Added entry: '{title}' [{category}]")
    return uid


def retrieve_relevant_lore(query: str, top_k: int = 3) -> list[dict]:
    """
    Retrieves lore entries relevant to a query using vector search.
    """
    collection = get_lore_collection()
    if collection.count() == 0:
        return []

    query_embedding = embed_text(query)
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, collection.count())
    )

    lore = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0]
    ):
        lore.append({
            "title": meta.get("title", "Unknown"),
            "category": meta.get("category", "general"),
            "content": doc,
            "relevance": round(1 - dist, 4)
        })

    return lore


def get_all_lore_entries() -> list[dict]:
    """Returns all lore entries from disk."""
    lore_file = LORE_DIR / "lore_entries.json"
    if not lore_file.exists():
        return []
    try:
        return json.loads(lore_file.read_text(encoding="utf-8"))
    except Exception:
        return []


def delete_lore_entry(uid: str):
    """Removes a lore entry by ID from both ChromaDB and disk."""
    collection = get_lore_collection()
    try:
        collection.delete(ids=[uid])
    except Exception:
        pass

    lore_file = LORE_DIR / "lore_entries.json"
    if lore_file.exists():
        try:
            entries = json.loads(lore_file.read_text(encoding="utf-8"))
            entries = [e for e in entries if e.get("id") != uid]
            lore_file.write_text(json.dumps(entries, indent=2), encoding="utf-8")
        except Exception:
            pass
    print(f"[lore] Deleted entry: {uid}")