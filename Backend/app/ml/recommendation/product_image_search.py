
import json
import hashlib
import logging
import os
import re
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock, Semaphore
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.core.database import SessionLocal
from app.models.image_search_cache import ImageSearchCache


BACKEND_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BACKEND_DIR / ".env")

SERPAPI_URL = "https://serpapi.com/search.json"
MAX_RESULTS = 10
CACHE_TTL = timedelta(days=30)
EMPTY_CACHE_TTL = timedelta(hours=1)
SERPAPI_TIMEOUT_SECONDS = 25
MAX_CONCURRENT_SEARCHES = 2
LOGGER = logging.getLogger("enstyra.product_images")
_query_lock_registry_lock = Lock()
_query_locks = {}
_search_semaphore = Semaphore(MAX_CONCURRENT_SEARCHES)


def build_search_query(item):
    gender = item.get("gender")
    if gender == "male":
        audience = "men's menswear"
    elif gender == "female":
        audience = "women's womenswear"
    else:
        audience = "unisex"

    parts = [
        item.get("name"),
        item.get("style"),
        audience,
        item.get("color"),
        item.get("category"),
        item.get("pattern"),
        item.get("season"),
        item.get("occasion"),
        item.get("description"),
    ]

    words = []
    for part in parts:
        if part:
            value = str(part).strip()
            if value and value.lower() not in [w.lower() for w in words]:
                words.append(value)

    if not words:
        return ""

    query = " ".join(words) + " clothing fashion product"
    return re.sub(r"\s+", " ", query).strip().lower()


def _cache_key(query):
    normalized = re.sub(r"\s+", " ", str(query or "").strip().lower())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


@contextmanager
def _lock_query(query):
    with _query_lock_registry_lock:
        entry = _query_locks.get(query)
        if entry is None:
            entry = {"lock": Lock(), "users": 0}
            _query_locks[query] = entry
        entry["users"] += 1

    entry["lock"].acquire()
    try:
        yield
    finally:
        entry["lock"].release()
        with _query_lock_registry_lock:
            entry["users"] -= 1
            if entry["users"] == 0:
                _query_locks.pop(query, None)


def _read_persistent_cache(query):
    db = SessionLocal()
    try:
        cache_entry = db.scalar(
            select(ImageSearchCache).where(
                ImageSearchCache.query_hash == _cache_key(query)
            )
        )
        if cache_entry is None:
            return None

        expires_at = cache_entry.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at <= datetime.now(timezone.utc):
            db.delete(cache_entry)
            db.commit()
            return None

        results = cache_entry.results_json
        if not isinstance(results, list):
            db.delete(cache_entry)
            db.commit()
            return None
        usable = []
        seen = set()
        for result in results:
            if not isinstance(result, dict):
                continue
            image_url = result.get("image_url") or result.get("thumbnail_url")
            if not str(image_url).startswith(("https://", "http://")):
                continue
            if image_url in seen:
                continue
            seen.add(image_url)
            usable.append(result)

        if not usable and results:
            db.delete(cache_entry)
            db.commit()
            return None

        return usable
    except Exception as exc:
        db.rollback()
        LOGGER.warning("Persistent image cache read failed: %s", exc)
        return None
    finally:
        db.close()


def _write_persistent_cache(query, results):
    db = SessionLocal()
    try:
        ttl = CACHE_TTL if results else EMPTY_CACHE_TTL
        now = datetime.now(timezone.utc)
        values = {
            "query_hash": _cache_key(query),
            "search_query": query,
            "results_json": results,
            "expires_at": now + ttl,
            "created_at": now,
            "updated_at": now,
        }
        dialect_name = db.get_bind().dialect.name
        insert_statement = (
            pg_insert(ImageSearchCache)
            if dialect_name == "postgresql"
            else sqlite_insert(ImageSearchCache)
        )
        statement = insert_statement.values(
            **values,
        )
        statement = statement.on_conflict_do_update(
            index_elements=[ImageSearchCache.query_hash],
            set_={
                "search_query": statement.excluded.search_query,
                "results_json": statement.excluded.results_json,
                "expires_at": statement.excluded.expires_at,
                "updated_at": now,
            },
        )
        db.execute(statement)
        db.commit()
    except Exception as exc:
        db.rollback()
        LOGGER.warning("Persistent image cache write failed: %s", exc)
    finally:
        db.close()


def _search_images_uncached(query):
    api_key = os.getenv("SERPAPI_API_KEY")

    if not api_key:
        LOGGER.error("SERPAPI_API_KEY was not loaded.")
        _write_persistent_cache(query, [])
        return []

    params = urlencode({
        "engine": "google_images",
        "q": query,
        "api_key": api_key,
        "ijn": "0",
    })

    request = Request(
        f"{SERPAPI_URL}?{params}",
        headers={"User-Agent": "ENSTYRA/1.0"},
    )

    try:
        with urlopen(request, timeout=SERPAPI_TIMEOUT_SECONDS) as response:
            data = json.loads(response.read().decode("utf-8"))

    except HTTPError as exc:
        LOGGER.error("SerpAPI HTTP error %s", exc.code)
        _write_persistent_cache(query, [])
        return []

    except TimeoutError:
        LOGGER.warning(
            "SerpAPI request timed out after %d seconds.",
            SERPAPI_TIMEOUT_SECONDS,
        )
        _write_persistent_cache(query, [])
        return []

    except (URLError, OSError) as exc:
        LOGGER.warning("SerpAPI connection failed: %s", type(exc).__name__)
        _write_persistent_cache(query, [])
        return []

    except Exception as exc:
        LOGGER.exception("Unexpected SerpAPI error")
        _write_persistent_cache(query, [])
        return []

    if data.get("error"):
        LOGGER.error("SerpAPI returned an API error.")
        _write_persistent_cache(query, [])
        return []

    results = []

    seen_image_urls = set()
    for image in data.get("images_results", []):
        image_url = image.get("original") or image.get("thumbnail")

        if not image_url or not image_url.startswith(("https://", "http://")):
            continue
        if image_url in seen_image_urls:
            continue
        seen_image_urls.add(image_url)

        source_url = image.get("link") or ""
        if not source_url.startswith(("https://", "http://")):
            source_url = ""
        thumbnail_url = image.get("thumbnail") or image_url
        if not thumbnail_url.startswith(("https://", "http://")):
            thumbnail_url = image_url

        results.append({
            "image_url": image_url,
            "thumbnail_url": thumbnail_url,
            "title": image.get("title", ""),
            "source": image.get("source", ""),
            "source_url": source_url,
        })

        if len(results) >= MAX_RESULTS:
            break

    _write_persistent_cache(query, results)
    LOGGER.info("SerpAPI returned %d image result(s).", len(results))
    return results


def search_product_images(item, force_refresh=False):
    query = build_search_query(item)

    if not query:
        return []

    with _lock_query(query):
        if not force_refresh:
            cached = _read_persistent_cache(query)
            if cached is not None:
                return cached

        with _search_semaphore:
            return _search_images_uncached(query)
