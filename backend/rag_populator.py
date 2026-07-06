"""
RAG Populator — Automated Web Research → Database Pipeline

Usage:
    # Populate RAG data for a single city:
    python rag_populator.py "Shah Alam"

    # Populate RAG data for multiple cities:
    python rag_populator.py "Shah Alam" "Cyberjaya" "Johor Bahru"

    # Populate all default cities:
    python rag_populator.py --all

This script uses Gemini with Google Search grounding to find real
news articles, government reports, and commuter complaints about
transport issues in Malaysian cities, then generates embeddings
and inserts them directly into the city_problems_rag PostgreSQL table.
"""

import os
import sys
import json
import logging
import argparse
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from google import genai
from google.genai import types

# ─── Setup ────────────────────────────────────────────────────────────────────

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# Database
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql+psycopg2://postgres:password@localhost:5432/transport_ai2"
    logger.warning("DATABASE_URL not set — falling back to local dev database.")

engine = create_engine(DATABASE_URL)

# Gemini client (lazy init)
_client = None

def _get_client():
    global _client
    if _client is None:
        _client = genai.Client()
    return _client


# ─── Default Cities ──────────────────────────────────────────────────────────

DEFAULT_CITIES = [
    "Kuala Lumpur",
    "Shah Alam",
    "Petaling Jaya",
    "Johor Bahru",
    "George Town",
    "Ipoh",
    "Cyberjaya",
    "Putrajaya",
    "Seri Kembangan",
    "Sungai Buloh",
    "Sungai Besi",
    "Bukit Jalil",
]


# ─── Step 1: Research via Gemini + Google Search ─────────────────────────────

RESEARCH_PROMPT = """You are a Malaysian transport infrastructure research assistant.

Your task is to search the web and find REAL, VERIFIABLE information about public transport issues in {city}, Malaysia.

Find 8-12 distinct pieces of information across these categories:
- NEWS: Recent news articles about transport problems, delays, new projects, or complaints
- REPORTS: Government reports, policy documents, or studies about transit in the area
- COMPLAINTS: Real commuter complaints, social media posts, or forum discussions about transit issues

CRITICAL RULES:
- Every snippet MUST be about {city} specifically, NOT about Malaysia in general.
- Every snippet MUST relate to PUBLIC TRANSPORT (buses, trains, LRT, MRT, BRT, pedestrian access to stations, etc.)
- Use REAL facts, statistics, and quotes from the search results. Do NOT invent data.
- Include the actual source URL when available.
- published_at should be the actual publication date if known, or your best estimate (YYYY-MM-DD format).

Return ONLY a JSON array (no markdown, no explanation):
[
  {{
    "title": "Concise descriptive title",
    "snippet": "2-4 sentence factual summary with specific details, numbers, and locations",
    "type": "news",
    "url": "https://actual-source-url.com/article",
    "published_at": "2024-06-15"
  }},
  {{
    "title": "...",
    "snippet": "...",
    "type": "complaint",
    "url": "...",
    "published_at": "..."
  }}
]

Valid type values: "news", "report", "complaint"
Return ONLY the JSON array."""


def research_city(city: str) -> list[dict]:
    """
    Use Gemini with Google Search grounding to find real transport data
    about a Malaysian city.
    """
    client = _get_client()
    prompt = RESEARCH_PROMPT.format(city=city)

    logger.info(f"🔍 Researching transport issues in {city} via Gemini + Google Search...")

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
            ),
        )

        raw_text = response.text.strip()

        # Strip markdown fences if Gemini wraps the JSON (e.g. ```json ... ```)
        if raw_text.startswith("```"):
            raw_text = raw_text.split("```")[1]
            if raw_text.startswith("json"):
                raw_text = raw_text[4:]
            raw_text = raw_text.strip()

        # Parse the JSON response
        articles = json.loads(raw_text)

        if not isinstance(articles, list):
            logger.error(f"Expected JSON array, got {type(articles)}")
            return []

        # Validate and clean each article
        valid_articles = []
        for article in articles:
            if not isinstance(article, dict):
                continue
            if not article.get("snippet"):
                continue

            # Normalize the type field
            art_type = (article.get("type") or "report").lower()
            if art_type not in ("news", "report", "complaint"):
                art_type = "report"

            valid_articles.append({
                "title": article.get("title", "Untitled"),
                "snippet": article["snippet"],
                "type": art_type,
                "url": article.get("url", ""),
                "published_at": article.get("published_at", "2024-01-01"),
            })

        logger.info(f"✅ Found {len(valid_articles)} articles for {city}")
        return valid_articles

    except json.JSONDecodeError as e:
        logger.error(f"❌ Failed to parse Gemini response as JSON: {e}")
        logger.debug(f"Raw response: {raw_text[:500]}")
        return []
    except Exception as e:
        logger.error(f"❌ Gemini research failed for {city}: {e}")
        return []


