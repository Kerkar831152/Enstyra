
import json
import os
from functools import lru_cache
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BACKEND_DIR / ".env")

SERPAPI_URL = "https://serpapi.com/search.json"
MAX_RESULTS = 4


def build_search_query(item):
    parts = [
        item.get("color"),
        item.get("name"),
        item.get("category"),
        item.get("pattern"),
    ]

    words = []
    for part in parts:
        if part:
            value = str(part).strip()
            if value and value.lower() not in [w.lower() for w in words]:
                words.append(value)

    if not words:
        return ""

    return " ".join(words) + " clothing fashion product"


@lru_cache(maxsize=256)
def _search_images(query):
    api_key = os.getenv("SERPAPI_API_KEY")

    if not api_key:
        print("[SerpAPI] ERROR: SERPAPI_API_KEY was not loaded.")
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
        with urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))

    except HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        print(f"[SerpAPI] HTTP {exc.code}: {error_body[:500]}")
        return []

    except (URLError, TimeoutError, OSError) as exc:
        print(f"[SerpAPI] Connection error: {exc}")
        return []

    except Exception as exc:
        print(f"[SerpAPI] Unexpected error: {exc}")
        return []

    if data.get("error"):
        print(f"[SerpAPI] API error: {data['error']}")
        return []

    results = []

    for image in data.get("images_results", []):
        image_url = image.get("original") or image.get("thumbnail")

        if not image_url or not image_url.startswith(("https://", "http://")):
            continue

        results.append({
            "image_url": image_url,
            "thumbnail_url": image.get("thumbnail") or image_url,
            "title": image.get("title", ""),
            "source": image.get("source", ""),
            "source_url": image.get("link", ""),
        })

        if len(results) >= MAX_RESULTS:
            break

    print(f"[SerpAPI] '{query}' returned {len(results)} images.")
    return results


def search_product_images(item):
    query = build_search_query(item)

    if not query:
        return []

    return _search_images(query)
