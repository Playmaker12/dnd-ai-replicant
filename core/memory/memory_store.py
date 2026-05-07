# core/memory/memory_store.py

import chromadb
import ollama
import json
from pathlib import Path
from datetime import datetime
from core.ai.model_config import get_embedding_model

# We use a persistent local ChromaDB stored on disk
CHROMA_PATH = "models/chroma_db"


def get_client():
    """Returns a persistent ChromaDB client."""
    return chromadb.PersistentClient(path=CHROMA_PATH)


def get_collection(character_name: str):
    """
    Returns (or creates) a ChromaDB collection for a specific character.
    Each character gets their own memory collection.
    """
    client = get_client()
    collection_name = f"character_{character_name.lower().replace(' ', '_')}"
    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}
    )
    return collection


def embed_text(text: str) -> list:
    """
    Generates an embedding vector for a given text using Ollama.
    Uses nomic-embed-text which you already have installed.
    """
    response = ollama.embeddings(
        model=get_embedding_model(),
        prompt=text
    )
    return response["embedding"]


def store_utterances(session: dict, character_name: str):
    """
    Takes a parsed session dict and stores all utterances
    from the specified character into their memory collection.
    """
    collection = get_collection(character_name)

    player_utterances = [
        u for u in session["utterances"]
        if u["speaker"].lower() == character_name.lower()
    ]

    if not player_utterances:
        print(f"[memory] No utterances found for '{character_name}' in this session.")
        return

    ids = []
    embeddings = []
    documents = []
    metadatas = []

    for i, utterance in enumerate(player_utterances):
        text = utterance["text"]

        # Skip junk dice roll lines that may appear in exported logs
        import re
        if any(marker in text for marker in [
            "🎲", "Rolled:", "Total:", "rolls 1D20", "rolls 2D6",
            "NATURAL 20", "NATURAL 1"
        ]):
            print(f"[memory] Skipping dice artifact: '{text[:50]}'")
            continue
        uid = f"{session['source_file']}_{i}_{datetime.now().strftime('%H%M%S%f')}"

        print(f"[memory] Embedding: '{text[:60]}...' " if len(text) > 60 else f"[memory] Embedding: '{text}'")

        embedding = embed_text(text)

        ids.append(uid)
        embeddings.append(embedding)
        documents.append(text)
        metadatas.append({
            "speaker": utterance["speaker"],
            "source_file": session["source_file"],
            "parsed_at": session["parsed_at"]
        })

    collection.add(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas
    )

    print(f"[memory] Stored {len(ids)} utterances for '{character_name}'.")


def retrieve_relevant_memories(character_name: str, query: str, top_k: int = 5) -> list:
    """
    Given a situation/query, retrieves the most relevant past
    utterances from the character's memory collection.
    Returns empty list if no memories exist yet.
    """
    collection = get_collection(character_name)
    count = collection.count()

    if count == 0:
        return []

    query_embedding = embed_text(query)
    n = min(top_k, count)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n
    )

    memories = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0]
    ):
        memories.append({
            "text": doc,
            "source": meta.get("source_file", "unknown"),
            "relevance_score": round(1 - dist, 4)
        })

    return memories