# ─── Step 2: Generate Embeddings ─────────────────────────────────────────────

def get_embedding(text_to_embed: str) -> list[float] | None:
    """Generate an embedding using the same model as load_vector_data.py."""
    try:
        client = _get_client()
        response = client.models.embed_content(
            model="gemini-embedding-2",
            contents=text_to_embed,
        )
        return response.embeddings[0].values
    except Exception as e:
        logger.error(f"❌ Embedding generation failed: {e}")
        return None


# ─── Step 3: Insert into Database ────────────────────────────────────────────

def populate_city_rag(city: str) -> dict:
    """
    Full pipeline: Research → Embed → Insert into city_problems_rag.
    Returns a summary of what was inserted.
    """
    # Normalize city name for DB storage (lowercase with underscores)
    city_key = city.strip().lower().replace(" ", "_")
    city_display = city.strip().title()

    # 1. Research
    articles = research_city(city_display)
    if not articles:
        logger.warning(f"⚠️  No articles found for {city_display}. Skipping.")
        return {"city": city_display, "inserted": 0, "skipped": 0, "errors": 0}

    # 2. Check existing data for deduplication
    existing_titles = set()
    try:
        with engine.connect() as conn:
            result = conn.execute(
                text("SELECT title FROM city_problems_rag WHERE LOWER(city) = LOWER(:city)"),
                {"city": city_key},
            )
            existing_titles = {row.title.lower() for row in result if row.title}
    except Exception as e:
        logger.warning(f"⚠️  Could not check existing data: {e}")

    # 3. Embed and insert
    inserted = 0
    skipped = 0
    errors = 0

    with engine.connect() as conn:
        for i, article in enumerate(articles):
            title = article["title"]

            # Dedup check
            if title.lower() in existing_titles:
                logger.info(f"⏩ [{i+1}/{len(articles)}] Skipping duplicate: {title[:40]}...")
                skipped += 1
                continue

            # Generate embedding
            text_to_embed = f"{title}\n{article['snippet']}"
            logger.info(f"🔄 [{i+1}/{len(articles)}] Embedding: {title[:40]}...")
            vector = get_embedding(text_to_embed)

            if vector is None:
                errors += 1
                continue

            # Insert
            try:
                conn.execute(
                    text("""
                        INSERT INTO city_problems_rag (city, source_type, title, content, embedding)
                        VALUES (:city, :source_type, :title, :content, :vector)
                    """),
                    {
                        "city": city_key,
                        "source_type": article["type"],
                        "title": title,
                        "content": article["snippet"],
                        "vector": vector,
                    },
                )
                inserted += 1
                logger.info(f"✅ Inserted: {title[:40]}...")
            except Exception as e:
                logger.error(f"❌ Insert failed for '{title[:30]}': {e}")
                errors += 1

        conn.execute(text("COMMIT;"))

    summary = {
        "city": city_display,
        "city_key": city_key,
        "inserted": inserted,
        "skipped": skipped,
        "errors": errors,
        "total_researched": len(articles),
    }

    logger.info(
        f"\n📊 Summary for {city_display}: "
        f"{inserted} inserted, {skipped} skipped (duplicates), {errors} errors"
    )
    return summary


# ─── CLI Entry Point ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Populate the city_problems_rag table with real web research data."
    )
    parser.add_argument(
        "cities",
        nargs="*",
        help='City names to research (e.g., "Shah Alam" "Cyberjaya")',
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Populate all default cities",
    )

    args = parser.parse_args()

    if args.all:
        cities = DEFAULT_CITIES
    elif args.cities:
        cities = args.cities
    else:
        parser.print_help()
        print("\nExamples:")
        print('  python rag_populator.py "Shah Alam"')
        print('  python rag_populator.py "Shah Alam" "Cyberjaya" "Johor Bahru"')
        print("  python rag_populator.py --all")
        sys.exit(1)

    print(f"\n{'='*60}")
    print(f"  RAG Populator — {len(cities)} city(ies) to process")
    print(f"{'='*60}\n")

    all_summaries = []
    for city in cities:
        print(f"\n{'─'*60}")
        print(f"  Processing: {city}")
        print(f"{'─'*60}")
        summary = populate_city_rag(city)
        all_summaries.append(summary)

    # Final report
    print(f"\n{'='*60}")
    print("  FINAL REPORT")
    print(f"{'='*60}")
    total_inserted = 0
    total_skipped = 0
    total_errors = 0
    for s in all_summaries:
        status = "✅" if s["inserted"] > 0 else "⚠️"
        print(f"  {status} {s['city']}: {s['inserted']} inserted, {s['skipped']} skipped, {s['errors']} errors")
        total_inserted += s["inserted"]
        total_skipped += s["skipped"]
        total_errors += s["errors"]

    print(f"\n  TOTAL: {total_inserted} inserted, {total_skipped} skipped, {total_errors} errors")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
