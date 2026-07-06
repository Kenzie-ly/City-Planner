import uuid
import hashlib
import logging
from sqlalchemy import text
from google import genai

from db.database import engine

logger = logging.getLogger(__name__)

# ─── Gemini Embedding Client (Lazy Singleton) ────────────────────────────────

_genai_client = None


def _get_genai_client():
    global _genai_client
    if _genai_client is None:
        _genai_client = genai.Client()
    return _genai_client


def _get_query_embedding(query_text: str) -> list[float] | None:
    """Generate an embedding vector for the query text using Gemini."""
    try:
        client = _get_genai_client()
        response = client.models.embed_content(
            model='gemini-embedding-2',
            contents=query_text,
        )
        return response.embeddings[0].values
    except Exception as e:
        logger.error(f"[RAG-DB] Error generating query embedding: {e}")
        return None


# ─── Public API ───────────────────────────────────────────────────────────────

def search_rag_chunks_by_area_and_challenge(
    area_id: str,
    challenge_type: str | None = None,
    limit: int = 5
) -> list[dict]:
    """
    Retrieve RAG document chunks from the PostgreSQL database using
    pgvector cosine-distance similarity search on city_problems_rag.

    This replaces the old local-filesystem RagService approach.
    """
    clean_city = area_id.replace("_", " ").title()

    # Build candidate city name variants for matching
    # (the DB stores city names as they were derived from filenames,
    #  e.g. "shah_alam", "george_town", "johor_bahru")
    city_variants = [
        area_id,                            # e.g. "shah_alam"
        area_id.replace("_", " "),          # e.g. "shah alam"
        clean_city,                         # e.g. "Shah Alam"
        clean_city.lower(),                 # e.g. "shah alam"
    ]

    # Handle common aliases
    if "george" in area_id and "town" in area_id:
        city_variants.extend(["georgetown", "George Town", "Georgetown", "penang", "Penang"])
    elif "johor" in area_id and "bahru" in area_id:
        city_variants.extend(["jb", "JB", "johor", "Johor"])

    # Deduplicate while preserving order
    seen = set()
    unique_variants = []
    for v in city_variants:
        v_lower = v.lower()
        if v_lower not in seen:
            seen.add(v_lower)
            unique_variants.append(v)

    # Generate query embedding
    query_text = f"transport issues in {clean_city}"
    query_embedding = _get_query_embedding(query_text)

    if query_embedding is None:
        logger.warning("[RAG-DB] Could not generate embedding for query. Returning empty.")
        return []

    # Format the embedding as a pgvector literal string: "[0.1,0.2,...]"
    embedding_str = "[" + ",".join(str(v) for v in query_embedding) + "]"

    # Query the database, trying each city variant until we get results
    rows = []
    try:
        with engine.connect() as conn:
            for variant in unique_variants:
                result = conn.execute(
                    text("""
                        SELECT id, city, source_type, title, content,
                               embedding <=> CAST(:query_embedding AS vector) AS distance
                        FROM city_problems_rag
                        WHERE LOWER(city) = LOWER(:city)
                        ORDER BY embedding <=> CAST(:query_embedding AS vector)
                        LIMIT :lim
                    """),
                    {
                        "query_embedding": embedding_str,
                        "city": variant,
                        "lim": limit,
                    }
                )
                rows = result.fetchall()
                if rows:
                    logger.info(f"[RAG-DB] Found {len(rows)} chunks for city variant '{variant}'.")
                    break

            if not rows:
                logger.info(f"[RAG-DB] No RAG data found for any variant of '{area_id}'.")

    except Exception as e:
        logger.error(f"[RAG-DB] Database query failed for '{area_id}': {e}")
        return []

    # Map database rows to the standard output schema expected by the
    # EvidencePackBuilder and downstream agents.
    mapped_rows = []
    for row in rows:
        # Normalize source_type to the categories the agents expect
        orig_type = (row.source_type or "report").lower()
        if "news" in orig_type:
            db_type = "news"
        elif "complaint" in orig_type or "issue" in orig_type or "public" in orig_type:
            db_type = "complaint"
        elif "planning" in orig_type or "report" in orig_type or "government" in orig_type:
            db_type = "report"
        else:
            db_type = "report"

        # Generate deterministic UUIDs (same logic as the old retrieval_service)
        content = row.content or ""
        text_hash = hashlib.md5(content.encode()).hexdigest()
        c_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"chunk_{text_hash}"))
        d_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"doc_{row.city or 'unknown'}_{row.id}"))

        mapped_rows.append({
            "chunk_id": c_id,
            "doc_id": d_id,
            "title": row.title or "Unknown Report",
            "source_type": db_type,
            "source_url": "",
            "publisher": "Cloud SQL Knowledge Base",
            "published_date": "2024-01-01",
            "chunk_text": content,
            "area_tags": [area_id],
            "challenge_type_tags": [challenge_type] if challenge_type else [],
        })

    return mapped_rows
